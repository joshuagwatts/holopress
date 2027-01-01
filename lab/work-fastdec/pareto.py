#!/usr/bin/env python3
"""Pareto probe: cheaper hdr33 trial variants (cfg/mask in payload,
same format) vs full lite trials on prof items. Encode isolation
with fastdec harness, decode timing rusage, SHA exact.
Variants change copyctx (cfg8 low5), mixx (cfg6 bit6), mask.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib, subprocess, resource, statistics
BASE=os.path.dirname(os.path.abspath(__file__))
meta=json.load(open(os.path.join(BASE,"prof/meta.json")))
ID=[13,15,255,64,73,66,42,233,241,0]
LIT=[1,15,255,0,9,0,36,233,96,0]
MASK=0x800f70fd
# name -> (cfg modifier fn, mask)
def cc(v):
    def f(c):
        c=list(c); c[7]=(c[7]&~31)|v; return c
    return f
def nomixx(c):
    c=list(c); c[5]&=~64; return c
def cc_nomixx(v):
    def f(c): return nomixx(cc(v)(c))
    return f
VARIANTS={
 "full":(lambda c:c,MASK),
 "cc1":(cc(1),MASK),          # drop copyctx&8 models 52-63
 "cc0":(cc(0),MASK),          # no copy models
 "nomixx":(nomixx,MASK),      # id only effect
 "cc1-nomixx":(cc_nomixx(1),MASK),
 "mask-nohash":(lambda c:c,MASK&~0xF0),       # drop models 4-7
 "cc1-mask-nohash":(cc(1),MASK&~0xF0),
}
def clean(e):
    d={k:v for k,v in os.environ.items() if not k.startswith("HP_")};d.update(e);return d
def run(argv,inp,env):
    a=resource.getrusage(resource.RUSAGE_CHILDREN)
    p=subprocess.run(argv,input=inp,capture_output=True,env=env)
    b=resource.getrusage(resource.RUSAGE_CHILDREN)
    return p,(b.ru_utime-a.ru_utime)+(b.ru_stime-a.ru_stime)
if __name__=="__main__":
    bmh=sys.argv[1] if len(sys.argv)>1 else "./bmh-fastdec"
    items=sys.argv[2].split(",") if len(sys.argv)>2 else list(meta)
    rows=[]
    for name,(mod,mask) in VARIANTS.items():
        tot_size=tot_enc=tot_dec=0
        for it in items:
            cfg=mod(ID if meta[it]["trial"]=="id" else LIT)
            rgba=open(os.path.join(BASE,"prof",it+".rgba"),"rb").read()
            env=clean({"HP_BITMIX_CFG":",".join(map(str,cfg)),
                       "HP_BITMIX_LITE":"1","HP_BITMIX_MASK":hex(mask)})
            p,enc=run([bmh,"e",str(meta[it]["w"]),str(meta[it]["h"])],rgba,env)
            assert p.returncode==0,(name,it,p.stderr[-200:])
            q,dec=run([bmh,"d"],p.stdout,clean({}))
            assert q.returncode==0 and hashlib.sha256(q.stdout).hexdigest()==meta[it]["sha"],(name,it)
            rows.append({"variant":name,"item":it,"size":len(p.stdout),
                         "enc_cpu":round(enc,3),"dec_cpu":round(dec,3)})
            tot_size+=len(p.stdout); tot_enc+=enc; tot_dec+=dec
            print(name,it,len(p.stdout),round(enc,2),round(dec,3),flush=True)
        print(f"== {name} size={tot_size} enc={tot_enc:.1f} dec={tot_dec:.2f}",flush=True)
    json.dump(rows,open(os.path.join(BASE,"pareto.json"),"w"),indent=1)
