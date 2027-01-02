#!/usr/bin/env python3
"""Flatclose compat: byte-identity vs merge13 ref when flatclose
off (APM-skip exactness), hdr36 hostile decode, old-decoder clean
reject, malformed hdr36/37 rejects, trunc/bitflip no-crash.
Creator: Joshua Garrett Watts / Holowatts."""
import os,sys,hashlib,subprocess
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
    env.update(extra);return env
def run(binary,args,inp,env):
    p=subprocess.run([os.path.join(BASE,binary)]+args,input=inp,
                     capture_output=True,env=clean(env),timeout=1200)
    return p.returncode,p.stdout
HOSTILE={"HP_FLATCLOSE":"0","HP_MERGE13":"0","HP_HOLES3":"0","HP_MERGE12":"0",
         "HP_BITMIXLITE":"0","HP_BITMIX_LITE":"1","HP_TIER":"edit",
         "HP_BITMIX_CFG":"9,9,9","HP_BITMIX_ONLY":"1"}
ok=fail=0
def check(label,cond):
    global ok,fail
    print(("PASS " if cond else "FAIL ")+label,flush=True)
    if cond: ok+=1
    else: fail+=1
# byte-identity flatclose-off vs merge13 ref (host binary)
for item in ("flat-shapes","cathedral-nave-helix"):
    w,h,rgba=load(item)
    for tier,env in [("archive",{"HP_TIER":"archive","HP_MERGE13":"1"}),
                     ("fast",{"HP_TIER":"fast","HP_MERGE13":"1"}),
                     ("plain",{"HP_TIER":"archive"})]:
        rc1,o1=run("hp6flatclose",["e",str(w),str(h)],rgba,env)
        rc2,o2=run("hp6merge13-ref",["e",str(w),str(h)],rgba,env)
        if tier=="plain" and item!="flat-shapes":
            # plain helix nondeterministic in merge13 ref itself
            # (same size, sha varies run-to-run; verified 2027-01-01)
            sha=hashlib.sha256(rgba).hexdigest()
            rcd1,d1=run("hp6flatclose",["d"],o1,HOSTILE)
            rcd2,d2=run("hp6merge13-ref",["d"],o2,HOSTILE)
            check(f"plain {item} size-eq+decode-exact size={len(o1)}/{len(o2)}",
                  len(o1)==len(o2) and hashlib.sha256(d1).hexdigest()==sha
                  and hashlib.sha256(d2).hexdigest()==sha)
        else:
            check(f"byte-ident {item} {tier} size={len(o1)}",rc1==0 and o1==o2)
# explicit HP_FLATCLOSE=0 + merge13 = merge13
w,h,rgba=load("flat-shapes")
rc1,o1=run("hp6flatclose",["e",str(w),str(h)],rgba,
           {"HP_TIER":"archive","HP_MERGE13":"1","HP_FLATCLOSE":"0"})
rc2,o2=run("hp6merge13-ref",["e",str(w),str(h)],rgba,
           {"HP_TIER":"archive","HP_MERGE13":"1"})
check("flatclose0=merge13",o1==o2)
# forced hdr36 trials: exact size, hostile decode, merge13 reject
for item,cfg,size in [
  ("flat-art-1","2,15,253,0,9,64,36,159,248,191,29,255",310625),
  ("screenshot-1","0,207,255,0,9,160,42,143,40,18,1,26",240403),
  ("cathedral-nave-helix","13,15,191,64,73,226,42,155,241,31,61,27",54978)]:
    w,h,rgba=load(item);sha=hashlib.sha256(rgba).hexdigest()
    rc,out=run("bmh",["e",str(w),str(h)],rgba,
               {"HP_BITMIX3":"1","HP_BITMIX_CFG":cfg})
    check(f"hdr36 {item} size={len(out)} hdr={out[3] if out else -1}",
          rc==0 and len(out)==size and out[3]==36)
    rc2,dec=run("bmh",["d"],out,HOSTILE)
    check(f"hdr36 {item} hostile exact",
          rc2==0 and hashlib.sha256(dec).hexdigest()==sha)
    rc3,dec3=run("bmh13-ref",["d"],out,HOSTILE)
    check(f"hdr36 {item} merge13 clean-reject rc={rc3}",rc3!=0 and not dec3)
    rc4,dec4=run("hp6merge13-ref",["d"],out,HOSTILE)
    check(f"hdr36 {item} merge13 host clean-reject rc={rc4}",rc4!=0)
    # truncations + bitflips no crash (rc 0/1, no signal)
    bad=0
    for cut in (len(out)//2,20,9):
        rcx,_=run("bmh",["d"],out[:cut],HOSTILE)
        if rcx<0: bad+=1
    for pos in (12,20,len(out)//2):
        m=bytearray(out);m[pos]^=0xFF
        rcx,_=run("bmh",["d"],bytes(m),HOSTILE)
        if rcx<0: bad+=1
    check(f"hdr36 {item} trunc/bitflip no-crash",bad==0)
    if item=="cathedral-nave-helix":
        m=bytearray(out);m[3]=35
        rcx,_=run("bmh",["d"],bytes(m),HOSTILE)
        check("hdr35+fcbits reject",rcx!=0)
        m=bytearray(out);m[3]=37
        rcx,_=run("bmh",["d"],bytes(m),HOSTILE)
        check("hdr37 reject",rcx!=0)
        m=bytearray(out);m[9+11]=11  # cfg12 without fc bits under hdr36
        rcx,_=run("bmh",["d"],bytes(m),HOSTILE)
        check("hdr36 no-fcbits reject",rcx!=0)
print(f"compat {ok}/{ok+fail}")
sys.exit(1 if fail else 0)
