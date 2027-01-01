# Pattern-basis lane (hdr28) — RESULTS (wrap, existing data only)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/GPL/AGPL/Grok code. Base: merge8. Candidate only —
no install/site/GitHub. Kodak aggregates only (no per-item Kodak
rows in this file; images read in place, not redistributed).

## Verdict: KEEP as candidate lane, KILL as proven/merge-ready

Isolation win is real and large on the measured tune subset
(-1.39% vs the same mixg host without pattern), hash-exact on
every counted row. But held-out Kodak, fast tier, and the
env-gated tournament (HP_PATTERN=1, min-selection vs merge8)
were **not measured**: `kodak-fast-held.jsonl` and
`kodak-archive.jsonl` are both 0 bytes; `final.log` /
`kodak-archive.log` show only task counts (12 / 24) before the
runs died in drain (3 prior agents errored there). Per wrap
instructions no new large screens were run. Therefore:

- **No never-worse claim.** The tournament hook exists in code
  (HP_PATTERN gate, min wins, spend gate HP_PB_GATEPCT default
  3% fast / 2% archive, size 64K–4M px) but was never bench-
  measured; everything below is **isolation** (`--only-mixg`),
  not tournament.
- **No held-out claim.** Tune = odd kodim, held = even kodim
  (bench_kodak.py split). All 94 screen rows are 4 tune items;
  held n=0.

## What it is

hdr28 = mixg host + ext bit128. Per-tile fitted predictor
classes (ids 22..22+K-1) added to the tilemap predictor pool,
plus 8 fixed directional predictors (ids 54–61, measured
contribution ~0, see pbnd). Tiles clustered (orientation ×
activity seed, Lloyd iters), per class×channel ridge least
squares, mode 2 = WP19 + correction over a 12-tap radius-3
stencil + optional 2 prev-channel gradient terms + intercept.
Weights Q6 int8 (intercept int16), transmitted with the tilemap
in a counted blob (zstd when smaller, raw fallback flag).
Decode integer-only, no float in decode path; alpha = MED.
Env scout knobs (encode only): HP_PB_K/MODE/CROSS/DIR/ITERS/
RIDGE/EXCL/TMAP/STRIDE/PEN. Final defaults in pattern.inc.c:
K=24, mode=2, cross=2, dir=0, iters=3, ridge=10‰.

## Measured: Kodak tune-4 isolation, archive tier

Host for every row: `hp6pattern --only-mixg HP_TIER=archive
HP_MIXG_PASSES=2 HP_MIXG_CFG=0,0,1,128,10,0,16,65535,1,0,1,96,EXT`
(base EXT=2 hdr27; pattern EXT=130 = +128; tile16 EXT=162 =
+128+32; per-channel tilemap EXT=178). Hostile-env decode,
SHA-256 exact RGBA required to count: **94/94 rows PASS**
(screen1 20 + screen2 40 + screen2b 10 + screen3 24), all
pattern rows hdr28, base hdr27. Aggregates over the same
4 tune items (paired); duplicate pbm2 rows deduped (one item
differed by 1 B between runs: 310,710 vs 310,711 — noted, first
occurrence used).

| variant | bytes (4 tune) | vs base | enc_wall Σ | dec_wall Σ | blob stored Σ |
|---|---:|---:|---:|---:|---:|
| base (hdr27, no pattern) | 1,638,214 | — | 619 s | 229 s | 0 |
| pbm0 (mode0 lin) | 1,642,753 | +0.28% | 520 s | 214 s | 2,307 |
| pbm1 (mode1 medcorr) | 1,629,599 | −0.53% | 731 s | 192 s | 3,261 |
| pbm2 (mode2, K16, tile32) | 1,621,564 | −1.02% | 805 s | 217 s | 3,194 |
| pbk8 | 1,622,618 | −0.95% | 708 s | 246 s | 2,098 |
| pbk24 (tile32) | 1,621,176 | −1.04% | 1,039 s | 266 s | 4,055 |
| pbk32 (tile32) | 1,621,231 | −1.04% | 1,421 s | 230 s | 4,789 |
| pbx2 (cross2, tile32) | 1,620,864 | −1.06% | 1,022 s | 304 s | 3,296 |
| pbx2k32 (tile32) | 1,619,912 | −1.12% | 1,699 s | 254 s | 5,361 |
| pbt16 (K16, tile16) | 1,616,592 | −1.32% | 875 s | 239 s | 5,887 |
| t16k32 | 1,616,523 | −1.32% | 1,210 s | 219 s | 8,559 |
| t16x2 (K16 cross2 tile16) | 1,616,333 | −1.34% | 1,378 s | 263 s | 5,989 |
| t16k24 (defaults, tile16) | 1,616,202 | −1.34% | 786 s | 131 s | 7,324 |
| pbx2k32t16 | 1,615,929 | −1.36% | 1,912 s | 352 s | 8,877 |
| **t16k24x2 (best)** | **1,615,468** | **−1.39% (−22,746 B)** | 932 s | 162 s | 7,437 |
| t16ch (per-channel tilemap) | 1,621,630 | −1.01% | 502 s | 141 s | 15,021 |
| t16k32x2ch | 1,619,240 | −1.16% | 1,196 s | 207 s | 19,297 |

Also measured, all tile32 K16 mode2 unless noted, all worse
than pbm2/tile16 line: pbnd (dir off) 1,621,573 ≈ pbm2
(directional ids contribute ~0 — kill dir), pbex 1,622,089,
pbr3 (ridge 3‰) 1,622,790, pbpen30 1,623,145, pbx2k32r3
1,620,198. `pball` incomplete (2/4 rows, 773,200 B) — excluded
from ranking. Offline prototype (screen_offline*.log, heuristic
residual cost, not codec bytes) pointed the same way: cross2 +
K32 + ridge ~0.003 best of the offline grid; superseded by the
C screens above.

Reading: mode2 ≫ mode1 ≫ mode0 (kill 0/1). Tile16 is the
second-biggest lever (−0.30 pp over tile32 at K16). K24+cross2
on tile16 adds only −734 B (−0.045 pp) over t16k24 and
−1,124 B over pbt16 — most of the win is already in
K16/tile16/mode2. Per-channel tilemap kills itself on blob
overhead (15–19 KB stored vs 5.9–7.4 KB) — kill ch.

## Overhead / CPU (from logs)

- Blob overhead is **inside** every byte total above (net win
  after overhead). Best config: stored blob Σ 7,437 B over
  4 images (~1,859 B/image; tilemap 1,536 B + weights 1,152 B
  raw each, zstd-stored), i.e. ~0.46% of output bytes spent to
  save 1.39%.
- CPU: screen rows carry **wall only, no enc_cpu** (older
  bench), run under parallel contention — treat as relative,
  not absolute. Best config enc_wall Σ 932 s vs base 619 s
  (+51%); t16k24 786 s (+27%) for −0.045 pp less saving;
  pbt16 875 s (+41%). pbx2k32t16 1,912 s (+209%) for −1.36% —
  CPU-inefficient, kill. Decode wall sums are noisy under
  contention (131–352 s across variants, base 229 s); no
  decode-cost claim either way. Archive tier is already the
  slow tier; a fast-tier pattern config was never screened.

## vs merge8 / cjxl (context aggregates, NOT paired)

These are published merge8 aggregates (REPORT.md merge8 round),
different measurement (full tournament, all-24 / held-12) from
the tune-4 isolation above — no subtraction across the two is
valid:

- merge8 Kodak fast all-24: 10,038,328 B (+0.25% vs cjxl e9;
  held +0.56%, tune −0.06%).
- merge8 Kodak archive held-12: 5,058,761 B (+0.31% vs cjxl).
- Pattern lane paired numbers exist only vs its own isolation
  host (table above). Whether −1.39% tune-4 isolation survives
  tournament selection, held items, and fast tier is exactly
  the unmeasured part. If it transferred unchanged it would
  more than cover merge8's +0.25%/+0.31% cjxl gap — that is
  arithmetic, not a result.

## Compat

`compat.py` run at wrap (was missing; small items only,
`compat.log`): **16/16 PASS**. Plain and HP_MERGE8=1 fast
encodes byte-identical to `hp6merge8-ref` on flat-shapes /
gradient / photo-ish (pattern off = merge8 bytes). hdr28
isolation encode (photo-ish, archive only-mixg) hostile-env
decode SHA-exact, deterministic re-encode, raw-blob
(HP_PB_TMAP=0) decode exact; truncation (half, 20 B) and
corrupt blob K=99 → rc1; bitflip → rc1, no crash; hdr28 file
in merge8 decoder → no crash (rc0, garbage tolerated, hdr8=1
guard); merge8 hdr22 file decodes SHA-exact in pattern binary
under hostile env. No ASan run exists for this lane.

## Files / reproducibility

- `hp6pattern` (pattern), `hp6merge8-ref` (merge8 reference).
- Source: `base.c` + `*.inc.c.orig` → `patch_pattern.py` →
  `holopress6.c` (md5 705d281c…) + `mixg.inc.c` (435a882e…) +
  `pattern.inc.c` (c3f3c1c4…), hashes match `regen.log`
  (11 + 17 asserted hunks, regen-built).
- Data: `screen1/2/2b/3.jsonl` (94 rows, all PASS),
  `screen_offline*.log`, `agg.py` (aggregator),
  `bench_kodak.py` (tune/held split, hostile decode, SHA check),
  `bench.py` (corpus/tournament variants, unused in final data),
  `compat.py`. Empty: `kodak-fast-held.jsonl`,
  `kodak-archive.jsonl` (drain deaths, see Verdict).

## Next (only with Joshua's go; not run here)

1. Held-12 archive + fast all-24 isolation, best config
   t16k24x2 vs base host — the missing generalization check.
2. Tournament HP_PATTERN=1 vs merge8 on corpus + Kodak
   aggregates, enc_cpu (wait4) not wall — only then any
   never-worse claim.
3. CPU trim: t16k24 (+27% wall) vs t16k24x2 (+51%) is the
   price/bytes frontier to beat; stride/iters ablations
   unmeasured.
