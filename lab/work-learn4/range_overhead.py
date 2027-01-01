#!/usr/bin/env python3
"""Actual range-coder stream overhead vs ideal bits at TOT sweep,
all channels, val idx 12+13 c256 (single-crop diagnostic).
Range coder = work-v3int algorithm; total>65536 allowed here to
test TOT=262144 (q>=64 invariant). No Kodak.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json
import numpy as np
HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.join(HP, "work-learn4"))
sys.path.insert(0, os.path.join(HP, "work-learn3"))
sys.path.insert(0, os.path.join(HP, "work-v3int"))
import cdf_int as ci
from host_collect import load_net_quant, collect_all, Data
from PIL import Image

class RangeEncoder:
    def __init__(self):
        self.low = 0; self.range = 0xFFFFFFFF
        self.cache = 0; self.cache_size = 1; self.out = bytearray()
    def _shift_low(self):
        if self.low < 0xFF000000 or (self.low >> 32):
            carry = self.low >> 32
            self.out.append((self.cache + carry) & 0xFF)
            for _ in range(self.cache_size - 1):
                self.out.append((0xFF + carry) & 0xFF)
            self.cache = (self.low >> 24) & 0xFF; self.cache_size = 0
        self.cache_size += 1
        self.low = (self.low << 8) & 0xFFFFFFFF
    def encode(self, cum, freq, total):
        q = self.range // total
        self.low += q * cum
        self.range = q * freq
        while self.range < (1 << 24):
            self.range = (self.range << 8) & 0xFFFFFFFF
            self._shift_low()
    def finish(self):
        for _ in range(5):
            self._shift_low()
        return bytes(self.out)

def center256(a):
    h, w = a.shape[:2]
    return a[(h - 256) // 2:(h - 256) // 2 + 256,
             (w - 256) // 2:(w - 256) // 2 + 256]

if __name__ == "__main__":
    net, quant = load_net_quant()
    rows = Data().val
    res = {}
    for idx in (12, 13):
        path = os.path.join(HP, "work-leap-learn2", rows[idx]["file"])
        rgb = center256(np.asarray(Image.open(path).convert("RGB"))).astype(np.int16)
        D = collect_all(net, rgb, quant)
        for tot in (32768, 65536, 262144):
            enc = RangeEncoder(); ideal = 0.0
            for ch in range(3):
                p = ci.oadj_to_int_params(D["oadj"][:, ch * 12:(ch + 1) * 12])
                rmin = (D["Rres"][:, ch] - D["rgb"][:, ch]).astype(np.int64)
                f = ci.f_q20_vec(p["mu1"], p["ls1"], p["mu2"], p["ls2"],
                                 p["w_logit"], p["a_logit"], p["wv_logits"],
                                 D["cand"][:, ch, :].astype(np.int64), rmin)
                cdf = ci.cdf_from_f_q20(f, tot=tot)
                v = D["rgb"][:, ch]; ar = np.arange(len(v))
                cum = cdf[ar, v]; freq = cdf[ar, v + 1] - cum
                ideal += float(-np.log2(freq / tot).sum())
                for c_, f_ in zip(cum.tolist(), freq.tolist()):
                    enc.encode(c_, f_, tot)
            data = enc.finish()
            overhead_bits = len(data) * 8 - ideal
            res[f"val{idx}_tot{tot}"] = dict(
                ideal_bits=ideal, stream_bytes=len(data),
                overhead_bits=overhead_bits,
                overhead_bpsp=overhead_bits / (3 * D["N"]),
                total_bpsp=len(data) * 8 / (3 * D["N"]))
            print(idx, tot, res[f"val{idx}_tot{tot}"], flush=True)
    json.dump(res, open(os.path.join(HP, "work-learn4/results_range.json"), "w"),
              indent=1)
