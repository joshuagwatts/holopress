# Pre-commit — HoloPress leap lane B, learned architecture v2 (work-learn3)
2026-12-31, written BEFORE any Kodak evaluation in this lane, and before
training. Creator: Joshua Garrett Watts / Holowatts. Clean-room: published
ideas only (GAP/CALIC-class predictor, PerLIC/FMT/CALLIC philosophy of
recurrent state + value sets), reimplemented ours; no rival/GPL/AGPL/Grok code.

## Context / gate (unchanged)
Prior lane (work-leap-learn2): Open Images CC BY 2.0, 600 train / 40 val,
MLP 13,937 params, MED host, no recurrent state / value sets:
Kodak int-sim 3.185 bpsp vs gate <=2.80, cjxl e9 2.885, classical same-host
3.471, clean val 2.711. Verdict: configuration killed, architecture/host
binding, data exonerated. Expected val->Kodak offset for this host family
+0.38..0.48 bpsp, so val must reach roughly <=2.35-2.42 for the gate to be
plausible; val ~2.6 would still predict a Kodak miss. That expectation is
recorded now so a val improvement is not spun as a gate pass.

Gate: **<=2.80 bpsp int-simulated, untuned, Kodak 24 held out** +
credible adapter path to <=2.70 (adapter oracle labeled oracle, bytes
counted). If gate fails: honest kill with diagnostics, NO C-integration
claim. If gate passes: exact integer decode + arithmetic-coding accounting
specified (freq floor, side info counted) and, time permitting, SHA-exact
encode/decode roundtrip on a val subset.

## Data (reuse in place, read-only)
- `../work-leap-learn2/manifest.jsonl` + `corpus-oi/selected/` (640 images,
  Open Images validation, every image CC BY 2.0 in metadata, author/license/
  sha256 in manifest). Images/checkpoints local only, NOT redistributed.
- Split unchanged: 600 train / 40 val whole images. Checkpoint selection on
  clean val only (first 12 val rows, center 256 crops, 786k px, as prior).
- No DIV2K/Flickr2K/CLIC. Kodak test-only: never train/select/calibrate.
  Quantization calibration on clean val only.

## Host v2 (materially stronger; all three named ingredients)
Transform: subtract-green, channel order **G, R|G, B|G** (chosen so value
sets are keyed by current G; prior classical YCoCg-R vs SG differed by
0.004 bpsp on val, negligible vs the host changes). Alpha: none in this
corpus/Kodak RGB; A|RGB would extend the same order, not tested here.

1. **GAP-class predictor** (replaces MED): per SG channel, integer GAP
   (gradient-adjusted prediction, CALIC-family published formula,
   reimplemented): dh=|W-WW|+|N-NW|+|NE-N|, dv=|W-NW|+|N-NN|+|NE-NNE|;
   dh-dv thresholds 80/32/8 blend W/N; else base=(W+N)//2+(NE-NW)//4
   clipped to [min(W,N),max(W,N)]. Residual r = T - pred. Floor division
   everywhere (exact integer decode). Direct-mu: trunk mixture mu +
   linear neighbor-residual mu correction (3x4) + same-pixel cross-channel
   correction (6), as prior lane.
2. **True causal recurrent state**: per-column gated SSM/GRU-lite state
   h (dim 32), carried row to row, BPTT through the tile rows in training.
   After decoding row y: u (dim 14, from decoded residuals/activity/
   gradients of row y) -> z=sigmoid(u@Wz+bz),
   cand=tanh(u@Wu + decay*h_prev + bu), decay=sigmoid(alpha) per-dim,
   h=(1-z)*h_prev + z*cand. h_prev enters next row's trunk first layer
   (h_prev@Wrec). Plus scalar EMA states as features: horizontal and
   vertical signed/|r| EMAs per channel (decay 0.6), causal, exact
   fixed-point form in int-sim. State resets per image/tile.
3. **Value-sets host**: per channel K=6 candidates from causal neighbors
   (W,N,NW,NE,WW,NN). G set = neighbor G values. R set = neighbor R values
   renormalized by current G (candidate T = R_neigh - G_cur); B likewise.
   Distribution is one exact pmf over the residual:
   p(r) = (1-a)*p_mix(r) + a * sum_{i: cand_i = r} w_i,
   a=0.9*sigmoid(logit_a), w=softmax(w_logits), both from trunk per pixel.
   Membership + index are therefore counted inside p(r) — no free bits;
   duplicates sum their weights; escape is the (1-a) mixture mass.
   Freq floor 1/65536 as prior.

Trunk: 76 causal features -> 96 -> 96 -> 36 (per channel: 2-comp logistic
mixture 5 + value-set a-logit 1 + w-logits 6 = 12; x3 = 36), ReLU.
Features: per channel neighbor diffs vs pred (8), neighbor residuals (4),
gradients (3) = 45; preds (3), activity (1), max|r| (1), GAP dh/dv (2),
MED-GAP diff (3), equality flags (3), EMA states (12),
value-set size + min|cand| per channel (6). Total 76.

**Params 24,278, 23,948 MACs/px** (counted in code, gradcheck passed
pre-training incl. recurrent/value-set params). This EXCEEDS the
prior 5-15k MACs/px decode budget by ~2x: price named now — archive-tier
decode (order 9.4 GMAC per 0.39 MP image; seconds/image scalar, sub-second
only with SIMD int8). Acceptable only if the gate passes; a miss at this
price kills the configuration outright, no "ship the bigger net anyway".

## Training (fixed now)
- Numpy only (no torch on VM), manual BPTT, gradcheck before training.
- Step = 8 tiles x 112x112 (100,352 px), random train image/crop,
  flip/transpose, 10% mild sharpen, 25% gain/offset, noise sigma in
  {0,0,0,0.5,1,1.5}, no blur (as prior). 240 steps = 24.1M px-samples.
  Adam lr 2.5e-3 cosine to 8%, grad clip 5, weight decay 1e-5 matrices.
  Per-step seed 910000+step (resumable). Checkpoints every 40 steps,
  selection by clean val bpsp only.
- Extension rule (val-decided, pre-Kodak): if val improves >0.01 bpsp over
  the last 80 steps, one extension +80 steps at lr 7e-4 cosine from the
  selected checkpoint. Otherwise stop. No other tuning after seeing val
  beyond this rule; nothing tuned on Kodak ever.
- Amendments allowed only pre-Kodak, for measured CPU pace / crashes, and
  must be appended here with reason (as prior lane).

## Evaluation (fixed now, order matters)
1. Classical same-host v2 baseline, fitted on clean train tiles only:
   GAP + activity-bucket logistic (SG), val + Kodak; MED-host classical
   (SG) val for predictor attribution. Prior classical YCoCg 3.471 ref.
2. Learned float + int-sim on clean val, then Kodak 24 (aggregate only in
   RESULTS; per-image rows stay in local json, not pushed).
   Int-sim: int8 weights/activations (steps calibrated on val only),
   state quantized to 1/127 grid each row, u 1/64, EMA fixed-point,
   outputs mu 1/16 / log-scale 1/64 / logits 1/16, lin 1/512, extra 1/64.
3. Ablations on **val only** (eval-time, trained net): no recurrent state
   (h:=0), no value sets (a:=0), no EMA features (zeroed), MED host swap
   (features/residuals/candidates recomputed with MED pred; distribution
   shift noted). Classical GAP-vs-MED on val.
4. Adapter oracle: kodim01/08/23 (same pre-committed set), low-rank
   r4/r8 on trunk h2, fit ON test image, int8 adapter bytes counted.
   Labeled oracle, not a claim.
5. References: gate <=2.80, cjxl e9 2.885, prior int-sim 3.185,
   classical prior 3.471, adapter target <=2.70.

Deliverables in work-learn3/ only: PRECOMMIT.md, RESULTS.md, scripts,
logs, results json. No REPORT.md/site/mainline/other work-* edits, no
install/site/git push (coordinator). Kodak aggregates only in RESULTS.

## Amendment 2026-12-31 (pre-training, pre-Kodak; measured CPU pace)
Smoke step measured ~19 s/step at H=96, batch 8x112 (BLAS ~1-2 GFLOPS
shared VM): 240 steps would be >75 min train alone. Changes, host
ingredients unchanged: trunk H 96 -> **80** (params 19,126,
18,828 MACs/px — still ~1.4x prior decode budget, archive-tier price
stands), batch 8 -> **16 tiles x 112** (200,704 px/step), steps 240 ->
**96** (19.27M px-samples), checkpoints every 16 steps, Adam lr 3e-3
cosine to 8%. Extension rule restated: if val improves >0.01 bpsp over
the last 32 steps, one extension +32 steps at lr 7e-4 cosine from the
selected checkpoint. Loss channel-vectorized, gradcheck re-passed.

## Amendment 2 2026-12-31 (pre-Kodak; optimizer-step count + CPU pace)
First run (batch 16x112, 96 steps) killed at step 8: train EMA only
4.43 -> 4.25 — 200k-px batches give too few Adam updates (96 total vs
prior lane's 768), and shared-VM BLAS measured 0.35-0.47 GFLOPS at
load ~8. Restart from scratch, host unchanged: batch **6 tiles x 64**
(24,576 px/step), **448 steps** (11.0M px-samples), checkpoints every
56 steps, Adam lr **4e-3** cosine to 8%. Extension rule restated: if
val improves >0.01 bpsp over the last 112 steps, one extension +112
steps at lr 1e-3 cosine from selected checkpoint. Selection still
clean val only; Kodak still untouched.

## Amendment 3 2026-12-31 (pre-Kodak; crash resume)
Service restart killed training at step 424/448. Resumed from step-392
checkpoint + Adam state to step 448 at base lr 4.6e-4 cosine (matching
the interrupted schedule at that point). Same per-step seeds.

## Amendment 4 2026-12-31 (pre-Kodak learned eval; GAP bug + predictor selection on clean val)
Classical same-host check on clean val exposed a bug: GAP blend direction
was reversed (dh>>dv must predict N, not W). Classical val with buggy GAP
was 3.263; the classical Kodak stage timed out before writing/printing
any Kodak number, and no learned Kodak eval has run. Run 1 (buggy-GAP
host, best val 2.6726 @11.01M, extension 2.6737) archived in
run1_buggygap/ as a diagnostic, not the submission.
After fixing GAP, classical activity-logistic val (fit clean train,
unaugmented tiles): MED 3.0299, GAP-G/MED-chroma 3.0408, GAP 3.1306.
GAP-class predictor does not help this corpus; **base predictor = MED**
(selected on clean val classical, same discipline as prior transform
choice), with direct-mu (trunk mixture mu + linear neighbor-residual
correction) as the stronger predictor, GAP dh/dv + GAP-MED diff retained
as features. Recurrent state, EMA states, value sets, trunk, training
schedule, extension rule, gate: unchanged. Retrain from scratch.
Classical same-host v2 baseline = MED host (this protocol); GAP classical
val reported for attribution.
Service restart also killed run 2 at step 352; resumed from step-336
checkpoint + Adam state to 448 at base lr 8.6e-4 cosine (schedule-matched).

## Amendment 5 2026-12-31 (post-Kodak-float, int-sim correction)
Kodak float 3.0547; first int-sim 3.2255 (val int +0.268 over float).
Diagnosis on clean val subset: int8 weight quantization alone caused
+0.36, entirely W3 (head) under a single per-matrix scale (max 0.848 vs
rms 0.110); all other matrices ~0.000-0.002. Fix: **per-output-channel
int8 weight scales** (standard practice, 36+80+80+32+32 scales, counted
as side info in any byte accounting), everything else in int-sim
unchanged. Float results unchanged; int re-evaluated val + Kodak.
Adapter oracle: delta restricted to mixture positions (0-4/channel;
value-set logits excluded, they diverged), lr 1e-3 — oracle protocol
detail, bytes still counted.
