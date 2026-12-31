# HoloPress merge4 — five 2026-12-30g lanes in ONE candidate (work-merge4, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Codec only; site frozen, no
mainline install, no push, REPORT.md untouched. Base = merge3
candidate (`work-merge3/holopress6.c` md5 a92de0ce…, copied to
`base.c`; `cascade.inc.c.orig`/`flat2.inc.c.orig`/`vs2.inc.c.orig`
pristine merge3 incs). Candidate = chained adapted lane patch
scripts, each asserting every hunk against the current files,
atomic writes, byte-identical regeneration verified (md5
holopress6.c 5026d052…, cascade.inc.c 0e497900…, flat2.inc.c
f8846e5f…, vs2.inc.c 92cf5d12…, photo.inc.c 3fd25905…; reference
binary `hp6merge3-ref` byte-identical to work-merge3 `hp6merge3`).
Ideas only, clean-room integer; no libjxl/fm4/AGPL/GPL code.
Every size below is a real run, SHA-256 exact RGBA PASS incl.
hidden RGB under alpha=0, decode under hostile env: **56/56 smoke
rows, 38/38 smoke checks, 31/31 compat checks**, ASan/UBSan spot
5/5 (detect_leaks=0). Times are wall under 4-way parallel —
upper bounds; sizes deterministic. Full corpus NOT run here;
exact command at the end.

Build: `gcc -O3 -march=native -o hp6merge4 holopress6.c -l:libzstd.so.1 -lm -lpthread`
(or `./regen.sh`, which also builds `hp6merge3-ref`).

## Env (exact)

- **All five lanes + merge3 tournament: `HP_MERGE4=1 HP_TIER=archive|fast|edit`**
  (edit tier: flatdp DP vars only of the five; jcasc/cascgctx/
  tilegate/photo are archive/fast as in their lanes).
- One lane alone: `HP_MERGE3=1 HP_TIER=...` plus `HP_JCASC=1` /
  `HP_CASCGCTX=1` / `HP_TILEGATE=1` / `HP_PHOTO=1` / `HP_FLATDP=1`.
  Photo also via `HP_CAND=photo`. Isolation flags unchanged:
  `--only-jcasc`, `--only-casc` (+`HP_CASC_CFG=...,gctx` for
  hdr15, +`HP_TILEGATE=1` for hdr16), `--only-photo`,
  `--only-flat2` (DP vars 111–120 via `HP_FLAT2_ONLY=`).
- Explicit lane-off wins over HP_MERGE4: `HP_JCASC=0`,
  `HP_CASCGCTX=0`, `HP_TILEGATE=0`, `HP_PHOTO=0`,
  `HP_FLATDP_OFF=1`. `HP_CAND=<list>` still restricts hp_cand
  candidates (vs2/cascade/lane gates follow their own env).
- **Plain (no env) and `HP_MERGE3=1`-only encode byte-identical
  to merge3** (verified below). Integrator deviation from lane
  defaults: flatdp DP sets and the photo candidate were
  default-on in their lanes; here they are gated to
  HP_MERGE4/lane gate so plain = merge3 exactly. Tournament
  semantics when enabled are the lanes'.

## hdr[3] map (renumbered; four lanes had taken 14)

| hdr[3] | mode | payload |
|---:|---|---|
| 12 | cascade D/J host (merge3) | 8B CascCfg + stream, byte-identical to merge3 |
| 13 | flat2 + flatdp DP tokens | format-free: DP stream stored under base var id, merge3 decoder reads it |
| 14 | jcasc (cascade in full Mode J) | 8B cfg [key,setmax,casc_adapt,asplit,warm,xfsplit,0,0] + Mode J payload |
| 15 | cascgctx (gctx in cascade D host) | 9B cfg, byte8 = gctx enum (gctx only here; D host only) |
| 16 | tilegate (per-tile cascade gate) | 12B [8B CascCfg, tile, update, 0, 0], hdr[8]=32 |
| 17 | photopred Mode P | photo.inc.c payload |

Tournament order: merge3 order through plain cascade; tilegate
inside the cascade gate (after plain cascade, `HP_TG_REPLACE=1`
still replaces it); cascgctx after the cascade block; then
jcasc; then photo; min wins. Never-worse vs merge3 by
construction (merge3 candidates/paths intact, lanes appended,
flatdp DP blob ≤ greedy blob with gates adjusted — see conflict
5 for the one gate that needed fixing to make this true).

## Smoke (fast tier, 9 lane-triggering items, all PASS)

| item | merge3-fast | merge4-fast | diff | hdr |
|---|---:|---:|---:|---:|
| alpha-1 | 233,772 | **229,849** | −1.68% | 15 cascgctx |
| alpha-photo | 173,892 | **166,746** | −4.11% | 17 photo |
| alpha-cathedral | 83,825 | **81,957** | −2.23% | 14 jcasc |
| cathedral-nave-mirror | 63,613 | **62,837** | −1.22% | 14 jcasc |
| flat-shapes | 325 | 325 | tie | 13 flat2/DP |
| screenshot-1 | 291,999 | **284,395** | −2.60% | 13 flat2/DP |
| flat-art-13 | 44,131 | **42,349** | −4.04% | 16 tilegate |
| footage-1-crop512 | 299,134 | **263,063** | −12.06% | 17 photo |
| photo-ish | 124,722 | **117,916** | −5.46% | 17 photo |
| total | 1,315,413 | **1,249,437** | **−5.02%** | 8W/1T/0L |

Lane-alone (`HP_MERGE3=1` + gate, fast, all PASS, each ≤ merge3):
jcasc mirror 62,837 hdr14, alpha-photo 169,346 hdr14;
cascgctx alpha-1 229,849 hdr15; tilegate alpha-cathedral 82,439
hdr16/hdr8=32, flat-art-13 42,349 hdr16; photo footage-1
263,063, photo-ish 117,916, alpha-photo 166,746 hdr17; flatdp
screenshot-1 284,395, flat-shapes 325 hdr13. Lane sizes match
their RESULTS.md numbers where comparable.
Archive spot (PASS): alpha-photo 171,393 → **166,287** hdr17;
mirror 63,613 → **62,837** hdr14.
Isolation hdr emission (PASS): `--only-jcasc` mirror hdr14;
`--only-casc` gctx62 alpha-1 hdr15 (229,849);
`--only-casc`+tilegate alpha-cathedral hdr16/hdr8=32 (82,439);
`--only-photo` footage-1 hdr17 (262,933 archive cfg);
`--only-flat2`+HP_MERGE4 screenshot hdr13 (284,395 vs ref
291,999).

## Identity / compat (all PASS)

- Plain fast byte-identical to merge3 plain: mirror, flat-shapes,
  alpha-photo, photo-ish, screenshot-1 (file SHA-256 equal).
- `HP_MERGE3=1`-only byte-identical to merge3: mirror,
  flat-shapes, alpha-photo, screenshot-1.
- Plain hdr12 cascade byte-identical: D host alpha-1
  (`HP_CASC_CFG=0,3,64,2,0,1,3,3`, 233,772) and J host mirror
  (`1,2,64,4,1,0,2,0`, 63,613), encode + decode.
- Merge3 files decode in merge4 (all smoke ref rows). hdr14–17
  files do not decode exact in merge3 (rc0 garbage / rc1, no
  crash — ship decoder with encoder, same class as 11/12/13);
  hdr13 DP files decode in merge3 (format-free).
- Truncation half/20B and mid-stream bit-flip on hdr14–17: no
  crash. Bad bytes reject rc1: hdr15 gctx=99, hdr15 gctx=0,
  hdr16 tile=63, hdr14 reserved byte. Deterministic repeated
  merge4-fast mirror. `HP_JCASC=0` under HP_MERGE4 disables
  jcasc. Edit-tier flat-shapes hash PASS, ≤ merge3-edit.
- ASan/UBSan (`-fno-sanitize-recover=all`, detect_leaks=0 —
  exit-path leaks are pre-existing) encode+decode PASS:
  only-jcasc/gctx/tilegate mirror, only-photo photo-ish,
  only-flat2 DP flat-shapes.

## Conflicts resolved

1. **CascCfg union**: `{host,key,setmax,casc_adapt,subcfg,
   asplit,warm,host_adapt,gctx,xfsplit}`. Payloads carry only
   their lane's fields; guards reject combos no payload can
   carry (`cascade_encode_cfg` xfsplit≠0, `tilegate_encode_cfg`
   gctx/xfsplit≠0, `casc_cfg_valid` gctx+xfsplit, J-host+gctx).
2. **CascState union**: `{set,sz,esc,tree,setmax,ncls,escP,
   samp…,tg_*}`; `casc_new_n(setmax,ncls,escP)`,
   `casc_new(setmax,escP)`; jcasc state escP=1, cascgctx escP
   from enum, tilegate/plain escP=1. Sets sized by ncls
   (xfsplit class space), esc/tree by ncls×escP.
3. **Core sample path**: jcasc `casc_decide` + `enc_sample2`/
   `dec_sample2` carry cascgctx `esc_prop` (eE/eC esc/tree
   indexing); jcasc/sim callers pass 0. Tilegate off-tile check
   lives in enc/dec_sample2 (tg_flags NULL for plain/cascgctx/
   jcasc states → untouched); off-tile shadow update indexes
   esc/tree by eE/eC; off-tile leaf-flag (mult>1) coded for
   stream consistency though it never co-occurs with tg_flags.
   Oracle delta is a `casc_decide` out-param sampled in
   enc_sample2 (jcasc split decide/encode; sim ignores it).
4. **Main anchors**: flatdp first (its flat2 splice would eat
   photo's `#include "photo.inc.c"`), then jcasc, cascgctx,
   oracle, tilegate, photo, merge4 wiring. only-casc hdr
   selection merged (tilegate 16/hdr8=32, else gctx 15, else
   12); decode dispatch 17/14/16/12|15/13; tournament entry
   condition carries jcasc+photo.
5. **flatdp cascade-skip gate bug (found by smoke, fixed)**:
   lane condition `gate_len <= flat2_gate_adjust(cand,best)`
   skips cascade whenever greedy flat2 ≤ best, even when flat2
   is not winning (adjust raises a non-flat2 cand_len to the
   greedy flat2 length) — mirror fast regressed 63,613 →
   65,321 VS2. Merge4 skips only when flat2 is the candidate
   and DP did not improve on greedy (merge3 would skip
   exactly); DP-inactive keeps the merge3 condition verbatim.
   Cost: cascade+tilegate trials now run on DP-improved flat2
   items (screenshot-class CPU up, size never worse). Related:
   DP flat2 win can mask merge3 cur_best for the cascade host
   hint — when vs2 sits between DP and greedy flat2 lengths,
   both cascade hosts trial (hint −1; cascgctx/jcasc gates
   opened accordingly).
6. **Gate interactions (documented, never-worse preserved)**:
   jcasc/photo gates see cur_best after tilegate/cascgctx wins
   (stricter than lane-alone; can only skip a further win, the
   earlier lane already beat merge3). flatdp gate-adjust on
   gctx limit / VS2 fused hint is permissive-only (extra
   trials, winners must beat cand). Tilegate extra-J gate sees
   DP flat2 length (extra trial only). `HP_TG_REPLACE=1`
   leaves jcasc casc_len=0 (jcasc gate closed) — replace mode
   remains kill-as-default per lane verdict.

## Caveats / next

- Candidate only; install/push still Joshua's go; site frozen.
- Encode CPU is the price: merge4-fast wall ≈1.3–2× merge3-fast
  on smoke items (4-way parallel, upper bounds; screenshot
  worst from conflict 5). Decode ≈ lane decoders. Scout-gate
  tuning (jcasc/photo/cascade trial counts) is full-corpus
  bench work, not done here.
- Full corpus, cathedral six archive, alpha-2/3/4, flat14,
  photo-phone-1, 24MP logo, edit tier beyond spot: unmeasured
  in merge4. Lane numbers suggest wins, but headline claims
  wait for the bench below. Fuzzing beyond compat spot checks
  remains integrator/hardening scope (trunc-20B rc0-garbage
  class inherited from D/J/VS2/cascade).

## Reproduce

```sh
cd ~/workspace/holopress/work-merge4
./regen.sh        # pristine merge3 copies -> candidate + ref, builds both
python3 smoke.py 4
python3 compat.py
# full corpus (next step):
python3 bench.py "merge4-fast|merge3-fast" all 4 results.jsonl
python3 bench.py "merge4-archive|merge3-archive" "$(cat ../work-merge3/archive-items.txt)" 4 results.jsonl
python3 bench.py "merge4-edit|merge3-edit" flat-shapes,screenshot-1,cathedral-nave-mirror,alpha-photo 4 results.jsonl
```
Data: `smoke.jsonl` (56 rows). Corpus: `../work-cjxl2/corpus/*.rgba`
+ `../work-flat2/corpus.py` (34 items; archive list 32).

## Full corpus bench (2026-12-30, results.jsonl, 140/140 PASS)

Hash-exact SHA-256, hostile-env decode, 4-way parallel (wall upper
bounds, sizes deterministic). Never-worse vs merge3 every tier:

| tier | items | merge4 | merge3 | diff | W/T/L |
|---|---:|---:|---:|---:|---|
| fast | 34 | **6,170,195** | 6,311,036 | **−2.23%** | 27/7/0 |
| archive | 32 | **4,604,162** | 4,717,338 | **−2.40%** | 23/9/0 |
| edit (subset) | 4 | 619,034 | 619,820 | −0.13% | 1/3/0 |

Cathedral six: fast 405,675 (merge3 411,218), archive **404,200**
(merge3 408,568; fm4 384,803 still bar, +5.0% behind).
Alpha-1..4: **975,830** both tiers (merge3 994,482, −1.88%).
Fast hdr wins: 14 jcasc ×6, 15 cascgctx ×5, 16 tilegate ×3,
17 photo ×5, 13 flat2/DP ×10. Archive: 14×5, 15×5, 16×1, 17×4, 13×9.
Biggest fast wins: footage-1 299,134→263,063, footage-3
158,431→145,077, alpha-photo 173,892→166,746, flat-logo-alpha-4
415,897→405,770, photo-phone-1 1,512,720→1,496,898.
