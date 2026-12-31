#!/usr/bin/env python3
"""Assemble results.json from diag/proxy/quadrant outputs.
Kodak: aggregates only. Creator: Joshua Garrett Watts / Holowatts."""
import os, json, re
BASE = os.path.dirname(os.path.abspath(__file__))
def loadj(n):
    p = os.path.join(BASE, n)
    return json.load(open(p)) if os.path.exists(p) else None
corpus = loadj("diag_corpus.json") or []
rerun = loadj("diag_rerun.json") or []
kodak = loadj("diag_kodak.json") or []
proxy = loadj("proxy_raw.json") or {}
quad = loadj("quadrant.json") or []

DIAG = re.compile(r"DIAG (\S+) size=(\d+) other=([\d.]+) lit=([\d.]+) tok=([\d.]+) side=([\d.]+) vset=([\d.]+) cov=([\d.]+) esc=([\d.]+) ch=([\d.,]+)")
def diag_lines(row):
    out = []
    for l in row["log"]:
        m = DIAG.search(l)
        if m:
            out.append({"host": m.group(1), "size": int(m.group(2)),
                        **{k: float(m.group(i)) for i, k in
                           enumerate(["other","lit","tok","side","vset","cov","esc"], 3)},
                        "ch": [float(x) for x in m.group(10).split(",")]})
    return out
def pick(rows, item, size):
    for r in rows:
        if r["item"] == item and r["size"] == size:
            return r
    return None

measured = {}
# mirror cath cfg14
r = pick(corpus, "cathedral-nave-mirror", 54807)
d = [x for x in diag_lines(r) if x["size"] == 54807][0]
measured["cathedral-nave-mirror"] = {"host": "cath hdr19", "size": 54807,
    "lit": d["lit"], "vset_joint": d["vset"], "esc": d["esc"], "tile_mode_side": d["side"],
    "header": 21, "ch_lit": d["ch"], "ch_labels": ["A","Y","Co","Cg"]}
# helix mixg
r = pick(rerun, "cathedral-nave-helix", 62542)
d = [x for x in diag_lines(r) if x["size"] == 62542][0]
measured["cathedral-nave-helix"] = {"host": "mixg hdr21", "size": 62542,
    "lit": d["lit"], "tok": d["tok"], "cov": d["cov"], "tile_side": 135,
    "header": 25, "ch_lit_cov": d["ch"], "ch_labels": ["A","plane1","plane2","plane3"]}
# alpha-1 alpha2
r = pick(rerun, "alpha-1", 228675)
d = diag_lines(r)[0]
measured["alpha-1"] = {"host": "alpha2 hdr20", "size": 228675,
    "lit": d["lit"], "vset": d["vset"], "esc": d["esc"], "tile_mode_side": d["side"],
    "header": 21, "ch_lit": d["ch"], "ch_labels": ["A","Y","Co","Cg"]}
# alpha-photo fitpred
measured["alpha-photo"] = {"host": "fitpred hdr18", "size": 155659,
    "lit_residual_ans": 106329 + 1679, "vset": 43394.6, "esc": 1293.4,
    "weights_z": 2554, "header": 45, "ans_blob_side": 108366 - (106329 + 1679)}
# flat-logo-3 pixbit
r = pick(corpus, "flat-logo-3", 23417)
d = diag_lines(r)[0]
measured["flat-logo-3"] = {"host": "pixbit hdr25 cfg51", "size": 23417,
    "lit": d["lit"], "tok": d["tok"], "header": 18, "ch_lit": d["ch"],
    "ch_labels": ["A","G","R-G","B-G"]}
# flat-art-1 jlm meter
measured["flat-art-1"] = {"host": "jlm hdr24", "size": 358053,
    "lit": 334063, "covlit": 14557, "tok": 7491, "flag": 5554, "tile": 4344,
    "blob": 8739, "header": 31, "meter_note": "jlm meter bytes; sum exceeds stream by meter accounting overlap, see RESULTS"}
# screenshot holes/flat2 fam (winning set = last fam set)
measured["screenshot-1"] = {"host": "holes hdr26 / flat2", "size": 273743,
    "token_type": 49483, "palette_idx_residual": 159624, "hybrid_extra": 39864,
    "mtf": 10635, "lz": 6490, "len": 2800, "host_side": 272766 - (229033 + 39864),
    "patch_blob": 963, "header": 14}
# photo-ish escmix-photo
measured["photo-ish"] = {"host": "escmix-photo hdr22", "size": 116642,
    "lit_residual_ans": 97318, "hybrid_extra": 18078, "side_weights_blob_header": 116642 - 97318 - 18078}
# Kodak aggregate (4 held-out hdr27 winners, evenly spaced of 8)
agg = {"n_images": 0, "size": 0, "lit": 0.0, "tok": 0.0, "cov": 0.0,
       "ch": [0.0]*4, "size_ok": 0, "decode_ok": 0}
for r in kodak:
    d = [x for x in diag_lines(r) if x["size"] == r["size"]]
    if not d: continue
    d = d[-1]
    agg["n_images"] += 1; agg["size"] += r["size"]
    agg["lit"] += d["lit"]; agg["tok"] += d["tok"]; agg["cov"] += d["cov"]
    for i in range(4): agg["ch"][i] += d["ch"][i]
    agg["size_ok"] += bool(r["size_ok"]); agg["decode_ok"] += bool(r["decode_ok"])
agg["header_side_per_image"] = 25
agg["ch_labels"] = ["A", "plane1 (Y or G)", "plane2 (Co or R-G)", "plane3 (Cg or B-G)"]
measured["kodak_held_hdr27_subset_agg"] = agg

# proxy: strip kodak rows into aggregate
proxy_out = {}
rows = proxy if isinstance(proxy, list) else []
krows = [v for v in rows if v["item"].startswith("kodim")]
for v in rows:
    if not v["item"].startswith("kodim"):
        proxy_out[v["item"]] = v
if krows:
    def ssum(f): return sum(f(v) for v in krows)
    proxy_out["kodak_subset_agg"] = {
        "n_images": len(krows),
        "med_resid_entropy_total": ssum(lambda v: sum(v["med_resid_entropy_B_per_ch_AG_RG_BG"])),
        "heldout_coarse": ssum(lambda v: sum(v["heldout_nll_oddrows_B"]["coarse_ch_act8"])),
        "heldout_fine": ssum(lambda v: sum(v["heldout_nll_oddrows_B"]["fine_act8_prevres_gsign"])),
        "heldout_finer": ssum(lambda v: sum(v["heldout_nll_oddrows_B"]["finer_act16_prevres_wres"])),
        "tile64_oracle": ssum(lambda v: v["tile_predictor_oracle"]["64"]["oracle_B"]),
        "tile64_best_single": ssum(lambda v: v["tile_predictor_oracle"]["64"]["best_single_B"]),
        "tile256_oracle": ssum(lambda v: v["tile_predictor_oracle"]["256"]["oracle_B"]),
        "tile256_best_single": ssum(lambda v: v["tile_predictor_oracle"]["256"]["best_single_B"]),
        "palette_nll": ssum(lambda v: v["palette"]["palette_global_B"]),
    }

out = {"creator": "Joshua Garrett Watts / Holowatts",
       "candidate": "merge8 (HP_MERGE8=1, archive tier unless noted)",
       "measured_bit_allocation_bytes": measured,
       "proxy": proxy_out,
       "quadrant_oracle_fast": quad}
json.dump(out, open(os.path.join(BASE, "results.json"), "w"), indent=1)
print(json.dumps(measured, indent=1))
print("proxy items", list(proxy_out), "quad", len(quad))
