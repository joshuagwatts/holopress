# HoloPress merge12 — merge11 + holes2/flatart2 archive trials + bitmixlite fast (hdr33)

Creator: Joshua Garrett Watts / Holowatts. Candidate only, no
mainline install, no site. Clean-room fixed-point; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code.

Base = merge11 (`holopress6.merge11.c` md5 f2d2fa53… +
`bitmix.merge11.inc.c` md5 bcfd6ebb…, archive 4,370,569, fast
6,055,263). Regen chain (`./regen.sh`, md5-stable):
`patch_lite.py` (work-bitmixlite hdr33 engine) →
`patch_merge12.py` (archive trials + `HP_MERGE12` wiring) →
hp6merge12 + bmh12; hp6merge11-ref + bmh11-ref from pristine
sources. Final md5: holopress6.c 04a6a5cd…, bitmix.inc.c
cc70ff28…, harness.c 95977b65….
`HP_MERGE12=1` implies HP_MERGE11=1 + HP_BITMIXLITE=1
(explicit lane env wins). Plain / merge10 / merge11 paths
byte-identical merge11 (compat 49/49, below).

## Headline (full corpus, SHA-256 exact hostile decode)

- **Archive 32: 4,362,702 vs merge11 4,370,569 (−7,867,
  −0.180%, 18W/14T/0L, 32/32 PASS)** — never-worse per item.
  Enc_cpu 3,260.7 vs 2,388.8 (**+36.5%**); dec_cpu 147.7 vs
  123.1 (+20.0%) (per-child rusage; VM-contended wall not
  quoted; merge11 CPU from its lane jsonl, sizes/file_sha
  cross-checked same-session on 15 archive items, identical).
- **Fast 34: 5,967,301 vs merge11 6,055,263 (−87,962,
  −1.453%, 16W/18T/0L, 34/34 PASS)** — never-worse per item,
  all 16 wins hdr33. Enc_cpu 659.6 vs 546.0 (+20.8%);
  dec_cpu 62.3 vs 17.1 (**3.64×**) — the fast-tier price,
  stated plainly (lite lane measured 4.36× on its 20-item
  subset; full corpus dilutes it, does not remove it).
- Cathedral six archive **345,244** (merge11 347,570; fm4
  384,803, −10.28%).
- Holes vs fm4 archive: flat-art-1 **315,878** (+1.60%, was
  +2.61%), screenshot-1 **243,144** (+0.18%, was +0.30%),
  helix **55,484** (+0.63%, was +1.17%), mirror 51,855,
  flat-shapes 204, flat-ui-12 74,976.
- 5–10% better on all fronts NOT achieved: all three holes
  still behind fm4; archive enc +36.5%, fast dec 3.64×.

## What merged (dedupe + gate decisions)

Archive: merge11 5 trials + 5 added, exact-abort tournament,
in order — holes2 level2 four (T1 cfg10=18 screenshot, T2
cfg10=27 helix, T1 cfg10=19 flat-art-13, T3 cfg10=27
mirror/ui), then flatart2 fh-xf2 (`2,11,253,0,9,64,36,255,
104,255`) LAST so its exact-abort limit is the tightest
incumbent (it loses catastrophically on gray/photo classes;
last place bounds that waste). No format change: hdr31/32 +
cfg10 already signal every added trial; merge11 decoder
reads merge12 archive files (compat below).

Deduped out (flatart2's other three, cfg10=3 bias729+
hashwide): t2bias-hw — same T2 base as the cfg10=27 trial,
cfg10 3 ⊂ 27; loses helix 55,537 vs 55,484, wins only
curved by 11 B measured (merge12 curved 59,509, that 11 B
is the known dedupe cost); t1bias-xf3-hw — cfg10=19 trial
beats it on its win item flat-art-13 (32,731 vs 32,752);
t3bias-xf3-hw — cfg10=27 T3 beats it on both its win items
(mirror 51,855 vs 52,076, flat-ui-12 74,976 vs 75,443).
fh-xf2 kept despite flat-art-1-only evidence (1W/9 losses in
its lane): −3,149 on the biggest hole, no other trial
covers raw-transform saturated flat art. Its CPU price in
merge12: archive enc 3,260.7 vs holes2-only gated 3,025.8
(+7.8% for the fh-xf2 trial alone, cross-session rusage).

CPU gate (holes2, load-bearing): added trials run only if
at least one merge11 trial 0–4 completed vs the host limit
(`t==5 && use3 && merge12 && !best → break`). Every
measured holes2/flatart2 win had a completed trial 0–4, and
merge12 archive sizes equal the lane projections item-for-
item on all 18 wins. No extra scout gate: a feature
threshold fit on fh-xf2's single win item would be overfit;
gate + last-place abort is the measured price control.
Accepted risk, stated: an unseen item where trials 0–4 all
abort but an added trial would beat the host now misses
that win; never-worse vs merge11 holds by min-selection
regardless. Archive enc +36.5% is still the bill — whether
−0.180% archive size is worth it is Joshua's call, same for
fast dec 3.64× vs −1.453% fast size.

Fast: bitmixlite hdr33 unchanged (2 lite trials, mask15,
copyctx9, gate incumbent ≤0.55 B/px etc.; detail
work-bitmixlite/RESULTS.md). Full-corpus fast wins beyond
the lane's 20 items: mandala −1,542, logo-5 −1,716, logo-7
−603, logo-8 −729 (16 hdr33 wins total); 18 ties include
all photo/alpha/footage/noise controls. hdr33 is the one
new format; merge11 decoder clean-rejects it.

Learned lane (work-learn5) NOT merged: causal-feature leak
found, rate gate FAILED (+0.166 bpsp val28 c256 when made
decodable); no host to merge. Detail its RESULTS.md.

## Compat / robustness

- `compat12.py` 49/49 (`compat.log`): plain-fast,
  merge11-fast, merge12-off-fast byte-identical vs merge11
  ref (flat-shapes/helix/photo-ish); merge11-archive
  byte-identical (flat-shapes/helix); hdr31 helix 55,781 +
  hdr32 FH flat-art-1 319,027 isolation unchanged, hostile-
  env SHA-exact; all 5 added trials forced → merge11 harness
  decoder hostile-exact; hdr33 isolation helix 57,639 /
  flat-art-13 34,340, hostile-exact, clean-reject rc=1 in
  merge11 decoder, truncations (half/20/9) + bitflip rc=1,
  hdr34 clean reject; lite edges 1×1/64×1/1×64/16×16/37×23/
  128×96 exact both trials; merge12 host archive flat-shapes
  204 hdr32, host fast flat-shapes 325 (tie).
- ASan+UBSan harness (`bmh12-asan`,
  `-fno-sanitize-recover=all`, leak detection off,
  `asan.log`): hdr33 helix + flat-art-13 and all 5 added
  hdr32 trials encode + hostile decode SHA-exact; 60 hdr33
  mutations ×2 files + 60 hdr32 mutations, 0 sanitizer
  reports.
- Bench decode hostile-env incl. `HP_MERGE12=0
  HP_BITMIXLITE=0 HP_BITMIX_LITE=1`: format-driven, env
  cannot change hdr32/hdr33 semantics. Archive bench
  merge11ref variant stopped after 15/32 items (sizes +
  file_sha identical to merge11 lane on those 15); fast
  bench resumed after a VM restart for the last 9 items —
  all rows in archive.jsonl/fast.jsonl are complete
  merge12 rows, 32/32 + 34/34 PASS.

## Files / reproduce

`archive.jsonl` (32 merge12 + 15 merge11ref cross-check),
`fast.jsonl` (34), `archive-merge11.jsonl` /
`fast-merge11.jsonl` (reference), `compare.py`/`compare.log`,
`bench.py`, `bench-archive.log`, `bench-fast.log`,
`compat12.py`/`compat.log`, `asan_check.py`/`asan.log`,
`patch_lite.py`, `patch_merge12.py`, `regen.sh`.

```sh
cd ~/workspace/holopress/work-merge12
./regen.sh
python3 compat12.py
timeout 7200 python3 bench.py merge12-archive archive 4 archive.jsonl
timeout 7200 python3 bench.py merge12-fast all 4 fast.jsonl
python3 compare.py
gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o bmh12-asan harness.c -lm
python3 asan_check.py
```

Next levers: archive enc-CPU trim (trial scout with real
evidence, decode trim), screenshot copy-ext depth, flat-art
remaining +1.60%, learned host retrain with causal features
(work-learn5 spec), fast dec-CPU (cathedral id path).
Verdict: **keep as candidate** — archive −0.180% and fast
−1.453% vs merge11, never-worse both tiers, holes
+2.61/+0.30/+1.17% → +1.60/+0.18/+0.63% vs fm4; price
archive enc +36.5%, fast dec 3.64×. Install/site Joshua go.
