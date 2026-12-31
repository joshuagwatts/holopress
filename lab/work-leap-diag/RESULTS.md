# HoloPress leap gate 3 — bit-allocation + oracle diagnostics

Creator: Joshua Garrett Watts / Holowatts. Candidate: merge8
(`HP_MERGE8=1`, archive tier unless noted), source copied into
`src/` and instrumented there only; merge8 tree untouched.
Every measured encode below reproduced the published merge8 archive
size byte-exact and decoded SHA-256-exact (only-host replication).

## Headline answers

1. **Photo/Kodak bits are literal-residual bits.** Kodak held-out
   hdr27 subset (4 images, aggregate): literal residual **76.4%**,
   token/event coding 23.5% (includes per-literal-event type bits),
   covered-literal ~0%, header/side ~0%. Photo-ish: literal ANS
   83.4% + hybrid extra bits 15.5%, side 1.1%, token 0%. A learned
   probability/predictor engine addresses the dominant share; there
   is no large token/side-info pool to reclaim on photos.
2. **Structured holes are also literal-dominated, except helix and
   screenshot.** flat-art-1 (jlm meter): literal ~93% of file.
   alpha-1: literal 95.1%. alpha-photo: literal 69.4% + value-set
   index 27.9%. Cathedral mirror: literal 45.8% + joint value-set
   43.4% + escape flags 10.1%. Helix (mixg): token/event 75.6%,
   literal 24.0% — the one representative where match/cache event
   coding dominates. Screenshot: palette-index residual 58.3% +
   hybrid extra 14.6% + token-type 18.1% (MTF 3.9%, LZ 2.4%).
3. **Header/side-info is negligible everywhere measured** (≤1.6%,
   usually <1%): weights blob alpha-photo 1.6%, screenshot host side
   1.4%, flat-art blob 2.4% (meter accounting), tile-mode maps
   0.2–0.8%. No leap hides in side-info trimming.
4. **Oracle headroom from tile/predictor/context choice alone is
   small on photos, larger on structured content (proxy).**
   Per-tile-64 predictor oracle (proxy literal stream): Kodak
   **0.65%**, photo-ish 0%, cathedral 3.9–4.6%, alpha-photo 2.2%,
   alpha-1 4.2%, flat-logo-3 9.0%, flat-art-1 1.3%, screenshot
   0.44%. Held-out context refinement (proxy, coarse→finer):
   Kodak 1.36%, cathedral 2.1–2.9%, alpha-photo 3.8%, alpha-1
   28.3%, flat-logo-3 18.8%, flat-art-1 13.6%, screenshot 13.3%.
   These proxy gains overlap and the codec already uses richer
   contexts than the proxy coarse baseline, so they are **not**
   directly remaining headroom — see caveats. Independent-quadrant
   mode oracle (measured, fast tier) never beat whole-image
   (+1.5% to +22.3% worse): quadrant-scale mode switching with
   independent coding is not free headroom; a shared-context
   in-codec tile oracle remains unmeasured.

## 1. Measured bit allocation (archive tier)

Method: `HP_DIAG=1` meter in copied source accumulates
`-log2(p_bit)` per arithmetic-coded bit by semantic class
(`patch_diag.py`); class bytes sum to stream bytes within coder
flush (~5 B). rANS hosts use clustered-histogram component entropy
(`ans_stats`, extended with ctx-family breakdown) + measured
blob/header bytes. flat-art-1 uses the existing `HP_JLM_METER`
simulation meter — its class bytes sum above the stream
(366,009 vs 349,283 stream), so treat its shares as meter-estimate,
not an exact partition.

| item (host) | size B | literal | token/match/event | value-set/joint | esc/flag | side/header |
|---|---:|---:|---:|---:|---:|---:|
| Kodak held hdr27 subset, 4 img agg | 1,818,772 | 76.4% | 23.5% | — | — | ~0% |
| photo-ish (escmix-photo) | 116,642 | 83.4% + 15.5% extra | 0% | — | — | 1.1% |
| cathedral-nave-mirror (cath) | 54,807 | 45.8% | 0% | 43.4% | 10.1% | 0.7% |
| cathedral-nave-helix (mixg) | 62,542 | 24.0% | 75.6% | 0% | 0% | 0.2% |
| alpha-photo (fitpred) | 155,659 | 69.4% | 0% | 27.9% | 0.8% | 1.9% |
| alpha-1 (alpha2) | 228,675 | 95.1% | 0% | 1.9% | 2.1% | 0.8% |
| flat-art-1 (jlm, meter est.) | 358,053 | ~93% | 2.1% | — | 1.6% flag | 2.4% blob |
| flat-logo-3 (pixbit) | 23,417 | 58.4% | 41.5% | — | — | 0.1% |
| screenshot-1 (holes/flat2) | 273,743 | 58.3% idx + 14.6% extra | 18.1% type + 3.9% MTF + 2.4% LZ + 1.0% len | — | — | 1.8% |

Per-channel literal bytes (measured, where tagged):

- Kodak agg: A 380; plane1 678,526; plane2 396,785; plane3
  313,426 (mixed xf: Y/Co/Cg mostly, one G/R-G/B-G — plane labels
  generic). Alpha is free; luma/G plane is ~49% of literal bits.
- Mirror (A/Y/Co/Cg): 59 / 24,007 / 571 / 461 — literal bits are
  almost all Y; Co/Cg are carried by the joint value-set.
- Helix literal+covered: A 21; plane1 7,655; plane2 4,358;
  plane3 3,046.
- Alpha-1 (A/Y/Co/Cg): 30,575 / 86,237 / 55,212 / 45,532 — alpha
  channel itself is 14% of literal bits.
- Flat-logo-3 (A/G/R-G/B-G): 13,641 / 36 / 0 / 0 — the image *is*
  the alpha channel; R-G/B-G constant.
- Alpha-photo / photo-ish / screenshot / flat-art-1: per-channel
  not tagged in their ANS/meter paths (not measured).

Selection notes: Kodak diag subset = 4 evenly spaced of the 8
held-out images where hdr27 won archive (of 12 held-out); allocation
is conditional on that host winning. Proxy Kodak subset is a
different 4 held-out images. Kodak reported as aggregates only.

What each lane can address, per class:

- **Photo/Kodak**: ~76–99% literal residual (+extra bits). Only a
  better probability model / predictor / adapter moves this.
  Token, side-info, tile-mode pools are ~0–1%.
- **Cathedral**: mirror split literal/joint-value-set/escape —
  context mixing + value-set modeling both address real pools;
  helix is event-coding dominated (75.6%), so match/cache/parse
  quality is the pool there. The two cathedral representatives
  disagree on where bits live; do not generalize from one.
- **Alpha**: literal-dominated (69–95%); alpha-photo additionally
  spends 27.9% on value-set index bits — value-set order/context
  is a real pool there, negligible on alpha-1 (1.9%).
- **Flat**: flat-art-1 literal ~93% (pattern lane must convert
  literals to covered/token bits; current covered-literal is only
  ~4%); flat-logo-3 already 41.5% token.
- **Screenshot**: palette-index residual + extra = 72.9% — better
  index prediction/context or glyph/pattern tokens that replace
  index literals address the pool; token-type itself is 18.1%.

## 2. Oracle bounds

### Measured: whole-image candidate spread (existing merge8 logs)
Tournament already captures whole-image mode choice. Archive
runner-up gaps: mirror +0.66% (next cath trial), helix +0.17%
(kodak3), alpha-photo +0.11%, alpha-1 +0.21%, screenshot +0.13%
(flat2), flat-logo-3 +0.27%, flat-art-1 +0.41% (J host). Mode
specialization value is already banked; remaining oracle question
is per-region choice.

### Measured: independent-quadrant oracle (fast tier)
4 quadrants encoded independently (merge8 fast), summed vs
whole-image fast size. Pessimistic: pays 4 headers, loses
cross-boundary context/matches/palette. Sum < whole would prove
headroom; sum > whole is inconclusive.

| item | quad sum | whole fast | diff | quad modes |
|---|---:|---:|---:|---|
| cathedral-nave-mirror | 67,036 | 54,807 | +22.31% | cath,cath,longmatch,longmatch |
| cathedral-nave-helix | 64,153 | 63,180 | +1.54% | cath,longmatch,longmatch,mixg |
| alpha-photo | 168,246 | 155,675 | +8.08% | escmix,escmix,fitpred,escmix |
| photo-ish | 121,712 | 117,033 | +4.00% | photo×4 |
| flat-logo-3 | 24,392 | 23,417 | +4.16% | pixbit×4 |
| screenshot-1 | 286,124 | 278,644 | +2.68% | escmix,escmix,holes,holes |
| flat-art-1 | 364,536 | 358,052 | +1.81% | longmatch,kodak3×3 |

No item shows quadrant-oracle headroom. Mirror's +22% shows how
much global structure (joint value-set across the image) independent
tiles destroy. This bounds *independent-tile* switching, not a
shared-context per-tile mode oracle, which would need in-codec
implementation to measure.

### Proxy: per-tile predictor oracle + context assignment
Proxy model (`proxy.py`, **not codec bits**): planes
[A, G, R-G, B-G], predictors {MED, W, N, grad, avg}; tile oracle =
per-tile min predictor NLL under global channel×activity8 residual
model; context oracle = held-out (odd-row) NLL, histograms fit on
even rows, coarse (ch×act8) vs fine (act8×prev-res5×gsign3) vs
finer (act16×prev-res5×above-res5), smoothing α=0.02.

| item | tile64 oracle gain* | tile256 | ctx coarse→fine | ctx coarse→finer |
|---|---:|---:|---:|---:|
| Kodak subset agg (4) | 0.65% | 0.10% | 1.26% | 1.36% |
| photo-ish | 0% | 0% | −0.16% | −0.44% |
| cathedral mirror | 3.85% | 0.48% | 1.39% | 2.10% |
| cathedral helix | 4.64% | 1.24% | 0.71% | 2.88% |
| alpha-photo | 2.17% | 0% | 3.29% | 3.82% |
| alpha-1 | 4.23% | 1.58% | 17.6% | 28.3% |
| flat-art-1 | 1.27% | 0.13% | 6.65% | 13.6% |
| flat-logo-3 | 9.03% | 4.78% | 22.6% | 18.8% |
| screenshot-1 | 0.44% | 0.10% | 8.50% | 13.3% |

\* % of proxy literal stream, which is far larger than the actual
file on structured content (e.g. mirror proxy MED entropy 143,497 B
vs 54,807 B file). Scaling by measured literal share gives an
upper-ish file-level estimate only where literal share is high:
Kodak tile64 ≈ 0.65% × 76% ≈ **0.5% of file**; alpha-1 context
proxy gains are large but alpha2 already uses gctx contexts far
richer than proxy coarse, so most of that 28% is already banked —
the proxy mainly proves context signal exists on structured
content and is nearly exhausted on photos (Kodak finer-context
gain 1.36% on a stream the codec already beats). Predictor/context/
mode/pattern gains overlap; do not sum them.

## 3. fm4 hole attribution — known vs unknown

Known (existing ablation summary in leap doc; fm4 not rerun):
cathedral OLS removal **+14.2%**, mixer/APM **+4.6%**, 2D match
**+1.8%**. Supporting evidence in `work-mid/RESULTS.md`: fm4 level
ladder on mirror (MED+6ctx+bit-mixing 84,316 B → blend+12ctx+2D
70,584 → 67,956 → +OLS 58,073); OLS marginal value is measured
*inside* the mixer, and 2D match's value is as a soft mixer input,
not as a token/predictor (as predictor it was harmful, +3–4k).
Merge8 already beats fm4 by 4.50% on cathedral six (367,474 vs
384,803 B), so cathedral attribution describes a hole already
closed.

Unknown: **no fm4 ablation exists for screenshot-1 (+12.79%),
flat-art-1 (+15.16%), or helix (+13.43%)**, and the +4.6%/+1.8%
pair's primary source was not located in REPORT.md / rivals/fm4 /
lane RESULTS (cited from the leap doc summary). Cathedral shares do
not transfer automatically: merge8 wins cathedral while losing
double digits on flat/screenshot/helix, and the measured bit pools
differ (helix event-coding 75.6%; screenshot palette-index 72.9%;
flat-art literal ~93%). Hypothesis only: structured holes involve
mixer contexts / match / value-set / glyph repetition more than
photo predictor quality. Assigning the holes among OLS vs mixer/APM
vs 2D match vs exact-colour contexts would require fm4 ablations on
those three items, which were not run (per task constraint).

## Caveats

- DIAG class bytes are arithmetic-coder `-log2(p)` accounting, not a
  physical byte partition; ANS component bytes are
  clustered-histogram entropy. Both reconcile to file size within
  flush/blob accounting stated per item.
- Mixg/kodak3 "tok" includes token-type bits for literal events, so
  literal-addressable share is lit + part of tok; the split inside
  tok was not measured.
- Representatives are single items per class (Kodak 4-image
  aggregates); class conclusions are diagnostic, not corpus proof.
- Proxy numbers are a stated residual-entropy model, never codec
  bits. Tile-oracle proxy has 5-options-per-tile selection bias.
- Wall times unreliable under VM contention; sizes deterministic and
  verified exact. Binary built -O1 after first -O3 build; all
  replicated sizes matched published merge8 sizes.

## Files / reproduce

- `patch_diag.py` — instrumentation applied to copied `src/`
  (HP_DIAG meter, ans_stats ctx families, `--only-pixbit`).
- `diag.py` — only-host measured encodes (`corpus|rerun|kodak`),
  size + decode verification. Kodak per-item logs deleted;
  aggregates in `results.json` only.
- `proxy.py` — proxy oracle/context model; `proxy_raw.json`
  (Kodak rows stripped, aggregate in `results.json`).
- `quadrant.py` / `quadrant.json` — measured quadrant oracle.
- `analyze.py` → `results.json` — assembled numbers.
- Build: `gcc -O1 -march=native -o hp6diag src/holopress6.c
  -l:libzstd.so.1 -lm -lpthread`
