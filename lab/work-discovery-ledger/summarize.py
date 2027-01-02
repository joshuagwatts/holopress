#!/usr/bin/env python3
"""Assemble ledger + oracle tables from archive.jsonl, ledger.jsonl,
oracles.jsonl. Gates per PRECOMMIT.md. Creator: Joshua Garrett Watts."""
import os, json, collections
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
ARCH = [json.loads(l) for l in open(os.path.join(HP, "work-merge14/archive.jsonl"))]
ORC = [json.loads(l) for l in open(os.path.join(BASE, "oracles.jsonl"))]
LED = [json.loads(l) for l in open(os.path.join(BASE, "ledger.jsonl"))] \
    if os.path.exists(os.path.join(BASE, "ledger.jsonl")) else []
TOTAL = sum(r["size"] for r in ARCH)
print(f"archive items={len(ARCH)} total={TOTAL}")
# classes
def cls(n):
    if n.startswith("cathedral"): return "cathedral"
    if n.startswith("flat") or n == "screenshot-1": return "flat"
    if n in ("photo-ish", "footage-1-crop512", "footage-3-crop512"): return "photo"
    if n.startswith("alpha-") and n not in ("alpha-gradient", "alpha-logo"): return "alpha"
    return "trivial"
by = collections.defaultdict(list)
for r in ARCH: by[cls(r["item"])].append(r)
for c, rs in sorted(by.items()):
    s = sum(r["size"] for r in rs); px = sum(r["w"] * r["h"] for r in rs)
    print(f"CLASS {c}: items={len(rs)} bytes={s} share={s/TOTAL*100:.2f}% "
          f"bpp={s*8/px:.3f} hdr={collections.Counter(r['hdr3'] for r in rs)}")
print(f"header total={9*len(ARCH)} share={9*len(ARCH)/TOTAL*100:.4f}%")
hosts = collections.Counter()
for r in ARCH:
    ch = [x for x in r["log"] if "chosen" in x][-1]
    hosts[(r["hdr3"], ch.split("size")[0].strip())] += r["size"]
for k, v in hosts.most_common():
    print(f"HOST hdr{k[0]} {k[1]}: bytes={v} share={v/TOTAL*100:.2f}%")
print("\nLEDGER REPS")
for r in LED:
    if "error" in r: print(r); continue
    s = r["size"]
    print(f"{r['item']}: size={s} m14={r['merge14_size']} eq={s==r['merge14_size']} "
          f"sha={r['sha_exact']} lit={r['literal_bytes']/s*100:.1f}% "
          f"copy={r['copy_bytes']/s*100:.1f}% palid={r['palette_id_bytes']/s*100:.1f}% "
          f"run={r['run_bytes']/s*100:.2f}% other={r['other_bytes']/s*100:.2f}% "
          f"side+flush={r['side_plus_flush_bytes']:.0f}B hdr={9/s*100:.3f}% "
          f"litch={[round(x) for x in r['literal_ch_bytes']]}")
# oracles: (label, baseline_fn, oracle_key, applicable_fn)
ORACLES = [
 ("O1 pred-global vs MED", lambda r: r["base_grb_med"], "O1_pred_global", lambda r: True),
 ("O2 pred-tile64 vs pred-global", lambda r: r["O1_pred_global"], "O2_pred_tile64", lambda r: True),
 ("O3 context-fine vs coarse", lambda r: r["O3_context_coarse_ref"], "O3_context_fine", lambda r: True),
 ("O4 transform-best vs grb", lambda r: r["base_grb_med"], "O4_transform", lambda r: True),
 ("O5 palette16k vs palette4k", lambda r: r["O5_palette4096"], "O5_palette16384", lambda r: r["uniq_colors"] > 4096),
 ("O6 copy8 vs copy4", lambda r: r["O6_copy_token"], "O6_copy8", lambda r: True),
 ("O7 tile-mode vs global-best", lambda r: min(r["base_grb_med"], r["O6_copy_token"]), "O7_tile_mode", lambda r: True),
 ("O8 alpha-split vs unsplit", lambda r: r["O8_unsplit"], "O8_alpha_special", lambda r: True),
 ("O9 joint-pair vs indep", lambda r: r["O9_indep_heldout"], "O9_joint_pair", lambda r: True),
 ("O10 ols-tile128 vs best(global-ols,MED)", lambda r: min(r["O10_ols_global"], r["base_grb_med"]), "O10_ols_tile128", lambda r: True),
 ("O11 scan-best vs raster", lambda r: r["base_grb_med"], "O11_scan", lambda r: True),
 ("O12 matchrun vs copy4", lambda r: r["O6_copy_token"], "O12_matchrun", lambda r: True),
]
print(f"\nORACLES items={len(ORC)}")
res = {}
for label, base_fn, key, app_fn in ORACLES:
    rows = [r for r in ORC if app_fn(r)]
    ub = sum(base_fn(r) - r[key] for r in rows)
    app_bytes = sum(r["merge14"] for r in rows)
    ub_app = ub / app_bytes * 100 if app_bytes else 0
    ub_full = ub / TOTAL * 100
    # per class
    per = {}
    for c in sorted(set(r["class"] for r in rows)):
        cr = [r for r in rows if r["class"] == c]
        per[c] = (sum(base_fn(r) - r[key] for r in cr) /
                  sum(r["merge14"] for r in cr) * 100)
    gate = "GRADUATE" if (ub_app >= 2 and ub_full >= 0.5) else \
           "WATCH" if ub_app >= 0.5 else "KILL"
    # per-class exception
    class_bytes = {c: sum(r["size"] for r in by[c]) for c in by}
    exc = [c for c, v in per.items() if v >= 5 and class_bytes[c] / TOTAL >= 0.10]
    if exc and gate != "GRADUATE": gate = f"GRADUATE(class:{','.join(exc)})"
    res[label] = dict(ub_bytes=ub, ub_app=ub_app, ub_full=ub_full, per=per,
                      gate=gate, n=len(rows), app_bytes=app_bytes)
    scaled = sum((base_fn(r) - r[key]) * min(1.0, r["merge14"] / base_fn(r))
                 if base_fn(r) > 0 else 0 for r in rows)
    print(f"{label}: n={len(rows)} UB={ub:,.0f}B ub_app={ub_app:.2f}% "
          f"scaled_app={scaled/app_bytes*100:.2f}% scaled_full={scaled/TOTAL*100:.2f}% "
          f"ub_full={ub_full:.2f}% gate={gate} perclass=" +
          " ".join(f"{c}:{v:.2f}%" for c, v in per.items()))
json.dump(res, open(os.path.join(BASE, "oracle_summary.json"), "w"), indent=1)
# standalone scheme vs merge14 (context)
print("\nSTANDALONE scheme vs merge14 (signed headroom %, aggregate all items)")
for key in ["base_grb_med", "O1_pred_global", "O3_context_fine", "O5_palette4096",
            "O6_copy_token", "O9_joint_colorid", "O10_ols_global", "O12_rle"]:
    s = sum(r[key] for r in ORC); m = sum(r["merge14"] for r in ORC)
    print(f"{key}: scheme={s:,.0f} vs m14={m:,} headroom={(m-s)/m*100:.2f}%")
