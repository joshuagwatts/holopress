#!/usr/bin/env python3
"""Analyze screen jsonls vs flatclose archive incumbent sizes."""
import json,sys,glob
inc={json.loads(l)['item']:json.loads(l) for l in open('archive-flatclose.jsonl')}
rows=[]
for f in sys.argv[1:]:
    rows += [json.loads(l) for l in open(f)]
by={}
for r in rows: by.setdefault(r['item'],[]).append(r)
for item in sorted(by, key=lambda i:-inc[i]['size']):
    rs=sorted(by[item],key=lambda r:r['size'])
    print(f"\n{item} incumbent={inc[item]['size']} hdr{inc[item]['hdr3']}")
    for r in rs:
        d=r['size']-inc[item]['size']
        print(f"  {r['label']:10s} {r['size']:7d} {d:+7d} ({100*d/inc[item]['size']:+.2f}%) cpu{r['enc_cpu']:.1f} pass={r['pass']}")
