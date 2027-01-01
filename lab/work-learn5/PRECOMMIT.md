# HoloPress learned lane — trunk upstream integer spec + C skeleton: PRE-COMMIT
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Written before any work-learn5 evaluation. Inputs:
work-learn4/HOST_SCALE_PLAN.md §8 step 2 (next in order),
work-learn4/SPEC_TRUNK_CDF.md §7 (upstream owed),
work-learn4/RESULTS.md (true integer switched val28 c256
2.7133 bpsp TOT=65536, sets-off integer 2.8835; TOT=65536
recommended), work-v3int/SPEC.md (B sets/range coder),
REPORT.md tail 2027-01-01s (merge11 archive 4,370,569,
32 items; host+sets lost every comparable item vs merge10).

## Deliverable (plan §8.2, candidates only)
Pure-integer trunk upstream of the CDF evaluator, at current
host v2 weights (work-learn3 ckpt_13.76M, int-sim Quant scales
calibrated on val12 only, cached in work-learn4): integer
feature extraction, int8-weight matmuls with integer
requantization, per-column recurrent state, EMA states, and
adjust stage, emitting exactly the Q12 mixture parameters of
SPEC_TRUNK_CDF.md §1. Python reference + C skeleton, byte-
identical outputs. End-to-end integer roundtrip (trunk ->
CDF evaluator -> G/R range coding + B exact-set layer,
TOT=65536) SHA-256 exact. No install/site/github, no corpus
redistribution, aggregates only in RESULTS.md.

Design frozen before eval:
- Weights int8 per-output-channel (existing Quant q/scales);
  every float scale/bias converted ONCE, offline, to integer
  constants (Q31 multiplier + shift requantization, Q12
  biases); decoder does no float, no libm.
- Activations int8 grids as int-sim (x: 127/3, a1/a2: sa1/sa2
  calibrated val12, h: /127, u: x64); pre-activations Q12.
- sigmoid/tanh via work-learn4 SIG_LUT only (tanh = 2sig(2t)-1).
- Adjust folded in integer arithmetic (lin /512, extra /64,
  tanh(R/6) via SIG_LUT, m=min(|R|,32)/32 exact).
- Output Q12 directly (finer than int-sim out_steps; any gain
  or tax is measured, not assumed).
- Feature formulas are normative integer rationals mirroring
  proto3.features (MED pred, EMA fixed-point 154/256 scale16);
  where float proto and integer formula could differ at a
  rounding boundary, the integer formula is the format.

## Hard rules
- Kodak test-only: NOT re-evaluated, no tuning on it. Cited
  aggregates only (2.575 +sets, lattice/host-blindness caveat).
- License-clean data only: read-only Open Images CC BY 2.0
  corpus/manifest (work-leap-learn2). val0-11 calibration/dev
  only; primary eval val28 (val 12-39, center 256). No
  parameter, scale, or design choice selected on val28; dev
  debugging on val0 + synthetic vectors only.
- B exact-(R,G) sets cap16, eps Q14, >=1% switch, TOT=65536
  (work-learn4 recommendation). Coarse mode not re-litigated.
- Honest vs merge11: learned host is a component/research
  track; no archive-codec claim. merge11 numbers cited from
  REPORT, not re-measured here; val28 is not in the merge
  corpus, so no direct tournament is claimed.

## Gates (val28 c256, pixel-weighted bpsp = bits/(3*px), ideal bits)
- G1 correctness: Python integer trunk == C trunk (Q12 params
  + recurrent state hash) on synthetic extreme vectors and
  >=2 real crops; full-RGB integer roundtrip SHA-256 exact
  on >=2 crops (G/R range + B exact sets, TOT=65536).
- G2 upstream tax: true integer switched (integer trunk +
  integer CDF + B exact sets, TOT=65536) <= 2.7133 + 0.002
  bpsp, and sets-off integer all-channel <= 2.8835 + 0.002.
  (2.7133/2.8835 = work-learn4 int-sim trunk converted to
  Q12; this lane replaces that conversion with a real integer
  trunk, so the delta is the upstream integerization tax.)
- G3 cost: C trunk ns/px measured on this VM (per-pixel
  serial shape stated honestly if EMA_h/state force it;
  MACs/px recomputed). No pass number pre-claimed; decode
  tier implication vs plan §2.4 (<=~25k MACs/px) reported.
- Secondary (not a gate): val28 c512 integer switched
  baseline for HOST_SCALE_PLAN G1 (<=2.38 future gate; float
  cited 2.540), if compute allows. Reported either way if run.
- Data Phase A (plan §8.3) and GPU harness (§8.4) are NOT
  this lane; no download/training here. Scale probe only as
  plan gates allow = not before G0 data audit + harness
  reproduction, so none claimed.

## Reporting
RESULTS.md: exact numbers, gate pass/fail as written, what
is NOT proven, next step in plan order. Aggregates only, no
per-image val rows, no Kodak rows.

## Amendment 1 (pre-val28, found by serial-decode test on synthetic/val0)
Host v2 feature extraction is not strictly causal as trained:
(a) edge padding fetches the current pixel (left column W/WW,
top row N/NN) and future pixels (top row NE/NNE, residual rNE);
(b) mincand R/B features (74/75) depend on current G via
candidate renormalization, before G is decoded.
A real integer codec cannot use either. Frozen fixes, applied
identically encoder/decoder, before any val28 evaluation:
(a) causal fetch: clamp coordinates; if the clamped pixel is
in the current row at xx>=x (not yet decoded), use (y,x-1);
if x=0 use (y-1,0); at (0,0) use constant SG (128,0,0) for
values and 0 for residuals. Interior pixels unchanged.
(b) feature candidates use Gfeat=pred_G instead of Gcur for
setsize/mincand features (setsize is invariant to the constant
shift; mincand R/B shifts by |R_G|). CDF candidate residuals
still use true Gcur after G is decoded. Single trunk pass
(two-pass staging rejected unless val0 dev shows catastrophic
tax; decision on calibration data only).
Border/feature-fix rate cost is part of the measured G2 tax
vs the int-sim baseline, not hidden. Gates unchanged.

## Amendment 2 (post val28 c256 eval, calibration-only ablation)
Val28 c256 causal-integer switched came in far above the G2
gate (RESULTS.md). Root-cause ablation was run on calibration
val0-11 only (ablate_mincand.py): non-causal true-G mincand
vs causal surrogates (pred/W/N/zero/cap6/cap12/half). No
surrogate recovers the gap; pred_G kept as the principled
definition (cap12's calibration gain is ~0.0003 bpsp, noise;
not adopted, and val28 was not re-evaluated with it). Gate
reported failed as written. Border-fetch cost isolated on
val0-11 (ablate_border.py, diagnostic). c512 causal baseline
run as the pre-committed secondary.
