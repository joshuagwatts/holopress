# HoloPress search lane B — WP-in-G + scout-scored search allocation (work-search, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate only,
no mainline install, no site push. Base = merge5 candidate
(`base.c` = work-merge5 `holopress6.c`, REPORT 30i; incs copied
unchanged). Candidate = `patch_search.py` (asserted, atomic) ->
`holopress6.c` md5 24113417…, build
`gcc -O3 -march=native -o hp6search holopress6.c -l:libzstd.so.1 -lm -lpthread`.
Own clean-room integer design; no libjxl/fm4/AGPL/GPL code, no Grok
branch code run or read. Every size is a real run, SHA-256 exact RGBA
PASS incl. hidden RGB under alpha=0, decode under hostile env.
Encode CPU is per-child user+sys rusage; wall was heavily contended
(parallel lanes), CPU is the comparable number. Merge5 CPU below is
its published bench (different run), so CPU deltas are indicative.

## What was built

1. **Weighted predictor inside Mode G, pred 18/19** (`predict_at`).
   - 18: 9 sub-predictors {MED, planar, (a+b+d)/3, GAP, W, N, lin5,
     3W, 3N}, weight `2^24/(E+1)^3`, E = summed |sub-predictor error|
     at W and N.
   - 19: 6 sub-predictors {MED, planar, abd, GAP, W, N}, weight
     `2^20/(E+4)^2`, E over W, N, NW, NE.
   - Integer-only, zero transmitted parameters: weights derive from
     already-decoded plane values (neighbor sub-errors need only rows
     above / same-row left). Pred id rides the existing G blob byte /
     tilemap byte — no new hdr[3]. Also offered as tilepred slots
     15/16, but **only inside search trials** (`g_wp_tile`), so the
     merge5 tournament itself is untouched.
   - Python prototype (`wp_proto.py`, heuristic residual cost):
     WP9-C1-p3 vs MED on photo-ish 0.963, alpha-photo 0.959,
     alpha-logo 0.984, but cathedral 0.99–1.01 and gradient >1 —
     WP is a photo-class predictor, MED stays exact on synthetic.
     Per-tile-min including WP: extra −0.4…−1.2% over tile-min
     without it. Correction-term variants measured worse, dropped.
2. **Scout scorer**: sampled rows (≤32) × strided columns (~24k px),
   heuristic residual cost for xf 0/1/2 × pred {0,18,19,1}, sorted.
   Encoder-only.
3. **Search-effort allocation** (`HP_SEARCH=1`, after the full merge5
   tournament, min-only candidate hdr[3]=0/hdr[8]=2, so never-worse
   vs merge5 **by construction**): extra G trials merge5 never tries
   in-tier (scout-top xf/pred, +gctx4, distinct-xf, global-pred,
   +tree, +gctx2), budget allocated by `gap = ansG / tournament-best`
   with sequential stopping (stop when winning and a family adds
   nothing; stop after 3 trials that beat neither ansG nor cur).
   Edit tier untouched. `HP_SEARCH_BUDGET/FORCE/FORCE_PRED` are test
   hooks. Default off = merge5 byte-identical (compat below).
4. **Scout-pruned sweep** (`HP_SEARCH_PRUNE=1`, separate): archive G
   rank phase ranks only scout top-6 (incl. WP) with real 1-iter
   encodes instead of 21, refine top-3 as usual. **Measured KILL**
   (below), not part of the candidate default.

## Allocation lesson (v1 gate measured, then tightened to v2)

First gate (archive budget 6/4/2/1 at gap ≤1.02/1.10/1.25/1.60;
fast 2/1 at ≤1.02/1.08) ran 60 archive + 7 fast trials. **Every
trial on an item where G was not already winning lost** — cathedral,
photo, alpha frames, screenshot, flat-art: the cascade/photo/fitpred
winner is simply in a different class, and a direct G variant also
usually loses to merge5's own G sweep refine (alpha-logo archive:
6 WP/gctx/tree trials 531,954–553,488 vs sweep G 526,385). The only
win in both tiers was flat-ui-12, where G already wins (gap 1.000)
and scout found xf=1 (subtract-green), which fast tier never tries
and archive sweep refine apparently never lands on, with WP tile
slots active (merge5 decoder decodes the file inexactly, rc=0 —
WP tiles are in it; ship decoder with encoder).

v2 gate (shipped): fast budget 2 only at gap ≤1.005; archive 6 at
≤1.005, 2 at ≤1.03, else 0; no scout spend at all above the gap
threshold. Changed items re-benched (27 rows, sizes identical to
v1 everywhere, as they must be: v2 trials are a subset and every
removed trial had lost); unchanged rows carried from the v1 full
bench. Trial count: fast 1, archive 10.

## Full corpus bench (results.jsonl, 66/66 PASS, never-worse vs merge5)

| tier | items | search | merge5 | diff | W/T/L | enc_cpu |
|---|---:|---:|---:|---:|---|---:|
| fast | 34 | **6,102,836** | 6,106,996 | **−4,160 (−0.07%)** | 1/33/0 | 359.1 (merge5 pub. 312.4) |
| archive | 32 | **4,536,210** | 4,541,667 | **−5,457 (−0.12%)** | 1/31/0 | 1,189.1 (merge5 pub. 1,017.3) |

The single win both tiers: **flat-ui-12 fast 112,524 → 108,364
(−3.70%), archive 106,496 → 101,039 (−5.13%)**, hdr0 search
candidate, scout-top xf=1/pred=0/tilepred(+WP slots), trial 1;
archive trial 2 (gctx4, 103,337) worse, stopped. Everything else
ties merge5 exactly. CPU is up ~15–17% vs merge5's published bench
(scout + the flat-ui/alpha-logo/noise/helix deep trials; alpha-logo
and noise archive spend 3 deep trials each at gap 1.000 and lose —
that is the archive-deep price, capped by the sequential stop).
Decode CPU totals: fast ~12, archive ~8.7 (same class as merge5).

## Per-class vs cjxl e9 / WebP lossless / fm4

cjxl/WebP = work-merge3 `rivals.jsonl` (same corpus, exact RGBA,
34/34 PASS each; spot-rechecked fresh here on flat-ui-12/photo-ish/
alpha-logo, byte-identical, `rivals-spot.jsonl`). fm4 = rivals/fm4
measured cathedral6 + photo-ish + gradient only (hash PASS); other
classes have no fm4 number and none is claimed.

Archive tier (fast is same except flat/logo −0.38% vs merge5,
cathedral6 369,451):

| class | n | search | vs merge5 | vs cjxl e9 | vs WebP | vs fm4 |
|---|---:|---:|---:|---:|---:|---:|
| cathedral6 | 6 | 368,504 | +0.00% | −37.04% (585,260) | −23.06% (478,920) | −4.24% (384,803) |
| alpha-frames | 4 | 970,857 | +0.00% | −0.36% (974,409) | −22.07% | — |
| alpha-still | 4 | 753,779 | +0.00% | −10.07% (838,166) | −11.92% | — |
| flat/logo | 12 | 1,047,526 | −0.52% | −6.58% (1,121,268) | −19.74% | — |
| photo/footage | 3 | 524,129 | +0.00% | −0.90% (528,880) | −15.59% | photo-ish 116,727 vs fm4 118,266 |
| screenshot | 1 | 281,070 | +0.00% | −3.99% (292,766) | −7.45% | — |
| synthetic | 2 | 590,345 | +0.00% | −8.27% (643,549) | −0.19% | gradient 511 vs fm4 460 |

flat-ui-12 alone vs rivals: archive 101,039 vs cjxl 150,674
(−32.9%) vs WebP 161,016 (−37.3%).

## Prune sweep: KILL (prune.jsonl, 16 archive ≤0.5MP items)

16/16 PASS but **+2,304 B vs merge5** (alpha-logo 526,385 →
528,689: scout top-6 missed the sweep winner) and CPU 618.5 vs
merge5 published 543.9 on the same 16 — rank phase is not the
archive CPU sink, refine is. Scout ordering is only safe as
*trial ordering with min-selection*, not as sweep pruning.
`HP_SEARCH_PRUNE` stays in code, off, documented dead.

## Compat / robustness (compat.py 15/15 + forced-WP archive runs)

- Default off byte-identical to merge5 ref: fast photo-ish/
  alpha-logo/flat-ui-12/gradient, archive gradient/flat-shapes.
- WP forced isolation (archive, `HP_SEARCH_FORCE_PRED=19/18`,
  tilepred off): photo-ish pred19 123,596 and helix pred18 65,752
  decode SHA-exact under hostile env in search decoder; merge5
  decoder rc=0 but inexact (new pred ids — ship decoder together,
  same class as hdr11–20). Note fast tier forces HP_TILEPRED env,
  which masks global pred; archive is the clean isolation.
- Search flat-ui file hostile-exact; merge5 hdr18 file exact in
  search decoder; search encode deterministic; truncation half/20B
  rc=1, mid bit-flip rc=0/1, no crash.
- ASan/UBSan (`-fno-sanitize-recover=all`, detect_leaks=0)
  encode+decode exact: search flat-ui fast, forced-WP18 photo-ish.
- Regen: `python3 patch_search.py` byte-identical md5 above.

## Caveats / next

- Honest headline: WP-in-G as a *global* predictor did not win any
  tournament item; the measured win is scout-ordered xf search +
  WP tile slots on G-winning flat/UI content. WP's photo-class
  residual advantage is real in isolation but Mode P/fitpred already
  own that class. Next WP lever if pursued: WP inside the archive
  sweep *refine* set (top-3 + best-WP refine combos), not direct
  trials — direct variants lose to sweep refine by 1–5%.
- Allocation rule that generalizes: spend search only where the
  host mode already wins (gap ≈ 1). Every gap>1.03 trial in 67
  measured trials lost. Archive-deep budget on gap-1.000 losers
  (alpha-logo, noise) is the remaining CPU waste; a scout-gain
  floor or 2-trial cap there is unmeasured.
- Candidate only; install/site still Joshua's go. Env:
  `HP_MERGE5=1 HP_SEARCH=1 HP_TIER=fast|archive`.
