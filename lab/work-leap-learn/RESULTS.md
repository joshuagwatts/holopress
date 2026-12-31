# HoloPress leap gate 1 — offline learned probability prototype
2026-12-31. Creator: Joshua Garrett Watts / Holowatts.
Work only in `work-leap-learn/`. No mainline/site/REPORT change, no install, no git.
Scripts: `proto.py` (features/model/training), `eval.py` (Kodak/int/classical/adapter).
Numbers: `results.json`, `train_hist.json`, logs. Checkpoints `ckpt_*.npz` are
derived from Joshua's corpus — local only, do not publish.

## Verdict: GATE FAILED as specified — and largely UNINFORMATIVE about the lane

| measure | bpsp (Kodak 24, held out) |
|---|---:|
| **gate threshold** | **≤2.80** |
| cjxl e9 reference | 2.885 |
| merge8 (≈+0.25% vs cjxl) | ≈2.892 |
| this prototype, float | **3.620** (+25.5% vs cjxl) |
| this prototype, int-simulated | **3.629** (+25.8% vs cjxl) |
| classical same host (MED + activity-bucket logistic, fitted on clean train) | 3.838 |
| adapter oracle r4, 3 imgs, bytes counted (label: oracle) | 3.780 → 3.356 avg |

Do not proceed to C on this evidence. But do not read this as "learned
probability doesn't work": the training distribution available license-clean
on this VM is ~8× smoother than Kodak in the channel that carries the bits
(diagnostics below), so the gate mostly measured data mismatch. The learned
head did beat its classical same-host baseline by 5.7% (3.620 vs 3.838), and
per-image adaptation recovered 0.42 bpsp — both directionally consistent with
the published lane, at an absolute level nowhere near the gate.

## What was built (pre-committed before any Kodak evaluation)

Joint per-pixel MLP, one pass per pixel for all 3 channels:
47 causal features → 80 → 80 → 15, ReLU, **11,541 params, 11,360 MACs/px**
(PerLIC-scale; inside the 5–15k MACs/px decode budget).
Transform subtract-green (G, R−G, B−G), base predictor MED, target = residual.
Head per channel: 2-component discretized logistic mixture
(mu1, log-scale1, mu2, log-scale2, weight logit), freq floor 1/65536.
Same-pixel cross-channel correction: chroma mu/log-scale shifted by learned
functions of already-decoded prev-channel residuals (6 params).
Features: per channel neighbor diffs vs MED (W/N/NW/NE), neighbor residuals
(W/N/NW/NE), abs gradients; plus predictor levels, local activity
(mean/max |neighbor residual|), neighbor-equality (value-set-ish) flags,
border flags, signed neighbor-residual sums (recurrent-state surrogate —
no true learned recurrent state; that is a stated simplification vs PerLIC).
Manual Adam + analytic backprop in numpy (gradient-checked numerically),
discretized-logistic mixture NLL, batch 16,384 px, cosine LR 3e-3→2.4e-4,
4.19M pixel-samples total. No torch.

## Training data (license-clean only) + provenance

- Joshua's own files in `corpus-drive/`: photo-cover-1.jpg, photo-phone-1/2/3.jpg,
  photo-png-1.png (train); **photo-phone-4.jpg held out whole as validation**
  (2 corner 384×384 tiles, clean + σ=2 noisy variant). Checkpoint selected by
  clean validation only (final checkpoint won). No Kodak-based selection;
  Kodak curve points were evaluated after selection, for reporting.
- Augmentation: flip/transpose, blur/sharpen, gain, Gaussian noise
  σ ∈ {0,0,0.5,1,1.5,2.5,4}. 15% self-generated procedural tiles
  (fBm value noise, sinusoidal shader-like, gradient+shapes, stripes; + noise).
- No downloads. No DIV2K/Flickr/CLIC. Kodak test-only. `real-frames/`
  (alpha/footage, provenance not verified in-task, huge) not used.
- VM restarted twice mid-run (shared VM, load avg up to ~20): training resumed
  from the 2.10M checkpoint with Adam moments reset; eval sequence resumed
  after the second restart. Numbers are from the saved checkpoints regardless.

## Learning curve (one run, checkpoints; early points not LR-annealed)

| samples | val clean | val noisy σ2 | Kodak float |
|---:|---:|---:|---:|
| 0.26M | 3.326 | 4.165 | — |
| 0.52M | 2.328 | 4.243 | 3.773 |
| 1.05M | 1.707 | 4.240 | 3.772 |
| 2.10M | 1.724 | 4.059 | 3.703 |
| 3.15M | 1.685 | 3.996 | — |
| 4.19M | 1.621 | 3.989 | 3.620 |

Kodak still improving ≈0.08 bpsp per doubling at the end, val still improving —
so sample count is not saturated. But extrapolating 0.08/doubling from 3.62 to
the 2.80 gate needs ~10 doublings (~1000× samples) from the same distribution:
not credible. The binding constraint is distribution/architecture, not steps.
Val tiles are smooth phone-photo corners (1.62 bpsp) — clean val is a weak
proxy for Kodak; noisy val (3.99) tracks the difficulty better. That val
design flaw is on this prototype; a re-run needs representative clean val.

## Int simulation vs float

Int8 weights (per-layer symmetric), int8 inputs/activations (activation steps
calibrated on clean validation only), integer matmuls simulated exactly
(int8×int8 sums exact in float32), outputs quantized (mu 1/16, log-scale 1/64,
weight logit 1/16), cross-channel scalars 1/64.
Kodak 3.629 vs float 3.620 (**+0.25%**); val 1.622 vs 1.621. Integer decode
is not the problem — quantization cost is negligible at this scale, consistent
with PerLIC's int8 claim. No fake-quant training was used; post-hoc PTQ sufficed.

## Adapter oracle (fit ON test image, adapter bytes counted — oracle, not a claim)

Low-rank adapter on trunk→head (Δout = h2·A·B + Δbias), fitted per image,
int8-quantized, bytes counted (r4: 395 params, 409 B; r8: 775 params, 789 B),
pre-committed images kodim01/08/23:

| image | base | r4 incl. bytes | r8 incl. bytes |
|---|---:|---:|---:|
| kodim01 | 4.000 | 3.438 | 3.443 |
| kodim08 | 4.097 | 3.679 | 3.666 |
| kodim23 | 3.244 | 2.951 | 3.000 |
| avg | 3.780 | **3.356** | 3.370 |

Adapter headroom here is huge (−0.42 bpsp, −11%) but mostly **recalibration**
to Kodak grain the base model never saw — published adapter gains on a
well-trained base are ~0.15–0.20 bpsp. Even oracle-adapted (3.36) is far from
the ≤2.70 adapter target. No credible adapter path from this base.

## Diagnostics: why it missed

- Residual scale mismatch: clean training tiles MED/subtract-green residual
  mean|r| ≈ 1.0/channel. Kodak: kodim01 [8.71, 1.08, 1.15], kodim08
  [8.68, 1.43, 1.58], kodim23 [2.96, 1.20, 1.27] (G, R−G, B−G). Subtract-green
  dumps all luma detail + film grain into G; phone JPEGs are denoised/smooth,
  so the model rarely saw G residuals of Kodak magnitude. Noise augmentation
  σ≤4 on a smooth base does not synthesize Kodak-like texture.
- Predicted narrow-component scale median ≈2.0 on kodim01 vs G mean|r| 8.71;
  mu-offset std only 0.76 (MLP barely improves on MED as a predictor).
  Oracle global log-scale shift is −0.2…−0.4 (shrinking helps slightly) —
  not a one-parameter calibration fix; the conditional model itself is
  out of distribution.
- On clean data, predictor/transform entropy: subtract-green+MED 1.531,
  YCoCg-R+MED 1.493, planar 1.727, GAP-lite 1.790 avg bits — MED is fine
  in-distribution; YCoCg-R is a small clean-data win worth taking next time.
  No v2 was trained: expected gain (~0.05–0.15 bpsp) cannot close a 0.82 gap,
  and choosing it from Kodak diagnostics would break the untuned rule.
- Vs work-mlp's death: this prototype fixed several named causes (mixture
  head, cross-channel conditioning, neighbor-residual/activity features,
  adapter measured, int cost negligible, learned > classical same-host).
  The remaining named causes — large clean photo corpus, true recurrent
  state, value sets, better transform/predictor host — are exactly the gap.

## What would make the gate informative (next attempt, in order)

1. **License-clean natural-photo corpus at Kodak-like grain/detail** —
   Open Images verified CC BY/CC0 subset + provenance manifest (per leap
   doc), or a much larger set of Joshua's unprocessed photos. This is the
   blocker; without it any gate number measures distribution shift.
2. Representative clean validation (grainy/detail tiles), not smooth corners.
3. YCoCg-R + stronger base predictor (OLS/GAP-class) or direct-mu head with
   larger mu scale; true recurrent state; value-set renormalization.
4. Adapter in the loop from the start (bytes counted), since oracle headroom
   is real even if this run's number is inflated by recalibration.
5. Re-run gate unchanged: ≤2.80 bpsp untuned Kodak + credible path to ≤2.70.
   Until then: **lane 1 not proven, not disproven — data-blocked.**
