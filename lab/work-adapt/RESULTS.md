# HoloPress per-image adapter archive tier (work-adapt, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = `work-cjxl2/holopress6.c`
(copied `base.c`); candidate = base + `patch_adapt.py` (asserts every hunk,
re-runnable from pristine base). Ideas only, clean-room; no PerLIC/FMT code.
Nothing outside `work-adapt/` edited; no mainline install, no site push.
Every size below is a real run, SHA-256 exact RGBA PASS (incl. hidden RGB),
decoded under hostile `HP_ADAPT2_*` env (header carries all decode params).
Times are child user+sys CPU on a contended VM — upper bounds.
Data: `results.jsonl` (90 rows; 7 early FAIL rows are the pre-fix decode bug
in §3, all rows after the fix PASS).

Build: `python3 patch_adapt.py && gcc -O3 -march=native -o hp6adapt holopress6.c -l:libzstd.so.1 -lm -lpthread`
Bench: `bench.py item,variant,ENV=..:ENV=..` (corpus from `work-cjxl2/corpus/`).

## What was built

Head-only per-image adapter inside Mode G literals (the LZ/cache/ANS mode),
generalizing the existing 28-param fitted predictor (pred 17):

- Heads = 4 channels × {27 | 125} sign-canonical gradient clusters
  (coarsened q1/q2/q3 of the existing 729 contexts) = 108 | 500 heads.
- 8 int8 params/head = **864 | 4,000 params**: offset + 7 taps on
  decoder-known features in sign-coded residual space —
  (d−b), (b−c), (c−a), (a−WW), (b−NN), previous-pixel coded residual
  (error feedback), previous-channel coded residual. Correction is
  integer: `off + ((Σ w·clip(feat) ± 32) >> 6)`, then a counted deadzone.
- Encoder fit: per-head ridge (float, encoder-only), quantized int8,
  optional 2nd iteration refitting on adapted-residual features.
  Encoder search over {27,125} × deadzone × sample-weighting × iter,
  trial-encoded, smallest wins (archive tier).
- Header: params zstd-coded into the G cache stream + 1 B deadzone +
  u32 length, **all counted in file size** (ser column below, 98–1,472 B);
  mode in previously-free blob flag bits 3–5. Integer deterministic decode.
- Context prob inits were *not* adapted: G already ships per-image
  clustered ANS histograms, so inits are redundant by construction.
  Leaf offsets are the offset param here (per cluster, not per leaf).

Two measured necessities (naive ridge loses):
1. **Deadzone 1 + entropy-weighted fit.** Plain MSE ridge destroys the
   exact-zero residual spike: flat-art-1 +25,838 B, mirror +2,325 B,
   alpha-photo +5,511 B vs G base. Weighting samples `4/(4+|y|)` (W1) or
   zero-upweight variant (W4), plus deadzone 1, flips every item to a win
   vs G base. W3 (zero-downweight) is best on photo only.
2. **125-cluster (4K) head never wins** vs 27-cluster (864) after counted
   bytes (ser 351–1,472 B vs 98–392 B), except screenshot by 415 B.
   Rank by size does not rescue it: adapter gain is ~0.2–1.9% of G size
   at every size tested; the 864-param head is the right scale here.

## Tournament (bytes, exact PASS; ranked by image size)

Adapter candidate = best adapter-G config measured (fast G config =
archive G config for >0.5 MP; archive rows exact where marked †).
Base archive / fm4 routing from REPORT + work-cjxl2/work-flat/work-img2/
rivals-fm4 (+16 B HPX1 framing where payload-only); alpha-photo fm4
measured here (`fm4_bar.py`, split RGB-img L5 + alpha-bytes L4).

| item | MP | G base | adapter-G (best cfg, ser) | Δ vs G | base archive | fm4 routing | verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| screenshot-1 | 2.462 | 298,446 | 297,820 (a125 d1 w1, 939) | −626 −0.21% | 294,028 | 242,714 | lose fm4 +22.7% |
| alpha-1 | 2.074 | 287,616 | 283,310 (a27 d1 w1, 336) | −4,306 −1.50% | 240,313 | 225,852 | lose fm4 +25.4% |
| flat-art-1 | 1.458 | 391,184 | 389,518 (a27 d1 w1, 257) | −1,666 −0.43% | 359,522 | 310,929 | lose fm4 +25.3% |
| photo-ish | 0.197 | 131,320 | †118,495 (a27 d1 w3 i2, 117) | −1,896 −1.58% vs arch | 120,391 | 118,282 | lose fm4 +213 +0.18% |
| alpha-photo | 0.197 | 232,172 | †212,802 (a27 d1 w1, 302) | −590 −0.28% vs arch | 213,392 | 164,343 | lose fm4 +29.5% |
| cathedral-mirror | 0.130 | 69,672 | 69,167 (a27 d1 w4, 176) | −505 −0.72% | 65,680 | 58,089 | lose fm4 +19.1% |
| cathedral-coffer | 0.130 | 78,689 | 78,098 (a27 d1 w4, 184) | −591 −0.75% | 75,659 | 69,857 | lose fm4 +11.8% |

† Archive-tier exact: base archive reproduced byte-exact (photo 120,391,
alpha-photo 213,392, `HP_CAND=none`; candidates did not win these in
work-cjxl2). Photo adapter-archive configs: a27d1w3 118,683,
a27d1w3i2 **118,495**, a125d1w1 119,223 — all beat base archive,
none beats fm4. Other items: adapter-G is not the archive winner mode
(D+/value-sets/palette/J/flat win alpha-1/flat/screenshot; G sweep wins
cathedral), so archive+adapter ≈ archive − (≤1.5% of G) cannot reach
fm4 either; gaps are 12–29%, adapter gain ≤1.9%.

Never-worse: tournament = min(base archive, adapter candidate, fm4
routing) per item — adapter never ships where it loses, by construction.
It loses everywhere vs fm4, so the tournament output is unchanged.

## Cost

- Encode: adapter fit+apply adds ~0.05–0.15 CPU-s per 0.13–0.2 MP G
  encode, ~0.3–1.3 CPU-s at 1.5–2.5 MP (alpha-1 G enc_cpu 2.69→3.95
  contended). Archive photo enc_cpu 24.5→27.3 (i1) / 30.7 (i2) because
  the fit runs inside every G sweep variant — production would fit only
  the winning variant (est. +0.1 CPU-s). Config search = 2–4 trial
  encodes if all configs are tried; W1/dead1/a27 is the safe default
  (wins or near-wins everywhere), W4/W3 are per-image extras.
- Decode: +30–110% on G decode (match runs now chain coded residuals
  for the error-feedback feature; alpha-1 dec_cpu 0.28→0.58 contended).
  Still ~10–100× faster than fm4 archive decode. Deterministic integer.

## Bugs found / integration notes

- First decode FAILed cathedral only: copy/sym branch fed the copy
  residual (not coded ch0 residual) as prev-channel feature, and match
  runs didn't chain prev-residual state. Fixed; photo had passed
  (few copy/match tokens) — cathedral is the regression test.
- Old decoders ignore blob bits 3–5 and would mis-decode adapter files
  silently. Shipping needs a hdr[3] bump (11 is free) + rejection path;
  not done here because the verdict is kill.
- Adapter inside D+/J (the alpha/flat winner modes) is untested; G-only
  adapter cannot help where G isn't the winner. That, plus a
  literal-subset-weighted fit (fit currently sees all pixels, literals
  are the hard subset), is the only plausible path to closing the
  remaining photo gap (+213 B) — not the 12–29% fm4 gaps elsewhere.

## Verdict: KILL for ship; keep as measured candidate code

Per Joshua's rule (ship only on exact total-bytes win vs base archive
**and** fm4 routing): **0/7 items win vs fm4** — closest is photo-ish
+213 B (+0.18%) after beating base archive by 1,896 B. Adapter is a
real, counted, exact 0.2–1.9% G improvement (864 params, ~100–390 B
serialized) and would be a keep if fm4 archive routing were not adopted;
with fm4 adopted it changes no tournament outcome. Do not install into
mainline. Revisit only if (a) fm4 is dropped, or (b) adapter moves into
the winning modes (D+/J) with literal-weighted fit and re-measures
against the same bars.
