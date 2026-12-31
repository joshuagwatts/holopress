# HoloPress work-jlm — long-match inside Mode J (hdr[3]=24, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Candidate only; no
mainline install, no site push, no github push. Base = merge7
candidate (`holopress6.c.orig` md5 6104488f… = work-merge7
generated source, plus pristine `*.inc.c.orig` copies; only
`holopress6.c` changes, generated md5 ca334621…). Candidate =
asserted `patch_jlm.py` applied to pristine copies, atomic write;
`./regen.sh` regenerates + builds `hp`:
`gcc -O3 -march=native -o hp holopress6.c -l:libzstd.so.1 -lm -lpthread`.
Ideas only, clean-room integer; no fm4/PAQ/libjxl/GPL/AGPL/Grok code.
Every size is a real run, SHA-256 exact RGBA PASS incl. hidden
alpha, decode under hostile env (bench.py HOSTILE incl.
HP_JLM=0/HP_JLM_FORCE=1/HP_ONLY_JLM=1/bogus knobs). Encode CPU =
per-child user+sys rusage; wall was heavily contended (parallel
lanes, load up to ~12), not reported. Corpus
`../work-cjxl2/corpus/*.rgba` + `../work-flat2/corpus.py`.

Enable: `HP_MERGE7=1 HP_JLM=1 HP_TIER=archive|fast`. Without
HP_JLM, spot-checked byte-size identical to merge7 RESULTS
(flat-art-1 archive 359,522 hdr10, helix fast 63,255 hdr23,
compat.jsonl 2/2 PASS). Isolation: `HP_ONLY_JLM=1 HP_JLM_CI=1`
(hdr24 direct). Tournament candidate after escmix, adopted only
if strictly smaller — never-worse vs merge7 by construction.

## What was built (hdr[3]=24, hdr[8]=1, payload [1][ci][Mode J])

Copy tokens interleaved in Mode J's pixel-major arithmetic stream
(`cj_pass`), not a wrapper:

- Per uncovered pixel a copy-flag bit. Default fctx5 = online
  logistic-style mixer (integer weights, decoder-reproducible)
  over prev-covered, exact seen-2/3-gram set (decoder-maintained
  hash set), neighbor-equality pattern, edge strength,
  since-copy distance. fctx0–4 table variants kept for ablation.
- Token: length (adaptive exp), delta bit, distance —
  repeat-last / 16-entry frequent-distance dictionary (shipped
  in J blob tail, 4-bit adaptive index tree) / vertical /
  general 2D (dy, signed dx) adaptive exp — then optional
  copy-delta values (constant per-channel delta, zigzag exp
  per channel). J header bit out[9].6 = jlm, out[10] bits3–5 =
  fctx; old decoders must not be fed hdr24 (ship decoder with
  encoder; hdr[8]=1 guard as hdr22/23).
- Covered pixels skip residual bits but **virtually adapt**
  residual probs exactly as if coded, and stats/tile/tree
  passes treat them as literals — literal contexts/probs evolve
  identically to plain Mode J. This makes a metered plain-J
  pre-pass give **exact per-pixel literal bits** (truecost),
  which the DP plan uses as literal costs. (First version
  without virtual adaptation: 369,478; with stats exclusion
  only: 378,385; proxy-cost DP generally covered flat runs
  whose true literal cost is ~0.)
- Plan: DP over pixels, literal truecost vs token cost
  (flag/token/dist/len estimates + penalty), hash-chain exact
  RGBA matches (chain 128 archive / 48 fast, maxlen 4096,
  minlen 4, Pareto candidates, length options) + diff-hash
  copy-delta candidates. Defaults from flat-art sweep:
  HP_JLM_PEN=700 (7 bits/token), FLAGLIT=30, FLAGTOK=400,
  DPEN=1600 (delta extra 16 bits).
- Gate (CPU): winner is Mode J (hdr10), or J host within 1% of
  cur_best, or no J trial yet and n≥1MP and scout est <
  cur×1.75 (fast flat-art path); bpp/size bounds as mixg-lm.
  Archive tries ci1 (prevmode1) first, ci0 only if ci1 does
  not win; fast ci1 only.

## Bench (results.jsonl + results2.jsonl gate-v2 subset, 14/14 PASS)

vs merge7 published sizes/CPU (work-merge7 RESULTS):

| item | jlm fast | m7 fast | jlm archive | m7 archive |
|---|---:|---:|---:|---:|
| flat-art-1 1350×1080 | **358,116 hdr24** | 363,130 hdr16 | **358,120 hdr24** | 359,522 hdr10 |
| cathedral-nave-helix | 63,255 hdr23 | 63,255 | 62,542 hdr21 | 62,542 |
| screenshot-1 | 279,516 hdr23 | 279,516 | 274,093 hdr23 | 274,093 |
| flat-ui-12 | 90,957 hdr23 | 90,957 | 87,777 hdr23 | 87,777 |
| cathedral-nave-mirror | 54,807 hdr19 | 54,807 | 54,807 hdr19 | 54,807 |
| photo-ish (control) | 117,033 hdr22 | 117,033 | 116,642 hdr22 | 116,642 |
| flat-shapes (control) | 325 hdr13 | 325 | 324 hdr13 | 324 |
| **total** | **964,009 (−5,014)** | 969,023 | **954,305 (−1,402)** | 955,707 |

W/T/L 1/6/0 both tiers; ties are merge7 winners kept (jlm trial
gated out or rejected: helix jlm isolation 85,564, mirror
93,883, photo 125,989 — all lose to tournament winners).
flat-art-1 vs fm4 310,913: archive +15.63% → **+15.18%**
(358,120), fast +16.79% → **+15.19%** (358,116, beats merge7
fast tilegate winner by 5,014 because gate runs JLM where
cpugate skipped Mode J). Hole narrows slightly; not closed.

Encode CPU (rusage, contended VM, indicative): fast total
172.9 vs merge7 135.3, archive 389.9 vs 313.1 — almost all
flat-art-1 (fast 38.6 vs 8.5, archive 76.7 vs 20.9): tournament
J trials + truecost plain-J pass + plan DP + final J pass.
Gate-v2 keeps other items ≈merge7 CPU. Decode flat-art-1
0.74/0.75 vs merge7 0.73/0.54; other items ≈merge7.

## Mechanism (bit meter, HP_JLM_METER, flat-art-1 ci1)

Plain J stream 350,796 = tile 2,172 + literal 348,620.
Final plan (5,072 tokens, cov 39.7%): flag 5,689 + token 8,373
+ literal 333,111; covered-literal saved 15,508 vs overhead
14,062. **Flag cost is ~40% of overhead** — per-uncovered-pixel
flag entropy is the binding cost, then token cost
(~13 bits/token all-in). Greedy exact-match coverage is 76.8%
(analyze_jlm.c) but literal-weighted coverage is low: expensive
pixels are mostly not in exact repeats. Copy-delta expands
covered-literal (14,557 → 15,508 at DPEN=16b; 20,446 at
DPEN=8b) but token cost eats it: delta on 358,120 vs
exact-only 358,053 on flat-art-1 (**delta KILL as default
candidate here, kept env-gated HP_JLM_DELTA**; it is on by
default in this candidate at DPEN=1600, costing +67 B on
flat-art-1 — coordinator may flip default off).
Screenshot-1 isolation (gate skips it in tournament): plain J
294,238 → jlm 285,630 (−2.9% over plain J; flag 9,090, token
15,625, covered-literal saved 33,373), still behind flat2-lm
274,093 — J host literal cost, not match coverage, binds there.
Flag mixer vs fctx1 table: flag 5,554 vs 5,803 on same plan.

## Verdict

**KEEP gated, small**: real win on the named target both tiers,
never-worse on bench set, but −0.39% archive on flat-art-1 is
nowhere near the 48k fm4 gap, and encode CPU on the winner is
~3.7× merge7 archive. Next levers, in order: (1) reuse
tournament cjxl trial as truecost pass + share stats/cluster
state with final pass (CPU); (2) flag-cost reduction (gate
flag by mixer confidence / richer features — flag is 40% of
overhead); (3) cover expensive literal pixels (rect copies,
near-match residual escape) — exact/delta coverage of
literal-weighted cost is the ceiling; (4) token coding
(len-by-class contexts, larger dict, repeat-2).

## Compat / robustness

- Bench decode hostile-env SHA-256 exact 14/14 + isolation
  flat-art-1/screenshot-1 exact.
- Truncated hdr24 (1000 B / 20 B): rc=1. Mid bit-flip: rc=1.
  No crash. Token decode validates len/dist/dict/delta ranges.
- ASan/UBSan not run this lane (time); two decode desync bugs
  were caught by SHA check during development (fctx header
  bits, delta early-return) and fixed — treat decoder as
  needing the usual ASan pass before any merge.
- Deterministic sizes reproduced across -O2/-O3 builds and
  repeated runs (358,116/358,120).
- Corpus-fit risk: PEN/FLAGLIT/gate tuned on flat-art-1;
  only one winning item in bench set. Held-out flat-art-class
  item needed before trusting gate/PEN.

## Reproduce

```sh
cd ~/workspace/holopress/work-jlm
./regen.sh
python3 bench.py "jlm-fast|jlm-archive" \
  "flat-art-1,cathedral-nave-helix,screenshot-1,flat-ui-12,cathedral-nave-mirror,photo-ish,flat-shapes" \
  4 results.jsonl
HP_TIER=archive HP_MERGE7=1 HP_ONLY_JLM=1 HP_JLM_CI=1 HP_JLM_METER=1 \
  ./hp e 1350 1080 < ../work-cjxl2/corpus/flat-art-1.rgba > /tmp/fa.hp
./hp d < /tmp/fa.hp | sha256sum
```
Env knobs (encoder-only except fctx/dict in format):
HP_JLM, HP_JLM_FORCE, HP_JLM_CI, HP_JLM_FCTX, HP_JLM_PEN,
HP_JLM_FLAGLIT, HP_JLM_FLAGTOK, HP_JLM_MINLEN, HP_JLM_MAXLEN,
HP_JLM_CHAIN, HP_JLM_DICT, HP_JLM_DELTA, HP_JLM_DPEN,
HP_JLM_TRUECOST, HP_JLM_LITSCALE, HP_JLM_ZCOST,
HP_JLM_DISTSCALE, HP_JLM_MIXLR, HP_JLM_METER, HP_JLM_DUMP,
HP_ONLY_JLM. Files: patch_jlm.py, regen.sh, bench.py,
results.jsonl, results2.jsonl, compat.jsonl, analyze_jlm.c,
analyze_gate.c.
