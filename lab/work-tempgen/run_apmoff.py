#!/usr/bin/env python3
"""Interaction screen: T6/T8 cfg12 in {11 APMoff+clamp, 19 APMoff+temp,
27 APMoff+clamp+temp} (temp alone cfg12=16 already in screen-temp).
Creator: Joshua Garrett Watts / Holowatts."""
import os,sys,json
from concurrent.futures import ThreadPoolExecutor,as_completed
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import sweep
from trials import TRIALS,cfg12
items="cathedral-deco-mandala,cathedral-nave-coffer,cathedral-nave-crypt,cathedral-nave-curved,cathedral-nave-helix,cathedral-nave-mirror,flat-art-13,flat-logo-11,flat-ui-12".split(",")
tasks=[]
for item in items:
    for name in ("T6","T8"):
        for c12 in (11,19,27):
            c=cfg12(TRIALS[name]); c[11]=c12
            tasks.append((f"{name}+c12={c12}",item,",".join(map(str,c))))
rows=[]
with open("screen-apmoff.jsonl","a") as outf, ThreadPoolExecutor(max_workers=3) as ex:
    for fut in as_completed([ex.submit(sweep.one,t) for t in tasks]):
        r=fut.result(); rows.append(r); outf.write(json.dumps(r)+"\n"); outf.flush()
        print(r["label"],r["item"],r["size"],"enc_cpu",r["enc_cpu"],flush=True)
print("rows",len(rows),"enc_cpu",round(sum(r["enc_cpu"] for r in rows),1))
