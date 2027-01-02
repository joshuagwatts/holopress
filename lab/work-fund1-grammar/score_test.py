#!/usr/bin/env python3
"""Train-only selection-score check. Creator: Joshua Garrett Watts / Holowatts."""
from grammar import *
for name in ["cathedral-nave-mirror","flat-art-13","screenshot-top","photo-ish"]:
    a=load(name)
    for mode in ("hist","diffhist"):
        r=Grammar(32,2.0,score=mode).encode_image(a)
        print(name,mode,round(total_bytes(r["resid"],r["ent_bits"],"interleaved")),r["prim_counts"],flush=True)
