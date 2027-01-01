# HoloPress learned lane B — host QAT/stability: RESULTS
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Pre-commit: PRECOMMIT.md (gates frozen before training/val28;
no amendments, no retry). Inputs: REPORT 2027-01-01v,
work-learn6 (causal retrain G1 FAIL), work-learn5 (best causal
baseline), work-learn4, work-v3int. Data: existing Open Images
CC BY 2.0 manifest/corpus read-only (work-leap-learn2, 600
train / 40 val; local only, not redistributed). Selection +
calibration on val0-11 only; val28 c256 evaluated once with
frozen checkpoint/constants; broad NOT evaluated (scope);
**Kodak not evaluated** (test-only). Aggregates only here;
per-image rows/checkpoints local. No REPORT/mainline/site/
other-lane edits, no install/push. Candidates only.

## Verdict: G1 FAILED, G2 PASSED — new best causal baseline.
Bundled stability + halo tiles + QAT/per-channel-fold grids
beat the old best causal host but do not reach the learn6
recovery gate. Numbers plainly (val28 c256 integer,
TOT=65536, ideal bits + header byte):

| val28 c256 integer | sets-off | exact/switched | set gain |
|---|---:|---:|---:|
| leaked old weights (learn4, not decodable) | 2.8835 | 2.7133 | 0.1702 |
| causal old weights (learn5, prior best) | 3.0510 | 2.8788 | 0.1722 |
| causal retrained (learn6) | 3.1101 | 2.9199 | 0.1902 |
| **this lane (selected B600 raw)** | **3.0199** | **2.8436** | **0.1763** |
| G1 gate | <=2.97 | <=2.80 | — |

- G1 primary recovery: **FAIL both** — switched 2.8436
  (miss +0.0436), sets-off 3.0199 (miss +0.0499).
- G2 beat best causal baseline: **PASS both** — switched
  -0.0352 vs learn5, sets-off -0.0311; vs learn6 retrain
  -0.0763 / -0.0902. This checkpoint is the new best causal
  baseline. Recovery of the +0.166 leak vs leaked rates:
  switched still +0.130 above leaked; ~22% of the leak gap
  closed vs learn5 causal, not half as G1 required.
- G4 set gain: **PASS** — exact gain 0.1763 bpsp (>=0.12),
  exact switch-chosen 28/28, applied 83.5%, hit 74.9%,
  mean distinct exact keys 9,392/image. Coarse 2.9791,
  never chosen. Gain below learn6 (0.1902) because the B
  head improved, not because sets weakened.
- Per-channel sets-off: G 1.4215 / R 0.7989 / B 0.7995.
  Vs learn5 causal old (1.4606/0.7941/0.7962): G -0.039,
  R +0.005, B +0.003 — improvement is G pricing. Vs learn6
  (1.4841/0.7879/0.8381): G -0.063, R +0.011, B -0.039.
- Bridge tiers val28 c256 sets-off: QAT-sim host 3.0542,
  integer 3.0199 (integer - QAT-sim = -0.0343, alphabet
  normalization/Q12 recover vs sim). Float host of the
  selected QAT-adapted weights is 5.0106 and meaningless as
  a tax baseline (weights adapted to the grids; see G3).
  Ideal bits; range overhead ~+0.0007 bpsp (work-learn4);
  model side-info 30,207 B incl SIG_LUT (22,011 excl),
  uncounted per prior convention, stated not hidden.

## Integer tax (G3: PASS as written, vacuous — read this)
- G3 as written (integer - float of selected weights
  <= +0.020): **PASS** at -1.9907, but vacuous: phase-B QAT
  moved the latent weights so float evaluation is destroyed
  (val12 float raw 2.705 at A-final -> 4.596 at B600) while
  QAT-sim improves. Do not quote -1.99 as a tax.
- Meaningful tax numbers: (i) diagnosis on learn6 ckpt_560,
  val12: scalar grids +0.1276, scalar-a1 + per-channel-a2
  folded into W3 **+0.0054** post-hoc, no QAT — the folded
  per-channel grid removes nearly all activation/weight-grid
  tax; (ii) this run val12: A-final float raw 2.7055 ->
  selected QAT-sim 2.7450 (+0.0396 QAT + calibration-mismatch
  cost, below); (iii) val28 integer vs QAT-sim -0.0343
  (format fidelity is not the bottleneck).
- Calibration flaw (own design, disclosed): scales were
  calibrated on phase-A-final **EMA** weights, whose
  activations are much smaller than raw (EMA lag). A-final
  raw QAT-sim val12 was 3.2064 (tax +0.50, a2 clip ~45-50%
  throughout phase B) vs EMA QAT-sim 2.8492 (~its float).
  Phase B spent much of its 200 steps recovering from the
  mismatched grids (raw QAT-sim 3.206 -> 2.802 @450 ->
  2.758 @500 -> 2.746 @550 -> 2.745 @600, plateaued).
  Calibrating from raw A-final weights is the obvious fix
  for a next lane; it was NOT retrofitted here.

## Training + stability evidence (G5 PASS)
Same arch (19,126 params, 18,828 MACs/px), causal features
identical to learn6. Batch 8 tile 96 halo-masked loss
(3/4 steps y>=16, 16<=x<=94; 1/4 full), ~33.8M loss
px-samples. Phase A float 400 steps lr warmup32 -> 1.4e-3
cosine -> 2.5e-4; phase B QAT 200 steps lr 3.5e-4 -> 2e-5;
Adam carried, wd 1e-5, clip 1.0, EMA decay 0.995.
VM restarted mid-run; resumed deterministically from step-100
checkpoint (steps 101-130 recomputed, grad norms identical).
- Val12 float raw by checkpoint: 50:3.045, 100:2.770,
  150:2.741, 200:2.728, 250:2.713, 300:2.699, 350:2.735,
  400:2.705. Vs learn6 final 2.751 and its 3.099 spike:
  no spike; worst excursion over running min +0.036
  (step 350). A-final float raw beats learn6 float val12
  by -0.045.
- Val12 EMA float: 3.958 -> 3.775 -> 3.541 -> 3.210 ->
  2.910 -> 2.842 -> 2.812 -> 2.850. EMA lagged raw at every
  checkpoint (decay 0.995 horizon ~200 steps too slow for
  600, init contamination early); worst excursion +0.038.
  At selection, B600 EMA QAT-sim 2.8384 vs raw 2.7450 —
  EMA worse by 0.093 and never selected. EMA as configured
  did not help; shorter decay / later start untested.
- Phase B val12 QAT-sim raw monotone: 2.802/2.758/2.746/
  2.745 (@450/500/550/600); EMA monotone 2.936/2.934/
  2.883/2.838. G5 excursion gate (<=0.10) PASS all four
  series.
- Grad norms (steps 101-600, post-restart accounting;
  loss-normalization differs from learn6 so magnitudes are
  not directly comparable): median 4.25, p95 9.90, max
  20.15, clipped at 1.0 on 83.8% of steps. Early phase A
  norms were ~0.3-1.5, growing to ~6-12 late A/B — the
  recurrent instability is contained by clip+lower lr
  (no val12 spike) but not eliminated.
- Attribution is bundled and NOT separated: longer training
  (2.5x loss px), halo tiles, lower lr/clip, QAT grids all
  changed together vs learn6. Which lever bought the
  -0.076 switched improvement is unmeasured.

## Correctness (G6 PASS)
- Causality audit: features/pred/NR/G-candidates invariant
  to current+future pixels at 7 positions incl borders,
  synthetic + val0; trunk features invariant to current G.
- Blockwise integer trunk v2 == trunk_image byte-exact
  (oadj/cand/R) on flat/noise/1x1/1x7/7x1/val0/val1 c256.
  C eval-bits == Python integer eval on palette/noise/
  val0/val1 crops (totals + applied/hit/keys).
- Serial-causal full-RGB roundtrip SHA-256 exact: 16x16
  palette (B applied 252/256, hit 1.0), val0 12x12 crop
  (applied 13/144, hits 5), 11x9 noise; decoder recomputes
  trunk from decoded-so-far per channel stage.
- qat.py vs proto3 synthetic: bits diff 5e-8, grad rel
  diff <1e-6, mask invariance exact. fastgemm vs numpy
  max diff ~1e-5 on trunk shapes (infrastructure only).

## Honest gates going forward
- Best causal integer baseline is now **this lane: val28
  c256 switched 2.8436, sets-off 3.0199** (selected
  ckpt_B600_raw, constants.npz format v2). Leaked rates
  (2.7133) still not decodable, do not quote.
- G1 bar (<=2.80/<=2.97) remains unmet by +0.044/+0.050.
  Next-lane hypotheses, each own pre-commit, val12-only
  selection: calibrate grids from raw (not EMA) A-final;
  EMA decay ~0.99 or start after warmup; longer phase A
  (float still improving at 400: 2.699@300, 2.705@400 with
  late instability — more data/steps or lower peak lr);
  data scale per HOST_SCALE_PLAN. None claimed here.
- 5-10% all fronts NOT achieved. Learned host+sets remains
  a component, not an archive codec (learn6 broad vs
  merge12 gaps stand; broad not re-measured here).

## What is NOT proven
- Attribution among stability/halo/QAT/longer-training.
- Whether raw-calibrated grids + QAT recover the +0.040
  val12 QAT cost or reach G1; single seed/protocol only.
- Broad classes, c512, Kodak (none evaluated); alpha
  coding; actual-stream bytes on val28 (ideal bits +
  header; roundtrip streams on small crops only).
- C trunk decode for format-v2 constants (Python integer
  trunk + C CDF/set eval proven; learn5 C skeleton carries
  old constants/scalar grids); decode ns/px on named HW.
- Wider-scalar-grid diagnosis variants (stopped under
  shared-VM contention after folded result; not used).
Install/site Joshua go.

## Reproduce
```
gcc -O3 -march=native -fopenmp -shared -fPIC -o fastgemm.so fastgemm.c
python3 test_qat.py            # qat.py vs proto3 (synthetic)
python3 diag_val12.py          # grid diagnosis (val12, learn6 ckpt)
OMP_NUM_THREADS=2 python3 train.py   # 600 steps, selection val12
python3 gen_constants.py       # selected ckpt + scales -> constants.npz
gcc -O3 -march=native -I../work-learn4 -o eval_bits eval_bits.c -lm
python3 test_causal.py         # G6 audits/roundtrip (dev data)
python3 eval_val28.py 2        # val28 c256 integer + bridge (once)
python3 analyze.py             # gate table from results/selection
```
