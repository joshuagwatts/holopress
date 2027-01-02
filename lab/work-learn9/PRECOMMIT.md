# HoloPress learned lane — longer phase-A + post-hoc raw calibration: PRE-COMMIT
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Written before any work-learn9 training or val28 evaluation.
Inputs: REPORT.md rounds w/x, work-learn8 RESULTS/PRECOMMIT
(best causal baseline: val28 c256 integer switched 2.8184,
sets-off 2.9933, exact-set gain 0.1749; G1 <=2.80/<=2.97
FAILED by +0.0184/+0.0233; selected ckpt_Afinal_raw, val12
QAT-sim 2.7103, float 2.7055; raw-calibration quantization
tax +0.0048 val12 / +0.0054 val28 bridge), work-learn7.
Learn8 findings this lane acts on: (i) post-hoc folded grids
on float-trained weights beat phase-B QAT fine-tuning as
configured (phase B degraded val12 QAT-sim 2.7103 -> 2.7258
best, clip2 0.08% -> 20.2%); (ii) EMA was never selected in
learn7 or learn8 and its series failed learn8 G5; (iii) the
remaining G1 gap is float-host quality, not integer format.
Candidates only, NOT merged. No REPORT/mainline/site/
other-lane edits, no install, no push; checkpoints/corpus
stay local, never in any push (parent handles). Aggregates
only in RESULTS.md. **Kodak: test-only, NOT evaluated in
this lane.** Broad classes NOT evaluated (scope, as
learn7/8). Causal features only; all leaked (non-causal)
rates are invalid/not decodable and are not quoted as
results (historical reference only, labeled).

## Question
Does longer float phase-A training (400 -> 1000 steps) with
post-hoc raw calibration of the selected checkpoint — QAT
phase dropped entirely, EMA dropped entirely — improve the
float host enough to reach the unchanged G1 bar (val28 c256
integer switched <=2.80, sets-off <=2.97)?

## Frozen design (learn8 protocol, changes listed only)
Everything not listed as changed is identical to learn8:
architecture (19,126 params, 18,828 MACs/px), causal
features, data (existing Open Images CC BY 2.0
manifest/corpus read-only, work-leap-learn2, 600 train /
40 val, no new download; train split trains, val0-11
center-256 selection+calibration only, val28 = val12-39
center-256 primary eval once with frozen selected
checkpoint/constants), halo tiles (batch 8, tile 96, 3/4
steps halo-masked y>=16, 16<=x<=94, 1/4 full), init seed 0,
data rng 720000+step, Adam (0.9/0.999, eps 1e-8), wd 1e-5
on matrices, grad clip 1.0. Integer accounting identical:
integer trunk v2 -> Q12 -> integer CDF TOT=65536 -> G/R
ideal freq bits + B exact-(R,G) set layer (cap16, eps Q14
20 contexts, >=1% switch, header byte counted); ideal bits,
range overhead ~+0.0007 bpsp cited from work-learn4;
side-info reported, uncounted per prior convention. Bridge
tiers val28 c256 sets-off: float / QAT-sim / integer,
labeled. Sets reset per image; exact primary, coarse
measured. Calibration estimator identical to learn8:
a1 scalar step = global p99.9 of a1 on val0-11 / 127;
a2 per-channel steps = per-channel p99.9, floored at
median-positive-p99.9/16, / 127, from RAW weights.

Changes, pre-committed here and only these:
1. **Phase A length 400 -> 1000 steps, float only.** Lr:
   warmup32 -> peak 1.4e-3 (unchanged) cosine -> 5e-5 at
   step 1000 (learn8 phase A ended 2.5e-4 at step 400; the
   lower end is the anneal a 2.5x longer cosine needs to
   settle instead of bouncing at 2.5e-4 — bundled with
   length, attribution stated as such, not separated).
   ~2.5x learn8 phase-A loss px-samples (~63M halo/full
   mixed, exact count reported from protocol).
2. **Phase B QAT dropped entirely** (no low-lr polish
   either; learn8 showed QAT at 3.5e-4 net harmful and
   post-hoc tax is ~+0.005, so there is nothing for QAT
   to recover; a low-lr QAT variant is a separate future
   lane if this fails, not a fallback here).
3. **EMA dropped entirely** (never selected in learn7/8;
   no EMA candidate, no EMA series in G5).
4. **Selection: post-hoc raw calibration per candidate.**
   Candidate checkpoints = raw weights at steps
   500,550,...,1000 (11 candidates, every 50). After
   training, each candidate is raw-calibrated on val0-11
   (its own scales, estimator above) and scored by val12
   QAT-sim under its own scales; selection = min val12
   QAT-sim, tie -> earlier step. The selected candidate's
   scales are frozen as scales.npz for constants/bridge/
   val28. Float val12 recorded at every 50-step checkpoint
   from step 50 (trajectory/stability evidence; steps
   <500 are not selection candidates). Calibration and
   selection both use val0-11 only, as in learn7/8;
   val28 is untouched until the frozen eval.
5. **Secondary descriptive c512**: after the c256 primary
   eval, val28 center-512 integer (same frozen constants,
   same accounting; center crop min(512,h)xmin(512,w) per
   prior convention) evaluated once, reported as
   switched/sets-off/exact/coarse + set gain/applied/hit.
   No gate on c512, never used for selection/tuning; it
   exists because the broad lane (work-v3broad) reported
   c512 and crop-size dependence is otherwise unmeasured
   for causal weights. No c512 float/QAT-sim bridge.

No extension, no seed/lr/architecture retry, no extra
candidate, and no QAT/EMA rescue based on val28 or val12:
if gates fail, reported as failed as written. Resume after
a VM restart from the last 50-step checkpoint with identical
protocol/rng is allowed (learn7/8 precedent) and disclosed;
grad-norm accounting window stated if so.

## Gates (frozen before training)
Baselines val28 c256 integer: learn8 (best causal)
switched 2.818359 / sets-off 2.993306 / gain 0.174947,
val12 QAT-sim selected 2.710294. Leaked reference (not a
gate, not decodable): switched 2.7133.
- G1 primary (unchanged bar): val28 c256 integer switched
  <= 2.80 bpsp AND sets-off <= 2.97 bpsp. Miss either =
  FAIL as written.
- G2 beat learn8 baseline: switched < 2.818359 AND
  sets-off < 2.993306. (Can pass while G1 fails; both
  plain.)
- G3 quantization tax: (i) selected candidate val12
  QAT-sim (own raw-cal scales) - its val12 float
  <= +0.020 bpsp (learn8: +0.0048); (ii) val28 integer
  sets-off - QAT-sim sets-off <= +0.020 bpsp (learn8:
  -0.0310). Float-of-selected bridge reported, not gated.
- G4 set gain: exact gain >= 0.12 bpsp and exact
  switch-chosen on >=24/28 images (c256).
- G5 stability evidence (pass = all): (i) no 50-step
  checkpoint val12 float (raw, the only series) exceeds
  its running minimum by >0.10 bpsp; (ii) grad-norm
  median/p95/max + clip fraction reported (window stated
  if resumed); (iii) selected candidate val12 clip1/clip2
  fractions reported.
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
coarse vs learn8 2.8184/2.9933, per-channel decomposition,
set gain/applied/hit/keys, c512 secondary numbers, float/
QAT-sim/integer bridge + G3 taxes, val12 trajectory +
candidate table (float/QAT-sim/clips/scales summary) +
grad norms, gate pass/fail as written, what is NOT proven,
kill/keep verdict. No per-image val rows in RESULTS.md
(local json only), no corpus/checkpoint export, NOT
merged. 5-10% all fronts status stated plainly.
