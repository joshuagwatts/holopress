# HoloPress leap gate 2 — pattern dictionary oracle coverage
Creator: Joshua Garrett Watts / Holowatts. 2026-12-31.
Oracle analysis only; no codec built, nothing installed.

Gate (research/leap-2026-12-31.md lane 3): build pattern
copy-with-correction only if oracle saving ≥5% of merge8 archive
bits on screenshot-1 / flat-art-1 / cathedral-nave-helix, with
correction + copy-token cost counted.

## Verdict: FAIL on all three — do not build lane 3 as specified

| item | size | merge8 arch | fm4 arch | oracle saving | oracle % | gate ≥5% | needed fm4 parity / fm4−5% |
|---|---|---:|---:|---:|---:|:---:|---:|
| screenshot-1 | 1080×2280 | 273,743 | 242,698 | 2,940 B | **1.07%** | FAIL | 11.34% / 15.77% |
| flat-art-1 | 1350×1080 | 358,053 | 310,913 | 1,707 B | **0.48%** | FAIL | 13.17% / 17.51% |
| cathedral-nave-helix | 480×270 | 62,542 | 55,135 | 623 B | **1.00%** | FAIL | 11.84% / 16.25% |

Oracle result sizes would be 270,803 / 356,346 / 61,919 B — still
+11.6% / +14.6% / +12.3% behind fm4. The oracle is 5–10× short of
the gate and ~12–16× short of closing the fm4 hole. Even the most
generous sensitivity variant measured (below) reaches only 2.40%
(helix, with all 1D-LZ baseline credit removed — i.e. double-
counting repetition merge8 already buys).

Sources: screenshot-1 = corpus-drive/screenshot-1.jpg decoded
pixels; flat-art-1 = corpus-drive/flat-art-1.png; helix =
~/workspace/nye-shaders/cathedral-nave-helix-preview.png (the
cathedral-six item, per hpbench.py CATHEDRAL6). merge8/fm4 bytes
from REPORT merge8 round 2026-12-31l / work-merge8 RESULTS.md.

## Where the copyable bits are (and aren't)

Gross block-level saving before leaf-flag overhead, by copy type:

| item | exact | exact-dihedral | delta(+dih) | remap | near(+dih) | gross | net (after flags) |
|---|---:|---:|---:|---:|---:|---:|---:|
| screenshot-1 | 2,213 B | 186 B | 0 | 17 B | 906 B | 3,321 B | 2,940 B |
| flat-art-1 | 924 B | 880 B | 12 B | 4 B | 78 B | 1,898 B | 1,707 B |
| helix | 101 B | 34 B | 5 B | 8 B | 552 B | 700 B | 623 B |

- Fraction of merge8 bits sitting in DP-chosen copied blocks:
  screenshot 2.96% of bits in 2.99% of pixels; flat-art 1.43% of
  bits in 28.85% of pixels (copies are overwhelmingly cheap
  near-flat 32×32 repeats — 1,553 of 1,898 gross bytes — the
  expensive edge/detail pixels do not repeat); helix 3.87% of
  bits in 8.85% of pixels.
- By block size (gross B): screenshot 4²:679, 8²:1,165, 16²:1,250,
  32²:226 — glyph/icon-scale reuse is real but small: only 190 of
  9,792 aligned 16×16 tiles have a winning copy, holding 1.12% of
  merge8 bits. flat-art is 32²-dominated (flat repeats); helix is
  4²/8² near-copy of gradient structure.
- Expense concentration: top-10% pixels hold 84.6% of screenshot
  baseline bits, 49.0% flat-art, 36.2% helix. On screenshot/flat
  the expensive pixels are unique glyph/edge/detail — exactly the
  prior long-match/holes finding, now quantified for 2D copies
  including near-match + correction and transforms.
- Delta copy and palette-remap copy are negligible everywhere
  (≤17 B). Dihedral transforms matter only on flat-art exact
  (880 B, symmetry in the art) and screenshot near (248 B).
- Near-match is the main helix term (552 B of 700) and a minor
  screenshot term; exact-only oracle: screenshot 0.79%,
  flat-art 0.46%, helix 0.24%. No-near oracle: 0.79 / 0.46 / 0.26%.

## Sensitivity (oracle % under variant assumptions)

| variant | screenshot | flat-art | helix |
|---|---:|---:|---:|
| main | 1.07 | 0.48 | 1.00 |
| leaf flag 0 bit (was 0.5) | 1.22 | 0.54 | 1.13 |
| leaf flag 2 bits | 0.70 | 0.35 | 0.68 |
| token +12 bits/copy | 0.69 | 0.25 | 0.53 |
| correction unscaled (not ×s) | 1.02 | 0.47 | 0.49 |
| no 1D-LZ baseline credit (double-counts) | 1.37 | 0.64 | 2.40 |
| exact copies only | 0.79 | 0.46 | 0.24 |
| no near-match | 0.79 | 0.46 | 0.26 |
| target grid offset (2,2) — glyph phase check | 0.94 | — | — |

No variant approaches 5%. A real implementation would land below
the main number (real token/flag/host costs, encoder search
limits), plausibly ~0.3–0.8% on these items.

## Method and every assumption

Script: oracle.py (numpy/PIL, memory-light, one image at a time);
raw numbers: results.json.

1. **Expense proxy.** Per-pixel e_i = Σ_channels −log2 P(MED
   residual | gradient-magnitude context, 11 buckets) in YCoCg-R,
   distribution oracle-trained on the image itself (add-0.5
   smoothing). Proxy bpp: screenshot 1.080, flat-art 2.278,
   helix 7.249 vs merge8 archive 0.889 / 1.965 / 3.861 bpp.
2. **Baseline repetition credited first.** Greedy exact 1D LZ over
   the raster pixel sequence (min 4 px, any earlier offset,
   nearest-predecessor 4-gram candidate, token 16+eg(len) proxy
   bits); matched pixels' expense capped at token/length.
   Coverage: screenshot 10.3% of pixels, flat-art 35.3%, helix
   47.6%. Without this, the oracle would re-sell repetition
   merge8's existing match machinery already buys (see no-LZ
   sensitivity: it inflates helix to 2.40%, others little).
   Caveat both ways: if merge8 realizes less than this LZ credit
   on some span, oracle saving there is understated; merge8 also
   has palette/value-set/mixing the proxy lacks, absorbed by (3).
3. **Scaling to merge8.** s = merge8_archive_bits / Σe_i(capped)
   = 0.927 / 0.896 / 0.639. Baseline bits b_i = s·e_i sum exactly
   to merge8 archive size. Copy saving per block =
   Σb_i − token − s·correction. Assumes merge8's advantage over
   the proxy is spread uniformly over pixels — optimistic for
   copy where merge8's real models already handle repeated
   structure better than MED+context. Token bits are unscaled
   (real); correction scaled by s (coded by same engine;
   unscaled sensitivity above).
4. **Copy search.** Square blocks 4/8/16/32, quadtree DP over an
   aligned target grid (min of literal / copy / split per node);
   source at any offset, raster-causal (last source pixel decoded
   before first target pixel). Rolling-hash (uint64, position-
   normalized block sums) candidate groups; per group the first
   occurrences + nearest raster predecessors + last occurrences
   (≤12 candidates, cheapest-token evaluated — near-optimal token,
   a small understatement). Copy types:
   - exact/delta: h+v diff-hash equality (delta = constant
     per-channel offset, priced min(3+2·bitlen|d|,12)/channel;
     d=0 priced as exact), all 8 dihedral transforms;
   - palette remap: zero-diff edge-mask hash + pixel-verified
     consistent color mapping, k ≤ min(32, bs²/4) colors, table
     priced optimistically at 4+10k bits, 4 transforms;
   - near: quantized-hash candidates (RGB>>3 all sizes, RGB>>4
     identity, quantized-diff hash bs≥8; dihedral near bs≥16 all
     8, bs=8 flips/rot180, bs=4 identity), top-2 cheapest-token
     candidates evaluated, correction = min(dense Laplace cost,
     sparse mask-entropy + values + 2 bit/diff-px) in YCoCg-R,
     with optional median-delta removal (delta priced). Laplace
     scales fitted per channel from MED residuals.
   Hash equality trusted for exact/delta (2^-64 collision);
   remap/near verified on pixels. Targets with baseline ≤26 bits
   (near: ≤40) not evaluated — a token cannot pay there.
5. **Token/flag pricing (optimistic).** Token = 5 + eg(dx) +
   eg(dy) bits (exp-Golomb-ish; typical 17–30 bits). Leaf
   copy/literal flag 0.5 bit per quadtree leaf. No other host
   interaction cost. Real pricing would be worse (see token+12 /
   flag-2 sensitivities).
6. **Upper-bound vs understatement.** Oracle aspects: whole-image
   distributions, exhaustive hash-group pool, optimistic pricing,
   scaled correction, no encoder limits. Understatement aspects:
   aligned square targets only (no rectangles/arbitrary shapes —
   quadtree composition mostly covers rectangles at extra token
   cost; grid-phase checked by the (2,2)-offset run), no affine
   color gain, near candidates hash-limited, token not provably
   minimal, LZ-credit caveat in (2). The gap to the 5% gate is
   5–10×; none of the understatement items plausibly closes it —
   each would need to multiply the measured saving several-fold
   on its own, and the sensitivity table bounds the pricing ones.

## Implication for the leap plan

Lane 3 (pattern dictionary) fails its kill gate on all three hole
items: the fm4 gap on screenshot/flat-art/helix is not unexploited
2D repetition — merge8 + predictor already capture nearly all of
it, and the remaining expensive pixels are unique. This is
consistent with fm4's cathedral ablation (2D match only +1.8%
when removed) and with the prior long-match/holes kills. The
holes must come from probability modeling of unique pixels
(lane 2 context mixing / lane 1 learned), not copy machinery.
A cheap exact-IBC token inside an existing DP might still be
worth ~0.5–1% on screenshot-class content if it falls out of
other work, but it is not a leap lane and should not be built
for the fm4 holes.

## Reproduce

```sh
cd ~/workspace/holopress/work-leap-pattern
python3 oracle.py cathedral-nave-helix flat-art-1 screenshot-1
python3 oracle.py screenshot-1@2,2   # grid-phase sensitivity
```
(results.json accumulates per item; runtimes here were inflated
by parallel agents sharing the box.)
