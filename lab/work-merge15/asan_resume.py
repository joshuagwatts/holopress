#!/usr/bin/env python3
"""Merge15 ASan/UBSan resume: single case from asan_merge15.py
(same cfgs, same per-case rng seed 1234, same 60 mutations),
for parallel completion after VM restarts interrupted the
sequential run twice (cases 1-4 printed PASS in asan.log /
asan-partial-pre-restart.log; case 5 encode/decode PASS in
the partial log, its mutations + tempgen cases 6-7 resumed
here). Usage: asan_resume.py CASE_INDEX_0BASED
Creator: Joshua Garrett Watts / Holowatts."""
import os,sys,hashlib,subprocess,random
BASE=os.path.dirname(os.path.abspath(__file__));HP=os.path.dirname(BASE)
sys.path.insert(0,os.path.join(HP,"work-flat2"))
import corpus as flatcorpus
import json
META=json.load(open(os.path.join(HP,"work-cjxl2/corpus/meta.json")))
def load(name):
    if name in META:
        w,h=META[name]
        return w,h,open(os.path.join(HP,"work-cjxl2/corpus",name+".rgba"),"rb").read()
    return flatcorpus.load(name)
def clean(extra):
    env={k:v for k,v in os.environ.items() if not k.startswith("HP_")}
    env.update(extra);env["ASAN_OPTIONS"]="detect_leaks=0";return env
def run(args,inp,env):
    p=subprocess.run([os.path.join(BASE,"bmh-asan")]+args,input=inp,
                     capture_output=True,env=clean(env),timeout=1800)
    return p.returncode,p.stdout,p.stderr.decode(errors="replace")
CASES=[("cathedral-nave-helix","13,15,191,64,73,226,42,155,241,31,61,27"),
       ("flat-shapes","2,15,253,0,9,64,36,159,248,191,29,255"),
       ("flat-shapes","0,207,255,0,9,160,42,143,40,18,1,26"),
       ("flat-shapes","0,15,255,0,9,64,36,159,248,255,31,15"),
       ("cathedral-nave-helix","0,15,255,0,9,64,36,159,248,130,31,0"),
       ("flat-shapes","13,15,255,0,201,66,42,239,241,27,0,59"),
       ("flat-shapes","1,15,255,0,9,224,42,239,40,19,0,27")]
item,cfg=CASES[int(sys.argv[1])]
bad=0
w,h,rgba=load(item)
rc,out,err=run(["e",str(w),str(h)],rgba,{"HP_BITMIX3":"1","HP_BITMIX_CFG":cfg})
ok=rc==0 and "sanitizer" not in err.lower()
rc2,dec,err2=run(["d"],out,{"HP_MERGE15":"0","HP_TEMPGEN":"0","HP_MERGE14":"0","HP_FLATCLOSE":"0"})
ok=ok and rc2==0 and hashlib.sha256(dec).hexdigest()==hashlib.sha256(rgba).hexdigest() \
    and "sanitizer" not in err2.lower()
print(item,cfg,len(out),"PASS" if ok else "FAIL",flush=True)
if not ok: bad+=1;print(err[-500:],err2[-500:])
rng=random.Random(1234)
for i in range(60):
    m=bytearray(out)
    for _ in range(rng.randint(1,4)):
        m[rng.randrange(len(m))]^=1<<rng.randrange(8)
    if i%3==0: m=m[:rng.randrange(9,len(m))]
    rcx,_,errx=run(["d"],bytes(m),{"HP_MERGE15":"0","HP_TEMPGEN":"0","HP_MERGE14":"0","HP_FLATCLOSE":"0"})
    if rcx<0 or "sanitizer" in errx.lower():
        bad+=1;print("mutation bad",item,i,rcx,errx[-300:],flush=True)
print("asan_resume case",sys.argv[1],"bad",bad,flush=True)
sys.exit(1 if bad else 0)
