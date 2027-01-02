#!/usr/bin/env python3
"""Held-out TEST bench, hash-exact RGBA8. Resumable jsonl."""
import hashlib, io, json, os, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
from PIL import Image
BASE=os.path.dirname(os.path.abspath(__file__)); HP=os.path.dirname(BASE)
HPBIN=os.path.join(HP,'work-merge15/hp6merge15'); CJXL=os.path.join(HP,'tools/cjxl'); DJXL=os.path.join(HP,'tools/djxl')
FM4=os.path.join(HP,'rivals/fm4/repo/c/fm4')
rows=[json.loads(l) for l in open(os.path.join(BASE,'manifest.jsonl')) if json.loads(l)['split']=='test']
def run(cmd,inp=None,env=None,timeout=600):
    t=time.time(); p=subprocess.run(cmd,input=inp,capture_output=True,env=env,timeout=timeout)
    return p,time.time()-t
def hp(raw,var,tier):
    env={k:v for k,v in os.environ.items() if not k.startswith('HP_')}; env.update(HP_TIER=tier,**{var:'1'})
    p,te=run([HPBIN,'e','256','256'],raw,env)
    if p.returncode: return len(p.stdout),False,te,0,p.stderr[-200:].decode(errors='replace')
    env2={k:v for k,v in os.environ.items() if not k.startswith('HP_')}
    q,td=run([HPBIN,'d'],p.stdout,env2)
    return len(p.stdout),hashlib.sha256(q.stdout).hexdigest()==hashlib.sha256(raw).hexdigest(),te,td,''
def cjxl(raw,effort):
    im=Image.frombytes('RGBA',(256,256),raw)
    with tempfile.TemporaryDirectory() as d:
        png=os.path.join(d,'i.png'); j=os.path.join(d,'i.jxl'); o=os.path.join(d,'o.png')
        im.save(png)
        p,te=run([CJXL,png,j,'-e',str(effort),'-d','0','--keep_invisible=1','--quiet'])
        if p.returncode: return 0,False,te,0,p.stderr[-200:].decode(errors='replace')
        q,td=run([DJXL,j,o,'--quiet'])
        back=np.asarray(Image.open(o).convert('RGBA')).tobytes() if q.returncode==0 else b''
        return os.path.getsize(j),hashlib.sha256(back).hexdigest()==hashlib.sha256(raw).hexdigest(),te,td,''
def webp(raw):
    im=Image.frombytes('RGBA',(256,256),raw); b=io.BytesIO(); t=time.time()
    im.save(b,'WEBP',lossless=True,method=6,exact=True); te=time.time()-t; data=b.getvalue()
    back=Image.open(io.BytesIO(data)).convert('RGBA').tobytes()
    return len(data),hashlib.sha256(back).hexdigest()==hashlib.sha256(raw).hexdigest(),te,0,''
def fm4(raw):
    a=np.frombuffer(raw,np.uint8).reshape(256,256,4); opaque=bool((a[:,:,3]==255).all())
    inp=a[:,:,:3].tobytes() if opaque else raw
    with tempfile.TemporaryDirectory() as d:
        i=os.path.join(d,'i.raw'); e=os.path.join(d,'i.fm4'); o=os.path.join(d,'o.raw'); open(i,'wb').write(inp)
        args=[FM4,'enc','-t','1','4']+(['image','256'] if opaque else ['bytes'])+[i,e]
        p,te=run(args)
        if p.returncode: return 0,False,te,0,p.stderr[-200:].decode(errors='replace')
        q,td=run([FM4,'dec','-t','1',e,o])
        back=open(o,'rb').read() if os.path.exists(o) else b''
        ok=hashlib.sha256(back).hexdigest()==hashlib.sha256(inp).hexdigest()
        return os.path.getsize(e),ok,te,td,'rgb24' if opaque else 'rgba-bytes'
CODECS={
 'merge14-archive':lambda r:hp(r,'HP_MERGE14','archive'),
 'merge15-archive':lambda r:hp(r,'HP_MERGE15','archive'),
 'merge15-fast':lambda r:hp(r,'HP_MERGE15','fast'),
 'cjxl-e9':lambda r:cjxl(r,9),'cjxl-e10':lambda r:cjxl(r,10),
 'webp-m6':webp,'fm4':fm4}
def one(task):
    r,codec=task; raw=open(os.path.join(BASE,'corpus',r['id']+'.rgba'),'rb').read()
    try: size,ok,te,td,note=CODECS[codec](raw)
    except Exception as e: size,ok,te,td,note=0,False,0,0,repr(e)[:200]
    return dict(id=r['id'],cls=r['cls'],tier=r['tier'],codec=codec,size=size,pass_=ok,enc_s=round(te,3),dec_s=round(td,3),note=note)
if __name__=='__main__':
    codecs=sys.argv[1].split(','); jobs=int(sys.argv[2]) if len(sys.argv)>2 else 4
    limit=int(sys.argv[3]) if len(sys.argv)>3 else 0
    sel=rows[:limit] if limit else rows
    cls=os.environ.get('CLASSES')
    if cls: sel=[r for r in sel if r['cls'] in cls.split(',')]
    out=os.path.join(BASE,os.environ.get('OUT','results.jsonl')); done=set()
    if os.path.exists(out) and not limit:
        for l in open(out): d=json.loads(l); done.add((d['id'],d['codec']))
    per=int(os.environ.get('ARCHIVE_PER_CLASS','0'))
    def keep(r,c):
        if per and c.endswith('-archive'):
            idx=int(r['id'].rsplit('-',1)[1]); return idx<per
        return True
    tasks=[(r,c) for r in sel for c in codecs if (r['id'],c) not in done and keep(r,c)]
    print('tasks',len(tasks),flush=True)
    with open(out,'a') as f, ThreadPoolExecutor(max_workers=jobs) as ex:
        for i,fut in enumerate(as_completed([ex.submit(one,t) for t in tasks])):
            row=fut.result()
            f.write(json.dumps(row)+'\n'); f.flush()
            if i%50==0: print(i,row,flush=True)
    print('done')
