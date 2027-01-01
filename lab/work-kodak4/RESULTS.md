# HoloPress Kodak4 — archive best-xf / extra-xf trial for kodak3 (work-kodak4, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate
only, no mainline install, no site/GitHub push. Base = merge8
candidate (`holopress6.c.orig` md5 fe2c1369… + `*.inc.c.orig`,
pixbit/holes verbatim; REPORT round 2026-12-31l). Candidate =
`./regen.sh` (asserted `patch_kodak4.py`, atomic writes) builds
`hp6k4` + `hp6merge8-ref`. Generated md5s: holopress6.c
52c64026…, mixg.inc.c cd389f71…, all other `*.inc.c` = merge8.
Clean-room integer; no fm4/PAQ/libjxl/GPL/AGPL/Grok code. Every
size is a real run, SHA-256 exact RGBA PASS, decode under hostile
env, or not counted. Encode/decode CPU is per-child user+sys
rusage; wall is contended upper bound (shared VM, parallel
lanes) — CPU ratios only. Kodak images read in place from
`../work-kodak/kodak`, not copied/redistributed; aggregates only
here, per-item rows in local `*.jsonl` (not pushed).

Build: `gcc -O3 -march=native -o hp6k4 holopress6.c -l:libzstd.so.1 -lm -lpthread` (or `./regen.sh`).

## Env (exact)

- **Candidate: `HP_MERGE8=1 HP_KODAK4=1 HP_TIER=archive`**
  (mode 4 scout-gated extra-xf, gate 2 permille; defaults baked
  in). Archive only: fast/edit with HP_KODAK4=1 encode
  byte-identical to merge8 (compat below).
- Plain and `HP_MERGE8=1`-only encode byte-identical to merge8.
- Scout overrides, never default: `HP_KODAK4_MODE=1..4`,
  `HP_KODAK4_GATE=<permille>`, plus inherited kodak3 knobs
  (`HP_KODAK3_EXT/PASSES/FLAGS/XF`).
- No format change: extra trials emit ordinary hdr27 payloads
  (xf/flags already in payload); merge8 decoder reads kodak4
  files exact (compat).

## Split / overfit disclosure

Kodak 24 split **tune = odd, held-out = even** (12/12, kodak2/3
split). All design choices (mode, gate) were selected on tune
measurements only (isolation screen + paired tune tournament);
held-out was run once, for the final candidate. Caveat as
kodak2/3: prior lanes published all-24/held aggregates, so
held-out is held out from *this lane's* design selection, no
stronger claim.

## What was built

Merge8 state: archive mixg runs 4 trials (xf0 YCoCg, xf1 SG,
xf0-weighted flags100, xf2 RGB; 3 passes), but the kodak3 trial
clamps mixg's best xf to 0/1 — xf2-best items trial at xf0,
weighted-best items trial unweighted — one ext2 trial, 4
passes. Merge8 archive held-out kept hdr21 on 2/12 (k3 trial at
the wrong xf lost to mixg). Kodak4 records mixg's per-trial
(xf, flags, size) and, archive-only inside the kodak3 gate,
appends extra ext2/4-pass trial(s) after the original merge8
trial, min-selected ⇒ never-worse vs merge8 by construction
(state save/restore extended to the trial record; downstream
lm/escmix see merge8 state). Modes: 1 = true-best combo only,
2 = second xf (1−xf0) always, 3 = xf sweep {0,1,2}, 4 =
scout-gated: extra trial per combo in {(0,96),(1,96),(2,96),
(0,100)} whose ext0 mixg trial ran and landed within gate
permille of mixg's best trial (unrun combos — cpugate/grayscale
skips — never spend; the true-best combo always qualifies, so
mode 4 includes the clamp fix). **Kept: mode 4, gate 2
permille**, from the tune screen below.

## Tune isolation screen (archive, aggregates)

Only-mixg isolation on tune-12: mixg archive 4-trial best
5,028,324 (enc_cpu 441.2); k3 ext2/p4 xf0 4,989,287 (192.5),
xf1 5,018,061 (189.3); 36/36 PASS hostile decode. Per-item
trial gaps vs mixg best: best combo always xf0/96 (10/12) or
xf1/96 (2/12) — the clamped merge8 trial was already at the
true best on every tune item, so mode 1 spends 0 and gains 0
on Kodak tune. Second-xf gap 0.03–1.22%; weighted gap
2.24–4.92%; xf2 gap 9.3–18.2% (sweep/weighted/xf2 trials
cannot flip on Kodak; not run in isolation, bounded by gap).
Second-xf k3 trial flipped the winner on **1/12** tune items,
gain **549 B** vs the isolation bound min(mixg best, k3 base
trial) = 4,984,960 (−0.011%); that item's second-xf gap was
0.03%. WP ext differential (second-vs-base k3 delta minus ext0
gap): mean +0.16%, sd 0.22%, min −0.23% — WP gain favors the
mixg-best xf, flips need a near-tie. Gate choice: 2 permille
spends 4/12 extra trials on tune and captures the flip;
5 permille spends 6/12, 10 permille 10/12, same 549 B;
mode 2 spends 12/12, same 549 B. Extra-trial CPU ≈15.8
rusage-s per Kodak item spent (k3 isolation mean), so gate 2
costs ≈63 CPU-s per 12 tune items for 549 B in isolation.
Isolation gain is an upper bound on tournament gain (other
winners can only shrink it); tournament below is the measure.

## Kodak archive tournament (tune subset + held-out)

cjxl e9 from work-kodak (all-24 10,013,159; held 5,042,900;
tune 4,970,259 by subtraction). Merge8 archive held-out
5,058,761 (+0.31% vs cjxl) from work-merge8. Full tune archive
tournament was not run (archive item ≈140–155 rusage-s encode
CPU under contention; VM restarts ate two attempts) — tune
evidence is the full isolation screen above plus a 4-item
tournament validation subset (flip item, gate-spend no-flip,
gate-skip, k3-loses-to-mixg): candidate sizes equal the
isolation bound on 3/4 and bound−549 on the flip item, 4/4
PASS hostile decode, enc_cpu 550.9, dec_cpu 11.56. Extra trials
spent exactly as the gate predicts (2 spends, 1 flip).

| split | kodak4 archive | merge8 archive | delta | vs cjxl e9 |
|---|---:|---:|---:|---:|
| tune isolation bound (12) | 4,984,411 | 4,984,960 (bound) | −549 (−0.011%) | +0.29% (bound) |
| **held-out tournament (12)** | **5,058,462** | **5,058,761** | **−299 (−0.006%)** | **+0.31%** |

Held-out run once, final candidate: 12/12 SHA-256 PASS hostile
decode, **1W/11T/0L** vs merge8, hdr27 8/12, hdr21 2/12,
hdr22 2/12 (same winner shape as merge8), extra trials spent
4/12, one flip (−299 B). Held generalizes the tune shape
(1 flip, 4 spends, ~0.01% gain) — real, tiny, and not a Kodak
gap closer: archive held stays **+0.31% behind cjxl e9**
(merge8 +0.31%; fast all-24 +0.25% unchanged, kodak4 is
archive-only). The two merge8 held hdr21 items stayed hdr21:
on Kodak the mixg best xf is 0/1 (tune 12/12, held spends were
second-xf near-ties), so the xf2 clamp was never the binding
constraint there — it binds on corpus flat-ui/helix class
(below). Encode CPU held 1,881.9 rusage-s total (avg
156.8/item); the 4 extra trials cost ≈63 CPU-s by
isolation-measured trial cost (≈15.8/item spent), i.e. ≈+3.5%
archive encode CPU on Kodak-like gated items (estimate;
merge8 held CPU was wall-only). Decode CPU 34.58 total,
unchanged format/path.

## Corpus archive (photo/footage + k3-gate classes, 7 items)

Candidate vs merge8 archive (paired rerun for photo/footage/
alpha; published merge8 sizes for helix/flat-ui-12/flat-art-13):
**1W/6T/0L**, aggregate 866,446 vs 867,536 (**−1,090**),
7/7 PASS hostile decode, enc_cpu 488.4, dec_cpu 3.74.

- photo-ish 116,642 hdr22, footage-1 262,224 hdr22, footage-3
  143,764 hdr22, alpha-photo 155,659 hdr18: exact ties,
  file-byte-identical to paired merge8 rerun (k3 gate skips,
  0 extra trials; paired enc_cpu 163.9 vs 160.6, rusage noise).
- cathedral-nave-helix 62,542 hdr21 tie: mixg best xf2,
  merge8 k3 xf0 trial 62,649, kodak4 xf2 trial 62,591 —
  true-best trial better, still loses to mixg by 49.
- **flat-ui-12 86,687 hdr27 vs merge8 87,777 hdr23 (−1,090)**:
  mixg best xf2 88,587, merge8 k3 xf0 trial 89,708 (lm won),
  kodak4 xf2 ext trial 86,687 wins outright. Enc_cpu 239.6 vs
  merge8 published 183.6 — the extra 4MP trial is the price
  (plus run variance); decode 1.47.
- flat-art-13 38,928 hdr25 tie (pixbit wins; extra xf1 trial
  40,752 vs base 40,757, −5, no flip).

Other classes never-worse only, as directed: no corpus
regression, one real win where the clamp actually bound.

## Compat / robustness

compat.py **23/23 PASS**: plain-fast, merge8-fast,
merge8+k4-fast, merge8+k4-edit byte-identical to merge8 ref on
flat-shapes/photo-ish/alpha-photo/cathedral-nave-mirror (16);
merge8-archive identical on helix; k4-archive helix (extra xf2
trial spent) and photo-ish (gate skip) hostile-env decode
exact and merge8-decoder exact (no format change);
deterministic helix archive k4; truncation half/20B rc=1;
mid bit-flip rc=1 no crash. Regen byte-identical (md5s above;
regen.log). ASan/UBSan (-fno-sanitize-recover=all,
detect_leaks=0) encode+hostile decode exact 2/2, zero
sanitizer reports: helix archive k4 62,542 hdr21 (extra xf2
trial path), flat-shapes plain fast 325 (asan.log).

## Verdict: KEEP (archive-only, gated) — small, honest

Keep mode 4 / gate 2 permille as an archive-tier candidate:
never-worse vs merge8 by construction and in every measured
row (Kodak held 1W/11T/0L, corpus 1W/6T/0L, tune subset
bound-exact or better), fixes the xf2/weighted clamp where it
binds (flat-ui-12 −1,090, helix trial −58), captures near-tie
second-xf flips on Kodak tune (−549) and held (−299) at
4 extra trials per 12 items. Cost is archive encode CPU:
≈+3.5% on Kodak-like gated items, +30% on the 4MP flat-ui
item (239.6 vs 183.6 published) for its −1.24% size win;
decode unchanged. It does **not** close the Kodak gap vs cjxl
(archive held +0.31% before and after) and does not touch
fast/edit (byte-identical). If archive CPU ever gets a budget,
gate 0 (true-best only, spends only when best xf is 2 or
weighted) keeps the flat-ui/helix-class fix and drops the
Kodak near-tie spends — that variant is one env knob away
(`HP_KODAK4_GATE=0`), unmeasured as a default. Candidate only;
install/site still Joshua's go. Next photo lever is not xf:
WP differential favors the already-best xf (mean +0.16%), so
bigger photo gains need pattern/context work in the host, not
more transform trials (sweep/weighted/xf2 on Kodak are
2.2–18% behind and dead as trials).

## Reproduce

```sh
cd ~/workspace/holopress/work-kodak4
./regen.sh
python3 bench_k4.py screen-tune.jsonl 4 "mixgarch=hp6merge8-ref:--only-mixg:HP_TIER=archive" "k3xf0=hp6merge8-ref:--only-mixg:HP_TIER=archive,HP_MIXG_CFG=0+0+1+128+10+0+16+65535+1+0+1+96+2,HP_MIXG_PASSES=4" "k3xf1=hp6merge8-ref:--only-mixg:HP_TIER=archive,HP_MIXG_CFG=1+0+1+128+10+0+16+65535+1+0+1+96+2,HP_MIXG_PASSES=4" -- tune
python3 analyze_screen.py screen-tune.jsonl
python3 bench_k4.py kodak-tune-archive.jsonl 4 "k4arch=hp6k4::HP_MERGE8=1,HP_KODAK4=1,HP_TIER=archive" -- kodim07,kodim03,kodim15,kodim09
python3 bench_k4.py corpus-archive.jsonl 4 "k4arch=hp6k4::HP_MERGE8=1,HP_KODAK4=1,HP_TIER=archive" -- photo-ish,footage-1-crop512,footage-3-crop512,alpha-photo,cathedral-nave-helix,flat-ui-12,flat-art-13
python3 bench_k4.py corpus-archive.jsonl 4 "m8arch=hp6merge8-ref::HP_MERGE8=1,HP_TIER=archive" -- photo-ish,footage-1-crop512,footage-3-crop512,alpha-photo
python3 compat.py
python3 bench_k4.py kodak-held-archive.jsonl 4 "k4arch=hp6k4::HP_MERGE8=1,HP_KODAK4=1,HP_TIER=archive" -- held
```
Data: `screen-tune.jsonl` (36), `kodak-tune-archive.jsonl` (4),
`corpus-archive.jsonl` (11), `kodak-held-archive.jsonl` (12),
`compat.log`, `regen.log` — Kodak per-item rows local only, not
pushed. Corpus: `../work-cjxl2/corpus/*.rgba` +
`../work-flat2/corpus.py`.
