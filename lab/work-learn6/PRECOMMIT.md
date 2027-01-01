# HoloPress learned lane A — causal retrain: PRE-COMMIT
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Written before any work-learn6 training or evaluation.
Inputs: REPORT.md round 2027-01-01t (merge12; learned causal-leak),
work-learn5 RESULTS/PRECOMMIT (causal integer old weights),
work-learn4 RESULTS/HOST_SCALE_PLAN, work-learn3 RESULTS +
learn_v3_RESULTS, work-v3broad RESULTS, work-v3int RESULTS/SPEC.
Candidates only. No REPORT/mainline/site/other-lane edits, no
install, no push. Aggregates only in RESULTS.md; per-image rows,
checkpoints and corpus stay local, not redistributed.

## Question
Host v2 was trained with non-causal features: (a) edge padding
reads current pixel (top row N/NN, left column W/WW) and future
pixels (top row NE/NNE, residual rNE); (b) trunk mincand/setsize
features for R/B read current G before G is decoded. Making the
trained weights decodable cost +0.166 bpsp on val28 c256 integer
switched (2.8788 causal vs 2.7133 leaked, work-learn5). All prior
learned rates carried the leak. Does retraining the SAME host
with causal features from the start recover the distribution-
shift part, and what is the honest causal rate + exact-(R,G)
B value-set gain on that host? The leaked information itself is
genuinely unavailable, so full recovery to leaked rates is not
expected and is not the gate.

## Frozen design (only the feature definition changes)
- Architecture unchanged: subtract-green G,R|G,B|G; MED pred +
  direct-mu/adjust; per-column gated recurrent state dim32;
  EMA states; neighbor candidate sets K=6 in pmf; trunk
  76->80->80->36; 19,126 params; 18,828 MACs/px.
- Causal features = work-learn5 amendment-1 definition, in float
  for training and integer for eval, identical semantics:
  (a) causal fetch: clamp coords; if clamped pixel is current
  row at xx>=x (undecoded) use (y,x-1); x=0 use (y-1,0);
  (0,0) constant SG (128,0,0), residuals 0. Interior unchanged.
  Applies to neighbor values AND neighbor residuals (rW/rN/
  rNW/rNE), hence dh/dv/GAP-diff/equality/act/U.
  (b) feature candidates (setsize/mincand, features 70-75) use
  Gfeat = pred_G instead of current G. CDF candidate residuals
  for R/B still use true G (decoder-known after G stage);
  adjust still uses true G residual for R and G+R residuals
  for B (staged G -> R -> B, decoder-known). Those are causal
  staging, not leaks, and are unchanged.
  (c) EMA states fixed-point form (decay 154/256, scale16) in
  training as in eval (v2 trained float EMA 0.6; stated
  deviation, aligns train with integer format).
- Data: existing Open Images CC BY 2.0 manifest/corpus read-only
  (work-leap-learn2, 600 train / 40 val whole images, per-image
  license rows in manifest; local only, not redistributed).
  No new download, no DIV2K/Flickr2K/CLIC. Train split only for
  training; val0-11 (center 256) for checkpoint selection and
  Quant/integer calibration only; val28 (val12-39, center 256)
  primary eval, untouched by selection/tuning; broad classes
  below evaluated once, no tuning on them.
- Training protocol replicated from host v2: init seed 0, data
  rng 910000+step, batch 6 tiles 64x64, same augmentation,
  Adam, weight decay 1e-5 on matrices, grad clip 5, phase 1
  448 steps lr 4e-3 cosine (to 8%), phase 2 112 steps lr 1e-3
  cosine, Adam state carried, 560 steps / 13.76M px-samples.
  Checkpoint every 56 steps; selection = min val0-11 c256 float
  causal host bpsp (sets off), tie -> earlier. No extension,
  no seed/lr/architecture retry based on val28 or broad: if
  gates fail, configuration is killed as written and reported.
- Integer accounting primary: integer trunk (work-learn5 spec,
  constants regenerated from selected checkpoint + Quant scales
  calibrated val0-11 causal) -> Q12 params -> integer CDF
  TOT=65536 -> G/R ideal freq bits + B exact-(R,G) set layer
  (cap16, eps Q14 20 contexts, >=1% switch, header byte counted
  in exact/switched totals as work-learn5). Ideal bits; range
  overhead cited from work-learn4 (~+0.0007 bpsp), not hidden.
  Model side-info bytes reported, uncounted in bpsp per prior
  convention, stated. Int-sim float host/set numbers reported
  only as bridge to leaked float accounting where labeled.
- B sets: exact key (R,G) primary; coarse (R>>1,G>>1) measured
  for continuity; switch chooses a set mode only at >=1% total
  saving vs none. Sets reset per image/crop.

## Gates (re-derived from causal baselines, not leaked ones)
Causal old-weights baselines (work-learn5, val28 c256 integer):
switched 2.8788, sets-off 3.0510, exact set gain 0.1722.
Leaked references (not gates): switched 2.7133, sets-off 2.8835.
- G1 primary recovery: val28 c256 integer switched <= 2.80 bpsp
  AND sets-off <= 2.97 bpsp. I.e. recover >=0.079 / >=0.081 bpsp
  (~half the +0.166 leak) while remaining ~0.09 above leaked
  rates (unavailable information). Miss either = FAIL, kill
  this configuration; no re-tune/retry in this lane.
- G2 set gain on causal host: val28 c256 exact gain vs none
  >= 0.12 bpsp and exact switch-chosen on >=24/28 images.
- G3 broad (integer accounting, once, no tuning): classes =
  OI val28 c512; photo-drive c512 (5); alpha-rgb c512 (4, RGB
  only, alpha not coded, labeled); footage-grain c512 (4) +
  footage-merge10crop (2); screenshot-full; flat-full (2, RGB
  only); cathedral6-full. Same pixels/crops as work-v3broad.
  Pass = photo-drive exact gain > 0 with exact chosen on a
  majority, and grain switched <= none (switch protection;
  forced-exact grain delta reported either way). All classes
  reported vs leaked float broad numbers with accounting-tier
  caveat (integer alphabet normalization is a separate ~0.03
  bpsp-class effect measured on val28; not subtracted per
  class). Vs merge12 archive bpsp-equivalent on comparable
  full-frame items (cathedral6/screenshot/flat-art-1) reported
  honestly; beating merge12 is NOT a gate and not expected.
- G4 correctness: (i) causality audit — trunk params/features
  for a pixel invariant to changing current/future pixels and
  to current G at G stage (perturbation test on synthetic +
  val0 crop, dev data only); (ii) blockwise integer trunk ==
  work-learn5 trunk_image arithmetic on val0 c256 + synthetic
  borders; (iii) C eval-bits == Python integer eval on small
  crops/synthetic; (iv) serial-causal full-RGB roundtrip
  SHA-256 exact (G/R range + B exact sets, TOT=65536) on
  synthetic + val0 crop, decoder recomputing trunk from
  decoded-so-far per channel stage. Any failure = no rate
  claim until fixed; fixes use dev/synthetic/val0-11 only.
- Kodak: test-only, NOT re-evaluated in this lane (no tuning,
  no re-eval for tuning; scaled-host one-shot gate in
  HOST_SCALE_PLAN G4 is not met by a same-size retrain).
  Cited leaked Kodak 2.575 +sets only with leak/lattice/
  host-blindness caveats. No Kodak number is claimed causal.

## Reporting
RESULTS.md: exact numbers, gate pass/fail as written, per-
channel decomposition, set gain/applied/hit, broad table,
what is NOT proven, kill/keep verdict. 5-10% all fronts
status stated plainly. No per-image val/broad rows in
RESULTS.md (local json only), no corpus/checkpoint export.
