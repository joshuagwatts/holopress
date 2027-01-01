#!/usr/bin/env python3
"""Read-only reuse of work-learn3 host v2: collect all-channel oadj,
residuals, candidates, h2 for an image (int-sim Quant). Mirrors
learn_v3.collect row loop; validated against it in eval_cdf.py.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys
import numpy as np

HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.join(HP, "work-learn3"))
sys.path.insert(0, os.path.join(HP, "work-v3int"))
from proto3 import Net, Data, features, Quant, adjust, S, NF, UD  # noqa

CKPT = os.path.join(HP, "work-learn3/ckpt_13.76M.npz")
FLOOR_F = 1.0 / 65536.0

def load_net_quant():
    """Quant calibrated on val12 only; scales cached locally (derived
    constants, not corpus) to avoid 43s recalibration per process."""
    net = Net.load(CKPT)
    cache = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "quant_cache.npz")
    if os.path.exists(cache):
        d = np.load(cache)
        quant = object.__new__(Quant)
        quant.net = net
        quant.q = {n: (d[n + "_q"], d[n + "_s"]) for n in
                   ["W1", "Wrec", "W2", "W3", "Wz", "Wu"]}
        quant.sx = float(d["sx"]); quant.sa1 = float(d["sa1"])
        quant.sa2 = float(d["sa2"]); quant.decay_q = d["decay_q"]
        quant.extra_q = d["extra_q"]; quant.lin_q = d["lin_q"]
        quant.out_steps = d["out_steps"]
        return net, quant
    quant = Quant(net, features(Data().val_rgb()))  # val12 calibration only
    save = dict(sx=quant.sx, sa1=quant.sa1, sa2=quant.sa2,
                decay_q=quant.decay_q, extra_q=quant.extra_q,
                lin_q=quant.lin_q, out_steps=quant.out_steps)
    for n, (wq, sw) in quant.q.items():
        save[n + "_q"] = wq; save[n + "_s"] = sw
    np.savez(cache, **save)
    return net, quant

def collect_all(net, rgb, quant, want_h2=False):
    """rgb (H,W,3) int. Returns dict: rgb (N,3) int64, oadj (N,36) f64,
    Rres (N,3) f64, cand (N,3,6) f64, host_bits_ch list, h2 (N,80) f32 opt."""
    rgb = np.asarray(rgb)
    Hh, Ww = rgb.shape[:2]
    F = features(rgb[None].astype(np.int16), ema_fixed=True)
    X, R, NR, cand, U = F["X"], F["R"], F["NR"], F["cand"], F["U"]
    h = np.zeros((Ww, S), np.float32)
    oadj_rows, h2_rows = [], []
    for y in range(Hh):
        x = X[0, y].reshape(Ww, NF)
        r = R[0, y].reshape(Ww, 3); nr = NR[0, y].reshape(Ww, 3, 4)
        u = U[0, y].reshape(Ww, UD)
        _, h1, h2, out, hp_q = quant.trunk(x, h)
        oadj, _ = adjust(out, r, nr, quant.extra_q, quant.lin_q)
        oadj_rows.append(oadj)
        if want_h2:
            h2_rows.append((h2 / quant.sa2).astype(np.float32))  # int8-grid units
        h, _, _, _ = quant.state_update(u, hp_q)
    oadj = np.concatenate(oadj_rows).astype(np.float64)
    Rres = R.reshape(-1, 3).astype(np.float64)
    cand_all = cand.reshape(-1, 3, 6).astype(np.float64)
    rgb_f = rgb.reshape(-1, 3).astype(np.int64)
    host_bits_ch = []
    for ch in range(3):
        p = np.maximum(p_raw_at(oadj, cand_all, ch, Rres[:, ch]), FLOOR_F)
        host_bits_ch.append(float(-np.log2(p).sum()))
    d = dict(N=rgb_f.shape[0], rgb=rgb_f, oadj=oadj, Rres=Rres, cand=cand_all,
             host_bits_ch=host_bits_ch, host_bits=sum(host_bits_ch))
    if want_h2:
        d["h2"] = np.concatenate(h2_rows)
    return d

def _sig(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))

def channel_params_float(oadj, ch):
    o = oadj[:, ch * 12:(ch + 1) * 12]
    mu1 = np.clip(o[:, 0], -64, 64); s1 = np.exp(np.clip(o[:, 1], -1.5, 5.0))
    mu2 = np.clip(o[:, 2], -64, 64); s2 = np.exp(np.clip(o[:, 3], -1.5, 5.0))
    w = _sig(o[:, 4]); a = 0.9 * _sig(o[:, 5])
    wl = o[:, 6:12]
    ew = np.exp(wl - wl.max(-1, keepdims=True)); wv = ew / ew.sum(-1, keepdims=True)
    return mu1, s1, mu2, s2, w, a, wv

def p_raw_at(oadj, cand_all, ch, rvals):
    mu1, s1, mu2, s2, w, a, wv = channel_params_float(oadj, ch)
    pm = (w * (_sig((rvals + 0.5 - mu1) / s1) - _sig((rvals - 0.5 - mu1) / s1))
          + (1 - w) * (_sig((rvals + 0.5 - mu2) / s2)
                       - _sig((rvals - 0.5 - mu2) / s2)))
    mass = (wv * (cand_all[:, ch, :] == rvals[:, None])).sum(-1)
    return (1 - a) * pm + a * mass

def float_cdf_ref(oadj, cand_all, rgb, Rres, ch, tot=32768, chunk=4096, want_F=False):
    """Float64 reference CDF[257] per pixel for channel ch, work-v3int
    cdf_from_collect formula generalized to any channel.
    rmin = Rres - value. Returns (N,257) int64."""
    mu1, s1, mu2, s2, w, a, wv = channel_params_float(oadj, ch)
    rmin = Rres[:, ch] - rgb[:, ch]
    cand = cand_all[:, ch, :]
    N = len(rmin)
    out = np.empty((N, 257), dtype=np.int64)
    Fout = np.empty((N, 256), dtype=np.float64) if want_F else None
    b = np.arange(256, dtype=np.float64)
    for i0 in range(0, N, chunk):
        i1 = min(N, i0 + chunk); sl = slice(i0, i1)
        x = rmin[sl, None] + b[None, :] + 0.5
        mix = (w[sl, None] * _sig((x - mu1[sl, None]) / s1[sl, None])
               + (1 - w[sl, None]) * _sig((x - mu2[sl, None]) / s2[sl, None]))
        x0 = rmin[sl] - 0.5
        mix0 = (w[sl] * _sig((x0 - mu1[sl]) / s1[sl])
                + (1 - w[sl]) * _sig((x0 - mu2[sl]) / s2[sl]))
        nb = np.zeros((i1 - i0, 256))
        for j in range(6):
            bj = (cand[sl, j] - rmin[sl]).astype(np.int64)
            valid = (bj >= 0) & (bj <= 255)
            add = np.zeros((i1 - i0, 257))
            rows = np.nonzero(valid)[0]
            add[rows, bj[valid]] += wv[sl, j][valid]
            nb += np.cumsum(add, axis=1)[:, :256]
        # denom: value at b=255 of numerator (mix255-mix0, nb255, 256*floor)
        num = ((1 - a[sl, None]) * (mix - mix0[:, None])
               + a[sl, None] * nb + (b[None, :] + 1) * FLOOR_F)
        F = num / num[:, 255:256]
        F = np.maximum.accumulate(np.clip(F, 0.0, 1.0), axis=1)
        F[:, 255] = 1.0
        C = (np.arange(256) + 1) + np.floor((tot - 256) * F).astype(np.int64)
        C[:, 255] = tot
        out[sl, 0] = 0
        out[sl, 1:] = C
        if want_F:
            Fout[sl] = F
    return (out, Fout) if want_F else out

def make_C(D, oadj=None):
    """learn_v3.collect-style dict for B set_pass from collect_all output,
    optionally with modified oadj (probe)."""
    if oadj is None:
        oadj = D["oadj"]
    mu1, s1, mu2, s2, w, a, wv = channel_params_float(oadj, 2)
    rB = D["Rres"][:, 2]; Bv = D["rgb"][:, 2].astype(np.float64)
    rmin_f = rB - Bv; rmax_f = rB + 255.0 - Bv
    mixZ = (w * (_sig((rmax_f + 0.5 - mu1) / s1) - _sig((rmin_f - 0.5 - mu1) / s1))
            + (1 - w) * (_sig((rmax_f + 0.5 - mu2) / s2)
                         - _sig((rmin_f - 0.5 - mu2) / s2)))
    candB = D["cand"][:, 2, :]
    nbZ = (wv * ((candB >= rmin_f[:, None]) & (candB <= rmax_f[:, None]))).sum(-1)
    denom = (1 - a) * mixZ + a * nbZ + 256.0 * FLOOR_F
    p_base = (p_raw_at(oadj, D["cand"], 2, rB) + FLOOR_F) / denom
    return dict(N=D["N"], rgb=D["rgb"],
                gr_bits=D["host_bits_ch"][0] + D["host_bits_ch"][1],
                b_norm_bits=float(-np.log2(p_base).sum()),
                mu1=mu1, s1=s1, mu2=mu2, s2=s2, w=w, a=a, wv=wv,
                candB=candB, rB=rB, denom=denom, p_base_B=p_base)
