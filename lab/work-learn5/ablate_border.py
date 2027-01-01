#!/usr/bin/env python3
"""Calibration val0-11: true-mincand + edge-pad fetch (trained-host
features, non-causal diagnostic) vs causal fetch. Sets-off bits."""
import os,sys,json
import numpy as np
from multiprocessing import Pool
HP=os.path.expanduser("~/workspace/holopress"); HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,HERE); sys.path.insert(0,os.path.join(HP,"work-learn4"))
def run(idx):
    from trunk_int import trunk_image
    from cdf_point import freq_bits
    from PIL import Image
    rows=[json.loads(l) for l in open(os.path.join(HP,"work-leap-learn2/manifest.jsonl"))]
    val=[r for r in rows if r["split"]=="val"]
    img=np.asarray(Image.open(os.path.join(HP,"work-leap-learn2",val[idx]["file"])).convert("RGB"))
    h,w=img.shape[:2]; rgb=img[(h-256)//2:(h-256)//2+256,(w-256)//2:(w-256)//2+256]
    oadj,F=trunk_image(rgb,mincand_mode="true",fetch_mode="edge")
    R=F["R"].reshape(-1,3); cand=F["cand"].reshape(-1,3,6); flat=rgb.reshape(-1,3).astype(np.int64)
    bits=[]
    for ch,col in enumerate([1,0,2]):
        v=flat[:,col]
        b,_=freq_bits(oadj[:,ch*12:(ch+1)*12],cand[:,ch],R[:,ch]-v,v,tot=65536)
        bits.append(b)
    return bits,len(flat)
if __name__=="__main__":
    with Pool(4) as p: res=p.map(run,range(12))
    N=sum(r[1] for r in res)
    agg=dict(true_edge_sets_off_bpsp=sum(sum(r[0]) for r in res)/(3*N),
             ch_bpsp=[sum(r[0][ch] for r in res)/(3*N) for ch in range(3)])
    print(agg)
    json.dump(agg,open(os.path.join(HERE,"ablate_border_val12.json"),"w"),indent=1)
