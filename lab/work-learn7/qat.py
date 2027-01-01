#!/usr/bin/env python3
"""HoloPress work-learn7: masked-loss + QAT forward/backward.
Creator: Joshua Garrett Watts / Holowatts.
Same architecture/features as work-learn6 causal host (proto3 Net).
Extensions, all causal (features unchanged, from causal.features_causal):
- loss mask (border-aware halo tiles: warm-up rows/cols carry state/EMA
  but no loss gradient);
- optional QAT fake-quantization matching the integer format v2:
  int8 per-output-channel weights, per-channel int8 a2 activation grid (a1 scalar)
  for a2 with scales folded into W3 quantization, x grid 3/127,
  u grid 1/64, state h grid 1/127, z grid 1/256, biases/extra/lin/
  decay/output on their integer grids. Straight-through gradients;
  zero gradient beyond activation clip.
State sequence is independent of trunk hidden layers, so trunk matmuls
are batched over all pixels (float assoc. differences vs proto3 only).
"""
import os, sys, math
import numpy as np
HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HP, "work-learn3"))
from proto3 import Net, sigmoid, adjust, extra_lin_grads, NF, H, S, UD, K  # noqa

SX = 3.0 / 127.0

# --- fast sgemm (fastgemm.c; VM numpy links reference BLAS) ---
try:
    import ctypes as _ct
    _lib = _ct.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "fastgemm.so"))
    _lib.sgemm_rm.argtypes = [_ct.c_int] * 3 + [_ct.c_void_p, _ct.c_int,
        _ct.c_int, _ct.c_void_p, _ct.c_int, _ct.c_int, _ct.c_void_p, _ct.c_int]
    def mm(A, B, ta=0, tb=0):
        A = np.ascontiguousarray(A, np.float32)
        B = np.ascontiguousarray(B, np.float32)
        M = A.shape[1] if ta else A.shape[0]
        N = B.shape[0] if tb else B.shape[1]
        C = np.empty((M, N), np.float32)
        _lib.sgemm_rm(M, N, A.shape[0] if ta else A.shape[1],
                      A.ctypes.data, A.shape[1], ta,
                      B.ctypes.data, B.shape[1], tb, C.ctypes.data, N)
        return C
except Exception:
    def mm(A, B, ta=0, tb=0):
        return (A.T if ta else A) @ (B.T if tb else B)


def _deq_col(W):
    sw = np.abs(W).max(axis=0) / 127.0 + 1e-12
    return (np.round(W / sw) * sw).astype(np.float32)

def _deq_fold(W, sa):
    """Effective W when activation grid sa[j] is folded into weight
    quantization: Wp[j,k]=W[j,k]*sa[j] quantized per output column,
    then unfolded. Integer form stores round(Wp/sw) + sw (see
    gen_constants.py); a_q[j] (0..127) @ Wp_q * sw == a_deq @ W_eff."""
    Wp = W * sa[:, None].astype(np.float32)
    sw = np.abs(Wp).max(axis=0) / 127.0 + 1e-12
    return ((np.round(Wp / sw) * sw) / sa[:, None]).astype(np.float32)

def eff_params(net, scales):
    """scales None -> float params; else dict(sa1, sa2) per-channel
    activation steps (arrays len H) -> QAT effective params."""
    decay = sigmoid(net.alpha)
    if scales is None:
        return dict(W1=net.W1, b1=net.b1, Wrec=net.Wrec, W2=net.W2,
                    b2=net.b2, W3=net.W3, b3=net.b3, Wz=net.Wz, bz=net.bz,
                    Wu=net.Wu, bu=net.bu, decay=decay, extra=net.extra,
                    lin=net.lin)
    q12 = lambda v: (np.round(v.astype(np.float64) * 4096) / 4096).astype(np.float32)
    return dict(W1=_deq_col(net.W1), b1=q12(net.b1), Wrec=_deq_col(net.Wrec),
                W2=(_deq_col(net.W2) if np.ndim(scales["sa1"]) == 0
                    else _deq_fold(net.W2, scales["sa1"])), b2=q12(net.b2),
                W3=_deq_fold(net.W3, scales["sa2"]), b3=q12(net.b3),
                Wz=_deq_col(net.Wz), bz=q12(net.bz),
                Wu=_deq_col(net.Wu), bu=q12(net.bu),
                decay=(np.round(decay * 256) / 256).astype(np.float32),
                extra=(np.round(net.extra * 64) / 64).astype(np.float32),
                lin=(np.round(net.lin * 512) / 512).astype(np.float32))

def _loss(oadj, R, cand, mask):
    """Masked host bits/px-channel + gout. mask (N,) float32 0/1."""
    N = R.shape[0]
    o = oadj.reshape(N, 3, 12)
    mu1 = np.clip(o[..., 0], -64, 64); ls1 = np.clip(o[..., 1], -1.5, 5.0)
    s1 = np.exp(ls1)
    a1 = (R + 0.5 - mu1) / s1; b1 = (R - 0.5 - mu1) / s1
    sa1, sb1 = sigmoid(a1), sigmoid(b1); p1 = np.maximum(sa1 - sb1, 1e-12)
    mu2 = np.clip(o[..., 2], -64, 64); ls2 = np.clip(o[..., 3], -1.5, 5.0)
    s2 = np.exp(ls2)
    a2 = (R + 0.5 - mu2) / s2; b2 = (R - 0.5 - mu2) / s2
    sa2, sb2 = sigmoid(a2), sigmoid(b2); p2 = np.maximum(sa2 - sb2, 1e-12)
    w = sigmoid(o[..., 4])
    pm = w * p1 + (1 - w) * p2
    sig_a = sigmoid(o[..., 5]); a_vs = 0.9 * sig_a
    wl = o[..., 6:12]
    ew = np.exp(wl - wl.max(-1, keepdims=True)); wv = ew / ew.sum(-1, keepdims=True)
    hit = (cand == R[..., None]).astype(np.float32)
    mass = (wv * hit).sum(-1)
    p_raw = (1 - a_vs) * pm + a_vs * mass
    p = np.maximum(p_raw, 1.0 / 65536.0)
    nmask = float(mask.sum())
    bits = float((-np.log2(p) * mask[:, None]).sum() / (3.0 * nmask))
    gout = np.zeros_like(o)
    active = (p_raw > 1.0 / 65536.0).astype(np.float32)
    dLdp = -active * mask[:, None] / (p * math.log(2) * 3.0 * nmask)
    dpm = dLdp * (1 - a_vs)
    dsa1 = sa1 * (1 - sa1); dsb1 = sb1 * (1 - sb1)
    gout[..., 0] = dpm * w * (-(dsa1 - dsb1) / s1)
    gout[..., 1] = dpm * w * (-(a1 * dsa1 - b1 * dsb1))
    dsa2 = sa2 * (1 - sa2); dsb2 = sb2 * (1 - sb2)
    gout[..., 2] = dpm * (1 - w) * (-(dsa2 - dsb2) / s2)
    gout[..., 3] = dpm * (1 - w) * (-(a2 * dsa2 - b2 * dsb2))
    gout[..., 4] = dpm * (p1 - p2) * w * (1 - w)
    gout[..., 5] = dLdp * (mass - pm) * 0.9 * sig_a * (1 - sig_a)
    gout[..., 6:12] = (dLdp * a_vs)[..., None] * wv * (hit - mass[..., None])
    return bits, gout.reshape(N, 36)

def forward_q(net, F, mask=None, scales=None, train=False):
    """F from causal.features_causal, leading (B,H,W). mask (B,H,W) 0/1
    or None (all ones). scales None=float, else QAT. Returns bits, cache."""
    P = eff_params(net, scales)
    X, R, NR, cand, U = F["X"], F["R"], F["NR"], F["cand"], F["U"]
    B, Hh, Ww = X.shape[:3]
    # order (y, b, x) everywhere
    Xt = np.ascontiguousarray(X.transpose(1, 0, 2, 3)).reshape(Hh, B * Ww, NF)
    Ut = np.ascontiguousarray(U.transpose(1, 0, 2, 3)).reshape(Hh, B * Ww, UD)
    Rf = np.ascontiguousarray(R.transpose(1, 0, 2, 3)).reshape(-1, 3)
    NRf = np.ascontiguousarray(NR.transpose(1, 0, 2, 3, 4)).reshape(-1, 3, 4)
    candf = np.ascontiguousarray(cand.transpose(1, 0, 2, 3, 4)).reshape(-1, 3, K)
    if mask is None:
        mf = np.ones(Hh * B * Ww, np.float32)
    else:
        mf = np.ascontiguousarray(
            np.asarray(mask, np.float32).transpose(1, 0, 2)).reshape(-1)
    qat = scales is not None
    if qat:
        Ut = np.round(np.clip(Ut, -3, 3) * 64) / 64.0
    # recurrent state (independent of trunk)
    h = np.zeros((B * Ww, S), np.float32)
    hp_all = np.empty((Hh, B * Ww, S), np.float32)
    z_all = np.empty_like(hp_all); cand_all = np.empty_like(hp_all)
    for y in range(Hh):
        hp_all[y] = h
        z = sigmoid(mm(Ut[y], P["Wz"]) + P["bz"])
        cand_h = np.tanh(mm(Ut[y], P["Wu"]) + h * P["decay"] + P["bu"])
        if qat:
            z = np.round(z * 256) / 256.0
            cand_h = np.round(cand_h * 127) / 127.0
            h = np.round(np.clip((1 - z) * h + z * cand_h, -1, 1) * 127) / 127.0
        else:
            h = (1 - z) * h + z * cand_h
        z_all[y] = z; cand_all[y] = cand_h
    hp = hp_all.reshape(-1, S)
    x = Xt.reshape(-1, NF)
    if qat:
        x = np.round(np.clip(x, -3, 3) / SX) * SX
        hp = np.round(np.clip(hp, -1, 1) * 127) / 127.0
    a1pre = mm(x, P["W1"]) + P["b1"] + mm(hp, P["Wrec"])
    a1 = np.maximum(a1pre, 0)
    if qat:
        sa1 = scales["sa1"].astype(np.float32)
        a1d = np.minimum(np.round(a1 / sa1), 127) * sa1
        m1 = (a1pre > 0) & (a1pre < 127 * sa1)
    else:
        a1d = a1; m1 = a1pre > 0
    a2pre = mm(a1d, P["W2"]) + P["b2"]
    a2 = np.maximum(a2pre, 0)
    if qat:
        sa2 = scales["sa2"].astype(np.float32)
        a2d = np.minimum(np.round(a2 / sa2), 127) * sa2
        m2 = (a2pre > 0) & (a2pre < 127 * sa2)
    else:
        a2d = a2; m2 = a2pre > 0
    out = mm(a2d, P["W3"]) + P["b3"]
    if qat:
        out = np.round(out * 4096) / 4096.0
    oadj, helpers = adjust(out, Rf, NRf, P["extra"], P["lin"])
    bits, gout = _loss(oadj, Rf, candf, mf)
    cache = None
    if train:
        cache = dict(P=P, x=x, hp=hp, hp_all=hp_all, z_all=z_all,
                     cand_all=cand_all, Ut=Ut, a1d=a1d, a2d=a2d,
                     m1=m1, m2=m2, gout=gout, NRf=NRf, helpers=helpers,
                     shape=(B, Hh, Ww),
                     clip1=float((a1pre >= (127 * scales["sa1"])).mean()) if qat else 0.0,
                     clip2=float((a2pre >= (127 * scales["sa2"])).mean()) if qat else 0.0)
    return bits, cache

def backward_q(net, cache):
    P = cache["P"]; gout = cache["gout"]
    B, Hh, Ww = cache["shape"]
    grads = {n: np.zeros_like(getattr(net, n)) for n in net.names}
    ge, gl = extra_lin_grads(gout, cache["NRf"], cache["helpers"])
    grads["extra"] += ge; grads["lin"] += gl
    grads["W3"] += mm(cache["a2d"], gout, ta=1); grads["b3"] += gout.sum(0)
    ga2 = (mm(gout, P["W3"], tb=1)) * cache["m2"]
    grads["W2"] += mm(cache["a1d"], ga2, ta=1); grads["b2"] += ga2.sum(0)
    ga1 = (mm(ga2, P["W2"], tb=1)) * cache["m1"]
    grads["W1"] += mm(cache["x"], ga1, ta=1); grads["b1"] += ga1.sum(0)
    grads["Wrec"] += mm(cache["hp"], ga1, ta=1)
    dhp_trunk = (mm(ga1, P["Wrec"], tb=1)).reshape(Hh, B * Ww, S)
    decay = sigmoid(net.alpha)
    dh_next = None
    for y in range(Hh - 1, -1, -1):
        dhp = dhp_trunk[y].copy()
        if dh_next is not None:
            z = cache["z_all"][y]; cand_h = cache["cand_all"][y]
            hp = cache["hp_all"][y]; u = cache["Ut"][y]
            dz = dh_next * (cand_h - hp) * z * (1 - z)
            grads["Wz"] += mm(u, dz, ta=1); grads["bz"] += dz.sum(0)
            dcand = dh_next * z * (1 - cand_h ** 2)
            grads["Wu"] += mm(u, dcand, ta=1); grads["bu"] += dcand.sum(0)
            grads["alpha"] += (dcand * hp).sum(0) * decay * (1 - decay)
            dhp += dh_next * (1 - z) + dcand * P["decay"]
        dh_next = dhp
    return grads

def calibrate_scales(net, F):
    """Activation steps from val12 float pass: a1 scalar global
    p99.9/127; a2 per-channel p99.9/127 floored at
    median-positive-p99.9/16/127 (dead channels)."""
    P = eff_params(net, None)
    X, U = F["X"], F["U"]; B, Hh, Ww = X.shape[:3]
    Xt = np.ascontiguousarray(X.transpose(1, 0, 2, 3)).reshape(Hh, B * Ww, NF)
    Ut = np.ascontiguousarray(U.transpose(1, 0, 2, 3)).reshape(Hh, B * Ww, UD)
    h = np.zeros((B * Ww, S), np.float32)
    hp_all = np.empty((Hh, B * Ww, S), np.float32)
    for y in range(Hh):
        hp_all[y] = h
        z = sigmoid(mm(Ut[y], P["Wz"]) + P["bz"])
        h = (1 - z) * h + z * np.tanh(mm(Ut[y], P["Wu"]) + h * P["decay"] + P["bu"])
    x = Xt.reshape(-1, NF); hp = hp_all.reshape(-1, S)
    a1 = np.maximum(mm(x, P["W1"]) + P["b1"] + mm(hp, P["Wrec"]), 0)
    a2 = np.maximum(mm(a1, P["W2"]) + P["b2"], 0)
    out = {}
    # a1: scalar grid (diagnosis: scalar a1 + folded a2 best on val12);
    # a2: per-channel grid (bimodal channels), folded into W3.
    out["sa1"] = np.float32(np.percentile(a1, 99.9) / 127.0)
    out["sa1_p999"] = np.percentile(a1, 99.9, axis=0)
    p = np.percentile(a2, 99.9, axis=0)
    med = np.median(p[p > 0]) if (p > 0).any() else 1.0
    out["sa2"] = (np.maximum(p, med / 16.0) / 127.0).astype(np.float32)
    out["sa2_p999"] = p
    return out
