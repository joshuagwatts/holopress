# HoloPress tiny int8 MLP head prototype (work-mlp, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = `work-cjxl2/holopress6.c`
(copied to `base.c`, built `hp6base`). Candidate `holopress6.c` = base +
`patch_mlp.py` (asserts every hunk, re-runnable from pristine base) +
`mlp.inc.c` + `mlp_weights.h`. Work only in this directory; nothing
installed to mainline, no site push, REPORT.md untouched.
Every size below is a real run, SHA-256 exact RGBA PASS (incl. hidden
RGB under alpha=0). CPU times are child user+sys on a contended VM
(parallel lanes running) — upper bounds, compare ratios not absolutes.

Build: `gcc -O3 -march=native -o hp6mlp holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `--only-mlp` isolation; `HP_MLP=1` adds Mode M as a tournament
candidate (env-gated, NOT in default candidate set); `HP_MLP_XF=0|1|2`
forces transform. Decode needs no env (header carries xf/const mask;
verified decoding with clean env in bench.py).

## Verdict: KILL standalone Mode M — do not integrate

Measured: MLP-only loses to the base tournament on **all five** bench
items by +6% to +78%, and decode is ~0.4 MP/s. The env-gated hook
exists in this directory's copy for reproducibility only; per the
integration rule (integrate only on a net tournament win) it should
**not** be merged, even env-gated: a trial encode costs ~4.7 CPU-s per
2 MP image and, if it ever won, decode would be ~10–30x the chosen
mode's. Keep the training/feature/spec machinery as research; the
only plausible revival is MLP mu/scale as an extra context/mixer
inside the existing G/D literal paths (where LZ/value-sets already
win), gated on beating D+/J isolation — not another standalone mode.

## What was built

**Mode M (hdr[3]=11)** — pixel-major A,c1,c2,c3; scout-chosen transform
per image (0 YCoCg-R, 1 subtract-green, 2 identity; scout = sampled
exact-CDF estimated total bytes); constant planes elided (mask +
int16 values in payload, counted); base predictor MED; MLP outputs
mu-offset (Q2, clamp ±24) + log2(scale) (Q8, clamp [−3.5, 6]);
residual coded with discretized logistic CDF quantized to 16 bits,
partition-exact over the value-range alphabet (freq ≥ 1, intervals
tile [0,65536) — no gaps/overlaps), on the existing range coder.

**MLP**: 39 causal int8 features → 32 → 32 → 2, ReLU, 2,402 params
(int8 weights scale 1/64, int32 biases scale 1/4096, activations int8
clamp [0,127] after >>6; 2,336 MAC/value). Features: neighbour diffs
vs MED (W/N/NW/NE/NN/WW), gradients + abs gradients, neighbour
residuals (W/N/NE), previous-channel residual/value/cross-diffs,
alpha value/diff/zero/255 flags, MED level, channel one-hot,
transform id, x/y parity. Integer-only inference; sigmoid (1025) +
inv-scale (305) tables in `mlp_weights.h`; weights are format spec
(`MLP_VER=1`, weights SHA-256
`8054a8180cf4a85c0ca2041ac2e79088aab8b89522e55c26061fdbce319de9cc`;
changing any weight = new version). Deterministic: repeated encodes
byte-identical (checked photo-ish + alpha-photo, pre/post fine-tune).

**Training** (numpy manual Adam, analytic grads numeric-checked with
fake-quant disabled; fake-quant STE for int8 weights/activations so
float≈int: train subset float 1.0080 vs int 1.0068 bits/val pre-ft):
discretized-logistic NLL. License-clean data ONLY: Joshua's
`corpus/` alpha/footage tiles + `corpus-drive/` photo/flat tiles
(local test only, aggregate numbers only here) + 16 self-generated
procedural images. NO DIV2K/Kodak/Shadertoy/external sets. Bench
items excluded from training (alpha-x1, screenshot-1, and the
synthetic photo-ish/alpha-photo/cathedral were never trained on).
2.96M sampled channel-values (79% zero residuals — flat/alpha-heavy);
12 epochs on a 988k subsample, then 5 fine-tune epochs on the full
set. Train bits/val 1.007 → 0.970 after fine-tune.

## Bench vs base (bytes, all SHA-256 PASS)

Base tier: archive for small items, fast for alpha-1/screenshot
(sizes equal archive there per work-cjxl2). `cand` = hp6mlp
`HP_MLP=1` same tier (never-worse tournament check; pre-ft weights
except alpha-1 re-run post-ft). Mode J column from work-cjxl2 for
context (best J config per item).

| item | base | MLP-only (ft) | vs base | MLP pre-ft | Mode J | cand (HP_MLP=1) |
|---|---:|---:|---:|---:|---:|---:|
| photo-ish 512×384 | 120,391 | 128,084 | +6.4% | 128,284 | 125,836 | 120,391 |
| alpha-photo 512×384 | 213,392 | 379,089 | +77.6% | 322,649 | 238,665 | 213,392 |
| cathedral-nave-mirror 480×270 | 65,680 | 116,195 | +76.9% | 117,975 | 95,600 | 65,680 |
| alpha-1 1920×1080 | 240,313 | 306,138 | +27.4% | 310,377 | 247,055 | 240,313 |
| screenshot-1 1080×2280 | 294,028 | 479,505 | +63.1% | 506,277 | 294,272 | 294,028 |

Never-worse: cand = base on 5/5 (MLP never chosen). Default candidate
set unchanged: hp6mlp with no `HP_MLP` = base byte-size on photo-ish
(120,391, same chosen mode). MLP decode CPU: alpha-1 4.53 s,
screenshot 3.98 s, small items 0.13–0.50 s (vs chosen-mode decode
0.05–0.63 s in cand runs). MLP encode ≈ decode + scout.

Python int-sim vs C size agrees within ~1% (photo-ish est 127,267 vs
128,284; alpha-photo 318,986 vs 322,649 pre-ft) — no feature-parity
bug; the model is genuinely this weak standalone.

## Held-out tiles (bits/value, int inference, best xf)

Whole-image holdouts, 4 fixed 384×384 tiles each, stride 2. MED+const
= MED predictor + per-set fitted constant logistic scale (weak
baseline — beating it is necessary, not sufficient).

| held-out set | MLP pre-ft | MLP ft | MED+const |
|---|---:|---:|---:|
| photo (whole-image holdout) | 0.850 | 0.839 | 1.654 |
| flat-logo-alpha (holdout) | 0.148 | 0.138 | 0.379 |
| alpha-1 tiles (same clip as train siblings) | 0.547 | 0.534 | 1.570 |
| screenshot tiles (bench item, not trained) | 0.509 | 0.483 | 1.341 |

## Expected vs measured

Expected (batch3-neural): MLP head might approach/beat D+/J on
photo/alpha where residual modelling dominates, lose cathedral/
screenshot to LZ/palette. Measured: loses everywhere, including
photo (+6.4%) and alpha-1 (+27.4%), and is worse than Mode J
standalone on every item. Reasons, in likely order:
1. No per-image adaptation. D/J adaptive binary contexts learn each
   image's residual distribution; fixed MLP weights cannot. This is
   the big one on unseen content (alpha-photo Y channel alone codes
   at 5.85 bits/val).
2. No LZ/match, palette, or value-sets — cathedral/screenshot gaps
   are structural, as expected, just larger.
3. Training scale/breadth: 2.96M values from one artist's corpus +
   procedural, 2,402 params, no recurrent state. PerLIC's numbers
   come with broad-corpus training + value sets + per-image adapter;
   none of those are in this prototype.
4. Logistic single-component distribution vs adaptive token coding
   on structured residuals.

## Overfit caveats (plainly)

- Alpha-1 held-out tiles are the same clip as training siblings
  alpha-x2/x3/x4 — not independent evidence. Photos are same-device;
  flat/logo same source family. True generalization is weaker than
  the held-out table looks.
- Fine-tuning improved every held-out set yet made alpha-photo
  (unseen synthetic) 17% worse (322,649 → 379,089): direct evidence
  of distribution overfit. More epochs on this corpus ≠ better codec.
- Held-out numbers are sampled tiles, not full images; tile content
  density differs from full-frame (alpha-1 tiles 0.534 bits/val vs
  full-frame MLP 306,138 B = 0.295 bits/val).
- One seed, one architecture (H=32; H=48/64 untested — decode cost
  already disqualifying, wider only worsens it). No hyperparameter
  sweep; a better-tuned run might close a few percent, not 27–78%.

## Files

`common.py` (feature/CDF spec), `data.py` (license-clean data +
procedural), `train.py`, `finetune.py`, `export_weights.py`,
`mlp.inc.c`, `mlp_weights.h`, `patch_mlp.py`, `bench.py`,
`results.jsonl` (+ `results_preft.jsonl`), `weights_h32.npz`,
`weights_h32ft.npz`, `heldout_h32.json`, `train_h32.log`.
Data caches `train_data.npz`/`heldout_data.npz` are derived from
Joshua's corpus — local only, do not publish.
