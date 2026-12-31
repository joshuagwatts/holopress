# HoloPress merge6 — mixg (hdr21) + search (WP) + decode2 + Kodak findings (work-merge6, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate only,
no mainline install, no site push. Base = merge5 candidate
(`base.c` = work-merge5 `holopress6.c` md5 8eab56f9…, `*.inc.c.orig`
pristine merge5 incs, `lane-mixg.inc.c` pristine work-mixg file).
Lanes merged: work-mixg (hdr[3]=21 context mixing in G), work-search
(WP pred 18/19 + scout-scored deep G trials, no new hdr), work-decode2
(size-neutral decode opts always on; rANS lanes HP_LANES and learned
G mixer HP_GMIX stay env-gated scout per lane verdicts), work-kodak
(findings only, no code; Kodak images NOT redistributed — aggregates
only, license grant is host-stated understanding, no primary Kodak
license found). Candidate = chained asserted patch scripts
(decode2 → mixg → search → merge6 wiring), atomic writes, `./regen.sh`
regenerates + builds `hp6merge6` and `hp6merge5-ref`. Generated md5s:
holopress6.c 4d46c4dc…, cascade.inc.c 81d828d2…, cath.inc.c af0d39b4…
(= merge5), fitpred.inc.c 1d8fbf0c…, photo.inc.c 79759993…,
vs2.inc.c 2d26eb72…, flat2.inc.c f8846e5f… (= merge5),
mixg.inc.c bea9b86c… (lane e976d434… + HP_MERGE6 enable).
Ideas only, clean-room integer; no libjxl/fm4/AGPL/GPL code.
Every size is a real run, SHA-256 exact RGBA PASS incl. hidden RGB
under alpha=0, decode under hostile env. Encode CPU is per-child
user+sys rusage; wall is contended upper bound (shared VM).

Build: `gcc -O3 -march=native -o hp6merge6 holopress6.c -l:libzstd.so.1 -lm -lpthread` (or `./regen.sh`).

## Env (exact)

- **All lanes: `HP_MERGE6=1 HP_TIER=archive|fast|edit`** (implies
  HP_MERGE5=1 → HP_MERGE4 + scout level 2 + fitpred/cath/alpha2,
  unless explicitly set; mixg + search on).
- **Plain and `HP_MERGE5=1`-only encode byte-identical to merge5**
  (compat below; decode2 opts are semantics-preserving, mixg/search
  off without HP_MERGE6/HP_MIXG/HP_SEARCH).
- Explicit off wins: `HP_MIXG=0` (search still runs: flat-ui-12
  archive 101,039), `HP_SEARCH=0`, both off = merge5 sizes.
  Lane alone: `HP_MERGE5=1` + `HP_MIXG=1` / `HP_SEARCH=1`.
- Edit tier: mixg/search excluded (as in lanes); edit subset
  byte-identical sizes to merge5-edit.
- Env-gated scout only, never default: `HP_LANES=2/4/8` (rANS lanes,
  measured neutral-to-slower scalar, +8…+55 B), `HP_GMIX=1` (learned
  G mixer, −0.13% only-G, no tournament winner change),
  `HP_SEARCH_PRUNE=1` (measured KILL, +2,304 B).

## Overlaps resolved

Tournament order: … fitpred → **mixg → search** → final min-selection.
1. **flat-ui-12 (the named overlap)**: mixg archive **88,587** hdr21
   beats search 101,039 and merge5 106,496. Because mixg runs first,
   search's gap (ansG/cur_best ≈ 1.20) exceeds its spend threshold —
   search spends **0 trials** on flat-ui-12 in both tiers. Fast:
   mixg 95,810 (search alone 108,364, merge5 112,524).
2. **Search's only lane win is fully subsumed by mixg** on this
   corpus: search spends 0 fast / 8 archive trials in merge6, wins
   none. Its value here is the WP pred-18/19 decoder + the
   HP_MIXG=0 fallback path (101,039 measured), not bytes.
3. **decode2 × mixg/search**: decode2 applied first (inlining,
   lazy rANS tables, gb cache, ans_parse hardening); mixg/search
   anchors applied clean on top. WP predict_at and mixg's G parse
   coexist: g_wp_tile only set inside search trials, mixg tilepred
   ids stay ≤17. HP_GMIX + WP + mixg never co-default.
4. **Enable keys**: mixg/search keyed on HP_MERGE6 with explicit
   HP_MIXG/HP_SEARCH winning; HP_MERGE6 sets HP_MERGE5 only if unset
   (explicit HP_MERGE5=0 wins).

## Full corpus bench (results.jsonl + edit.jsonl, 70/70 PASS, never-worse vs merge5)

Merge5 baseline = published merge5 sizes (deterministic; ref binary
byte-identity spot-checked in compat). Hash-exact, hostile decode.

| tier | items | merge6 | merge5 | diff | W/T/L | enc_cpu | dec_cpu |
|---|---:|---:|---:|---:|---|---:|---:|
| fast | 34 | **6,088,816** | 6,106,996 | **−18,180 (−0.30%)** | 3/31/0 | 490.8 | 11.12 |
| archive | 32 | **4,521,766** | 4,541,667 | **−19,901 (−0.44%)** | 3/29/0 | 1,750.1 | 7.75 |
| edit subset | 4 | 619,034 | 619,034 | 0 | 0/4/0 | 5.4 | 0.16 |

All three wins are hdr21 mixg, lane numbers reproduced exactly:
flat-ui-12 fast 95,810 / archive 88,587; cathedral-nave-helix
63,321 / 62,542; flat-art-13 41,450 / 40,920. Everything else ties
merge5 exactly. Cathedral six archive 367,474 (merge5 368,504,
fm4 384,803, −4.50% vs fm4); alpha-1..4 970,857 unchanged.
Archive delta −19,901 is exactly the mixg lane's predicted sum of
its three measured archive wins — its unmeasured archive items all
tied, now measured. Encode CPU is the price: fast 1.57× merge5's
published 312.4, archive 1.72× 1,017.3 (mixg trials on gate-open
items + 8 search trials; different runs, indicative). Decode CPU
totals slightly below merge5 published (11.12 vs 12.13 fast,
7.75 vs 7.93 archive; decode2 lane measured 1.13× on its 16-file
set — corpus totals here are single-run, contended, not a ratio claim).

## Honest gap status — Joshua's 5–10% over public best

**Not achieved on all fronts. No class aggregate is 5–10% behind
best-known either.** Merge6 vs best-rival-per-item (cjxl e9 / WebP
lossless exact / fm4 L4, Kodak-lane measurements, same corpus):
archive corpus total **+0.12%** (4,521,766 vs 4,516,130), fast
**+0.43%**. By class (archive): cathedral −4.50% vs fm4 (lead),
alpha-vj −0.36% vs cjxl, alpha-synth −1.98%, grain −0.46%,
flat/logo **+0.66%** (was +2.49% merge5; flat-ui hole closed,
now −12.16% vs fm4 / −41.21% vs cjxl on that item), screenshot
**+15.81% vs fm4** (worst class, unchanged; −3.99% vs cjxl),
synth-controls −0.21%. Held-out Kodak natural photos (merge5-fast
measured; merge6 not re-run on Kodak — mixg/search gates unmeasured
there, no claim): **+2.89% behind cjxl e9**, beats fm4 −2.40% and
WebP −9.13%; 4/24 images +5.0…+5.5% vs cjxl.
Remaining item holes >5% vs best rival: screenshot-1 +15.81% (fm4),
flat-art-1 ~+15.6% (fm4), cathedral-nave-helix +13.43% (fm4,
improved from +15.30%), gradient +11.09% (fm4, 51 B). Every
double-digit hole is vs fm4's bit-level context mixing on
long-range exact structure — mixg closed the UI instance of that
class; screenshot/flat-art/helix are the same lever unclosed.
Kodak/cjxl gap is a different lever (predictor/context model on
film-scan texture). 5–10% *ahead* of public best holds on
cathedral vs cjxl/WebP (−37%/−23%), alpha vs WebP, flat-ui vs
cjxl/WebP; it does not hold vs fm4 as a class or on Kodak vs cjxl.

## Compat / robustness

compat.py **23/23 PASS**: plain and HP_MERGE5-only byte-identical to
merge5 ref on mirror/alpha-photo/flat-shapes/photo-ish/alpha-1
(fast, file bytes equal); merge6 headlines flat-ui-12 archive
88,587 / fast 95,810, helix archive 62,542, flat-art-13 archive
40,920 all hdr21 hostile-decode exact; deterministic re-encode;
hdr21 in merge5 decoder rc=0 no crash (hdr[8]=1 guard);
truncation half/20B rc=1, mid bit-flip rc=1 no crash;
HP_MIXG=0 → search 101,039, HP_MIXG=0+HP_SEARCH=0 → merge5
106,496 (explicit off wins, overlap fallback measured); merge5
hdr19 file decodes exact in merge6; HP_LANES=4 roundtrip exact.
ASan/UBSan (-fno-sanitize-recover=all, detect_leaks=0)
encode+decode exact 3/3: merge6-fast helix hdr21 63,321,
flat-art-13 hdr21 41,450, flat-shapes hdr13 325. Regen
byte-identical (md5 check).

## Caveats / next

- Candidate only; install/site still Joshua's go. Ship decoder with
  encoder (hdr21 + WP pred ids + ANS-v2 lanes/GMIX signaling are
  new; merge5 decoder rejects/no-crash per compat).
- Encode CPU up ~1.6–1.7× for −0.3…−0.44% bytes: mixg gate
  tightening (cur_best band / ansG ratio) or scout pre-score is the
  CPU lever; unmeasured here.
- Next size levers (lane notes): mixer as entropy coder for
  fitpred/cath/photo escape residuals (where merge5 bytes live);
  screenshot/flat-art context mixing or longer matches; Kodak
  MA-tree-style property contexts / WP inside archive sweep refine;
  row-band slices to make rANS lanes pay.
- Kodak images are not in this candidate or the lab push
  (aggregates only).

## Reproduce

```sh
cd ~/workspace/holopress/work-merge6
./regen.sh
python3 bench.py "merge6-fast" all 4 results.jsonl
python3 bench.py "merge6-archive" archive 4 results.jsonl
python3 analyze.py
python3 compat.py
```
Data: `results.jsonl` (66 rows), `edit.jsonl` (4), `smoke.jsonl` (16).
Corpus: `../work-cjxl2/corpus/*.rgba` + `../work-flat2/corpus.py`
(34 fast / 32 archive).
