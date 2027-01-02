#!/usr/bin/env python3
"""Stage3: cfg12=27 (APMoff+clamp+temp) for remaining trial cfgs;
T8 cfg12 neighbours; T6/T8 c27 off-class/hdr36 controls.
Creator: Joshua Garrett Watts / Holowatts."""
import os,sys,json
from concurrent.futures import ThreadPoolExecutor,as_completed
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import sweep
from trials import TRIALS,cfg12
def task(name,item,c12):
    c=cfg12(TRIALS[name]); c[11]=c12
    return (f"{name}+c12={c12}",item,",".join(map(str,c)))
items9="cathedral-deco-mandala,cathedral-nave-coffer,cathedral-nave-crypt,cathedral-nave-curved,cathedral-nave-helix,cathedral-nave-mirror,flat-art-13,flat-logo-11,flat-ui-12".split(",")
tasks=[]
for item in items9:
    for name in ("T0","T1","T2","T3","T4","T5","T7","T9","H2"):
        tasks.append(task(name,item,27))
for item in items9:
    if item=="flat-art-13": continue
    for c12 in (25,26,31,59,91,155,255):
        tasks.append(task("T8",item,c12))
for item in ("flat-logo-11","cathedral-nave-curved","cathedral-nave-helix"):
    for c12 in (25,26,31):
        tasks.append(task("T6",item,c12))
for item in ("screenshot-1","flat-art-1","flat-logo-5","photo-ish","alpha-photo","alpha-cathedral","footage-3-crop512"):
    for name in ("T6","T8"):
        tasks.append(task(name,item,27))
import os as _os
_done=set()
if _os.path.exists("screen-stage3.jsonl"):
    for _l in open("screen-stage3.jsonl"):
        _r=json.loads(_l); _done.add((_r["label"],_r["item"],_r["cfg"]))
tasks=[t for t in tasks if t not in _done]
print("resume tasks",len(tasks),flush=True)
rows=[]
with open("screen-stage3.jsonl","a") as outf, ThreadPoolExecutor(max_workers=3) as ex:
    for fut in as_completed([ex.submit(sweep.one,t) for t in tasks]):
        r=fut.result(); rows.append(r); outf.write(json.dumps(r)+"\n"); outf.flush()
        print(r["label"],r["item"],r["size"],"enc_cpu",r["enc_cpu"],flush=True)
print("rows",len(rows),"enc_cpu",round(sum(r["enc_cpu"] for r in rows),1))
