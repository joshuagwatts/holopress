#!/usr/bin/env python3
"""Freeze manifest BEFORE downloading/generating any image."""
import csv, hashlib, json, os, random
BASE=os.path.dirname(os.path.abspath(__file__)); SEED=20270101
rows=[]
with open(os.path.join(BASE,'oi-test-metadata.csv'),newline='') as f:
    meta=[r for r in csv.DictReader(f) if r['License']=='https://creativecommons.org/licenses/by/2.0/' and r['Rotation'] in ('0.0','')]
meta.sort(key=lambda r:r['ImageID'])
random.Random(SEED).shuffle(meta)
# author split: hash author profile -> dev/test, take 120 each, unique authors preferred
dev,test,seen=set(),[],set(); dlist=[]
for r in meta:
    auth=r['AuthorProfileURL'] or r['Author']
    if auth in seen: continue
    seen.add(auth)
    bucket='test' if int(hashlib.sha256(auth.encode()).hexdigest(),16)%2 else 'dev'
    tgt=test if bucket=='test' else dlist
    if len(tgt)<120:
        tgt.append(r)
    if len(test)>=120 and len(dlist)>=120: break
assert len(test)==120 and len(dlist)==120,(len(test),len(dlist))
for split,lst in (('dev',dlist),('test',test)):
    for i,r in enumerate(lst):
        rows.append(dict(id=f"photo-{split}-{i:03d}",tier='A',cls='photo',split=split,
            source='open-images-test',image_id=r['ImageID'],
            url=f"https://open-images-dataset.s3.amazonaws.com/test/{r['ImageID']}.jpg",
            original_url=r['OriginalURL'],landing_url=r['OriginalLandingURL'],
            license=r['License'],author=r['Author'],author_profile=r['AuthorProfileURL'],
            title=r['Title'],original_md5_b64=r['OriginalMD5'],seed=SEED))
classes=[('B','screenshot-ui'),('B','flat-art'),('B','alpha'),('B','palette-text'),('C','gradient'),('C','texture-noise')]
for tier,cls in classes:
    for var in range(60):
        split='dev' if var%2==0 else 'test'
        rows.append(dict(id=f"{cls}-{split}-{var//2:03d}",tier=tier,cls=cls,split=split,
            source=f'procedural:{cls}:variant{var%6}',variant=var,seed=SEED+var*7919+int(hashlib.sha256(cls.encode()).hexdigest()[:4],16)))
assert len(rows)==600 and sum(r['split']=='test' for r in rows)==300
with open(os.path.join(BASE,'manifest.jsonl'),'w') as f:
    for r in rows: f.write(json.dumps(r,sort_keys=True)+'\n')
print('rows',len(rows),'test',sum(r['split']=='test' for r in rows))
