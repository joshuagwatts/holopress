#!/usr/bin/env python3
"""Summarize merge16 bench jsonls vs merge15 refs / held-out rivals.
Usage: compare.py file.jsonl [file2.jsonl ...]
Prints per-variant totals and pairwise W/T/L vs merge15 same tier
(rows present in the jsonls, or curated refs from work-merge15,
or held-out merge15/rival rows from work-heldout/results-*.jsonl).
Creator: Joshua Garrett Watts / Holowatts."""
import collections, glob, json, math, os, sys
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
rows = []
for fn in sys.argv[1:]:
    rows += [json.loads(l) for l in open(os.path.join(BASE, fn))]
by = {}
for r in rows: by[(r['id'], r['var'])] = r
# external refs
ext = {}
for tier, fn in (('archive', 'archive.jsonl'), ('fast', 'fast.jsonl')):
    p = os.path.join(HP, 'work-merge15', fn)
    if os.path.exists(p):
        for l in open(p):
            d = json.loads(l)
            ext[(d['item'], f'merge15-{tier}')] = d['size']
rivals = collections.defaultdict(dict)
for fn in glob.glob(os.path.join(HP, 'work-heldout/results-*.jsonl')):
    for l in open(fn):
        d = json.loads(l)
        rivals[d['id']][d['codec']] = d
def geo(v): return math.exp(sum(math.log(x) for x in v) / len(v)) if v else float('nan')
for var in sorted(set(r['var'] for r in rows)):
    rs = [r for r in rows if r['var'] == var]
    print(f"{var}: n={len(rs)} pass={sum(r['pass_'] for r in rs)} "
          f"size={sum(r['size'] for r in rs)} "
          f"enc_cpu={sum(r['enc_cpu'] for r in rs):.1f} "
          f"dec_cpu={sum(r['dec_cpu'] for r in rs):.1f} "
          f"maxrss_kb={max(r['maxrss_kb'] for r in rs)}")
    tier = var.rsplit('-', 1)[1]
    ref = f'merge15-{tier}'
    pairs = []
    for r in rs:
        refsize = None
        if (r['id'], ref) in by: refsize = by[(r['id'], ref)]['size']
        elif (r['id'], ref) in ext: refsize = ext[(r['id'], ref)]
        elif ref in rivals.get(r['id'], {}):
            d = rivals[r['id']][ref]
            refsize = d['size'] if d['pass_'] else None
        if refsize: pairs.append((r, refsize))
    if pairs and var != ref:
        w = sum(r['size'] < s for r, s in pairs)
        t = sum(r['size'] == s for r, s in pairs)
        lo = [(r['id'], s, r['size']) for r, s in pairs if r['size'] > s]
        print(f"  vs {ref} (n={len(pairs)}): {w}W/{t}T/{len(lo)}L "
              f"delta={sum(r['size']-s for r, s in pairs)} "
              f"geo={geo([r['size']/s for r, s in pairs]):.4f}")
        for i, s, n in sorted(lo, key=lambda x: x[1] - x[2]):
            print(f"    LOSS {i} {s} -> {n} (+{n-s})")
    # per-class vs best rival (held-out ids only)
    cls_rs = [r for r in rs if r['id'] in rivals and r['size']]
    if cls_rs:
        for cls in sorted(set(r['cls'] for r in cls_rs)):
            crs = [r for r in cls_rs if r['cls'] == cls]
            ratios, ratios15 = [], []
            for r in crs:
                rv = [rivals[r['id']][c]['size'] for c in
                      ('cjxl-e9', 'cjxl-e10', 'webp-m6', 'fm4')
                      if c in rivals[r['id']]]
                if rv: ratios.append(r['size'] / min(rv))
                d = rivals[r['id']].get(ref)
                if d and d['pass_'] and d['size']:
                    ratios15.append(r['size'] / d['size'])
            print(f"  {cls}: n={len(crs)} geo/best-rival={geo(ratios):.4f} "
                  f"geo/{ref}={geo(ratios15):.4f} (n15={len(ratios15)})")
