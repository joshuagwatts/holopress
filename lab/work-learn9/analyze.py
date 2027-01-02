#!/usr/bin/env python3
"""Gate analysis from selection.json + results.json (work-learn9).
Creator: Joshua Garrett Watts / Holowatts.
Prints exact numbers for RESULTS.md. No new evaluation."""
import os, json
HERE = os.path.dirname(os.path.abspath(__file__))
sel = json.load(open(os.path.join(HERE, "selection.json")))
res = json.load(open(os.path.join(HERE, "results.json")))
meta = json.load(open(os.path.join(HERE, "constants_meta.json")))
v = res["val28_c256"]; br = res["bridge"]
L8_SW, L8_OFF = 2.818359101805062, 2.99330569609356
print("selected", sel["best_candidate"])
print("candidates:")
for c in sel["candidates"]:
    print(" ", c)
print("hist:")
for h in sel["hist"]:
    print(" ", h)
print(f"gn window {sel['gn_window']} median {sel['gn_median']:.3f} "
      f"p95 {sel['gn_p95']:.3f} max {sel['gn_max']:.3f} "
      f"clip_frac {sel['clip_frac']:.3f}")
for name, vv in [("c256", v), ("c512", res.get("val28_c512"))]:
    if vv is None:
        continue
    print(f"val28 {name} px {vv['total_px']} none {vv['none_bpsp']:.6f} "
          f"exact {vv['exact_bpsp']:.6f} coarse {vv['coarse_bpsp']:.6f} "
          f"switched {vv['switched_bpsp']:.6f}")
    print(f"  gain {vv['exact_gain_bpsp']:.6f} modes {vv['mode_counts']} "
          f"applied {vv['exact_applied_frac']:.4f} "
          f"hit {vv['exact_hit_rate']:.4f} keys {vv['exact_keys_mean']:.1f} "
          f"coarse_applied {vv['coarse_applied_frac']:.4f} "
          f"coarse_hit {vv['coarse_hit_rate']:.4f} "
          f"coarse_keys {vv['coarse_keys_mean']:.1f}")
    print("  bits_ch", [round(x, 6) for x in vv["bits_ch_bpsp"]])
print(f"bridge float {br['val28_c256_float_host_bpsp']:.6f} "
      f"qatsim {br['val28_c256_qatsim_host_bpsp']:.6f} "
      f"tax_vs_float {br['integer_tax_vs_float']:+.6f} "
      f"int_vs_qatsim {br['integer_vs_qatsim']:+.6f} "
      f"qatsim-float {br['val28_c256_qatsim_host_bpsp']-br['val28_c256_float_host_bpsp']:+.6f}")
print("G1 switched<=2.80", v["switched_bpsp"] <= 2.80,
      round(v["switched_bpsp"] - 2.80, 6),
      "sets-off<=2.97", v["none_bpsp"] <= 2.97,
      round(v["none_bpsp"] - 2.97, 6))
print("G2 switched<learn8", v["switched_bpsp"] < L8_SW,
      "sets-off<learn8", v["none_bpsp"] < L8_OFF,
      "delta_switched", round(v["switched_bpsp"] - L8_SW, 6),
      "delta_sets_off", round(v["none_bpsp"] - L8_OFF, 6))
best = sel["best_candidate"]
g3i = best["val12_qat"] - best["val12_float"]
print(f"G3(i) selected val12 QAT-sim {best['val12_qat']:.6f} - float "
      f"{best['val12_float']:.6f} = {g3i:+.6f} <=+0.020", g3i <= 0.020,
      "clip1", round(best.get("clip1", -1), 6),
      "clip2", round(best.get("clip2", -1), 6))
print("G3(ii) int-qatsim<=+0.020", br["integer_vs_qatsim"] <= 0.020,
      round(br["integer_vs_qatsim"], 6))
print("G4 gain>=0.12", v["exact_gain_bpsp"] >= 0.12,
      "exact>=24/28", v["mode_counts"]["exact"] >= 24)
vals = [(h["step"], h["val12_float_raw"]) for h in sel["hist"]]
run_min, worst = None, (None, 0.0)
for step, val in vals:
    if run_min is not None and val - run_min > worst[1]:
        worst = (step, val - run_min)
    run_min = val if run_min is None else min(run_min, val)
print(f"G5 raw float: n={len(vals)} worst excursion +{worst[1]:.6f} "
      f"at step {worst[0]} ({'PASS' if worst[1] <= 0.10 else 'FAIL'}) "
      f"min {min(x[1] for x in vals):.6f} at "
      f"{min(vals, key=lambda x: x[1])[0]}")
print("side info", meta["side_info_bytes"])
print("sa1 scalar", meta.get("sa1_scalar"), "sa2 min/med/max",
      meta["sa2_min_med_max"])
