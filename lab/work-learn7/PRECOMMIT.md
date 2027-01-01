# HoloPress learned lane B — host QAT/stability: PRE-COMMIT
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Written before any work-learn7 training or val28 evaluation.
Inputs: REPORT.md round 2027-01-01v; work-learn6 RESULTS/PRECOMMIT
(causal retrain G1 FAIL: val28 c256 integer switched 2.9199 vs
<=2.80, sets-off 3.1101, exact-set gain 0.1902; float host 3.0602;
integer tax +0.050 val28 / +0.108 val12; val12 trajectory spike
3.099 at step 168, grad norms routinely 15-75 clipped at 5; a2
per-channel p99.9 min/med/max 0/38.7/128.1 vs scalar clip 120.2);
work-learn5 RESULTS (best causal baseline: old leaked-trained
weights made causal, val28 c256 switched 2.8788, sets-off 3.0510,
set gain 0.1722); work-learn4 HOST_SCALE_PLAN/SPEC_TRUNK_CDF;
work-v3int set spec. Candidates only. No REPORT/mainline/site/
other-lane edits, no install, no push. Aggregates only in
RESULTS.md; per-image rows, checkpoints and corpus stay local.
**Kodak: test-only, NOT evaluated in this lane** (no tuning, no
re-eval; a same-size host fix does not meet the scaled-host
one-shot gate). No Kodak number is claimed causal.

## Question
Learn6 named three host bottlenecks: (1) training instability
(lr 4e-3, clip 5 with grad norms 15-75, val12 spike, float host
worse than old weights made causal); (2) scalar int8 activation
grid tax (bimodal a2 channels, no scalar step fixes it);
(3) border distribution shift (64x64 training tiles are 3.1%
border vs 0.78% of 256 crops; state/EMA propagate border errors).
Does one bundled fix — stabilized longer training + border-aware
halo tiles + QAT with per-channel activation grids — recover
toward the learn6 gate and/or beat the best causal baseline,
with a small integer tax? Bundled by design (one run fits the
shared VM); attribution between the three fixes is NOT claimed
beyond the diagnostics below.

## Pre-training diagnosis (calibration split only, disclosed)
diag_val12.py on work-learn6 ckpt_560, val0-11 c256 only (no
val28/broad/Kodak): float vs int-sim grid variants.
val12 float host 2.7508 bpsp (sets-off). Int-sim variants:
scalar a1/a2 grids 2.8785 (tax +0.1276); no activation quant
(weights/x/h/u/out only) 2.8471 (+0.0963); per-channel a2
unfolded 2.8524 (+0.1016, a1 scalar or per-channel identical
to 4dp); per-channel a1+a2 folded into W2/W3 quantization
2.7656 (+0.0148); **scalar a1 + per-channel a2 folded into W3
2.7562 (+0.0054)**. a1 per-channel p99.9 min/med/max
1.10/7.32/10.90 (no dead); a2 0/38.70/127.90 (6 dead of 80).
Reading: activation-grid tax is almost entirely the scalar a2
grid + unfolded weight quantization interaction; folding the
per-channel a2 scale into W3 quantization removes nearly all
of it post-hoc, before any QAT. Wider-scalar-grid variants
were started but stopped under shared-VM contention (load
>10) after the folded result; not completed, not used.
Design choice: scalar a1 grid + per-channel a2 grid folded
into W3, QAT fine-tune on top.
The diagnosis uses the selection/calibration split only, as
in learn5/6. qat.py forward/backward verified vs proto3 on
synthetic (bits diff 5e-8, grad rel diff <1e-6, mask invariance
exact) before training. Training matmuls use fastgemm.c
(own OpenMP sgemm; VM numpy links reference BLAS at
~0.35 GFLOPS measured) — infrastructure only, verified
against numpy (max diff ~1e-5 on trunk shapes).

## Frozen design (architecture/features unchanged)
- Architecture unchanged: subtract-green G,R|G,B|G; MED pred +
  direct-mu/adjust; per-column gated recurrent state dim32;
  EMA states; neighbor candidate sets K=6 in pmf; trunk
  76->80->80->36; 19,126 params; 18,828 MACs/px.
- Causal features identical to work-learn6 (causal.py copied):
  causal fetch (no current/future pixel at borders), feature
  candidates use pred_G (no current-G leak into trunk),
  fixed-point EMA (154/256, scale16). CDF candidates/adjust
  staging unchanged (true G after G stage is causal staging).
- Data: existing Open Images CC BY 2.0 manifest/corpus read-only
  (work-leap-learn2, 600 train / 40 val). No new download.
  Train split only for training; val0-11 (center 256) for
  checkpoint selection + activation-scale calibration only;
  val28 (val12-39, center 256) primary eval, evaluated once
  with the frozen selected checkpoint/constants. Broad classes
  NOT evaluated in this lane (scope/time; stated, not hidden).
- Border-aware tiles: batch 8, tile 96x96, same augmentation.
  3 of 4 steps halo-masked loss (mask y>=16, 16<=x<=94; warm-up
  rows/cols carry state/EMA and BPTT gradient but no direct
  loss); every 4th step full-tile loss (cold-border behavior
  still trained). Loss px/step: 50,560 halo / 73,728 full; total
  ~33.8M loss px-samples over 600 steps (learn6: 13.76M).
- Stability: init seed 0 (same as learn6), data rng 720000+step
  (new stream; batch/tile differ), Adam (0.9/0.999, eps 1e-8,
  state carried across phases), weight decay 1e-5 on matrices,
  grad clip 1.0 (was 5), EMA weights decay 0.995 evaluated at
  every checkpoint alongside raw.
- Phase A (float): 400 steps, lr warmup 32 to
  1.4e-3 (was 4e-3), cosine to 2.5e-4. Checkpoints every 50
  steps: val12 float raw + EMA recorded (stability evidence;
  phase-A checkpoints except final are not selection candidates).
- Calibration: a1 scalar step = global p99.9 of a1 on
  val0-11 under phase-A-final EMA weights / 127; a2
  per-channel steps sa2[j] = per-channel p99.9 of a2,
  floored at median-positive-p99.9/16, divided by 127. Frozen
  for phase B, selection scoring, and the integer format.
- Phase B (QAT): 200 steps, lr 3.5e-4 cosine to
  2e-5, fake-quantization matching integer format v2 (below):
  int8 per-output-channel weights; scalar int8 a1 grid;
  per-channel int8 a2 grid with scales folded into W3
  quantization; x grid 3/127;
  u grid 1/64; state h grid 1/127; z grid 1/256; biases Q12;
  extra /64; lin /512; decay /256; output Q12. Straight-through
  gradients, zero gradient beyond activation clip; clip
  fractions logged. Checkpoints every 50 steps + final: val12
  QAT-sim raw + EMA (selection metric) and val12 float raw+EMA
  (tax tracking).
- Selection (val0-11 only, frozen rule): candidates =
  phase-A-final raw/EMA + every phase-B checkpoint raw/EMA,
  all scored by val12 QAT-sim bpsp with the frozen scales;
  pick minimum, tie -> earlier. No extension, no seed/lr/
  architecture retry based on val28: if gates fail, the
  configuration is reported as failed as written.
- Integer format v2 (amendment to work-learn5 spec, stated):
  identical arithmetic except (i) a2 requant multipliers are a
  per-channel vector (1/(sa2_j*4096)); a1 scalar as before;
  (ii) W3 int8 weights quantize W3*sa2[:,None] per output
  column (activation scale folded in; a2q dimensionless
  0..127). Constants generated offline from selected
  checkpoint + frozen scales. Side-info bytes reported
  (multiplier count grows by 79), uncounted in bpsp per prior
  convention, stated.
- Integer accounting primary: integer trunk v2 -> Q12 params
  -> integer CDF TOT=65536 -> G/R ideal freq bits + B
  exact-(R,G) set layer (cap16, eps Q14 20 contexts, >=1%
  switch, header byte counted, as work-learn5/6). Ideal bits;
  range overhead cited from work-learn4 (~+0.0007 bpsp).
  Bridge tiers on val28 c256, labeled: float host sets-off,
  QAT-sim host sets-off, integer sets-off; integer tax =
  integer - float. B sets: exact primary, coarse measured,
  switch only at >=1% saving. Sets reset per image.

## Gates (frozen before training)
Baselines val28 c256 integer: best causal (learn5) switched
2.8788 / sets-off 3.0510 / gain 0.1722; learn6 retrain switched
2.9199 / sets-off 3.1101 / gain 0.1902, float 3.0602, tax +0.050.
Leaked references (not gates, not decodable): switched 2.7133.
- G1 primary recovery (same bar as learn6, not moved): val28
  c256 integer switched <= 2.80 bpsp AND sets-off <= 2.97 bpsp.
  Miss either = FAIL as written.
- G2 beat best causal baseline: switched < 2.8788 AND sets-off
  < 3.0510. (G2 can pass while G1 fails; both reported plainly.)
- G3 integer tax: val28 integer sets-off - float sets-off
  <= +0.020 bpsp (learn6: +0.050). QAT-sim vs integer gap also
  reported; no separate gate.
- G4 set gain: exact gain >= 0.12 bpsp and exact switch-chosen
  on >=24/28 images.
- G5 stability evidence (reported, pass = all three): (i) no
  phase-A/B checkpoint val12 (float in A, QAT-sim in B; raw and
  EMA separately) exceeds its running minimum by >0.10 bpsp
  after warmup (learn6 spike was +0.33 over running min);
  (ii) grad-norm median/p95/max + clip fraction reported;
  (iii) EMA-vs-raw val12 gap at selection reported either way.
- G6 correctness: (i) causality audit (features/pred/NR/
  G-candidates invariant to current/future pixels + current G,
  synthetic + val0); (ii) blockwise integer trunk ==
  trunk_image arithmetic (synthetic borders/tiny + val0/val1
  c256); (iii) C eval-bits == Python integer eval (small
  crops/synthetic); (iv) serial-causal full-RGB roundtrip
  SHA-256 exact (G/R range + B exact sets, TOT=65536) on
  synthetic + val0 crop. Any failure = no rate claim until
  fixed; fixes use dev/synthetic/val0-11 only.

## Reporting
RESULTS.md: exact val28 c256 bpsp switched/sets-off/exact/
coarse, per-channel decomposition, set gain/applied/hit,
float/QAT-sim/integer bridge + tax, val12 trajectory + grad
norms + EMA gap (stability evidence), gate pass/fail as
written, what is NOT proven, kill/keep verdict. No per-image
val rows in RESULTS.md (local json only), no corpus/checkpoint
export. 5-10% all fronts status stated plainly.
