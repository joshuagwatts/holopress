#!/usr/bin/env python3
"""HoloPress learned trunk v2 (per-channel activation grids): pure-integer reference.
Creator: Joshua Garrett Watts / Holowatts. Spec: SPEC_TRUNK_UPSTREAM.md.
Integer features -> int8-weight matmuls (Q31 multiplier requant) ->
per-column recurrent state + EMA -> integer adjust -> Q12 mixture
params (work-learn4 SPEC_TRUNK_CDF.md §1 interface).
No float anywhere in this file's computation path (numpy int64;
int32/int64 widths audited in spec). Row-vectorized for eval;
arithmetic identical to per-pixel serial C (trunk.c)."""
import os, sys
import numpy as np

HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.join(HP, "work-learn4"))
import cdf_int as ci  # SIG_LUT sigmoid only (normative table)

NF, H, S, UD, K = 76, 80, 32, 14, 6
Q20 = 1 << 20
_C = None

def consts():
    global _C
    if _C is None:
        d = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "constants.npz"))
        _C = {k: d[k].astype(np.int64) for k in d.files}
    return _C

# ---------- integer primitives (mirror trunk.c exactly) ----------
def round_div(a, den):
    """round(a/den), half away from zero. den>0 scalar. a int64 array."""
    a = np.asarray(a, dtype=np.int64)
    q = (2 * np.abs(a) + den) // (2 * den)
    return np.where(a >= 0, q, -q)

def requant(acc, M, sh):
    """round_shift(acc*M, sh) per output column; M,sh broadcast over cols."""
    v = acc * M  # int64: |acc|<=~1.3e6, M<2^31 -> |v|<2.8e15
    half = np.int64(1) << (np.asarray(sh, dtype=np.int64) - 1)
    return np.where(v >= 0, (v + half) >> sh, -((-v + half) >> sh))

def sig_q20(t_q14):
    return ci._sig_q20_vec(np.asarray(t_q14, dtype=np.int64))

def tanh_q12_of_R_over_6(R):
    """tanh(R/6) in Q12 via SIG_LUT: tanh(t)=2*sig(2t)-1, 2t=R/3,
    Q14 arg = round(R*16384/3)."""
    arg = round_div(np.asarray(R, dtype=np.int64) * 16384, 3)
    return round_div(2 * sig_q20(arg) - Q20, 256)

# ---------- integer features (mirror proto3.features, MED) ----------
def _med(a, b, c):
    return np.minimum(np.maximum(a + b - c, np.minimum(a, b)),
                      np.maximum(a, b))

def _gap_pred(W, N, NW, NE, WW, NN, NNE):
    dh = np.abs(W - WW) + np.abs(N - NW) + np.abs(NE - N)
    dv = np.abs(W - NW) + np.abs(N - NN) + np.abs(NE - NNE)
    d = dh - dv
    base = (W + N) // 2 + (NE - NW) // 4   # floor div (spec)
    base = np.clip(base, np.minimum(W, N), np.maximum(W, N))
    pred = np.where(d > 80, N,
           np.where(d > 32, (W + 3 * N) // 4,
           np.where(d > 8, (3 * W + 5 * N) // 8,
           np.where(d < -80, W,
           np.where(d < -32, (3 * W + N) // 4,
           np.where(d < -8, (5 * W + 3 * N) // 8, base))))))
    return pred, dh, dv

def features_int(rgb, mincand_mode="pred", fetch_mode="causal"):
    """rgb (H,W,3) int -> dict Xq (H,W,76) int64 in [-127,127],
    Uq (H,W,14) in [-192,192], R (H,W,3), NR (H,W,3,4) clipped
    [-64,64], cand (H,W,3,6), pred (H,W,3). All causal, all integer.
    Xq = round(clip(x,-m,m)*127/3) for proto3 feature x (see spec
    table); Uq = round(clip(u,-3,3)*64)."""
    rgb = np.asarray(rgb).astype(np.int64)
    Hh, Ww = rgb.shape[:2]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    T = np.stack([g, r - g, b - g], axis=-1)
    # Causal fetch (PRECOMMIT amendment 1): clamp coords; if clamped
    # pixel is current-row xx>=x (undecoded), use (y,x-1); x=0 ->
    # (y-1,0); (0,0) -> constant. Interior identical to edge pad.
    yy0, xx0 = np.indices((Hh, Ww))
    def fetch(A, dy, dx, const):
        yy = np.clip(yy0 + dy, 0, Hh - 1)
        xx = np.clip(xx0 + dx, 0, Ww - 1)
        bad = (yy == yy0) & (xx >= xx0) if fetch_mode == "causal" \
            else np.zeros_like(yy, dtype=bool)
        xx = np.where(bad, xx0 - 1, xx)
        bad2 = xx < 0
        yy = np.where(bad2, yy - 1, yy)
        xx = np.where(bad2, 0, xx)
        bad3 = yy < 0
        yy = np.where(bad3, 0, yy)
        out = A[yy, xx]
        return np.where(bad3[..., None], const, out)
    CONST_SG = np.array([128, 0, 0], np.int64)
    def sh(dy, dx):
        return fetch(T, dy, dx, CONST_SG)
    c = T
    W_, N_, NW, NE = sh(0, -1), sh(-1, 0), sh(-1, -1), sh(-1, 1)
    WW, NN, NNE, NWW = sh(0, -2), sh(-2, 0), sh(-2, 1), sh(-1, -2)
    pred = _med(W_, N_, NW)
    dh = np.abs(W_ - WW) + np.abs(N_ - NW) + np.abs(NE - N_)
    dv = np.abs(W_ - NW) + np.abs(N_ - NN) + np.abs(NE - NNE)
    Rmap = c - pred
    def rsh(dy, dx):
        return fetch(Rmap, dy, dx, np.zeros(3, np.int64))
    rW, rN, rNW, rNE = rsh(0, -1), rsh(-1, 0), rsh(-1, -1), rsh(-1, 1)
    neigh = [W_, N_, NW, NE, WW, NN]
    cand = np.empty((Hh, Ww, 3, K), np.int64)       # CDF candidates (true G)
    cand_f = np.empty((Hh, Ww, 3, K), np.int64)     # feature candidates
    Gcur = c[..., 0]
    # decoder-known before G decode (amendment 1); modes for ablation
    Gfeat = {"pred": pred[..., 0], "W": W_[..., 0], "N": N_[..., 0],
             "true": Gcur}.get(mincand_mode, pred[..., 0])
    for i, nb in enumerate(neigh):
        cand[..., 0, i] = nb[..., 0] - pred[..., 0]
        cand[..., 1, i] = (nb[..., 1] + nb[..., 0] - Gcur) - pred[..., 1]
        cand[..., 2, i] = (nb[..., 2] + nb[..., 0] - Gcur) - pred[..., 2]
        cand_f[..., 0, i] = cand[..., 0, i]
        cand_f[..., 1, i] = (nb[..., 1] + nb[..., 0] - Gfeat) - pred[..., 1]
        cand_f[..., 2, i] = (nb[..., 2] + nb[..., 0] - Gfeat) - pred[..., 2]
    setsize = np.empty((Hh, Ww, 3), np.int64)
    for ch in range(3):
        sc = np.sort(cand_f[..., ch, :], axis=-1)
        setsize[..., ch] = 1 + (np.diff(sc, axis=-1) != 0).sum(-1)
    mincand = np.abs(cand_f).min(-1)
    if mincand_mode == "zero":
        mincand[..., 1:] = 0
    elif mincand_mode == "cap6":
        mincand[..., 1:] = np.minimum(mincand[..., 1:], 6)
    elif mincand_mode == "cap12":
        mincand[..., 1:] = np.minimum(mincand[..., 1:], 12)
    elif mincand_mode == "half":
        mincand[..., 1:] = mincand[..., 1:] // 2
    # EMA fixed-point: state scale16, decay 154/256, floor shift.
    # ema_h: reset each row, state BEFORE current pixel.
    ema_h = np.zeros((Hh, Ww, 3), np.int64); ema_ha = np.zeros_like(ema_h)
    s = np.zeros((Hh, 3), np.int64); sa = np.zeros_like(s)
    for x in range(Ww):
        ema_h[:, x] = s; ema_ha[:, x] = sa
        r16 = Rmap[:, x] * 16
        s = (154 * s + 102 * r16) >> 8
        sa = (154 * sa + 102 * np.abs(r16)) >> 8
    ema_v = np.zeros((Hh, Ww, 3), np.int64); ema_va = np.zeros_like(ema_v)
    s = np.zeros((Ww, 3), np.int64); sa = np.zeros_like(s)
    for y in range(Hh):
        ema_v[y] = s; ema_va[y] = sa
        r16 = Rmap[y] * 16
        s = (154 * s + 102 * r16) >> 8
        sa = (154 * sa + 102 * np.abs(r16)) >> 8
    act_sum = (np.abs(rW) + np.abs(rN)).sum(-1)  # act = act_sum/3
    Xq = np.empty((Hh, Ww, NF), np.int64)
    def put(j, a, den, clamp=127):
        Xq[..., j] = np.clip(round_div(a * 127, den), -clamp, clamp)
    j = 0
    for ch in range(3):
        for nb in (W_, N_, NW, NE, WW, NN, NNE, NWW):
            put(j, nb[..., ch] - pred[..., ch], 72); j += 1   # /24 *127/3
        for rr in (rW, rN, rNW, rNE):
            put(j, rr[..., ch], 36); j += 1                   # /12
        put(j, np.abs(W_[..., ch] - NW[..., ch]), 72)
        put(j + 1, np.abs(N_[..., ch] - NW[..., ch]), 72)
        put(j + 2, np.abs(NE[..., ch] - N_[..., ch]), 72)
        j += 3
    assert j == 45
    # 45: (predG-127.5)/127.5 = (2predG-255)/255, clip 1.2
    Xq[..., 45] = np.clip(round_div((2 * pred[..., 0] - 255) * 127, 765),
                          -51, 51)
    put(46, pred[..., 1], 384, clamp=85)   # /128 clip2
    put(47, pred[..., 2], 384, clamp=85)
    put(48, act_sum, 108)                  # act/12: sum/36 *127/3
    put(49, np.maximum(np.abs(rW), np.abs(rN)).max(-1), 36)
    put(50, dh[..., 0], 192)               # /64
    put(51, dv[..., 0], 192)
    gapp, _, _ = _gap_pred(W_, N_, NW, NE, WW, NN, NNE)
    for ch in range(3):
        put(52 + ch, gapp[..., ch] - pred[..., ch], 36)
    Xq[..., 55] = np.where(W_[..., 0] == N_[..., 0], 42, 0)
    Xq[..., 56] = np.where(W_[..., 0] == NW[..., 0], 42, 0)
    Xq[..., 57] = np.where(N_[..., 0] == NE[..., 0], 42, 0)
    for ch in range(3):
        # ema value = state/16; /12 -> state*127/(16*36)=state*127/576
        put(58 + ch, ema_h[..., ch], 576)
        put(61 + ch, ema_ha[..., ch], 576)
        put(64 + ch, ema_v[..., ch], 576)
        put(67 + ch, ema_va[..., ch], 576)
    for ch in range(3):
        Xq[..., 70 + ch] = round_div(setsize[..., ch] * 127, 18)  # /6
        put(73 + ch, mincand[..., ch], 36)
    NR = np.clip(np.stack([rW, rN, rNW, rNE], axis=-1), -64, 64)
    Uq = np.empty((Hh, Ww, UD), np.int64)
    Uq[..., 0:3] = np.clip(Rmap * 4, -192, 192)
    Uq[..., 3:6] = np.clip(np.abs(Rmap) * 4, 0, 192)
    Uq[..., 6] = np.clip(round_div(act_sum * 16, 9), 0, 192)
    Uq[..., 7] = np.clip(dh[..., 0], 0, 192)
    Uq[..., 8] = np.clip(dv[..., 0], 0, 192)
    Uq[..., 9] = np.where(W_[..., 0] == N_[..., 0], 64, 0)
    Uq[..., 10] = round_div(setsize[..., 0] * 32, 3)
    Uq[..., 11] = np.clip(round_div(mincand[..., 0] * 16, 3), 0, 192)
    Uq[..., 12] = 0; Uq[..., 12][:, 0] = 64
    Uq[..., 13] = np.clip(round_div(np.abs(Rmap).sum(-1) * 16, 9), 0, 192)
    return dict(Xq=Xq, Uq=Uq, R=Rmap, NR=NR, cand=cand, pred=pred)

# ---------- trunk ----------
def trunk_image(rgb, want_state=False, mincand_mode="pred", fetch_mode="causal"):
    """rgb (H,W,3) -> oadj_q12 (H*W,36) int64, plus feature dict.
    Row-vectorized; per-pixel arithmetic identical to trunk.c."""
    C = consts()
    F = features_int(rgb, mincand_mode, fetch_mode)
    Xq, Uq, R, NR = F["Xq"], F["Uq"], F["R"], F["NR"]
    Hh, Ww = Xq.shape[:2]
    h = np.zeros((Ww, S), np.int64)  # /127 grid, per column
    # Batch the row-independent matmuls (integer acc exact any shape);
    # per-row loop only for state h + a1q (decode is still serial, §6).
    xpart = (requant(Xq.reshape(-1, NF) @ C["W1_q"], C["W1_M"], C["W1_sh"])
             + C["b1_q12"]).reshape(Hh, Ww, H)
    prez_all = (requant(Uq.reshape(-1, UD) @ C["Wz_q"], C["Wz_M"], C["Wz_sh"])
                + C["bz_q12"]).reshape(Hh, Ww, S)
    preu_all = (requant(Uq.reshape(-1, UD) @ C["Wu_q"], C["Wu_M"], C["Wu_sh"])
                + C["bu_q12"]).reshape(Hh, Ww, S)
    a1q_all = np.empty((Hh, Ww, H), np.int64)
    for y in range(Hh):
        pre1 = xpart[y] + requant(h @ C["Wrec_q"], C["Wrec_M"], C["Wrec_sh"])
        a1q_all[y] = np.clip(requant(np.maximum(pre1, 0), C["a1_M"],
                                     C["a1_sh"]), 0, 127)
        z = np.clip(round_div(sig_q20(prez_all[y] << 2), 4096), 0, 256)
        preu = preu_all[y] + round_div(h * C["decay_int"] * 16, 127)
        cand_h = round_div((2 * sig_q20(preu * 8) - Q20) * 127, Q20)
        h = np.clip(round_div((256 - z) * h + z * cand_h, 256), -127, 127)
    pre2 = (requant(a1q_all.reshape(-1, H) @ C["W2_q"], C["W2_M"], C["W2_sh"])
            + C["b2_q12"])
    a2q = np.clip(requant(np.maximum(pre2, 0), C["a2_M"], C["a2_sh"]), 0, 127)
    out = requant(a2q @ C["W3_q"], C["W3_M"], C["W3_sh"]) + C["b3_q12"]
    oadj = out.copy()
    shift = np.einsum('nck,ck->nc', NR.reshape(-1, 3, 4), C["lin_int"]) * 8
    for ch in range(3):
        oadj[:, ch * 12] += shift[:, ch]
        oadj[:, ch * 12 + 2] += shift[:, ch]
    Rf = R.reshape(-1, 3)
    t0 = tanh_q12_of_R_over_6(Rf[:, 0]); t1 = tanh_q12_of_R_over_6(Rf[:, 1])
    m0 = np.minimum(np.abs(Rf[:, 0]), 32); m1 = np.minimum(np.abs(Rf[:, 1]), 32)
    e = C["extra_int"]
    dmu1 = round_div(e[0] * t0, 64); dls1 = e[1] * m0 * 2
    dmu2 = round_div(e[2] * t0 + e[3] * t1, 64)
    dls2 = e[4] * m0 * 2 + e[5] * m1 * 2
    oadj[:, 12] += dmu1; oadj[:, 14] += dmu1
    oadj[:, 13] += dls1; oadj[:, 15] += dls1
    oadj[:, 24] += dmu2; oadj[:, 26] += dmu2
    oadj[:, 25] += dls2; oadj[:, 27] += dls2
    rows = [oadj]
    oadj = np.concatenate(rows)
    if want_state:
        return oadj, F, h
    return oadj, F
