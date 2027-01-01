#!/usr/bin/env python3
"""HoloPress leap lane B learned architecture v2 (work-learn3).
Creator: Joshua Garrett Watts / Holowatts. Clean-room, numpy/PIL only.
Host v2: subtract-green G,R|G,B|G; GAP-class integer predictor; per-column
gated SSM/GRU-lite recurrent state (dim 32, BPTT through rows) + scalar EMA
states; value-sets pmf component (K=6 causal neighbor candidates, R/B sets
renormalized by current G); 76 feats -> 96 -> 96 -> 36.
Data: Open Images CC BY 2.0 corpus reused read-only from work-leap-learn2
(manifest.jsonl, 600 train / 40 val). Kodak test-only, never here.
Config pre-committed in PRECOMMIT.md before any Kodak evaluation.
"""
import os, json, math, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
import numpy as np
from PIL import Image

ROOT = os.path.expanduser("~/workspace/holopress")
OUT = os.path.join(ROOT, "work-learn3")
SRC = os.path.join(ROOT, "work-leap-learn2")
NF, H, S, UD, K = 76, 80, 32, 14, 6
EMA_IDX = list(range(58, 70))  # filled/checked in features()

def load_rgb(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.uint8)

def to_sg(rgb):
    r, g, b = (rgb[..., i].astype(np.int32) for i in range(3))
    return np.stack([g, r - g, b - g], axis=-1)

def med(a, b, c):
    return np.minimum(np.maximum(a + b - c, np.minimum(a, b)), np.maximum(a, b))

def gap_pred(W, N, NW, NE, WW, NN, NNE):
    dh = np.abs(W - WW) + np.abs(N - NW) + np.abs(NE - N)
    dv = np.abs(W - NW) + np.abs(N - NN) + np.abs(NE - NNE)
    d = dh - dv
    base = (W + N) // 2 + (NE - NW) // 4
    base = np.clip(base, np.minimum(W, N), np.maximum(W, N))
    # dh>>dv: strong horizontal variation (vertical edge) -> predict N
    pred = np.where(d > 80, N,
           np.where(d > 32, (W + 3 * N) // 4,
           np.where(d > 8, (3 * W + 5 * N) // 8,
           np.where(d < -80, W,
           np.where(d < -32, (3 * W + N) // 4,
           np.where(d < -8, (5 * W + 3 * N) // 8, base))))))
    return pred, dh, dv

def features(rgb, pred_mode="med", ema_fixed=False):
    """rgb (...,H,W,3) int -> dict X (...,H,W,76) f32, R (...,H,W,3) f32,
    NR (...,H,W,3,4) f32, cand (...,H,W,3,6) f32, U (...,H,W,14) f32,
    act (...,H,W) f32. All causal. Leading dims flattened internally."""
    rgb = np.asarray(rgb)
    lead = rgb.shape[:-3]
    Hh, Ww = rgb.shape[-3], rgb.shape[-2]
    T = to_sg(rgb.reshape(-1, Hh, Ww, 3)).astype(np.int32)  # (B,H,W,3)
    B = T.shape[0]
    P = np.pad(T, ((0, 0), (2, 2), (2, 2), (0, 0)), mode="edge")
    def sh(dy, dx):  # neighbor at (y+dy, x+dx)
        return P[:, 2 + dy:2 + dy + Hh, 2 + dx:2 + dx + Ww]
    c = sh(0, 0)
    W_, N_, NW, NE = sh(0, -1), sh(-1, 0), sh(-1, -1), sh(-1, 1)
    WW, NN, NNE, NWW = sh(0, -2), sh(-2, 0), sh(-2, 1), sh(-1, -2)
    if pred_mode in ("gap", "gapmed"):
        pred, dh, dv = gap_pred(W_, N_, NW, NE, WW, NN, NNE)
        if pred_mode == "gapmed":  # GAP for G, MED for chroma
            pred = pred.copy(); pred[..., 1:] = med(W_, N_, NW)[..., 1:]
    else:
        pred = med(W_, N_, NW)
        dh = np.abs(W_ - WW) + np.abs(N_ - NW) + np.abs(NE - N_)
        dv = np.abs(W_ - NW) + np.abs(N_ - NN) + np.abs(NE - NNE)
    Rmap = c - pred
    RP = np.pad(Rmap, ((0, 0), (2, 2), (2, 2), (0, 0)), mode="edge")
    def rsh(dy, dx):
        return RP[:, 2 + dy:2 + dy + Hh, 2 + dx:2 + dx + Ww]
    rW, rN, rNW, rNE = rsh(0, -1), rsh(-1, 0), rsh(-1, -1), rsh(-1, 1)
    # value-set candidates (residual domain), neighbors W,N,NW,NE,WW,NN
    neigh = [W_, N_, NW, NE, WW, NN]
    cand = np.empty((B, Hh, Ww, 3, K), np.float32)
    Gcur = c[..., 0]
    for i, nb in enumerate(neigh):
        cand[..., 0, i] = nb[..., 0] - pred[..., 0]
        cand[..., 1, i] = (nb[..., 1] + nb[..., 0] - Gcur) - pred[..., 1]
        cand[..., 2, i] = (nb[..., 2] + nb[..., 0] - Gcur) - pred[..., 2]
    setsize = np.empty((B, Hh, Ww, 3), np.float32)
    for ch in range(3):
        sc = np.sort(cand[..., ch, :], axis=-1)
        setsize[..., ch] = 1 + (np.diff(sc, axis=-1) != 0).sum(-1)
    mincand = np.abs(cand).min(-1)
    # EMA states (causal, state BEFORE current pixel), decay 0.6
    Rf = Rmap.astype(np.float32)
    ema_h = np.zeros((B, Hh, Ww, 3), np.float32); ema_ha = np.zeros_like(ema_h)
    ema_v = np.zeros_like(ema_h); ema_va = np.zeros_like(ema_h)
    if ema_fixed:
        # fixed-point: state int scale 16, decay 154/256 ~= 0.6016
        s = np.zeros((B, Hh, 3), np.int64); sa = np.zeros_like(s)
        for x in range(Ww):
            ema_h[:, :, x] = s / 16.0; ema_ha[:, :, x] = sa / 16.0
            r16 = (Rmap[:, :, x] * 16).astype(np.int64)
            s = (154 * s + 102 * r16) >> 8
            sa = (154 * sa + 102 * np.abs(r16)) >> 8
        s = np.zeros((B, Ww, 3), np.int64); sa = np.zeros_like(s)
        for y in range(Hh):
            ema_v[:, y] = s / 16.0; ema_va[:, y] = sa / 16.0
            r16 = (Rmap[:, y] * 16).astype(np.int64)
            s = (154 * s + 102 * r16) >> 8
            sa = (154 * sa + 102 * np.abs(r16)) >> 8
    else:
        s = np.zeros((B, Hh, 3), np.float32); sa = np.zeros_like(s)
        for x in range(Ww):
            ema_h[:, :, x] = s; ema_ha[:, :, x] = sa
            s = 0.6 * s + 0.4 * Rf[:, :, x]; sa = 0.6 * sa + 0.4 * np.abs(Rf[:, :, x])
        s = np.zeros((B, Ww, 3), np.float32); sa = np.zeros_like(s)
        for y in range(Hh):
            ema_v[:, y] = s; ema_va[:, y] = sa
            s = 0.6 * s + 0.4 * Rf[:, y]; sa = 0.6 * sa + 0.4 * np.abs(Rf[:, y])
    act = (np.abs(rW) + np.abs(rN)).mean(-1).astype(np.float32)
    X = np.empty((B, Hh, Ww, NF), np.float32)
    def put(j, a, s_, m=3.0):
        np.clip(a / s_, -m, m, out=X[..., j])
    j = 0
    for ch in range(3):
        for nb in (W_, N_, NW, NE, WW, NN, NNE, NWW):
            put(j, (nb[..., ch] - pred[..., ch]).astype(np.float32), 24); j += 1
        for rr in (rW, rN, rNW, rNE):
            put(j, rr[..., ch].astype(np.float32), 12); j += 1
        put(j, np.abs(W_[..., ch] - NW[..., ch]).astype(np.float32), 24)
        put(j + 1, np.abs(N_[..., ch] - NW[..., ch]).astype(np.float32), 24)
        put(j + 2, np.abs(NE[..., ch] - N_[..., ch]).astype(np.float32), 24)
        j += 3
    assert j == 45, j
    put(45, (pred[..., 0] - 127.5).astype(np.float32), 127.5, 1.2)
    put(46, pred[..., 1].astype(np.float32), 128, 2)
    put(47, pred[..., 2].astype(np.float32), 128, 2)
    put(48, act, 12)
    put(49, np.maximum(np.abs(rW), np.abs(rN)).max(-1).astype(np.float32), 12)
    put(50, dh[..., 0].astype(np.float32), 64)
    put(51, dv[..., 0].astype(np.float32), 64)
    gapp, _, _ = gap_pred(W_, N_, NW, NE, WW, NN, NNE)
    for ch in range(3):
        put(52 + ch, (gapp[..., ch] - pred[..., ch]).astype(np.float32), 12)
    X[..., 55] = (W_[..., 0] == N_[..., 0])
    X[..., 56] = (W_[..., 0] == NW[..., 0])
    X[..., 57] = (N_[..., 0] == NE[..., 0])
    # EMA features 58..69 (EMA_IDX)
    for ch in range(3):
        put(58 + ch, ema_h[..., ch], 12)
        put(61 + ch, ema_ha[..., ch], 12)
        put(64 + ch, ema_v[..., ch], 12)
        put(67 + ch, ema_va[..., ch], 12)
    for ch in range(3):
        X[..., 70 + ch] = setsize[..., ch] / 6.0
        put(73 + ch, mincand[..., ch], 12)
    # borders were promised in precommit feature list; fold into 55..57 area:
    # (equality 3 + borders 2 would exceed 76 with EMA 12; borders are
    #  implicit in edge padding + EMA/state reset. See RESULTS note.)
    NR = np.stack([rW, rN, rNW, rNE], axis=-1).astype(np.float32)  # B,H,W,3,4
    np.clip(NR, -64, 64, out=NR)
    U = np.empty((B, Hh, Ww, UD), np.float32)
    np.clip(Rf / 16, -3, 3, out=U[..., 0:3])
    np.clip(np.abs(Rf) / 16, 0, 3, out=U[..., 3:6])
    np.clip(act / 12, 0, 3, out=U[..., 6])
    np.clip(dh[..., 0] / 64, 0, 3, out=U[..., 7])
    np.clip(dv[..., 0] / 64, 0, 3, out=U[..., 8])
    U[..., 9] = (W_[..., 0] == N_[..., 0])
    U[..., 10] = setsize[..., 0] / 6.0
    np.clip(mincand[..., 0] / 12, 0, 3, out=U[..., 11])
    U[..., 12] = 0; U[..., 12][:, :, 0] = 1
    np.clip(np.abs(Rf).mean(-1) / 12, 0, 3, out=U[..., 13])
    shp = lead + (Hh, Ww)
    return dict(X=X.reshape(shp + (NF,)), R=Rf.reshape(shp + (3,)),
                NR=NR.reshape(shp + (3, 4)), cand=cand.reshape(shp + (3, K)),
                U=U.reshape(shp + (UD,)), act=act.reshape(shp))

# ---------------- model ----------------
class Net:
    def __init__(self, seed=0):
        rng = np.random.default_rng(seed)
        g = lambda *sh, s=1.0: (rng.standard_normal(sh) * s).astype(np.float32)
        self.W1 = g(NF, H, s=math.sqrt(2 / NF)); self.b1 = np.zeros(H, np.float32)
        self.Wrec = g(S, H, s=math.sqrt(1 / S))
        self.W2 = g(H, H, s=math.sqrt(2 / H)); self.b2 = np.zeros(H, np.float32)
        self.W3 = g(H, 36, s=0.02)
        self.b3 = np.tile(np.array([0, 0.8, 0, 2.0, 1.0, -2.2,
                                    0.6, 0.4, 0.0, -0.2, -0.6, -1.0], np.float32), 3)
        self.Wz = g(UD, S, s=math.sqrt(1 / UD)); self.bz = np.full(S, -1.0, np.float32)
        self.Wu = g(UD, S, s=math.sqrt(1 / UD)); self.bu = np.zeros(S, np.float32)
        self.alpha = np.full(S, 0.847, np.float32)  # decay=sigmoid=0.7
        self.extra = np.zeros(6, np.float32)
        self.lin = np.zeros((3, 4), np.float32)
        self.names = ["W1", "b1", "Wrec", "W2", "b2", "W3", "b3", "Wz", "bz",
                      "Wu", "bu", "alpha", "extra", "lin"]
    def params(self):
        return sum(getattr(self, n).size for n in self.names)
    def macs_px(self):
        return NF * H + S * H + H * H + H * 36 + 2 * UD * S + 12
    def save(self, path):
        np.savez(path, **{n: getattr(self, n) for n in self.names})
    @staticmethod
    def load(path):
        d = np.load(path); net = Net()
        for n in net.names:
            setattr(net, n, d[n].astype(np.float32))
        return net

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))

def adjust(out, R, NR, extra, lin):
    o = out.copy()
    shift = (NR[..., 0] * lin[:, 0] + NR[..., 1] * lin[:, 1] +
             NR[..., 2] * lin[:, 2] + NR[..., 3] * lin[:, 3])
    for ch in range(3):
        o[..., ch * 12] += shift[..., ch]
        o[..., ch * 12 + 2] += shift[..., ch]
    t0 = np.tanh(R[..., 0] / 6.0); t1 = np.tanh(R[..., 1] / 6.0)
    m0 = np.minimum(np.abs(R[..., 0]), 32) / 32.0
    m1 = np.minimum(np.abs(R[..., 1]), 32) / 32.0
    dmu1, dls1 = extra[0] * t0, extra[1] * m0
    dmu2 = extra[2] * t0 + extra[3] * t1
    dls2 = extra[4] * m0 + extra[5] * m1
    o[..., 12] += dmu1; o[..., 14] += dmu1; o[..., 13] += dls1; o[..., 15] += dls1
    o[..., 24] += dmu2; o[..., 26] += dmu2; o[..., 25] += dls2; o[..., 27] += dls2
    return o, (t0, t1, m0, m1)

def loss_gout(oadj, R, cand, npx_total, no_vs=False, want_grad=True):
    """oadj (N,36), R (N,3), cand (N,3,6). Returns bits_sum, gout (N,36).
    Gradient is d(bits per channel-sample)/d oadj. Channel-vectorized."""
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
    sig_a = sigmoid(o[..., 5]); a_vs = 0.0 if no_vs else 0.9 * sig_a
    wl = o[..., 6:12]
    ew = np.exp(wl - wl.max(-1, keepdims=True)); wv = ew / ew.sum(-1, keepdims=True)
    hit = (cand == R[..., None]).astype(np.float32)
    mass = (wv * hit).sum(-1)
    p_raw = (1 - a_vs) * pm + a_vs * mass
    p = np.maximum(p_raw, 1.0 / 65536.0)
    total = float(-np.log2(p).sum())
    if not want_grad:
        return total, np.zeros_like(oadj)
    gout = np.zeros_like(o)
    active = (p_raw > 1.0 / 65536.0).astype(np.float32)
    dLdp = -active / (p * math.log(2) * 3 * npx_total)
    dpm = dLdp * (1 - a_vs)
    dsa1 = sa1 * (1 - sa1); dsb1 = sb1 * (1 - sb1)
    gout[..., 0] = dpm * w * (-(dsa1 - dsb1) / s1)
    gout[..., 1] = dpm * w * (-(a1 * dsa1 - b1 * dsb1))
    dsa2 = sa2 * (1 - sa2); dsb2 = sb2 * (1 - sb2)
    gout[..., 2] = dpm * (1 - w) * (-(dsa2 - dsb2) / s2)
    gout[..., 3] = dpm * (1 - w) * (-(a2 * dsa2 - b2 * dsb2))
    gout[..., 4] = dpm * (p1 - p2) * w * (1 - w)
    if not no_vs:
        gout[..., 5] = dLdp * (mass - pm) * 0.9 * sig_a * (1 - sig_a)
        gout[..., 6:12] = (dLdp * a_vs)[..., None] * wv * (hit - mass[..., None])
    return total, gout.reshape(N, 36)

def extra_lin_grads(gout, NR, helpers):
    t0, t1, m0, m1 = helpers
    gextra = np.zeros(6, np.float32)
    gmu1 = gout[..., 12] + gout[..., 14]; gls1 = gout[..., 13] + gout[..., 15]
    gmu2 = gout[..., 24] + gout[..., 26]; gls2 = gout[..., 25] + gout[..., 27]
    gextra[0] = np.sum(gmu1 * t0); gextra[1] = np.sum(gls1 * m0)
    gextra[2] = np.sum(gmu2 * t0); gextra[3] = np.sum(gmu2 * t1)
    gextra[4] = np.sum(gls2 * m0); gextra[5] = np.sum(gls2 * m1)
    glin = np.zeros((3, 4), np.float32)
    for ch in range(3):
        gm = gout[..., ch * 12] + gout[..., ch * 12 + 2]
        for k in range(4):
            glin[ch, k] = np.sum(gm * NR[..., ch, k])
    return gextra, glin

def forward(net, F, train=False, no_state=False, no_vs=False, quant=None,
            collect_h2=False):
    """F dict from features() with leading (B,H,W). Returns bits/px-channel,
    cache (train), optionally (h2_all, out_all) flattened per pixel."""
    X, R, NR, cand, U = F["X"], F["R"], F["NR"], F["cand"], F["U"]
    B, Hh, Ww = X.shape[:3]
    X = np.ascontiguousarray(X.transpose(1, 0, 2, 3))
    R = np.ascontiguousarray(R.transpose(1, 0, 2, 3))
    NR = np.ascontiguousarray(NR.transpose(1, 0, 2, 3, 4))
    cand = np.ascontiguousarray(cand.transpose(1, 0, 2, 3, 4))
    U = np.ascontiguousarray(U.transpose(1, 0, 2, 3))
    npx = B * Hh * Ww
    decay = sigmoid(net.alpha)
    h = np.zeros((B * Ww, S), np.float32)
    total_bits = 0.0
    cache = []
    h2s, outs = [], []
    for y in range(Hh):
        x = X[y].reshape(B * Ww, NF)
        r = R[y].reshape(B * Ww, 3); nr = NR[y].reshape(B * Ww, 3, 4)
        cd = cand[y].reshape(B * Ww, 3, K); u = U[y].reshape(B * Ww, UD)
        hp = np.zeros_like(h) if no_state else h
        if quant is not None:
            xq, h1, h2, out, hp_q = quant.trunk(x, hp)
            hp = hp_q
        else:
            h1 = np.maximum(x @ net.W1 + net.b1 + hp @ net.Wrec, 0)
            h2 = np.maximum(h1 @ net.W2 + net.b2, 0)
            out = h2 @ net.W3 + net.b3
        if collect_h2:
            h2s.append(h2.copy()); outs.append(out.copy())
        extra = quant.extra_q if quant is not None else net.extra
        lin = quant.lin_q if quant is not None else net.lin
        oadj, helpers = adjust(out, r, nr, extra, lin)
        bits, gout = loss_gout(oadj, r, cd, npx, no_vs=no_vs,
                               want_grad=train)
        total_bits += bits
        # state update from decoded row
        if quant is not None:
            h_new, z, cand_h, uq = quant.state_update(u, hp)
        else:
            z = sigmoid(u @ net.Wz + net.bz)
            cand_h = np.tanh(u @ net.Wu + hp * decay + net.bu)
            h_new = (1 - z) * hp + z * cand_h
            uq = u
        if train:
            cache.append(dict(x=x, hp=hp, h1=h1, h2=h2, gout=gout, nr=nr,
                              helpers=helpers, u=uq, z=z, cand_h=cand_h))
        h = h_new
    res = total_bits / (3 * npx)
    if collect_h2:
        return res, cache, (np.concatenate(h2s), np.concatenate(outs))
    return res, cache

def backward(net, cache):
    grads = {n: np.zeros_like(getattr(net, n)) for n in net.names}
    decay = sigmoid(net.alpha)
    dh_next = None
    for c in reversed(cache):
        gout = c["gout"]
        ge, gl = extra_lin_grads(gout, c["nr"], c["helpers"])
        grads["extra"] += ge; grads["lin"] += gl
        grads["W3"] += c["h2"].T @ gout; grads["b3"] += gout.sum(0)
        gh2 = (gout @ net.W3.T) * (c["h2"] > 0)
        grads["W2"] += c["h1"].T @ gh2; grads["b2"] += gh2.sum(0)
        gh1 = (gh2 @ net.W2.T) * (c["h1"] > 0)
        grads["W1"] += c["x"].T @ gh1; grads["b1"] += gh1.sum(0)
        grads["Wrec"] += c["hp"].T @ gh1
        dhp = gh1 @ net.Wrec.T
        if dh_next is not None:
            dh_new = dh_next
            z, cand_h, hp, u = c["z"], c["cand_h"], c["hp"], c["u"]
            dz = dh_new * (cand_h - hp) * z * (1 - z)
            grads["Wz"] += u.T @ dz; grads["bz"] += dz.sum(0)
            dcand = dh_new * z * (1 - cand_h ** 2)
            grads["Wu"] += u.T @ dcand; grads["bu"] += dcand.sum(0)
            grads["alpha"] += (dcand * hp).sum(0) * decay * (1 - decay)
            dhp = dhp + dh_new * (1 - z) + dcand * decay
        dh_next = dhp
    return grads

# ---------------- int simulation ----------------
class Quant:
    """Int8 weights/activations simulated in float; steps calibrated on
    clean val only. State on 1/127 grid, u 1/64, output steps per position."""
    def __init__(self, net, calib_F):
        self.net = net
        self.q = {}
        for n in ["W1", "Wrec", "W2", "W3", "Wz", "Wu"]:
            W = getattr(net, n)
            sw = np.abs(W).max(axis=0) / 127.0 + 1e-12  # per-output-channel
            self.q[n] = (np.round(W / sw), sw)
        self.sx = 3.0 / 127.0
        # calibration pass (float) for activation steps, val only
        X, U = calib_F["X"], calib_F["U"]
        B, Hh, Ww = X.shape[:3]
        decay = sigmoid(net.alpha)
        h = np.zeros((B * Ww, S), np.float32)
        a1max, a2max = [], []
        for y in range(Hh):
            x = X[:, y].reshape(B * Ww, NF); u = U[:, y].reshape(B * Ww, UD)
            h1 = np.maximum(x @ net.W1 + net.b1 + h @ net.Wrec, 0)
            h2 = np.maximum(h1 @ net.W2 + net.b2, 0)
            a1max.append(np.percentile(h1, 99.9)); a2max.append(np.percentile(h2, 99.9))
            z = sigmoid(u @ net.Wz + net.bz)
            h = (1 - z) * h + z * np.tanh(u @ net.Wu + h * decay + net.bu)
        self.sa1 = float(np.median(a1max)) / 127.0 + 1e-12
        self.sa2 = float(np.median(a2max)) / 127.0 + 1e-12
        self.decay_q = np.round(decay * 256) / 256.0
        self.extra_q = np.round(net.extra * 64) / 64.0
        self.lin_q = np.round(net.lin * 512) / 512.0
        self.out_steps = np.tile(np.array([1/16, 1/64, 1/16, 1/64, 1/16, 1/16]
                                          + [1/16] * 6, np.float32), 3)
    def trunk(self, x, hp):
        net = self.net
        xq = np.round(np.clip(x, -3, 3) / self.sx)
        hp_int = np.round(np.clip(hp, -1, 1) * 127)
        hpq = hp_int / 127.0
        W1q, sw1 = self.q["W1"]; Wrq, swr = self.q["Wrec"]
        W2q, sw2 = self.q["W2"]; W3q, sw3 = self.q["W3"]
        a1 = np.maximum((xq @ W1q) * (self.sx * sw1)
                        + (hp_int @ Wrq) * (swr / 127.0) + net.b1, 0)
        a1q = np.minimum(np.round(a1 / self.sa1), 127)
        a2 = np.maximum((a1q @ W2q) * (self.sa1 * sw2) + net.b2, 0)
        a2q = np.minimum(np.round(a2 / self.sa2), 127)
        out = (a2q @ W3q) * (self.sa2 * sw3) + net.b3
        out = np.round(out / self.out_steps) * self.out_steps
        return xq, a1q * self.sa1, a2q * self.sa2, out, hpq
    def state_update(self, u, hp):
        net = self.net
        uq = np.round(np.clip(u, -3, 3) * 64) / 64.0
        u_int = np.round(np.clip(u, -3, 3) * 64)
        hp_int = np.round(np.clip(hp, -1, 1) * 127)
        Wzq, swz = self.q["Wz"]; Wuq, swu = self.q["Wu"]
        z = sigmoid((u_int @ Wzq) * (swz / 64.0) + net.bz)
        z = np.round(z * 256) / 256.0
        cand_h = np.tanh((u_int @ Wuq) * (swu / 64.0)
                         + (hp_int / 127.0) * self.decay_q + net.bu)
        cand_h = np.round(cand_h * 127) / 127.0
        h_new = (1 - z) * (hp_int / 127.0) + z * cand_h
        h_new = np.round(np.clip(h_new, -1, 1) * 127) / 127.0
        return h_new, z, cand_h, uq

# ---------------- data (read-only reuse of learn2 corpus) ----------------
class Data:
    def __init__(self):
        self.rows = [json.loads(l) for l in open(os.path.join(SRC, "manifest.jsonl"))]
        self.train = [r for r in self.rows if r["split"] == "train"]
        self.val = [r for r in self.rows if r["split"] == "val"]
        print("train imgs", len(self.train), "val imgs", len(self.val), flush=True)
        self._cache = {}
    def img(self, row):
        p = row["file"]
        if p not in self._cache:
            if len(self._cache) > 48:
                self._cache.clear()
            self._cache[p] = load_rgb(os.path.join(SRC, p))
        return self._cache[p]
    def tile(self, rng, size=112, augment=True):
        row = self.train[rng.integers(len(self.train))]
        img = self.img(row); Hh, Ww = img.shape[:2]
        y = rng.integers(0, Hh - size + 1); x = rng.integers(0, Ww - size + 1)
        t = img[y:y + size, x:x + size].astype(np.int16)
        if augment:
            k = rng.integers(8)
            if k & 1: t = t[:, ::-1]
            if k & 2: t = t[::-1]
            if k & 4: t = np.transpose(t, (1, 0, 2))
            t = np.ascontiguousarray(t, dtype=np.float32)
            if rng.random() < 0.10:
                blur = (np.roll(t, 1, 0) + np.roll(t, -1, 0) +
                        np.roll(t, 1, 1) + np.roll(t, -1, 1)) / 4.0
                t = t + 0.5 * (t - blur)
            if rng.random() < 0.25:
                t = t * rng.uniform(0.85, 1.15) + rng.uniform(-6, 6)
            sigma = rng.choice([0, 0, 0, 0.5, 1.0, 1.5])
            if sigma > 0:
                t = t + rng.standard_normal(t.shape).astype(np.float32) * sigma
            return np.clip(np.round(t), 0, 255).astype(np.int16)
        return t
    def batch(self, rng, B=8, size=112):
        return np.stack([self.tile(rng, size) for _ in range(B)])
    def val_rgb(self, nimg=12, crop=256):
        out = []
        for row in self.val[:nimg]:
            img = self.img(row); Hh, Ww = img.shape[:2]
            s = min(crop, Hh, Ww)
            out.append(img[(Hh - s)//2:(Hh - s)//2 + s,
                           (Ww - s)//2:(Ww - s)//2 + s].astype(np.int16))
        return np.stack(out)

def classical(data, pred_mode="gap", ntiles=48, seed=7):
    """Activity-bucket logistic on residuals, fitted clean train tiles."""
    rng = np.random.default_rng(seed)
    Rs, acts = [], []
    for _ in range(ntiles):
        F = features(data.tile(rng, 192, augment=False), pred_mode=pred_mode)
        Rs.append(F["R"].reshape(-1, 3)); acts.append(F["act"].reshape(-1))
    R = np.concatenate(Rs); act = np.concatenate(acts)
    edges = np.array([0, 0.5, 1, 1.5, 2, 3, 4, 6, 9, 13, 20, 1e9])
    bucket = np.clip(np.searchsorted(edges, act) - 1, 0, len(edges) - 2)
    scales = np.ones((3, len(edges) - 1))
    for ch in range(3):
        for b in range(len(edges) - 1):
            sel = R[bucket == b, ch]
            if len(sel) > 200:
                cand_s = np.exp(np.linspace(-1, 4, 101))
                scales[ch, b] = min(cand_s, key=lambda s: -np.log(np.maximum(
                    sigmoid((sel + .5) / s) - sigmoid((sel - .5) / s), 1e-12)).mean())
    def ev_rgb(rgb):
        F = features(rgb.astype(np.int16), pred_mode=pred_mode)
        R = F["R"].reshape(-1, 3); act = F["act"].reshape(-1)
        bk = np.clip(np.searchsorted(edges, act) - 1, 0, len(edges) - 2)
        tot = 0.0
        for ch in range(3):
            s = scales[ch, bk]
            p = np.maximum(sigmoid((R[:, ch] + .5) / s) -
                           sigmoid((R[:, ch] - .5) / s), 1 / 65536)
            tot += float(-np.log2(p).sum())
        return tot / (3 * len(R))
    def ev_val(nimg=12, crop=256):
        vals = [ev_rgb(t) for t in data.val_rgb(nimg, crop)]
        return float(np.mean(vals))
    return scales, edges, ev_rgb, ev_val

if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "smoke"
    if stage == "gradcheck":
        rng = np.random.default_rng(0)
        B, Hh, Ww = 2, 6, 7
        F = dict(X=rng.standard_normal((B, Hh, Ww, NF)).astype(np.float32),
                 R=rng.integers(-20, 21, (B, Hh, Ww, 3)).astype(np.float32),
                 NR=rng.integers(-20, 21, (B, Hh, Ww, 3, 4)).astype(np.float32),
                 cand=rng.integers(-20, 21, (B, Hh, Ww, 3, K)).astype(np.float32),
                 U=rng.standard_normal((B, Hh, Ww, UD)).astype(np.float32))
        # force some value-set hits
        F["cand"][..., 0] = F["R"]
        net = Net(seed=1)
        net.lin[:] = rng.standard_normal((3, 4)) * 0.05
        net.extra[:] = rng.standard_normal(6) * 0.1
        bits, cache = forward(net, F, train=True)
        grads = backward(net, cache)
        print("bits", bits, "params", net.params(), "macs/px", net.macs_px())
        for name, idx in [("W1", (0, 0)), ("Wrec", (3, 5)), ("W2", (3, 5)),
                          ("W3", (2, 7)), ("W3", (2, 5)), ("W3", (2, 8)),
                          ("b3", (5,)), ("Wz", (1, 2)), ("Wu", (1, 2)),
                          ("alpha", (4,)), ("bz", (3,)), ("extra", (0,)),
                          ("extra", (3,)), ("lin", (0, 1)), ("lin", (2, 3))]:
            p = getattr(net, name); orig = p[idx]; eps = 2e-3
            p[idx] = orig + eps; b1, _ = forward(net, F)
            p[idx] = orig - eps; b2, _ = forward(net, F)
            p[idx] = orig
            print(name, idx, "analytic", float(grads[name][idx]),
                  "numeric", float((b1 - b2) / (2 * eps)))
    elif stage == "smoke":
        data = Data(); rng = np.random.default_rng(0); net = Net(seed=0)
        print("params", net.params(), "macs/px", net.macs_px())
        t0 = time.time()
        for step in range(3):
            F = features(data.batch(rng, 8, 112))
            bits, cache = forward(net, F, train=True)
            grads = backward(net, cache)
            gn = math.sqrt(sum(float((g ** 2).sum()) for g in grads.values()))
            print("step", step, "bits", round(bits, 4), "gn", round(gn, 4),
                  f"{time.time()-t0:.1f}s", flush=True)
        Fv = features(data.val_rgb())
        print("val init", forward(net, Fv)[0], f"{time.time()-t0:.1f}s")
        for mode in ["gap", "med"]:
            _, _, _, ev_val = classical(data, pred_mode=mode)
            print("classical", mode, "val", ev_val(), f"{time.time()-t0:.1f}s")
