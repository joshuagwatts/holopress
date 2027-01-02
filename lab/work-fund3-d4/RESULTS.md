# HoloPress fund3 — D4 orbit pooling falsify: KEEP (gate), weak/fragile
Creator: Joshua Garrett Watts / Holowatts. Candidate only, no install/site/push.
Design frozen in PRECOMMIT.md before numbers; `python3 run.py` reproduces
(results.json, run.log). Corpus read in place from ../work-heldout/corpus,
DEV split only — TEST split untouched.

## Setup (as precommitted)
201 train / 99 eval images (photo split by author hash, no author overlap;
procedural by index; eval = 39 photo + 10 each alpha/flat-art/gradient/
palette-text/screenshot-ui/texture-noise). 39,056,310 train / 19,236,690
eval RGB samples. Symbol s = sign(dominant gradient q) * MED residual,
context from signed-log-quantized (qx,qy) = (N-NW, W-NW), 441 base cells.
All models code the identical symbol stream; only context grouping differs.
Primary = per-image online (prequential) MDL, counts reset per image,
prior beta=16 * train global P(s). Computed in exact count-only Gamma
form (order-independent; asserted vs brute-force sequential in run.py).
Secondary = static train->eval cross-entropy, same prior form.

Count tables: D4 orbit sizes over 441 cells = {1x1, 4x20, 8x45} = 66
contexts. Table entries (contexts x 511 symbols): D4/random 33,726;
unpooled441 225,351; unpooled81 41,391; unpooled49 25,039;
orientation 79 ctx / 40,369 (2 octants impossible at hi=1);
transpose231 118,041; octant9 4,599; global1 511.

## Results (bits/sample; lower better)
| model | ctx | online (primary) | static | photo online |
|---|---:|---:|---:|---:|
| **D4 pooled** | 66 | **2.432290** | 2.693252 | **3.418661** |
| unpooled49 (coarse) | 49 | 2.456320 | 2.760152 | 3.420030 |
| unpooled81 (coarse, more ctx) | 81 | 2.461616 | 2.722958 | 3.420810 |
| orientation-label-only (hi,octant) | 79 | 2.470774 | 2.771805 | 3.435902 |
| transpose-only (diagnostic) | 231 | 2.496338 | 2.671645 | 3.447580 |
| unpooled full | 441 | 2.531037 | 2.677289 | 3.467712 |
| random-orbit x8 (exact matched) | 66 | 2.546946 mean [2.536100, 2.551285] | 3.006683 mean | 3.572015 mean |
| octant-only / global | 9 / 1 | 2.603822 / 2.725140 | 3.117058 / 3.675169 | 3.605257 / 3.670063 |

D4 online margins: vs unpooled49 +0.024030 (0.98%), vs unpooled81
+0.029326 (1.19%), vs orientation +0.038484 (1.56%), vs random-orbit
mean +0.114656 / max seed +0.118995, vs full unpooled +0.098747.
Photo vs random mean +0.153354.

## Gate verdict: KEEP
Precommitted gate: beat unpooled81, random mean AND max, and orientation
by >=0.005 bits/sample overall, and random mean on photo. All pass with
~5-23x margin. Full D4 pooling is NOT killed at this scale.

## Fragility — read before spending on it
- Overall margin is gradient-class driven. Excluding gradient, D4
  2.527708 LOSES to unpooled49 2.514580 (-0.013128) and only ties
  unpooled81 2.528770 (+0.001062). Gradient = procedural smooth plane
  waves; do not generalize its win.
- Photo margin vs best unpooled control is only +0.001369 bits/sample
  (0.04%) — real vs random (+0.153, grouping structure is genuine), but
  tiny vs simply using a coarser unpooled grid.
- Per class online, D4 loses to best control on alpha (-0.097919 vs
  unpooled49), gradient (-0.052144 vs unpooled441), palette-text
  (-0.002761 vs transpose), texture-noise (-0.035253 vs unpooled49);
  wins photo/flat-art/screenshot-ui narrowly. It beats random-orbit
  mean on every class.
- Static (pretrained-table regime): D4 2.693252 loses to transpose-only
  2.671645 and full unpooled 2.677289 — invariance is approximate, and
  the online win is an adaptation-speed effect at 256x256 reset-per-image.
  On large images or with pretrained tables the gain should shrink and
  may reverse; transpose-only is the better static grouping.
- Context here is only 2 gradients + MED, far cruder than mixg; no codec
  byte claim follows. Alpha channel excluded.

Next falsify if pursued: D4 vs unpooled49/81 inside a real context model
on photo + alpha at larger tile/image size (adaptation dilution lower),
precommitted; kill if photo margin stays ~0.001 bits/sample.

## Roundtrip / hashes
s -> r identity asserted on every sample (sign from causal context);
reconstructed interior RGB (pred + sign*s) SHA-256 ==
original interior RGB SHA-256 ==
6074cb0af71213f902e3d62683303e65af5282d6d4a43795e2c87acd0a676c5e
Eval symbol stream (int16 LE) SHA-256 =
ac0452dc7a54f61dd37641e448505d3ff15c5b74cda8ac4f1732747b58b33a01
