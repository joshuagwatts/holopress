# HoloPress image front round 2 — fm4 split-routing verification + routing variants (2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Exact tier only: every number
below is SHA-256-verified exact RGBA8 (hidden RGB under alpha=0 preserved;
no visual tier anywhere in this round). Never-worse tournament: archive
output = min(bare HP6 file, fm4 routings), so it can never exceed hp6.
fm4 is Apache-2.0, vendored verbatim in `work-adopt/vendor/fm4/` with
LICENSE/NOTICE; no QLIC/NBLI/ZX code or constants used. Nothing outside
`work-img2/` was edited.

## Method (reproducible)

`bench_img2.py` encodes each *component* once (cached in `cache/` with
payload + decoder output + meta JSON), decode-verifies it against its
component raw SHA-256, then assembles candidate sizes from measured
payloads + framing: 16 B HPX1-style header + u32le length per part except
the last (identical accounting to `work-adopt/hpmax.py`: split =
16+4+rgb+alpha). The winning combo per frame is reconstructed from actual
decoder-output bytes and full-frame RGBA SHA-256 checked — PASS on every
frame below. hp6 candidate = `holopress6` fast-tier env
(`HP_GONLY=1 HP_TILEPRED=1 HP_ITER=2 HP_NOSWEEP=1 HP_FAST=1`, includes
Mode D+ trials), bare file, no container added. fm4 = vendored binary,
`-t 1`, level 4 unless marked L5. cjxl column = published cjxl e9 exact
(REPORT.md 2026-12-29), not re-run.

Commands (examples; full set in runA/runB2/runC/runC2.sh + worker logs):

```
python3 bench_img2.py alpha-2 --comps=fm4-rgb,fm4-alpha-bytes,fm4-sg,fm4-alpha-img,...
python3 bench_img2.py footage-3 --comps=fm4-rgb,fm4-rgb-l5,fm4-sg
python3 merge_results.py   # -> results.json
```

**Timings are all contended** (several parallel agents on a 1.5-shared-CPU
cell; fm4 measured ~0.09–0.13 MB/s here vs 0.38/0.33 MB/s enc/dec
published planning figure). Sizes are deterministic and reproduced
published anchors byte-exactly (alpha-1 split 229,762; footage-3 fm4
payload 4,256,137; hp6 alpha-3 306,201). Peak RSS is contention-
independent and reported per component in results.json.

## (a) Split-routing / archive tournament verified: alpha-2/3/4, footage

Alpha frames 1920×1080 RGBA exact, bytes:

| frame | hp6 fast (D+) | fm4-split (RGB img + alpha bytes) | fm4-split-alphaimg (NEW) | split-alphaimg L5 | cjxl e9 exact | winner |
|---|---:|---:|---:|---:|---:|---|
| alpha-1 | 242,074 † | 229,762 PASS | 227,703 PASS | **225,852 PASS** | 230,995 | L5 −2.23% vs cjxl |
| alpha-2 | 225,122 PASS | 219,321 PASS | 215,433 PASS | **212,337 PASS** | 215,648 | L5 −1.54% |
| alpha-3 | 306,201 PASS | 303,195 PASS | 290,627 PASS | **286,915 PASS** | 289,370 | L5 −0.85% |
| alpha-4 | 250,940 PASS | 236,803 PASS | 233,082 PASS | **230,344 PASS** | 238,396 | L5 −3.38% |

† published (work-cjxl/REPORT), not re-run this round; all other cells
measured fresh this round, hash PASS.

**Verdict: the alpha-1 result generalizes.** Plain split routing beats
hp6 D+ on all four alpha frames and beats cjxl e9 on alpha-1/4, but
loses to cjxl on alpha-2 (+1.70%) and alpha-3 (+4.78%). The new
alpha-as-image routing (below) closes that: at L4 it beats cjxl on
3/4 frames and on total (966,845 vs 974,409, −0.78%); at L5 it beats
cjxl on all four frames (total 955,448 vs 974,409, −1.95%). Archive tournament = winner column
in every row (fm4 routing always beat hp6 here; never-worse path is by
construction, and hp6-wins was exercised in work-adopt smoke tests).

Footage frames 2160×3840 RGB (alpha const 255), bytes:

| frame | hp6 published † | fm4-rgb L4 | fm4-rgb L5 | fm4-SG L4 | fm4-SG L5 | cjxl e9 |
|---|---:|---:|---:|---:|---:|---:|
| footage-1 | 9,982,826 (fast) | 9,232,269 (+3.65%) | 8,980,400 (+0.82%) | 8,682,891 (−2.52%) | **8,597,127 (−3.48%)** | 8,907,548 |
| footage-2 | 5,139,767 (fast visual, PASS exact) | 4,251,581 (+2.10%) | 4,142,216 (−0.52%) | 4,024,693 (−3.35%) | **3,976,677 (−4.50%)** | 4,164,041 |
| footage-3 | 4,483,503 (D+) | 4,256,153 (+1.83%) | 4,153,887 (−0.61%) | 4,038,731 (−3.37%) | **3,995,490 (−4.40%)** | 4,179,538 |
| footage-4 | 5,192,230 (fast) | 4,267,762 (+1.74%) | 4,151,649 (−1.02%) | 4,085,588 (−2.60%) | **4,029,435 (−3.94%)** | 4,194,614 |

All fm4 cells PASS exact.

fm4 routing beats published hp6 on all four footage frames (tournament
winner vs published hp6; hp6 D+ was only re-measured on footage-3 in
prior rounds, where it still lost to fm4 L4 by 5.3% — D+ on footage-1/2/4
is unmeasured, margins here are 7.5–18%). At RGB-L4 cjxl still leads footage
by 1.7–3.7%; L5 flips footage-2/3/4 past cjxl (footage-1 RGB-L5 still
+0.82%), and **subtract-green flips all four at L4** (see §b). Archive
tournament with SG+L5 candidates beats cjxl e9 on every footage frame
measured.

## (b) Routing variants — measured, winners and losers

**WINNER: alpha plane as fm4 image, not bytes.** Feed the alpha plane
(W×H bytes) to fm4 image mode as RGB24 with width W/3 (1920→640): row
byte-width is unchanged (1920 B), so fm4's 2-D image model gets correct
vertical neighbors and a 3-px horizontal stride. Alpha payload:
alpha-1 36,280→34,221; alpha-2 44,325→40,437; alpha-3 74,934→62,366
(−16.8%); alpha-4 41,710→37,989. This single routing change is worth
−0.9% to −4.1% of total file and flips alpha-2 past cjxl at L4.

**WINNER: fm4 level 5 for archive.** RGB L5 vs L4: alpha-2
174,976→172,395 (−1.48%), alpha-3 228,241→224,761 (−1.52%); alpha-img
L5: alpha-2 40,437→39,922, alpha-3 62,366→62,134. Combined
split-alphaimg-L5 flips alpha-3 past cjxl (−0.85%). Cost: decode
noticeably slower (contended alpha-2 RGB dec 119 s L5 vs 59 s L4;
alpha-3 95 s vs 51 s) — archive tier only, which is the point.
Caution: L5 *bytes* mode was worse than L4 bytes on alpha-2 alpha
(44,944 vs 44,325) at 616 MB peak RSS — do not use L5 bytes; L5 image
RSS stays 241 MB.

Measured losers (do not integrate):
- **Subtract-green into fm4 image** (R−G,G,B−G mod 256) is
  **content-dependent — tournament it, never force it**: worse on
  alpha VJ frames (alpha-2 RGB 174,976→177,820; alpha-3
  228,241→231,832; fm4's image model already exploits channel
  correlation there) but a large win on grain footage (footage-3
  4,256,153→4,038,731 at L4, −5.11%, beats cjxl by −3.37% and beats
  RGB-L5). SG-L5 footage-3: 3,995,490 (−4.40% vs cjxl); SG-L5 footage-1/2/4: 8,597,127 / 3,976,677 / 4,029,435 (−3.48/−4.50/−3.94% vs cjxl)
- **Per-plane fm4 bytes** (R/G/B/A separate): catastrophic
  (alpha-2 total 379,699, +76% vs cjxl). Bytes mode has no 2-D model.
- **RGBA interleaved as fm4 image** (width 4W/3): catastrophic
  (alpha-3 458,080, +58%). Channel period 4 vs model period 3.
- **2-band split routing** (alpha-3, per-band fm4-split-alphaimg, and
  per-band best-of fm4-vs-hp6): 293,723 vs 290,627 whole-frame L4.
  Model warmup per band costs more than regional adaptation gains;
  hp6 lost both bands individually too. Finer tiles will be worse.
- **fm4 bytes-mode RGBA** (alpha-2): 254,845 (+18.2% vs cjxl) vs
  split-alphaimg-L5 212,337. Joint bytes routing is dead wherever
  split routing is available.
- **hp6/fm4 hybrid** (fm4 RGB + hp6 alpha-as-gray, alpha-2): 219,971;
  hp6 alpha payload 44,975 vs fm4 alpha-img 40,437. Hybrid dead.

## (c) Archive-tier timing / memory

Peak RSS (wait4 ru_maxrss, per component, results.json): fm4 image L4
237–241 MB (alpha-img 237, RGB 241), fm4 image L5 241 MB, fm4 bytes L4
345 MB, fm4 bytes L5 616 MB (avoid), hp6 fast encode 412–422 MB /
decode ~183 MB. Split-alphaimg decode therefore peaks ~241 MB if parts
decode sequentially (tables freed/reused between payloads) — fits
phones/laptops, not tiny embedded; state it in docs. fm4 `-t N`
threading does not help our frame sizes: segments only split at
≥128 MB input (`fm4 --help`), so single-frame archive decode is
single-threaded ~0.33 MB/s published (≈25 s for a 1080p alpha frame's
8.3 MB raw, ≈75 s for 8.3 MP footage raw) — archive/batch tier, never
edit/live. All wall times this round contended (see Method); do not
quote them as product numbers. Tournament encode cost = hp6 trial +
fm4 trials; production should use the scout gate (work-adopt PLAN
§3.3) — on alpha/footage content fm4 routing won every frame here, so
a scout that skips hp6 when alpha varies / frame is photographic would
have been right 8/8, but that gate still needs its own measured
validation before shipping.

## Recommendation — integrate this

1. **Archive tier routing v2**: constant alpha → fm4 image RGB;
   varying alpha → fm4 image RGB + **fm4 image alpha plane (width
   W/3; require W divisible by 3, else pad alpha rows to a multiple
   of 3 with a stated pad rule — untested, measure before shipping)**;
   constant alpha / photographic → tournament **RGB vs subtract-green**
   image payloads (SG won all footage, lost all alpha — content
   decides, trial-encode both); level **5** for archive, L4 if decode
   time matters more than ~1.5–2.4%. Keep hp6 in the tournament
   (never-worse); drop planes/bands/RGBA-image/bytes-RGBA/hybrid
   routings entirely (all measured dead).
2. Signaling: extend work-adopt's `hdr[3]=2` plan with a routing byte
   distinguishing split-bytes vs split-alphaimg and level; old decoders
   reject cleanly. Keep LICENSE+NOTICE with the vendored fm4.
3. With alpha-img routing (alpha) + SG routing (footage) + L5, the
   archive tournament beats cjxl e9 exact on **all eight real frames**
   (alpha −0.85…−3.38%, footage −3.48…−4.50% at SG-L5). Remaining
   gap is speed, not size: fm4 decode ~0.33 MB/s published vs cjxl/hp6
   edit tiers. Next lever is the clean-room fitted-predictor photo
   engine (work-adopt PLAN §4.1) for a fast-decode tier, or accepting
   fm4 archive + hp6 edit tiers as the product shape.
