#!/usr/bin/env python3
"""Pointwise CDF_at(k) vectorized over pixels (work-learn4 evaluator
arithmetic, boundary-only). Creator: Joshua Garrett Watts / Holowatts.
Must equal cdf_int.cdf_all_vec materialization exactly (tested)."""
import os, sys
import numpy as np
HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.join(HP, "work-learn4"))
import cdf_int as ci

def cdf_at_vec(oadj_ch_q12, cand, rmin, k, tot=65536, chunk=16384):
    """oadj_ch_q12 (N,12) int64 Q12 params for one channel; cand (N,6);
    rmin (N,); k (N,) boundary 0..256. Returns CDF_at(k) (N,) int64."""
    N = len(rmin)
    out = np.empty(N, dtype=np.int64)
    for i0 in range(0, N, chunk):
        i1 = min(N, i0 + chunk); sl = slice(i0, i1)
        o = oadj_ch_q12[sl]
        mu1 = np.clip(o[:, 0], -262144, 262144)
        mu2 = np.clip(o[:, 2], -262144, 262144)
        inv1 = ci._inv_s_q24_vec(o[:, 1]); inv2 = ci._inv_s_q24_vec(o[:, 3])
        w = ci._sig_q20_vec(np.clip(o[:, 4], -49152, 49152) << 2)
        sa = ci._sig_q20_vec(np.clip(o[:, 5], -49152, 49152) << 2)
        a = (9 * sa + 5) // 10
        wl = np.clip(o[:, 6:12], -524288, 524287)
        e = ci._exp_q20_vec(wl - wl.max(-1, keepdims=True))
        wv = (e * ((1 << 40) // e.sum(-1, keepdims=True))) >> 20
        bj = cand[sl].astype(np.int64) - rmin[sl].astype(np.int64)[:, None]
        rm = rmin[sl].astype(np.int64)
        def mix_cdf(x_q12):
            s1 = ci._sig_q20_vec(ci._round_shift_vec((x_q12 - mu1) * inv1, 22))
            s2 = ci._sig_q20_vec(ci._round_shift_vec((x_q12 - mu2) * inv2, 22))
            return (w * s1 + (ci.Q20 - w) * s2 + ci.Q20 // 2) >> 20
        mix_lo = mix_cdf(rm * 4096 - 2048)
        def num_q20(b):
            mix = mix_cdf((rm + b) * 4096 + 2048)
            dmix = np.maximum(mix - mix_lo, 0)
            nb = (wv * ((bj >= 0) & (bj <= b[:, None]))).sum(-1)
            return ((((ci.Q20 - a) * dmix + ci.Q20 // 2) >> 20)
                    + ((a * nb + ci.Q20 // 2) >> 20) + (b + 1) * 16)
        denom = num_q20(np.full(i1 - i0, 255, np.int64))
        recip = (1 << 40) // denom
        kk = k[sl].astype(np.int64)
        b = np.clip(kk - 1, 0, 255)
        f = np.minimum((num_q20(b) * recip) >> 20, ci.Q20)
        val = kk + (((tot - 256) * f) >> 20)
        out[sl] = np.where(kk <= 0, 0, np.where(kk >= 256, tot, val))
    return out

def freq_bits(oadj_ch_q12, cand, rmin, v, tot=65536):
    """Ideal bits sum for values v (N,) under pointwise CDF."""
    hi = cdf_at_vec(oadj_ch_q12, cand, rmin, v + 1, tot)
    lo = cdf_at_vec(oadj_ch_q12, cand, rmin, v, tot)
    freq = hi - lo
    assert (freq >= 1).all()
    return float(-np.log2(freq / tot).sum()), freq
