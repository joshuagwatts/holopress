# HoloPress per-tile cascade benefit gate (work-tilegate, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Codec only; no install,
no site push, REPORT.md/mainline/other dirs untouched. Base =
`work-merge3/holopress6.c` (copied to `base.c`, binary `hp6merge3`)
+ `patch_oracle.py` (diagnostics) + `patch_tilegate.py` (asserts
every hunk, `regen.sh` regenerates from pristine copies,
byte-identical verified md5 holopress6.c 9fb7077a…,
cascade.inc.c bbad03f3…). Ideas only, clean-room integer.
Every size is a real run, SHA-256 exact RGBA PASS incl. hidden RGB
under alpha=0, decode under hostile env: 36/36 final tournament
rows + 1/1 archive spot + all sweep rows cited. Times are child
CPU on a heavily contended VM — upper bounds; sizes deterministic.
Build: `gcc -O3 -march=native -o hp6tile holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `HP_MERGE3=1 HP_TILEGATE=1` adds tilegate candidate after
plain cascade (never-worse); `+HP_TG_REPLACE=1` replaces the plain
cascade trial with tilegate. `--only-casc` + `HP_TILEGATE=1`
isolation. Default behavior without `HP_TILEGATE` unchanged.

## What was built

Mode TILEGATE, hdr[3]=14, hdr[8]=32 (so merge3 base decoder
rejects cleanly rc1 instead of falling through). Payload 12B
header [8B CascCfg, tile, update, 0,0] + arithmetic stream that
starts with per-tile-channel on/off flags (64×64 default; 32/128
swept; order ch,ty,tx; context ch+left+top flag, adapt4), then
the merge3 cascade D/J host stream unchanged except off
tile-channels code host residual only (no esc bits, no set find).
Same host scout hint as merge3 (D alpha frames, J otherwise),
plus an extra J-host tilegate trial when the hint is D but a
flat2 candidate was within 25% of tournament best (flat-art
class: D-hint plain cascade 44,131, J tilegate 42,349).

Encoder decision = scout-gated trial: sampled simulation
(stride 2 in x) of the cascade sets/esc/tree probs and the
cheaper-of decision, residual cost estimated from median-
predictor residual magnitude (table 2.2+1.1·log2|r| bits, r=0
≈0.05 bit — calibrated, see below). Per tile-channel mean
simulated delta vs per-channel threshold: ch0 (alpha) always
off, ch1 (G) +0.100 bit/sample in J host / −0.100 in D host,
ch2/ch3 0. Off-tile state handling is host-split: D host
freezes sets (update=0); J host updates sets AND shadow-trains
esc/tree probs toward would-be hit availability (update=4) —
the single biggest size lever after the gate itself
(alpha-photo 173,755 update-sets-only → 171,977 shadow;
alpha-cathedral update=1 81,801 is the one item where plain
set-update beats shadow 82,439).

## Oracle ceiling (why per-tile, measured first)

Per-tile-channel realized Q8 delta (residual-only cost − chosen
cascade cost) instrumented in the encoder (`HP_TG_ORACLE=1`,
oracle.txt). Oracle-off gain at tile64: alpha-1 347B,
alpha-photo 449B, alpha-cathedral 1,346B, mirror 254B,
flat-art-13 (D) 247B, photo-ish 536B (cascade delta net
negative), footage-1 821B (net negative). Tile32 oracle gains
only slightly more than 64 (alpha-1 476 vs 347, cathedral
1,409 vs 1,346); tile128 less (222 / 1,301). Q8 delta
overstates where J-host residual probs starve (warm off):
flat-art J Q8 delta +25k yet cascade actually loses to host
control 44,370 vs 42,243 — the scout residual table had to be
calibrated against real host sizes, not Q8 delta. Local
(left/top) pair-repeat proxy is useless for ch2/ch3 (hits come
from exact-G deterministic mapping, rep≈0.07 at 99% hit rate);
the scout must simulate the sets.

## Tournament vs merge3 (fast tier, 12 items, 36/36 PASS)

| item | merge3 | tilegate (both) | tg-replace |
|---|---:|---:|---:|
| alpha-1 | 233,772 | **233,650** | 233,650 |
| alpha-2 | 217,917 | **217,883** | 217,883 |
| alpha-3 | 299,894 | 299,894 | 300,028 |
| alpha-4 | 242,899 | **242,764** | 242,764 |
| alpha-photo | 173,892 | **171,977** (−1.1%) | 171,977 |
| alpha-cathedral | 83,825 | **82,439** (−1.7%) | 82,439 |
| cathedral-nave-mirror | 63,613 | 63,613 | 63,924 |
| flat-art-13 | 44,131 | **42,349** (−4.0%) | 42,349 |
| photo-ish | 124,722 | 124,722 | 124,722 |
| screenshot-1 | 291,999 | 291,999 | 291,999 |
| footage-1-crop512 | 299,134 | 299,134 | 299,134 |
| footage-3-crop512 | 158,431 | 158,431 | 158,431 |
| **total** | 2,234,229 | **2,228,855 (−0.24%)** | 2,229,300 (−0.22%) |

Both-mode: 6 wins / 6 ties / 0 losses, never-worse by
construction (superset of candidates) and measured.
Replace-mode: same wins except alpha-3 +134 and mirror +311
regressions vs merge3 — scout misses there; replace is NOT
never-worse, both-mode is the keep form. Alpha-1..4 total
994,482 → 994,191 both-mode (cjxl 974,409 still ahead).
flat-art-13 42,349 vs cjxl 41,692 (+1.6%, was +5.8%).
alpha-photo 171,977 vs cjxl 156,445 (+9.9%, was +11.2%).
Photo/footage/screenshot: tilegate trial loses to tournament
best as cascade did (photo trial 127,318 vs casc 127,900;
footage-3 trial 162,150 vs casc 165,524; screenshot gated out
by flat2-winner scout, isolation 293,778 vs casc 300,147).
Archive spot: tilegate-archive alpha-cathedral **82,439**
PASS (merge3 archive cascade 83,825); cascade/tilegate trial
sizes are tier-independent, so archive = min(merge3 archive,
tilegate trial) elsewhere (alpha-photo archive VS2 171,393
still wins).

## CPU (isolation, interleaved min-of-3, cpu.py/cpu.json)

Encode CPU is WORSE than plain cascade almost everywhere —
the stride-2 scout simulation costs more than off-tile savings
except footage: alpha-1 D 0.925→1.895s, alpha-photo
0.217→0.268, alpha-cathedral 0.130→0.181, mirror
0.112→0.148, flat-art J 0.275→0.553, photo 0.134→0.154,
screenshot 0.966→1.902; footage-1 0.354→0.343. Decode CPU is
BETTER everywhere (off tiles skip find/esc/tree):
alpha-1 0.681→0.599 (−12%), alpha-photo 0.137→0.108,
mirror 0.070→0.059, flat-art 0.193→0.163, photo
0.090→0.055 (−39%), footage 0.207→0.158, screenshot
0.657→0.532. Tournament encode CPU therefore rises in
both-mode (extra trial) and replace-mode (scout); this lane
buys size + decode CPU, not encode CPU. Stride-4 scout halves
scout cost but loses size (alpha-photo 174,306, mirror
64,512; flat-art 42,294 and alpha-1 D 233,740 actually
improve) — kept stride 2.

## Sweep verdicts

Tile 64 KEEP (32: alpha-photo 180,648, cathedral 85,322;
128: alpha-photo 173,279, cathedral 84,714, flat 42,474 —
all worse than 64 at same params). Residual table: a=1.6
starves ch2 (alpha-photo 184,628, scout turns ch2 off);
a=2.2 KEEP; a=2.8/3.4 keep alpha-photo on but cathedral/
mirror/flat drift worse. ch1 threshold J +100 milli-bits
KEEP (0: cathedral ch1 subset on, 84,742; off-all ch1:
cathedral 84,312, mirror 63,613 — shadow update changed the
optimum). Update modes: D freeze KEEP (alpha-1 233,650 vs
set-update 234,483); J shadow KEEP (above); esc-only /
tree-only / slow-shadow all between set-update and shadow on
total. Warm-on J cascade (not tilegate) measured separately:
screenshot 294,144, cathedral 83,430, alpha-photo +1,786 —
content-split, not folded in.

## Compat / robustness (compat.py)

Base (merge3) files decode in tilegate PASS. Tilegate hdr14
files reject rc1 in base decoder (hdr[8]=32 route). Truncation
half/20B/9B, mid-stream bit-flip, bad tile/update/host/setmax
header bytes: reject rc1, no crash (mirror/alpha-1/flat-art).
Found+fixed during lane: off-tile residual decode initially
used uncapped exp residual — corrupt flat-art streams segfaulted
(off tiles bypass hit-index validation); now exp capped at 10
and value range-checked per channel, valid streams unchanged.
Decoder validates tile∈{32,64,128}, update∈0..7, CascCfg
ranges. Decode integer-only; float only in scout/residual
table init (encoder).

## Verdict / integrator notes

KEEP as both-mode tournament candidate (`HP_TILEGATE=1`
alongside plain cascade): −5,374B total on this bench, wins
concentrated alpha-photo/alpha-cathedral/flat-art-13,
never-worse, decode faster. KILL replace-mode as default
(alpha-3/mirror regressions) and kill the encode-CPU claim
(scout costs more than it saves; a cheaper scout statistic
that preserves ch2/ch3 deterministic-mapping detection is the
open problem — sampled set simulation is the floor so far).
Next levers: per-tile update-mode choice (cathedral wants
set-update, alpha-photo shadow), scout with shadow residual
probs instead of static table, tilegate inside archive VS2
host for alpha-photo, extra-J gate widening check on flat
corpus before integrator adoption. Candidate only; install/
push still Joshua's go; site frozen.

## Reproduce

```sh
cd ~/workspace/holopress/work-tilegate
./regen.sh   # base.c+cascade.inc.c.orig -> holopress6.c, hp6tile
# hp6merge3 in dir = merge3 binary built pre-patch; rebuild it in
# ../work-merge3 (base.c here now includes the tilegate cascade.inc.c)
python3 bench.py "merge3-fast|tilegate-fast|tg-replace-fast" all final.jsonl
python3 bench.py "tilegate-archive" alpha-cathedral archive-c.jsonl
python3 cpu.py
python3 compat.py
# isolation: HP_CASC_CFG=1,2,64,4,1,0,2,0 HP_TILEGATE=1 ./hp6tile e W H --only-casc
# oracle:    HP_CASC_CFG=... HP_TG_ORACLE=1 ./hp6tile e W H --only-casc
```
Data: `final.jsonl` (36 rows), `cpu.json`, `oracle.txt`,
sweep jsonl (`tg*.jsonl`, `baseline.jsonl`, `warm.jsonl`).
Corpus: `../work-cjxl2/corpus/*.rgba` + `../work-flat2/corpus.py`.
