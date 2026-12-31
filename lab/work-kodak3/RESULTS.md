# HoloPress Kodak3 — WP tile predictors in mixg (hdr27) (work-kodak3, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate
only, no mainline install, no site/GitHub push. Base = merge7
candidate (`holopress6.c.orig` md5 6104488f… + `mixg.inc.c.orig`
md5 d1a60c8d… = work-merge7; other `*.inc.c` merge7 as-is).
Candidate = `./regen.sh` (asserted `patch_kodak3.py`, atomic
writes) builds `hp` + `hp-merge7-ref`. Generated md5s:
holopress6.c bbd7a1ee…, mixg.inc.c 0ea6f05b…. Clean-room integer
ideas only; no libjxl/fm4/PAQ/AGPL/GPL code, no Grok code run
(WP18/19 are the tree's own work-search predictors). Every size
below is a real run, SHA-256 exact RGBA PASS, decode under
hostile env, or not counted. Wall times are contended upper
bounds (shared 1.5-CPU VM, parallel lanes; load >10 at times) —
ratios are indicative only, no CPU claim is made from them.
Kodak images were read in place from `../work-kodak/kodak`, not
copied/redistributed; aggregates only here, per-item rows stay
in local `*.jsonl` (not pushed).

Build: `gcc -O3 -march=native -o hp holopress6.c -l:libzstd.so.1 -lm -lpthread` (or `./regen.sh`).

## Env (exact)

- **Candidate: `HP_MERGE7=1 HP_KODAK3=1 HP_TIER=fast|archive`**
  (defaults baked in: ext=2, flags=96, passes=4, xf = mixg's
  best xf, one trial).
- Plain and `HP_MERGE7=1`-only encode byte-identical to merge7
  (compat below; every kodak3 path is env-gated or ext-gated,
  ext=0 mixg is byte-identical — screen e0 reproduced the
  inherited screen1 mix0 aggregate exactly).
- Scout overrides, never default: `HP_KODAK3_EXT` (ext bits),
  `HP_KODAK3_PASSES`, `HP_KODAK3_FLAGS`, `HP_KODAK3_XF=2`
  (second xf trial), `HP_MIXG_CFG=…,ext` with `--only-mixg`
  (isolation; hdr27 iff ext≠0, else hdr21).

## Split / overfit disclosure

Kodak 24 split **tune = odd, held-out = even** (12/12, kodak2
split). All design choices (ext bits, passes, gate) were
selected on tune measurements only (4-item tune subset for
screening, then full tune-12 tournament); held-out was run
once, for the final candidate. Caveat as kodak2: prior lanes
published all-24 aggregates, so held-out is held out from
*this lane's* design selection, no stronger claim.

## What was built

Inherited state (previous agent, errored mid-work): patch with
seven ext bits in mixg payload byte 15 (hdr[3]=27, hdr[8]=1),
tournament hook after mixg, `screen1.jsonl` merge7-only probes.
Continued, not restarted. Fixes made before any measurement
counted: tile-pred index gating (rap/WP21-only combos could
never select their pred, and non-contiguous ext combos failed
decode validation — now membership validation for tilepred
18/19/20/21 against ext bits, in encoder selection, cfg
validation, and decoder); `g_wp_tile` means ext2 only;
adapter weights transmitted whenever tilemap uses pred17
(fast ext2 scoring includes p14 without a fit); tilesz16
locked against `HP_TILESZ` env; UBSan negative-shift fix in
the bias update (ext8/flags1, size-identical).

Ext bits screened (payload byte15): 1 = six extra property
models 16–21, 2 = WP18/19 tile predictors, 4 = regime-adapter
pred20 (256 B transmitted weights), 8 = LMS2+bias correction,
16 = per-channel tilemap, 32 = 16px tiles, 64 = stateful
WP21 tile pred. Plus flags2048/4096 = new-model prior 0 / ÷8.

**Kept: ext=2 only.** Root cause it works: merge7 mixg could
score WP18/19 in tile selection but its literal path called
`predict_var_ch(18/19)` = MED default, so WP was never
actually available to mixg (the inherited tpn17 probe,
−3,098 on tune-4, was undecodable and understated it).
Kodak3 routes tilepred 18/19 through the real `predict_at`
WP in literal/neighbor residuals, encode and decode alike.
Tournament trial: after mixg, gated on mixg having run,
n≥65,536, and mixg within 2% of current best (else the ext
gain cannot flip the winner — this skips exactly the
photo/esc-host items and all controls below); one extra
mixg trial at mixg's best xf, ext=2, **4 parse passes**
(fast default 2; passes keep the best pass, so size is
monotone in passes). Min-selection vs all merge7 candidates
⇒ never-worse by construction; downstream lm/escmix state
is save/restored (measured ties below support it).

## Screening (tune-4 subset, only-mixg xf0 fast, aggregates)

Base e0 = 1,933,880 (4/4 PASS). Deltas vs e0:

| variant | delta | verdict |
|---|---:|---|
| e2 WP18/19 tile | **−16,698** | KEEP |
| p3 passes=3 (ext0) | −1,838 | KEEP as passes |
| e32 tilesz16 | −376 | combo test |
| e4 regime adapter | +1,024 | KILL (=256 B/item overhead, tilemap unchanged in e6) |
| e64 WP21 | +5,964 | KILL (e66 = e2 exactly: never selected vs WP18/19) |
| e16 tilech | +8,763 | KILL (tilemap overhead + selection noise) |
| e1 extra models | +9,537 | KILL (prior 0: e3f0 still +9,719 vs e2; prior÷8 same) |
| e8 LMS2 | +779,506 | KILL (unstable as implemented, weights saturate) |
| e34 WP+tilesz16 | −12,350 | KILL (worse than e2 by 4,348) |
| e18 WP+tilech | −9,327 | KILL |
| e50 WP+tilech+tilesz16 | +8,991 | KILL |
| e2p3 / **e2p4** | −18,351 / **−19,088** | KEEP passes=4 |
| e2p3 xf1 | −2,956 | xf = mixg best xf confirmed |

All screening rows SHA-256 PASS hostile decode (36 + 32 + 8
rows, screen2/3/4.jsonl), plus inherited screen1 (41 rows,
tpn17 undecodable by design of that probe, excluded).

## Final tournament (fast, aggregates only)

cjxl e9 from work-kodak (all-24 10,013,159; held 5,042,900
per merge7 RESULTS). Merge7-fast baseline from work-merge7.

| split | kodak3-fast | merge7-fast | delta | W/T/L | vs cjxl e9 |
|---|---:|---:|---:|---|---:|
| tune (12) | 4,967,220 | 4,998,814 | −31,594 (−0.63%) | 10/2/0 | **−0.06%** |
| **held-out (12)** | **5,071,108** | 5,092,591 | **−21,483 (−0.42%)** | **10/2/0** | **+0.56%** |
| all 24 | **10,038,328** | 10,091,405 | **−53,077 (−0.53%)** | 20/4/0 | **+0.25%** |

24/24 SHA-256 PASS hostile decode. Held-out verdict:
**generalizes** — same 10W/2T shape as tune, hdr27 wins
10/12 held (20/24 all; the 4 ties are escmix hdr22 photo-host
wins the gate correctly skips). 12/24 beat cjxl e9 (merge7:
10/24), worst item gap +3.31% (merge7 +4.17%, 0/24 above
5% both). Kodak gap vs cjxl: merge5 +2.89% → merge7 +0.78%
→ **kodak3 +0.25% all-24, held +0.99% → +0.56%**. Not
closed, and 5–10% ahead of public best is still not
achieved on Kodak (tune aggregate now beats cjxl, held
does not). Archive Kodak was not run — no archive claim
(archive passes default is already 3; k3 trial would use 4).

Controls (fast tournament, both binaries measured):
photo-ish 117,033 hdr22, footage-1 262,343 hdr22, footage-3
143,967 hdr22, alpha-photo 155,675 hdr18 — **exact ties
4/4, aggregate 679,018 both**, gate skips the trial on all
four (mixg >2% behind the photo/fitpred winners), so no
encode spend there either. Full corpus was not benched;
classes where mixg wins or nearly wins (flat-ui, helix,
flat-art-13) would spend the trial and can only tie or
improve by construction, but that is unmeasured.

## Compat / robustness

compat.py **22/22 PASS**: plain and HP_MERGE7-only
byte-identical to merge7 ref (photo-ish plain + merge7,
flat-shapes, cathedral-nave-mirror, alpha-photo, fast);
every ext bit and ext127 only-mixg hdr27 hostile-env decode
exact on photo-ish; ext127 deterministic; hdr27 in merge7
decoder rc=0 no crash (hdr[8]=1 guard — ship decoder with
encoder, pixels not guaranteed in old decoder); truncation
half/20B rc=1; mid bit-flip rc=1 no crash; tournament
never-worse on photo-ish/alpha-photo/footage-1.
ASan/UBSan (-fno-sanitize-recover=all, detect_leaks=0)
encode+decode exact 3/3, zero reports after the shift fix:
flat-shapes ext127 3,727 hdr27, photo-ish ext2 128,582
hdr27, photo-ish ext127 153,344 hdr27 (sizes identical to
the optimized binary).

## Cost / caveats / next

- Encode cost is the price: one extra 4-pass mixg trial on
  gated items (20/24 Kodak, 0/4 controls). Contended wall
  sums (4684.2 kodak3 jobs=3 vs 1771.5 merge7 jobs=4,
  different contention) do not support a ratio claim;
  budget roughly one extra mixg trial per gated item.
  Decode: WP `predict_at` runs per literal/neighbor
  residual on hdr27 items — extra decode work, isolated
  CPU unmeasured.
- Gate bound: items where mixg is >2% behind current best
  never spend the trial; on Kodak those are the 4 esc-photo
  wins, all ties. A WP-aware photo/esc host is the next
  lever there, not a wider gate (mixg isolation on those
  items is far behind the photo host).
- Tile scoring is heuristic residual cost, not mixer cost:
  e2 alone lost on 1/4 screening items; passes=4 repaired
  it in aggregate. Mixer-cost tile selection is unbuilt.
- Dead ends stay dead as implemented: extra property models
  (any prior), regime adapter, LMS2, WP21, per-channel /
  16px tilemaps in combo. Their code remains ext-gated
  scout only; default ext=2 emits none of it.
- Candidate only; install/site still Joshua's go. Ship
  decoder with encoder (hdr27 + payload ext byte are new).

## Reproduce

```sh
cd ~/workspace/holopress/work-kodak3
./regen.sh
python3 bench.py final.jsonl 3 "k3fast=hp::HP_MERGE7=1,HP_KODAK3=1,HP_TIER=fast" -- tune held
python3 bench.py guard.jsonl 3 "m7fast=hp-merge7-ref::HP_MERGE7=1,HP_TIER=fast" "k3fast=hp::HP_MERGE7=1,HP_KODAK3=1,HP_TIER=fast" -- photo-ish,footage-1-crop512,footage-3-crop512,alpha-photo
python3 compat.py
```
Data: `screen1.jsonl` (41, inherited), `screen2.jsonl` (36),
`screen3.jsonl` (32), `screen4.jsonl` (8), `guard.jsonl` (8),
`final.jsonl` (24), `compat.log`, `asan.log` — Kodak
per-item rows local only, not pushed.
