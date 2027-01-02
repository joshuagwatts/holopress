# HoloPress merge16 candidate (held-out fixes integration)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: no install,
no site change. Base merge15 (archive 4,344,545 / fast 5,967,301).
Tuning on held-out DEV split only; ONE test-split run at the end
(archive first-10/class 70 + fast gradient/photo/alpha 180).

## Integration

`patch_merge16.py` (regen.sh restores pristine merge15 copies):
timeoutfix -> gradfix -> photoalpha -> merge16 deltas.

- **Timeoutfix esc registry fix, always on** (no format change):
  stale prob-base registry entries cleared before every escmix
  host trial/decode + overlap eviction on register. Fixes the
  undecodable hdr22 file class (gradient-test-024 fast in the
  timeoutfix lane; fixed files decode with merge15 decoder).
- **Gradfix hdr39**: smooth-gradient fitted-stencil trials,
  scout-gated, exact abort, min-selected.
- **Photoalpha, route renumbered hdr39 -> hdr40**: archive bitmix
  cfg-stack/perturbation trials, fitpred const-alpha trial, fast
  mixg adapt trials, alpha-route hdr40 (fast). Min-selected.
- **HP_MERGE16=1** implies HP_GRADFIX=1 + HP_PHOTOALPHA=1 +
  HP_MERGE15=1 (explicit lane env wins). HP_TIMEOUTFIX=1
  (budget/scout/proj-abort) stays opt-in and implies merge15;
  combined merge16+timeoutfix (`merge16tf`) budget-gates the
  appended trials (gradfix scout-pass exempt) with a dev-tuned
  budget allowance. Merge16 alone is the size tournament:
  never-worse vs merge15 by construction modulo the esc fix
  (which can change bytes where the bug bit).

Timeoutfix dev bench finished in its lane (`timeoutfix-RESULTS.md`,
`timeoutfix-bench-v6.jsonl`): 18 dev x archive/fast, 36/36 hash;
archive 810,719 vs merge15 825,077 (-1.74%, enc_cpu 183.4 vs
428.9), fast 840,743 vs 838,235 (+0.30%, enc_cpu 47.6 vs 62.9).


## Dev bench (13 items x archive/fast x merge16/merge16tf, 52/52 hash)

Items: photo/alpha/gradient x3, flat/screenshot/texture/palette
x1 (dev split only). Merge15 refs from lane benches (gradient-dev-002
archive ref not in lanes; its merge15-fast 38,716 was hash-FAIL,
merge16 hash-exact). Hostile-env decode, per-child CPU.

| variant | size 13 | vs merge15 | W/T/L | geo | enc_cpu | dec_cpu |
|---|---:|---:|---|---:|---:|---:|
| merge16-archive | 480,074 | -36,676 (n=12) | 8/4/0 | 0.9075 | 296.9 | 5.04 |
| merge16tf-archive | 480,566 | -36,184 (n=12) | 8/1/3 | 0.9094 | 211.2 | 5.82 |
| merge16-fast | 488,292 | -65,306 (n=13) | 8/5/0 | 0.8337 | 82.0 | 2.79 |
| merge16tf-fast | 488,649 | -64,949 (n=13) | 8/5/0 | 0.8343 | 55.8 | 3.13 |

Lane wins retained in integration: gradient hdr39 (dev-000
12,924 both tiers vs merge15 33,999; dev-001 78,997 vs 93,477/
93,904; dev-002 12,123 archive), photoalpha archive stack
(photo-000 53,122, 024 27,579, 048 42,433; alpha-000 30,960,
002 32,783, 004 24,863), alpha-route hdr40 fast (31,601 /
33,406 / 25,312), photo mix fast (54,444 / 43,327). Graphics/
texture/palette tie merge15 (merge16) exactly.

Budget tuning on dev: first allowance (archive +6.0+n*6e-5)
exhausted before photoalpha trials on photo-dev-000/048 archive
(wins lost, `dev-prebudget.jsonl`); final archive allowance
+8.0+n*8e-5 (deadline 26.4 CPU-s @256^2) + bitmix trial loops
reserve 25% for appended trials. Result: all photo/alpha/
gradient wins retained under merge16tf; tf cost vs merge16 is
+492 B archive (flat +2, palette +4, texture +486 scout/prune
losses) at -29% enc_cpu, +357 B fast (photo-000/048) at -32%.


## Curated never-worse vs merge15 (merge16, no timeoutfix)

Fast full 34: **5,964,999 vs merge15 5,967,301 (-2,302),
3W/31T/0L, 34/34 hash**, enc_cpu 822.0 vs 624.6 (+32% appended
trials), dec_cpu 42.5 vs 38.6. Wins all alpha-route hdr40:
flat-logo-3 22,106 -> 21,525, flat-logo-7 8,122 -> 7,882,
flat-logo-alpha-4 393,060 -> 391,579. Holes tie: flat-art-1
340,204, screenshot-1 250,478, helix 57,639 (fast).

Archive subset 9 stated (full archive32 not rerun: merge15
enc_cpu 2,450 + appended trials under VM contention; subset =
gradient, flat-shapes, alpha-cathedral, photo-ish, alpha-1,
cathedral helix/mirror, flat-art-13, flat-art-1): **866,772 =
merge15 866,772, 0W/9T/0L, 9/9 hash**, enc_cpu 615.8 vs 528.5
subset (+17%), dec_cpu 12.9. Holes preserved: flat-art-1
310,625 hdr36 (-288 vs fm4), helix 54,978 hdr36.
Never-worse holds on every curated item run (43/43).


## Compat

`compat_merge16.py` **78/78 PASS**: synthetic white/random/
smooth/alpha/photo 128^2 + tiny 1x1/3x2/17x5, merge16/
merge16tf/plain16 fast + merge16 archive, hostile-env decode
exact; hdr39/hdr40 files clean-rejected by merge15 ref (rc1,
no output), hdr<=36 files decode exact with merge15 ref;
lanes-off (HP_MERGE16=1 HP_GRADFIX=0 HP_PHOTOALPHA=0) sizes
equal merge15 on gradient/alpha/photo-dev-000; truncations
rc1/no-crash (last-byte cut tolerated rc0, inner codec).
Compat found one integration bug: photoalpha fitpred trial
fp_encode crashed/OOMed on tiny images (1x1/3x2 merge16 only);
fixed with n>=16384 gate in patch_merge16.py, rebuilt, compat
rerun clean. Dev/curated benches unaffected (n>=65,536 there).
ASan/UBSan full-binary not run this round (lane ASan: gradfix
stub clean; timeoutfix/photoalpha ASan not run) -- stated.
Regen: patch scripts asserted, regen2/regen3 md5s in logs.


## ONE test-split run (merge16tf both tiers, hash-exact)

Single deliberate run after dev tuning (`ALLOW_TEST=1 bench.py
merge16tf-archive test-archive70` + `merge16tf-fast
test-fast-gpa`, resumable across a VM restart/jobs change, no
retuning). Rival/merge15 rows from work-heldout RESULTS.

Archive first-10/class 70: **70/70 PASS** (merge15-archive
65/70, 5 timeouts -- all 5 complete here), size 3,109,903,
enc_cpu 999.9 (mean 14.28, max 32.0), dec_cpu 38.6.
On merge15's 65 completed: delta -195,487, 30W/13T/22L,
geo 0.8937. Geomean/best-rival **0.8509** (merge15 0.9378 on
65), wins vs best rival 41/70 (merge15 35/65). Losses vs
merge15 are budget/scout: texture +591/+134/+68, photo
+520/+125, graphics +1..+23 (22 losses, +1,481 total).

| class (arch n=10) | geo/best merge16tf | geo/best merge15 | geo/merge15 |
|---|---:|---:|---:|
| alpha | 1.0369 | 1.0377 | 0.9986 (n15=8) |
| flat-art | 0.5911 | 0.5832 | 1.0135 |
| gradient | **1.1929** | **2.4891** | 0.4793 |
| palette-text | 0.7088 | 0.7044 | 1.0062 |
| photo | 1.0247 | 1.0290 | 0.9919 (n15=7) |
| screenshot-ui | 0.6079 | 0.6072 | 1.0013 |
| texture-noise | 1.0005 | 1.0098 | 0.9907 |

Fast gradient/photo/alpha 180: **180/180 PASS** (merge15-fast
179/180; gradient-test-024 now hdr39 13,535 hash-exact),
size 10,173,846 (cjxl-e9 10,131,727, fm4 10,247,395,
webp-m6 11,603,050 on same 180), enc_cpu 1,215.4 (mean 6.75,
max 12.4), dec_cpu 54.9. Vs merge15-fast 179 completed:
delta -651,240, 108W/59T/12L, geo 0.8818. Per class
geo/best-rival: gradient 1.1866 (30/30 hdr39), photo 1.0386,
alpha 1.0510 (24/30 hdr40 route); geo/merge15-fast 0.4936 /
0.9889 / 0.9768. Fast losses vs merge15: 12 photo items
(budget skips, worst photo-test-080 +3,245).

Held-out verdict: gradient hole mostly closed (2.49x ->
1.19x archive, still behind fm4/cjxl on clean sine), photo/
alpha gaps shrink slightly and remain behind best rival
(archive photo 1.025, alpha 1.037), graphics still dominate,
archive timeouts + fast hash fail eliminated under
merge16tf. Joshua's 5-10%-better-on-all-fronts bar still NOT
achieved.

## Files / reproduce

- `patch_merge16.py` (orchestrates lane patches + deltas),
  `patch_timeoutfix.py`, `patch_gradfix.py`,
  `patch_photoalpha.py`, `gradfix.inc.c`, `regen.sh`
  (pristine merge15 copies -> hp6merge16 + bmh; bmh harness
  stubs timeoutfix hooks off), `bench.py` (test ids gated by
  ALLOW_TEST=1), `compare.py`, `compat_merge16.py`,
  `push_lab.sh`.
- Evidence: `dev.jsonl` (52), `dev-prebudget.jsonl`,
  `curated.jsonl` (43), `test.jsonl` (250), `bench-*.log`,
  `compat.log` (78 PASS), `regen1/2/3.log`, lane RESULTS
  copies, `timeoutfix-bench-v6.jsonl`.
- `./regen.sh`, then dev/curated/test commands in bench logs.

Verdict: **keep as candidate** -- merge16 = merge15 + gradfix
hdr39 + photoalpha (route hdr40) + esc registry fix always-on;
HP_TIMEOUTFIX budget/scout opt-in, dev-tuned allowance/reserve
retains lane wins at -29/-32% dev enc_cpu for +492/+357 B.
Curated fast34 never-worse -2,302, archive subset9 ties;
held-out test archive70 70/70 geo/best 0.8509, fast180
180/180. Install/site = Joshua go.

