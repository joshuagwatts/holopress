# HoloPress merge3 — combine + cascade + flat2 in ONE candidate (work-merge3, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Codec only; site frozen, no
mainline install, no push. Base = `work-combine/holopress6.c` (gctx +
VS2 fused, hdr[3]=11; copied to `base.c`, binary `hp6base` =
work-combine `hp6comb`). Candidate = base + `patch_inc.py` (inc-file
scout/enable patches from pristine `.orig` copies) + `patch_merge3.py`
(asserts every hunk, atomic write, byte-identical regeneration
verified md5 a92de0ce…). Ideas only, clean-room integer; no
libjxl/fm4/AGPL/GPL code. Every size is a real run, SHA-256 exact RGBA
PASS incl. hidden RGB under alpha=0, decode under hostile env:
132/132 main bench rows + 34/34 scout rows + 12/12 archive/edit spot
rows. Times are wall under 4-way parallel on a contended VM — upper
bounds, sizes deterministic.
Build: `gcc -O3 -march=native -o hp6merge3 holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `HP_MERGE3=1` + `HP_TIER=archive|fast|edit` enables every
candidate in one tournament. Without it: flat2 joins the default
candidate set (hp_cand default), VS2/cascade stay env-gated as in
their branches (`HP_VS2`/`HP_COMBINE`/`HP_CASC`/`HP_CAND=...`).

## hdr collision resolved

Cascade keeps **hdr[3]=12**; flat2 renumbered 12 → **13** (encode,
decode dispatch, `--only-flat2`). VS2 stays 11, Mode J 10, img3 9,
flat 3. `cand_hdr8` now reset on every candidate win (combine latent
bug). `HP_CAND` parsing is exact-token (`flat2` ≠ `flat`).

## Tournament order

vs → pal → flat → **flat2** → recomp → cjxl(J) → gctx → VS2(plain,
then fused scout) → **cascade** → mainline modes. Never-worse by
construction vs combine base (superset of candidates; flat2 globals
saved/restored, cascade runs last) and measured never-worse below.

## Full corpus bench (34 items: work-cjxl2 corpus 24 + flat items 11
## deduped; archive excludes photo-phone-1 9MP + flat-logo-alpha-1
## 24MP in main run, both measured separately below)

Fast tier, merge3 vs base (combine), 68/68 PASS:
- Total **6,311,036 vs 6,396,700 (−1.34%)**, 24 wins / 10 ties / 0 losses.
- Cascade wins: alpha-cathedral 94,627→**83,825** (−11.4%),
  mandala 81,780→79,423, mirror 65,321→63,613, alpha-1..4
  1,017,041→**994,482**, alpha-photo 174,128→173,892,
  photo-phone-1 1,521,633→1,512,720, flat-art-13 44,575→44,131.
- Flat2 wins: flat-shapes 423→325, screenshot 294,028→291,999,
  flat-logo-10 89,478→78,050, logo-5 6,998→5,151,
  flat-logo-alpha-1 42,774→38,135, alpha-2 16,139→13,271.

Archive tier (32 items), 64/64 PASS:
- Total **4,714,479 vs 4,769,169 (−1.15%)**, 16 wins / 16 ties / 0 losses.
- Cathedral six **408,568** (VS2-archive 410,985; WebP fresh 478,920
  −14.7%; cjxl e9 585,260 −30.2%; fm4 384,803 still bar, +6.2% behind).
- alpha-photo 171,393 (VS2 fused; cjxl 156,445, gap +9.6%),
  alpha-cathedral 83,825 cascade, flat-shapes **324** (cjxl 401),
  screenshot **291,999** (cjxl fresh 292,766), flat-logo-10 77,788
  (cjxl fresh 76,915, +1.1% behind), flat-logo-alpha-4 VS2 413,038
  (cjxl 407,297), photo-ish 120,391 (WebP 118,894 / QLIC 118,070 ahead).
- Separately: archive photo-phone-1 **1,484,249** Mode J (cjxl
  1,573,878, −5.7%), archive flat-logo-alpha-1 38,135 PASS.
- Edit tier spot: flat2 wins mirror 69,207 (combine edit 70,642),
  flat-shapes 329, 24MP logo 38,135; cascade/VS2 gated out as designed.

## Vs public best (fresh cjxl e9 + WebP lossless exact, rivals.py,
## 68/68 rival rows PASS)

Best-of-our-tiers total **6,265,334 vs public-best-per-item 6,416,109
(−2.35%)**; win 22 items, lose 12. Flat14 best 1,399,655 vs cjxl
1,471,667 (**−4.89%**). Alpha-1..4 994,482 vs cjxl 974,409 (+2.1%).
Remaining losses vs cjxl/WebP: footage crops (+11–12%), alpha-photo
(+9.6%), flat-art-13 (+4.8%), alpha-3 (+3.6%), flat-art-1 (+2.9%),
alpha-4/1/2 (+1.1–1.9%), flat-logo-alpha-4 (+1.4%), photo-ish
(+1.3% vs WebP), flat-logo-10 (+1.1%). fm4 archive routing still
ahead on cathedral/alpha-frames/screenshot/photo (REPORT numbers).

## Scout gates for CPU (bench-tuned, size-verified)

1. **Fused VS2 two-phase gate** (`HP_VS2_FUSED_GATE`, default 0):
   plain VS2 cfgs first; fused trials only if plain ≤ tournament
   best hint. Skips photo/footage-1 fused trials (plain/hint 1.036/
   1.038, both tournament-irrelevant); every fused win kept
   (plain/hint ≤0.994 on wins).
2. **Cascade flat2-winner skip**: if flat2 is current tournament
   winner, cascade trial skipped — it lost 9/9 such fast trials.
3. **Cascade single-host scout** (`HP_CASC_HOST=both|0|1` overrides):
   J host when VS2 winning or alpha const; D host when VS2 gated +
   alpha varying (alpha frames). First version (VS2-only rule)
   regressed photo-phone-1 1,512,720→1,521,633 — caught by scout
   bench, const-alpha clause added, restored 1,512,720; flat-art-13
   44,131 both rules. Halves cascade trial cost.
4. **Flat2 var44 skip** when uniq hint ≤4096 (pal16384 neutral there).
Verification: scout fast re-bench 34/34 PASS, sizes identical to
both-host/no-scout bench on 33/34 (photo-phone diff was the host bug
above, fixed and re-verified on 10-item fast + archive spot sets,
sizes unchanged). Enc wall sum fast 1,162.5s → 636.6s under same
4-way parallel (contention differs between runs; direction + trial
counts are the claim, not the exact ratio).

## Compat / robustness (compat.py spot checks)

- Base (combine) files decode in merge3 PASS (mirror/flat-shapes/
  alpha-1). Merge3 hdr12/13 files do not decode in base (rc0 garbage,
  hash mismatch — ship decoder with encoder, same class as VS2/J).
- Truncation half/9B and mid-stream bit-flip reject rc1, no crash;
  truncation to 20B rc0 garbage on cascade files (no stream
  length/checksum; hardening scope, same as D/J/VS2).
- Plain (no HP_MERGE3) fast: mirror 69,206 hdr13 vs base plain
  69,342; flat-shapes 325 vs 423; alpha-1 identical 240,313.
  Default behavior change = flat2 candidate on; never worse measured.

## Integrator notes / next levers toward perfect

- Candidate only. Install/push still Joshua's go; site frozen.
- Biggest remaining gaps: footage/grain crops vs cjxl (+11–12%),
  alpha-photo (+9.6%), cathedral vs fm4 (+6.2%), alpha frames vs
  cjxl (+2.1%). Next: cascade inside full Mode J (leaf/cluster/RCT),
  gctx contexts in cascade D host, per-tile cascade benefit gate,
  flat2 cost-aware DP token choice, fitted-predictor ideas for
  photo/footage (QLIC ideas only).
- Encode CPU still heavy at archive/fast (tournament trials);
  decode ≈ branch decoders. rANS lanes (work-merge2-rans) not in
  this candidate.

## Reproduce

```sh
cd ~/workspace/holopress/work-merge3
python3 patch_inc.py && python3 patch_merge3.py
gcc -O3 -march=native -o hp6merge3 holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 bench.py "merge3-fast|base-fast" all 4 results.jsonl
python3 bench.py "merge3-archive|base-archive" "$(cat archive-items.txt)" 4 results.jsonl
python3 bench.py "merge3-fast" all 4 scout.jsonl
python3 rivals.py all 4
python3 compat.py
```
Data: `results.jsonl`, `scout.jsonl`, `scout2.jsonl`, `rivals.jsonl`.
Corpus: `../work-cjxl2/corpus/*.rgba` + `../work-flat2/corpus.py`.
