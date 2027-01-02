#!/usr/bin/env python3
"""Pre-training diagnosis (val0-11 only): raw- vs EMA-calibrated QAT
grids on work-learn7 A-final weights. No val28/broad/Kodak.
Creator: Joshua Garrett Watts / Holowatts."""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
import sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, HERE)
from causal import Net, Data, features_causal
from qat import forward_q, calibrate_scales

data = Data()
Fv = features_causal(data.val_rgb())  # val0-11 c256 only

def val12(net, scales=None, clips=False):
    tot, npx, c1, c2 = 0.0, 0, 0.0, 0.0
    for i0 in range(0, 12, 6):
        F = {k: v[i0:i0 + 6] for k, v in Fv.items()
             if isinstance(v, np.ndarray)}
        bits, cache = forward_q(net, F, scales=scales, train=clips)
        n = int(np.prod(F["X"].shape[:3]))
        tot += bits * 3 * n; npx += n
        if clips:
            c1 += cache["clip1"] * n; c2 += cache["clip2"] * n
    if clips:
        return tot / (3 * npx), c1 / npx, c2 / npx
    return tot / (3 * npx)

raw = Net.load(os.path.join(HP, "work-learn7/ckpt_Afinal_raw.npz"))
ema = Net.load(os.path.join(HP, "work-learn7/ckpt_Afinal_ema.npz"))
old = np.load(os.path.join(HP, "work-learn7/scales.npz"))
old_scales = dict(sa1=old["sa1"], sa2=old["sa2"])
cal_raw = calibrate_scales(raw, Fv)
cal_ema = calibrate_scales(ema, Fv)
raw_scales = dict(sa1=cal_raw["sa1"], sa2=cal_raw["sa2"])
ema_scales = dict(sa1=cal_ema["sa1"], sa2=cal_ema["sa2"])

for name, sc in [("ema-cal(old file)", old_scales),
                 ("ema-cal(recomputed)", ema_scales),
                 ("raw-cal", raw_scales)]:
    print(name, "sa1", float(sc["sa1"]),
          "sa2 min/med/max", float(sc["sa2"].min()),
          float(np.median(sc["sa2"])), float(sc["sa2"].max()),
          "sa2 ratio vs ema med", float(np.median(sc["sa2"] / ema_scales["sa2"])),
          flush=True)
print("sa1 raw/ema ratio", float(raw_scales["sa1"] / ema_scales["sa1"]))
print("float raw", val12(raw), "float ema", val12(ema), flush=True)
for wname, net in [("raw", raw), ("ema", ema)]:
    for sname, sc in [("ema-cal", ema_scales), ("raw-cal", raw_scales)]:
        b, c1, c2 = val12(net, sc, clips=True)
        print(f"QAT {wname} weights, {sname} scales: {b:.4f} "
              f"clip1 {c1:.4f} clip2 {c2:.4f}", flush=True)
# B600 selected weights under both grids (context only, val12)
b600 = Net.load(os.path.join(HP, "work-learn7/ckpt_B600_raw.npz"))
for sname, sc in [("ema-cal", ema_scales), ("raw-cal", raw_scales)]:
    b, c1, c2 = val12(b600, sc, clips=True)
    print(f"QAT B600-raw weights, {sname} scales: {b:.4f} "
          f"clip1 {c1:.4f} clip2 {c2:.4f}", flush=True)
