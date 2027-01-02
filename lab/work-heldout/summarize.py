#!/usr/bin/env python3
import json, math, os, collections
BASE=os.path.dirname(os.path.abspath(__file__))
import glob
rows=[]; seen=set()
for fn in sorted(glob.glob(os.path.join(BASE,'results-*.jsonl'))):
    for l in open(fn):
        r=json.loads(l); k=(r['id'],r['codec'])
        if k not in seen: seen.add(k); rows.append(r)
by={}
for r in rows: by.setdefault(r['id'],{})[r['codec']]=r
codecs=['merge14-archive','merge15-archive','merge15-fast','cjxl-e9','cjxl-e10','webp-m6','fm4']
rivals=['cjxl-e9','cjxl-e10','webp-m6','fm4']
classes=sorted(set(r['cls'] for r in rows))
def geo(vals): return math.exp(sum(math.log(v) for v in vals)/len(vals)) if vals else float('nan')
print(f"items {len(by)} rows {len(rows)}")
for c in codecs:
    rs=[r for r in rows if r['codec']==c]
    print(c,'n',len(rs),'pass',sum(r['pass_'] for r in rs),'total',sum(r['size'] for r in rs),'enc_s',round(sum(r['enc_s'] for r in rs),1))
print('\nper-class geomean ratio merge15-archive / best-rival, / cjxl-e9 ; merge15-fast/best')
worst=[]
for cls in classes:
    ids=[i for i,d in by.items() if d.get('merge15-archive',{}).get('cls')==cls and all(c in d for c in codecs)]
    def ratio(codec,ref):
        vals=[]
        for i in ids:
            d=by[i]; denom=min(d[x]['size'] for x in rivals) if ref=='best' else d[ref]['size']
            if d[codec]['size'] and denom: vals.append(d[codec]['size']/denom)
        return geo(vals)
    r1,r2,r3=ratio('merge15-archive','best'),ratio('merge15-archive','cjxl-e9'),ratio('merge15-fast','best')
    worst.append((r1,cls)); print(cls,'n',len(ids),f"arch/best {r1:.4f} arch/e9 {r2:.4f} fast/best {r3:.4f}")
print('worst class arch/best',max(worst))
ids=[i for i,d in by.items() if all(c in d and d[c]['size']>0 for c in codecs)]
for codec in codecs[:3]:
    vals=[by[i][codec]['size']/min(by[i][x]['size'] for x in rivals) for i in ids if codec=='merge15-fast' or 'archive' in codec]
    print('overall geomean',codec,'/best-rival',round(geo(vals),4),'wins vs best',sum(v<1 for v in vals),'/',len(vals))
