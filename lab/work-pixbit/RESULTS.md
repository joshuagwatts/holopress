# HoloPress pixbit — pixel-bit context mode (work-pixbit, hdr[3]=25, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; tournament
candidate only, no mainline install, no site, no github. Base =
merge7 candidate (`../work-merge7/holopress6.c` + `*.inc.c` copied
verbatim; REPORT 2026-12-31k / work-merge7 RESULTS). New file
`pixbit.inc.c` (md5 f40baaa0…, = `pb_tables.h` + `pixbit_body.inc.c`)
plus `patch_pixbit.py` (asserted anchors, atomic write: include after
escmix, tournament after escmix, decode dispatch hdr25). Patched
`holopress6.c` md5 10f2d2f0…. Ideas only, clean-room integer; no
fm4/PAQ/libjxl/GPL/AGPL/Grok code read, copied, or run. Every size
below is a real run; SHA-256 exact RGBA PASS incl. hidden RGB under
alpha=0 (alpha-photo item), decode under hostile env (bench HOSTILE
incl. HP_PIXBIT=0/CFG=0/MASK=0/FORCE=1). CPU = per-child user+sys
rusage; the VM was heavily contended by parallel lanes all session,
so CPU is an upper-bound ratio indicator, wall worse. Corpus
`../work-cjxl2/corpus/*.rgba`.

Build: `gcc -O3 -march=native -o hp holopress6.c -l:libzstd.so.1 -lm -lpthread`
Reproduce patch: copy merge7 `holopress6.c` + `*.inc.c` + this
lane's `pixbit.inc.c`, run `python3 patch_pixbit.py holopress6.c`,
build as above.

## Env (exact)

- `HP_MERGE7=1 HP_PIXBIT=1 HP_TIER=fast|archive` — pixbit candidate
  appended after escmix; min-selection vs merge7 winner =>
  **never-worse vs merge7 by construction** (ties below are
  byte-identical merge7 winners). Without HP_PIXBIT the lane is
  inert (no code path taken; merge7 sizes reproduce exactly in the
  bench rows where pixbit lost).
- Gate: trial only if merge7 winner ≤4bpp (fast) / ≤6bpp (archive);
  `HP_PIXBIT_FORCE=1` bypasses, `HP_PIXBIT_CFG=<cfg>` single trial,
  `HP_PIXBIT_MASK=<mask>` model mask (transmitted), `HP_PIXBIT_ONLY=1`
  isolation (candidate wins regardless of size; debug only).
- Edit tier excluded. Trials: fast cfg {51,49}, archive
  {51,49,50,48,249}. cfg byte = litres | mode<<1 | mtfcode<<3 |
  maxposcode<<5 | mtffixed<<7 (51 = residual-lit, G/R-G/B-G,
  MTF256, maxpos31, exp index; 49 = residual raw-RGB; 50/48 = raw-bit
  literal mode1/mode0; 249 = residual raw, MTF512, maxpos127,
  fixed-bit index).

## Design

Per pixel: (1) candidate-copy bits — W, match-continuation (previous
hit's offset), N, successor-of-(W,N), NW, NE, WW, NN, successor-of-W,
successor-of-N, successor-of-(W,NW), successor-of-(N,NE),
successor-of-(W,N,NW,NE); successor maps are direct-mapped exact-key
caches (key = neighbor color(s) of a past pixel, value = most recent
pixel with those neighbors — long-range exact-structure candidates);
duplicates skipped. (2) MTF palette hit bit + exp/fixed index
(position capped by cfg; farther hits coded literal). (3) Literal
per channel A,G,R,B (constant channels in payload header): residual
bits (nonzero/sign/exp-unary/mantissa vs MED; space raw / G,R-G,B-G /
YCoCg) or raw value bits MSB→LSB (raw / xor-G / sub-G). Every bit:
one logistic mixer, 22 adaptive models (value-tree node, neighbor
bits, 8 exact neighbor-color hashes, equality/gradient state,
prev-channel, run state, 4 successor-candidate bits,
neighbor-residual buckets, above/vertical/left run contexts),
weights per stage, APM per stage, 14-bit probabilities into the
existing binary range coder. Integer-only encode/decode (fixed-point
stretch/squash tables generated offline). Payload
`[cfg][mask24][constmask][const int16s][stream]`, hdr[8]=1 guard.

## Bench (results.jsonl, 18/18 PASS; pixbit candidate size = best cfg)

| item | tier | pixbit cand | final | merge7 | fm4 | verdict |
|---|---|---:|---:|---:|---:|---|
| flat-art-1 | fast | 370,238 | 363,130 hdr16 | 363,130 | 310,913 | lose +2.0% vs m7 |
| flat-art-1 | archive | 370,238 | 359,522 hdr10 | 359,522 | 310,913 | lose +3.0% |
| screenshot-1 | fast | 280,473 | 279,516 hdr23 | 279,516 | 242,698 | lose +0.34% |
| screenshot-1 | archive | 279,848 | 274,093 hdr23 | 274,093 | 242,698 | lose +2.1% |
| helix | fast | 70,142 | 63,255 hdr23 | 63,255 | 55,135 | lose +10.9% |
| helix | archive | 70,142 | 62,542 hdr21 | 62,542 | 55,135 | lose +12.2% |
| gradient | fast/archive | 11,134 | 511 hdr0 | 511 | 460* | lose 22× |
| flat-shapes | fast | 337 | 325 hdr13 | 325 | — | lose +3.7% |
| flat-shapes | archive | 336 | 324 hdr13 | 324 | — | lose +3.7% |
| flat-logo-3 | fast | **23,417 hdr25** | **23,417** | 26,132 | — | **win −10.4%** |
| flat-logo-3 | archive | **23,417 hdr25** | **23,417** | 25,756 | — | **win −9.1%** |
| photo-ish | fast/archive | 145,771 | 117,033/116,642 hdr22 | same | — | lose +25% |
| mirror | fast/archive | 64,814† | 54,807 hdr19 | 54,807 | — | lose +18% |
| alpha-photo | fast/archive | 228,606 | 155,675/155,659 hdr18 | same | — | lose +47% |

*gradient fm4 implied by merge7 RESULTS (+11.09%, 51B over fm4).
†mirror archive cfg249; fast best 67,100.
Aggregate 9 items: fast 1,057,669 (merge7 1,060,384, −2,715 all
flat-logo-3), archive 1,047,517 (merge7 1,049,856, −2,339).
Never-worse holds everywhere; the three fm4 holes do **not** close:
archive flat-art-1 still +15.63% vs fm4, helix +13.43%,
screenshot-1 +12.94% (merge7 winner unchanged).

## CPU (contended; ratios indicative)

Encode: pixbit trials add roughly 2 cfg (fast) / 5 cfg (archive)
full-image mixer passes — screenshot-1 fast enc_cpu 37.8 vs merge7
22.4 published, archive 86.5 vs 44.4; flat-art-1 fast 18.6 vs 8.5,
archive 48.8 vs 20.9; flat-logo-3 fast 10.7 vs 8.8. (Gate fix after
bench — dropping the small-image always-trial — skips the losing
photo-ish-fast/alpha-photo trials; sizes unchanged, CPU lower than
benched there.) Decode per-bit cost is the real price: hdr25
flat-logo-3 dec_cpu 1.22 fast / 1.07 archive for 1.17MP (~1.57M
mixer bits × 22 models ≈ 0.7µs/bit contended) vs merge7 decode
~0.05 — roughly 20× merge7 decode on the one winning class.
Losing items decode at merge7 speed (winner unchanged).

## Compat / robustness

18/18 bench SHA-256 PASS hostile-env decode. flat-logo-3 hdr25 file
(23,417B) re-encoded after gate fix: hostile-env decode SHA-256
exact; truncation half/20B rc=1, mid bit-flip rc=1, no crash.
hdr25 in merge7 decoder (`../work-merge7/hp6merge7`): rc=0 no crash
(hdr[8]=1 guard; pixels not guaranteed — ship decoder with encoder).
Exp-unary loops capped (residual e≤9, MTF e≤9), MTF position
validated, cfg/mode/mask validated, all loops bounded by w·h.

## Honest keep/kill

**Kill as an fm4-hole closer; keep only as a gated candidate if
flat-logo-class wins are wanted.** The candidate-copy + successor +
MTF + literal-bit mixer is real and never-worse, and it wins
flat-logo-3 (256 unique colors, 98.6% top-10) by ~10% both tiers —
but it loses flat-art-1 (+3.0% archive vs merge7, +19% vs fm4),
screenshot-1 (+2.1%, +15% vs fm4) and helix (+12%, +27% vs fm4),
and is 22× off on gradient (per-pixel token/literal bits cannot
match a match/plane mode on smooth ramps) and far off on
photo/alpha. Stage-cost breakdown (screenshot): W-copy bit alone
~31.5KB, candidate miss bits ~44KB, MTF hit+index ~72KB, literal
~133KB — token overhead + literal residual entropy, not the entropy
layer, is the binding cost, same conclusion as escmix/longmatch.
Two prototype leaks were caught and removed before integration
(MTF position passed as context; run-length context that encoded
cur==W) — early estimates (screenshot ~190–254k, flat-art ~298k)
were leakage and are **not** claimed. Run-length-token and
predictor variants (GAP/Paeth/gradient) were measured worse than
MED/per-pixel W bits. Next lever if revived: static-palette index
bit-coding for ≤~4k-color images (screenshot 396 colors, helix
1,154) and match-length tokens; do not spend more on mixer tuning.

## Reproduce

```sh
cd ~/workspace/holopress/work-pixbit
gcc -O3 -march=native -o hp holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 bench.py "pixbit-fast" "flat-art-1,cathedral-nave-helix,screenshot-1,gradient,flat-shapes,photo-ish,flat-logo-3,cathedral-nave-mirror,alpha-photo" 3 results.jsonl
python3 bench.py "pixbit-archive" "flat-art-1,cathedral-nave-helix,screenshot-1,gradient,flat-shapes,photo-ish,flat-logo-3,cathedral-nave-mirror,alpha-photo" 3 results.jsonl
```
Data: `results.jsonl` (18 rows), `smoke.jsonl`. Prototypes
`proto*.c` are estimate-only history (proto5+ honest; proto3/4
leaky, see above).
