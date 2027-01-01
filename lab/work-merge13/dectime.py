#!/usr/bin/env python3
"""Interleaved decode timing (per-child rusage CPU) of prof/*.hp
across binaries; SHA-exact check every run.
Usage: dectime.py reps bin1[:label] bin2[:label] ... [-- items]
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib, subprocess, resource, statistics
BASE=os.path.dirname(os.path.abspath(__file__))
meta=json.load(open(os.path.join(BASE,"prof/meta.json")))
def run(binpath,data):
    a=resource.getrusage(resource.RUSAGE_CHILDREN)
    p=subprocess.run([binpath,"d"],input=data,capture_output=True,
        env={k:v for k,v in os.environ.items() if not k.startswith("HP_")})
    b=resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu=(b.ru_utime-a.ru_utime)+(b.ru_stime-a.ru_stime)
    return p,cpu
if __name__=="__main__":
    reps=int(sys.argv[1]); args=sys.argv[2:]
    items=list(meta)
    if "--" in args:
        i=args.index("--"); items=args[i+1:]; args=args[:i]
    bins=[]
    for a in args:
        path,_,lab=a.partition(":"); bins.append((path,lab or os.path.basename(path)))
    res={lab:{it:[] for it in items} for _,lab in bins}
    for r in range(reps):
        for it in items:
            data=open(os.path.join(BASE,"prof",it+".hp"),"rb").read()
            for path,lab in bins:
                p,cpu=run(path,data)
                assert p.returncode==0,(lab,it,p.stderr[-200:])
                assert hashlib.sha256(p.stdout).hexdigest()==meta[it]["sha"],(lab,it)
                res[lab][it].append(cpu)
                print(r,it,lab,round(cpu,3),flush=True)
                json.dump(res,open(os.path.join(BASE,"dectime-last.json"),"w"),indent=1)
    print(f"{'item':26s} {'trial':5s} {'px':>9s} "+" ".join(f"{lab:>10s}" for _,lab in bins))
    tot={lab:0 for _,lab in bins}
    for it in items:
        meds=[]
        for _,lab in bins:
            m=statistics.median(res[lab][it]); meds.append(m); tot[lab]+=m
        print(f"{it:26s} {meta[it]['trial']:5s} {meta[it]['w']*meta[it]['h']:9d} "+
              " ".join(f"{m:10.3f}" for m in meds)+
              (f"  ratio {meds[-1]/meds[0]:.3f}" if len(bins)>1 else ""))
    print(f"{'TOTAL median-sum':26s} {'':5s} {sum(meta[it]['w']*meta[it]['h'] for it in items):9d} "+
          " ".join(f"{tot[lab]:10.3f}" for _,lab in bins)+
          (f"  ratio {tot[bins[-1][1]]/tot[bins[0][1]]:.3f}" if len(bins)>1 else ""))
    json.dump(res,open(os.path.join(BASE,"dectime-last.json"),"w"),indent=1)
