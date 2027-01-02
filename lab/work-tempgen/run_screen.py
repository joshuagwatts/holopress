#!/usr/bin/env python3
"""Forced-trial screen driver: run_screen.py jobs out.jsonl mode items
mode: temp|base|both ; items: comma list. NODEC env as in sweep.py.
Creator: Joshua Garrett Watts / Holowatts."""
import os,sys,json
from concurrent.futures import ThreadPoolExecutor,as_completed
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import sweep
from trials import NEW_TEMP,base_cfg,temp_cfg
jobs=int(sys.argv[1]); outname=sys.argv[2]; mode=sys.argv[3]
items=sys.argv[4].split(",")
names=sys.argv[5].split(",") if len(sys.argv)>5 else NEW_TEMP
tasks=[]
for item in items:
    for n in names:
        if mode in ("temp","both"): tasks.append((n+"+temp",item,temp_cfg(n)))
        if mode in ("base","both"): tasks.append((n+"-base",item,base_cfg(n)))
rows=[]
with open(outname,"a") as outf, ThreadPoolExecutor(max_workers=jobs) as ex:
    for fut in as_completed([ex.submit(sweep.one,t) for t in tasks]):
        r=fut.result(); rows.append(r)
        outf.write(json.dumps(r)+"\n"); outf.flush()
        print(r["label"],r["item"],r["size"],"hdr",r["hdr3"],
              "PASS" if r["pass"] else ("NODEC" if r["pass"] is None else "FAIL"),
              "enc_cpu",r["enc_cpu"],flush=True)
print("rows",len(rows),"enc_cpu",round(sum(r["enc_cpu"] for r in rows),1))
