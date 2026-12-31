# HoloPress merge8 — jlm (hdr24) + pixbit (hdr25) + holes (hdr26) + kodak3 (hdr27) (work-merge8, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate
only, no mainline install, no site push. Base = merge7 candidate
(`base.c` + `*.inc.c.orig` pristine merge7, md5s in work-merge7
RESULTS, REPORT 2026-12-31k). Lanes merged: work-jlm (long-match
inside Mode J, hdr24), work-pixbit (pixel-bit context mode,
hdr25), work-holes (delta/mirror/shear rect-copy patches in
flat2 host, hdr26), work-kodak3 (WP18/19 tile predictors in
mixg, hdr27). Candidate = chained asserted patches
(patch_kodak3.py → patch_holes.py → patch_pixbit.py →
patch_jlm.py → patch_merge8.py wiring), atomic writes,
`./regen.sh` regenerates byte-identical + builds `hp6merge8`
and `hp6merge7-ref`. Generated md5s: holopress6.c fe2c1369…,
mixg.inc.c 0ea6f05b… (= kodak3 lane), pixbit.inc.c f40baaa0…
(= pixbit lane), holes.inc.c c835422d… (= holes lane), all
other `*.inc.c` = merge7. Lane patch adaptations, minimal and
in the patch headers: patch_holes.py/patch_jlm.py apply in
place to holopress6.c in the chain (lane originals read
pristine base.c / holopress6.c.orig). Ideas only, clean-room
integer; no PAQ/fm4/libjxl/AGPL/GPL code, no Grok code run.
Every size is a real run, SHA-256 exact RGBA PASS incl. hidden
RGB under alpha=0, decode under hostile env. Encode CPU is
per-child user+sys rusage; wall is contended upper bound
(shared VM). Kodak images were read in place, not
copied/redistributed; aggregates only here, per-item rows stay
in local `kodak-*.jsonl` (not pushed).

Build: `gcc -O3 -march=native -o hp6merge8 holopress6.c -l:libzstd.so.1 -lm -lpthread` (or `./regen.sh`).

## Env (exact)

- **All lanes: `HP_MERGE8=1 HP_TIER=archive|fast|edit`**
  (implies HP_MERGE7=1 → merge7… + HP_JLM/HP_PIXBIT/HP_HOLES/
  HP_KODAK3=1, unless explicitly set; explicit off wins, e.g.
  `HP_PIXBIT=0` keeps the other three lanes).
- **Plain and `HP_MERGE7=1`-only encode byte-identical to
  merge7** (compat below; every lane is env-gated and inert
  without its env).
- Lane alone: `HP_MERGE7=1` + `HP_JLM=1` / `HP_PIXBIT=1` /
  `HP_HOLES=1` / `HP_KODAK3=1` (lane RESULTS reproduce except
  where overlaps/wiring below say otherwise: jlm delta default
  off, pixbit gate tightened, kodak3 state save/restore).
- Edit tier: all four lanes excluded; edit subset
  byte-identical to merge7.
- Env-gated scout only, never default: lane knobs (HP_JLM_*,
  HP_PIXBIT_CFG/MASK/FORCE, HP_HOLES_*, HP_KODAK3_EXT/PASSES/
  FLAGS/XF), HP_PIXBIT_MAXUNIQ/DEN/MAXN gate knobs.

## Wiring changes vs lanes (measured)

1. **JLM delta default OFF** (lane RESULTS: delta-on 358,120
   vs exact-only 358,053 flat-art-1 archive, +67 B). Verified:
   merge8 archive **358,053 hdr24**, fast **358,052 hdr24**
   (delta-on lane fast was 358,116); `HP_JLM_DELTA=1` still
   gives 358,120 archive exact (compat). Decoder handles both.
2. **Pixbit gate tightened.** Lane gate (winner ≤4bpp fast /
   ≤6bpp archive) spent full mixer trials on every lane loser.
   Merge8 gate: n≤4M, cur_best ≤0.5bpp, ≤1024 unique colors
   (early-exit count; HP_PIXBIT_FORCE bypasses). Measured
   basis (lane bench + merge8 probe of the un-benched
   flat-logo class, `../work-pixbit/probe-merge8.jsonl`):
   winners flat-logo-3/5/7/8/10/11 + flat-logo-alpha-2
   (uniq ≤293, ≤0.18bpp) and flat-art-13 (uniq 908, 0.43bpp,
   pixbit 38,928); losers excluded screenshot-1 (uniq 396 but
   0.89bpp), flat-logo-alpha-4 (uniq 256, 0.58bpp, cand
   442,437), flat-ui-12 (uniq 4,412, cand 97,717),
   helix/mirror/photo-ish/flat-art-1/gradient/alpha-photo
   (uniq or bpp), flat-logo-alpha-1 (24MP, n cap). Only
   gated-in loser on corpus is flat-shapes (uniq 2, cand 337
   vs 325, small n). Pixbit trials spent: 9 fast + 9 archive,
   8/7 wins; 0 on Kodak. Note the lane headline undersold
   pixbit: it wins the whole flat-logo class + flat-art-13,
   not only flat-logo-3 — still kill as fm4-hole closer
   (flat-art/screenshot/helix unchanged by pixbit).
3. **Kodak3 state save/restore (bug found by bench, fixed).**
   k3_encode re-runs mix_encode and overwrote
   g_mix_best_xf/g_mix_len that downstream longmatch reads:
   flat-ui-12 archive mixg best xf2, k3 trial xf0, lm then ran
   xf0 (92,323) instead of xf2 (87,777) = **+810 loss vs
   merge7** in the first merge8 bench. patch_merge8 saves/
   restores both around the k3 trial; re-benched affected
   items (helix/flat-art-13/flat-ui-12, both tiers): flat-ui-12
   archive back to **87,777 hdr23 tie**, others unchanged.
   Never-worse restored (W/T/L below).

## Overlaps resolved

Tournament order: … → mixg (hdr21) → **kodak3 (hdr27)** →
mixg-lm (hdr23) → search (cpugate-skipped) → escmix (hdr22) →
**holes (hdr26) → pixbit (hdr25) → jlm (hdr24)** → final
min-selection. Never-worse vs merge7 by min-selection, subject
to the state-perturbation class above (bench-checked 0 losses).

- **kodak3 × longmatch/escmix**: k3 candidate is in `cand`
  before lm; lm still runs on mixg's best xf (fix above).
  Helix fast: mixg 63,321 → k3 **63,180 hdr27** beats lm
  63,255 (new overlap win, −75 vs merge7); helix archive k3
  trial 62,649 loses to mixg 62,542 tie. Flat-ui-12 fast k3
  93,675, lm 90,957 tie; archive k3 89,708, lm 87,777 tie.
  Flat-art-13 k3 41,009/40,757, pixbit 38,928 wins both tiers.
  Escmix after a k3 win: winner=27, no esc host re-run
  (flat2 host only if within 0.3%, unchanged rule).
- **holes × pixbit**: holes first. Screenshot-1 holes
  278,644/273,743 exact lane sizes; pixbit gate then skips
  (0.89bpp). Flat-logo-10 archive holes 71,305 wins, pixbit
  trial spent and rejected (cand ≥72,046 class); fast pixbit
  72,046 wins (holes cand rejected, lane measure).
  Flat-logo-3 holes cand rejected, pixbit 23,417 wins.
- **jlm × holes/pixbit**: jlm last, gate on updated cur_best.
  Flat-art-1: holes gate-skips (flat2 host far behind), pixbit
  gate-skips (uniq 69,833), jlm wins both tiers. Screenshot:
  jlm gate skips (J host far behind holes winner). JLM trials
  spent on corpus: 1 fast + 1 archive (flat-art-1 only);
  0 on Kodak.
- **kodak3 × corpus classes**: k3 trials spent 3 fast + 3
  archive (helix, flat-art-13, flat-ui-12 — the mixg-near
  items); cathedral archive ties untouched (mixg >2% behind
  cath winner, gate skips), cathedral six archive 367,474
  unchanged.

## Full corpus bench (results.jsonl + edit.jsonl, 70/70 PASS, never-worse vs merge7)

Merge7 baseline = published merge7 sizes (deterministic; ref
binary byte-identity spot-checked in compat). Hash-exact,
hostile decode. Ties are file-byte-identical to merge7
(23 fast + 22 archive + 4 edit).

| tier | items | merge8 | merge7 | diff | W/T/L | enc_cpu | merge7 enc_cpu | dec_cpu |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| fast | 34 | **6,061,719** | 6,076,031 | **−14,312 (−0.24%)** | 11/23/0 | 524.5 | 443.5 | 17.82 |
| archive | 32 | **4,503,439** | 4,512,450 | **−9,011 (−0.20%)** | 10/22/0 | 1,152.1 | 940.1 | 12.10 |
| edit subset | 4 | 619,034 | 619,034 | 0 | 0/4/0 | 5.2 | 5.0 | 0.16 |

Fast wins: flat-art-1 358,052 hdr24 (−5,078), flat-logo-3
23,417 hdr25 (−2,715), flat-art-13 38,928 hdr25 (−2,339),
flat-logo-11 9,894 (−1,185), flat-logo-7 8,725 (−1,139),
screenshot-1 278,644 hdr26 (−872), flat-logo-10 72,046
(−379), flat-logo-5 4,706 (−237), flat-logo-8 3,415 (−201),
flat-logo-alpha-2 12,896 (−92), helix 63,180 hdr27 (−75).
Archive wins: flat-logo-3 23,417 (−2,339), flat-art-13
38,928 (−1,992), flat-art-1 358,053 hdr24 (−1,469),
flat-logo-7 8,725 (−886), flat-logo-11 9,719 (−857),
flat-logo-alpha-2 12,578 (−377), screenshot-1 273,743 hdr26
(−350), flat-logo-10 71,305 hdr26 (−308), flat-logo-5 4,664
(−229), flat-logo-8 3,351 (−204). Cathedral six archive
367,474 unchanged (−4.50% vs fm4 384,803); alpha-1..4
970,857 unchanged. Encode CPU 1.18× fast / 1.23× archive
merge7 published (jlm flat-art trial, pixbit gated trials,
holes trials, k3 trials on 3+3 corpus items; flat-ui-12
archive 183.6 is the worst item). Decode CPU 1.54×/1.53× —
pixbit hdr25 per-bit decode on 8/7 winning items is the
price (lane measure ~20× merge7 decode on that class);
non-pixbit items decode ≈merge7. Cross-run CPU variance on
this VM is real; ratios indicative.

## Kodak (fast all-24 + archive held-out, aggregates only)

cjxl e9 from work-kodak (all-24 10,013,159; held 5,042,900).
Tune = odd kodim, held-out = even (kodak2/kodak3 split).

| split | merge8 | merge7 | kodak3 lane | vs cjxl e9 |
|---|---:|---:|---:|---:|
| fast tune (12) | **4,967,220** | 4,998,814 | 4,967,220 | −0.06% |
| fast held-out (12) | **5,071,108** | 5,092,591 | 5,071,108 | +0.56% |
| fast all 24 | **10,038,328** | 10,091,405 | 10,038,328 | **+0.25%** |
| archive held-out (12) | **5,058,761** | 5,075,176 | not run | **+0.31%** |

24/24 fast + 12/12 archive-held SHA-256 PASS hostile decode.
Fast per-item sizes identical to the kodak3 lane (aggregate
and every row; rows local only): jlm/pixbit/holes gates spend
0 trials on Kodak, hdr27 wins 20/24, hdr22 esc-photo 4/24.
Archive held-out is new (kodak3 lane did not run archive):
hdr27 wins 8/12, mixg hdr21 2/12 (k3 archive trial at xf0
loses to mixg archive best-xf there), hdr22 2/12; −16,415 vs
merge7 archive held, +0.31% vs cjxl held (fast held +0.56%).

## Honest gap status — Joshua's 5–10% over public best

**Not achieved on all fronts.** Archive corpus now **−0.28%
vs best-rival-per-item** (4,503,439 vs 4,516,130 merge6 rival
basis; merge7 −0.08%), fast ≈ tied on the same basis (merge7
≈+0.22%, merge8 −14,312). Kodak natural photos **+0.25%
behind cjxl e9 fast all-24** (held +0.56%, archive held
+0.31%; merge5 +2.89% → merge7 +0.78% → merge8 +0.25%).
Remaining holes vs fm4 (archive): flat-art-1 358,053 vs
310,913 **+15.16%** (was +15.63%, still worst), helix 62,542
vs 55,135 **+13.43%** (unchanged archive; fast 63,180
+14.59%), screenshot-1 273,743 vs 242,698 **+12.79%** (was
+12.94%), gradient 511 (+11.09%, 51 B). Fast: flat-art-1
+15.16%, screenshot +14.81%, helix +14.59%. All four lanes
landed their measured wins and none closes a double-digit
fm4 hole: token/literal coding cost in the host is still the
binding constraint (jlm flag cost ~40% of overhead, pixbit
token+literal entropy, holes expensive-px coverage, kodak3
WP tile gain ~0.5% on Kodak). 5–10% *ahead* holds on
cathedral vs fm4/cjxl/WebP, flat-ui vs cjxl/WebP, flat-logo
class vs merge7; not vs fm4 as a class, not Kodak vs cjxl.

## Compat / robustness

compat.py **43/43 PASS**: plain and HP_MERGE7-only
byte-identical to merge7 ref on mirror/alpha-photo/flat-shapes/
photo-ish/alpha-1 (fast, file bytes equal); merge8 headlines
flat-art-1 fast 358,052 / archive 358,053 hdr24, screenshot-1
fast 278,644 / archive 273,743 hdr26, flat-logo-3 23,417
hdr25 both tiers, helix fast 63,180 hdr27, photo-ish fast
117,033 hdr22 all hostile-env decode exact; HP_JLM_DELTA=1
flat-art-1 archive 358,120 hdr24 exact; deterministic
re-encode; hdr24/25/26/27 in merge7 decoder rc=0 no crash
(hdr[8]=1 guard — ship decoder with encoder), truncation
half/20B rc=1 all four, mid bit-flip rc=1 no crash;
HP_MERGE8 + all lanes off = merge7 bytes exact; HP_PIXBIT=0
flat-logo-3 fast 26,132 hdr22; merge7 archive hdr19 file
decodes exact in merge8; edit subset byte-identical merge7 4/4.
ASan/UBSan (-fno-sanitize-recover=all, detect_leaks=0)
encode+decode exact 4/4, zero sanitizer reports: flat-art-1
fast hdr24 358,052 (jlm lane had not run ASan, now covered),
flat-logo-3 hdr25 23,417, screenshot-1 hdr26 278,644, helix
hdr27 63,180. Regen byte-identical (md5 check).

## Caveats / next

- Candidate only; install/site still Joshua's go. Ship decoder
  with encoder (hdr24/25/26/27 new; merge7 decoder no-crash
  per compat, pixels not guaranteed).
- Encode CPU up 1.18–1.23×, decode up ~1.5× (pixbit class).
  Next CPU levers: pixbit archive cfg trim (cfg51 won every
  probe/lane row; archive extra cfgs bought only logo-11
  −175 / logo-5 −42 / logo-8 −64 / alpha-2 −318 archive),
  jlm truecost-pass reuse, k3 archive xf (trial at mixg
  best-xf incl. xf2 instead of xf0-only — 2/12 held archive
  items kept hdr21), holes trial on logo class.
- Corpus-fit risk: pixbit gate thresholds (uniq 1024 /
  0.5bpp / 4MP) and jlm PEN/gate are tuned on corpus items;
  held-out flat-logo/flat-art items are the test. Kodak is the
  measured bound for k3 (held generalizes) and for the other
  gates (0 trials spent, 0 losses).
- Kodak images are not in this candidate or the lab push
  (aggregates only; `kodak-*.jsonl` local only).

## Reproduce

```sh
cd ~/workspace/holopress/work-merge8
./regen.sh
python3 bench.py "merge8-fast" all 4 results.jsonl
python3 bench.py "merge8-archive" archive 4 results.jsonl
python3 bench.py "merge8-edit" "flat-shapes,screenshot-1,cathedral-nave-mirror,alpha-photo" 4 edit.jsonl
python3 analyze.py
python3 bench_kodak.py kodak-fast.jsonl 4 "m8fast=hp6merge8::HP_MERGE8=1,HP_TIER=fast" -- kodak
python3 bench_kodak.py kodak-archive-held.jsonl 4 "m8arch=hp6merge8::HP_MERGE8=1,HP_TIER=archive" -- held
python3 compat.py
gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o hp6merge8-asan holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 asan.py
```
Data: `results.jsonl` (66 rows), `edit.jsonl` (4), `smoke.jsonl`
(16), `fix.jsonl` (6, kodak3-state-fix re-bench merged into
results), `compat.log`, `asan.log`, `regen.log`. Corpus:
`../work-cjxl2/corpus/*.rgba` + `../work-flat2/corpus.py`
(34 fast / 32 archive). fm4 bytes from work-kodak RESULTS
(screenshot 242,698 / flat-art-1 310,913 / helix 55,135,
fm4 L4).
