# HoloPress flat/logo round 2 (work-flat2, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = `work-cjxl2/holopress6.c`
(copied to `base.c`, built `hp6base`; already contains merged flat mode
hdr[3]=3, img3 palette/value-sets hdr[3]=9, Mode J hdr[3]=10).
Candidate = base + `patch_flat2.py` (asserts every hunk, re-runnable from
pristine base) + `flat2.inc.c` (Mode flat2, hdr[3]=12). Ideas only,
clean-room integer reimplementation; no libjxl/QLIC code (palette,
neighbor value sets, MTF, delta palette, NN palette ordering are
classical/permissive ideas). No mainline/site/REPORT edits, no install/push.
Every size below is a real run, SHA-256 exact RGBA PASS (incl. hidden RGB
under alpha=0), decode under hostile `HP_*` env (header carries all
params): 343/344 rows in `results.jsonl` PASS; the one FAIL was a pre-fix
LZ bug (below), re-run PASS. Times are child user+sys CPU on a contended
VM — upper bounds.
Build: `gcc -O3 -march=native -o hp6flat2 holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: tiers as base; new candidate `HP_CAND=flat2` (default on
archive/fast/edit), isolation `HP_MODES=x HP_CAND=flat2 HP_FLAT2_ONLY=<var>`,
all variants `HP_FLAT2_ALL=1`. Bench: `run.py items variants [binary]`,
corpus in `corpus.py` (13 work-flat items + flat-shapes, generic labels).

## Headline: the three named gaps

| gap | before | flat2 / candidate | cjxl e9 |
|---|---:|---:|---:|
| flat-shapes archive | 423 | **324** | 401 |
| screenshot-1 archive | 294,028 (pal) | **291,999** | 292,922 |
| flat/logo 13-item total | hp6flat 1,478,608 (+0.42% vs cjxl) | best-known base+flat2 **1,402,190 (−4.77%)**; + fm4 archive where measured **1,302,693 (−11.53%)** | 1,472,436 |

Single-tier totals (14 items incl. flat-shapes, hash PASS):
fast base 1,451,030 → candidate **1,414,680 (−2.51%)**, never worse
14/14 (wins 11, ties 3: flat-art-1, flat-art-13, flat-ui-12).
Archive subset (7 gap items): base 870,391 → candidate **846,414
(−2.75%)**, never worse 7/7.
Controls fast (gradient/photo-ish/cathedral-mirror/alpha-1/noise):
never worse 5/5; flat2 even wins cathedral-mirror fast
69,672 → 69,206 (uniq ≤16384 opens the gate there).

## What was built

Mode flat2: palette ≤4096 exact RGBA (variant ≤16384; partial palette +
literal escape above that), alpha-sorted by default, per-pixel token
stream in clustered rANS (`ans_build`, K sweep 4/8/16/32, alphabet
trimmed to max symbol used):
- **Neighbor value-set copy tokens** W/N/NW/NE/WW/NN by exact pixel
  (fallback candidate positions at borders, so row-start copy-up is
  symbol 0 — this alone was worth ~500 B on flat-shapes).
- **eq6 contexts**: neighbor-equality bits (a==b, a==c, a==d, a==ww,
  b==c, b==nn) × alpha-class × prev-token class. This is the main lever
  over flat var8's eq3 contexts.
- **MTF recent-palette value set** (rank <32 token; exact-G value-set
  idea hosted in the flat token path, zero transmitted set).
- Escape: palette-index residual vs MED neighbor index (hybrid-integer
  token), or literal channel residuals vs MED for non-palette pixels.
- Variant-only tokens: run/vertical-match, LZ over pixel stream,
  learned frequent channel-delta palette (top-63, ±127/channel).
- Palette recomp variants: planar-delta palette blob (zstd-counted),
  NN-greedy palette ordering, freq ordering, pal16384.
- **Scout gate**: trial when uniq ≤16384 (shared probe), else sampled
  neighbor-hit rate ≥0.70 archive / ≥0.85 fast+edit. flat-art-1
  (69,833 uniq, hit 0.781) trials on archive, skips on fast;
  photo/cathedral/gradient (hit ≤0.59) skip when uniq is large.
  `hp_cand` now parses comma tokens exactly (`flat2` ≠ `flat`).
- Default variant sets: archive {20,43,44,74,100,101,103},
  fast {20,43,74,101,103}, edit {43,74,103}, >8MP {20,43}.
  Variant key: 20 eq6 per-pixel, 43 =20+MTF, 44 =43 pal16384,
  74 =43 prevclass ctx, 100 =74 palette-blob recomp,
  101 =74 NN order, 103 grad-bucket ctx no-MTF.

Corpus facts that drove the design: most logos are ≤256 uniques
(single-color + alpha gradient, or paletted source); screenshot-1 has
396 uniques; flat-art-1 has 69,833 (partial palette loses there,
470,855 isolation — tournament keeps base/J/archive); flat-ui-12
4,412 uniques (pal16384 matters). Neighbor-hit rate 0.90–1.00 on
12/14 items.

## Isolation sizes (flat2 default set, bytes, all PASS)

| item | flat2 | cjxl e9 | prior best (hp6flat/base) |
|---|---:|---:|---:|
| flat-shapes | **324** | 401 | 423 |
| flat-art-1 | 470,855 | 349,458 | archive fm4 310,929 |
| flat-art-13 | 47,396 | 41,692 | base archive J 43,482 |
| flat-logo-10 | **77,788** | 77,504 | 89,478 |
| flat-logo-11 | **10,701** | 16,466 | 12,201 |
| flat-logo-3 | **26,388** | 38,432 | 28,352 |
| flat-logo-5 | **5,107** | 7,112 | 6,998 |
| flat-logo-7 | **9,751** | 13,236 | 10,394 |
| flat-logo-8 | **3,679** | 3,878 | 4,432 |
| flat-logo-alpha-1 24MP | **38,135** | 57,633 | 42,774 |
| flat-logo-alpha-2 | **13,245** | 15,895 | 16,139 |
| flat-logo-alpha-4 | 415,897 | 407,534 | 422,409 (archive 414,278) |
| flat-ui-12 | 138,742 | 150,674 | G 106,496 |
| screenshot-1 | **291,999** | 292,922 | pal 294,028 (archive 242,714) |

Remaining cjxl wins: flat-art-13 (+4.3% vs best base J), flat-logo-10
(+0.4%), flat-logo-alpha-4 (+1.7% vs archive / +2.1% flat2). Everything
else in the set now beats cjxl e9 exact with base+flat2 alone.

## Steal-by-steal verdicts (isolation, bytes, all PASS unless noted)

1. **eq6 contexts — KEEP, main lever.** var20 vs flat var8:
   flat-shapes 320 vs 423, logo-8 3,821 vs 4,432, alpha-2 13,777 vs
   16,139, logo-5 5,492 vs 6,998. Border-fallback candidate semantics
   are load-bearing (row-start copy-up as symbol 1 cost flat-shapes
   821 → 320 when fixed).
2. **MTF value set — KEEP, content-dependent.** var43 vs var20:
   logo-10 80,157 vs 84,097, logo-8 3,675 vs 3,821, alpha-2 13,312 vs
   13,777; but alpha-4 438,865 vs 419,514 (MTF hurts alpha gradients)
   and screenshot 302,340 vs 298,978. Hence both in the default set.
   Rank<8 (var83) and rank<64 (var84/98) both worse than rank<32.
3. **Prevclass ctx (var74) — KEEP.** logo-10 78,050 (from 80,157),
   screenshot 300,558. Grad-bucket ctx (var73/103) KEEP for no-MTF
   alpha content: alpha-4 415,897, best flat2 there. Leftrun-bucket
   (72), edge flag (71), eq8 (75), distinct-bucket (76): small or
   neutral, not in default set. Eq6-only ctx (28) and eq6×prev0 (60):
   worse — alpha-class earns its contexts.
4. **Run/vm greedy tokens — KILL.** var21 vs var20: logo-8 5,199 vs
   3,821, alpha-2 21,589 vs 13,777, flat-shapes 596 vs 320. Per-pixel
   eq6 context predicts continuation cheaper than run-length coding;
   img3-pal's run/vm only wins inside its weaker context model.
   Threshold 4/8 (var33/32) still kills. A DP cost-priced run token
   is untested, greedy is dead.
5. **Greedy LZ over index/pixel stream — KILL.** var56 worse
   everywhere (flat-shapes 1,591, screenshot 319,507). Bug caught by
   hash: matching on palette index alone equates distinct literal
   pixels (both 0xFFFF) — match must compare exact pixels; fixed,
   re-run PASS (ui-12 139,165), still a size kill.
6. **Learned delta palette — KILL in this host.** var88/90 (delta-all)
   and var58 (delta-literal-only) neutral-to-worse everywhere
   (alpha-4 420,015 vs 419,514 var20). Neighbor/MTF/idx-residual
   already capture the alpha-gradient steps.
7. **Palette ordering — NN KEEP, freq KILL.** NN order (var101 =
   74+NN) wins screenshot outright: 291,999, the only flat2 variant
   under cjxl there. Freq order (var64) much worse (alpha-4 467,642).
   Alpha-sort remains the right default for alpha-gradient logos
   (index ≈ alpha level, residuals small).
8. **Palette blob recomp (planar-delta) — KEEP small.** var100:
   logo-10 77,788 (best), art-13 47,396, ui-12 138,742. Local
   per-group re-compaction not retried here (killed in cjxl2 binary-
   tree host; ANS-host retry is open, see below).
9. **Pal16384 — KEEP gated.** ui-12 var44 144,185 vs var43 145,206;
   neutral where uniq ≤4096. Partial-palette flat2 still loses
   flat-art-1 badly — literal-escape rate too high at 69k uniques.
10. **Split 2/3 vs 4:** split3 small wins on logo-10 (var99 77,846),
    split4 best default; not worth a default slot.

## Compat / robustness

- Base files decode in candidate (flat-shapes/screenshot/gradient
  fast-tier files, hash PASS). Flat2 files (hdr[3]=12) do **not**
  decode in base (rc=0 garbage, hash mismatch — base falls through
  unknown hdr[3]); ship decoder with encoder, same as flat/J candidates.
- Truncation (6 cut points × 2 flat2 files) and bit-flip spot checks:
  reject rc=1, no crashes. Decoder validates var/np≤16384/ndelta≤63/
  token ranges/MTF rank/LZ dist+length/run bounds/palette index.
  Full fuzz of the new path is integrator scope (work-harden pattern).
- Encode cost: flat2 isolation ~0.2–3.6 CPU-s/item contended
  (24MP alpha-1: 3.6); archive tournament adds the 7-variant trial
  only when scout/probe passes. Decode is per-pixel token loop,
  integer-only.
- Never-worse is by mode selection against the full existing
  tournament; flat2-off (`HP_CAND=vs,pal,flat,cjxl,recomp`) restores
  base candidate set exactly.

## Integrator notes / open

- Remaining gaps are flat-art-13 (J-hosted, +4.3%), alpha-4 and
  logo-10 (alpha-gradient, +0.4–2%). Next levers, in order:
  cost-aware token choice (two-pass DP pricing neighbor vs MTF vs
  idx-residual vs delta from first-pass symbol costs — greedy priority
  is measurably suboptimal where MTF hurts), per-tile palette
  re-compaction inside this ANS host (cjxl2 kill was in the binary-tree
  host), prevclass/grad contexts inside Mode J for art-13-class content.
- Scout threshold is measured on this corpus + controls only;
  photo-phone-class content (hit 0.806, huge uniq) would trial flat2
  on archive and lose — cost is encode time only, tournament protects
  size. Re-check before widening.
- QLIC still wins logo-11/5/7/8-class items vs flat2 in places
  (e.g. logo-11 9,304 vs 10,701) — fitted-predictor idea, AGPL
  encoder, ideas only; not pursued here.
