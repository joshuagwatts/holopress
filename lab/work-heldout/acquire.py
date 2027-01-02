#!/usr/bin/env python3
"""Acquire AFTER freeze push b2eef25. Local only, never redistributed."""
import base64, hashlib, io, json, os, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
import gen
BASE=os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(BASE,'corpus'),exist_ok=True)
rows=[json.loads(l) for l in open(os.path.join(BASE,'manifest.jsonl'))]
def crop256(im):
    im=im.convert('RGBA'); w,h=im.size; s=min(w,h,256)
    # center crop to min dim then if >256 center 256; if <256 pad replicate edge
    im=im.crop(((w-s)//2,(h-s)//2,(w-s)//2+s,(h-s)//2+s))
    if s<256:
        a=np.pad(np.asarray(im),((0,256-s),(0,256-s),(0,0)),mode='edge'); im=Image.fromarray(a)
    return im
def one(r):
    out=os.path.join(BASE,'corpus',r['id']+'.rgba')
    rec=dict(id=r['id'],cls=r['cls'],split=r['split'])
    if r['cls']=='photo':
        data=urllib.request.urlopen(r['url'],timeout=60).read()
        rec['download_sha256']=hashlib.sha256(data).hexdigest(); rec['download_bytes']=len(data)
        rec['md5_matches_original']=base64.b64encode(hashlib.md5(data).digest()).decode()==r['original_md5_b64']
        im=crop256(Image.open(io.BytesIO(data)))
        raw=im.tobytes()
    else:
        raw=gen.make(r['cls'],r['seed'],r['variant']).tobytes()
    assert len(raw)==256*256*4
    open(out,'wb').write(raw); rec['rgba_sha256']=hashlib.sha256(raw).hexdigest()
    return rec
with ThreadPoolExecutor(max_workers=8) as ex:
    recs=list(ex.map(one,rows))
with open(os.path.join(BASE,'acquired.jsonl'),'w') as f:
    for r in recs: f.write(json.dumps(r,sort_keys=True)+'\n')
print('acquired',len(recs),'photo md5 match',sum(r.get('md5_matches_original',False) for r in recs))
