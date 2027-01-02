#!/usr/bin/env python3
"""Merge15 vs merge14/flatclose/merge13 ref jsonl: size/file_sha/CPU.
Creator: Joshua Garrett Watts / Holowatts."""
import json, os
BASE = os.path.dirname(os.path.abspath(__file__))
def load(f):
    return {r["item"]: r for r in
            (json.loads(l) for l in open(os.path.join(BASE, f)))}
def summ(name, rows):
    print(name, len(rows), "size", sum(r["size"] for r in rows.values()),
          "enc_cpu", round(sum(r["enc_cpu"] for r in rows.values()), 2),
          "dec_cpu", round(sum(r["dec_cpu"] for r in rows.values()), 2),
          "pass", sum(r["pass"] for r in rows.values()),
          "maxrss_kb", max(r["maxrss_kb"] for r in rows.values()))
for tier, mine, refs in [
        ("archive", "archive.jsonl",
         [("merge14", "ref-merge14-archive.jsonl"),
          ("flatclose", "ref-flatclose-archive.jsonl"),
          ("merge13", "ref-merge13-archive.jsonl")]),
        ("fast", "fast.jsonl",
         [("merge14", "ref-merge14-fast.jsonl"),
          ("merge13", "ref-merge13-fast.jsonl")])]:
    a = load(mine); summ(f"merge15-{tier}", a)
    for rn, rf in refs:
        r = load(rf); summ(f"{rn}-{tier}", r)
        print(f" vs {rn}: W/T/L",
              sum(a[i]["size"] < r[i]["size"] for i in a),
              sum(a[i]["size"] == r[i]["size"] for i in a),
              sum(a[i]["size"] > r[i]["size"] for i in a),
              "size+file_sha identical",
              sum(a[i]["size"] == r[i]["size"]
                  and a[i]["file_sha"] == r[i]["file_sha"] for i in a),
              "/", len(a))

# per-item deltas vs merge14 (archive + fast)
for tier, mine, ref in [("archive","archive.jsonl","ref-merge14-archive.jsonl"),
                        ("fast","fast.jsonl","ref-merge14-fast.jsonl")]:
    a=load(mine); r=load(ref)
    print(f"\ndeltas {tier} vs merge14 (nonzero):")
    for i in a:
        d=a[i]["size"]-r[i]["size"]
        if d: print(f"  {i} {r[i]['size']} -> {a[i]['size']} ({d:+d}) hdr{a[i]['hdr3']}")
    cath=[i for i in a if i.startswith("cathedral-")]
    print(f"cathedral items {len(cath)}", cath)
    print(f"cathedral six merge15 {sum(a[i]['size'] for i in cath)} merge14 {sum(r[i]['size'] for i in cath)}")
    for i in ("flat-art-1","screenshot-1","cathedral-nave-helix"):
        if i in a: print(f"hole {i} merge15 {a[i]['size']} hdr{a[i]['hdr3']} merge14 {r[i]['size']}")
