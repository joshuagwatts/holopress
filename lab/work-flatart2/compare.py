#!/usr/bin/env python3
"""Merge11 vs merge10 comparison: archive32 + fast34 never-worse,
W/T/L, cathedral six, holes, CPU. Reads archive.jsonl/fast.jsonl
here vs ../work-merge10/archive-copybit.jsonl + fast.jsonl, and
../work-bitmix3/archive-bitmix3.jsonl (size cross-check).
Creator: Joshua Garrett Watts / Holowatts."""
import json, os, sys
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
def load(p): return {r["item"]: r for r in map(json.loads, open(p))}
def summ(new, old, label):
    items = sorted(old)
    assert set(new) == set(old), (label, set(new) ^ set(old))
    W = sum(new[i]["size"] < old[i]["size"] for i in items)
    T = sum(new[i]["size"] == old[i]["size"] for i in items)
    L = sum(new[i]["size"] > old[i]["size"] for i in items)
    ns, os_ = sum(new[i]["size"] for i in items), sum(old[i]["size"] for i in items)
    print(f"{label}: n={len(items)} new={ns:,} old={os_:,} "
          f"delta={ns-os_:+,} ({100*(ns-os_)/os_:+.2f}%) W/T/L={W}/{T}/{L} "
          f"pass={sum(new[i]['pass'] for i in items)}/{len(items)} "
          f"enc_cpu={sum(new[i]['enc_cpu'] for i in items):.1f} vs "
          f"{sum(old[i]['enc_cpu'] for i in items):.1f} "
          f"dec_cpu={sum(new[i].get('dec_cpu',0) for i in items):.1f} vs "
          f"{sum(old[i].get('dec_cpu',0) for i in items):.1f}")
    for i in items:
        if new[i]["size"] != old[i]["size"]:
            print(f"  {i}: {new[i]['size']:,} vs {old[i]['size']:,} "
                  f"({new[i]['size']-old[i]['size']:+,}) hdr{new[i]['hdr3']}")
    return items

arch = load(os.path.join(BASE, "archive.jsonl"))
m10a = load(os.path.join(HP, "work-merge10/archive-copybit.jsonl"))
summ(arch, m10a, "archive32 merge11 vs merge10")
summ(arch, load(os.path.join(BASE, "archive-4trial.jsonl")),
     "archive32 merge11+flathost vs merge11 4-trial")
bm3 = load(os.path.join(HP, "work-bitmix3/archive-bitmix3.jsonl"))
diff = [i for i in arch if arch[i]["size"] != bm3[i]["size"]]
print("archive size diffs vs work-bitmix3 lane:", diff)
cath = [i for i in arch if i.startswith("cathedral-")]  # six, excl alpha-cathedral
print(f"cathedral {len(cath)}: merge11={sum(arch[i]['size'] for i in cath):,} "
      f"merge10={sum(m10a[i]['size'] for i in cath):,} fm4=384,803")
for i in ("flat-art-1", "screenshot-1", "cathedral-nave-helix", "cathedral-nave-mirror",
          "flat-shapes", "flat-ui-12"):
    if i in arch:
        print(f"  hole {i}: merge11={arch[i]['size']:,} merge10={m10a[i]['size']:,}")
fast = load(os.path.join(BASE, "fast.jsonl"))
m10f = load(os.path.join(HP, "work-merge10/fast.jsonl"))
summ(fast, m10f, "fast34 merge11 vs merge10")
sha_diff = [i for i in fast if fast[i].get("file_sha") != m10f[i].get("file_sha")]
print("fast file_sha diffs vs merge10:", sha_diff or "none (per-item identical)")
