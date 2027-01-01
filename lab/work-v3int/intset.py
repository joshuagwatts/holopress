#!/usr/bin/env python3
"""HoloPress learned v3 B value-set layer: integer-exact prototype.

Implements SPEC.md exactly. Creator: Joshua Garrett Watts / Holowatts.

Interface (per pixel, from trunk): CDF[257] integers, CDF[0]=0,
CDF[256]=TOT, freq[b]=CDF[b+1]-CDF[b] >= 1.  Everything in the set
layer + range coder below is integer arithmetic; float appears only in
(a) the reference CDF generation from host float params (trunk side,
see cdf_from_collect) and (b) ideal-bits accounting for reporting.
"""
import bisect
import math

import numpy as np

CAP = 16
EPS_SCALE = 16384                     # Q14 (SPEC: measured vs Q12/Q16)
EPS_INIT_FRAC = (0.90, 0.65, 0.35, 0.10)
MODE_CODE = {"none": 0, "exact": 1, "coarse": 2}
CODE_MODE = {v: k for k, v in MODE_CODE.items()}
FLOOR_F = 1.0 / 65536.0


# ---------------------------------------------------------------- CDF gen
def quantize_cdf(F, tot):
    """F (...,256) float64 p_base CDF (F[...,255]=1) -> CDF (...,257) int64.

    SPEC rule: C[b] = (b+1) + floor((tot-256) * F[b]), CDF[0]=0,
    CDF[b+1]=C[b].  Guarantees freq[b]=CDF[b+1]-CDF[b] >= 1 and
    CDF[256]=tot for any nondecreasing F with F[255]=1 (proof in SPEC).
    """
    F = np.asarray(F, dtype=np.float64)
    b = np.arange(256)
    C = (b + 1) + np.floor((tot - 256) * np.clip(F, 0.0, 1.0)).astype(np.int64)
    C[..., 255] = tot  # exact by construction; pin against float error
    out = np.zeros(F.shape[:-1] + (257,), dtype=np.int64)
    out[..., 1:] = C
    return out


def _sig(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def cdf_from_collect(C, tot, chunk=4096):
    """Reference trunk-side CDF generation from work-learn3 collect() dict.

    Returns CDF (N,257) int64.  Float64 here is the reference; a
    production trunk must deliver bit-identical CDF integers (SPEC §2).
    """
    N = C["N"]
    rmin = (C["rB"] - C["rgb"][:, 2]).astype(np.float64)  # residual at B=0
    out = np.empty((N, 257), dtype=np.int64)
    b = np.arange(256, dtype=np.float64)
    for i0 in range(0, N, chunk):
        i1 = min(N, i0 + chunk)
        sl = slice(i0, i1)
        x = rmin[sl, None] + b[None, :] + 0.5          # upper boundary
        mix = (C["w"][sl, None] * _sig((x - C["mu1"][sl, None]) / C["s1"][sl, None])
               + (1 - C["w"][sl, None]) * _sig((x - C["mu2"][sl, None]) / C["s2"][sl, None]))
        x0 = rmin[sl] - 0.5                            # lower boundary
        mix0 = (C["w"][sl] * _sig((x0 - C["mu1"][sl]) / C["s1"][sl])
                + (1 - C["w"][sl]) * _sig((x0 - C["mu2"][sl]) / C["s2"][sl]))
        # neighbor cumulative mass: sum_j wv_j [cand_j <= rmin+b]
        nb = np.zeros((i1 - i0, 256))
        for j in range(6):
            bj = (C["candB"][sl, j] - rmin[sl]).astype(np.int64)  # B value of cand
            wj = C["wv"][sl, j]
            valid = (bj >= 0) & (bj <= 255)
            # add wj to all b >= bj via cumulative trick per row chunk
            add = np.zeros((i1 - i0, 257))
            rows = np.nonzero(valid)[0]
            add[rows, bj[valid]] += wj[valid]
            nb += np.cumsum(add, axis=1)[:, :256]
        F = ((1 - C["a"][sl, None]) * (mix - mix0[:, None])
             + C["a"][sl, None] * nb
             + (b[None, :] + 1) * FLOOR_F) / C["denom"][sl, None]
        F = np.maximum.accumulate(np.clip(F, 0.0, 1.0), axis=1)
        F[:, 255] = 1.0
        out[sl] = quantize_cdf(F, tot)
    return out


# ---------------------------------------------------------------- eps
def eps_init(scale=EPS_SCALE):
    init = [round(scale * f) for f in EPS_INIT_FRAC]
    return [init[pv] for _vb in range(5) for pv in range(4)]


def eps_update(eps_q, y, scale=EPS_SCALE):
    """Fixed-point update, rate 1/64, round-to-nearest step,
    clamp [scale/256, 255*scale/256]."""
    delta = (scale if y else 0) - eps_q
    step = (abs(delta) + 32) >> 6
    if delta < 0:
        step = -step
    e = eps_q + step
    lo, hi = scale // 256, 255 * scale // 256
    return lo if e < lo else hi if e > hi else e


def pv_bucket(pv_freq, tot):
    """Integer P_V bucket: <0.2 / <0.5 / <0.8 / >=0.8, exact comparisons."""
    if 5 * pv_freq < tot:
        return 0
    if 2 * pv_freq < tot:
        return 1
    if 5 * pv_freq < 4 * tot:
        return 2
    return 3


def nv_bucket(nv):
    return 0 if nv == 1 else 1 if nv == 2 else 2 if nv <= 4 else 3 if nv <= 8 else 4


# ---------------------------------------------------------------- set state
class SetState:
    """Decoder-collected value sets. Values stored sorted ascending;
    overflow (17th distinct value) freezes the key forever."""

    def __init__(self, mode, eps_scale=EPS_SCALE):
        assert mode in MODE_CODE
        self.mode = mode
        self.eps_scale = eps_scale
        self.sets = {}   # key -> sorted list[int] (1..16) or None (overflow)
        self.eps = eps_init(eps_scale)

    def key(self, R, G):
        if self.mode == "exact":
            return (R << 8) | G
        return ((R >> 1) << 7) | (G >> 1)  # coarse

    def lookup(self, R, G):
        """Sorted list if applied (1<=|V|<=16), else None."""
        if self.mode == "none":
            return None
        return self.sets.get(self.key(R, G))

    def insert(self, R, G, B):
        if self.mode == "none":
            return
        k = self.key(R, G)
        s = self.sets.get(k, False)
        if s is False:
            self.sets[k] = [B]
        elif s is not None:
            i = bisect.bisect_left(s, B)
            if i < len(s) and s[i] == B:
                return
            if len(s) >= CAP:
                self.sets[k] = None  # overflow: freeze, discard values
            else:
                s.insert(i, B)


# ---------------------------------------------------------------- range coder
TOP = 1 << 24


class RangeEncoder:
    """Byte range coder (Subbotin/LZMA-style carry cache). Integer only.
    Symbols: (cum, freq, total), 0<=cum, 1<=freq, cum+freq<=total<=65536."""

    def __init__(self):
        self.low = 0
        self.range = 0xFFFFFFFF
        self.cache = 0
        self.cache_size = 1
        self.out = bytearray()

    def _shift_low(self):
        if self.low < 0xFF000000 or (self.low >> 32):
            carry = self.low >> 32
            self.out.append((self.cache + carry) & 0xFF)
            for _ in range(self.cache_size - 1):
                self.out.append((0xFF + carry) & 0xFF)
            self.cache = (self.low >> 24) & 0xFF
            self.cache_size = 0
        self.cache_size += 1
        self.low = (self.low << 8) & 0xFFFFFFFF

    def encode(self, cum, freq, total):
        assert 0 <= cum and 1 <= freq and cum + freq <= total <= 65536
        q = self.range // total
        self.low += q * cum
        self.range = q * freq
        while self.range < TOP:
            self.range = (self.range << 8) & 0xFFFFFFFF
            self._shift_low()

    def finish(self):
        for _ in range(5):
            self._shift_low()
        return bytes(self.out)


class RangeDecoder:
    def __init__(self, data):
        self.data = data
        self.pos = 0
        self.range = 0xFFFFFFFF
        self.code = 0
        for _ in range(5):
            self.code = ((self.code << 8) | self._next()) & 0xFFFFFFFF

    def _next(self):
        b = self.data[self.pos] if self.pos < len(self.data) else 0
        self.pos += 1
        return b

    def cum(self, total):
        """Cumulative value in [0,total) for the next symbol."""
        q = self.range // total
        c = self.code // q
        return total - 1 if c >= total else c

    def update(self, cum, freq, total):
        q = self.range // total
        self.code = (self.code - q * cum) & 0xFFFFFFFF
        self.range = q * freq
        while self.range < TOP:
            self.code = ((self.code << 8) | self._next()) & 0xFFFFFFFF
            self.range = (self.range << 8) & 0xFFFFFFFF


# ---------------------------------------------------------------- encode side
def encode_symbols(rgb, CDF, mode, tot, eps_float=False, eps_scale=EPS_SCALE):
    """Encoder simulation. rgb (N,3) int, CDF (N,257) int.
    Returns (symbols, ideal_bits, stats). Symbols feed RangeEncoder.
    eps_float=True is an accounting variant only (float eps, integer
    freqs) used to attribute quantization tax; never a stream format."""
    st = SetState(mode, eps_scale)
    eps_f = [ [0.90, 0.65, 0.35, 0.10][pv] for _ in range(5) for pv in range(4)]
    syms = []
    bits = 0.0
    applied = hits = 0
    nv_sum = 0
    for i in range(rgb.shape[0]):
        R, G, B = int(rgb[i, 0]), int(rgb[i, 1]), int(rgb[i, 2])
        cdf = CDF[i]
        V = st.lookup(R, G)
        if V is None:
            cum, freq = int(cdf[B]), int(cdf[B + 1] - cdf[B])
            syms.append((cum, freq, tot))
            bits -= math.log2(freq / tot)
        else:
            freqs = [int(cdf[v + 1] - cdf[v]) for v in V]
            pv = sum(freqs)
            ctx = nv_bucket(len(V)) * 4 + pv_bucket(pv, tot)
            applied += 1
            nv_sum += len(V)
            iB = bisect.bisect_left(V, B)
            hit = iB < len(V) and V[iB] == B
            if eps_float:
                e = eps_f[ctx]
                bits -= math.log2(1.0 - e) if hit else math.log2(e)
                e += ((0.0 if hit else 1.0) - e) / 64.0
                eps_f[ctx] = min(255 / 256, max(1 / 256, e))
            else:
                e_q = st.eps[ctx]
                if hit:
                    syms.append((0, eps_scale - e_q, eps_scale))
                    bits -= math.log2((eps_scale - e_q) / eps_scale)
                else:
                    syms.append((eps_scale - e_q, e_q, eps_scale))
                    bits -= math.log2(e_q / eps_scale)
                st.eps[ctx] = eps_update(e_q, 0 if hit else 1, eps_scale)
            if hit:
                hits += 1
                cum = sum(freqs[:iB])
                syms.append((cum, freqs[iB], pv))
                bits -= math.log2(freqs[iB] / pv)
            else:
                # complement CDF: cum_adj(B) = CDF[B] - sum_{v<B} freq[v];
                # iB = #{v < B} since B not in V
                sub = sum(freqs[:iB])
                cum = int(cdf[B]) - sub
                freq = int(cdf[B + 1] - cdf[B])
                syms.append((cum, freq, tot - pv))
                bits -= math.log2(freq / (tot - pv))
        st.insert(R, G, B)
    stats = dict(applied=applied, hits=hits,
                 applied_frac=applied / max(1, rgb.shape[0]),
                 hit_rate=(hits / applied if applied else None),
                 mean_nv_applied=(nv_sum / applied if applied else None),
                 distinct_keys=len(st.sets),
                 overflow_keys=sum(1 for v in st.sets.values() if v is None))
    return syms, bits, stats


def encode_stream(rgb, CDF, mode, tot, eps_scale=EPS_SCALE):
    """Full B stream: 1 header byte (mode<<6) + range-coded bytes."""
    syms, bits, stats = encode_symbols(rgb, CDF, mode, tot, eps_scale=eps_scale)
    enc = RangeEncoder()
    for cum, freq, total in syms:
        enc.encode(cum, freq, total)
    data = bytes([MODE_CODE[mode] << 6]) + enc.finish()
    return data, bits, stats


# ---------------------------------------------------------------- decode side
def decode_stream(data, RG, CDF, tot, eps_scale=EPS_SCALE):
    """RG (N,2) known R,G per pixel; CDF (N,257) trunk interface.
    Returns (B array uint8, mode). Integer only."""
    if not data:
        raise ValueError("empty stream")
    code = data[0] >> 6
    if code not in CODE_MODE or (data[0] & 0x3F):
        raise ValueError("bad header byte")
    mode = CODE_MODE[code]
    dec = RangeDecoder(data[1:])
    st = SetState(mode, eps_scale)
    N = RG.shape[0]
    B_out = np.empty(N, dtype=np.uint8)
    for i in range(N):
        R, G = int(RG[i, 0]), int(RG[i, 1])
        cdf = CDF[i]
        V = st.lookup(R, G)
        if V is None:
            c = dec.cum(tot)
            # smallest b with CDF[b+1] > c
            b = int(np.searchsorted(cdf, c, side="right")) - 1
            dec.update(int(cdf[b]), int(cdf[b + 1] - cdf[b]), tot)
            B = b
        else:
            freqs = [int(cdf[v + 1] - cdf[v]) for v in V]
            pv = sum(freqs)
            ctx = nv_bucket(len(V)) * 4 + pv_bucket(pv, tot)
            e_q = st.eps[ctx]
            c = dec.cum(eps_scale)
            if c < eps_scale - e_q:
                dec.update(0, eps_scale - e_q, eps_scale)
                st.eps[ctx] = eps_update(e_q, 0, eps_scale)
                c2 = dec.cum(pv)
                acc = 0
                B = V[-1]
                for v, f in zip(V, freqs):
                    if c2 < acc + f:
                        B = v
                        dec.update(acc, f, pv)
                        break
                    acc += f
            else:
                dec.update(eps_scale - e_q, e_q, eps_scale)
                st.eps[ctx] = eps_update(e_q, 1, eps_scale)
                total = tot - pv
                c2 = dec.cum(total)
                # find b not in V with cum_adj(b) <= c2 < cum_adj(b)+freq[b],
                # cum_adj(b) = CDF[b] - sum_{v<b} freq[v]
                # binary search over b using adjusted CDF (monotone, flat at V);
                # prefix[k] = sum of freqs of first k values of V
                prefix = [0]
                for f in freqs:
                    prefix.append(prefix[-1] + f)
                lo, hi = 0, 255
                while lo < hi:
                    mid = (lo + hi) // 2
                    # cum_adj(mid+1) = CDF[mid+1] - sum_{v<=mid} freq[v]
                    sub = prefix[bisect.bisect_right(V, mid)]
                    if int(cdf[mid + 1]) - sub > c2:
                        hi = mid
                    else:
                        lo = mid + 1
                B = lo
                sub = prefix[bisect.bisect_left(V, B)]
                dec.update(int(cdf[B]) - sub, int(cdf[B + 1] - cdf[B]), total)
        B_out[i] = B
        st.insert(R, G, B)
    return B_out, mode


def choose_mode(total_bits, none_bits):
    """Switch rule: exact/coarse only at >=1% saving vs none; smaller wins."""
    best_mode, best_bits = "none", none_bits
    for mode in ("exact", "coarse"):
        b = total_bits[mode]
        if b <= 0.99 * none_bits and b < best_bits:
            best_mode, best_bits = mode, b
    return best_mode, best_bits
