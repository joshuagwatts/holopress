# HoloPress learned lane A — causal retrain: RESULTS
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Pre-commit: PRECOMMIT.md (gates frozen before training/eval; no
amendments, no retry). Inputs: REPORT 2027-01-01t, work-learn5
(causal old weights), work-learn4, work-learn3, work-v3broad,
work-v3int. Data: existing Open Images CC BY 2.0 manifest/corpus
read-only (work-leap-learn2, 600 train / 40 val; local only, not
redistributed). Checkpoint selection + Quant calibration on
val0-11 only; val28/broad evaluated once; **Kodak not evaluated**
(test-only, no re-eval for tuning). Aggregates only here;
per-image rows/checkpoints local. No REPORT/mainline/site/other
lane edits, no install/push. Candidates only.

## Verdict: G1 FAILED — same-protocol causal retrain killed.
Retraining the same host/budget with causal features did **not**
recover the leak; it came in worse than simply making the old
leaked-trained weights causal. Exact-(R,G) B set gain survives
and grows, but the host is the problem: training instability
plus a large scalar-int8 activation-grid tax on this checkpoint.
Do not scale this checkpoint/protocol. Numbers plainly:

| val28 c256 integer, TOT=65536, ideal bits | sets-off | exact/switched | set gain |
|---|---:|---:|---:|
| leaked old weights (work-learn4, not decodable) | 2.8835 | 2.7133 | 0.1702 |
| causal old weights (work-learn5) | 3.0510 | 2.8788 | 0.1722 |
| **causal retrained (this lane)** | **3.1101** | **2.9199** | **0.1902** |
| G1 gate | <=2.97 | <=2.80 | — |

- G1 primary: **FAIL both** — switched 2.9199 (gate 2.80, miss
  +0.120; +0.041 vs causal old weights, +0.207 vs leaked),
  sets-off 3.1101 (gate 2.97, miss +0.140; +0.059 vs causal
  old). Recovery of the +0.166 leak: **negative**.
- G2 set gain: **PASS** — exact gain 0.1902 bpsp (>=0.12),
  exact switch-chosen 28/28 (>=24), applied 83.5%, hit 74.9%,
  mean distinct exact keys 9,392/image. Coarse 3.0715, never
  chosen. Set gain grew vs causal old (0.1722) because the
  B head got worse, not because sets got better in absolute
  terms (switched total still worse).
- Per-channel sets-off contributions: G 1.4841 / R 0.7879 /
  B 0.8381. Vs causal old (1.4606/0.7941/0.7962): G +0.024,
  R -0.006, B +0.042. Vs leaked (1.3248/0.7783/0.7804):
  G +0.159 — the current-G mincand leak was mostly G pricing,
  and retraining did not buy it back.
- Bridge accounting (labeled tiers): val28 c256 float causal
  host 3.0602 (leaked float host 2.9219, +0.138), int-sim
  3.1547 (tax +0.094), integer sets-off 3.1101 (alphabet
  normalization/Q12 recover 0.045 vs int-sim; still +0.050
  vs float). Val12: float 2.7508, int-sim 2.8785, integer
  sets-off 2.8583, integer switched 2.6539 (gain 0.2044).
  Ideal bits; range overhead ~+0.0007 bpsp (work-learn4);
  model side-info 29,812 B incl SIG_LUT uncounted per prior
  convention, stated not hidden.

## Training (replicated protocol, causal features only change)
Same arch (19,126 params, 18,828 MACs/px), init seed 0, data
order/augmentation, batch 6x64^2, Adam clip5, 448 steps lr4e-3
cosine + 112 steps lr1e-3, 13.76M px-samples, fixed-point EMA
in training (stated deviation). Causal fetch + pred-G feature
candidates exactly as work-learn5 amendment 1; CDF candidates/
adjust staging unchanged (true G after G stage is causal).
Val12 float host by checkpoint: 56:2.771, 112:2.816, 168:3.099
(spike), 224:2.871, 280:2.853, 336:2.880, 392:2.786,
448:2.777, 504:2.781, **560:2.751 selected** (min val12).
Leaked v2 trajectory ended 2.615; causal retrain ends +0.136
above it on val12 and was unstable throughout (grad norms
routinely 15-75, clipped at 5). Elapsed 4,732 s shared VM.
Checkpoint selection was float val12 per pre-commit; whether
integer-val12 selection would pick a different checkpoint is
unmeasured and was not retroactively tried after val28.

## Why it failed (calibration-split diagnosis, val0-11 only)
1. **Float host itself did not recover.** Val28 float causal
   3.0602 vs leaked float 2.9219. Same budget/protocol is not
   enough: causal border/mincand features make the optimization
   harder (tile borders are 3.1% of 64^2 training tiles vs
   0.78% of 256 crops; state/EMA propagate border errors),
   and the recurrent BPTT instability seen in v2 got worse.
2. **Scalar int8 activation grid tax is large on this
   checkpoint.** Val12 float->int-sim +0.128, float->integer
   sets-off +0.108 (old host: ~+0.014 int-sim). A2 activations
   are bimodal per channel: per-channel p99.9 min/med/max
   0 / 38.7 / 128.1, scalar step sa2=0.947 (clip 120.2) leaves
   small channels with a handful of levels. Val12 ablation:
   sa2 x1.5 -> int-sim 2.864 (small gain), sa2 x0.75 -> 4.206
   (clipping catastrophe), sa1 x0.5 -> 3.073. No scalar step
   fixes it; per-channel/wider activation grids or QAT are
   the named next hypotheses, **not** retrofitted here.
3. Sets are not the bottleneck: gain 0.190 c256 / 0.239 c512,
   switch behavior clean everywhere (below).

## Broad corpus (integer accounting, once, no tuning)
Same pixels/crops as work-v3broad; leaked comparison is float
int-sim accounting (tier caveat: integer alphabet normalization
is a separate effect; do not subtract per class). Alpha/flat
RGB-only, alpha not coded.

| class | n | none | exact/switched | gain | applied/hit | leaked float switched |
|---|---:|---:|---:|---:|---:|---:|
| oi-val28-c512 | 28 | 2.9514 | 2.7125 | 0.2389 (8.1%) | 90.2%/81.0% | 2.540 |
| photo-drive-c512 | 5 | 1.7112 | 1.5565 | 0.1547 (9.0%) | 96.2%/96.2% | 1.032 |
| alpha-rgb-c512 | 4 | 0.9373 | 0.8877 | 0.0496 (5.3%) | 98.5%/99.2% | 0.694 |
| footage-grain-c512 | 4 | 2.1802 | 2.1802 (none) | forced -0.0018 | 54.4%/78.3% | 1.924 |
| footage-merge10crop | 2 | 2.5410 | 2.5410 (none) | forced -0.0026 | 48.1%/67.9% | 2.331 |
| screenshot-full | 1 | 1.4235 | 1.3394 | 0.0842 (5.9%) | 100%/100% | 0.435 |
| flat-full | 2 | 0.9155 | 0.8961 | 0.0193 (2.1%) | 96.3%/97.7% | 0.455 |
| cathedral6-full | 6 | 3.0536 | 2.4169 | 0.6368 (20.9%) | 98.3%/99.5% | 1.920 |

- G3 as written: **PASS** (photo-drive gain >0, exact 5/5;
  grain switched = none, exact rejected 4/4 + 2/2 crops).
  Coarse never chosen anywhere.
- Plainly: host rate on out-of-distribution classes is poor
  (screenshot G alone 1.255 bpsp contribution; flat-art-1
  none 1.076 vs leaked host 0.749; cathedral none 3.054 vs
  2.552). Causal+retrain+integer tax compounds OOD. Set gain
  generalizes (every non-grain class, exact chosen on every
  non-grain image: 74/74), host does not.
- Vs merge12 archive bpsp-equivalent (real files, REPORT
  2027-01-01t): cathedral6 switched 2.4169 vs 1.1840 (+104%),
  screenshot 1.3394 vs 0.2633 (+409%), flat-art-1 1.0609 vs
  0.5777 (+84%). Learned host+sets is not an archive codec;
  no such claim. 5-10% all fronts NOT achieved.

## Correctness (G4 PASS)
- Causality audit: features/pred/NR/G-candidates invariant to
  changing current+future raster pixels at 7 positions incl
  borders, synthetic + val0; trunk features invariant to
  current G (R/B CDF candidates shift, staged). PASS.
- Blockwise integer trunk == work-learn5 trunk_image arithmetic
  byte-exact (oadj/cand/R) on flat/noise/1x1/1x7/7x1/val0/val1
  c256. C eval-bits == Python integer eval on palette/noise/
  val0/val1 crops (totals + applied/hit/keys). PASS.
- Serial-causal full-RGB roundtrip SHA-256 exact: 16x16 palette
  (B applied 252/256, hit 1.0), val0 12x12 crop (applied
  13/144, hits 5), 11x9 noise; decoder recomputes trunk from
  decoded-so-far per channel stage and asserts params equal
  encoder's. G/R range + B exact sets, TOT=65536. PASS.

## Honest gates going forward (re-derived, proposal)
- Best causal integer baseline remains **old weights made
  causal: val28 c256 switched 2.8788** (work-learn5), not this
  retrain (2.9199). Leaked rates (2.7133 c256, 2.540 c512
  float, Kodak 2.575) must not be quoted as decodable.
- HOST_SCALE_PLAN G1 (c512 <=2.38, c256 <=2.58) was derived
  from leaked baselines and is not reachable as written from
  causal baselines at this scale; re-baseline before any
  scaled run. A recovery gate consistent with this lane's G1
  would be val28 c256 switched <=2.80 and c512 <=~2.60
  (observed c512-c256 delta -0.207), integer accounting,
  with integer-val12 checkpoint selection stated up front.
- Next lane hypotheses, each needing its own pre-commit and
  val12-only selection (no val28 tuning): training stability
  (lower lr / longer schedule / EMA weights / tighter clip),
  QAT or per-channel/wider activation grids, border-aware
  tile training (larger tiles or halo-masked loss), data
  scale per HOST_SCALE_PLAN. None is claimed here.

## What is NOT proven
- Whether a stabilized/QAT causal retrain recovers any of the
  +0.166; this protocol does not. Single seed/protocol only.
- Causal Kodak rate (not evaluated); causal old-weights c512/
  broad integer rates (only retrained measured here).
- Actual-stream bytes on val28/broad (ideal bits + header;
  roundtrip streams proven on small crops only).
- C trunk decode for new constants (Python integer trunk +
  C CDF/set eval; work-learn5 C skeleton carries old constants).
- Alpha channel coding; decode ns/px on named hardware.
5-10% all fronts NOT achieved. Install/site Joshua go.

## Reproduce
```
python3 train_causal.py        # 560 steps, selection val12 only
python3 gen_constants.py       # Quant val12 -> constants.npz
gcc -O3 -march=native -I../work-learn4 -o eval_bits eval_bits.c -lm
python3 test_causal.py         # G4 audits/roundtrip (dev data)
python3 eval_all.py 3          # val28 + broad integer (resume-safe)
python3 eval_bridge.py         # float/int-sim bridge val28 c256
```

## Addendum 2027-01-01 — honest rate vs cjxl 2.885, re-verification
cjxl e9 2.885 bpsp is a **Kodak-24 full-frame** number
(work-leap-learn2/work-learn3). This lane's causal rates are
**Open Images val28 center crops**, a different corpus/crop, and
Kodak was test-only and not evaluated here per PRECOMMIT — so
no like-for-like cjxl verdict exists for the causal host, and
none is claimed. Arithmetic only, labeled non-comparable:
causal retrained val28 c256 switched 2.9199 is +0.0349 bpsp
(+1.21%) above the Kodak cjxl figure; best causal baseline
(old weights made causal, val28 c256) 2.8788 is -0.0062
(-0.21%) below it. Neither says the causal host beats or loses
to cjxl on Kodak. The only same-corpus Kodak learned number,
2.575 bpsp (-10.7% vs cjxl), is leak-inflated/non-decodable
and must not be quoted. A causal Kodak rate remains unmeasured
until a future pre-committed one-shot test (scaled-host gate);
evaluating Kodak now, after the val28 G1 failure, would spend
that test on a killed configuration.
Re-verification this session: manifest re-counted 640 rows,
600 train / 40 val, 640/640 CC BY 2.0 license + author + sha256;
results.json aggregates re-read (val28 c256 none 3.1101 /
exact=switched 2.9199 / gain 0.1902, exact 28/28; c512
2.9514 / 2.7125 / 0.2389); `python3 test_causal.py` re-run
ALL TESTS PASS (causality audit synthetic+val0, blockwise==
trunk_image incl. borders/tiny, C eval==Python eval, serial-
causal SHA-256 roundtrips). Verdict unchanged: G1 FAIL, G2/G3/
G4 PASS, configuration killed, best causal baseline 2.8788.
