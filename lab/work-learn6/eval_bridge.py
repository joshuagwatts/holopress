#!/usr/bin/env python3
"""Int-sim/float bridge numbers (work-learn6, labeled accounting tier).
Creator: Joshua Garrett Watts / Holowatts. Val28 c256 causal host
sets-off float + int-sim, for comparison to leaked float accounting
and integer alphabet-normalization delta. No tuning on val28."""
import os, sys, json
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from causal import Net, Data, features_causal, Quant, forward

sel = json.load(open(os.path.join(HERE, "selection.json")))
step = sel["best"]["step"]
net = Net.load(os.path.join(HERE, f"ckpt_{step}.npz"))
data = Data()
Fv = features_causal(data.val_rgb())  # val0-11 calibration
quant = Quant(net, Fv)
out = dict(selected_step=step,
           val12_float=forward(net, Fv)[0],
           val12_intsim=forward(net, Fv, quant=quant)[0])
tot_f = tot_q = 0.0; tot_px = 0
for idx in range(12, 40):
    img = np.asarray(Image.open(os.path.join(
        os.path.expanduser("~/workspace/holopress/work-leap-learn2"),
        data.val[idx]["file"])).convert("RGB"))
    h, w = img.shape[:2]; s = min(256, h, w)
    crop = img[(h - s) // 2:(h - s) // 2 + s,
               (w - s) // 2:(w - s) // 2 + s].astype(np.int16)
    F = features_causal(crop[None])
    n = crop.shape[0] * crop.shape[1]
    tot_f += forward(net, F)[0] * 3 * n
    tot_q += forward(net, F, quant=quant)[0] * 3 * n
    tot_px += n
    print(idx, flush=True)
out["val28_c256_float_host_bpsp"] = tot_f / (3 * tot_px)
out["val28_c256_intsim_host_bpsp"] = tot_q / (3 * tot_px)
out["val28_px"] = tot_px
json.dump(out, open(os.path.join(HERE, "bridge.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
