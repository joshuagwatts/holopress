#!/usr/bin/env python3
"""Merge13 vs merge12 (and holes3 archive / fastdec fast):
archive32 + fast34 never-worse, W/T/L, cathedral six, holes
vs fm4, CPU, file_sha identity where claimed.
Creator: Joshua Garrett Watts / Holowatts."""
import json, os
BASE = os.path.dirname(os.path.abspath(__file__))
def load(p, var=None):
    return {r["item"]: r for r in map(json.loads, open(p))
            if var is None or r["variant"] == var}
def summ(new, old, label):
    items = sorted(old)
    assert set(new) == set(old), (label, set(new) ^ set(old))
    W = sum(new[i]["size"] < old[i]["size"] for i in items)
    T = sum(new[i]["size"] == old[i]["size"] for i in items)
    L = sum(new[i]["size"] > old[i]["size"] for i in items)
    ns, os_ = sum(new[i]["size"] for i in items), sum(old[i]["size"] for i in items)
    ne, oe = (sum(new[i]["enc_cpu"] for i in items),
              sum(old[i]["enc_cpu"] for i in items))
    nd, od = (sum(new[i].get("dec_cpu", 0) for i in items),
              sum(old[i].get("dec_cpu", 0) for i in items))
    sha_same = sum(new[i].get("file_sha") == old[i].get("file_sha")
                   for i in items)
    print(f"{label}: n={len(items)} new={ns:,} old={os_:,} "
          f"delta={ns-os_:+,} ({100*(ns-os_)/os_:+.3f}%) W/T/L={W}/{T}/{L} "
          f"pass={sum(new[i]['pass'] for i in items)}/{len(items)} "
          f"file_sha_same={sha_same}/{len(items)} "
          f"enc_cpu={ne:.1f} vs {oe:.1f} ({100*(ne-oe)/oe:+.1f}%) "
          f"dec_cpu={nd:.1f} vs {od:.1f} ({100*(nd-od)/od:+.1f}%)")
    for i in items:
        if new[i]["size"] != old[i]["size"]:
            print(f"  {i}: {new[i]['size']:,} vs {old[i]['size']:,} "
                  f"({new[i]['size']-old[i]['size']:+,}) hdr{new[i]['hdr3']} "
                  f"enc {new[i]['enc_cpu']:.1f} vs {old[i]['enc_cpu']:.1f} "
                  f"dec {new[i].get('dec_cpu',0):.2f} vs "
                  f"{old[i].get('dec_cpu',0):.2f}")
    return items

arch = load(os.path.join(BASE, "archive.jsonl"), "merge13-archive")
refa = load(os.path.join(BASE, "archive-merge12.jsonl"), "merge12-archive")
holes = load(os.path.join(BASE, "archive-holes3.jsonl"), "holes3-archive")
summ(arch, refa, "archive32 merge13 vs merge12")
summ(arch, holes, "archive32 merge13 vs holes3 (file_sha identity claim)")
cath = [i for i in arch if i.startswith("cathedral-")]
print(f"cathedral {len(cath)}: merge13={sum(arch[i]['size'] for i in cath):,} "
      f"merge12={sum(refa[i]['size'] for i in cath):,} fm4=384,803 "
      f"({100*(sum(arch[i]['size'] for i in cath)-384803)/384803:+.2f}%)")
for i, fm4 in (("flat-art-1", 310913), ("screenshot-1", 242698),
               ("cathedral-nave-helix", 55135),
               ("cathedral-nave-mirror", None), ("flat-shapes", None),
               ("flat-ui-12", None)):
    if i in arch:
        extra = (f" fm4={fm4:,} ({100*(arch[i]['size']-fm4)/fm4:+.2f}%)"
                 if fm4 else "")
        print(f"  hole {i}: merge13={arch[i]['size']:,} "
              f"merge12={refa[i]['size']:,}{extra}")
fast = load(os.path.join(BASE, "fast.jsonl"), "merge13-fast")
reff = load(os.path.join(BASE, "fast-merge12.jsonl"), "merge12-fast")
summ(fast, reff, "fast34 merge13 vs merge12 (size/file_sha identity claim)")
if os.path.exists(os.path.join(BASE, "fastdec.jsonl")):
    fd = load(os.path.join(BASE, "fastdec.jsonl"))
    if set(fd) == set(fast):
        summ(fast, fd, "fast34 merge13 vs fastdec lane")
print("fast hdr33 winners:",
      [(i, fast[i]["size"]) for i in sorted(fast) if fast[i]["hdr3"] == 33])
