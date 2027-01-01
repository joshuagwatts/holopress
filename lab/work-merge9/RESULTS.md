# HoloPress merge9 — hostcost + kodak4 + pixbit2 + jlm2 + pattern-ctx (hdr28) + pattern-basis (hdr29) (work-merge9, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate
only, no mainline install, no site push. Base = merge8 candidate
(`base.c` + `*.inc.c.orig` pristine merge8, `HP_MERGE8=1` fast
6,061,719 archive 4,503,439 Kodak fast +0.25% vs cjxl; REPORT
2026-12-31l). Lanes merged: work-hostcost (J adapt/K trials, no
new hdr), work-kodak4 (archive extra-xf, no format change),
work-pixbit2 (cfg subset + exact early-abort + hot loop),
work-jlm2 (fctx6 + DP retune inside hdr24), work-pattern-ctx
(hdr28, ext128/var1 folded into the kodak3 trial by replacement),
work-pattern-basis (renumbered hdr29, internal ext256,
archive-only; held+tournament measured here, included on that
measure). Excluded per direction: work-pattern-dict,
work-pattern-nl. Candidate = chained asserted patches
(patch_pixbit2.py → patch_jlm2.py → patch_hostcost.py →
patch_kodak4.py → patch_pattern_ctx.py → patch_pattern_basis.py →
patch_merge9.py wiring), atomic writes, `./regen.sh` regenerates
byte-identical + builds `hp6merge9` and `hp6merge8-ref`.
Generated md5s: holopress6.c bab7981e…, mixg.inc.c 50b35884…,
pixbit.inc.c c4910d5f… (= pixbit2 lane), pattern.inc.c
d0f22d89… (basis lane + renumber comment), all other `*.inc.c`
= merge8. Lane patch adaptations, minimal and in the patch
headers: hostcost applies in place in the chain (lane read
pristine base.c); pattern-ctx extra tournament trial + pat_encode
dropped (replacement instead, lane recommendation); pattern-basis
hdr28→hdr29 / ext128→internal ext256 / HP_PATTERN_BASIS env /
archive-only gate (below). Ideas only, clean-room integer; no
PAQ/fm4/libjxl/AGPL/GPL code, no Grok code run. Every size is a
real run, SHA-256 exact RGBA PASS incl. hidden RGB under alpha=0,
decode under hostile env. Encode/decode CPU is per-child user+sys
rusage; wall is contended upper bound (shared VM, parallel lanes,
one restart mid-Kodak-archive bench, resumed skip-done). Kodak
images were read in place, not copied/redistributed; aggregates
only here, per-item rows stay in local `kodak-*.jsonl` (not
pushed).

Build: `gcc -O3 -march=native -o hp6merge9 holopress6.c -l:libzstd.so.1 -lm -lpthread` (or `./regen.sh`).

## Env (exact)

- **All lanes: `HP_MERGE9=1 HP_TIER=archive|fast|edit`**
  (implies HP_MERGE8=1 → merge8… + HP_HOSTCOST/HP_KODAK4/
  HP_PIXBIT2/HP_JLM2/HP_PATTERN_CTX/HP_PATTERN_BASIS=1, unless
  explicitly set; explicit off wins, e.g. `HP_PATTERN_CTX=0`
  keeps the other five lanes and restores the plain kodak3 trial).
- **Plain and `HP_MERGE8=1`-only encode byte-identical to
  merge8** (compat below; every lane is env-gated and inert
  without its env; pixbit2 hot-loop opts and basis g_prep
  refactor are size-neutral, compat + corpus ties confirm).
- Lane alone: `HP_MERGE8=1` + `HP_HOSTCOST=1` / `HP_KODAK4=1`
  (archive) / `HP_PIXBIT2=1` / `HP_JLM2=1` / `HP_PATTERN_CTX=1` /
  `HP_PATTERN_BASIS=1` (archive).
- Edit tier: all six lanes excluded; edit subset byte-identical
  to merge8.
- Env-gated scout only, never default: lane knobs
  (HP_HOSTCOST_CFG/FORCE, HP_KODAK4_MODE/GATE, HP_PIXBIT2_SUBSET/
  ABORT, HP_JLM2_CFG/ELIDE + DP knobs, HP_PATTERN_VAR,
  HP_PB_K/MODE/CROSS/DIR/ITERS/RIDGE/TMAP/STRIDE/PEN/XF/PASSES/
  EXT/FLAGS/GATEPCT/FORCE, inherited kodak3/pixbit/holes knobs).
- Decoder ships with encoder: hdr28 (ext128), hdr29 (internal
  ext256, payload byte15 carries low bits 32|2, hdr29
  reconstructs ext256), fctx6 inside hdr24. Merge8 decoder
  no-crash on all three (compat), pixels not guaranteed.

## Overlaps resolved

Tournament order: … → cj/J slot (hostcost plain-J trials) → mixg
(hdr21) → **kodak3 trial replaced by pattern-ctx (hdr28) +
kodak4 plain extras (hdr27, archive)** → **pattern-basis
(hdr29, archive)** → mixg-lm (hdr23) → escmix (hdr22) → holes
(hdr26) → pixbit (hdr25, pixbit2 subset/abort) → jlm (hdr24,
jlm2 fctx6 + hostcost adapt trials) → final min-selection.
Never-worse vs merge8 by min-selection, subject to the
state-perturbation class (bench-checked 0 losses everywhere
below; basis/kodak4 hooks save/restore mixg trial record,
g_mix_best_xf/len, g_mix_last_ext, g_k3_hdr3).

- **hostcost × jlm2 (both J/flat-art-1)**: stack, measured.
  Base jlm2 trial runs first (fctx6, DP FLAGLIT 0/PEN 350),
  hostcost adapt/K trials (6:16, 5:16, 6:32) reuse that plan.
  Flat-art-1 fast **351,742 hdr24** (merge8 358,052; hostcost
  alone 352,247; jlm2 alone 357,416 — combined beats either lane
  by 505 / 5,674), archive **351,703 hdr24** (merge8 358,053;
  hostcost 352,255; jlm2 357,366). Hostcost cj-slot trials spent
  0 fast + 6 archive (photo-ish archive 3, rejected, J improved
  125,836→122,436 but escmix 116,642 wins, as in lane; footage
  archive class), jlm-slot 3+3 (flat-art-1 only). 0 hostcost
  trials on Kodak either tier.
- **kodak4 × pattern-ctx × pattern-basis (all mixg/Kodak)**:
  pattern-ctx replaces the kodak3 base trial (ext130, flags8288,
  same count/passes — no extra trial, lane recommendation);
  kodak4 archive extras stay plain ext2/hdr27 min-selected
  candidates, so kodak4 lane gains survive whatever pattern does
  at those xf (flat-ui-12 archive **86,687 hdr27** exact lane
  size; helix archive kodak4 xf2 trial 62,591; Kodak archive
  held kodak4 trials 14). Basis is a separate archive trial
  after kodak3 at mixg-best xf, ext290 (256|32|2), K24/mode2/
  cross2/tile16 defaults = lane best t16k24x2. Renumber: ctx
  keeps ext128/hdr28; basis internal ext256/hdr29 (payload byte
  full at ext128, so hdr29 reconstructs the bit at decode).
- **Basis gate/defaults (integrator tightening, measured)**:
  lane tournament form was unmeasured and its code defaults
  (archive 2 xf × 4 passes, gate 3% in code vs 2% in lane
  RESULTS text) cost flat-art-13 archive enc_cpu 115.8 vs
  merge8 34.0 for a pixbit-rejected trial in the first merge9
  archive bench. Merge9 basis = measured isolation form
  (1 xf = mixg best, 2 passes) + gate mixg within 2% of cur
  best, n 64K–4M, **cur_best ≥2bpp** (fitted classes pay on the
  literal-heavy photo class; low-bpp flat class is pixbit/flat2
  territory — flat-art-13 0.42bpp basis trial 40,309 rejected by
  pixbit 38,928). Re-benched affected archive items: helix
  **59,629 hdr29** (passes4/2xf form was 59,568, enc_cpu 52.9 →
  44.2), flat-art-13 38,928 tie (enc_cpu 115.8 → 49.7; rest is
  pattern + 2 kodak4 trials). Fast tier basis excluded: lane
  fast form never screened, poor fast CPU economics; archive
  isolation was the measured form. Basis spend: corpus archive
  1 trial (helix, win), Kodak archive held gate 10/12, wins
  6/12 hdr29 — held+tournament never-worse measured, included.
- **pixbit2 gate**: merge8 tight gate unchanged (n≤4M, ≤0.5bpp,
  ≤1024 uniq); subset fast {51} / archive {51,50,249} + exact
  early-abort at updated cur_best (pattern/basis wins only
  tighten the abort threshold, exact by construction). Pixbit
  trials spent 9 fast + 27 archive (merge8 form would be 18 +
  45), winning sizes preserved exactly (flat-logo class,
  flat-art-13 38,928 both tiers, flat-logo-10 archive holes
  71,305 with all 3 pixbit trials aborting). 0 pixbit trials on
  Kodak.
- **Pattern-ctx corpus risk** (replacement): trials spent
  3 fast + 3 archive (helix, flat-art-13, flat-ui-12 — the
  k3-gate items). Helix fast **63,034 hdr28** exact lane size
  (−146 vs merge8); flat-art-13 pattern trial 40,396 archive
  beats plain k3 40,757, pixbit still wins; flat-ui-12 lm/
  kodak4 still win. No corpus loss from replacement.

## Full corpus bench (results.jsonl + edit.jsonl, PASS, never-worse vs merge8)

Merge8 baseline = published merge8 sizes (deterministic; ref
binary byte-identity in compat). Hash-exact, hostile decode.
Ties are size-identical to merge8 (file-byte-identical where the
winner path is untouched; pixbit2/basis-refactor paths are
size-neutral by lane compat + compat below).

| tier | items | merge9 | merge8 | diff | W/T/L | enc_cpu | merge8 enc_cpu | dec_cpu | merge8 dec |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| fast | 34 | **6,055,263** | 6,061,719 | **−6,456 (−0.11%)** | 2/32/0 | 556.7 | 524.5 | 18.51 | 17.82 |
| archive | 32 | **4,493,086** | 4,503,439 | **−10,353 (−0.23%)** | 3/29/0 | 1,271.2 | 1,152.1 | 13.79 | 12.10 |
| edit subset | 4 | 619,034 | 619,034 | 0 | 0/4/0 | 5.92 | 5.2 | 0.18 | 0.16 |

Fast wins: flat-art-1 351,742 hdr24 (−6,310), helix 63,034
hdr28 (−146). Archive wins: flat-art-1 351,703 hdr24 (−6,350),
helix **59,629 hdr29** (−2,913; basis fitted classes at xf2,
blob stored ~0.85KB counted), flat-ui-12 86,687 hdr27 (−1,090,
kodak4 xf2 clamp fix preserved). Cathedral six archive
**364,561** (merge8 367,474; −5.26% vs fm4 384,803); alpha-1..4
970,857 unchanged; screenshot-1 278,644/273,743 hdr26 unchanged.
Encode CPU 1.06× fast / 1.10× archive merge8 published
(hostcost flat-art trials, kodak4 plain-hedge + near-tie extras,
basis helix trial, pattern decode-side table; pixbit2 subset/
abort offsets part — flat-logo class trials halved). Decode CPU
1.04×/1.14× (hdr28/29 pattern compute on winning items, fctx6;
pixbit hdr25 decode ~15% faster per lane A/B). Cross-run CPU
variance on this VM is real; ratios indicative.

## Kodak (fast all-24 + archive held-out, aggregates only)

cjxl e9 from work-kodak (all-24 10,013,159; held 5,042,900;
tune 4,970,259 by subtraction). Tune = odd kodim, held-out =
even (kodak2/3 split; basis design was tune-4 isolation only,
held run once here in tournament form).

| split | merge9 | merge8 | vs merge8 | vs cjxl e9 | W/T/L vs merge8 |
|---|---:|---:|---:|---:|---|
| fast tune (12) | **4,962,125** | 4,967,220 | −5,095 (−0.10%) | −0.16% (ahead) | 10/2/0 |
| fast held-out (12) | **5,066,445** | 5,071,108 | −4,663 (−0.09%) | +0.47% | 10/2/0 |
| fast all 24 | **10,028,570** | 10,038,328 | −9,758 (−0.10%) | **+0.15%** (merge8 +0.25%) | 20/4/0 |
| archive held-out (12) | **5,033,998** | 5,058,761 | **−24,763 (−0.49%)** | **−0.18% (ahead)** (merge8 +0.31%) | 10/2/0 |

24/24 fast + 12/12 archive-held SHA-256 PASS hostile decode.
Fast per-item sizes identical to the pattern-ctx lane
(aggregate and winner shape hdr28 20/24, hdr22 4/24; rows local
only): replacement form costs zero extra trials, other lanes
spend 0 trials on Kodak fast. Fast enc_cpu 976.0, dec_cpu 68.27
(hdr28 decode price; lane measured ~+40% decode on hdr28 items).
Archive held: hdr29 basis wins 6/12, hdr28 pattern 3/12, hdr27
kodak4-plain 1/12, hdr22 escmix 2/12; basis gate spent 10/12,
pattern-ctx trials 10, kodak4 extra trials 14, hostcost/pixbit
0. Basis held generalization: isolation was −1.39% vs its own
passes2 host on tune-4; tournament held gain vs merge8 is
−0.49% aggregate including pattern/kodak4, and archive held
flips from +0.31% behind cjxl e9 to **−0.18% ahead** — the
first Kodak split ahead of cjxl at archive tier (fast tune was
already ahead; fast held/all still behind). Archive held
enc_cpu 2,223.7 (merge8-era kodak4 lane held 1,881.9 with
kodak4 only; basis trial + pattern/kodak4 hedge trials are the
price, ≈+18% over that), dec_cpu 39.81 (merge8 archive held
34.58 wall-era; basis/pattern decode).

## Honest gap status — Joshua's 5–10% over public best

**Not achieved on all fronts.** Archive corpus now **−0.51%
vs best-rival-per-item** (4,493,086 vs 4,516,130 merge6 rival
basis; merge8 −0.28%), fast ≈ −0.1% on the same approximate
basis (merge8 ≈ tied). Kodak natural photos: fast all-24
**+0.15% behind cjxl e9** (held +0.47%), archive held
**−0.18% ahead of cjxl e9**. Remaining holes vs fm4 (archive):
flat-art-1 351,703 vs 310,913 **+13.12%** (was +15.16% merge8,
still worst), screenshot-1 273,743 vs 242,698 **+12.79%**
(unchanged), helix 59,629 vs 55,135 **+8.15%** (was +13.43%;
basis is the first lane to move helix archive materially),
gradient 511 (+11.09%, 51 B). Fast: flat-art-1 +13.14%,
screenshot +14.81%, helix +14.32% (basis archive-only; fast
helix is pattern-only). 5–10% *ahead* holds on cathedral vs
fm4/cjxl/WebP, flat-ui vs cjxl/WebP, Kodak archive held vs cjxl
by 0.18% (not 5–10%); not vs fm4 as a class, not Kodak fast vs
cjxl, not flat-art/screenshot vs fm4. Binding constraints
unchanged in kind: J-host literal cost (hostcost+jlm2 took
flat-art-1 −1.77% archive, hole still double-digit), screenshot
idxres/token cost untouched by all six lanes, fast-tier photo
host (basis archive-only is now the obvious fast question, at
measured CPU cost).

## Compat / robustness

compat.py **47/47 PASS** (`compat.log`): plain and
HP_MERGE8-only byte-identical to merge8 ref on
cathedral-nave-mirror / alpha-photo / flat-shapes / photo-ish /
alpha-1 (fast, file bytes equal); merge9 headlines helix fast
63,034 hdr28, flat-logo-3 23,417 hdr25 both tiers, screenshot-1
archive 273,743 hdr26, flat-art-1 fast 351,742 hdr24, photo-ish
fast 117,033 hdr22, all hostile-env decode exact; basis
isolation photo-ish archive hdr29 zstd-blob 122,596 and raw-blob
(HP_PB_TMAP=0) 123,651 hostile decode exact; pattern-ctx
isolation hdr28 128,624 exact; deterministic re-encode;
hdr24-fctx6/hdr25/hdr26/hdr28/hdr29 in merge8 decoder no crash
(rc1 fctx6, rc0 others), truncation half/20B rc=1, mid bit-flip
rc=1 no crash (all five); HP_MERGE9 + all six lanes off =
merge8 bytes (photo-ish); HP_PATTERN_CTX=0 helix fast back to
63,180 hdr27; merge8 archive file decodes exact in merge9;
edit tier byte-identical to merge8 (flat-shapes, screenshot-1,
cathedral-nave-mirror, alpha-photo). Bench decode is likewise
hostile-env SHA-256 exact on all 66 corpus + 4 edit + 36 Kodak
rows. ASan/UBSan subset (`asan.py`, `asan.log`) **4/4 PASS**, zero
sanitizer reports: helix archive merge9 59,629 hdr29,
flat-logo-3 fast 23,417 hdr25, photo-ish basis isolation
122,596 hdr29, flat-shapes plain 325 hdr13 — encode + hostile
decode exact each. Regen re-run after all benches reproduced
generated md5s byte-identical (holopress6.c bab7981e…,
mixg.inc.c 50b35884…, pixbit.inc.c c4910d5f…, pattern.inc.c
d0f22d89…; `regen.log`).

## Files / reproducibility

```sh
cd ~/workspace/holopress/work-merge9
./regen.sh
python3 bench.py merge9-fast all 4 results.jsonl
python3 bench.py merge9-archive archive 4 results.jsonl
python3 bench.py merge9-edit flat-shapes,screenshot-1,cathedral-nave-mirror,alpha-photo 4 edit.jsonl
python3 bench_kodak.py kodak-fast.jsonl 4 "m9fast=hp6merge9::HP_MERGE9=1,HP_TIER=fast" -- kodak
python3 bench_kodak.py kodak-archive-held.jsonl 4 "m9arch=hp6merge9::HP_MERGE9=1,HP_TIER=archive" -- held
python3 compat.py
python3 analyze.py
```

Data: `results.jsonl` (66 rows), `edit.jsonl` (4),
`kodak-fast.jsonl` (24, local only), `kodak-archive-held.jsonl`
(12, local only), `fix.jsonl` (basis-gate re-bench helix/
flat-art-13 archive, rows folded into results.jsonl),
`results-prebasisgate.jsonl` (first archive bench, superseded
helix/flat-art-13 rows), bench/compat/regen logs. Corpus:
`../work-cjxl2/corpus/*.rgba` + `../work-flat2/corpus.py`;
Kodak read in place from `../work-kodak/kodak`. Candidate only;
install/site/merge-to-mainline remain Joshua's go. Note:
work-bitmix also used hdr28 in its lane; merge9 hdr28 is
pattern-ctx — a future bitmix merge must renumber. Next levers
(only with his go): basis fast-tier form at measured CPU,
basis+pattern-ctx combined trial (ext384), hostcost plan-rebuild
trial (~1.9KB probe gap), screenshot host cost.
