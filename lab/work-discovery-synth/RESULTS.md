# HoloPress discovery lane C: constrained program synthesis (integer causal)

Creator: Joshua Garrett Watts / Holowatts. Standalone discovery lane; no
install/site/push, no codec integration. Question: can a **small integer
causal program** (bounded ops, deterministic, causal taps only) beat the
current predictor family by **≥1% net of side info** on a corpus class?
Kill otherwise.

## Verdict

- **KEEP (one class): cathedral/shader.** Synthesized per-channel program
  is **+18.01%** vs the best baseline predictor on the full class and
  **+16.22%** on held-out items, net of side info. Hash-exact roundtrip
  PASS on both held-out items. Scope of the keep is narrow — see
  "What the keep does not mean" below: this is a candidate predictor /
  feature for an integration trial inside the cath/bitmix host, **not**
  a standalone codec win (its entropy proxy, 0.637 B/px, is well above
  merge15's actual cathedral archive bytes, 0.442 B/px).
- **KILL: photo (−2.75%), alpha (−11.83%), control gradient/noise
  (−0.56%), flat (+9.00% pooled but −59.35% held-out — overfit, gate
  caught it), global/generalist program, and the context-program lane**
  (estimator bias, below).

## Pre-committed gate (written in `synth.py` docstring before any run)

KEEP a synthesized predictor for a class iff, on the **full class**
(all items, interior samples, pooled residual entropy under a fixed
act8×channel context, side-info bits charged per image), it is
**≥1.00% below the best baseline predictor**, AND **>0% below that
baseline on held-out items** never used in search. Context programs:
same 1% bar vs the equal-budget current-style context
(act8×prevres4 = 32/channel) as a system against LS-residual +
that context, split-half cross-entropy, ≤32/≤64 contexts/channel.

## Method

- **Grammar:** per channel `pred = clamp(MED + f_c(leaves), 0, 255)`,
  ≤17 nodes/channel, depth ≤5. Leaves (all causal, decoder-known;
  residuals are w.r.t. MED, fixed): `eW,eN,eNE,eNW` (neighbor−MED),
  `gW=W−NW, gN=N−NW, gNE=NE−N`, `dWW=W−WW, dNN=N−NN`,
  `prevres` (previous channel same pixel, actual−MED), `westres`,
  `northres`, `zero`. Ops: `add sub min max avg((a+b)>>1) shr1 shr2
  neg med3 sel(a≥0?b:c)`. Integer only. Borders fall back to MED for
  every predictor; scoring is interior-only (x∈[2,w−2], y∈[2,h−1]),
  identical sample set for all.
- **Search:** genetic programming per class per channel (pop 160,
  35 gens, tournament, subtree crossover/mutation, seeded with known
  predictors: MED, west/north extrapolation, med3-of-extrapolations,
  prevres scalings, directional select). Deterministic seeds.
  37,152 unique program evaluations across classes + 8,593 global.
  Fitness = pooled H(residual|act8,ch) on subsampled train items
  + 0.0002 bit/sample/node. Validation = full interior of every item,
  histogram-pooled.
- **Baselines ("current predictors", predictor level — not the merge15
  bitmix tournament):** W, N, avg, gradient, Paeth, GAP (CALIC), MED
  (JPEG-LS; base of photo/fitpred modes), and **LS-lite**: per
  item/channel ridge least-squares correction on the same 12 leaves +
  intercept, Q8 weights charged 832 bit/image. LS-lite is a
  deliberately lean stand-in for Mode P (which adds regimes, wide
  taps, RCT scouting); a stronger regime-LS check is in follow-up.
  Best baseline on every class was LS-lite.
- **Side info:** program charged 8 + 6·nodes + 3 bit/image
  (cathedral: 167 bit/image vs LS 832); negligible at these sizes but
  included in every gain figure.
- **Classes** (train → held-out): photo (photo-ish, footage-1 → footage-3),
  cathedral (deco/coffer/crypt/curved → helix/mirror),
  flat (flat-art-1, flat-logo-3, flat-ui-12 → screenshot-1, flat-shapes),
  alpha (alpha-photo, alpha-cathedral → alpha-logo, alpha-gradient),
  control (gradient, noise; no held-out).

## Predictor results (full class, bits/sample, net gain vs best baseline)

| class | MED | GAP | Paeth | LS-lite (best base) | synth | gain all | gain held | verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| photo | 3.300 | 3.412 | 3.361 | 1.837 | 1.888 | −2.75% | −3.40% | KILL |
| cathedral | 2.082 | 2.367 | 2.079 | 1.552 | **1.274** | **+18.01%** | **+16.22%** | **KEEP** |
| flat | 0.405 | 0.584 | 0.403 | 0.326 | 0.297 | +9.00% | −59.35% | KILL (overfit) |
| alpha | 3.225 | 3.364 | 3.246 | 2.511 | 2.809 | −11.83% | −9.09% | KILL |
| control | 3.338 | 3.441 | 3.349 | 3.105 | 3.123 | −0.56% | — | KILL |

Kept cathedral program (26 nodes total; ch3 alpha is constant on this
class, hence `zero`):

```
ch0: med3(med3(med3(eN,dWW,gNE),med3(gW,gN,neg(westres)),eN),add(eN,dNN),eW)
ch1: avg(prevres,shr1(prevres))            # 3/4 · prevres
ch2: shr1(sub(prevres,shr2(prevres)))      # 3/8 · prevres
ch3: zero
```

Per-item cathedral H, synth vs LS-lite: deco 1.456/1.851, coffer
1.264/1.421, crypt 1.248/1.435, curved 1.157/1.481, helix (held)
1.231/1.376, mirror (held) 1.117/1.335 — wins every item, 11–22%.

## Mechanism (post-hoc follow-up, `followup.py`)

The gain is **conditional-median vs conditional-mean**, plus tap
discipline. Per-channel H on pooled cathedral sample:

| predictor | ch0 | ch1 | ch2 | ch3 |
|---|---:|---:|---:|---:|
| MED | 3.128 | 2.968 | 2.225 | 0 |
| LS-lite | 3.645 | 1.690 | 0.894 | 0 |
| LS regime8 (per ch×act8) | 3.323 | 1.519 | 0.872 | 0 |
| hand-simple program* | 3.079 | 1.273 | 0.858 | 0 |
| synth | **2.962** | **1.273** | **0.858** | 0 |

\* `med3(eW+dWW, eN+dNN, 0) | 3/4·prevres | 3/8·prevres | zero`,
full-class H 1.302 (synth 1.274, +2.19% over hand).

- LS-lite ch0 is **worse than MED** (3.645 vs 3.128): least squares
  fits the conditional mean of a skewed shader channel; residual
  entropy rewards the conditional median/mode, which nested `med3`
  of extrapolations approximates. Even regime-LS (full-class H 1.431)
  loses to synth by **10.99%**, so the result is not only "LS-lite
  is lean" — but Mode P's full form (wide taps, RCT, bias/signflip
  contexts) was not re-implemented here and remains untested against
  this program.
- ch1/ch2: pure prevres scaling (3/4, 3/8 — close to LS's fitted
  prevres weights ≈0.79/0.375) beats LS's 13-tap version; the extra
  taps help MSE and hurt entropy.
- Transfer: the cathedral program also beats LS-lite on
  alpha-cathedral sample (1.62 vs 1.91 bits/sample — same shader
  family) and loses everywhere else (photo, footage, alpha-photo,
  screenshot, noise). It is a shader-class specialist.
- Flat kill detail: synth wins train UI/logo big (flat-ui-12
  0.112 vs LS 0.240; flat-logo-3 0.054 vs 0.101) and loses
  screenshot-1 catastrophically (0.511 vs 0.319), which dominates
  held-out N. Alpha kill detail: complex ch0/ch3 programs hurt
  (−11.83%); the prevres ch1/ch2 parts are fine. Photo: synth
  `prevres|prevres` ch1/ch2 nearly matches LS; ch0 program is the
  deficit. Global program loses to LS-lite on 11/13 train samples
  (wins only flat-logo-3/flat-ui-12): no generalist small program.

## Context-program lane: KILL (no keep)

Structured search over bucketed causal features (act, maxerr, curv,
prev/west/north residual magnitude+sign, direction; ≤32/≤64
contexts/channel, staged triples), split-half cross-entropy
(row parity, add-0.1 smoothing) on MED / synth / LS residuals.

| class | synth+best32 vs LS+base32 (system) | best32 vs base32, same synth residuals | best32 found |
|---|---:|---:|---|
| photo | +0.82% | +3.48% | act2+maxerr4 (8/ch) |
| cathedral | +18.89% | +2.13% | maxerr4+prevabs2+prevsign (16/ch) |
| flat | +15.01% | +7.40% | maxerr4+prevabs2 (8/ch) |
| alpha | −5.55% | +2.43% | act8+prevsign+curv2 (32/ch) |
| control | +2.25% | +2.88% | act4 (4/ch) |

Not credible as a keep: the split-half estimator systematically
favors **fewer** contexts (histogram dilution) — the 256-context
current-style reference (act8×prev4×maxerr8) scored worst on every
class and act8-only often beat act8×prev4, which contradicts the
real codec where clustered/adaptive contexts cost far less than
add-0.1 split-half charges. System wins occur only where the
predictor already wins (cathedral; flat on an equal-cap sample that
underweights screenshot). Recurring hint only: coarse maxerr/act
buckets + prevres sign. A context lane needs an adaptive/clustered
entropy model to rank against current contexts; this one is killed
as measured.

## Hash-exact roundtrip (kept program)

Sequential encoder/decoder (borders MED, interior program; leaves
from decoded causal data only), held-out items:

- cathedral-nave-helix 480×270: SHA-256
  `541ae540bf8387ff620cd4b0355c35490b82c994d6207714df0f290f6d19c903`
  orig = decoded **PASS**
- cathedral-nave-mirror 480×270: SHA-256
  `97c5e3f064c956f8e539ee44fde173c008527b0ba5a84414e0df659b50cecb4f`
  orig = decoded **PASS**

## What the keep does not mean

- Entropy proxy under a fixed act8×channel context, interior only —
  not codec bytes. Standalone, synth+context ≈ 0.637 B/px on
  cathedral vs merge15 archive actual 343,681 B / 777,600 px =
  0.442 B/px (bitmix/cath host). It would lose a tournament as a
  standalone mode; the integration question is whether med3-
  extrapolation / prevres-scaling as an extra predictor or mixer
  feature inside cath/bitmix, or as a MED replacement where a host
  currently mean-fits skewed channels, buys anything there. That
  trial is the integrator's, with tournament bytes as the gate.
- LS-lite omits Mode P's regimes/wide taps/RCT/bias contexts;
  regime-LS check (+10.99% synth margin) narrows but does not close
  that gap. Cathedral alpha is constant, so ch3 is untested by this
  keep; transfer to varying-alpha shader content is suggested only
  by alpha-cathedral sample.
- Search was subsample-based (≤15k px/item); validation full.
  One GP run per class/channel, deterministic seed — no seed sweep,
  so program optimality is not claimed, only gate passage.

## Reproduce

```sh
cd ~/workspace/holopress/work-discovery-synth
python3 -u synth.py            # classes + context + roundtrip + global (~35 min contended)
python3 -u followup.py         # post-hoc verification, regime-LS, transfer, roundtrip, global
```

Data: `results.json` (all tables, programs, per-item H, context
scores, roundtrip hashes), `run.log`, `followup.log`. Corpus read
only (`work-cjxl2/corpus/*.rgba`, `work-flat2/corpus.py`); nothing
installed, pushed, or site-touched.
