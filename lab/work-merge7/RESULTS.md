# HoloPress merge7 — escmix (hdr22) + longmatch (hdr23) + kodak2 + cpugate (work-merge7, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate
only, no mainline install, no site push. Base = merge6 candidate
(`base.c` + `*.inc.c.orig` pristine merge6, md5s in work-merge6
RESULTS, REPORT 2026-12-30j). Lanes merged: work-esc-mix (hdr22
extra-only mixer wrapper, profile 59), work-longmatch (flat2-lm
vars 121/124 + mixg-lm; lane hdr22 **renumbered hdr23**, collision
with escmix), work-kodak2 (photo ctx25/29/42 + feat2=7/ridge60/
3-pass extra prep, hdr17 payload), work-cpugate (encoder trial-
spend gates, no format change). Candidate = chained asserted
patches (escmix.patch → kodak2 ×5 → patch_lm.py → patch_cpugate.py
stacking-adapted → patch_merge7.py wiring), atomic writes,
`./regen.sh` regenerates + builds `hp6merge7` and `hp6merge6-ref`.
Generated md5s: holopress6.c 6104488f…, escmix.inc.c 18eae064…
(= lane), cascade.inc.c 94487d52…, cath.inc.c 69e173ee… (= esc
lane), fitpred.inc.c cfdd79db… (= esc lane), photo.inc.c
f87c7d4c…, vs2.inc.c 45a158c4… (= cpugate lane), flat2.inc.c
f8846e5f… (= merge6), mixg.inc.c d1a60c8d…. Ideas only, clean-room
integer; no PAQ/fm4/libjxl/AGPL/GPL code, no Grok code run. Every
size is a real run, SHA-256 exact RGBA PASS incl. hidden RGB under
alpha=0, decode under hostile env. Encode CPU is per-child
user+sys rusage; wall is contended upper bound (shared VM).
Kodak images were read in place, not copied/redistributed;
aggregates only here, per-item rows stay in local `kodak-*.jsonl`
(not pushed).

Build: `gcc -O3 -march=native -o hp6merge7 holopress6.c -l:libzstd.so.1 -lm -lpthread` (or `./regen.sh`).

## Env (exact)

- **All lanes: `HP_MERGE7=1 HP_TIER=archive|fast|edit`** (implies
  HP_MERGE6=1 → merge5… + HP_ESCMIX/HP_LONGMATCH/HP_KODAK2/
  HP_CPUGATE=1, unless explicitly set; explicit off wins, e.g.
  `HP_CPUGATE=0` keeps the other three lanes).
- **Plain and `HP_MERGE6=1`-only encode byte-identical to merge6**
  (compat below; every lane is env-gated, cpugate/kodak2/esc/lm
  code inert without its env).
- Lane alone: `HP_MERGE6=1` + `HP_ESCMIX=1` / `HP_LONGMATCH=1` /
  `HP_KODAK2=1` / `HP_CPUGATE=1` (lane RESULTS reproduce except
  where overlaps below say otherwise).
- Edit tier: esc/lm/kodak2 excluded; edit subset byte-identical
  to merge6 (cpugate spend gates only).
- Env-gated scout only, never default: HP_LANES, HP_GMIX,
  HP_SEARCH_PRUNE, HP_ESCMIX_HOSTS/FULL, HP_LM_* knobs,
  HP_CPUGATE_<NAME>=0 ablations (lane docs).

## Overlaps resolved

Tournament order: flat2 pool (incl. lm vars 121/124 → hdr23) → …
→ fitpred → photo (kodak2) → mixg (hdr21) → **mixg-lm (hdr23) →
search (cpugate-skipped when mixg on, 0 trials spent) → escmix
(hdr22 host re-run)** → final min-selection.

1. **hdr22 collision**: escmix keeps hdr22 `[host][profile][payload]`;
   longmatch renumbered **hdr23** `[subformat][payload]`, hdr[8]=1
   guard kept both. Ship decoder with encoder (compat: both in
   merge6 decoder rc=0/1 no crash, wrong pixels possible — do not
   emit to old decoders).
2. **escmix × longmatch**: esc flat2 host is skipped when the flat2
   pool winner is an lm var (≥121) — host13 decode cannot do
   per-pixel MTF/rect patches. Screenshot-1 therefore keeps the
   lm win exact (fast 279,516 / archive 274,093 hdr23); esc's
   screenshot gain (−309/−340 on the merge6 flat2 host) is subsumed.
3. **escmix × kodak2 stack**: esc re-runs the kodak2 photo host, so
   gains add: photo-ish fast 117,916 → kodak2 117,122 → **117,033**
   hdr22; footage-1 fast 263,063 → 262,483 → **262,343**;
   footage-3 fast 145,077 → 143,974 → **143,967**. Archive:
   footage-1 262,933 → **262,224**, footage-3 144,469 → **143,764**,
   photo-ish 116,727 → **116,642** (esc lane exact, kodak2 ties).
4. **cpugate × longmatch (measured, accepted)**: cpugate GGATE
   skips Mode G on >1MP items whose cap64 scout loses, leaving
   ansG a sentinel, so mixg/mixg-lm gates stay shut there
   (flat2-lm in the pool is unaffected). Flat-art-1 fast therefore
   ties merge6 **363,130** hdr16 instead of the lm lane's 362,634
   (its mixg-lm trial also needs mixg's best-xf, skipped by the
   cpugate MIXG 12% gate; with xf0 it measured 364,420, rejected).
   A cap64-proxy lm gate was tried in smoke and reverted:
   screenshot-1 fast CPU 21.3 → 69.0 for no bytes. `HP_CPUGATE=0`
   recovers 362,634 (compat-checked). Archive flat-art-1 ties
   either way (cjxl 359,522 wins, lm candidate 361,670 rejected).
5. **cpugate × kodak2/escmix**: cpugate PHOTO sample gate
   (f 1.35), MIXG 12% gate, CJXL scout thresholds and sequential
   trial stops were tuned on merge6; Kodak aggregate check below
   is the held-out test. On corpus no merge6/kodak2/esc winner is
   skipped (never-worse, file-identical ties).
6. **search**: cpugate SEARCH gate skips it whenever mixg is on
   (merge6: subsumed, 0 wins); `HP_SEARCH=1` explicit still runs.

## Full corpus bench (results.jsonl + edit.jsonl, 70/70 PASS, never-worse vs merge6)

Merge6 baseline = published merge6 sizes (deterministic; ref
binary byte-identity spot-checked in compat). Hash-exact,
hostile decode. Ties are file-byte-identical to merge6
(25 fast + 25 archive + 4 edit).

| tier | items | merge7 | merge6 | diff | W/T/L | enc_cpu | merge6 enc_cpu | dec_cpu |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| fast | 34 | **6,076,031** | 6,088,816 | **−12,785 (−0.21%)** | 9/25/0 | 443.5 | 490.8 | 11.54 |
| archive | 32 | **4,512,450** | 4,521,766 | **−9,316 (−0.21%)** | 7/25/0 | 940.1 | 1,750.1 | 7.89 |
| edit subset | 4 | 619,034 | 619,034 | 0 | 0/4/0 | 5.0 | 5.4 | 0.15 |

Fast wins: screenshot-1 279,516 hdr23 (−4,879), flat-ui-12
90,957 hdr23 (−4,853), footage-3 143,967 hdr22 (−1,110),
photo-ish 117,033 hdr22 (−883), footage-1 262,343 hdr22 (−720),
flat-art-13 41,267 hdr23 (−183), flat-logo-10 72,425 hdr22
(−83), helix 63,255 hdr23 (−66), flat-logo-3 26,132 hdr22 (−8).
Archive wins: screenshot-1 274,093 hdr23 (−6,977), flat-ui-12
87,777 hdr23 (−810), footage-1 262,224 hdr22 (−709), footage-3
143,764 hdr22 (−705), photo-ish 116,642 hdr22 (−85),
flat-logo-3 25,756 / flat-logo-10 71,613 hdr22 (−15 each).
Cathedral six archive 367,474 unchanged (−4.50% vs fm4 384,803);
alpha-1..4 970,857 unchanged. Encode CPU: fast 0.90× and archive
0.54× merge6 published — cpugate's savings (295.6 / 689.2 alone)
partly spent back on lm/esc/kodak2 trials (flat-ui-12 archive
143.1, fast 86.3, winner-path mixg+lm; cathedral archive ~28–33
each on lm loser trials). Decode CPU ~merge6 (11.54 vs 11.12
fast, 7.89 vs 7.75 archive; hdr22 mixer decode is per-bit).
Cross-run CPU variance on this VM is real; ratios indicative.

## Kodak aggregate check (cpugate thresholds, held-out)

Kodak fast, tournament, aggregates only (cjxl e9 from work-kodak;
tune = odd kodim, held-out = even, kodak2 split):

| split | merge7-fast | kodak2 lane | merge6-fast | merge7 vs cjxl |
|---|---:|---:|---:|---:|
| tune (12) | **4,998,814** | 4,999,521 | 5,001,359 | +0.57% |
| held-out (12) | **5,092,591** | 5,094,017 | 5,094,845 | +0.99% |
| all 24 | **10,091,405** | 10,093,538 | 10,096,204 | **+0.78%** |

24/24 SHA-256 PASS hostile decode. Merge7 beats the kodak2 lane
by −2,133 (esc-photo stack on photo-winner items) and merge6 by
−4,799; 10/24 beat cjxl e9, worst item gap +4.17% (0/24 above
5%). Cpugate ablation `HP_CPUGATE=0` (same lanes, gates off): fast
sizes **identical 24/24** (aggregate 10,091,405 both; wall sum
1,771.5 vs 1,976.2 contended) — MIXG 12% / PHOTO f1.35 / MODES /
CJXL-fast gates skip no Kodak winner. Archive held-out (12):
merge7-archive **5,075,176** (+0.64% vs cjxl held 5,042,900;
fast held 5,092,591), 12/12 PASS; `HP_CPUGATE=0` archive
ablation sizes **identical 12/12** (aggregate 5,075,176 both;
wall sum 4,951.4 vs 4,511.1 contended, no CPU claim) — the CJXL
archive 1.70 scout threshold and the other archive gates skip
no held-out Kodak winner.

## Honest gap status — Joshua's 5–10% over public best

**Not achieved on all fronts.** Archive corpus now **−0.08% vs
best-rival-per-item** (4,512,450 vs 4,516,130, merge6 RESULTS
rival basis; merge6 was +0.12%), fast ≈ +0.22% on the same basis.
Kodak natural photos **+0.78% behind cjxl e9** (merge5 +2.89%,
merge6-fast +0.83% implied by kodak2 table). Remaining holes vs
fm4 (archive): flat-art-1 359,522 vs 310,913 **+15.63%**
(unchanged, worst), helix 62,542 vs 55,135 **+13.43%**
(unchanged archive), screenshot-1 274,093 vs 242,698 **+12.94%**
(was +15.81%; lm closed a fifth of the gap), gradient 511
(+11.09%, 51 B). Fast: flat-art-1 +16.79%, screenshot +15.17%,
helix +14.73%. Every double-digit hole is still fm4's bit-level
context mixing on long-range exact structure; esc-mix proved the
entropy layer is not the lever (−340 B of a 38k gap), lm proved
match coverage is not binding (91%/77%/65% greedy coverage) —
token/distance coding cost in the host is. Next lever is
long-match inside Mode J (flat-art-1's winner) / a pixel-bit
context mode for screenshot/flat-art, and mixg-vs-cjxl predictor
work on Kodak hdr21 items. 5–10% *ahead* holds on cathedral vs
cjxl/WebP and flat-ui vs cjxl/WebP; not vs fm4 as a class, not
Kodak vs cjxl.

## Compat / robustness

compat.py **33/33 PASS**: plain and HP_MERGE6-only byte-identical
to merge6 ref on mirror/alpha-photo/flat-shapes/photo-ish/alpha-1
(fast, file bytes equal); merge7 headlines screenshot-1 fast
279,516 hdr23, flat-art-1 fast 363,130 hdr16, helix fast 63,255
hdr23, photo-ish fast 117,033 hdr22, flat-logo-3 fast 26,132
hdr22, helix archive 62,542 hdr21, flat-art-13 archive 40,920
hdr21 all hostile-env decode exact; deterministic re-encode;
hdr22 and hdr23 in merge6 decoder rc=0 no crash (hdr[8]=1 guard —
ship decoder with encoder); truncation half/20B rc=1 both,
mid bit-flip rc=0/1 no crash; HP_MERGE7 + all lanes off =
merge6 bytes exact; HP_CPUGATE=0 flat-art-1 fast 362,634 hdr23
(lm win recovered); merge6 archive hdr19 file decodes exact in
merge7; edit subset byte-identical merge6 4/4.
ASan/UBSan (-fno-sanitize-recover=all, detect_leaks=0)
encode+decode exact 4/4, zero sanitizer reports: helix fast
hdr23 63,255, flat-logo-3 hdr22 26,132, photo-ish hdr22 117,033
(kodak2+escmix stack; kodak2 lane ASan was not run, now covered),
flat-shapes hdr13 325. Regen byte-identical (md5 check).

## Caveats / next

- Candidate only; install/site still Joshua's go. Ship decoder
  with encoder (hdr22 escmix + hdr23 longmatch + photo
  ctx25/29/42/feat2=7 are new; merge6 decoder no-crash per
  compat, pixels not guaranteed).
- Encode CPU is the price of the size lanes: archive 940.1 is
  1.36× cpugate-alone 689.2 (still 0.54× merge6). Next CPU lever:
  lm gate/trial cost on cathedral-class losers, flat-ui winner
  path, esc photo re-run repeating the kodak2 extra prep.
- Corpus-fit risk stands for cpugate gates (CJXL archive 1.70
  thinnest) and now also covers the GGATE×lm interaction above:
  a held-out >1MP flat-art-class image forfeits its mixg-lm win
  under HP_CPUGATE. Kodak check above is the measured bound.
- Kodak images are not in this candidate or the lab push
  (aggregates only; `kodak-*.jsonl` local only).

## Reproduce

```sh
cd ~/workspace/holopress/work-merge7
./regen.sh
python3 bench.py "merge7-fast" all 4 results.jsonl
python3 bench.py "merge7-archive" archive 4 results.jsonl
python3 bench.py "merge7-edit" "flat-shapes,screenshot-1,cathedral-nave-mirror,alpha-photo" 4 edit.jsonl
python3 analyze.py
python3 bench_kodak.py kodak-fast.jsonl 4 "m7fast=hp6merge7::HP_MERGE7=1,HP_TIER=fast" "m7fast-nocpu=hp6merge7::HP_MERGE7=1,HP_CPUGATE=0,HP_TIER=fast" -- kodak
python3 compat.py
```
Data: `results.jsonl` (66 rows), `edit.jsonl` (4), `smoke.jsonl`
(10), `compat.log`. Corpus: `../work-cjxl2/corpus/*.rgba` +
`../work-flat2/corpus.py` (34 fast / 32 archive). fm4 bytes from
work-kodak RESULTS (screenshot 242,698 / flat-art-1 310,913 /
helix 55,135, fm4 L4).
