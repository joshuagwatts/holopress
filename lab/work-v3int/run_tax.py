#!/usr/bin/env python3
"""Quantization-tax exploration: TOT in {2^14,2^15,2^16} on val crops 0,1.
Float reference = work-learn3 set_pass (exact/none), integer = intset.
Read-only import of work-learn3. Prints JSON lines."""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.expanduser("~/workspace/holopress/work-learn3"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from proto3 import Net, Data, features, Quant          # noqa: E402
from learn_v3 import collect, set_pass, CKPT           # noqa: E402
import intset                                          # noqa: E402


def main():
    net = Net.load(CKPT)
    data = Data()
    val = data.val_rgb()
    quant = Quant(net, features(val))
    for idx in (0, 1):
        rgb = val[idx]
        t0 = time.time()
        C = collect(net, rgb, quant)
        print(f"val{idx} collect {time.time()-t0:.1f}s N={C['N']}", flush=True)
        out = {"image": f"val{idx}", "N": C["N"], "gr_bits": C["gr_bits"]}
        for mode in ("none", "exact", "coarse"):
            tot_bits, stats = set_pass(C, mode)
            out[f"float_{mode}_B_bits"] = tot_bits - C["gr_bits"] - 2.0
            out[f"float_{mode}_stats"] = stats
        print(json.dumps(out), flush=True)
        rgb_i = C["rgb"]
        for tot in (16384, 32768, 65536):
            CDF = intset.cdf_from_collect(C, tot)
            assert (np.diff(CDF, axis=1) >= 1).all()
            assert (CDF[:, -1] == tot).all() and (CDF[:, 0] == 0).all()
            for mode in ("none", "exact", "coarse"):
                syms, bits, stats = intset.encode_symbols(rgb_i, CDF, mode, tot)
                rec = {"image": f"val{idx}", "tot": tot, "mode": mode,
                       "int_ideal_B_bits": bits, "stats": stats}
                if mode == "exact":
                    _, bits_fe, _ = intset.encode_symbols(
                        rgb_i, CDF, mode, tot, eps_float=True)
                    rec["int_ideal_B_bits_float_eps"] = bits_fe
                print(json.dumps(rec), flush=True)
            del CDF


if __name__ == "__main__":
    main()
