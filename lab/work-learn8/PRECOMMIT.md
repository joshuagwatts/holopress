# HoloPress learned lane — raw calibration fix: PRE-COMMIT
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Written before any work-learn8 training or val28 evaluation.
Inputs: work-learn7 RESULTS/PRECOMMIT (best causal baseline:
val28 c256 integer switched 2.8436, sets-off 3.0199, exact-set
gain 0.1763; G1 <=2.80/<=2.97 FAILED by +0.0436/+0.0499;
selected ckpt_B600_raw, val12 QAT-sim 2.7450; A-final float
raw val12 2.7055). Learn7 disclosed calibration flaw: QAT
grids calibrated on phase-A-final EMA weights, whose
activations are much smaller than raw (EMA lag, decay 0.995);
A-final raw QAT-sim val12 was 3.2064 (a2 clip ~45-50%
throughout phase B), phase B spent its 200 steps recovering
to 2.7450, still +0.0396 above A-final float raw. Candidates
only, NOT merged. No REPORT/mainline/site/other-lane edits,
no install, no push; checkpoints/corpus stay local, never in
any push (parent handles). Aggregates only in RESULTS.md.
**Kodak: test-only, NOT evaluated in this lane.** Broad
classes NOT evaluated (scope, as learn7).

## Question
Does calibrating the QAT/integer activation grids from the
RAW phase-A-final weights (instead of EMA) recover the
learn7 calibration-mismatch cost and reach the unchanged G1
bar (val28 c256 integer switched <=2.80, sets-off <=2.97)?

## Pre-training diagnosis (calibration split only, disclosed)
diag_raw_cal.py on work-learn7 A-final checkpoints, val0-11
c256 only (no val28/broad/Kodak), before this pre-commit:
- Raw-calibrated scales are much wider: sa1 0.05277 vs
  EMA-cal 0.04123 (x1.280); sa2 median 0.10747 vs 0.05827
  (median per-channel ratio x2.15), max 0.35326 vs 0.12609.
  Recomputed EMA-cal scales match learn7 scales.npz exactly.
- Float val12: raw 2.7055, EMA 2.8497 (as learn7).
- QAT-sim val12, raw weights: EMA-cal grids 3.2064
  (clip1 0.83%, clip2 53.73%); **raw-cal grids 2.7103
  (clip1 0.10%, clip2 0.08%)** — quantization tax vs float
  raw only +0.0048, and already -0.0347 below learn7's
  selected B600 QAT-sim (2.7450) before any phase-B step.
- QAT-sim EMA weights: EMA-cal 2.8492, raw-cal 2.8472
  (wider grids do not hurt the smaller-activation weights).
- Learn7 B600-raw weights under raw-cal grids: 4.5720 —
  phase-B adapted its latent weights to the narrow grids;
  those weights are not reusable under corrected grids,
  hence retraining phase B (and phase A, for a clean,
  self-contained run) rather than re-gridding B600.
Reading: the mismatch, not the grid format, was the tax.
With matched grids phase B starts at ~2.710 val12 instead
of 3.206 and can spend its 200 steps improving the host
instead of recovering clip damage. Whether that reaches
G1 on val28 is the open question; no val28 number is
predicted or claimed here.

## Frozen design (learn7 protocol, two changes only)
Everything not listed as changed is identical to learn7:
architecture (19,126 params, 18,828 MACs/px), causal
features, data (existing Open Images CC BY 2.0
manifest/corpus read-only, work-leap-learn2, 600 train /
40 val, no new download; train split trains, val0-11
center-256 selection+calibration only, val28 = val12-39
center-256 primary eval once with frozen selected
checkpoint/constants), halo tiles (batch 8, tile 96, 3/4
steps halo-masked y>=16, 16<=x<=94, 1/4 full), init seed 0,
data rng 720000+step, Adam (0.9/0.999, eps 1e-8, carried
across phases), wd 1e-5 on matrices, grad clip 1.0,
phase A 400 steps lr warmup32 -> 1.4e-3 cosine -> 2.5e-4,
phase B QAT 200 steps lr 3.5e-4 cosine -> 2e-5, fake-quant
matching integer format v2 (int8 per-output-channel
weights; scalar int8 a1 grid; per-channel int8 a2 grid
folded into W3; x 3/127; u 1/64; h 1/127; z 1/256; biases
Q12; extra /64; lin /512; decay /256; output Q12;
straight-through, zero grad beyond activation clip),
checkpoints every 50 steps, selection = min val12 QAT-sim
over A-final raw/EMA + phase-B checkpoint raw/EMA, tie ->
earlier. Integer accounting identical: integer trunk v2 ->
Q12 -> integer CDF TOT=65536 -> G/R ideal freq bits + B
exact-(R,G) set layer (cap16, eps Q14 20 contexts, >=1%
switch, header byte counted); ideal bits, range overhead
~+0.0007 bpsp cited from work-learn4; side-info reported,
uncounted per prior convention. Bridge tiers val28 c256
sets-off: float / QAT-sim / integer, labeled. Sets reset
per image; exact primary, coarse measured.

Changes, pre-committed here and only these:
1. **Calibration source: RAW phase-A-final weights** (was
   EMA). Same estimator: a1 scalar step = global p99.9 of
   a1 on val0-11 / 127; a2 per-channel steps = per-channel
   p99.9, floored at median-positive-p99.9/16, / 127.
   Frozen for phase B, selection, integer format.
2. **EMA decay/start: decay 0.99 (was 0.995), EMA reset to
   raw weights at step 32** (end of warmup; was init from
   step 0, horizon ~200 steps, lagged raw at every learn7
   checkpoint and was never selected). EMA is passive — it
   does not affect the raw trajectory — so this only adds
   a potentially better selection candidate; attribution
   for the raw path stays clean. EMA-vs-raw gap reported
   either way.
3. **Phase A length: unchanged at 400 steps** (explicit
   decision, not an oversight). Rationale: diagnosis shows
   A-final raw under matched grids already beats learn7's
   selected checkpoint on val12; keeping phase A identical
   (same seed/rng/lr) isolates the calibration fix — the
   raw phase-A trajectory should reproduce learn7's
   (A-final float raw val12 2.7055; reported as a
   determinism check, not a gate, threading float assoc.
   may cause tiny drift). Longer phase A remains a
   separate future lane if G1 still misses.

No extension, no seed/lr/architecture retry based on
val28: if gates fail, reported as failed as written.

## Gates (frozen before training)
Baselines val28 c256 integer: learn7 (best causal)
switched 2.8436 / sets-off 3.0199 / gain 0.1763, val12
QAT-sim selected 2.7450. Leaked reference (not a gate, not
decodable): switched 2.7133.
- G1 primary (unchanged bar): val28 c256 integer switched
  <= 2.80 bpsp AND sets-off <= 2.97 bpsp. Miss either =
  FAIL as written.
- G2 beat learn7 baseline: switched < 2.8436 AND sets-off
  < 3.0199. (Can pass while G1 fails; both plain.)
- G3 quantization tax (redefined meaningfully; learn7's
  integer-minus-float-of-QAT-adapted-weights gate was
  vacuous at -1.99 and is not repeated): (i) val12
  A-final raw QAT-sim (raw-cal grids) - A-final float raw
  <= +0.020 bpsp (diagnosis on learn7 weights: +0.0048;
  learn7 EMA-cal equivalent was +0.5009); (ii) val28
  integer sets-off - QAT-sim sets-off <= +0.020 bpsp
  (learn7: -0.0343). Float-of-selected reported, not gated.
- G4 set gain: exact gain >= 0.12 bpsp and exact
  switch-chosen on >=24/28 images.
- G5 stability evidence (pass = all): (i) no phase-A/B
  checkpoint val12 (float in A, QAT-sim in B; raw and EMA
  separately) exceeds its running minimum by >0.10 bpsp;
  (ii) grad-norm median/p95/max + clip fraction reported;
  (iii) phase-B clip1/clip2 fractions reported (learn7
  clip2 was ~0.42-0.50; matched grids should be ~0.001
  at A-final — reported, the trajectory is the evidence);
  (iv) EMA-vs-raw val12 gap at selection reported.
- G6 correctness: (i) causality audit (features/pred/NR/
  G-candidates invariant to current/future pixels +
  current G, synthetic + val0); (ii) blockwise integer
  trunk == trunk_image (synthetic borders/tiny + val0/val1
  c256); (iii) C eval-bits == Python integer eval (small
  crops/synthetic); (iv) serial-causal full-RGB roundtrip
  SHA-256 exact (G/R range + B exact sets, TOT=65536) on
  synthetic + val0 crop. Any failure = no rate claim until
  fixed; fixes use dev/synthetic/val0-11 only.

## Reporting
RESULTS.md: exact val28 c256 bpsp switched/sets-off/exact/
coarse vs learn7 2.8436/3.0199, per-channel decomposition,
set gain/applied/hit, float/QAT-sim/integer bridge + G3
taxes, val12 trajectory + clip fractions + grad norms +
EMA gap, gate pass/fail as written, what is NOT proven,
kill/keep verdict. No per-image val rows in RESULTS.md
(local json only), no corpus/checkpoint export, NOT
merged. 5-10% all fronts status stated plainly.
