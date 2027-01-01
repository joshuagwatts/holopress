#!/usr/bin/env python3
"""Compare sweep jsonl rows vs merge11 archive.jsonl sizes.
Usage: analyze.py file.jsonl [file2.jsonl ...]
Creator: Joshua Garrett Watts / Holowatts."""
import json, sys, collections
arch = {}
for l in open("archive.jsonl"):
    r = json.loads(l); arch[r["item"]] = r["size"]
rows = []
for f in sys.argv[1:]:
    rows += [json.loads(l) for l in open(f)]
by = collections.defaultdict(dict)
for r in rows:
    by[r["item"]][r["label"]] = r
labels = sorted({r["label"] for r in rows})
print("labels:", labels)
for item in by:
    a = arch.get(item)
    cells = []
    for lab in labels:
        r = by[item].get(lab)
        if r:
            cells.append(f"{lab}={r['size']}({r['size']-a:+d})"
                         f"{'' if r['pass'] else ' NODEC' if r['pass'] is None else ' FAIL'}")
    best = min(r["size"] for r in by[item].values())
    print(f"{item:24s} merge11={a} best_sweep={best} "
          f"tourn_min={min(a,best)} ({min(a,best)-a:+d})  " + " ".join(cells))
for lab in labels:
    rs = [r for r in rows if r["label"] == lab]
    wins = [r["item"] for r in rs if r["size"] < arch[r["item"]]]
    print(f"{lab}: n={len(rs)} pass={sum(1 for r in rs if r['pass'])}/{sum(1 for r in rs if r['pass'] is not None)} "
          f"enc_cpu={sum(r['enc_cpu'] for r in rs):.1f} "
          f"dec_cpu={sum(r.get('dec_cpu',0) for r in rs):.1f} "
          f"wins_vs_merge11={wins} "
          f"sum_delta_vs_merge11={sum(r['size']-arch[r['item']] for r in rs):+d}")
