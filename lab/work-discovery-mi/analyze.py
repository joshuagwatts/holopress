#!/usr/bin/env python3
"""Aggregate lane-B results. Creator: Joshua Garrett Watts / Holowatts.
Primary pool = archive32 minus noise. Projection: per-item gain/sample x
full samples /8, minus gated-trial signaling 5 bits/image.
Cluster bootstrap over items (seed fixed)."""
import os, json, math
import numpy as np
BASE = os.path.dirname(os.path.abspath(__file__))
import glob
rows = []
for fn in sorted(glob.glob(os.path.join(BASE, "results-*.json"))):
    if os.path.basename(fn) in ("results-a.json", "results-b.json"): continue
    rows += json.load(open(fn))["rows"]
feats = json.load(open(sorted(glob.glob(os.path.join(BASE, "results-*.json")))[0]))["features"]
assert len({r["item"] for r in rows}) == len(rows), "dup items"
assert len(rows) == 32, len(rows)
prim = [r for r in rows if r["item"] != "noise"]
prim_bytes = sum(r["merge14_size"] for r in prim)
all_bytes = sum(r["merge14_size"] for r in rows)
print(f"items {len(rows)} primary {len(prim)} prim_bytes {prim_bytes} all {all_bytes}")
print(f"sampled samples prim {sum(r['samples'] for r in prim)} "
      f"nll0b/sample {sum(r['nll0_bits'] for r in prim)/sum(r['samples'] for r in prim):.4f} "
      f"v1 {sum(r['nll0_v1_bits'] for r in prim)/sum(r['samples'] for r in prim):.4f} "
      f"weak {sum(r['nll_weak_bits'] for r in prim)/sum(r['samples'] for r in prim):.4f}")
for cls in sorted(set(r["class"] for r in prim)):
    rs = [r for r in prim if r["class"] == cls]
    print(f"class {cls}: n={len(rs)} bytes={sum(r['merge14_size'] for r in rs)} "
          f"nll0b/sample={sum(r['nll0_bits'] for r in rs)/sum(r['samples'] for r in rs):.4f} "
          f"items={[r['item'] for r in rs]}")

rng = np.random.default_rng(20270102)
out = {}
for name, levels, kind in feats:
    def agg(rs):
        g = sum(r["gains"][name]["gain_ipf_bits"] for r in rs)
        n = sum(r["samples"] for r in rs)
        proj = sum(r["gains"][name]["gain_ipf_bits"] / r["samples"] * (r["w"] * r["h"] * 4)
                   for r in rs) / 8 - 5 * len(rs) / 8
        return g, n, proj
    g, n, proj = agg(prim)
    # bootstrap over primary items: pooled gain/sample and projected %
    boots, bootp = [], []
    for _ in range(2000):
        idx = rng.integers(0, len(prim), len(prim))
        rs = [prim[i] for i in idx]
        gg, nn, pp = agg(rs)
        boots.append(gg / nn); bootp.append(pp / sum(r["merge14_size"] for r in rs) * 100)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    plo, phi = np.percentile(bootp, [2.5, 97.5])
    pos_bytes = sum(r["merge14_size"] for r in prim if r["gains"][name]["gain_ipf_bits"] > 0)
    nocopy = sum(r["gains"][name]["gain_nocopy_ipf_bits"] for r in prim)
    byclass = {}
    for cls in sorted(set(r["class"] for r in prim)):
        rs = [r for r in prim if r["class"] == cls]
        _, _, pp = agg(rs)
        byclass[cls] = {"proj_bytes": pp, "pct_class_bytes": pp / sum(r["merge14_size"] for r in rs) * 100,
                        "gain_per_sample": sum(r["gains"][name]["gain_ipf_bits"] for r in rs) / sum(r["samples"] for r in rs)}
    # excl alpha-logo sensitivity
    rs2 = [r for r in prim if r["item"] != "alpha-logo"]
    _, _, proj2 = agg(rs2)
    out[name] = {
        "levels": levels, "kind": kind,
        "gain_per_sample": g / n, "ci95": [float(lo), float(hi)],
        "proj_bytes": proj, "proj_pct_primary": proj / prim_bytes * 100,
        "proj_pct_ci95": [float(plo), float(phi)],
        "proj_pct_excl_alpha_logo": proj2 / sum(r["merge14_size"] for r in rs2) * 100,
        "pos_byte_share": pos_bytes / prim_bytes,
        "nocopy_retention": nocopy / g if g > 0 else None,
        "plugin_mi_per_sample": sum(r["gains"][name]["plugin_mi_bits"] for r in prim) / n,
        "gain_v1_per_sample": sum(r["gains"][name]["gain_v1_bits"] for r in prim) / n,
        "gain_v1_cf_per_sample": sum(r["gains"][name]["gain_v1_cf_bits"] for r in prim) / n,
        "gain_a16_per_sample": sum(r["gains"][name]["gain_bits"] for r in prim) / n,
        "gain_a2_per_sample": sum(r["gains"][name]["gain_a2_bits"] for r in prim) / n,
        "noise_gain_per_sample": [r["gains"][name]["gain_ipf_bits"] / r["samples"]
                                  for r in rows if r["item"] == "noise"][0],
        "by_class": byclass,
        "per_item_proj_bytes": {r["item"]: r["gains"][name]["gain_ipf_bits"] / r["samples"]
                                * (r["w"] * r["h"] * 4) / 8 for r in prim},
    }
json.dump({"prim_bytes": prim_bytes, "all_bytes": all_bytes, "features": out,
           "rows_meta": [{k: r[k] for k in ("item", "class", "w", "h", "merge14_size",
                                            "samples", "nll0_bits", "nocopy_samples")}
                         for r in rows]},
          open(os.path.join(BASE, "summary.json"), "w"), indent=1)
for kind in ("novel", "partial", "combo", "known", "event", "control"):
    print(f"\n== {kind} (ranked by projected % primary) ==")
    for name, v in sorted(((k, v) for k, v in out.items() if v["kind"] == kind),
                          key=lambda kv: -kv[1]["proj_pct_primary"]):
        print(f"{name:24s} cf/s {v['gain_per_sample']:+.5f} CI[{v['ci95'][0]:+.5f},{v['ci95'][1]:+.5f}] "
              f"proj {v['proj_bytes']:+9.0f}B {v['proj_pct_primary']:+.3f}% pctCI[{v['proj_pct_ci95'][0]:+.3f},{v['proj_pct_ci95'][1]:+.3f}] "
              f"posB {v['pos_byte_share']:.2f} nocopyRet {v['nocopy_retention'] if v['nocopy_retention'] is None else round(v['nocopy_retention'],2)} "
              f"a2 {v['gain_a2_per_sample']:+.5f} a16 {v['gain_a16_per_sample']:+.5f} plugin {v['plugin_mi_per_sample']:.5f} "
              f"v1cf {v['gain_v1_cf_per_sample']:+.5f} exclAL {v['proj_pct_excl_alpha_logo']:+.3f}% noise {v['noise_gain_per_sample']:+.5f}")
# parity / mod4 pooled
for probe in ("parity", "mod4"):
    n = sum(r["samples"] for r in prim)
    print(probe, "nll/s", round(sum(r[probe]["nll_bits"] for r in prim) / n, 5),
          "cf_nll/s", round(sum(r[probe]["nll_cf_bits"] for r in prim) / n, 5),
          "cf_gains", {k: round(sum(r[probe]["gains_ipf"][k] for r in prim) / n, 5)
           for k in prim[0][probe]["gains_cf"]})
