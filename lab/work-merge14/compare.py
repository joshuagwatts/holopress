#!/usr/bin/env python3
"""Merge14 vs flatclose/merge13 ref jsonl: size/file_sha/CPU.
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
         [("flatclose", "ref-flatclose-archive.jsonl"),
          ("merge13", "ref-merge13-archive.jsonl")]),
        ("fast", "fast.jsonl",
         [("merge13", "ref-merge13-fast.jsonl")])]:
    a = load(mine); summ(f"merge14-{tier}", a)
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
