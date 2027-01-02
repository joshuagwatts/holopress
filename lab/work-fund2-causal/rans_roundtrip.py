#!/usr/bin/env python3
"""rANS roundtrip proof for GRAD causal-greedy K=125 (best adaptive model).
Replaces buggy Subbotin range coder in experiment.py roundtrip section.
Loads assignments.npz, recomputes train state counts, encodes held tile 0
(photo-phone-3 G, valid region), decodes causally, SHA-256 check."""
import os, json, hashlib, math, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import experiment as E

TOT_BITS = 15; TOT = 1 << TOT_BITS; L = 1 << 23

def rans_encode(states, syms, cdfs):
    x = L; out = bytearray()
    for s_, y_ in zip(states[::-1], syms[::-1]):
        cdf = cdfs[s_]; freq = int(cdf[y_+1] - cdf[y_]); start = int(cdf[y_])
        x_max = ((L >> TOT_BITS) << 8) * freq
        while x >= x_max:
            out.append(x & 0xFF); x >>= 8
        x = ((x // freq) << TOT_BITS) + (x % freq) + start
    # decoder: initial state first, then emitted bytes in reverse-emission order
    return x.to_bytes(4, "little") + bytes(out[::-1])

class RansDecoder:
    def __init__(self, data):
        self.data = data; self.pos = 4
        self.x = int.from_bytes(data[:4], "little")
    def decode(self, cdf):
        slot = self.x & (TOT - 1)
        y_ = int(np.searchsorted(cdf, slot, side="right") - 1)
        freq = int(cdf[y_+1] - cdf[y_]); start = int(cdf[y_])
        self.x = freq * (self.x >> TOT_BITS) + slot - start
        while self.x < L:
            self.x = (self.x << 8) | self.data[self.pos]; self.pos += 1
        return y_

def selftest():
    rng = np.random.default_rng(0)
    K, A = 4, 511
    ps = rng.random((K, A)); ps /= ps.sum(1, keepdims=True)
    cdfs = [E.quantize_cdf(ps[s]) for s in range(K)]
    states = rng.integers(0, K, 20000).tolist()
    syms = [int(rng.choice(A, p=ps[s])) for s in states]
    data = rans_encode(states, syms, cdfs)
    dec = RansDecoder(data)
    got = [dec.decode(cdfs[s]) for s in states]
    assert got == syms, "rANS selftest FAILED"
    ideal = -sum(math.log2(ps[s][y]) for s, y in zip(states, syms)) / 8
    print(f"selftest ok: {len(data)}B vs ideal {ideal:.1f}B")

def main():
    selftest()
    FINE_T = [1,2,4,7,12,20]; Lv = 13; K = 125
    z = np.load(os.path.join(E.OUT, "assignments.npz"))
    occ_idx, snap = z["occ_idx"], z["grad_greedy125"]
    assign = -np.ones(Lv**3, dtype=np.int64); assign[occ_idx] = snap
    train_per, held_per = E.load_set(E.TRAIN), E.load_set(E.HELD)
    tr_r = E.cat(train_per, "r"); tr_sym = tr_r.astype(np.int64) + 255
    marg = np.bincount(tr_sym, minlength=511).astype(np.float64)
    marginal_p = (marg + 0.5) / (marg.sum() + 0.5 * 511)
    tr_hid = np.concatenate([E.hist_id([E.quant(p[k], FINE_T) for k in ("d1","d2","d3")], [Lv]*3)
                             for p in train_per])
    sc = np.zeros((K + 1, 511)); np.add.at(sc, (assign[tr_hid], tr_sym), 1.0)
    coder = E.Coder(sc, marginal_p)
    cdfs = [E.quantize_cdf(coder.p[s]) for s in range(K + 1)]
    per = held_per[0]; g = per["g"]; h, w = g.shape
    hid = E.hist_id([E.quant(per[k], FINE_T) for k in ("d1","d2","d3")], [Lv]*3)
    st = assign[hid]; st = np.where(st < 0, K, st)
    sym = per["r"].astype(np.int64) + 255
    ideal_bits = float(coder.bits(st, sym).sum())
    coded = rans_encode(st.tolist(), sym.tolist(), cdfs)
    # causal decode
    rec = np.zeros_like(g)
    rec[:2, :] = g[:2, :]; rec[:, :2] = g[:, :2]; rec[:, -1] = g[:, -1]
    dec = RansDecoder(coded); idx = 0
    for yy in range(2, h):
        for xx in range(2, w - 1):
            W = int(rec[yy, xx-1]); N = int(rec[yy-1, xx])
            NW = int(rec[yy-1, xx-1]); NE = int(rec[yy-1, xx+1])
            lv = [int(np.sign(v) * np.searchsorted(FINE_T, abs(v), side="right"))
                  for v in (W - NW, N - NW, NE - N)]
            hid_ = ((lv[0] + 6) * Lv + (lv[1] + 6)) * Lv + (lv[2] + 6)
            s_ = int(assign[hid_]); s_ = K if s_ < 0 else s_
            y_ = dec.decode(cdfs[s_])
            lo_, hi_ = min(W, N), max(W, N)
            pred = lo_ if NW >= hi_ else (hi_ if NW <= lo_ else W + N - NW)
            rec[yy, xx] = pred + (y_ - 255); idx += 1
    sha_o = hashlib.sha256(g.tobytes()).hexdigest()
    sha_r = hashlib.sha256(rec.tobytes()).hexdigest()
    rt = dict(image=per["name"], model="GRAD causal-greedy K=125", coder="rANS TOT=2^15",
              n_symbols=int(idx), coded_bytes=len(coded), ideal_bytes=ideal_bits / 8,
              sha256_orig=sha_o, sha256_rec=sha_r, exact=bool(sha_o == sha_r),
              note="border rows/cols copied raw, excluded from coded and ideal counts")
    print(json.dumps(rt, indent=1))
    with open(os.path.join(E.OUT, "roundtrip.json"), "w") as fh:
        json.dump(rt, fh, indent=1)
    assert rt["exact"]

if __name__ == "__main__":
    main()
