#!/usr/bin/env python3
"""Compare merge6 results.jsonl vs merge5 published results
(../work-merge5/results.jsonl, deterministic sizes; ref binary
byte-identity spot-checked in compat.py)."""
import json, collections
m6 = {}
for l in open("results.jsonl"):
    r = json.loads(l); m6[(r["variant"], r["item"])] = r
m5 = {}
for l in open("../work-merge5/results.jsonl"):
    r = json.loads(l); m5[(r["variant"], r["item"])] = r

for tier in ("fast", "archive", "edit"):
    items = [i for (v, i) in m5 if v == f"merge5-{tier}"]
    rs = [m6[(f"merge6-{tier}", i)] for i in items if (f"merge6-{tier}", i) in m6]
    bs = [m5[(f"merge5-{tier}", i)] for i in items if (f"merge6-{tier}", i) in m6]
    if not rs:
        print(f"merge6-{tier}: no rows"); continue
    size = sum(r["size"] for r in rs); bsize = sum(r["size"] for r in bs)
    wins = [(r["item"], r["size"] - b["size"], r["hdr3"]) for r, b in zip(rs, bs) if r["size"] < b["size"]]
    losses = [(r["item"], r["size"] - b["size"], r["hdr3"]) for r, b in zip(rs, bs) if r["size"] > b["size"]]
    print(f"\nmerge6-{tier}: n={len(rs)}/{len(items)} pass={sum(r['pass'] for r in rs)} "
          f"size={size} vs merge5 {bsize} ({size-bsize:+d}, {100*(size/bsize-1):+.2f}%) "
          f"W/T/L={len(wins)}/{len(rs)-len(wins)-len(losses)}/{len(losses)}")
    print(f"  enc_cpu={sum(r['enc_cpu'] for r in rs):.1f} (merge5 pub {sum(b['enc_cpu'] for b in bs):.1f}) "
          f"dec_cpu={sum(r.get('dec_cpu',0) for r in rs):.2f} (merge5 pub {sum(b.get('dec_cpu',0) for b in bs):.2f})")
    print("  hdr counts:", dict(sorted(collections.Counter(r["hdr3"] for r in rs).items())))
    if losses: print("  LOSSES:", losses)
    for r, b in zip(rs, bs):
        if r["size"] != b["size"]:
            print(f"  {r['item']:28s} {b['size']:>9} -> {r['size']:>9} {r['size']-b['size']:+7d} hdr{b['hdr3']}->{r['hdr3']} cpu {r['enc_cpu']:.1f}")
    cath = [i for i in items if i.startswith("cathedral-")]
    alpha = [f"alpha-{k}" for k in (1, 2, 3, 4)]
    for label, subset in (("cathedral6", cath), ("alpha1-4", alpha)):
        sub = [i for i in subset if (f"merge6-{tier}", i) in m6 and (f"merge5-{tier}", i) in m5]
        if sub:
            s6 = sum(m6[(f"merge6-{tier}", i)]["size"] for i in sub)
            s5 = sum(m5[(f"merge5-{tier}", i)]["size"] for i in sub)
            print(f"  {label}: {s6} vs merge5 {s5} ({s6-s5:+d})")
    trials = sum(1 for r in rs for l in r["log"] if l.startswith("search trial"))
    mixg = [r["item"] for r in rs if r["hdr3"] == 21]
    print(f"  search trials spent: {trials}; hdr21 wins: {mixg}")
