# Fund2 causal states — KEEP (integration trial, not a codec claim)

Creator: Joshua Garrett Watts / Holowatts. Lab only, no install/site/push.
Gate pre-committed in GATE.md (amendments noted there, before causal numbers
except where stated). Code: experiment.py, rans_roundtrip.py.
Data: results.json, roundtrip.json, assignments.npz, run.log.

## Verdict vs gate
KEEP. Primary GRAD causal-greedy K=125 beats matched standard K=125 by
**+4.04% static held-out bits** (2.31771 vs 2.41535 bpp), **+3.88% net** of
entropy-coded assignment table charged once over held-out corpus
(2.32161), wins 5/6 held-out images static (1 tie), and crushes random
(mean 2.55628) and shuffled-history (3.44231) controls at K=343.
Gate required >=0.50% gross+net, >=4/6 wins, clear control margin: all pass.

Codec-realism check (exact sequential-adaptive Dirichlet-multinomial bits,
prior=train counts, reset per image — reported for every model, not the gate):
causal K=125 **2.06584 adapt bpp vs standard K=125 2.08752 (+1.04%)** and vs
best standard at any K (K=343, 2.08147) **+0.75%**; net of table once 2.06974
(+0.85% vs matched). So roughly 3/4 of the static gain is distribution-
mismatch pooling that per-image adaptation also fixes; a real ~0.75–1.0%
context-quality gain remains at small K. That is the number to carry forward,
not 4%.

## Setup
- G channel only, MED predictor, exact residual alphabet 511, centre
  768x768 tiles. Train 6 images / held-out 6 disjoint images
  (photo/flat/alpha/screenshot classes both sides), 3,515,940 px each side.
- GRAD histories: fine symmetric log-quantized gradients
  (W-NW, N-NW, NE-N), 13^3=2197 nominal, 2193 occupied. Causal states =
  greedy agglomerative merging minimising train cross-entropy increase over
  19 residual bins (epsilon-machine state-merging style; float32, approximate
  best-partner maintenance), snapshots K=27/64/125/343/729/1331.
- RICH histories: gradients 7^3 x prev residuals (rW,rN) 5x5, 8575 nominal,
  6735 occupied; Lloyd distribution-VQ from standard init, K=1125.
- Standard controls: symmetric log quantization of same features, matched
  nominal K (formula assignment, no table charge). Causal/random/shuffled
  assignments charged entropy-coded table over nominal histories; raw table
  also in results.json. Unseen histories (0.036% GRAD, 0.634% RICH held-out)
  fall back to marginal. State distributions: train counts + alpha=32
  marginal-centred prior, identical for all models.

## Numbers (held-out bpp; static / adaptive)
| model | K | static | adapt | net static (table once) |
|---|---|---|---|---|
| marginal | 1 | 3.03023 | 2.83260 | — |
| GRAD standard | 27 | 2.65839 | 2.36602 | — |
| GRAD causal-greedy | 27 | 2.28425 | 2.08610 | 2.28666 |
| GRAD causal-greedy | 64* | 2.28730 | 2.06777 | 2.29058 |
| GRAD standard | 125 | 2.41535 | 2.08752 | — |
| **GRAD causal-greedy** | **125** | **2.31771** | **2.06584** | **2.32161** |
| GRAD causal-lloyd | 125* | 2.36809 | 2.08117 | 2.37219 |
| GRAD standard | 343 | 2.41895 | 2.08147 | — |
| GRAD causal-greedy | 343 | 2.39903 | 2.08204 | 2.40402 |
| GRAD causal-lloyd | 343 | 2.38218 | 2.08003 | 2.38708 |
| GRAD standard | 729 | 2.45383 | 2.10745 | — |
| GRAD causal-greedy | 729 | 2.45103 | 2.10461 | 2.45678 |
| GRAD standard | 1331 | 2.46388 | 2.11596 | — |
| GRAD causal-greedy | 1331 | 2.47993 | 2.12573 | 2.48628 |
| GRAD fine unclustered | 2193 | 2.50131 | 2.14277 | — |
| GRAD random (3 seeds) | 343 | 2.543–2.570 | 2.214–2.228 | ~2.55–2.57 |
| GRAD shuffled-history | 343 | 3.44231 | 2.51472 | 3.44728 |
| RICH standard | 1125 | 2.45913 | 2.12116 | — |
| RICH causal-lloyd | 1125 | 2.43418 | 2.09702 | 2.45140 |
| RICH random | 1125 | 2.55287 | 2.20492 | 2.57387 |
| RICH shuffled-history | 1125 | 3.56269 | 2.52380 | 3.57677 |
| RICH fine unclustered | 6735 | 2.50832 | 2.16366 | — |

*exploratory (added after K=125/343 seen; gate rests on predefined Ks).

Per-image, causal-greedy K=125 vs standard K=125 (static / adapt % saved):
photo-phone-3 +2.31/+2.02, photo-phone-4 +3.83/+2.45, photo-png-1
+6.51/-1.12, screenshot-1 +1.80/-0.90, flat-logo-alpha-2 ~0/~0 (near-flat
tile, 0.023 bpp), alpha-x1 +3.46/+3.40. Adaptive losses on photo-png and
screenshot = class-shift sensitivity; static wins everywhere non-tied.

## MDL / table accounting
K=125 assignment table: 13,726 bits entropy-coded (1,716 B), 15,329 bits raw.
Break-even vs matched standard: 141k px static, 633k px adaptive; vs best
standard (K=343) adaptive 878k px. Charged per held-out tile set it still
wins static (2.34113 vs 2.41535); adaptive per-image charge = 2.08926,
about tied with standard K=125 and behind K=343 — so ship the table as an
offline codec constant (~1.7 KB), not per image. RICH table is 7,566 B
entropy-coded and eats most of its gain (net static only +0.31%).

## Reading
- Causal-state merging is a real context-design win at small K (27–125):
  27 causal states match 343 standard contexts adaptively (2.08610 vs
  2.08147); 125 beat every standard K. Standard quantization wastes contexts
  on predictively-equivalent gradient combos and splits equivalent ones.
- Gain inverts by K=1331 (causal worse): merging benefit is pooling/
  regularisation, not capacity. Unclustered fine histories are bad
  (2.50131 static) — clustering, not finer histories, is the lever.
- Greedy merging beats Lloyd VQ at matched K (125: 2.31771 vs 2.36809
  static; 2.06584 vs 2.08117 adapt) despite Lloyd optimising train cost
  harder — merge-tree regularisation generalises better. RICH Lloyd
  collapsed 1125->496 occupied states.
- RICH (prev-residual histories) standard is worse than GRAD standard;
  causal RICH recovers only to 2.09702 adapt, still behind GRAD causal.
  Prev-residual history features as quantised here do not help.

## Roundtrip proof
rANS (TOT=2^15 quantized state CDFs), GRAD causal-greedy K=125, held-out
photo-phone-3 tile, causal decode: **SHA-256 exact**
cef9daaf159e0a9386faf08afb123d0c277aebf60496c69adc14f154f9aaa817 both sides,
585,990 symbols, coded 205,248 B vs ideal 204,303.7 B (+0.46% CDF-
quantisation floor, same accounting for any model). Border rows/cols copied
raw, excluded from both counts. roundtrip.json. (experiment.py's original
Subbotin range coder was buggy and diverged — exact=false in results.json;
superseded by rans_roundtrip.py, self-tested on synthetic data.)

## Caveats / next step
Isolated MED+G residual coder, centre tiles, 6+6 images: NOT a comparison
against merge14/fm4, whose mixer/APM/bias contexts may already capture part
of this. Main interpretation threat: standard control was not threshold-
tuned per-gradient nor sign-canonicalised (JPEG-LS style). Next lane, in
order: (1) stronger standard control — train-tuned thresholds + sign
canonicalisation at K=125/343; if it closes the adaptive gap, causal table
is just an expensive way to tune quantization. (2) If gap survives, trial
the 2197-entry K=64/125 causal table as an added context in the merge14
host on full corpus, tournament-gated, never-worse. Expected transfer is
<=0.75% and probably less inside the full mixer; do not quote 4%.
