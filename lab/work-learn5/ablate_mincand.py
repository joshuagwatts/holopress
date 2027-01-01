#!/usr/bin/env python3
"""Calibration-only (val0-11) mincand surrogate ablation. Sets-off
integer bits. 'true' is non-causal diagnostic upper bound.
Creator: Joshua Garrett Watts / Holowatts."""
import os,sys,json
import numpy as np
from multiprocessing import Pool
HP=os.path.expanduser("~/workspace/holopress"); HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,HERE); sys.path.insert(0,os.path.join(HP,"work-learn4"))
MODES=["pred","W","N","zero","cap6","cap12","half","true"]
def run(args):
    idx,mode=args
    from trunk_int import trunk_image
    from cdf_point import freq_bits
    from PIL import Image
    rows=[json.loads(l) for l in open(os.path.join(HP,"work-leap-learn2/manifest.jsonl"))]
    val=[r for r in rows if r["split"]=="val"]
    img=np.asarray(Image.open(os.path.join(HP,"work-leap-learn2",val[idx]["file"])).convert("RGB"))
    h,w=img.shape[:2]; rgb=img[(h-256)//2:(h-256)//2+256,(w-256)//2:(w-256)//2+256]
    oadj,F=trunk_image(rgb,mincand_mode=mode)
    R=F["R"].reshape(-1,3); cand=F["cand"].reshape(-1,3,6); flat=rgb.reshape(-1,3).astype(np.int64)
    bits=[]
    for ch,col in enumerate([1,0,2]):
        v=flat[:,col]
        b,_=freq_bits(oadj[:,ch*12:(ch+1)*12],cand[:,ch],R[:,ch]-v,v,tot=65536)
        bits.append(b)
    return idx,mode,bits,len(flat)
if __name__=="__main__":
    jobs=[(i,m) for i in range(12) for m in MODES]
    with Pool(4) as p: res=p.map(run,jobs)
    agg={}
    for mode in MODES:
        sel=[r for r in res if r[1]==mode]; N=sum(r[3] for r in sel)
        agg[mode]=dict(sets_off_bpsp=sum(sum(r[2]) for r in sel)/(3*N),
                       ch_bpsp=[sum(r[2][ch] for r in sel)/(3*N) for ch in range(3)])
        print(mode,agg[mode],flush=True)
    json.dump(agg,open(os.path.join(HERE,"ablate_mincand_val12.json"),"w"),indent=1)
