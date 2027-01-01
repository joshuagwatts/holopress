#!/usr/bin/env python3
"""HoloPress causal host features (work-learn6).
Creator: Joshua Garrett Watts / Holowatts. Pre-commit: PRECOMMIT.md.
Float training form of the work-learn5 amendment-1 causal feature
definition: causal fetch (no current/future pixel at borders),
feature candidates use pred_G (no current-G leak into trunk),
fixed-point EMA. CDF candidates / adjust staging unchanged
(true G known after G stage; true G+R after R stage).
Architecture/training/data reused read-only from work-learn3 proto3
and work-leap-learn2 corpus. Kodak never touched here."""
import os, sys
import numpy as np
HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.join(HP, "work-learn3"))
from proto3 import Net, Data, forward, backward, Quant, adjust, med, \
    gap_pred, to_sg, NF, H, S, UD, K  # noqa: F401  (re-exported)

def _fetch(A, yy0, xx0, dy, dx, const):
    """Causal fetch for batch A (B,H,W,3). Mirrors work-learn5
    trunk_int.features_int fetch exactly (per-pixel semantics)."""
    Hh, Ww = A.shape[1], A.shape[2]
    yy = np.clip(yy0 + dy, 0, Hh - 1)
    xx = np.clip(xx0 + dx, 0, Ww - 1)
    bad = (yy == yy0) & (xx >= xx0)
    xx = np.where(bad, xx0 - 1, xx)
    bad2 = xx < 0
    yy = np.where(bad2, yy - 1, yy)
    xx = np.where(bad2, 0, xx)
    bad3 = yy < 0
    yy = np.where(bad3, 0, yy)
    out = A[:, yy, xx]
    return np.where(bad3[None, ..., None], const, out)

def features_causal(rgb):
    """rgb (...,H,W,3) int -> dict like proto3.features, causal.
    EMA fixed-point (154/256, scale16) as in integer format."""
    rgb = np.asarray(rgb)
    lead = rgb.shape[:-3]
    Hh, Ww = rgb.shape[-3], rgb.shape[-2]
    T = to_sg(rgb.reshape(-1, Hh, Ww, 3)).astype(np.int32)
    B = T.shape[0]
    yy0, xx0 = np.indices((Hh, Ww))
    CONST_SG = np.array([128, 0, 0], np.int32)
    def sh(dy, dx):
        return _fetch(T, yy0, xx0, dy, dx, CONST_SG)
    c = T
    W_, N_, NW, NE = sh(0, -1), sh(-1, 0), sh(-1, -1), sh(-1, 1)
    WW, NN, NNE, NWW = sh(0, -2), sh(-2, 0), sh(-2, 1), sh(-1, -2)
    pred = med(W_, N_, NW)
    dh = np.abs(W_ - WW) + np.abs(N_ - NW) + np.abs(NE - N_)
    dv = np.abs(W_ - NW) + np.abs(N_ - NN) + np.abs(NE - NNE)
    Rmap = c - pred
    def rsh(dy, dx):
        return _fetch(Rmap, yy0, xx0, dy, dx, np.zeros(3, np.int32))
    rW, rN, rNW, rNE = rsh(0, -1), rsh(-1, 0), rsh(-1, -1), rsh(-1, 1)
    neigh = [W_, N_, NW, NE, WW, NN]
    cand = np.empty((B, Hh, Ww, 3, K), np.float32)    # CDF cands (true G, staged)
    cand_f = np.empty((B, Hh, Ww, 3, K), np.float32)  # feature cands (pred G)
    Gcur = c[..., 0]
    Gfeat = pred[..., 0]
    for i, nb in enumerate(neigh):
        cand[..., 0, i] = nb[..., 0] - pred[..., 0]
        cand[..., 1, i] = (nb[..., 1] + nb[..., 0] - Gcur) - pred[..., 1]
        cand[..., 2, i] = (nb[..., 2] + nb[..., 0] - Gcur) - pred[..., 2]
        cand_f[..., 0, i] = cand[..., 0, i]
        cand_f[..., 1, i] = (nb[..., 1] + nb[..., 0] - Gfeat) - pred[..., 1]
        cand_f[..., 2, i] = (nb[..., 2] + nb[..., 0] - Gfeat) - pred[..., 2]
    setsize = np.empty((B, Hh, Ww, 3), np.float32)
    for ch in range(3):
        sc = np.sort(cand_f[..., ch, :], axis=-1)
        setsize[..., ch] = 1 + (np.diff(sc, axis=-1) != 0).sum(-1)
    mincand = np.abs(cand_f).min(-1)
    # EMA fixed-point, state BEFORE current pixel / previous rows only.
    ema_h = np.zeros((B, Hh, Ww, 3), np.float32); ema_ha = np.zeros_like(ema_h)
    ema_v = np.zeros_like(ema_h); ema_va = np.zeros_like(ema_h)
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
    for ch in range(3):
        put(58 + ch, ema_h[..., ch], 12)
        put(61 + ch, ema_ha[..., ch], 12)
        put(64 + ch, ema_v[..., ch], 12)
        put(67 + ch, ema_va[..., ch], 12)
    for ch in range(3):
        X[..., 70 + ch] = setsize[..., ch] / 6.0
        put(73 + ch, mincand[..., ch], 12)
    NR = np.stack([rW, rN, rNW, rNE], axis=-1).astype(np.float32)
    np.clip(NR, -64, 64, out=NR)
    U = np.empty((B, Hh, Ww, UD), np.float32)
    Rf = Rmap.astype(np.float32)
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
                U=U.reshape(shp + (UD,)), act=act.reshape(shp),
                pred=pred.reshape(shp + (3,)))
