#!/usr/bin/env python3
"""Stage4: lit-cfg cfg12 stack neighbours + hdr36/photo controls.
Creator: Joshua Garrett Watts / Holowatts."""
import os,sys,json
from concurrent.futures import ThreadPoolExecutor,as_completed
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import sweep
from trials import TRIALS,cfg12
def task(name,item,c12):
    c=cfg12(TRIALS[name]); c[11]=c12
    return (f"{name}+c12={c12}",item,",".join(map(str,c)))
tasks=[]
for item in ("flat-art-13","screenshot-1","flat-logo-5","photo-ish"):
    for name in ("T5","T7"):
        for c12 in (11,27,59,255):
            if item=="flat-art-13" and c12==27: continue
            tasks.append(task(name,item,c12))
for item in ("flat-logo-11","cathedral-nave-curved","cathedral-nave-helix","flat-logo-5"):
    for c12 in (59,255): tasks.append(task("T6",item,c12))
for item in ("screenshot-1","flat-art-1","flat-logo-5","photo-ish","alpha-cathedral"):
    tasks.append(task("T8",item,59))
for name in ("T0","T1","T4"):
    tasks.append(task(name,"flat-art-13",59))
rows=[]
with open("screen-stage4.jsonl","a") as outf, ThreadPoolExecutor(max_workers=3) as ex:
    for fut in as_completed([ex.submit(sweep.one,t) for t in tasks]):
        r=fut.result(); rows.append(r); outf.write(json.dumps(r)+"\n"); outf.flush()
        print(r["label"],r["item"],r["size"],"enc_cpu",r["enc_cpu"],flush=True)
print("rows",len(rows),"enc_cpu",round(sum(r["enc_cpu"] for r in rows),1))
