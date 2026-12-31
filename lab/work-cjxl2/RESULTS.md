# HoloPress cjxl-borrows image round (work-cjxl2, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = merged candidate
`work-merge2-img/holopress6.c` (copied to `base.c`, built `hp6base`).
Candidate `holopress6.c` = base + `patch_cjxl.py` (asserts every hunk,
re-runnable from pristine base) + `cjxl.inc.c` (Mode J). Ideas only,
clean-room integer reimplementation; no libjxl code (libjxl is BSD-3,
ideas/spec properties reimplemented). Squeeze skipped. Audio/video
parked. Top-level/site/REPORT untouched; integrator owns those.
Every size below is a real run, SHA-256 exact RGBA PASS (incl. hidden
RGB under alpha=0), unless marked FAIL/gated. Times are child
user+sys CPU on a contended VM — upper bounds.

Build: `gcc -O3 -march=native -o hp6cjxl holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: tiers as merged base; new candidates `HP_CAND=cjxl,recomp`
(default on archive/fast, recomp only on edit), `HP_CJXL=<mask>`,
`HP_CJPAL=<mask>`, isolation `--only-cjxl` / `--only-cjpal`.
Bench: `run.py item,... variant,...` (raw corpus regenerated from
bench.py items), data `results2.jsonl` (+ early `results.jsonl`).

## What was built

**Mode J (hdr[3]=10)** — pixel-major interleaved channels (alpha
first), adaptive binary arithmetic, per-16x16-tile per-channel
predictor choice (MED/W/N/avg/grad/Paeth/NE/a2b + weighted), grad729
fine-quantizer contexts × MA properties. Mask bits:
1 weighted self-correcting predictor, 2 max_error property,
4 previous-channel property, 8 per-group scout-scored RCT subset
{YCoCg-R, subtract-green, identity, subtract-R, subtract-B} at
128x128 groups, 16 leaf offset/multiplier, 32 histogram clustering.
Env-only extras measured and defaulted off: MA tree
(`HP_CJXL_TREE=1`, leaf = context + leaf predictor), channel-major
(`HP_CJXL_CHMAJOR=1`, neutral), signed-error correction
(`HP_CJXL_CORR=1`, worse). All decode arithmetic integer; header
carries every decode parameter (verified: decoding under hostile
`HP_CJXL_*` env is bit-identical).

**Recomp candidate (hdr[3]=9)** — img3 delta palette extended:
mask 1 = per-group local palette re-compaction (rank remap to the
subset used in each group, shipped zstd blob, counted), mask 2 =
big palette (cap 4096→16384 entries, uniq gate 16384→131072).
Default tournament mask is now 2 (local killed, below).

**Search tiers (the cjxl insight applied)** — archive trial-encodes
Mode J in two configs (prev-value + prev-residual; measured
content-dependent) inside the full tournament; fast scout-gates J
(sampled residual-token entropy estimate, `HP_CJXL_SCOUT`); edit
skips J. RCT choice, cluster K, leaf offset/multiplier are all
scout-scored from sampled/full statistics instead of trial encodes.

## Tournament vs merged base (never-worse)

Archive (8 items): **never worse 8/8**, one win.

| item | base-archive | cand-archive | base-fast | cand-fast | base-edit | cand-edit |
|---|---:|---:|---:|---:|---:|---:|
| photo-ish | 120,391 | 120,391 | 124,722 | 124,722 | 124,722 | 124,722 |
| alpha-photo | 213,392 | 213,392 | 225,150 | 225,150 | 256,256 | 256,256 |
| cathedral-nave-mirror | 65,680 | 65,680 | 69,672 | 69,672 | 70,642 | 70,642 |
| flat-shapes | 423 | 423 | 423 | 423 | 423 | 423 |
| gradient | 511 | 511 | 511 | 511 | 511 | 511 |
| screenshot-1 | 294,028 | 294,028 | 294,028 | 294,028 | 294,028 | 294,028 |
| alpha-1 | 240,313 | 240,313 | 240,313 | 240,313 | 242,074 | 242,074 |
| flat-art-1 | 363,175 | **359,522** | 363,229 | 363,229 | 373,383 | 373,383 |

flat-art-1 archive win is Mode J prev-residual config (−3,653,
−1.0%). Archive encode CPU +0.2…+4.9 s/item (dual J trials;
screenshot 13.5→18.5, alpha-1 12.4→17.3). Fast scout gate skipped J
on 6/8 items (trialed photo-ish/alpha-photo, lost, kept base);
**no missed wins in this subset** — J's only fast-tier-relevant win
(flat-art-1) needs the prev-residual config that fast doesn't trial,
and screenshot J (294,272) loses to palette (294,028) by 244 B.
Scout estimate is conservative (alpha-1 est 536k vs J actual 247k;
screenshot 548k vs 294k; photo-ish 100k vs 126k) — it is a
skip-clear-losers gate, not a size predictor. Edit unchanged sizes,
+0.04…+0.2 CPU (recomp big-gate probe).

Honest read: Mode J standalone does **not** beat the merged winners
on photo/alpha/cathedral — it has no LZ/match/cache (G's domain,
cathedral J ~104k vs G 65,680) and D+/value-sets already cover
alpha-1 (242,074/240,313 vs J 247,055). The steals are real but
small inside a non-LZ arithmetic mode; the measured wins are
flat-art-1 archive and near-ties on screenshot. Integrating
max_error/prev properties into G's literal residuals is the
untested next step, not more standalone J tuning.

## Steal-by-steal (Mode J isolation, bytes, all PASS)

Sequential chain (tile predictors always on; jt0 = mask 0):

| item | jt0 | +wgt(1) | +maxerr(3) | +prev(7) | +rct(15) | +leaf(31) | +cluster-init(63) | prev-resid cfg |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| gradient | 1,596 | 1,596 | 1,533 | 1,583 | 1,062 | 1,073 | 1,091 | 1,078 |
| photo-ish | 125,733 | 125,733 | 126,864 | 126,869 | 126,869 | 126,424 | 125,836 | 125,843 |
| alpha-photo | 243,388 | 243,492 | 244,510 | 248,267 | 248,267 | 247,752 | 243,858 | **238,665** |
| cathedral-mirror | 106,212 | 106,194 | 105,542 | 106,000 | 103,228 | 103,250 | 104,624 | **95,600** |
| screenshot-1 | 297,075 | 297,087 | 293,444 | 293,464 | 293,464 | 293,484 | 294,272 | 294,238 |
| alpha-1 | 256,608 | 256,715 | 251,808 | 247,518 | 247,137 | 247,050 | 247,055 | 250,292 |

Leave-one-out from full (mask 63, cluster-init, prev-value):

| removed | gradient | photo | alpha-photo | cathedral | screenshot | alpha-1 |
|---|---:|---:|---:|---:|---:|---:|
| (full) | 1,091 | 125,836 | 243,858 | 104,624 | 294,272 | 247,055 |
| weighted | 1,091 | 125,836 | 243,727 | 104,798 | 294,293 | 246,823 |
| max_error | 1,192 | 125,136 | 242,306 | 103,806 | 297,756 | 248,659 |
| prev-channel | 1,074 | 125,550 | 242,672 | 103,263 | 293,717 | 251,008 |
| RCT | 1,555 | 125,836 | 243,858 | 107,315 | 294,272 | 247,405 |
| leaf off/mult | 1,092 | 126,229 | 244,143 | 104,674 | 294,278 | 246,968 |
| clustering | 1,073 | 126,424 | 247,752 | 103,250 | 293,484 | 247,050 |
| cluster shared (vs init) | 1,091 | 125,980 | 246,509 | 105,510 | 294,481 | 251,980 |

### Verdicts

1. **Weighted self-correcting predictor — KEEP as tile choice only;
   forced = KILL, correction = KILL.** Forced everywhere: gradient
   1,601→17,782, alpha-1 257,445→269,854, cathedral
   110,910→117,442 (averaging destroys exact MED residuals; signed
   correction made it worse again, e.g. screenshot 310,297 corr-off
   vs 331,631 corr-on). As one of 9 tile predictors it is chosen
   rarely and is ~neutral (±0.1%, leave-one-out above) at small
   decode cost (weighted computed only for tiles that chose it).
   It is not the photo lever in this context model — photo-ish
   forced-weighted did win (127,324→127,126, sub-set 5: 125,443)
   but tile choice already captures that (125,733).
2. **max_error property — KEEP.** Wins structured/alpha
   (screenshot −3,484, alpha-1 −1,604, gradient −101 in
   leave-one-out), loses on noisy photo/alpha-photo/cathedral
   (context dilution: 729×4×4 contexts/channel). errbn=8 worse
   everywhere tested.
3. **Previous-channel properties — KEEP, both forms.** Prev-value:
   alpha-1 −3,953 (leave-one-out), cathedral −255 sequential.
   Prev-residual config: cathedral 104,624→95,600, alpha-photo
   243,858→238,665, flat-art-1 tournament win; loses alpha-1
   (+3,237). Hence archive trials both configs. Prev-both (16
   buckets) worse (dilution).
4. **Delta/>256 palette + local re-compaction — big KEEP, local
   KILL.** Local rank remap lost everywhere at every group size
   (screenshot 294,028→317,774 at G=128, 303,611 at G=256 with
   per-group tree reset; cathedral 70,642→75,348; flat-logo-3
   35,569→43,256): shared adaptive index-tree probs + blob cost
   eat the smaller alphabet. It needs ANS/MA index contexts to
   pay, which this palette path doesn't have. Big palette opens
   gated items (alpha-cathedral 166,584 vs gated-out; flat-art-1
   522,370) and is tournament-safe; default recomp mask = 2.
5. **Per-group local RCT subset, scout-scored — KEEP.** Gradient
   −464, cathedral −2,691, alpha-1 −350 (leave-one-out), neutral
   elsewhere (scout hysteresis drops RCT when no group differs).
   Cathedral groups all chose non-SG transforms, matching the
   global xf=0 result (103,377) without paying it on alpha.
6. **Leaf offset/multiplier — KEEP (small).** Photo −393,
   alpha-photo −285, cathedral −50 (leave-one-out). First version
   was a bug-grade loss (alpha-1 401k): multiplier gain formula
   counted zero residuals as divisible savings. Fixed by choosing
   offset/multiplier from per-leaf residual histograms with exact
   cost evaluation incl. escape-flag entropy; tables shipped in
   blob and counted.
7. **Histogram clustering — KEEP as prob-init only; shared probs
   KILL.** Shared clustered probs lose to init-only on every item
   (alpha-1 251,980 vs 247,055; alpha-photo 246,509 vs 243,858).
   Init-only (clustered per-bit prob init, per-context adaptation
   after) wins photo/alpha-photo vs no clustering (−588/−3,894),
   loses cathedral/screenshot (+1,374/+788). K sweep scout-scored
   by cross-entropy (K=16/32/64/128, assign blob estimated).
8. **MA tree (env-only) — KILL, default off.** 512-leaf tree as
   context+predictor: alpha-1 405,497, screenshot 429,848,
   cathedral 122,337 vs product contexts 247,055/294,272/104,624;
   leaf-predictor off still bad (312,075/395,763/112,283); more
   leaves/lower penalty didn't fix it. 512 leaves are too coarse
   vs 46,656 product contexts under adaptive binary coding, and
   max_error/prev properties shift distribution when the leaf
   predictor changes residuals. G's existing MA tree remains the
   tree that works here (inside DP+ANS).

## Compat / robustness

- Base files decode in candidate (gradient/cathedral/alpha-photo
  fast-tier files, hash PASS). Existing modes byte-identical when
  new candidates don't win (tournament sizes equal base on 7/8
  archive rows).
- Mode J files (hdr[3]=10) and recomp-big files do **not** decode
  in the merged-base decoder (hash mismatch / reject) — ship
  decoder with encoder, same as flat/img3 candidates.
- Truncation/bit-flip spot checks on a Mode J file: no crashes
  (reject or hash mismatch). Decoder validates mask/adapt/xf/
  gshift/errbn/prevmode/sub/emode/Kc/blob lengths/tree node
  indices/leaf modes/mult codes/assign range. Full fuzz/hardening
  of the new paths is integrator scope (work-harden pattern).
- Decode is integer-only; no float in decode path (float only in
  encoder scout/tree/cluster scoring).

## Integrator notes / open

- Default tier behavior change is only: archive +2 J trial encodes,
  fast +scout (+J trial when scout passes), edit +recomp probe.
  `HP_CAND=vs,pal,flat` restores merged-base candidate set exactly.
- If archive encode CPU matters more than the flat-art-class win,
  gate dual-config J by scout too (scout currently fast-only) —
  measured cost above is the tradeoff table.
- Next lever if pursued: max_error + prev-residual properties
  inside G literal contexts (where LZ/DP/ANS already win), and
  palette index coding with MA contexts before retrying local
  re-compaction. Standalone J tuning has hit diminishing returns
  in these measurements.
