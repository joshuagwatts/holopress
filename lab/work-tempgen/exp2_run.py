#!/usr/bin/env python3
"""Exp2 screening: label, exp2mode, val, cfg, expbits.
Creator: Joshua Garrett Watts / Holowatts."""
import os,sys,subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
STK="2,15,253,0,9,64,36,159,248,191,21,13"  # 312481 stack best
WIN="2,15,253,0,9,64,36,159,248,191,29,7"
ROWS=[
 ("apm2ctx-stageact",1,0,STK,0),("apm2ctx-ch",2,0,STK,0),
 ("apm2ctx-prev",3,0,STK,0),("apm2ctx-eq",4,0,STK,0),
 ("apm2ctx-stageact8",11,0,STK,0),("apm2ctx-grad",19,0,STK,0),
 ("apm2-iter",13,0,STK,0),
 ("apm-litrate5",5,5,STK,0),("apm-litrate6",5,6,STK,0),
 ("apm-litrate8",5,8,STK,0),("apm-litrate3",5,3,STK,0),
 ("apm-nonrate12",6,12,STK,0),("apm-nonrate8",6,8,STK,0),
 ("wctx-lit-stageact",7,0,STK,0),("wctx-lit-prev",8,0,STK,0),
 ("wctx-lit-prevact",20,0,STK,0),("wctx-copy-act",9,0,STK,0),
 ("wctx-copy-cand",18,0,STK,0),
 ("temp14",15,14,STK,0),("temp15",15,15,STK,0),
 ("temp17",15,17,STK,0),("temp18",15,18,STK,0),
 ("wupd12",16,12,STK,0),("wupd20",16,20,STK,0),
 # apm2 only-lit on stack cfg (exp bit 4096)
 ("stk-apm2onlylit",0,0,STK,4096),
 # ols acc9 on stack (exp bit 4 val 9) + acc10
 ("stk-olsacc9",0,9,STK,4),("stk-olsacc10",0,10,STK,4),
 ("win-olsacc10",0,10,WIN,4),
]
if __name__=="__main__":
    out=sys.argv[1]; item=sys.argv[2] if len(sys.argv)>2 else "flat-art-1"
    groups=defaultdict(list)
    for label,mode,val,cfg,exp in ROWS: groups[(mode,val,exp)].append((label,cfg))
    def run_group(kv):
        (mode,val,exp),items=kv
        env=dict(os.environ,NODEC="1",BMH="bmh-exp2",HP_FCEXP2=str(mode),
                 HP_FCVAL=str(val),HP_FCEXP=str(exp))
        specs=[f"{label}:{item}:{cfg}" for label,cfg in items]
        print("RUN",mode,val,exp,specs,flush=True)
        subprocess.run([sys.executable,"sweep.py","1",out]+specs,env=env,check=False)
    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(run_group,groups.items()))
