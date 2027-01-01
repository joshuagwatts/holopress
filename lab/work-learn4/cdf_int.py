#!/usr/bin/env python3
"""HoloPress learned lane C: trunk fixed-point CDF evaluator prototype.
Creator: Joshua Garrett Watts / Holowatts. Spec: SPEC_TRUNK_CDF.md.
Integer-only evaluator: integer mixture params -> CDF boundary values
TOT=32768 (work-v3int interface). Float appears ONLY in (a) generating
the normative constant tables from the spec formulas and (b) converting
current int-sim float oadj to the integer interface for tax measurement.
"""
import hashlib, math
import numpy as np

TOT = 32768
Q20 = 1 << 20
# interface grids
MU_Q, MU_CLIP = 4096, 64          # Q12, clip [-64,64]
LS_Q, LS_LO, LS_HI = 4096, -6144, 20480   # Q12, clip [-1.5,5]
LOGIT_Q, LOGIT_CLIP = 4096, 49152  # Q12; w/a logits clip [-12,12] (sigmoid saturates)
WV_LOGIT_CLIP = 524287             # Q12 range [-128,128); softmax diffs preserved, exp clips at -16

def _round_half_away(x):
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)

# ---- normative tables (generated once from spec formulas; shipped constants)
# SIG_LUT[i] = round(sigmoid(-16 + i/64) * 2^20), i=0..2048
SIG_LUT = np.array([_round_half_away(Q20 / (1.0 + math.exp(-(-16.0 + i / 64.0))))
                    for i in range(2049)], dtype=np.int64)
# EXP_LUT[i] = round(exp(-16 + i/128) * 2^20), i=0..2048  (arg in [-16,0])
EXP_LUT = np.array([_round_half_away(Q20 * math.exp(-16.0 + i / 128.0))
                    for i in range(2049)], dtype=np.int64)
# INV_S_LUT[j] = round(exp(-(j-384)/256) * 2^24), j=0..1665
#   covers ls_q8 = -384..1281 (ls in [-1.5, 5.0039]); interp on ls_q10 low bits
INV_S_LUT = np.array([_round_half_away((1 << 24) * math.exp(-(j - 384) / 256.0))
                      for j in range(1666)], dtype=np.int64)

def tables_hash():
    h = hashlib.sha256()
    for t in (SIG_LUT, EXP_LUT, INV_S_LUT):
        h.update(t.astype('<u4').tobytes())
    return h.hexdigest()

# ---- scalar integer primitives (reference; C mirrors these exactly)
def sig_q20(t_q14):
    """sigmoid(t) Q20, t Q14 clamped to [-16,16], LUT step 1/64 + linear interp."""
    if t_q14 <= -262144:
        return int(SIG_LUT[0])
    if t_q14 >= 262144:
        return int(SIG_LUT[2048])
    u = t_q14 + 262144            # 0..524288, step 1/64 = 256 Q14 units
    i = u >> 8
    f = u & 255
    a = int(SIG_LUT[i]); b = int(SIG_LUT[i + 1])
    return a + (((b - a) * f + 128) >> 8)

def exp_q20(d_q12):
    """exp(d) Q20 for d<=0 Q12; d<-16 -> 0 (exp(-16)=0.12 Q20 ulp)."""
    if d_q12 <= -65536:
        return 0
    if d_q12 >= 0:
        return Q20
    u = d_q12 + 65536             # 0..65536, LUT step 1/128 = 32 Q12 units
    i = u >> 5
    f = u & 31
    a = int(EXP_LUT[i]); b = int(EXP_LUT[i + 1])
    return a + (((b - a) * f + 16) >> 5) if f else a

def inv_s_q24(ls_q12):
    """exp(-ls) Q24, ls Q12 clipped [-6144,20480], table on ls_q8 + interp."""
    ls = min(max(ls_q12, LS_LO), LS_HI)
    hi = ls >> 4                  # floor(ls/16) = ls_q8 floor; ls>=-6144 -> hi>=-384
    lo = ls - (hi << 4)           # 0..15
    j = hi + 384
    a = int(INV_S_LUT[j]); b = int(INV_S_LUT[j + 1])
    return a + (((b - a) * lo + 8) >> 4) if lo else a

def _round_shift(v, sh):
    """round(v / 2^sh), half away from zero, exact integer."""
    if v >= 0:
        return (v + (1 << (sh - 1))) >> sh
    return -((-v + (1 << (sh - 1))) >> sh)

class ChanParams:
    """Precomputed per pixel/channel integer state (decoder/encoder identical)."""
    __slots__ = ("mu1", "mu2", "inv1", "inv2", "w", "a", "wv", "cand",
                 "rmin", "mix_lo", "nb_cum_at", "recip", "denom_q", "tot", "sat1", "sat2")
    def __init__(self, mu1_q12, ls1_q12, mu2_q12, ls2_q12,
                 w_logit_q12, a_logit_q12, wv_logits_q12, cand, rmin, tot=TOT):
        self.tot = tot
        self.mu1 = min(max(mu1_q12, -262144), 262144)
        self.mu2 = min(max(mu2_q12, -262144), 262144)
        self.inv1 = inv_s_q24(ls1_q12)
        self.inv2 = inv_s_q24(ls2_q12)
        self.w = sig_q20(min(max(w_logit_q12, -LOGIT_CLIP), LOGIT_CLIP) << 2)
        sa = sig_q20(min(max(a_logit_q12, -LOGIT_CLIP), LOGIT_CLIP) << 2)
        self.a = (9 * sa + 5) // 10                 # a = 0.9*sigmoid, Q20
        wl = [min(max(int(v), -WV_LOGIT_CLIP - 1), WV_LOGIT_CLIP) for v in wv_logits_q12]
        mx = max(wl)
        e = [exp_q20(v - mx) for v in wl]
        E = sum(e)
        recip_e = (1 << 40) // E
        self.wv = [(v * recip_e) >> 20 for v in e]       # Q20, sum ~Q20
        self.sat1 = ((1 << 40) + self.inv1 - 1) // self.inv1
        self.sat2 = ((1 << 40) + self.inv2 - 1) // self.inv2
        self.cand = [int(c) for c in cand]
        self.rmin = int(rmin)
        # neighbor cumulative mass by value index: nb_cum_at[b] for b in cand set
        self.nb_cum_at = {}
        acc = 0
        pts = sorted((c - self.rmin, self.wv[j]) for j, c in enumerate(self.cand)
                     if 0 <= c - self.rmin <= 255)
        for bj, wj in pts:
            acc += wj
            self.nb_cum_at[bj] = acc
        self.mix_lo = self._mix_cdf_q20(self.rmin * 4096 - 2048)
        num255 = self._num_q20(255)
        self.denom_q = num255
        assert self.denom_q >= 4096, self.denom_q   # floor term 256/65536 Q20
        self.recip = (1 << 40) // self.denom_q

    def _sig_comp(self, x_q12, mu_q12, inv_q24, sat):
        dx = x_q12 - mu_q12
        if dx >= sat:
            return Q20
        if dx <= -sat:
            return 0
        t_q14 = _round_shift(dx * inv_q24, 22)
        return sig_q20(t_q14)

    def _mix_cdf_q20(self, x_q12):
        s1 = self._sig_comp(x_q12, self.mu1, self.inv1, self.sat1)
        s2 = self._sig_comp(x_q12, self.mu2, self.inv2, self.sat2)
        return (self.w * s1 + (Q20 - self.w) * s2 + (Q20 // 2)) >> 20

    def _nb_q20(self, b):
        # sum of wv for in-alphabet candidates with value index <= b
        acc = 0
        for bj, cum in self.nb_cum_at.items():
            if bj <= b:
                acc = max(acc, cum)
        return acc

    def _num_q20(self, b):
        """Numerator of F(b), Q20: (1-a)(mix(x_b)-mix_lo) + a*nb(b) + (b+1)/65536."""
        mix = self._mix_cdf_q20((self.rmin + b) * 4096 + 2048)
        dmix = mix - self.mix_lo
        if dmix < 0:
            dmix = 0
        t1 = ((Q20 - self.a) * dmix + Q20 // 2) >> 20
        t2 = (self.a * self._nb_q20(b) + Q20 // 2) >> 20
        return t1 + t2 + (b + 1) * 16

    def cdf_at(self, k):
        """CDF boundary k in 0..256 -> uint16 TOT=32768. Pointwise, exact."""
        if k <= 0:
            return 0
        if k >= 256:
            return self.tot
        b = k - 1
        f_q20 = (self._num_q20(b) * self.recip) >> 20
        if f_q20 > Q20:
            f_q20 = Q20
        return k + (((self.tot - 256) * f_q20) >> 20)

    def cdf_all(self):
        return [self.cdf_at(k) for k in range(257)]

# ---- vectorized integer evaluator (numpy int64; must equal scalar exactly)
def _sig_q20_vec(t_q14):
    t = np.clip(t_q14, -262144, 262143)
    u = t + 262144
    i = (u >> 8).astype(np.int64)
    f = u & 255
    a = SIG_LUT[i]; b = SIG_LUT[i + 1]
    out = a + (((b - a) * f + 128) >> 8)
    out = np.where(t_q14 >= 262144, SIG_LUT[2048], out)
    out = np.where(t_q14 <= -262144, SIG_LUT[0], out)
    return out

def _exp_q20_vec(d_q12):
    d = np.clip(d_q12, -65535, -1)
    u = d + 65536
    i = (u >> 5).astype(np.int64)
    f = u & 31
    a = EXP_LUT[i]; b = EXP_LUT[i + 1]
    out = np.where(f == 0, a, a + (((b - a) * f + 16) >> 5))
    out = np.where(d_q12 <= -65536, 0, out)
    out = np.where(d_q12 >= 0, Q20, out)
    return out

def _inv_s_q24_vec(ls_q12):
    ls = np.clip(ls_q12, LS_LO, LS_HI).astype(np.int64)
    hi = ls >> 4
    lo = ls - (hi << 4)
    j = hi + 384
    a = INV_S_LUT[j]; b = INV_S_LUT[j + 1]
    return np.where(lo == 0, a, a + (((b - a) * lo + 8) >> 4))

def _round_shift_vec(v, sh):
    half = 1 << (sh - 1)
    return np.where(v >= 0, (v + half) >> sh, -((-v + half) >> sh))

def f_q20_vec(mu1, ls1, mu2, ls2, w_logit, a_logit, wv_logits, cand, rmin,
              chunk=8192):
    """F(b) Q20 for b=0..255, (N,256) int64. CDF for any TOT derives from this."""
    N = len(rmin)
    out = np.empty((N, 256), dtype=np.int64)
    b = np.arange(256, dtype=np.int64)
    for i0 in range(0, N, chunk):
        i1 = min(N, i0 + chunk); sl = slice(i0, i1); n = i1 - i0
        mu1c = np.clip(mu1[sl].astype(np.int64), -262144, 262144)
        mu2c = np.clip(mu2[sl].astype(np.int64), -262144, 262144)
        inv1 = _inv_s_q24_vec(ls1[sl]); inv2 = _inv_s_q24_vec(ls2[sl])
        w = _sig_q20_vec(np.clip(w_logit[sl].astype(np.int64), -LOGIT_CLIP, LOGIT_CLIP) << 2)
        sa = _sig_q20_vec(np.clip(a_logit[sl].astype(np.int64), -LOGIT_CLIP, LOGIT_CLIP) << 2)
        a = (9 * sa + 5) // 10
        wl = np.clip(wv_logits[sl].astype(np.int64), -WV_LOGIT_CLIP - 1, WV_LOGIT_CLIP)
        e = _exp_q20_vec(wl - wl.max(-1, keepdims=True))
        E = e.sum(-1, keepdims=True)
        wv = (e * ((1 << 40) // E)) >> 20                  # (n,6) Q20
        bj = cand[sl].astype(np.int64) - rmin[sl].astype(np.int64)[:, None]
        nb = np.zeros((n, 256), dtype=np.int64)
        for j in range(6):
            valid = (bj[:, j] >= 0) & (bj[:, j] <= 255)
            add = np.zeros((n, 257), dtype=np.int64)
            rows = np.nonzero(valid)[0]
            add[rows, bj[rows, j]] += wv[rows, j]
            nb += np.cumsum(add, axis=1)[:, :256]
        def mix_cdf(x_q12):  # x_q12 (n,256) or (n,)
            if x_q12.ndim == 2:
                s1 = _sig_q20_vec(_round_shift_vec((x_q12 - mu1c[:, None]) * inv1[:, None], 22))
                s2 = _sig_q20_vec(_round_shift_vec((x_q12 - mu2c[:, None]) * inv2[:, None], 22))
                return (w[:, None] * s1 + (Q20 - w[:, None]) * s2 + Q20 // 2) >> 20
            s1 = _sig_q20_vec(_round_shift_vec((x_q12 - mu1c) * inv1, 22))
            s2 = _sig_q20_vec(_round_shift_vec((x_q12 - mu2c) * inv2, 22))
            return (w * s1 + (Q20 - w) * s2 + Q20 // 2) >> 20
        x = (rmin[sl].astype(np.int64)[:, None] + b[None, :]) * 4096 + 2048
        mix = mix_cdf(x)
        mix_lo = mix_cdf(rmin[sl].astype(np.int64) * 4096 - 2048)
        dmix = np.maximum(mix - mix_lo[:, None], 0)
        num = ((((Q20 - a[:, None]) * dmix + Q20 // 2) >> 20)
               + ((a[:, None] * nb + Q20 // 2) >> 20)
               + (b[None, :] + 1) * 16)
        denom = num[:, 255]
        assert (denom >= 4096).all()
        recip = (1 << 40) // denom
        out[sl] = np.minimum((num * recip[:, None]) >> 20, Q20)
    return out

def cdf_from_f_q20(f_q20, tot=TOT):
    """(N,256) F Q20 -> CDF (N,257) int64, spec quantization rule."""
    n = f_q20.shape[0]
    cdf = np.empty((n, 257), dtype=np.int64)
    cdf[:, 0] = 0
    cdf[:, 1:256] = np.arange(1, 256)[None, :] + (((tot - 256) * f_q20[:, :255]) >> 20)
    cdf[:, 256] = tot
    return cdf

def cdf_all_vec(mu1, ls1, mu2, ls2, w_logit, a_logit, wv_logits, cand, rmin,
                chunk=8192, tot=TOT):
    """All inputs integer arrays: scalars-per-pixel (N,), wv_logits/cand (N,6).
    Returns CDF (N,257) int64. Chunked to bound memory."""
    return cdf_from_f_q20(
        f_q20_vec(mu1, ls1, mu2, ls2, w_logit, a_logit, wv_logits, cand, rmin,
                  chunk=chunk), tot=tot)

# ---- conversion from int-sim float oadj (tax measurement only)
def oadj_to_int_params(oadj_ch):
    """oadj_ch (N,12) float64 -> dict of integer param arrays (spec grids)."""
    def q(x, scale, lo, hi):
        v = np.clip(x, lo, hi) * scale
        return np.where(v >= 0, np.floor(v + 0.5), -np.floor(-v + 0.5)).astype(np.int64)
    return dict(
        mu1=q(oadj_ch[:, 0], MU_Q, -64, 64), ls1=q(oadj_ch[:, 1], LS_Q, -1.5, 5.0),
        mu2=q(oadj_ch[:, 2], MU_Q, -64, 64), ls2=q(oadj_ch[:, 3], LS_Q, -1.5, 5.0),
        w_logit=q(oadj_ch[:, 4], LOGIT_Q, -12, 12),
        a_logit=q(oadj_ch[:, 5], LOGIT_Q, -12, 12),
        wv_logits=q(oadj_ch[:, 6:12], LOGIT_Q, -128, 127.99609375))

if __name__ == "__main__":
    print("tables sha256", tables_hash())
    print("sig0/mid/end", SIG_LUT[0], SIG_LUT[1024], SIG_LUT[2048])
    print("exp end", EXP_LUT[0], EXP_LUT[2048], "inv_s range", INV_S_LUT[0], INV_S_LUT[-1])
