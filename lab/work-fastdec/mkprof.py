#!/usr/bin/env python3
"""Make hdr33 prof files via bmh isolation single lite trial (sizes
cross-checked vs merge12 fast.jsonl); decode-timing helper.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib, subprocess
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
ID = "13,15,255,64,73,66,42,233,241,0"
LIT = "1,15,255,0,9,0,36,233,96,0"
ITEMS = {  # item: trial that won in merge12 fast bench
 "flat-logo-alpha-4":ID,"screenshot-1":LIT,"flat-logo-10":ID,
 "flat-art-1":LIT,"flat-ui-12":ID,"flat-logo-3":ID,
 "flat-art-13":LIT,"cathedral-nave-helix":ID,
 "flat-logo-5":ID}
def load(name):
    if name in META:
        w,h = META[name]
        return w,h,open(os.path.join(HP,"work-cjxl2/corpus",name+".rgba"),"rb").read()
    return flatcorpus.load(name)
def clean(extra):
    e={k:v for k,v in os.environ.items() if not k.startswith("HP_")}; e.update(extra); return e
if __name__=="__main__":
    bmh = sys.argv[1] if len(sys.argv)>1 else os.path.join(HP,"work-merge12/bmh12")
    ref = {json.loads(l)["item"]:json.loads(l) for l in open(os.path.join(BASE,"ref-fast.jsonl"))}
    os.makedirs(os.path.join(BASE,"prof"),exist_ok=True)
    meta={}
    for name,cfg in ITEMS.items():
        w,h,rgba=load(name)
        p=subprocess.run([bmh,"e",str(w),str(h)],input=rgba,capture_output=True,
            env=clean({"HP_BITMIX_CFG":cfg,"HP_BITMIX_LITE":"1",
                       "HP_BITMIX_MASK":"0x800f70fd"}))
        assert p.returncode==0,(name,p.stderr[-300:])
        assert len(p.stdout)==ref[name]["size"],(name,len(p.stdout),ref[name]["size"])
        assert hashlib.sha256(p.stdout).hexdigest()[:16]==ref[name]["file_sha"],name
        open(os.path.join(BASE,"prof",name+".hp"),"wb").write(p.stdout)
        open(os.path.join(BASE,"prof",name+".rgba"),"wb").write(rgba)
        meta[name]={"w":w,"h":h,"size":len(p.stdout),"hdr3":p.stdout[3],
                    "trial":"id" if cfg==ID else "lit",
                    "sha":hashlib.sha256(rgba).hexdigest(),
                    "file_sha":hashlib.sha256(p.stdout).hexdigest()[:16],
                    "ref_dec_cpu":ref[name]["dec_cpu"]}
        print(name,meta[name]["trial"],w,h,len(p.stdout),"OK",flush=True)
    json.dump(meta,open(os.path.join(BASE,"prof/meta.json"),"w"),indent=1)
