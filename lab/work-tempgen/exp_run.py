#!/usr/bin/env python3
"""Run exp screening batches: each row = label, exp, val, cfg.
Usage: exp_run.py batch out.jsonl  (NODEC screening; BMH=bmh-exp)
Creator: Joshua Garrett Watts / Holowatts."""
import os,sys,subprocess
WIN="2,15,253,0,9,64,36,159,248,191,29,7"
C13="2,15,253,0,9,64,36,159,248,191,29,13"   # apm2 on + clamp
C14="2,15,253,0,9,64,36,159,248,191,29,14"   # apm1 on + clamp
C12="2,15,253,0,9,64,36,159,248,191,29,12"   # both apm on + clamp
BATCHES={
"e1":[
 ("bias-bsh5",1,5,WIN),("bias-bsh6",1,6,WIN),("bias-bsh7",1,7,WIN),
 ("bias-bsh9",1,9,WIN),("bias-bsh10",1,10,WIN),
 ("bias-clamp32",2,32,WIN),("bias-clamp96",2,96,WIN),("bias-clamp128",2,128,WIN),
 ("ols-acc7",4,7,WIN),("ols-acc9",4,9,WIN),
 ("ols-clamp256",8,256,WIN),("ols-clamp1024",8,1024,WIN),
 ("wsh-copy-m1",16,-1,WIN),("wsh-copy-p1",16,1,WIN),
 ("wsh-lit-m1",32,-1,WIN),("wsh-lit-p1",32,1,WIN),
 ("wsh-non-m1",64,-1,WIN),("wsh-non-p1",64,1,WIN),
 ("wclamp2048",128,2048,WIN),("wclamp8192",128,8192,WIN),("wclamp16384",128,16384,WIN),
 ("init384",256,384,WIN),("init448",256,448,WIN),("init576",256,576,WIN),("init640",256,640,WIN),
 ("hashall-x2",512,0,WIN),("subset-x2more",1024,0,WIN),
 ("succ-depth2",1048576,2,WIN),("succ-depth4",1048576,4,WIN),("succ-depth16",1048576,16,WIN),
 ("smap-m1",2097152,-1,WIN),("smap-p1",2097152,1,WIN),
 ("chperm2",4194304,2,WIN),("chperm3",4194304,3,WIN),("chperm4",4194304,4,WIN),("chperm5",4194304,5,WIN),
 ("grad-coarse",134217728,0,WIN),("wctx-eqbits",67108864,0,WIN),
 ("rate-copy-m1",131072,-1,WIN),("rate-copy-p1",131072,1,WIN),
 ("rate-lit-m1",262144,-1,WIN),("rate-lit-p1",262144,1,WIN),
 ("rate-non-m1",524288,-1,WIN),("rate-non-p1",524288,1,WIN),
],
"e2-apm":[
 ("c13-base",0,0,C13),("c14-base",0,0,C14),("c12-base",0,0,C12),
 ("apm2-onlycopy",2048,0,C13),("apm2-onlylit",4096,0,C13),("apm2-onlynon",8192,0,C13),
 ("apm2-coarse",33554432,0,C13),
 ("apm1-onlycopy",16384,0,C14),("apm1-onlylit",32768,0,C14),("apm1-onlynon",65536,0,C14),
 # cfg9 apm rates with c13: cfg9=248 base (rate1=3,rate2=3)
 ("apm2-rate2_0",0,0,"2,15,253,0,9,64,36,159,56,191,29,13"),
 ("apm2-rate2_1",0,0,"2,15,253,0,9,64,36,159,120,191,29,13"),
 ("apm2-rate2_2",0,0,"2,15,253,0,9,64,36,159,184,191,29,13"),
 ("apm2-rate1_0",0,0,"2,15,253,0,9,64,36,159,200,191,29,13"),
 ("apm2-rate1_1",0,0,"2,15,253,0,9,64,36,159,216,191,29,13"),
 ("apm2-rate1_2",0,0,"2,15,253,0,9,64,36,159,232,191,29,13"),
],
}
if __name__=="__main__":
    batch,out=sys.argv[1],sys.argv[2]
    item=sys.argv[3] if len(sys.argv)>3 else "flat-art-1"
    rows=BATCHES[batch]
    # group by (exp,val): one sweep call per group, labels inside
    from collections import defaultdict
    groups=defaultdict(list)
    for label,exp,val,cfg in rows: groups[(exp,val)].append((label,cfg))
    from concurrent.futures import ThreadPoolExecutor
    def run_group(kv):
        (exp,val),items=kv
        env=dict(os.environ,NODEC="1",BMH="bmh-exp",
                 HP_FCEXP=str(exp),HP_FCVAL=str(val))
        specs=[f"{label}:{item}:{cfg}" for label,cfg in items]
        print("RUN",exp,val,specs,flush=True)
        subprocess.run([sys.executable,"sweep.py","1",out]+specs,env=env,check=False)
    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(run_group,groups.items()))
