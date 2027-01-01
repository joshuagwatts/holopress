# HoloPress leap lane A — bitmix magnitude (work-bitmix2, hdr28)

Creator: Joshua Garrett Watts / Holowatts.
Status: archive-tier tournament **candidate only** in this lane.
No mainline install, no REPORT.md/site/git edits. Clean-room,
fixed-point integer decode; no fm4/PAQ/libjxl/GPL/AGPL/Grok code
read, copied, or run — ideas/philosophy only, reimplemented ours.
Exact alpha incl. hidden RGB; never-worse by min-selection.

Base: merge8 (`base.c`, md5 `fe2c1369…`) + work-bitmix hdr28
engine (`bitmix.orig.inc.c`, md5 `29f97e64…`).
Candidate: `bitmix.inc.c` (md5 `d1eaf47c…`, 66,879 B) =
`patch_bitmix2.py` + `patch_ext.py`, wired by `patch_bitmix.py`
into `holopress6.c` (md5 `8eca96b7…`) / `hp6bitmix`.
Regen: `./regen.sh`, verified byte-identical in a temp dir
(same md5s). Build: `gcc -O3 -march=native` (gcc 13.3.0),
`-l:libzstd.so.1 -lm -lpthread`; harness `bmh` from `harness.c`.

## Headline (archive tier, HP_MERGE8=1 HP_BITMIX=1)

| item | merge8 | bitmix (31n) | **bitmix2** | vs merge8 | fm4 | vs fm4 |
|---|---|---|---|---|---|---|
| flat-art-1 | 358,053 | 353,965 | **342,283** | −4.40% | 310,913 | +10.09% |
| screenshot-1 | 273,743 | 265,279 | **250,389** | −8.53% | 242,698 | +3.17% |
| cathedral-nave-helix | 62,542 | 60,304 | **58,805** | −5.98% | 55,135 | +6.66% |
| flat-shapes | 324 | 279 | **222** | −31.48% | — | — |
| cathedral-nave-mirror | 54,807 | 54,807 (tie) | **54,255** | −1.01% | — | — |

Full archive corpus (32 items, `full-archive.jsonl`, 32/32
SHA-256 exact RGBA, hostile-env decode): **4,437,374** vs merge8
4,503,439 = **−66,065 (−1.47%)**, **17W/15T/0L** vs merge8
per-item (merge8 rows from work-merge8 `results.jsonl`).
Cathedral six 361,062 vs merge8 367,474 (−1.74%; fm4 384,803,
−6.17%). Holes+controls bench (`holes.jsonl`, 18/18 PASS):
6W/3T/0L; controls photo-ish 116,642, gradient 511,
alpha-photo 155,659 ties (merge8 winner retained),
flat-logo-3 23,401 (−16). **No hole reaches fm4**; screenshot
is close (+3.17%), flat-art-1 remains the worst (+10.09%).
5–10% over public best is **not** claimed.

Full-corpus wins beyond holes: flat-ui-12 87,777→80,886,
flat-art-13 38,928→33,703, flat-logo-alpha-4 405,770→403,288,
flat-logo-alpha-2 12,578→11,021, mandala 68,438→67,202,
logo-11/5/7/8 −1,179/−1,234/−1,080/−471, coffer −887,
logo-10 −292, logo-3 −16. All other 15 items tie byte-size
with merge8 (gate skip or trial loss, min-selection).

## What actually moved magnitude

The binding constraint was **adaptation rates**, not model
count. The inherited trials fixed mixer weight lr shift 18,
table rate1, OLS shift 7, slots off for literal. Measured
single-knob deltas on the old literal trial (81,…):
mixer lr shift 18→17 flat-art −4,875 / screenshot −3,256;
→16 another −1,979/−1,054 (shift 15 flat, worse screenshot);
successor slots on flat-art −3,019; OLS shift 7→11
screenshot −6,474 (flat +179); table rate1→0 + cprof1
flat −707 / screenshot −841; table adaptation one shift
faster: helix idcode −504. Combos stack roughly additively.

Kept levers (all cfg-gated, old cfg bytes decode identically):
- **mixx** (cfg6 bit6): +8 mixer models (32→40: quantized/
  neighbor/residual-vector/grad729/activity-eq/column hashes).
  Helix idcode −248 alone, flat-art literal +639 alone but
  −793 on top of wsh1 combo; kept via combo trials.
- **olsx** (cfg6 bit5): +6 OLS taps (WWW, NNN, prev-channel
  residual, successor-dev, match-dev, W-residual). Screenshot
  −2,712 on combo, flat-art +305; kept in screenshot trial.
- **copyx** (cfg5 bit7): +6 copy candidates (succW2/3,
  succN1/2, WW, NN). Helix −126, mirror trial winner
  (54,255); literal flat/screenshot worse, trial-gated.
- **rich** (cfg6 bit7): 4-way activity weight contexts +
  richer APM2 ctx. Screenshot −697 alone, flat/helix worse;
  **not in final trial set** (combo trials beat it).
- **predsel** (cfg7 bit0): adaptive predictor selection
  (per-ch/act EMA over MED/W/N/NW/NE/succ/match). Alone
  flat +1,879 / screenshot +242; **not in final trials**.
- **cfg7 ext header**: cfg5 copyorder==5 signals a cfg7 byte
  (predsel, wshminus count bits1-2, tabminus count bits3-4,
  copyorder bits5-7). cfg7=0 ⇒ old payload format.

Final 8 trials (was 6): lit mixx+wsh1 `1,15,255,32,9,64,34`;
lit olsx+mixx+wsh1+tab1 `1,15,255,32,9,96,42`; idcode
mixx+wsh1+tab1 `13,15,255,32,73,66,42`; idcode copyx
`13,15,255,32,201,66,42`; lit xf0 `0,15,255,32,9,64,34`;
old lit `81,13,255,0,41,0,0`; old idcode `76,13,255,0,73,0,0`;
lit olsx+wsh1 `1,15,255,32,9,32,34`. Gate unchanged
(archive, cur_best ≤2.5 B/px, n≤16MP, `HP_BITMIX_FORCE`
bypasses). Wiring/env as work-bitmix: `HP_BITMIX=1` tournament,
`HP_BITMIX_ONLY=1` isolation, `HP_BITMIX_CFG` 7 values forces
one trial, `HP_BITMIX_TRIALS` caps (default 8),
`HP_BITMIX_MASK` ablates first 32 models.

## Killed after measurement (honest losers)

Palette direction is dead — first-appearance id locality is
the mechanism, everything that breaks it loses big:
cap8192 flat 370,582 / cap16384 382,159 / cap65536 473,897
(vs idcode base 364,954); hash-cache2048 416,594, hash8192
461,733 (pre-fix-overflow numbers for 8192; helix 64,048 vs
60,378 post-fix); ring8192 flat 469,092, ring2048 425,950;
transpose-id helix 63,432; xor-id helix 65,249. Screenshot/
helix palette already fully covered (396/1,154 colors);
flat-art top-2048 freq coverage 0.778 vs first-appearance
0.493, yet larger/dynamic palettes still lose — palette hits
replace cheap literal residuals and id bits lose locality.
Also killed: olsdirect (flat 381,641), vote8 (worse + decode
FAIL in sweep, removed), olsact16 (+53 flat), residbp
(+1,064 flat), APM-faster (+4,154 flat), OLS-slower-ext
(+91 flat/+578 shot), baserule match/succ (+4,676 flat),
predbase Paeth/grad, xf2/xf3, cprof2, rate2/3, wshift19.
Stage-cost meter (`stats-stages.log`): flat-art copy bits
36% of file, literal 64%; screenshot mantissa ~0.99 bit/bit.

## Cost

Encode CPU (per-child rusage, VM contended): full archive
2,372.7 s vs merge8 published 1,152.1 s (**2.06×**; 8 trials
on gated items, gate skips alpha-logo/noise-class). Holes:
flat-art 146.3 s, screenshot 144.2 s, helix 50.3 s
(merge8 66.3/59.7/35.5 in holes bench). Encode RSS up to
817 MB (flat-logo-alpha-4, mostly merge8 tournament).
hdr28 decode: flat-art 0.57 MB/s, screenshot 0.78, helix
0.25, mirror 0.23, flat-shapes 3.17, logo class ~2.4–3.0;
decode CPU full corpus 74.65 s vs merge8 12.10 s. Decode
RSS hdr28 items ~59–175 MB (40 model tables + successor
maps; up from work-bitmix 53–68 MB — the price of mixx +
larger stage tables). Archive-tier only remains right;
decode speed/RSS is the main adoption cost.

Fast tier: gate-off — `HP_BITMIX=1 HP_TIER=fast` byte-identical
to merge8 fast on flat-shapes/helix/photo-ish (`fastcheck.log`),
fast corpus unchanged 6,061,719 by construction (candidate
only runs at archive tier). Kodak not touched (archive gate
would spend trials; not measured, no claim).

## Compat / robustness (`compat.log`, FAILURES 0)

- Plain fast, plain archive-m8 (`HP_MERGE8=1` only), and fast
  byte-identical to merge8 ref on flat-shapes/helix/photo-ish/
  alpha-photo; plain archive same size + SHA-exact (merge8
  plain-archive search nondeterminism, as work-bitmix noted).
- Deterministic bitmix-only re-encode helix 58,805 hdr28;
  hostile-env decode SHA-exact; truncation half/20B/9B rc=1
  no crash; mid-file bitflip rc=0 no crash (no checksum in
  format — pixels wrong, not detected); hdr28 in merge8
  decoder rc=0 no crash this run (pixels not guaranteed —
  decoder must ship with encoder; work-bitmix saw rc=-11).
  Lane decoder clean-rejects hdr[3]>28.
- Edge round-trips exact: 1×1, 1×64, 64×1, constant,
  hidden RGB under alpha=0, 64×64 noise, all-white — each
  with all 8 trials, two old cfgs, and two new ext cfgs.
- ASan+UBSan harness (`bmh-asan`, leak detection off):
  helix encode+decode SHA-exact for copyx-idcode,
  olsx-mixx-literal, and transpose+predsel cfgs; truncated
  decode rc=1, no sanitizer reports. Full-binary ASan not run.

## Caveats / next

- hdr28 **collides with unmerged pattern lanes** — keep
  env-gated (`HP_BITMIX=1`, not implied by `HP_MERGE8`),
  **renumber on merge**. cfg7 ext header: old payloads with
  copyorder 5 (never emitted) would misparse; bounds-checked.
- Trial set tuned on holes+controls; full-corpus 17W/0L is
  the generalization evidence, but encode CPU 2.06× and
  decode ~0.25–0.8 MB/s on holes are real costs. A
  cur_best floor / trial trim (old lit/idcode trials rarely
  win now) is the obvious CPU lever.
- Remaining fm4 gap: flat-art +10.09% (31,370 B), helix
  +6.66% (3,670 B), screenshot +3.17% (7,691 B). Next
  magnitude likely: copy-bit modeling (36% of flat-art),
  mantissa contexts (screenshot), OLS predictor quality —
  not palette, not more models blindly.
- Verdict: **keep as candidate** — material magnitude
  (−66 KB archive corpus, all holes −2.5% to −5.6% vs
  work-bitmix) at archive-only cost. Not fm4 parity.

## Reproduce

```sh
cd ~/workspace/holopress/work-bitmix2
./regen.sh
timeout 2400 python3 bench_bitmix.py merge8-archive,bitmix-archive \
  flat-art-1,screenshot-1,cathedral-nave-helix,photo-ish,flat-shapes,gradient,cathedral-nave-mirror,alpha-photo,flat-logo-3 \
  4 holes.jsonl
ITEMS=$(cat ../work-merge3/archive-items.txt)
timeout 7200 python3 bench_bitmix.py bitmix-archive "$ITEMS" 4 full-archive.jsonl
python3 -u compat.py
python3 fastcheck.py
gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all \
  -o bmh-asan harness.c -lm
ASAN_OPTIONS=detect_leaks=0 HP_BITMIX_CFG=13,15,255,32,201,66,42 \
  ./bmh-asan e 480 270 < ../work-cjxl2/corpus/cathedral-nave-helix.rgba > /tmp/asan.hp
ASAN_OPTIONS=detect_leaks=0 ./bmh-asan d < /tmp/asan.hp | sha256sum
```

Data: `holes.jsonl`, `full-archive.jsonl`, `compat.log`,
`fastcheck.log`, `sweep-*.log` (ablations; sweep-palette.log
predates the stage-table overflow fix — use sweep-palette2),
`stats-stages.log`. Corpus: `../work-cjxl2/corpus/*.rgba` +
`../work-flat2/corpus.py`; fm4 bytes from prior RESULTS
(flat-art 310,913 / helix 55,135 / screenshot 242,698).
