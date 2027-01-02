#!/usr/bin/env python3
"""Integer eval for causal host (work-learn8): blockwise integer trunk
(arithmetic identical to work-learn5 trunk_int.trunk_image, bounded
memory for full-frame broad items) + integer CDF/set bits via C
helper (eval_bits.c) or Python reference (small images, validation).
Creator: Joshua Garrett Watts / Holowatts. See PRECOMMIT.md."""
import os, sys, json, math, bisect, subprocess
import numpy as np
HP = os.path.expanduser("~/workspace/holopress")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HP, "work-learn4"))
sys.path.insert(0, os.path.join(HP, "work-v3int"))
import trunk_int as ti
from trunk_int import round_div, requant, sig_q20, tanh_q12_of_R_over_6, \
    _med, _gap_pred, NF, H, S, UD, K
TOT = 65536
COL = [1, 0, 2]  # trunk ch G,R|G,B|G codes values G,R,B
BLOCK = 64

def _fetch_block(A, y0, yy0, xx0, dy, dx, const):
    """A full image (H,W,3); yy0/xx0 block coords (global y, x)."""
    Hh, Ww = A.shape[:2]
    yy = np.clip(yy0 + dy, 0, Hh - 1)
    xx = np.clip(xx0 + dx, 0, Ww - 1)
    bad = (yy == yy0) & (xx >= xx0)
    xx = np.where(bad, xx0 - 1, xx)
    bad2 = xx < 0
    yy = np.where(bad2, yy - 1, yy)
    xx = np.where(bad2, 0, xx)
    bad3 = yy < 0
    yy = np.where(bad3, 0, yy)
    out = A[yy, xx].astype(np.int64)
    return np.where(bad3[..., None], const, out)

def trunk_blocks(rgb, block=BLOCK):
    """Yield (oadj_q12 (n,36) int64, cand (n,3,6), R (n,3), rgb (n,3))
    per row block. Identical arithmetic to ti.trunk_image."""
    C = ti.consts()
    rgb = np.asarray(rgb)
    Hh, Ww = rgb.shape[:2]
    r, g, b = (rgb[..., i].astype(np.int64) for i in range(3))
    T = np.stack([g, r - g, b - g], axis=-1)
    CONST_SG = np.array([128, 0, 0], np.int64)
    # pass 1: pred/Rmap full (int16 storage)
    pred_all = np.empty((Hh, Ww, 3), np.int16)
    Rmap_all = np.empty((Hh, Ww, 3), np.int16)
    for y0 in range(0, Hh, block):
        y1 = min(Hh, y0 + block)
        yy0, xx0 = np.indices((y1 - y0, Ww)); yy0 = yy0 + y0
        W_ = _fetch_block(T, y0, yy0, xx0, 0, -1, CONST_SG)
        N_ = _fetch_block(T, y0, yy0, xx0, -1, 0, CONST_SG)
        NW = _fetch_block(T, y0, yy0, xx0, -1, -1, CONST_SG)
        pred = _med(W_, N_, NW)
        pred_all[y0:y1] = pred
        Rmap_all[y0:y1] = T[y0:y1] - pred
    h = np.zeros((Ww, S), np.int64)
    ema_vs = np.zeros((Ww, 3), np.int64); ema_vsa = np.zeros_like(ema_vs)
    for y0 in range(0, Hh, block):
        y1 = min(Hh, y0 + block); bh = y1 - y0
        yy0, xx0 = np.indices((bh, Ww)); yy0 = yy0 + y0
        def sh(dy, dx):
            return _fetch_block(T, y0, yy0, xx0, dy, dx, CONST_SG)
        def rsh(dy, dx):
            return _fetch_block(Rmap_all, y0, yy0, xx0, dy, dx,
                                np.zeros(3, np.int64))
        W_, N_, NW, NE = sh(0, -1), sh(-1, 0), sh(-1, -1), sh(-1, 1)
        WW, NN, NNE, NWW = sh(0, -2), sh(-2, 0), sh(-2, 1), sh(-1, -2)
        pred = pred_all[y0:y1].astype(np.int64)
        dh = np.abs(W_ - WW) + np.abs(N_ - NW) + np.abs(NE - N_)
        dv = np.abs(W_ - NW) + np.abs(N_ - NN) + np.abs(NE - NNE)
        Rmap = Rmap_all[y0:y1].astype(np.int64)
        rW, rN, rNW, rNE = rsh(0, -1), rsh(-1, 0), rsh(-1, -1), rsh(-1, 1)
        neigh = [W_, N_, NW, NE, WW, NN]
        cand = np.empty((bh, Ww, 3, K), np.int64)
        cand_f = np.empty((bh, Ww, 3, K), np.int64)
        Gcur = T[y0:y1, :, 0]; Gfeat = pred[..., 0]
        for i, nb in enumerate(neigh):
            cand[..., 0, i] = nb[..., 0] - pred[..., 0]
            cand[..., 1, i] = (nb[..., 1] + nb[..., 0] - Gcur) - pred[..., 1]
            cand[..., 2, i] = (nb[..., 2] + nb[..., 0] - Gcur) - pred[..., 2]
            cand_f[..., 0, i] = cand[..., 0, i]
            cand_f[..., 1, i] = (nb[..., 1] + nb[..., 0] - Gfeat) - pred[..., 1]
            cand_f[..., 2, i] = (nb[..., 2] + nb[..., 0] - Gfeat) - pred[..., 2]
        setsize = np.empty((bh, Ww, 3), np.int64)
        for ch in range(3):
            sc = np.sort(cand_f[..., ch, :], axis=-1)
            setsize[..., ch] = 1 + (np.diff(sc, axis=-1) != 0).sum(-1)
        mincand = np.abs(cand_f).min(-1)
        ema_h = np.zeros((bh, Ww, 3), np.int64); ema_ha = np.zeros_like(ema_h)
        s = np.zeros((bh, 3), np.int64); sa = np.zeros_like(s)
        for x in range(Ww):
            ema_h[:, x] = s; ema_ha[:, x] = sa
            r16 = Rmap[:, x] * 16
            s = (154 * s + 102 * r16) >> 8
            sa = (154 * sa + 102 * np.abs(r16)) >> 8
        ema_v = np.zeros((bh, Ww, 3), np.int64); ema_va = np.zeros_like(ema_v)
        for yy in range(bh):
            ema_v[yy] = ema_vs; ema_va[yy] = ema_vsa
            r16 = Rmap[yy] * 16
            ema_vs = (154 * ema_vs + 102 * r16) >> 8
            ema_vsa = (154 * ema_vsa + 102 * np.abs(r16)) >> 8
        act_sum = (np.abs(rW) + np.abs(rN)).sum(-1)
        Xq = np.empty((bh, Ww, NF), np.int64)
        def put(j, a, den, clamp=127):
            Xq[..., j] = np.clip(round_div(a * 127, den), -clamp, clamp)
        j = 0
        for ch in range(3):
            for nb in (W_, N_, NW, NE, WW, NN, NNE, NWW):
                put(j, nb[..., ch] - pred[..., ch], 72); j += 1
            for rr in (rW, rN, rNW, rNE):
                put(j, rr[..., ch], 36); j += 1
            put(j, np.abs(W_[..., ch] - NW[..., ch]), 72)
            put(j + 1, np.abs(N_[..., ch] - NW[..., ch]), 72)
            put(j + 2, np.abs(NE[..., ch] - N_[..., ch]), 72)
            j += 3
        Xq[..., 45] = np.clip(round_div((2 * pred[..., 0] - 255) * 127, 765),
                              -51, 51)
        put(46, pred[..., 1], 384, clamp=85)
        put(47, pred[..., 2], 384, clamp=85)
        put(48, act_sum, 108)
        put(49, np.maximum(np.abs(rW), np.abs(rN)).max(-1), 36)
        put(50, dh[..., 0], 192)
        put(51, dv[..., 0], 192)
        gapp, _, _ = _gap_pred(W_, N_, NW, NE, WW, NN, NNE)
        for ch in range(3):
            put(52 + ch, gapp[..., ch] - pred[..., ch], 36)
        Xq[..., 55] = np.where(W_[..., 0] == N_[..., 0], 42, 0)
        Xq[..., 56] = np.where(W_[..., 0] == NW[..., 0], 42, 0)
        Xq[..., 57] = np.where(N_[..., 0] == NE[..., 0], 42, 0)
        for ch in range(3):
            put(58 + ch, ema_h[..., ch], 576)
            put(61 + ch, ema_ha[..., ch], 576)
            put(64 + ch, ema_v[..., ch], 576)
            put(67 + ch, ema_va[..., ch], 576)
        for ch in range(3):
            Xq[..., 70 + ch] = round_div(setsize[..., ch] * 127, 18)
            put(73 + ch, mincand[..., ch], 36)
        NR = np.clip(np.stack([rW, rN, rNW, rNE], axis=-1), -64, 64)
        Uq = np.empty((bh, Ww, UD), np.int64)
        Uq[..., 0:3] = np.clip(Rmap * 4, -192, 192)
        Uq[..., 3:6] = np.clip(np.abs(Rmap) * 4, 0, 192)
        Uq[..., 6] = np.clip(round_div(act_sum * 16, 9), 0, 192)
        Uq[..., 7] = np.clip(dh[..., 0], 0, 192)
        Uq[..., 8] = np.clip(dv[..., 0], 0, 192)
        Uq[..., 9] = np.where(W_[..., 0] == N_[..., 0], 64, 0)
        Uq[..., 10] = round_div(setsize[..., 0] * 32, 3)
        Uq[..., 11] = np.clip(round_div(mincand[..., 0] * 16, 3), 0, 192)
        Uq[..., 12] = 0
        if y0 == 0:
            pass
        Uq[:, 0, 12] = 64  # x==0 every row (proto3 U12)
        Uq[..., 13] = np.clip(round_div(np.abs(Rmap).sum(-1) * 16, 9), 0, 192)
        # trunk
        xpart = (requant(Xq.reshape(-1, NF) @ C["W1_q"], C["W1_M"], C["W1_sh"])
                 + C["b1_q12"]).reshape(bh, Ww, H)
        prez_all = (requant(Uq.reshape(-1, UD) @ C["Wz_q"], C["Wz_M"],
                            C["Wz_sh"]) + C["bz_q12"]).reshape(bh, Ww, S)
        preu_all = (requant(Uq.reshape(-1, UD) @ C["Wu_q"], C["Wu_M"],
                            C["Wu_sh"]) + C["bu_q12"]).reshape(bh, Ww, S)
        a1q_all = np.empty((bh, Ww, H), np.int64)
        for yy in range(bh):
            pre1 = xpart[yy] + requant(h @ C["Wrec_q"], C["Wrec_M"],
                                       C["Wrec_sh"])
            a1q_all[yy] = np.clip(requant(np.maximum(pre1, 0), C["a1_M"],
                                          C["a1_sh"]), 0, 127)
            z = np.clip(round_div(sig_q20(prez_all[yy] << 2), 4096), 0, 256)
            preu = preu_all[yy] + round_div(h * C["decay_int"] * 16, 127)
            cand_h = round_div((2 * sig_q20(preu * 8) - (1 << 20)) * 127,
                               1 << 20)
            h = np.clip(round_div((256 - z) * h + z * cand_h, 256),
                        -127, 127)
        pre2 = (requant(a1q_all.reshape(-1, H) @ C["W2_q"], C["W2_M"],
                        C["W2_sh"]) + C["b2_q12"])
        a2q = np.clip(requant(np.maximum(pre2, 0), C["a2_M"], C["a2_sh"]),
                      0, 127)
        out = requant(a2q @ C["W3_q"], C["W3_M"], C["W3_sh"]) + C["b3_q12"]
        oadj = out.copy()
        shift = np.einsum('nck,ck->nc', NR.reshape(-1, 3, 4),
                          C["lin_int"]) * 8
        for ch in range(3):
            oadj[:, ch * 12] += shift[:, ch]
            oadj[:, ch * 12 + 2] += shift[:, ch]
        Rf = Rmap.reshape(-1, 3)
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
        yield (oadj, cand.reshape(-1, 3, K), Rf,
               np.asarray(rgb[y0:y1]).reshape(-1, 3).astype(np.int64))

REC = np.dtype([("oadj", "<i4", (36,)), ("cand", "<i2", (18,)),
                ("R", "<i2", (3,)), ("rgb", "u1", (3,)), ("pad", "u1", (3,))])
assert REC.itemsize == 192, REC.itemsize

def eval_image_c(rgb, exe=None):
    """Integer bits via C helper over pipe. Returns dict totals."""
    exe = exe or os.path.join(HERE, "eval_bits")
    Hh, Ww = rgb.shape[:2]; N = Hh * Ww
    p = subprocess.Popen([exe], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE)
    try:
        for oadj, cand, R, flat in trunk_blocks(rgb):
            rec = np.empty(len(flat), REC)
            rec["oadj"] = oadj.astype(np.int32)
            rec["cand"] = cand.reshape(-1, 18).astype(np.int16)
            rec["R"] = R.astype(np.int16)
            rec["rgb"] = flat.astype(np.uint8)
            p.stdin.write(rec.tobytes())
        p.stdin.close()
        out = p.stdout.read().decode()
        p.wait()
    except Exception:
        p.kill(); raise
    assert p.returncode == 0, out
    d = json.loads(out)
    d["N"] = N
    return finish(d)

def finish(d):
    """Add header/switch accounting (work-learn5 convention)."""
    gr = d["bits_ch"][0] + d["bits_ch"][1]
    d["total_none"] = gr + d["b_none"]
    d["total_exact"] = gr + d["b_exact"] + 8.0
    d["total_coarse"] = gr + d["b_coarse"] + 8.0
    best_mode, best = "none", d["total_none"]
    for mode in ("exact", "coarse"):
        tb = d["total_" + mode]
        if tb <= 0.99 * d["total_none"] and tb < best:
            best_mode, best = mode, tb
    d["switched"] = best; d["switched_mode"] = best_mode
    return d

def eval_image_py(rgb):
    """Python reference integer eval (small images only)."""
    import cdf_int as ci
    import intset
    from cdf_point import freq_bits
    Hh, Ww = rgb.shape[:2]; N = Hh * Ww
    oadj_l, cand_l, R_l, flat_l = [], [], [], []
    for oadj, cand, R, flat in trunk_blocks(rgb):
        oadj_l.append(oadj); cand_l.append(cand); R_l.append(R); flat_l.append(flat)
    oadj = np.concatenate(oadj_l); cand = np.concatenate(cand_l)
    R = np.concatenate(R_l); flat = np.concatenate(flat_l)
    bits_ch = []
    for ch in range(2):
        v = flat[:, COL[ch]]
        bits, _ = freq_bits(oadj[:, ch * 12:(ch + 1) * 12], cand[:, ch],
                            R[:, ch] - v, v, tot=TOT)
        bits_ch.append(bits)
    o = oadj[:, 24:36]; rminB = R[:, 2] - flat[:, 2]
    res = {}
    for mode in ("exact", "coarse"):
        b_none = 0.0; b_set = 0.0; applied = hits = 0
        st = intset.SetState(mode)
        for i0 in range(0, N, 32768):
            i1 = min(N, i0 + 32768); sl = slice(i0, i1)
            cdf_B = ci.cdf_all_vec(o[sl, 0], o[sl, 1], o[sl, 2], o[sl, 3],
                                   o[sl, 4], o[sl, 5], o[sl, 6:12],
                                   cand[sl, 2], rminB[sl], tot=TOT)
            ar = np.arange(i1 - i0)
            freqB = cdf_B[ar, flat[sl, 2] + 1] - cdf_B[ar, flat[sl, 2]]
            if mode == "exact":
                b_none += float(-np.log2(freqB / TOT).sum())
            for ii in range(i1 - i0):
                Rv, Gv, Bv = (int(flat[i0 + ii, 0]), int(flat[i0 + ii, 1]),
                              int(flat[i0 + ii, 2]))
                cdf = cdf_B[ii]
                V = st.lookup(Rv, Gv)
                if V is None:
                    b_set -= math.log2(int(cdf[Bv + 1] - cdf[Bv]) / TOT)
                else:
                    freqs = [int(cdf[v + 1] - cdf[v]) for v in V]
                    pv = sum(freqs)
                    ctx = intset.nv_bucket(len(V)) * 4 + \
                        intset.pv_bucket(pv, TOT)
                    applied += 1
                    iB = bisect.bisect_left(V, Bv)
                    hit = iB < len(V) and V[iB] == Bv
                    e_q = st.eps[ctx]
                    if hit:
                        hits += 1
                        b_set -= math.log2((intset.EPS_SCALE - e_q) /
                                           intset.EPS_SCALE)
                        b_set -= math.log2(freqs[iB] / pv)
                    else:
                        b_set -= math.log2(e_q / intset.EPS_SCALE)
                        b_set -= math.log2(int(cdf[Bv + 1] - cdf[Bv]) /
                                           (TOT - pv))
                    st.eps[ctx] = intset.eps_update(e_q, 0 if hit else 1)
                st.insert(Rv, Gv, Bv)
        res[mode] = (b_set, applied, hits, len(st.sets))
        if mode == "exact":
            res["b_none"] = b_none
    bits_ch.append(res["b_none"])
    d = dict(N=N, bits_ch=bits_ch, b_none=res["b_none"],
             b_exact=res["exact"][0], b_coarse=res["coarse"][0],
             exact_applied=res["exact"][1], exact_hits=res["exact"][2],
             exact_keys=res["exact"][3], coarse_applied=res["coarse"][1],
             coarse_hits=res["coarse"][2], coarse_keys=res["coarse"][3])
    return finish(d)
