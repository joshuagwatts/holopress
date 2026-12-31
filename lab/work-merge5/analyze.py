#!/usr/bin/env python3
"""Compare merge5 results.jsonl vs merge4 published results
(../work-merge4/results.jsonl, deterministic sizes; ref binary
byte-identity spot-checked in compat.py). Prints totals, W/T/L,
losses, hdr wins, cathedral/alpha subsets, CPU sums, profile labels."""
import json, collections, re, sys
m5 = {}
for l in open("results.jsonl"):
    r = json.loads(l); m5[(r["variant"], r["item"])] = r
m4 = {}
for l in open("../work-merge4/results.jsonl"):
    r = json.loads(l); m4[(r["variant"], r["item"])] = r

for tier in ("fast", "archive"):
    items = [i for (v, i) in m4 if v == f"merge4-{tier}"]
    rs = [m5[(f"merge5-{tier}", i)] for i in items if (f"merge5-{tier}", i) in m5]
    bs = [m4[(f"merge4-{tier}", i)] for i in items if (f"merge5-{tier}", i) in m5]
    size = sum(r["size"] for r in rs); bsize = sum(r["size"] for r in bs)
    wins = [(r["item"], r["size"] - b["size"], r["hdr3"]) for r, b in zip(rs, bs) if r["size"] < b["size"]]
    losses = [(r["item"], r["size"] - b["size"], r["hdr3"]) for r, b in zip(rs, bs) if r["size"] > b["size"]]
    print(f"\nmerge5-{tier}: n={len(rs)}/{len(items)} pass={sum(r['pass'] for r in rs)} "
          f"size={size} vs merge4 {bsize} ({size-bsize:+d}, {100*(size/bsize-1):+.2f}%) "
          f"W/T/L={len(wins)}/{len(rs)-len(wins)-len(losses)}/{len(losses)}")
    print(f"  enc_cpu={sum(r['enc_cpu'] for r in rs):.1f} dec_cpu={sum(r.get('dec_cpu',0) for r in rs):.1f} "
          f"wall_sum={sum(r['enc_wall'] for r in rs):.1f}")
    print("  hdr counts:", dict(sorted(collections.Counter(r["hdr3"] for r in rs).items())))
    if losses: print("  LOSSES:", losses)
    for r, b in zip(rs, bs):
        if r["size"] != b["size"]:
            print(f"  {r['item']:28s} {b['size']:>9} -> {r['size']:>9} {r['size']-b['size']:+7d} hdr{b['hdr3']}->{r['hdr3']} cpu {r['enc_cpu']:.1f}")
    cath = [i for i in items if i.startswith("cathedral-")]
    alpha = [f"alpha-{k}" for k in (1, 2, 3, 4)]
    for label, subset in (("cathedral6", cath), ("alpha1-4", alpha)):
        s5 = sum(m5[(f"merge5-{tier}", i)]["size"] for i in subset if (f"merge5-{tier}", i) in m5)
        s4 = sum(m4[(f"merge4-{tier}", i)]["size"] for i in subset if (f"merge5-{tier}", i) in m5)
        print(f"  {label}: {s5} vs merge4 {s4} ({s5-s4:+d})")
    gates = collections.Counter()
    for r in rs:
        for l in r["log"]:
            if l.startswith("scout2"):
                gates[l.split()[1]] += 1
    print("  scout2 gate logs:", dict(gates.most_common()))
