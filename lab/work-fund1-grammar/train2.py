#!/usr/bin/env python3
"""Train-only hyperparameter selection. Creator: Joshua Garrett Watts / Holowatts."""
from grammar import *
SUB=["cathedral-nave-mirror","flat-art-13","screenshot-top","photo-ish"]
imgs={n:load(n) for n in SUB}
for n,a in imgs.items(): print(n,a.shape,flush=True)
for layout in ("planar","interleaved"):
    tot=sum(resid_cost(imgs[n].astype(np.int32)-paeth_pred(imgs[n]),layout)
            for n in ("cathedral-nave-mirror","photo-ish"))
    print("paeth layout",layout,tot,flush=True)
for T,q in [(32,1.0),(32,2.0),(16,1.0)]:
    g=Grammar(T,q); tu=te=0; prim={}
    for n in SUB:
        r=g.encode_image(imgs[n])
        bu=total_bytes(r["resid"],r["uni_bits"]); be=total_bytes(r["resid"],r["ent_bits"])
        tu+=bu; te+=be
        for k,v in r["prim_counts"].items(): prim[k]=prim.get(k,0)+v
        print(f"T{T} q{q} {n} uni={bu:.0f} ent={be:.0f} tiles={r['ntiles']}",flush=True)
    print(f"== T{T} q{q} TRAIN-SUB total uni={tu:.0f} ent={te:.0f} prim={prim}",flush=True)
