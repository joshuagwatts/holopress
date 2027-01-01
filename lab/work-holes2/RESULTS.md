# HoloPress holes2 — bias729/cfg10 trials on screenshot + helix

Creator: Joshua Garrett Watts / Holowatts. Candidate only, no
mainline install, no site, no github push. Clean-room
fixed-point; no fm4/PAQ/libjxl/AGPL/GPL/Grok code.

Base = merge11 (`~/workspace/holopress/work-merge11/`,
holopress6.c md5 f2d2fa53…, bitmix.inc.c md5 bcfd6ebb…,
archive 4,370,569). This lane adds archive tournament trials
only, behind `HP_HOLES2` (unset = byte-identical merge11
trial set, compat-verified below). No format change: added
trials use merge11 hdr32/cfg10 signaling. Regen:
`./regen.sh` (bitmix.merge11.inc.c → patch_holes2.py →
bitmix.inc.c md5 eb016197…, hp6holes2 + bmh2).

## Headline (full archive corpus, SHA-256 exact hostile decode)

- **Screenshot-1: 243,144** (merge11 243,426, −282, −0.12%;
  fm4 242,698, **+446, +0.18%**, was +0.30%). Winning added
  trial: T1 `1,15,255,0,9,224,42,239,40` + cfg10=18
  (hash-wide + copy-ext 84–87, **no bias729** — bias729
  loses on screenshot, below).
- **Helix: 55,484** (merge11 55,781, −297, −0.53%;
  fm4 55,135, **+349, +0.63%**, was +1.17%). Winning added
  trial: T2 `13,15,255,64,73,194,42,255,241` + cfg10=27
  (bias729 + hash-wide + copy-ext 80–83 + copy-ext 84–87).
- **Archive 32, HP_HOLES2=2 (4 added trials, gated):
  4,365,851 vs merge11 4,370,569 (−4,718, −0.108%,
  17W/15T/0L, 32/32 PASS)** — never-worse per item
  (min-selection + exact abort). Enc_cpu 3,025.8 vs
  2,388.9 (**+26.7%**); dec_cpu 142.9 vs 123.1 (+16.1%)
  (per-child rusage; VM-contended wall not quoted).
- HP_HOLES2=1 (only the 2 hole trials above): archive
  **4,368,855 derived exact** from trial logs of the
  ungated run (−1,714 vs merge11, 12W/20T/0L; aborted
  trials cannot have won, so per-item min is exact).
  Its enc_cpu was not separately benched — do not quote
  a number for it.
- Cathedral six archive **345,244** (merge11 347,570;
  fm4 384,803, −10.28%). Flat-art-1 unchanged 319,027
  (+2.61% vs fm4 310,913). Flat-ui-12 74,976 (−1,042),
  mirror 51,855, flat-shapes 204.
- Fast tier unchanged by construction (bitmix archive-only):
  holes2x-fast byte-identical file_sha to merge11-fast on
  flat-shapes/helix/flat-art-13/screenshot-1, 4/4 PASS
  (`fast-subset.jsonl`). Full fast-34 not re-benched.
- 5–10% better on all fronts NOT achieved: screenshot
  +0.18%, helix +0.63%, flat-art-1 +2.61% vs fm4;
  archive enc_cpu +26.7% at level 2.

## What was tried (95 forced-trial screening rows, all PASS)

Screening = `sweep.py`/`bmh` harness, forced single trial,
hostile-env SHA-256 decode per row (`screen1–5.jsonl`).
cfg10 bits: 1 bias729+bsh8, 2 hash-wide, 4 lit-ext 72–75,
8 copy-ext 80–83, 16 copy-ext 84–87, 32 succ slots,
64 smap+1, 128 bundle.

Screenshot T1 (base 243,426): bias729 alone **243,598
(+172, loses)**; +hash-wide 243,495; +lit-ext 243,618;
+copy-ext80 243,637; +succ 244,297; +smap 243,597;
+bundle 243,667; full 255: 243,901. Copy-ext84 is the
lever: cfg10=16 → 243,215; **18 (hash+copy84) → 243,144**;
17 (bias+copy84) → 243,396; 19 → 243,295; stacks
22/26/50/82/146 all worse than 18. Bias adapt bsh
5/6/7/9 on cfg10=17: 243,496/243,434/243,532/243,329 —
slower adapt less harmful, never beats no-bias. FH-style
cfg2=11 identical size; cfg3=253 worse (243,691).
Cross-trials T0/T2/T3/FH + bias729: 246,509–256,757, dead.

Helix T2 (base 55,781): bias729 alone 55,659 (−122);
hash-wide alone 55,662 (−119); **bias+hash (3) 55,537**;
+copy80 (11) 55,495; +copy84 (19) 55,522;
**+both copy-ext (27) 55,484**; +lit-ext (31) 55,482
(−2, rejected as unmeasured-stack noise); +smap (91)
55,485; +succ (59) 55,521; bundle (129) 56,785 dead;
full 255: 56,551 dead. No-bias 26: 55,609 (bias worth
−125 in stack). bsh 6/7/9/10 on cfg10=3:
55,572/55,544/55,534/55,534 vs bsh8 55,537 — bsh8 kept.
cfg2=11 identical; cfg3=253 worse. Cross-trials dead.

## Controls / overfit check (forced candidate trials)

The winning stacks generalize within their trial family,
which is why level 2 exists:

- T1+cfg10=18 wins screenshot (−282), flat-art-13
  32,958 (−83), flat-logo-7 7,399 (−31); loses
  cross-family (mirror 74,613, flat-ui-12 84,257,
  flat-art-1 333,525, helix 73,835) — tournament min
  protects size, gate (below) protects CPU.
- T1+cfg10=19 (bias variant) wins flat-art-13 32,731
  (−310, best there) but loses flat-logo-7 (+12);
  screenshot 243,295. Added as level-2 trial 7.
- T2+cfg10=27 wins helix (−297), curved 59,509 (−294),
  flat-logo-3 21,666 (−243), flat-logo-10 68,736
  (−228); loses cross-family (mirror 53,274,
  flat-ui-12 76,679, screenshot 254,611).
- T3+cfg10=27 (same stack on the other idcode trial)
  wins mirror 51,855 (−333), mandala 63,336 (−603),
  flat-ui-12 74,976 (−1,042). Added as level-2 trial 8.
  Full-corpus level-2 wins also: coffer −444, crypt
  −355, logo-11 −41, logo-8 −31, logo-alpha-2 −134,
  logo-alpha-4 −48, flat-shapes −2.
- Overfit risk: cfg10 subsets were screened on the two
  holes, but every added trial also wins ≥2 control
  items in-family; no trial is hole-only. Remaining
  risk is CPU on unseen classes, not size (min-selection).

## CPU gate (load-bearing for the +26.7%)

Ungated level-2 archive enc_cpu was 3,511.3 (+47.0%):
photo/alpha/footage items burn 4 added trials that all
exact-abort late. Gate in patch: added trials run only
if at least one merge11 trial (0–4) completed against
the host limit (`t==5 && use3 && holes2 && !best →
break`). Every measured win had a completed trial 0–4,
so gated sizes are per-item identical to ungated
(verified, 32/32), enc_cpu 3,511.3 → 3,025.8.
Tradeoff stated plainly: an unseen item where trials
0–4 all abort but a cfg10 trial would have beaten the
host now misses that win; never-worse vs merge11 still
holds by construction. Flat-art-1/screenshot still pay
full added-trial cost (trials complete there).

## Compat / robustness

- `compat.py` 33/33 (`compat.log`): no-HOLES2 binary
  byte-identical to merge11 `hp6merge11` on
  flat-shapes/helix/flat-art-13 archive+fast; holes2x
  hostile-env SHA-exact on the same three (204/55,484/
  32,731, hdr32); helix truncations (half/20/9) +
  bitflip clean rc=1; edges 1×1/64×1/1×64/16×16/37×23
  exact under all 4 added-trial cfgs.
- ASan+UBSan harness (`bmh2-asan`,
  `-fno-sanitize-recover=all`, leak detection off):
  helix cfg10=27, flat-art-13 cfg10=19, screenshot-1
  cfg10=18 forced encode + hostile decode SHA-exact,
  no sanitizer reports (`asan.log`).
- bsh env lever (`bitmix_bsh.inc.c`/`bmh_bsh`) is
  screening-only, NOT in the candidate; candidate
  decode needs no env beyond the file's cfg10 byte.

## Files / reproduce

`screen1–5.jsonl` (95 rows), `archive-holes2x.jsonl`
(ungated 32), `archive-gated.jsonl` (final 32),
`fast-subset.jsonl`, `compat.py`/`compat.log`,
`asan.log`, `patch_holes2.py`, `sweep.py`, `bench.py`,
`regen.sh`. Base sources copied from work-merge11
(holopress6.c + *.inc.c + harness.c); only
bitmix.inc.c is patched.

```sh
cd ~/workspace/holopress/work-holes2
./regen.sh
python3 compat.py
timeout 7200 python3 bench.py holes2x-archive archive 4 archive-gated.jsonl
timeout 7200 python3 bench.py holes2-fast archive 4 archive-lvl1.jsonl  # not run here
```

Verdict: **keep as candidate, level choice is the
coordinator's** — level 1 (2 hole trials) closes
screenshot +0.30%→+0.18% and helix +1.17%→+0.63% vs
fm4 with archive −1,714 derived; level 2 adds
−3,004 more (17W/15T/0L) at measured enc_cpu +26.7%
gated. Neither reaches fm4 on the holes. Next levers:
screenshot copy-ext model depth (bias729 is dead there),
helix remaining +349, decode-CPU trim, gate refinement
for flat-art-1-class waste. Install/site Joshua go.
