# HoloPress leap lane B — learned architecture v2 (recurrent state + value sets)
2026-12-31. Creator: Joshua Garrett Watts / Holowatts.
Work only in `work-learn3/`. No mainline/site/REPORT change, no git push.
Config pre-committed in `PRECOMMIT.md` before any Kodak evaluation
(amendments: CPU pace, optimizer-step count, crash resumes, GAP bug +
predictor selection on clean val, int-sim per-channel scales — all
documented there). Numbers: `results.json`, `train_hist.json`, logs.
Kodak aggregates only below; per-image rows stay in local `results.json`.

## Verdict: GATE FAILED — configuration killed at this decode price.

| measure | bpsp (Kodak 24, held out) |
|---|---:|
| **gate threshold** | **≤2.80** |
| cjxl e9 reference | 2.885 |
| prior lane int-sim (MLP/MED, no state/value sets) | 3.185 |
| **this host v2, float** | **3.055** (+5.9% vs cjxl) |
| **this host v2, int-simulated** | **3.063** (+6.2% vs cjxl) |
| classical same-host v2 (MED + activity-bucket logistic, SG) | 3.452 |
| adapter oracle r4/r8, 3 imgs avg, bytes counted (label: oracle) | 3.190 → 3.194 / 3.204 |

The stronger host is real and worth −0.122 bpsp int-sim vs the prior lane
(3.185 → 3.063), and the learned-vs-classical margin widened from 8.2% to
11.3% on Kodak (13.7% on clean val). It still misses the gate by
0.263 bpsp, trails cjxl by 6.2%, and the adapter oracle shows **zero
headroom** (below), so there is no credible path to ≤2.70 from here.
**Do not proceed to C integration. This configuration is killed** — at
18,828 MACs/px (archive-tier price, ~1.4× the prior decode budget) a
0.26 bpsp gate miss is not a foundation to build on. Lane 1 remains
blocked; the binding constraint moved but did not break (diagnostics).

## Host v2 as built (exact config)

- Data: Open Images CC BY 2.0 corpus reused read-only from
  `../work-leap-learn2/` (`manifest.jsonl`, 640 images with per-image
  license/author/sha256; images + checkpoints local only, not
  redistributed). Split unchanged: **600 train / 40 val** whole images.
  No DIV2K/Flickr2K/CLIC; Kodak test-only, never train/select/calibrate.
- Transform/channel order: subtract-green **G, R|G, B|G** (alpha absent
  in corpus/Kodak RGB; A|RGB untested).
- Predictor: MED base + direct-mu (trunk mixture mu, linear
  neighbor-residual mu correction 3×4, same-pixel cross-channel
  correction 6). GAP-class predictor was implemented, bug-fixed, and
  **rejected on clean-val classical evidence** (below); GAP dh/dv and
  GAP−MED diff remain features.
- **Recurrent state**: per-column gated SSM/GRU-lite state, dim 32,
  carried row→row, BPTT through tile rows; update from decoded row
  (u dim 14: residuals, |residuals|, activity, gradients, equality,
  value-set stats), z=sigmoid(u@Wz+bz),
  cand=tanh(u@Wu+decay·h+bu), decay=sigmoid(alpha) learned ≈0.68–0.79,
  h=(1−z)h+z·cand; h enters next row's trunk (h@Wrec). Plus causal
  scalar EMA states (horizontal + vertical signed/|r| per channel,
  decay 0.6) as features, fixed-point form in int-sim.
- **Value sets**: K=6 causal neighbors (W,N,NW,NE,WW,NN). G set =
  neighbor G; R set = neighbor R renormalized by current G; B likewise.
  One exact pmf: p(r)=(1−a)·p_mix(r)+a·Σ_{cand_i=r} w_i,
  a=0.9·sigmoid(·), w=softmax(·) from trunk — membership + index counted
  inside p(r), duplicates sum, escape is the mixture mass. Freq floor
  1/65536.
- Trunk: 76 causal features → 80 → 80 → 36 (per channel 2-component
  logistic mixture 5 + value-set a-logit 1 + w-logits 6), ReLU.
  **19,126 params, 18,828 MACs/px** (≈7.4 GMAC per 0.39 MP image;
  archive-tier decode price named in pre-commit). Model side info
  (int8 weights + per-channel scales + biases, ~19.5 KB) not counted in
  bpsp, same convention as prior lane/cjxl reference; adapter bytes are
  counted. Measured numpy row-sequential eval under shared-VM load:
  ~14 s/image int-sim including feature extraction (unoptimized
  prototype, not a C decode estimate).
- Training: numpy manual BPTT, gradcheck passed (incl. recurrent and
  value-set params). Batch 6 tiles × 64² (24,576 px), 448 steps
  (11.01M px) Adam lr 4e-3 cosine, augmentation as prior lane
  (flip/transpose, 10% sharpen, 25% gain/offset, noise σ∈{0,0,0,.5,1,1.5},
  no blur), grad clip 5. Extension rule triggered (+112 steps lr 1e-3,
  13.76M px total). Checkpoint selection by clean val only (12 val
  images, center 256 crops, 786k px). Two service-restart kills resumed
  from checkpoint+Adam state (pre-commit amendments).

  | samples | val bpsp |
  |---:|---:|
  | 1.38M | 2.719 |
  | 2.75M | 2.680 |
  | 4.13M | 3.068 (instability spike) |
  | 5.51M | 2.771 |
  | 6.88M | 2.755 |
  | 8.26M | 2.654 |
  | 9.63M | 2.630 |
  | 11.01M | 2.622 |
  | 12.39M | 2.650 |
  | **13.76M (selected)** | **2.615** |

  Prior lane val plateau was 2.711; host v2 val is −0.096 better.
  Training is visibly unstable mid-run (val spike at 4.13M in both runs,
  gradient-norm spikes to 10–55, clipped) — recurrent BPTT + lr 4e-3 is
  near the edge; the anneal tail does the real work.

## Classical same-host v2 baseline + predictor attribution

Activity-bucket logistic fitted on clean train tiles (unaugmented,
48×192²), SG residuals:

| predictor | val bpsp | Kodak bpsp |
|---|---:|---:|
| **MED (selected)** | **3.030** | **3.452** |
| GAP-G / MED-chroma | 3.041 | — |
| GAP (fixed) | 3.131 | — |
| prior classical YCoCg-R (different fit protocol) | 3.094 | 3.471 |

GAP-class prediction does not help this corpus (JPEG-detail character;
chroma GAP residuals are worse than MED). First training run used a
reversed-blend GAP host by bug (archived `run1_buggygap/`, best val
2.673) — caught by this classical check before any learned Kodak eval;
retraining on MED host bought −0.058 val.

## Ablations (clean val, eval-time on trained net — co-adaptation caveat)

| ablation | val bpsp | Δ vs full 2.615 |
|---|---:|---:|
| no recurrent state (h:=0) | 2.939 | +0.324 |
| no EMA features (zeroed) | 2.686 | +0.072 |
| no value sets (a:=0) | 2.644 | +0.029 |
| GAP host swap (features/residuals/candidates recomputed) | 2.774 | +0.160 |

Eval-time ablation overstates components the net co-adapted to
(especially state), so read these as ordering, not retrained deltas:
**recurrent state is the load-bearing ingredient**, EMA states second,
value sets a real but small +0.029, GAP host actively harmful here.

## Int simulation vs float

Int8 weights (per-output-channel scales) / int8 activations (steps
calibrated on clean val only), state on 1/127 grid, u 1/64, EMA
fixed-point, outputs mu 1/16 / log-scale 1/64 / logits 1/16, lin 1/512,
extra 1/64. Val int **2.629** vs float 2.615 (+0.55%); Kodak int
**3.063** vs float 3.055 (+0.27%). First int attempt with per-matrix
weight scales cost +0.17 Kodak / +0.27 val — diagnosed on val to the
head matrix W3 alone (+0.35 on a val subset; max/rms outlier ratio),
fixed by per-channel scales (pre-commit amendment 5). Integer decode
is again a non-issue once scales are per-channel; no hash-exact
roundtrip was built because the gate failed (per pre-commit, that
prototype is only owed on a pass).

## Adapter oracle (fit ON test image, bytes counted — oracle, not a claim)

Low-rank r4/r8 on trunk h2 (delta restricted to mixture positions,
h2/16 fixed scale), pre-committed kodim01/08/23, int8 adapter bytes
counted (514 B / 978 B): base avg 3.190 → r4 3.194, r8 3.204 incl.
bytes. **No adapter headroom** (prior lane: −0.07). A bias-only
recalibration diagnostic on kodim01 gained −0.010 raw, confirming the
oracle ceiling is ~0.01, not the −0.36 needed for ≤2.70. Plausibly the
recurrent state already does per-image adaptation causally.

## Diagnostics: what v2 proved

1. **The named ingredients work, at insufficient magnitude.** State +
   EMA + value sets + richer features: val −0.096, Kodak −0.122 vs prior
   lane, margin over classical 8.2% → 11.3%. Gate needed −0.385.
2. **Val→Kodak offset held**: float +0.440, int +0.434 (predicted
   +0.38–0.48). Gate ≤2.80 therefore needs val ≲2.36 — another
   −0.25 val beyond v2. Nobody should read val 2.61 as near-gate.
3. **GAP is dead on this data** (classical + ablation agree); MED +
   direct-mu is the right base here. Stronger-predictor hopes should
   go to learned mu/context, not CALIC formulas.
4. **Adapter path is closed** for this host family: oracle ≈0.
   ≤2.70 would have to come from the base model itself.
5. Remaining levers, in likely order: training scale/stability
   (13.8M px, unstable BPTT, ~560 Adam steps is small), model scale
   (80-wide trunk at archive price already), data character
   (1024px JPEG mirror vs film grain — offset +0.44 is the tax),
   horizontal recurrence (state is vertical-only; EMA covers left
   context only scalar-wise). None is a tweak; each is a new gate.

## Verdict restated

Gate ≤2.80 int-sim untuned Kodak: **3.063, FAILED by 0.263**.
Adapter path to ≤2.70: **none (oracle ≈0)**. Configuration killed, no
C integration claim, no re-run of this configuration with more of the
same. A future lane-1 gate needs a host/data/training change plausibly
worth ≥0.27 bpsp Kodak (≥0.25 val) before Kodak is touched again —
and should pre-commit the val target (≲2.36) alongside the Kodak gate.
