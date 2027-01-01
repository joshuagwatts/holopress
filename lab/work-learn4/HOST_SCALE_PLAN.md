# HoloPress learned host — scale/data plan (lane C)
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Candidates only; no install/site/push. Kodak test-only: cited
aggregates only, never re-evaluated for tuning; one-shot final
eval only after val/broad gates pass (§7), no tuning loop after it.

## 1. Where we stand (honest)
Host v2 (19,126 params, 18,828 MACs/px, 13.76M px-samples trained,
Open Images CC BY 2.0 600/40) + exact-(R,G) B value sets cap16:
- OI val28 c256: host 2.922 -> switched 2.744 bpsp (float bits);
  c512: 2.764 -> 2.540 (float; integer c256 measured 2.7133 at TOT=65536 vs float 2.7440). Photo-drive c512: 1.169 -> 1.032.
  Cathedral6: 2.552 -> 1.920. Screenshot: 0.535 -> 0.435.
  Grain footage: sets rejected by switch, ~host. (work-v3broad)
- Kodak (cited, not re-measured): host int-sim 3.063 -> +sets
  2.575 bpsp. Lattice + host-blindness inflate this; do not quote
  as general-photo rate.
- Float bpsp accounting is off in the pessimistic direction:
  integer alphabet-normalized coding beats float host by
  0.034 bpsp all-channel sets-off on val28 c256; true integer
  switched 2.7133 at TOT=65536 vs float 2.7440 (RESULTS.md).
  Integer switched is the number to gate on from now on.
- Vs merge10 archive (real files): host+sets still loses every
  comparable item (cathedral +57%, screenshot +64%, flat-art
  +19% bpsp-eq). The learned lane is a component/research track,
  not an archive-codec replacement, until the host improves
  ~20-40% on synthetic/flat classes. Sets are worth keeping
  (-6..-12% general photos, switch-protected) inside any future
  learned host; they do not rescue current weights.

## 2. Design principles (frozen for the scaled host)
1. **B head exact-(R,G) is a gated arm, not an assumed lever.**
   Channel order G, R|G, B|G makes exact (R,G) causal for B.
   This lane's probe (frozen trunk, control arm): smooth exact-
   (R,G) features bought nothing beyond h2-only correction
   (val28 switched 2.7286 vs control 2.7278; set gain unchanged
   0.1569 both). So no bpsp is budgeted for exact-color head
   inputs; any scaled-host variant (embeddings, hash features)
   must beat an identical control arm on val28 to stay. Sets
   remain the primary exact-color mechanism (§3).
2. **Exact-(R,G) B value sets stay a first-class component**:
   cap16, eps 20 contexts Q14, >=1% switch, decoder-collected,
   no side info (work-v3int spec). A global (R,G) head cannot
   memorize per-image exact-color repeats/lattice; sets are
   per-image adaptation. Expect partial shrinkage of set gain
   as the head improves; switch bounds downside (grain-proven).
3. **Integer contract designed in, not bolted on**: trunk emits
   Q12 mixture params (SPEC_TRUNK_CDF.md), CDF evaluator integer,
   TOT chosen by all-channel tax (RESULTS.md recommendation),
   set layer + range coder integer. Training includes a final
   quantization-aware phase (§6) so int tax is trained against,
   not discovered after.
4. **Decode price is a tier, stated up front**: archive tier
   <= ~25k MACs/px trunk + pointwise CDF evaluation + set layer;
   any fast tier is a separate smaller host, not a flag. Row-
   batched decode (state is per-column, trunk matmuls batch over
   the row) is the implementation shape; per-pixel serial Python
   numbers are not decode estimates.
5. **License-clean data only, per-image verified** (§5).
   No DIV2K/Flickr2K/CLIC (restrictive terms, as before).
   No corpus redistribution; manifests + aggregates only leave
   the lab.

## 3. Architecture v4 (arms, not a pile)
Base = host v2 shape, scaled; each arm pre-committed and gated
on val28/broad before stacking:
- **A. Exact-color heads** (gated arm, probe-negative in smooth
  form): B head inputs += exact (R,G), R head += exact G, only
  in forms that beat an identical control arm (embedding/hash
  features, not raw smooth values — probe §4 RESULTS). Also:
  B-head refit capacity is a measured cheap lever (control arm
  -0.016 val28 switched); scaled training must not leave the
  head undertrained relative to trunk. Fold adjust stage into
  integer head regardless.
- **B. Scale**: trunk width 80 -> 128 (archive) with depth 2;
  state dim 32 -> 48. MACs/px recomputed and capped by tier;
  width 160 only if 128 arm shows slope. Mixture components
  2 -> 3 as separate arm (published ~0.02 bpsp; cheap).
- **C. Horizontal state** (separate arm): per-pixel recurrent
  state is the expensive one (serializes decode); cheaper first:
  wider horizontal EMA bank + left-neighbor residual taps in
  features. Full per-pixel recurrence only if C-lite fails and
  decode budget explicitly re-approved.
- **D. Set-aware features** (separate arm, optional): causal
  set statistics (|V| for current key, recent hit rate) as B-head
  inputs. Couples trunk to set state; only if A+B leave set gain
  large and eps contexts look like the bottleneck.
- Neighbor candidate sets (K=6) stay; K=8 arm only with MAC
  accounting. GAP predictor stays dead (measured twice); MED +
  direct-mu base stays.

## 4. What scale is expected to buy (bounded, from LEVER.md)
Training scale/stability 0.08-0.18 bpsp, model scale 0.03-0.09,
horizontal context 0.03-0.06, exact-color head = probe-measured
direction (this lane), sets already counted. Stacked general-
photo path plausibly 0.25-0.40 bpsp — that is rebuilding at
PerLIC-class training scale, weeks of GPU work, not a tweak.
Gates below are set inside that bound; missing them kills the
configuration, not the component findings.

## 5. Data plan (license-clean at scale)
Current: OI validation 640 images CC BY 2.0 verified per image.
That was enough to exonerate data character at small scale; it
is not training scale.
- **Phase A (20k images)**: Open Images train split, per-image
  license verification from official metadata (keep only
  CC BY 2.0 / CC0 rows; record image_id, source/original/landing
  URLs, license, author, sha256, dimensions, residual stats —
  same manifest schema as work-leap-learn2). Native resolution,
  no resizing (resampling invents/destroys exact-color repeats).
  Dedup by sha256 + perceptual hash against val40 and within
  corpus; whole-image splits. ~6 GB local.
- **Phase B (100k images)** only if Phase A val slope justifies:
  same pipeline, stratified by residual/activity stats so grain/
  texture/flat strata are represented, not just easy photos.
- **Held-out broad set (frozen before Phase A training)**:
  OI test-split CC BY verified images (never trained on) +
  existing broad classes (photo-drive, alpha RGB, grain footage,
  screenshot, flat, cathedral) as regression classes. val28
  remains the primary gate set for continuity; val12 remains
  calibration/selection only.
- **Character strata beyond OI photos**, each license-verified
  or self-generated: screenshots/UI and flat/synthetic from
  self-generated renders (Joshua's shader/artwork output, own
  rights) and CC0 sources; alpha RGBA via synthetic composites
  of CC BY/CC0 foregrounds over backgrounds with exact RGB under
  alpha=0 preserved and labeled synthetic; grain via high-ISO
  CC BY photos selected by residual stats. No stratum enters
  training without manifest license rows; synthetic strata are
  labeled and capped as a fraction of training pixels.
- Augmentation: flip/transpose; mild gain/offset and noise as
  prior lane (sets adapt per image; heavy color jitter would
  train away exact-repeat structure — keep mild, ablate on val12).
  No blur, no resize.

## 6. Training plan
- GPU training (Joshua's RTX, PyTorch) — numpy VM training is
  the binding constraint that kept host v2 at 560 steps.
  Export path: weights -> integer spec (§2.3) -> C decode;
  framework is training-only, format stays ours.
- Scale: Phase A 500M-1B px-samples (tiles 256, batch >= 64k px),
  AdamW, cosine schedule, grad clip, EMA weights, checkpoint
  selection on val12 only. Stability is a named risk (v2 val
  spike at 4.13M); log grad norms, kill/restart rules stated
  before the run.
- Final phase: quantization-aware fine-tune (int8 weights/
  activations, Q12 head outputs, CDF-evaluator tax in the loss
  via straight-through or exact integer CDF bits on tiles) so
  the gated number is the integer number.
- Every run: pre-commit (data manifest hash, architecture arm,
  budget, gates) before training; val28/broad evaluated once
  per arm; no arm selection on val28 beyond the stated gates.

## 7. Gates (pre-committed for the scaled build)
Integer switched bpsp (TOT per RESULTS.md recommendation),
pixel-weighted, unless stated:
- **G0 data audit**: 100% manifest rows license-verified;
  dedup vs val40 clean; broad held-out frozen. Fail = no train.
- **G1 primary (val28)**: c512 switched <= 2.38 integer (from
  2.540 float; integer c512 to be baselined before training)
  AND host-none <= 2.55 (from 2.756 float); c256 switched
  <= 2.58 integer (from measured 2.7133 TOT=65536). Set gain + shrinkage vs
  current host reported either way.
- **G2 broad**: photo-drive c512 switched <= 0.97 (from 1.032);
  grain switched <= host + 0.2% (switch protection);
  cathedral6 <= 1.65 and screenshot <= 0.38 (still behind
  merge10 1.22/0.266 — labeled, not spun); OI test held-out
  switched gain vs host-none reported, sets switch-chosen on
  majority of photo images.
- **G3 integer/decode**: CDF+set+range roundtrip SHA-256 exact
  on broad subset; integer tax vs float <= 0.01 bpsp at chosen
  TOT; C decode measured (trunk + CDF pointwise + sets) with
  MACs/px and ns/px on named hardware; model side-info bytes
  counted in a stated amortization.
- **G4 Kodak one-shot**: only if G1-G3 pass. Single eval,
  aggregate only, compare vs cited 2.575. Pass or fail, no
  tuning loop on Kodak afterward; a fail returns to val/broad
  diagnosis.
- **Kill criteria**: G1 miss after Phase A+B budget, or decode
  cost >2x tier cap at G1-passing rate, kills the scaled-host
  configuration. Sets + CDF evaluator remain components for
  classical/learned hybrids regardless.

## 8. Order of work
1. This lane: CDF evaluator spec/prototype + tax + TOT call;
   RG-head shrinkage probe; this plan.
2. Trunk integer spec (upstream of CDF: features/matmul/state/
   adjust on Q-grids) + C trunk decode skeleton at current
   weights — proves integer path end-to-end before scale.
3. Data Phase A acquisition + audit (G0) + broad freeze.
4. GPU training harness port (host v2 reproduction on val12
   first: must match numpy host within stated tolerance).
5. Arm A+B training Phase A; G1/G2 eval; arms C/D only as gated.
6. QAT phase, G3, then G4 one-shot.
No step installs, pushes, or updates site/REPORT without
Joshua's go; candidates and aggregates only.
