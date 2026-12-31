# HoloPress holes lane — delta/mirror/shear rect-copy patches (work-holes, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate
only, no mainline install, no site/github push. Base = merge7
candidate (`base.c` = work-merge7 `holopress6.c`, md5
6104488f…, REPORT 2026-12-31k). Candidate = asserted
`patch_holes.py` (base.c → holopress6.c) + new `holes.inc.c`;
`./regen.sh` regenerates + builds `hp`. Clean-room integer;
no fm4/PAQ/libjxl/GPL/Grok code. Every size is a real run,
SHA-256 exact RGBA PASS incl. hidden RGB under alpha=0, decode
under hostile env (HP_HOLES=0, merge lanes off, edit tier, bogus
holes knobs). Encode CPU = per-child user+sys rusage; wall was
heavily contended by parallel lanes, not reported.

Build: `gcc -O3 -march=native -o hp holopress6.c -l:libzstd.so.1 -lm -lpthread` (or `./regen.sh`).
Enable: `HP_MERGE7=1 HP_HOLES=1 HP_TIER=fast|archive`.
Without HP_HOLES, encode byte-identical to merge7 (compat below).
Isolation: `--only-holes` (flat2 var125 host alone, hdr26).

## Diagnosis (measured, diag.py/diag2.py/diag3.py + host logs)

fm4 archive: flat-art-1 310,913 / helix 55,135 / screenshot-1
242,698. Merge7 archive: 359,522 (+15.63%) / 62,542 (+13.43%) /
274,093 (+12.94%).

| item | size | uniq | eq L/U | neighbor-tok frac L/U/UL/UR/other | block dup 8×8/16×16 | winner host |
|---|---|---:|---|---|---|---|
| flat-art-1 | 1350×1080 | 69,833 | .685/.666 | .685/.096/.010/.020/.189 | .347/.326 | Mode J hdr10 archive, tilegate hdr16 fast |
| cathedral-nave-helix | 480×270 | 1,154 | .400/.338 | .402/.084/.054/.029/.432 | .064/.033 | mixg hdr21 archive, lm hdr23 fast |
| screenshot-1 | 1080×2280 | 396 (99.97% gray) | .865/.836 | .866/.030/.001/.002/.102 | .762/.651 | flat2-lm hdr23 |

- flat-art-1: smooth illustration, palette H 9.09 b/px, gradient
  residual H 3.55 b/px indep / 2.92 cond on |grad| bucket
  (R/G/B cond .976/.928/1.012). flat2 host is hopeless here:
  fast 465,377, tokens neigh 1,049,657 / mtf 12,404 / ires
  92,868 / lit 180,828 (palette cap 4096 of 69,833 colors).
  52% of px in horizontal runs ≥8, 53% in vertical-match runs
  ≥8 — already cheap via neighbor contexts.
- helix: palette 1,154, H 7.64 b/px; diagonal offset (dy1,dx+1)
  equality .366 > vertical .338 > (1,−1) .298 — the twist shifts
  +1 px/row. flat2-lm fast 68,836 (neigh 45,473 / mtf 5,648 /
  ires 36,591 / lz 3,952) vs mixg 63,321: palette-index residual
  coding is the flat2 weakness, not match coverage.
- screenshot-1: rows distinct 1,598/2,280 (max dup 307), 85% px
  in h-runs ≥8, 80% in vm-runs ≥8, aligned 16px h-segments 81%
  dup. flat2-lm fast tokens: neigh 1,888,617 / mtf 43,835 /
  ires 194,799 / lz 2,124 / run 104. Existing var124 rect
  patches fast: 47 patches covering 7.4% px, size 279,676 —
  worse than var121 279,514 (pre-masked greedy rects, dy≥hh,
  expensive-score ≥256, 12 B/patch blob).
- Key measured trap: aligned-block duplication is mostly cheap
  background. First holes build scored cheap covered px at
  weight 1: screenshot 1,084 patches covering 43% px but only
  8,786 expensive px (≠L and ≠U), patch blob+mask 25,375 B,
  total 293,713. Scoring must count expensive px only.

## What was built (hdr[3]=26, hdr[8]=1)

One mechanism: structural rect-copy patches with mismatch
"holes" in the flat2 DP host (new var125 = base101 NN palette +
LZ/VM/MTF like var121), distinct from Mode-J long-match and
pixel-bit lanes.

- Candidates seeded by delta-invariant 4px hash (constant
  per-channel delta, so gradient-shifted repeats match),
  optionally mirrored (source rows fully above dest) or sheared
  (source x shifts ±1/row, helix twist). Width trials
  {max,¾,½,64,32,16} ≥8, height extension while row net score
  >0, hh≤128, exact fraction ≥45%.
- Score = Σ expensive weight (8, or 12 if not in palette; cheap
  px weight 0) over exact-after-transform px − 4·mismatch px
  − area (mask-bit cost) − thresh 128. Greedy disjoint rects,
  ≤8,192 patches. Env knobs HP_HOLES_THRESH/PEN/AREA_PEN/CHAIN/
  MIRROR/DELTA/SHEAR/EXACT/HHCAP/MAXNP/HIT/FORCE (encoder-only).
- Covered exact px are masked out of the DP (existing mask/
  maskrun plumbing); mismatch holes inside a rect stay unmasked
  and are coded by host tokens. Payload
  `[flag][u32 blob_len][blob][flat2 payload]`, flag 0/1/2 =
  none/raw/zstd. Blob: u16 np, u8 ver (2 = 20 B records
  {x,y,rw,hh,dx,dy,delta[4],shear,mirror} + covered-mask bitmap
  per patch; 3 = exact rects only, HP_HOLES_EXACT=1), zstd-19.
- Decoder fills each covered px in raster order from its source
  (source index < dest index, validated; mirror source rows
  above dest), idx = palette lookup of filled color, MTF
  per-pixel — host contexts/MTF see original neighbor idx.
  (Filling the whole rect at top-left is wrong: source px can
  be future token px; caught by helix decode FAIL, fixed.)
- Tournament: after escmix, min-selection ⇒ never-worse vs
  merge7 by construction. Gate: flat2 host known ⇒ trial only
  if host ≤ cur_best×1.12 (measured gain over flat2 host ≤~1%);
  host unknown ⇒ hit≥0.40 and n≤1M. Edit tier excluded.
  flat-art-1/flat-ui-12/helix gate-skip in tournament (host
  >12% behind); their var125 sizes below are isolation runs.

## Results (exact bytes; merge7 = published, spot-verified)

Fast (results-fast.jsonl, 11/11 PASS hostile decode):

| item | holes | merge7 | diff | hdr |
|---|---:|---:|---:|---|
| screenshot-1 | **278,644** | 279,516 | **−872 (−0.31%)** | 26 |
| flat-art-1 | 363,130 | 363,130 | 0 (gate skip) | 16 |
| cathedral-nave-helix | 63,255 | 63,255 | 0 (gate skip) | 23 |
| flat-ui-12 | 90,957 | 90,957 | 0 | 23 |
| flat-logo-3 | 26,132 | 26,132 | 0 (holes cand 26,190 rejected) | 22 |
| flat-logo-10 | 72,425 | 72,425 | 0 (cand 72,638 rejected) | 22 |
| flat-art-13 | 41,267 | 41,267 | 0 | 23 |
| gradient | 511 | 511 | 0 | 0 |
| alpha-photo | 155,675 | 155,675 | 0 | 18 |
| photo-ish | 117,033 | 117,033 | 0 | 22 |
| cathedral-nave-mirror | 54,807 | 54,807 | 0 | 19 |

Fast total 1,263,836 vs merge7 1,264,708 (−872, W/T/L 1/10/0),
enc_cpu 219.9 total (screenshot 28.6 vs merge7-fast 22.3
measured same session; logo trials add ~1–3 cpu-s each).

Archive (results-archive.jsonl, 11/11 PASS hostile decode):

| item | holes | merge7 | diff | hdr |
|---|---:|---:|---:|---|
| screenshot-1 | **273,743** | 274,093 | **−350 (−0.13%)** | 26 |
| flat-logo-10 | **71,305** | 71,613 | **−308 (−0.43%)** | 26 |
| flat-art-1 | 359,522 | 359,522 | 0 (gate skip) | 10 |
| cathedral-nave-helix | 62,542 | 62,542 | 0 (gate skip) | 21 |
| flat-ui-12 | 87,777 | 87,777 | 0 | 23 |
| flat-logo-3 | 25,756 | 25,756 | 0 (cand 25,948 rejected) | 22 |
| flat-art-13 | 40,920 | 40,920 | 0 | 21 |
| gradient | 511 | 511 | 0 | 0 |
| alpha-photo | 155,659 | 155,659 | 0 | 18 |
| photo-ish | 116,642 | 116,642 | 0 | 22 |
| cathedral-nave-mirror | 54,807 | 54,807 | 0 | 19 |

Archive total 1,249,184 vs merge7 1,249,842 (−658, W/T/L
2/9/0), enc_cpu 480.0 total. Note flat-logo-10 archive win is
1 patch covering 148 px (69 expensive): the win is mostly the
mask perturbing the DP parse, not patch coverage — treat as
fragile. Screenshot archive patches: 44, covered 5,269 px,
expensive-covered 3,783.

Isolation (`--only-holes`, var125 host alone): screenshot fast
278,645 / archive 273,743 (44 patches, covered 5,260 px,
expensive-covered 3,779); helix fast 69,149 / archive 68,006
(55 patches, covered 9,320, exp 5,579) vs flat2-lm fast 68,836
— patches do not even beat the flat2 host on helix at
thresh128 (thresh256: fast 68,787 / archive 67,826, still
≫ mixg 62,542 archive); flat-logo-3 fast 26,189; flat-ui-12
fast 122,030; flat-art-13 fast 48,923. Exact-rects variant
(ver3) measured worse on helix (fast 69,429 @thresh96-old-score
/ 69,009 @256) — mismatch holes are load-bearing.
Ablations (helix fast): thresh64 69,195 / 128 69,149 / 192
68,807 / 256 68,787; area_pen0 68,937; pen1 68,901.
Screenshot fast: thresh128 278,645 / 192 280,123 / 256
279,449 — DP-iteration chaos, non-monotonic; thresh128 chosen
on screenshot archive+fast, helix tournament outcome unchanged
(gate skip / mixg win either way).

## Honest gap status

Screenshot hole narrows slightly: archive 273,743 vs fm4
242,698 = +12.79% (was +12.94%); fast 278,644 = +14.81% (was
+15.17%). Flat-art-1 (+15.63% archive) and helix (+13.43%)
unchanged — rect-copy in a flat2 host cannot reach their
winners (Mode J / mixg), and expensive px in all three are
mostly unique edge/glyph px: screenshot patches cover only
3,779 expensive px of ~250k non-neighbor px. Structural copy
is not the binding constraint; token/literal coding cost in
the host is (consistent with longmatch/esc-mix findings).
5–10% over public best: still not achieved on these fronts.

## Compat / robustness

compat_holes.py **17/17 PASS** (compat.log): plain, HP_MERGE7-only
and HP_HOLES=0 byte-identical to merge7 ref binary on gradient/
helix fast; hdr26 hostile-env decode exact; deterministic
re-encode; truncation half/20B/9B rc=1; bit-flips at 4 offsets
rc=1 no crash; merge7 decoder on hdr26 rc=0 no crash (hdr[8]=1
guard — ship decoder with encoder). ASan/UBSan
(-fno-sanitize-recover=all, detect_leaks=0) helix only-holes
encode 69,149 + decode exact, zero sanitizer reports (asan.log).

## Keep/kill

**Keep as candidate lane, small.** Real tournament wins on
screenshot-1 both tiers (−872 fast / −350 archive, hdr26) and
flat-logo-10 archive (−308), never-worse on 22/22 bench rows,
gate keeps CPU spend to flat2-host-class items. It does not
close the fm4 holes (flat-art/helix untouched, screenshot
+12.79% archive vs fm4) and should not be sold as doing so;
merge only if the extra flat2-DP trial CPU on logo/screenshot
class is acceptable. Ship decoder with encoder (hdr26 new;
merge7 decoder no-crash per compat, pixels not guaranteed).

## Reproduce

```sh
cd ~/workspace/holopress/work-holes
./regen.sh
python3 bench_holes.py "holes-fast" "flat-art-1,cathedral-nave-helix,screenshot-1,flat-ui-12,flat-logo-3,flat-logo-10,flat-art-13,gradient,alpha-photo,photo-ish,cathedral-nave-mirror" 4 results-fast.jsonl
python3 bench_holes.py "holes-archive" "flat-art-1,cathedral-nave-helix,screenshot-1,flat-ui-12,flat-logo-3,flat-logo-10,flat-art-13,gradient,alpha-photo,photo-ish,cathedral-nave-mirror" 4 results-archive.jsonl
python3 compat_holes.py
python3 diag.py; python3 diag2.py; python3 diag3.py
```
Data: `results-fast.jsonl`, `results-archive.jsonl` (11 rows
each), `bench-fast.log`, `bench-archive.log`. Corpus:
`../work-cjxl2/corpus/*.rgba` + `../work-flat2/corpus.py`.
fm4 bytes from work-kodak RESULTS (310,913 / 55,135 / 242,698).
