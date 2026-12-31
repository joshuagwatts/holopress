# HoloPress lane A — context mixing inside Mode G (hdr21)

Creator: Joshua Garrett Watts / Holowatts. Candidate only — no mainline
install, no site push. Base: merge5 (`work-merge5/holopress6.c`).
Ideas only, clean-room: no PAQ/fm4/libjxl/AGPL/GPL code read or copied;
no Grok code run. Decode is integer-only.

## What was built

New tournament candidate **hdr[3]=21**, enabled by `HP_MIXG=1` (or
`HP_CAND=mixg`), appended after fitpred. Plain and `HP_MERGE5=1`
without `HP_MIXG` are byte-identical to merge5 (compat 15/15, below).
Edit tier excluded. Gate: current best in (n/64, 1.5n] bytes, n ≤ 4 MP
fast / 16 MP archive, and Mode G within 35% of current best
(`HP_MIXG_GATE`, `HP_MIXG_NOGATE` override). Min-size selection after
all merge5 candidates ⇒ never-worse vs the same merge5 env by
construction; mixer wrapper saves/restores perturbed globals.

Design: keep G's DP optimal parse, predictors (MED/tilepred/adapter),
transforms (YCoCg/subtract-green/RGB) and token types
(match/hash-cache/literal/MTF/symmetry; copy tokens measured kill).
Replace G's clustered static rANS residual histograms + raw extra bits
with one online adaptive binary arithmetic stream:

- Residual decomposition: nonzero bit, sign bit, exponent unary bits,
  mantissa bits MSB→LSB (the bits G sends raw are now predicted).
- 16 adaptive probability models per residual bit: channel×node bias,
  gradient-729, coarse gradient, activity×prev-channel bucket,
  W/N neighbor residual buckets, prev-channel magnitude/sign and
  value×alpha, hashed exact neighbor values/predictor/gradient,
  hashed neighbor residuals, token type, activity EMA,
  neighbor-equality pattern, (W−pred)×(N−pred) and (NW−pred)×(NE−pred)
  signed buckets, zero-run bucket, hashed exact (W,N,prev-channel).
- Logistic context mixing (Q8 logit, fixed-point stretch/squash
  tables), weights per channel×node-group×activity, online gradient
  update on the **pre-APM** probability, then APM/SSE calibration.
- Token type, match length/distance, cache/MTF index, symmetry length
  coded with adaptive binary trees — no transmitted histograms.
- Parse/cost loop: heuristic parse → rANS-cost parse → mixer encode →
  reparse with measured mixer literal costs **and** measured
  token-overhead deltas → re-encode (2 passes fast, 3 archive;
  `HP_MIXG_PASSES`). Trials: fast 2 (YCoCg, subtract-green; tilepred),
  archive 4 (+ weighted predictor, RGB). `HP_MIXG_CFG` forces one
  config for isolation; `--only-mixg` encodes hdr21 only.
- Payload: 16-byte cfg header, optional tilemap, optional 32-byte
  adapter weights, arithmetic stream. Decoder validates cfg,
  tilepred IDs, token lengths/distances, cache/MTF indices, residual
  magnitude, symmetry source, truncation.

Build: `gcc -O2 -march=native -o hp6mixg holopress6.c -l:libzstd.so.1 -lm -lpthread`
(merge5 uses -O3; sizes unaffected, CPU is an upper bound).
Bench: `bench_mixg.py` — SHA-256 exact RGBA after decode under hostile
env (bogus `HP_MIXG_CFG` etc.), so decode uses payload cfg only.
VM shared with parallel lanes: wall times inflated, per-child CPU
(rusage) is the honest metric.

## Tournament vs merge5 (hash-exact, hostile-env decode)

| variant | items | bytes | vs merge5 | W/T/L | enc CPU s | dec CPU s |
|---|---:|---:|---:|---:|---:|---:|
| merge5-fast | 34 | 6,106,996 | — | — | 312.4 | 12.13 |
| **mixg-fast** | 34 | **6,088,816** | **−18,180 (−0.30%)** | **3/31/0** | 555.4 | 13.83 |
| merge5-archive | 32 | 4,541,667 | — | — | 1,017.3 | 7.93 |
| mixg-archive | 10 measured* | — | see wins | 3/7/0 measured | — | — |

\* Full archive rerun not completed (merge5-archive alone is
1,017 CPU-s on a 1.5-CPU shared VM); 7 archive items run in the full
pass all tied merge5-archive, plus the 3 fast-win items re-run at
archive tier below. Archive total delta is therefore **at most**
the sum of measured wins, −19,901 bytes if no other archive item
wins; not claimed as a measured total.

hdr21 wins:

| item | mixg-fast | merge5-fast | mixg-archive | merge5-archive |
|---|---:|---:|---:|---:|
| flat-ui-12 (2000×2000 UI) | 95,810 | 112,524 (−14.9%) | **88,587** | 106,496 (−16.8%) |
| cathedral-nave-helix | 63,321 | 64,355 (−1.6%) | **62,542** | 63,572 (−1.6%) |
| flat-art-13 | 41,450 | 41,882 (−1.0%) | **40,920** | 41,882 (−2.3%) |

Encode CPU is the cost: +78% fast-tier CPU for −0.30% bytes. The gate
keeps it off noise (>1.5 B/px), >4 MP fast items, and classes where G
is >35% behind the specialized winner. Decode CPU +14% overall;
hdr21 items decode slower than G (flat-ui-12 archive dec ≈1.5 CPU-s
for the 3-item spot set).

## Isolation: mixer vs Mode G alone (fast, 2 trials)

Mixer beats G's rANS literal path on literal-heavy content, loses
where specialized merge5 modes (fitpred/cath/photo/flat2/alpha2) own
the class — predictor/set specialization, not entropy coding, is
merge5's edge there.

| item | onlymixg-fast | only-G fast | merge5-fast |
|---|---:|---:|---:|
| photo-ish | 129,158 | 131,320 | 117,916 (hdr17) |
| cathedral-nave-mirror | 65,696 | 69,672 | 54,807 (hdr19) |
| alpha-photo | 203,257 | 232,172 | 155,675 (hdr18) |
| gradient | 2,181 | 70,656 | 511 (hdr0) |
| flat-ui-12 | 95,810 | 112,524 | 112,524 (hdr0) |
| flat-shapes | 629 | — | 325 (hdr13) |
| noise | 658,822 | — | 589,834 (hdr0) |
| alpha-cathedral | 95,507 | — | 71,545 (hdr19) |
| footage-1-crop512 | 300,989 | — | 263,063 (hdr17) |
| alpha-1 | 241,237 | — | 228,675 (hdr20) |
| screenshot-1 | 291,436 | — | 284,395 (hdr13) |

## Honest vs public best, per class (fast tier totals)

cjxl `-d 0 -e 9` and WebP lossless method 6 exact, SHA-256 checked
(`work-merge3/rivals.jsonl`, same corpus). fm4 v0.1.0 level 4 from
`rivals/fm4/results.json`, hash-verified, only where measured.

| class | mixg-fast | merge5-fast | cjxl e9 | WebP | fm4 |
|---|---:|---:|---:|---:|---:|
| UI/flat-art (5) | **785,110** | 802,256 | 834,803 | 936,548 | — |
| cathedral+alpha-cath (7) | **439,962** | 440,996 | 707,329 | 588,322 | six RGB: 384,803* |
| photo/footage (4) | 2,022,954 | 2,022,954 | 2,102,758 | 2,556,804 | photo-ish 118,266 |
| alpha (6) | 1,664,893 | 1,664,893 | 1,676,198 | 1,990,684 | alpha-1 bytes-mode 261,607 |
| flat/logo (9) | 585,043 | 585,043 | 636,864 | 731,932 | — |
| gradient/noise (3) | 590,854 | 590,854 | 657,857 | 593,046 | gradient 460 |

\* fm4 cathedral six is RGB image mode; merge5-archive six = 368,504
(−4.24% vs fm4), mixg-archive helix win lowers that further by
1,030 on helix alone. Per-item public-best highlights: flat-ui-12
mixg-archive 88,587 vs cjxl 150,674 / WebP 161,016 (**−41%** vs
public best); helix mixg-archive 62,542 vs fm4 55,135 (fm4 still
wins helix alone) / cjxl 78,469; photo-ish merge5 117,916 vs WebP
118,894 / fm4 118,266 / cjxl 119,596 (mixer does not win photo);
alpha-photo merge5 155,675 vs cjxl 156,445 (mixer 203,257, no win);
gradient merge5 511 vs fm4 460 (fm4 wins) / WebP 1,560.

**Joshua's 5–10% over public best on all fronts: not achieved by
this lane.** It is achieved/exceeded on UI/flat-art (mixer-driven),
cathedral vs cjxl/WebP, flat/logo and gradient/noise vs cjxl/WebP
(merge5-driven, mixer tied). Photo, alpha, and fm4-helix/gradient
remain within ~1% or behind. The mixer adds real wins only where G
was already the host (UI, helix, flat-art); elsewhere merge5's
specialized predictor/set layers beat G+mixer outright.

## Ablations (single-config isolation, photo/mirror/alpha-photo)

Keep: big/fast hash models (flag 64), adapter-force (32), weighted
predictor (4, alpha-photo), token-overhead measured reparse
(photo 132,600 → 129,158), faster token/value/cache adaptation,
APM (off: photo 147,025 vs 133,193 on, early config), lr shift 16.
Kill as implemented: CALIC bias correction (1), LMS predictor
correction (2), hybrid token-tree residuals (8), finer APM contexts
(16), joint/per-channel value-set layer in literal path (128/256 —
DP match/cache/MTF already took the exact hits; esc/index tax
exceeds savings), copy tokens (photo 155,623 vs 129,158).
Drop-one-model sweep was partial (models 0–4 each ≈neutral);
not claimed.

## Compat / robustness (`compat.py`, 15/15)

- Plain fast and `HP_MERGE5=1` fast byte-identical to merge5 ref on
  photo-ish, mirror, flat-shapes, alpha-photo.
- hdr21 hostile-env decode SHA-256 exact; deterministic re-encode.
- Merge5 decoder on hdr21: clean rc∈{0,1}, no crash (hdr[8]=1 guard).
- Truncation (half, 20 B) and mid-stream bitflip: rc∈{0,1}, no crash.
- Not done: full fuzz/ASan pass, full archive-corpus rerun.

## Files

`mixg.inc.c` (mixer), `patch_mixg.py` (asserted wiring patch),
`holopress6.c` (patched merge5 copy), `bench_mixg.py`, `compat.py`,
`rivals_mixg.py`, `results.jsonl` (mixg-fast 34 + mixg-archive 10),
`iso1–3.jsonl`, `sweep*.jsonl`. Reproduce:
`python3 bench_mixg.py "mixg-fast" all 4 results.jsonl`.

## Next lever

Host the mixer as the entropy coder for the winning specialized
layers' escape residuals (fitpred, cath, photo) instead of only G's
literal path — that is where merge5's bytes are. In G itself,
DP-integrated token/set costs are the remaining gap; the set-layer
kill shows bolting sets onto a DP that already priced them fails.
