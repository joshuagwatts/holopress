#!/usr/bin/env python3
"""Compare merge8 results.jsonl (+edit.jsonl) vs merge7 published
results (../work-merge7/results.jsonl + edit.jsonl, deterministic
sizes; ref binary byte-identity spot-checked in compat.py)."""
import json, collections, os
m8 = {}
for fn in ("results.jsonl", "edit.jsonl"):
    if os.path.exists(fn):
        for l in open(fn):
            r = json.loads(l); m8[(r["variant"], r["item"])] = r
m7 = {}
for fn in ("../work-merge7/results.jsonl", "../work-merge7/edit.jsonl"):
    for l in open(fn):
        r = json.loads(l); m7[(r["variant"], r["item"])] = r

for tier in ("fast", "archive", "edit"):
    items = [i for (v, i) in m7 if v == f"merge7-{tier}"]
    pairs = [(m8[(f"merge8-{tier}", i)], m7[(f"merge7-{tier}", i)])
             for i in items if (f"merge8-{tier}", i) in m8]
    if not pairs:
        print(f"merge8-{tier}: no rows"); continue
    rs = [a for a, b in pairs]; bs = [b for a, b in pairs]
    size = sum(r["size"] for r in rs); bsize = sum(r["size"] for r in bs)
    wins = [(r["item"], r["size"] - b["size"], r["hdr3"]) for r, b in pairs if r["size"] < b["size"]]
    losses = [(r["item"], r["size"] - b["size"], r["hdr3"]) for r, b in pairs if r["size"] > b["size"]]
    ident = sum(1 for r, b in pairs if r.get("file_sha") == b.get("file_sha"))
    print(f"\nmerge8-{tier}: n={len(rs)}/{len(items)} pass={sum(r['pass'] for r in rs)} "
          f"size={size} vs merge7 {bsize} ({size-bsize:+d}, {100*(size/bsize-1):+.2f}%) "
          f"W/T/L={len(wins)}/{len(rs)-len(wins)-len(losses)}/{len(losses)} "
          f"file-identical={ident}")
    print(f"  enc_cpu={sum(r['enc_cpu'] for r in rs):.1f} (merge7 pub {sum(b['enc_cpu'] for b in bs):.1f}) "
          f"dec_cpu={sum(r.get('dec_cpu',0) for r in rs):.2f} (merge7 pub {sum(b.get('dec_cpu',0) for b in bs):.2f})")
    print("  hdr counts:", dict(sorted(collections.Counter(r["hdr3"] for r in rs).items())))
    if losses: print("  LOSSES:", losses)
    for r, b in pairs:
        if r["size"] != b["size"]:
            print(f"  {r['item']:28s} {b['size']:>9} -> {r['size']:>9} {r['size']-b['size']:+7d} hdr{b['hdr3']}->{r['hdr3']} cpu {r['enc_cpu']:.1f} (m7 {b['enc_cpu']:.1f})")
    cath = [i for i in items if i.startswith("cathedral-")]
    alpha = [f"alpha-{k}" for k in (1, 2, 3, 4)]
    for label, subset in (("cathedral6", cath), ("alpha1-4", alpha)):
        sub = [(m8[(f"merge8-{tier}", i)], m7[(f"merge7-{tier}", i)])
               for i in subset if (f"merge8-{tier}", i) in m8 and (f"merge7-{tier}", i) in m7]
        if sub:
            s8 = sum(a["size"] for a, b in sub); s7 = sum(b["size"] for a, b in sub)
            print(f"  {label}: {s8} vs merge7 {s7} ({s8-s7:+d})")
    trials = sum(1 for r in rs for l in r["log"] if l.startswith("search trial"))
    print(f"  search trials spent: {trials}")
    for hdr in (24, 25, 26, 27):
        print(f"  hdr{hdr} wins: {[r['item'] for r in rs if r['hdr3'] == hdr]}")
    for lane in ("jlm", "pixbit", "holes", "kodak3"):
        go = sum(1 for r in rs for l in r["log"]
                 if l.startswith(f"cand {lane} gate") and l.rstrip().endswith("go=1"))
        print(f"  {lane} trials spent: {go}")
