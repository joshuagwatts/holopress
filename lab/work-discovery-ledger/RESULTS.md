# HoloPress discovery lane A — bit ledger + 12-oracle suite

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Discovery only: no install, no
site, no push (coordinator pushes). Gates/methods pre-committed in
`PRECOMMIT.md` (+3 amendments, all before the full oracle run;
2-item smoke disclosed there). Base = merge14 candidate archive,
32 items, **4,345,848 B**, all SHA-exact in
`work-merge14/archive.jsonl`. Joshua's 5–10%-better-on-all-fronts
bar is **not** achieved and nothing below reaches it: no unbanked
mechanism shows a credible ≥5% remaining headroom. The honest
headline is narrower and useful: three mechanisms are killed
outright, the biggest bit pools are named per class, and exactly
one clearly-unbanked mechanism (per-tile predictor selection)
graduates to an in-codec probe.

## 1. Bit ledger

### Exact, all 32 items (from merge14 archive log)
Outer header is 9 B/item = 288 B total = **0.007%** of archive.
Side/header is not a pool anywhere (instrumented reps below:
side+flush 22–91 B/item, ≤0.04%).

| class | items | bytes | share | bpp | winning hosts |
|---|---:|---:|---:|---:|---|
| alpha | 6 | 1,197,742 | 27.6% | 1.11 | alpha2 hdr20 ×4, fitpred, cath |
| flat (+screenshot) | 13 | 1,163,857 | 26.8% | 0.41 | bitmix hdr36 ×10, hdr32 ×2, hdr35 |
| trivial/stored | 4 | 1,117,239 | 25.7% | 11.37 | mode6 (noise+alpha-logo), mode1 ×2 |
| photo | 3 | 522,630 | 12.0% | 5.80 | escmix-photo hdr22 ×3 |
| cathedral | 6 | 344,380 | 7.9% | 3.54 | bitmix hdr32 ×4, hdr35, hdr36 |

Bitmix (hdr32/35/36) carries 1,508,237 B (34.7%); alpha2 22.3%;
mode6 stored-ish 25.7% (noise 589,834 + alpha-logo 526,385 —
near-incompressible exact RGBA, no mechanism in this suite touches
it); escmix-photo 12.0%.

### Instrumented representatives (codec bits, hash-exact)
Winning cfg forced on a copied harness; `HP_BITMIX_STATS` meter
widened from stages<128 to all stages — the stock meter silently
drops palette-id bits (stages 128+) and extra copy candidates
(144+), i.e. it understates token bits by up to ~2/3 of file on
idcode items. Meter = Σ −log2(p_bit) by stage class; every rep
reproduced the merge14 size byte-exact and decoded SHA-256-exact;
meter+side+9B header reconciles to file size (side+flush column).

| item (cfg family) | size | literal | copy | palette-id | side+flush |
|---|---:|---:|---:|---:|---:|
| cathedral-nave-mirror (id) | 51,855 | 4.3% | 36.6% | 59.1% | 22 B |
| cathedral-nave-helix (id) | 54,978 | 3.8% | 33.6% | 62.5% | 23 B |
| cathedral-nave-curved (id) | 59,151 | 4.5% | 24.4% | 71.0% | 22 B |
| flat-logo-3 (id) | 21,424 | 1.7% | 18.6% | 79.4% | 37 B |
| flat-logo-alpha-4 (id) | 385,979 | 0.1% | 31.8% | 68.1% | 91 B |
| flat-ui-12 (id) | 74,976 | 19.7% | 48.0% | 32.3% | 55 B |
| screenshot-1 (lit) | 240,403 | 75.2% | 24.7% | 0% | 44 B |
| flat-art-13 (lit) | 32,726 | 73.7% | 26.1% | 0% | 34 B |
| flat-art-1 (lit) | 310,625 | 59.7% | 40.3% | 0% | 26 B |

Run-extension bits = 0 in all 9 reps. Literal channel split:
idcode reps' literal is a residual tail (alpha channel where alpha
varies, else spread); screenshot literal is 99.8% channel 0
(180,468 of 180,869 B — near-grayscale content); flat-art-1
literal splits ~evenly over 3 color channels, alpha 0.

Reused measured rows (work-leap-diag, host+size identical to
merge14, labeled reused — not re-measured here): photo-ish
116,642 escmix-photo literal 83.4% + hybrid extra 15.5%, side
1.1%; alpha-photo 155,659 fitpred literal 69.4% + value-set index
27.9%; alpha-1 228,675 alpha2 literal 95.1%, value-set 1.9%,
escape 2.1%. Not instrumented (no identical measurement):
footage-1/3, alpha-2/3/4, alpha-cathedral — shares not estimated.

### Pools (ledger gate: token+side+header ≥25% = named pool)
- **Cathedral + idcode flat: token pool.** Copy+palette-id =
  80–99.9% of bits; literal ≤4.5% on cathedral. Predictor/literal
  work cannot move these classes; only copy-candidate quality,
  palette-id context/mixing, and parse choice can.
- **Literal-cfg flat (screenshot/flat-art): literal pool**
  60–75% + copy 25–40%. Both pools real.
- **Photo/alpha: literal pool** ~95–99%. Only probability/
  predictor/context work moves them.
- **Trivial: no pool** — stored noise/junk-RGB; exactness is the
  cost, by design.

## 2. Twelve oracles, net of side-info

Method (PRECOMMIT + amendments): each oracle is an incremental
mechanism vs a matched current-equivalent baseline in the same
proxy family (entropy accounting, side-info charged: MDL
histograms, raw choice maps, 4 B/palette color, 2 B/weight;
context/joint held-out). UB = baseline−oracle bytes as % of
merge14 (generous: proxy streams exceed file size on structured
content). Scaled = UB×min(1, merge14/baseline) per item
(post-hoc estimator, labeled; assumes delta fraction transfers).
Standalone proxy schemes all lose to merge14 by 36–304% aggregate
— bitmix context mixing is far beyond order-0 residual entropy,
so UBs measure mechanism signal, not remaining gain; the
banked/pool column is what converts signal to a verdict. Gates:
graduate UB≥2% applicable (+≥0.5% full), watch 0.5–2%, kill <0.5%;
class exception ≥5% in a ≥10%-of-archive class.

| oracle (vs baseline) | UB %app | scaled % | gate | banked? / pool cap → verdict |
|---|---:|---:|---|---|
| O1 pred-global (vs MED) | 4.13 | 1.89 | GRAD | Banked: MED+adaptive OLS+bias, xf/pred trials. No new lane. |
| O2 pred-tile64 (vs global) | 3.07 | 1.37 | GRAD | **Unbanked** (no per-tile predictor selection in bitmix). Scaled per class: cathedral 4.47, flat 2.48, alpha 2.22, photo −0.90. **Probe in-codec.** |
| O3 context-fine (vs coarse) | 8.50 | 5.11 | GRAD | Banked far beyond proxy (32–100 mixer models+APM vs act×prev×above). Signal confirms context is the pool; remaining unquantified by proxy. Incremental models only, as historically. |
| O4 transform-best (vs grb) | 2.38 | 1.24 | GRAD | Banked: xf is a trial dimension. Cathedral scaled 1.94 already selectable. No new lane. |
| O5 palette16k (vs 4k) | −40.31 | −15.41 | **KILL** | Side cost (4 B/color) swamps cover gain on all 14 applicable items; most flat/cathedral uniq ≤4,096 anyway. Closed. |
| O6 copy8 (vs copy4) | 0.26 | 0.05 | **KILL** | Bitmix already has 12+ candidates incl. successors/match. Cathedral scaled 1.66 is class-watch only. Closed as standalone. |
| O7 tile-mode (vs global) | −2.41 | −1.21 | **KILL** | Per-pixel token choice is finer than tile mode. Flat scaled 2.18 < 5% exception. Closed. |
| O8 alpha-split (vs unsplit) | 15.88 | 7.02 | GRAD | Banked: cascade hits ≈ alpha=0 region (work-alpha2); alpha class scaled 22.5% is proxy unsplit weakness. No new lane. |
| O9 joint-pair (vs indep) | 3.57 | 1.14 | GRAD | Mostly banked (palette-id = joint color; prev-channel models). Cathedral scaled 10.46 exceeds its 4% literal pool — impossible as stated, capped by ledger. Alpha scaled 4.47 within 95% literal pool: rider only. |
| O10 ols-tile128 (vs best global/MED) | −15.72 | −4.09 | GRAD(class alpha) | Aggregate kill; alpha scaled 17.61, photo 1.30, flat −31.54 (weights side cost). Alpha/photo tile-OLS probe only, weights must be shared/quantized — raw per-tile weights already charged and still win on alpha. |
| O11 scan-best (vs raster) | 0.84 | 0.34 | WATCH | Rider only (transpose trial is cheap); cathedral scaled 1.18. |
| O12 matchrun (vs copy4) | 21.24 | 9.91 | GRAD | Artifact + banked: copy4 proxy charges per-pixel token entropy bitmix doesn't pay; match-continuation candidate + run stages already in engine (run bits 0 in reps); prior pattern-dictionary oracle max 1.07% vs 5% gate (work-leap-pattern). Do not lane on this number. |

Per-class UBs and standalone scheme sizes: `summary.txt`;
per-item: `oracles.jsonl` (32/32).

## 3. What this means for the 5–10% bar
- No oracle is a credible unbanked ≥5%: the large UBs (O3/O8/O12)
  are mechanisms the current engine already implements better
  than the proxy baseline; the clean kills (O5/O6/O7) remove
  palette-cap, more copy candidates, and tile-mode switching from
  the search space permanently at merge14 level.
- The one graduate worth building: **O2 per-tile predictor
  selection** (scaled 1.4% archive, 2.2–4.5% in cathedral/flat/
  alpha), ideally combined with O10 tile-OLS on alpha/photo and
  O11 transpose as riders — a combined in-codec probe, expected
  low-single-digit at best, not 5–10%.
- Ledger-directed: cathedral/idcode gains must come from
  palette-id/copy bit modeling (80–99.9% pool); photo/alpha from
  literal probability modeling (95–99% pool). Any future lane
  should state which pool it addresses and its size; lanes
  addressing <25% pools cannot reach the bar alone.
- 25.7% of archive is stored noise/junk-RGB exactness. Excluding
  trivial, archive is 3,228,609 B; percentages above are on the
  full archive unless stated.

## Caveats
- Oracle UBs are generous upper bounds (proxy > file on structured
  content; in-codec capture is partial); scaled values are a
  labeled post-hoc estimator, not the pre-committed gate metric.
  Kills hold under both. Graduates = probe-worthy, not proven.
- Ledger reps are 9 bitmix items; non-bitmix shares reused only
  where host+size identical, else not instrumented. Meter bits are
  −log2(p) accounting reconciled to file size, not a physical
  byte partition.
- Oracle selection bias: 12 mechanisms × tile choices; headrooms
  overlap and must never be summed.
- VM heavily contended by parallel lanes; sizes deterministic,
  times not reported.

## Files / reproduce
- `PRECOMMIT.md` (gates, amendments), `oracles.py` → `oracles.jsonl`
  (32), `ledger.py` + copied `harness.c`/`bitmix.inc.c` (stats
  widened to 176 stages, only change) → `ledger.jsonl` (9 reps,
  size-exact + SHA-exact), `summarize.py` → `summary.txt` +
  `oracle_summary.json`, `oracles.log`.
- `python3 oracles.py` (~35 min under contention; APPEND=1 for
  chunks), `python3 ledger.py [items]`, `python3 summarize.py`.
  Build: `gcc -O3 -march=native -o bmh harness.c -lm`.

Verdict: **keep as discovery record** — ledger pools named,
O5/O6/O7 killed, O2 (+O10-alpha/photo, O11 riders) graduates to
an in-codec probe; no 5–10% mechanism found. Install/site/push =
parent/Joshua go.
