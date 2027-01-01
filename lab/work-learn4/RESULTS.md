# HoloPress learned lane C — trunk CDF evaluator + RG shrinkage probe: RESULTS
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Pre-commit: PRECOMMIT.md (+4 amendments, all pre-eval/pre-probe or gradcheck).
Inputs: REPORT 2027-01-01r, work-v3int/SPEC.md, work-v3broad,
work-learn3. **Kodak not re-evaluated, no tuning on it.**
Data: Open Images CC BY 2.0 manifest/corpus read-only
(work-leap-learn2); primary eval val28 (val idx 12-39, center
256 crops, 1,835,008 px); val0-11 calibration only. Aggregates
only here; per-image rows in local results_*.json. No
install/site/push, no corpus redistribution.

## Verdict
Trunk fixed-point CDF evaluator **specified, prototyped in
Python+C, byte-identical, and rate-cheap**: evaluator error vs
float CDF is +0.000001 bpsp; B integer switched tax vs float
switched is +0.0014 bpsp at TOT=32768 (+0.0007 at 65536), inside
the pre-committed +0.002 gate. One gate **failed as written**:
max CDF deviation 42 units (gate <=4) — tail amplification where
alphabet mass is tiny; mean deviation 0.04-0.05 units and bits
impact ~0, but the gate is reported failed, not moved.
Surprise in honest accounting: integer alphabet-normalized
coding **beats** float host accounting by 0.034 bpsp all-channel
on val28 (2.888 vs 2.922) — prior float bpsp was pessimistic,
because host bits ignore that the decoder knows the value
alphabet. Host scale/data plan with exact-(R,G) B-head arm + sets
component: HOST_SCALE_PLAN.md. Probe: §4.

## 1. CDF evaluator (SPEC_TRUNK_CDF.md)
Integer mixture params (Q12 mu/ls/logits, cand, rmin) ->
CDF_at(k) k=0..256, TOT parameter (32768/65536/262144),
Q20 internal probability, normative sigmoid/exp/inv-scale
tables (23 KB, sha256 in spec), one reciprocal for alphabet
renormalization, saturation shortcut exact-equivalent.
Pointwise boundary evaluation is normative-equivalent to
materializing CDF[257]; decode search needs ~10 boundaries/
channel, not 257.
Correctness (G1): scalar Python == vectorized Python on 3,000
random parameter sets incl. extremes x 3 TOTs (0 mismatches,
monotone, freq>=1); C == Python on fixed vectors (FNV-1a of
all CDF values identical, db6894fece7d18d9); B exact-set stream
roundtrip SHA-256 exact on 2 val28 crops (stream 24,510 /
27,922 B vs ideal 196,022 / 223,314 bits; overhead ~53-61
bits/image incl. header byte, as work-v3int measured).

## 2. Rate: val28 c256 bpsp (pixel-weighted)
| measure | bpsp | vs float host |
|---|---:|---:|
| float host (unnormalized, prior accounting) | 2.9219 | — |
| float normalized base, sets off (B norm, GR float) | 2.9133 | -0.0086 |
| float exact sets / switched | 2.7440 | -0.1779 |
| integer CDF all-channel, sets off, TOT=32768 | 2.8881 | **-0.0338** |
| integer CDF all-channel, sets off, TOT=65536 | 2.8835 | -0.0384 |
| integer CDF all-channel, sets off, TOT=262144 | 2.8801 | -0.0418 |
| float CDF all-channel TOT=32768 (evaluator isolation) | 2.8881 | -0.0338 |
| B integer exact sets, GR float proxy, TOT=32768 | 2.7454 | +0.0014 vs float switched |
| B integer exact sets, GR float proxy, TOT=65536 | 2.7447 | +0.0007 vs float switched |
| **true integer switched (GR integer + B exact), TOT=32768** | **2.7170** | **-0.0270 vs float switched** |
| **true integer switched, TOT=65536** | **2.7133** | **-0.0307 vs float switched** |
| diagnostic: clamp-round materialized CDF, sets off | 2.8927 | -0.0293 |
| diagnostic: bit-wise Q14 ideal, sets off | 2.8791 | -0.0429 |

Reading:
- **Evaluator error is ~0**: integer CDF bits minus float CDF
  bits (same TOT rule) = +1.1e-6 bpsp. Q12 params + Q20/LUT
  arithmetic lose nothing measurable. G2 tax gates pass:
  all-channel integer vs float host -0.0338 (gate <=+0.002);
  B switched integer vs float switched +0.0014 (gate <=+0.002).
- **Alphabet normalization is a gain, not a tax, on val28.**
  Host float bits code residual p_raw over an unbounded
  alphabet; the decoder knows v in [0,255], and conditioning
  on that (denom = in-alphabet mass) recovers 0.034 bpsp
  all-channel net of freq quantization. Prior float bpsp
  (val28 switched 2.744, Kodak 2.575 cited) is therefore
  pessimistic by roughly this mechanism's amount on similar
  content — magnitude is content-dependent (calibration val0:
  denom ~1.004, normalization ~neutral there), so do not
  subtract 0.034 from Kodak or broad numbers without measuring.
- TOT: larger TOT keeps helping sets-off rate (freq-floor mass
  256/TOT shrinks): 32768->65536 saves 0.0046 bpsp all-channel,
  ->262144 another 0.0033. With B sets on, TOT65536 halves the
  switched tax vs float. **Recommendation: TOT=65536** for the
  learned format (inside existing range-coder total<=65536
  invariant; CDF buffer uint32[257] if materialized, pointwise
  path unaffected). TOT=262144 actual-stream overhead measured
  (val12/13, all-channel sets-off): overhead +0.00222 bpsp vs
  +0.00068 at 65536 and +0.00044 at 32768, but ideal gain still
  wins net (actual total val12 3.5617 vs 3.5638 vs 3.5685 bpsp;
  val13 4.4622 vs 4.4638 vs 4.4679). 262144 is the next spec-
  amendment candidate pending decoder roundtrip at q>=64 and
  B sets-on measurement; clamp-round and bit-wise
  diagnostics show alternative quantizations are in the same
  few-0.001 bpsp neighborhood, not a leap.
- G3 max CDF deviation **42 units, gate <=4 FAILED** (mean abs
  0.041/0.045/0.048 by channel; worst per channel on val33:
  G 2, R 4, B 42). Worst B pixel: B=0, residual alphabet
  [22,277], mixture mu~1.3-1.6 — in-alphabet mixture mass ~0,
  denom is the 256/65536 floor, so F=num/denom amplifies
  requantization in the far tail at boundary k=3. Those pixels
  carry negligible rate weight (evaluator bits error +1e-6
  bpsp). Future gate should be bits-weighted; this lane
  reports the failure as-is.
- Per-channel integer-vs-float-host (TOT=32768, sets off):
  G 1.3262 vs 1.3417 (-0.0155), R 0.7799 vs 0.7928 (-0.0128),
  B 0.7820 vs 0.7874 (-0.0055) bpsp contributions. Alphabet
  conditioning gains most on G/R, where value-range edges bind.

## 3. Cost (C, this shared VM, synthetic realistic params)
`cdf_eval.c`, gcc -O3 -march=native, thread CPU time, N=200k
channel-pixels, two runs (other lanes sharing VM; pessimistic):
- Materialize CDF[257]: ~2.0-2.1 us/chan-px (was 3.0-3.6 before
  saturation shortcut + reciprocal softmax).
- Pointwise decode search (chan_init + 8-boundary binary search
  + freq): ~0.40-0.58 us/chan-px.
Per pixel x3 channels pointwise ~1.2-1.7 us + B set layer
(38-81 ns/px, work-v3int) + trunk (18,828 MACs/px, no C yet).
CDF evaluation, not the set layer, is now the larger integer-
coding cost; pointwise is the design point and materialization
should not be the decode path. G4 (>500 ns/chan-px triggers
pointwise costing): materialize exceeds it, pointwise is at/
below it on this VM — pointwise costed and recommended.
Real-param C timing and trunk C remain owed (plan §8 step 2).

## 4. RG-head shrinkage probe
Frozen trunk (int-sim h2), zero-init correction MLP
[h2, exact-(R,G) feats] -> delta to 12 B params; identical
h2-only control (RG feats zeroed, same seed/budget/data order).
Train split only (96 images, 786k px subsample, 1500 Adam steps
batch 8192, fixed budget, no val selection). Gradcheck passed
(ls clip kink: analytic right-derivative vs central difference
differ as expected). Train B bits/px: base 2.4524, control
2.3689, RG 2.3652. Eval once, val28 c256 float accounting:

| arm | none (sets off) | exact sets | switched | set gain |
|---|---:|---:|---:|---:|
| base host | 2.9133 | 2.7440 | 2.7440 | 0.1693 |
| control (h2-only correction) | 2.8847 | 2.7278 | 2.7278 | 0.1569 |
| RG (exact (R,G) feats) | 2.8855 | 2.7286 | 2.7286 | 0.1569 |

- **RG-specific shrinkage: none.** Set gain RG 0.15695 vs
  control 0.15687 (shrinkage -0.05%, i.e. zero); RG total is
  +0.0007 bpsp *worse* than control. By the pre-committed rule,
  shrinkage is NOT claimed and this correction design (smooth
  global (R,G) features into a small MLP) is rejected as a
  lever at this scale.
- Apparent shrinkage vs base (7.3%) is entirely extra B-head
  capacity/refit: control alone improves val28 switched
  2.7440 -> 2.7278 (-0.0161) and none -0.0286. Host v2's B head
  is undertrained relative to a train-split refit — a cheap
  lever in its own right, distinct from exact-color info.
- Reading: h2 + SG transform + neighbor candidates renormalized
  by G already carry most smooth color-conditional structure;
  what sets capture is per-image exact-color repetition, which
  a global smooth (R,G) head cannot memorize. Plan updated:
  exact-(R,G) B head becomes a gated arm with no bpsp budgeted,
  sets remain the primary exact-color mechanism. Probe is a
  frozen-trunk lower bound — a retrained host with exact-color
  embeddings could differ — but the burden of proof is now on
  that design, measured against a control arm like this one.

## 5. Host scale/data plan
HOST_SCALE_PLAN.md: B head exact (R,G) + R head exact G,
exact-(R,G) sets retained switch-protected, license-clean
OI scale-up (20k -> 100k, per-image CC BY verification,
frozen broad held-out), GPU training 500M-1B px-samples,
QAT final phase, staged gates G0-G4 (val28 c512 switched
<=2.38 integer, broad, integer/decode, Kodak one-shot only
after val gates, kill criteria). Current host+sets still
loses to merge10 archive on every comparable item; plan is
a research track with kill gates, not a rescue claim.

## 6. What is NOT proven
- Trunk upstream integer spec (features/matmul/state/adjust
  emitting Q12 params bit-identically) — boundary stated in
  SPEC_TRUNK_CDF.md §7, owed next.
- Integer switched totals are ideal bits; actual stream adds
  range-coder overhead +0.00044/+0.00068 bpsp at TOT
  32768/65536 (measured val12/13 all-channel sets-off) plus
  model side-info
  (~19.5 KB uncounted, prior convention).
- TOT=262144 decoder roundtrip + B sets-on rate; real-param C CDF timing;
  trunk C decode speed.
- Probe is frozen-trunk diagnostic, not scaled-host evidence.
- No Kodak, broad-class, alpha, or grain re-evaluation this
  lane; broad set-gain numbers remain work-v3broad's.
5-10% all fronts NOT achieved. Next: trunk integer spec + C
skeleton at current weights, data Phase A audit, GPU harness
reproduction — in that order (plan §8). Install/site Joshua go.

## Reproduce
```
python3 test_cdf.py            # scalar/vec/C-vector correctness
gcc -O3 -march=native -o cdf_eval cdf_eval.c && ./cdf_eval testvec
./cdf_eval bench 200000        # materialize vs pointwise
python3 eval_cdf.py            # val28 CDF tax (~11 min shared VM)
python3 eval_gr.py             # per-channel integer bits
python3 probe_rg.py            # shrinkage probe
python3 range_overhead.py      # TOT actual-stream overhead
```
