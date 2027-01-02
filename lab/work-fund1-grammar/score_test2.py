#!/usr/bin/env python3
"""Train-only combined-score + min-layout check. Creator: Joshua Garrett Watts / Holowatts."""
from grammar import *
tot={}
for name in ["cathedral-nave-mirror","flat-art-13","screenshot-top","photo-ish"]:
    a=load(name)
    print(name,"paeth minlayout",round(min(resid_cost(a.astype(np.int32)-paeth_pred(a),l) for l in ("planar","interleaved"))),flush=True)
    for mode in ("hist","both"):
        r=Grammar(32,2.0,score=mode).encode_image(a)
        v=total_bytes(r["resid"],r["ent_bits"],"min"); tot[mode]=tot.get(mode,0)+v
        print(name,mode,"minlayout",round(v),r["prim_counts"],flush=True)
print("train totals",{k:round(v) for k,v in tot.items()})
