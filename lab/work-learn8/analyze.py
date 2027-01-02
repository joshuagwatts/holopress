#!/usr/bin/env python3
"""Gate analysis from selection.json + results.json (work-learn8).
Prints exact numbers for RESULTS.md. No new evaluation."""
import os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sel = json.load(open(os.path.join(HERE, "selection.json")))
res = json.load(open(os.path.join(HERE, "results.json")))
meta = json.load(open(os.path.join(HERE, "constants_meta.json")))
v = res["val28_c256"]; br = res["bridge"]
print("selected", sel["best_candidate"])
print("candidates:")
for c in sel["candidates"]:
    print(" ", c)
print("hist:")
for h in sel["hist"]:
    print(" ", h)
print(f"gn median {sel['gn_median']:.3f} p95 {sel['gn_p95']:.3f} "
      f"max {sel['gn_max']:.3f} clip_frac {sel['clip_frac']:.3f}")
print(f"val28 c256 none {v['none_bpsp']:.4f} exact {v['exact_bpsp']:.4f} "
      f"coarse {v['coarse_bpsp']:.4f} switched {v['switched_bpsp']:.4f}")
print(f"gain {v['exact_gain_bpsp']:.4f} modes {v['mode_counts']} "
      f"applied {v['exact_applied_frac']:.4f} hit {v['exact_hit_rate']:.4f} "
      f"keys {v['exact_keys_mean']:.0f}")
print("bits_ch", [round(x, 4) for x in v["bits_ch_bpsp"]])
print(f"bridge float {br['val28_c256_float_host_bpsp']:.4f} "
      f"qatsim {br['val28_c256_qatsim_host_bpsp']:.4f} "
      f"tax_vs_float {br['integer_tax_vs_float']:+.4f} "
      f"int_vs_qatsim {br['integer_vs_qatsim']:+.4f}")
print("G1 switched<=2.80", v["switched_bpsp"] <= 2.80,
      "sets-off<=2.97", v["none_bpsp"] <= 2.97)
print("G2 switched<2.8436 (learn7)", v["switched_bpsp"] < 2.8436,
      "sets-off<3.0199 (learn7)", v["none_bpsp"] < 3.0199,
      "delta_switched", round(v["switched_bpsp"] - 2.843627618375935, 4),
      "delta_sets_off", round(v["none_bpsp"] - 3.019915666772853, 4))
a_hist = [h for h in sel["hist"] if h["step"] == sel["a_steps"]][0]
a_raw = [c for c in sel["candidates"] if c["kind"] == "Araw"][0]
g3i = a_raw["val12_qat"] - a_hist["val12_float_raw"]
print(f"G3(i) A-final raw QAT-sim {a_raw['val12_qat']:.4f} - float raw "
      f"{a_hist['val12_float_raw']:.4f} = {g3i:+.4f} <=+0.020", g3i <= 0.020,
      "clip1", round(a_raw.get("clip1", -1), 4),
      "clip2", round(a_raw.get("clip2", -1), 4))
print("G3(ii) int-qatsim<=+0.020", br["integer_vs_qatsim"] <= 0.020,
      round(br["integer_vs_qatsim"], 4))
print("G4 gain>=0.12", v["exact_gain_bpsp"] >= 0.12,
      "exact>=24/28", v["mode_counts"]["exact"] >= 24)
# G5 stability: checkpoint val12 vs running min, raw/EMA separately
for phase, keys in [("A", ["val12_float_raw", "val12_float_ema"]),
                    ("B", ["val12_qat_raw", "val12_qat_ema"])]:
    for key in keys:
        vals = [(h["step"], h[key]) for h in sel["hist"]
                if h["phase"] == phase and key in h]
        run_min, worst = None, (None, 0.0)
        for step, val in vals:
            if run_min is not None and val - run_min > worst[1]:
                worst = (step, val - run_min)
            run_min = val if run_min is None else min(run_min, val)
        print(f"G5 {phase} {key}: n={len(vals)} worst excursion "
              f"+{worst[1]:.4f} at step {worst[0]} "
              f"({'PASS' if worst[1] <= 0.10 else 'FAIL'})")
print("side info", meta["side_info_bytes"])
print("sa1 scalar", meta.get("sa1_scalar"), "sa2 min/med/max",
      meta["sa2_min_med_max"])
