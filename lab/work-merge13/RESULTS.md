# HoloPress merge13 — merge12 + holes3 archive trials (hdr34/35) + fastdec exact trim

Creator: Joshua Garrett Watts / Holowatts. Candidate only, no
mainline install, no site. Clean-room fixed-point; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code.

Base = merge12 (`holopress6.merge12.c` md5 04a6a5cd… +
`bitmix.merge12.inc.c` md5 cc70ff28…, archive 4,362,702,
fast 5,967,301). Regen chain (`./regen.sh`, md5-stable on
rerun): `patch_holes3.py` (work-holes3, verbatim; hdr34/cfg11
+ hdr35/cfg12 + 3 added archive trials; intermediates saved
`*.holes3.*`, bitmix md5 a2e1998e… = holes3 lane) →
`patch_fastdec13.py` (work-fastdec exact decode trim adapted
to cfg11/cfg12, below) → `patch_merge13.py` (`HP_MERGE13`
wiring) → hp6merge13 + bmh13; refs hp6merge12-ref/bmh12-ref,
hp6holes3-ref/bmh-holes3-ref, hp6merge11-ref/bmh11-ref from
pristine/intermediate sources. Final md5: holopress6.c
35878d9b…, bitmix.inc.c 888fd2cb…, harness.c a9758032…
(= holes3 lane harness).
`HP_MERGE13=1` implies HP_HOLES3=1 + HP_MERGE12=1 (explicit
lane env wins; verified HP_HOLES3=0 + HP_MERGE13 = merge12
byte-identical), which implies HP_MERGE11=1 +
HP_BITMIXLITE=1. The fastdec optimizations are unconditional
in the engine — they are output-identical for every config,
so plain / merge11 / merge12 paths stay byte-identical to
merge12 (compat 115/115 + full-corpus file_sha below) while
decoding faster; no env switch changes format semantics.
Learned lane work-learn6 NOT merged (killed, below).

## Headline (full corpus, SHA-256 exact hostile decode)

- **Archive 32: 4,352,335 vs merge12 4,362,702 (−10,367,
  −0.238%, 12W/20T/0L, 32/32 PASS)** — never-worse per item,
  file_sha identical to holes3 lane on 32/32 (the fastdec
  adaptation changed no archive byte). Enc_cpu 2,422.9 vs
  merge12 3,260.7 (−25.7%) and vs holes3 3,755.4 (−35.5%);
  dec_cpu 83.3 vs merge12 147.7 (−43.6%) and vs holes3
  161.4 (−48.4%). CPU is per-child rusage; merge12/holes3
  CPU from their lane jsonls (cross-session, VM contended —
  sizes/file_sha are exact, CPU ratios are indicative; the
  interleaved prof-9 A/B below is the controlled dec claim).
  Archive bench resumed after a VM restart for the last 2
  items (flat-logo-alpha-4, flat-ui-12); all 32 rows are
  complete merge13 rows.
- **Fast 34: 5,967,301, size + file_sha identical to merge12
  on 34/34 (34/34 PASS)** — fastdec trim + holes3 trials do
  not touch the fast tier. Enc_cpu 622.6 vs merge12 659.6
  (−5.6%); dec_cpu 46.1 vs 62.3 (−26.1% cross-session;
  fastdec lane measured 48.9, −5.8% vs that).
- **Prof-9 hdr33 decode interleaved A/B (same files,
  per-child rusage, SHA-exact, 2 reps median): merge12
  harness 47.728 → merge13 harness 29.805 CPU-s, ratio
  0.624 (−37.6%)**, per item 0.584–0.695 (`dectime.log`).
  Fastdec lane measured 0.586 on its session; merge13
  confirms the trim survives the holes3 stack. Estimated
  fast dec vs merge11: ~2.3–2.7× (was 3.64×) — still a
  real fast-tier price, stated plainly.
- Cathedral six archive **344,456** (merge12 345,244; fm4
  384,803, −10.49%).
- Holes vs fm4 archive: flat-art-1 **312,700** (+0.57%,
  was +1.60%), screenshot-1 **240,918** (**−0.73% CLOSED**,
  was +0.18%), helix **55,054** (**−0.15% CLOSED**, was
  +0.63%), mirror 51,855, flat-shapes 204, flat-ui-12
  74,976.
- 5–10% better on all fronts NOT achieved: flat-art-1 still
  +0.57% behind fm4; fast dec still ~2.3–2.7× merge11;
  archive enc still tournament-priced (2,422.9 CPU-s corpus)
  even after the trim.

## What merged

Archive (work-holes3, unchanged): merge12 10 trials + 3
added hdr35 trials, exact-abort tournament, gate = only
refine a completed merge12 best, flat trial last
(catastrophic off-class, abort-bounded):
screenshot `0,207,255,0,9,160,42,143,40,18,1,10`
(predbase3-avg, copyord4, hash-x4, APM2-off, clamp×2),
helix `13,15,191,64,73,226,42,155,241,31,61,11`
(copyord4/ctx27, cfg10=31, hash-x4+ext28+predmode1,
APM-both-off, clamp×2), flat
`2,15,253,0,9,64,36,159,248,191,29,7` (xf2, actsplit,
copyord4, cfg10=191, hash-x4+ext28, APM-both-off,
hash-rate−1). hdr34 = cfg9+cfg10+cfg11 payload, hdr35 =
+ cfg12 (bit0 APM1-off, bit1 APM2-off, bit2 hash-table
rate−1, bit3 weight clamp×2). The APM-off finding is the
generalizable lever (won on all three holes in different
forms); a future lane should try APM-off variants of the
existing merge12 trials. Wins beyond holes: flat-logo-
alpha-4 −3,022, flat-logo-10 −745, curved −358,
flat-logo-alpha-2 −225, flat-logo-7 −87, flat-logo-3 −49,
flat-logo-8 −34, flat-logo-5 −8, flat-art-13 −5.
Merge12 decoder clean-rejects hdr34/hdr35; hdr33 unchanged,
merge11 decoder clean-rejects it.

Fastdec (work-fastdec, exact): packed model/APM entries,
full stretch/squash tables, precomputed adaptation-shift
tables, compact active-model lists, successor-entry pointer
cache, transformed-value row cache, flat-equal channel
shortcut, calloc init with sentinel-preserving miss values
(white/white key ~0 false-hit emulated). Merge13
adaptations in `patch_fastdec13.py`, each output-identical
vs holes3: cfg11 models 88–91 lit / 92–95 copy / 96–99
noncopy in compact act lists; hash table size shift
includes cfg11&1; cfg12 APM1/APM2-off in the rewritten APM
section (APM table updates still run, as in holes3); cfg12
weight clamp×2; cfg12 hash-rate−1 via a `sh_hashm1` shift
table (base shift decremented before adaptation increments,
mirroring `bm_tab_upd`; cfg10&128 + cfg12&4 cancel to
`sh_norm`); runfine/segremfine computed for cfg11&8
(models 93/95 read them); smap_valid freed. Pareto cheaper-
hdr33 gate options from the fastdec lane (cc1 etc.) measured
there, NOT shipped here.

Learned lane (work-learn6) NOT merged, no code taken:
causal retrain of the same host/budget FAILED gate G1 —
val28 c256 integer switched 2.9199 bpsp vs gate ≤2.80
(sets-off 3.1101 vs ≤2.97), worse than old leaked-trained
weights made causal (2.8788); recovery of the +0.166 leak
was negative. Exact-(R,G) B set gain survives and grows
(0.1902 bpsp, exact chosen 28/28, G2 PASS) — sets are not
the bottleneck, the host is (training instability + scalar
int8 activation-grid tax). Best causal integer baseline
remains old weights made causal (2.8788); leaked rates must
not be quoted as decodable. Kodak not evaluated. Next
learned hypotheses (own pre-commits): training stability,
QAT/per-channel activation grids, border-aware tiles, data
scale with re-baselined gates. Detail work-learn6/RESULTS.md.

## Compat / robustness

- `compat13.py` **115/115 PASS** (`compat.log`):
  plain/merge11/merge12/merge13-off fast+archive
  byte-identical vs merge12 ref (flat-shapes/helix);
  HP_MERGE13 archive byte-identical vs holes3 ref
  (flat-shapes/flat-logo-5), fast byte-identical vs merge12,
  explicit HP_HOLES3=0 wins; hdr35 forced trials exact
  sizes 240,918 / 55,054 / 312,700, hostile-env SHA-exact,
  byte-identical vs holes3 harness, merge12 clean-reject;
  hdr34 helix 55,120 hostile-exact + merge12 clean-reject;
  hdr33 isolation helix 57,639 / flat-art-13 34,340,
  hostile-exact, merge11 clean-reject rc=1, truncations
  (half/20/9) + bitflip no-crash, hdr36 clean reject;
  80 hdr35 trunc/bitflip no-crash; hdr35 + lite edge sizes
  exact; synthetic byte-identity vs holes3 harness 50/50
  (5 patterns incl. white/white sentinel, alpha, random ×
  10 cfg11/cfg12/lite combos: APM-off variants, hash-rate−1
  with/without cfg10&128, clamp×2, ext models, predmodes).
- ASan+UBSan harness (`bmh13-asan`,
  `-fno-sanitize-recover=all`, leak detection off,
  `asan.log`): 3 hdr35 winning cfgs + 2 hdr33 lite cfgs
  encode + hostile decode SHA-exact; 60 mutations × 5
  files, 0 sanitizer reports.
- Bench decode hostile-env incl. `HP_MERGE13=0 HP_HOLES3=0
  HP_MERGE12=0 HP_BITMIXLITE=0 HP_BITMIX_LITE=1`:
  format-driven, env cannot change hdr33/hdr34/hdr35
  semantics.

## Files / reproduce

`archive.jsonl` (32), `fast.jsonl` (34),
`archive-merge12.jsonl` / `fast-merge12.jsonl` /
`archive-holes3.jsonl` / `fastdec.jsonl` (lane references),
`compare13.py`/`compare.log`, `bench.py`, `bench-archive.log`,
`bench-fast.log`, `compat13.py`/`compat.log`, `asan13.py`/
`asan.log`, `mkprof.py`/`dectime.py`/`dectime.log`,
`patch_holes3.py`, `patch_fastdec13.py`, `patch_merge13.py`,
`regen.sh`. Lane evidence: work-holes3/, work-fastdec/,
work-learn6/ RESULTS.md.

```sh
cd ~/workspace/holopress/work-merge13
./regen.sh
python3 compat13.py
timeout 7200 python3 bench.py merge13-archive archive 4 archive.jsonl
timeout 7200 python3 bench.py merge13-fast all 4 fast.jsonl
python3 compare13.py
python3 mkprof.py ./bmh12-ref
python3 dectime.py 2 ./bmh12-ref:merge12 ./bmh13:merge13
gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o bmh13-asan harness.c -lm
python3 asan13.py
```

Next levers: flat-art-1 remaining +0.57% (APM-off variants
of merge12 trials, single-APM finer context, secondary
mixer), archive enc-CPU trial scout, fast dec Pareto gate
(cc1) if Joshua wants dec-first, learned host stability/QAT
with re-baselined causal gates.
Verdict: **keep as candidate** — archive −0.238% vs merge12
never-worse, screenshot/helix holes closed vs fm4, flat
+0.57%; fast size identical 5,967,301 with hdr33 dec
−37.6% interleaved A/B; archive enc/dec CPU also down
cross-session. Install/site Joshua go.

## Independent re-verification (Lane B task, 2027-01-01)

Re-checked from the lane artifacts, no numbers taken on
trust: jsonl audit reproduces archive 32 = 4,352,335 vs
merge12 4,362,702 (−10,367, −0.238%, 12W/20T/0L, 32/32
PASS, file_sha = holes3 32/32) and fast 34 = 5,967,301
(size + file_sha identical merge12 34/34, 34/34 PASS);
holes flat-art-1 312,700 (+0.57% vs fm4 310,913),
screenshot-1 240,918 (−0.73% vs 242,698, CLOSED),
helix 55,054 (−0.15% vs 55,135, CLOSED), all hdr35 PASS;
cathedral six 344,456 (−10.49% vs fm4). Regen from
pristine merge12 copies in a scratch dir reproduces
md5 holopress6.c 35878d9b…, bitmix.inc.c 888fd2cb…,
harness.c a9758032… exactly. Compat re-run 115/115
(`verify-compat.log`), ASan/UBSan re-run bad_total 0
(`verify-asan.log`; first attempt lost to a VM restart,
rerun clean). Candidate merge13 stands; flat-art-1
remains the one open hole at +0.57%. No install/site/push.
