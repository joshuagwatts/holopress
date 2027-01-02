# HoloPress merge14 wiring (candidate only)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: REPORT.md,
mainline, site untouched, no install/push (parent merges).
Base = flatclose (`work-flatclose/`, `HP_FLATCLOSE=1` implies
merge13, hdr36, archive 4,345,848) copied pristine to
`work-merge14/` (`holopress6.flatclose.c` md5 83492a7a…,
`bitmix.flatclose.inc.c` 3642f999…, `harness.flatclose.c`
80c69540…; merge13 pristine copies kept for refs).
`patch_merge14.py` = fastdec round-2 exact trim
(`work-fastdec/patch_fastdec2.py`) adapted to the
flatclose/merge13 engine + host wiring; `./regen.sh`
(md5-stable on rerun) → `hp6merge14` + `bmh`, refs
`hp6flatclose-ref`/`bmhflatclose-ref` +
`hp6merge13-ref`/`bmh13-ref`. Patched md5: holopress6.c
d8b9a5ed…, bitmix.inc.c 33c23d35…, harness.c 80c69540…
(unchanged).

`HP_MERGE14=1` (host, opt-in) implies `HP_FLATCLOSE=1`
(explicit lane env wins), which implies `HP_MERGE13=1` →
holes3 + merge12 chain: archive = merge12 trials + holes3
hdr35 + flatclose hdr36 trials, fast = bitmixlite hdr33.
The round-2 trim is unconditional in the engine and
output-identical for every config, so plain / merge13 /
flatclose encoded bytes are unchanged and there is no format
change (hdr36 exactly as flatclose; merge13 decoder still
clean-rejects it, compat-verified).

## Headline: sizes exact, decode −20% archive / −15% fast

Full bench, SHA-256 hostile-env decode (`bench.py`, HOSTILE
incl. `HP_MERGE14=0`), per-child rusage CPU. VM heavily
contended by parallel lanes + two restarts mid-bench (archive
rows 1–5 pre-restart, rest after; sizes/file_sha exact, CPU
cross-session indicative — interleaved A/B below is the
decode claim):

| tier | merge14 size | ref size | Δ | file_sha | enc_cpu | dec_cpu |
|---|---|---|---|---|---|---|
| archive 32 (`HP_MERGE14=1`) | **4,345,848** | flatclose 4,345,848 | 0 | identical 32/32 | **2,406.21** (fc 2,713.86, −11.3%; merge13 2,422.88, −0.7%) | **67.23** (fc 84.47, −20.4%; merge13 83.29, −19.3%) |
| fast 34 (`HP_MERGE14=1`) | **5,967,301** | merge13 5,967,301 | 0 | identical 34/34 | 626.08 (merge13 622.60, +0.6%) | **39.11** (merge13 46.06, −15.1%) |

Hostile decode PASS 32/32 archive + 34/34 fast.
Never-worse: archive vs merge13 (4,352,335) 11W/21T/0L,
−6,487 (−0.149%, the flatclose win, preserved exactly);
vs flatclose 0W/32T/0L byte-identical. Fast vs merge13
0W/34T/0L byte-identical. Holes unchanged: flat-art-1
310,625 hdr36 (−288 vs fm4 310,913), screenshot-1 240,403
hdr36, cathedral-nave-helix 54,978 hdr36; cathedral six
344,380. Max RSS archive 838,216 KB, fast 1,263,444 KB.

Interleaved decode A/B (2 reps, median, per-child rusage,
SHA-exact; flatclose harness = round-1 engine):
- hdr36 forced trials (`dectime36.py`): flat-art-1
  9.209 → 6.968 (0.757), screenshot-1 8.812 → 6.919
  (0.785), helix 1.825 → 1.356 (0.743); total 19.846 →
  **15.242, ratio 0.768 (−23.2%)**.
- hdr33 prof-6 (`dectime.py`, prof/ from work-fastdec):
  total 13.643 → **12.237, ratio 0.897 (−10.3%)**, per
  item 0.80–0.95 (helix 0.802, flat-art-1 0.885,
  screenshot 0.903, flat-ui-12 0.910, flat-art-13 0.897,
  flat-logo-5 0.951).

Archive encode also faster cross-session (−11.3% vs
flatclose, now −0.7% vs merge13 despite the 3 added
flatclose trials); fast encode flat (+0.6% cross-session
noise). Joshua's 5–10%-better-on-all-fronts bar still NOT
achieved on size (flat −0.09% vs fm4, as flatclose); this
lane is wiring + exact decode trim only, no size change.

## Adaptation of patch_fastdec2.py (all exact)

Round-2 stages unchanged in intent (BmAct mixer core +
entry/value caching + prefetch, successor 48B→32B + smapx,
walk-array removal, mmap arena, hash sharing + hit skips).
Adaptations to flatclose/merge13 semantics, each preserving
output byte-for-byte: cfg11 models 88–99 in the BmAct lists
(lit 88–91, copy 92–95, noncopy 96–99); `sh_hashm1`/cfg12
hash-rate shift selection carried into BmAct entries;
flatclose logit temperature 38/64 (`fc&1`) in the mixer
tail before squash/APM; APM-off cfg12 bits0/1 in p
selection and APM update skip; weight clamp cfg12&8
(8192/−4096 vs 4096/−2048); hash-wide table sizing
hs=(cfg10&2)+(cfg11&1) in arena total and alloc;
`need_seg` includes cfg11&8 (idx95 segremfine); smap free
loop shape. `BM_STAGE_MAX` stage cap retained for A/B.

## Compat / ASan

`compat_merge14.py` **123/123 PASS** (`compat.log`, checks
4-way parallel): host byte-identity vs flatclose/merge13
refs on flat-shapes + helix for merge14/flatclose/merge13
archive+fast and plain archive (plain helix size-eq +
decode-exact 64,182 — nondeterministic in the ref itself,
flatclose-lane verified); `HP_MERGE14=0`+merge13 and
merge14=1 with explicit `HP_FLATCLOSE=0` both = merge13
ref; hdr36 forced trials exact sizes 310,625 / 240,403 /
54,978, byte-identical vs flatclose harness, hostile-env
SHA-exact, merge13 harness + host clean-reject rc=1,
trunc/bitflip no-crash, hdr35+fcbits / hdr37 /
hdr36-no-fcbits rejects; forced cfg sweep 13 cfgs × 2 items
+ lite (cfg11 groups, cfg12 bits, fc bits singly, hs=2)
byte-identical vs flatclose harness + hostile exact;
synthetic 60 cases (white/white sentinel, alpha, random,
blocks, grad × 5 sizes × 2 cfgs) byte-identical + exact.
`asan_merge14.py` (ASan+UBSan, detect_leaks=0, `asan.log`):
5 forced cfgs (hdr36 ×3, cfg11/12-all hdr35, hs/pred hdr34)
encode + hostile decode exact, 300 mutations, 0 sanitizer
reports, bad_total 0.

## Files / reproduce

- `patch_merge14.py`, `regen.sh`, `bench.py` (merge14/
  flatclose/merge13/plain variants), `compare.py`,
  `compat_merge14.py`, `asan_merge14.py`, `dectime.py` +
  `prof/` (hdr33), `dectime36.py` + `prof36/` (hdr36).
- `./regen.sh` then
  `timeout 7200 python3 bench.py merge14-archive archive 4 archive.jsonl`,
  `timeout 7200 python3 bench.py merge14-fast all 4 fast.jsonl`,
  `python3 compare.py`, `python3 compat_merge14.py`,
  `gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o bmh-asan harness.c -lm && python3 asan_merge14.py`,
  `python3 dectime.py 2 ./bmhflatclose-ref:flatclose ./bmh:merge14 -- cathedral-nave-helix screenshot-1 flat-logo-5 flat-art-13 flat-ui-12 flat-art-1`,
  `python3 dectime36.py`.
- Evidence: `archive.jsonl` (32), `fast.jsonl` (34),
  `ref-flatclose-archive.jsonl`, `ref-merge13-archive.jsonl`,
  `ref-merge13-fast.jsonl`, `bench-archive.log`,
  `bench-fast.log`, `compat.log`, `asan.log`,
  `dectime.log`/`dectime-hdr33.json`,
  `dectime36.log`/`dectime-hdr36.json`.

Verdict: **keep as candidate** — merge14 = flatclose sizes
exact (archive 4,345,848, fast 5,967,301, file_sha
identical, never-worse vs merge13/flatclose) with round-2
exact trim: archive dec −20.4% / enc −11.3% cross-session,
fast dec −15.1%, interleaved hdr36 dec 0.768×, hdr33
0.897×. Install/site/push = parent/Joshua go.
