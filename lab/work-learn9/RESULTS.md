# HoloPress learned lane — longer phase-A + post-hoc raw calibration: RESULTS
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Pre-commit: PRECOMMIT.md (gates frozen before training/val28;
no amendments, no retry, no QAT/EMA rescue). Inputs: REPORT
rounds w/x, work-learn8 RESULTS/PRECOMMIT (best causal
baseline), work-learn7. Data: existing Open Images CC BY 2.0
manifest/corpus read-only (work-leap-learn2, 600 train /
40 val; local only, not redistributed). Selection +
calibration on val0-11 only; val28 c256 integer evaluated
once with frozen checkpoint/constants, then c512 secondary
descriptive once (pre-committed, no gate). VM restarted
after the step-800 checkpoint; resumed deterministically
from resume.npz with identical protocol/rng (pre-committed
allowance; grad-norm accounting window is therefore
steps 801-1000 only). Broad NOT evaluated (scope);
**Kodak not evaluated** (test-only). Aggregates only here;
per-image rows/checkpoints local. No REPORT/mainline/site/
other-lane edits, no install/push, NOT merged. Candidates
only. Causal features only; leaked rates invalid, not quoted
as results.

## Verdict: G1/G2/G5 FAILED, G3/G4/G6 PASSED — longer phase-A as configured is a regression; learn8 remains best causal.
Stretching the cosine to 1000 steps at the same 1.4e-3 peak
kept the lr high far longer (9.7e-4 at step 400, where
learn8's phase A ended at 2.5e-4) and the host destabilized:
val12 float bottomed at 2.7184 @200, blew out to 2.8944
@450, and never recovered to learn8's A-final 2.7055 at any
candidate checkpoint. Numbers plainly (val28 c256 integer,
TOT=65536, ideal bits + header byte):

| val28 c256 integer | sets-off | exact/switched | set gain |
|---|---:|---:|---:|
| causal retrained (learn6) | 3.1101 | 2.9199 | 0.1902 |
| learn7 (EMA-cal QAT) | 3.0199 | 2.8436 | 0.1763 |
| **learn8 (best causal, raw-cal)** | **2.9933** | **2.8184** | **0.1749** |
| this lane (selected A700 raw, own raw-cal) | 3.0639 | 2.8895 | 0.1744 |
| G1 gate | <=2.97 | <=2.80 | — |

Exact: switched 2.889532, sets-off 3.063916, coarse
3.023689. Vs learn8: switched **+0.0712**, sets-off
**+0.0706** (worse both).
- G1 primary: **FAIL both** — switched miss +0.0895,
  sets-off miss +0.0939 (learn8 misses were +0.0184/
  +0.0233; this lane widened the gap ~4-5x).
- G2 beat learn8: **FAIL both**. Best causal baseline
  remains learn8 ckpt_Afinal_raw + raw-cal scales
  (2.8184/2.9933). This lane's checkpoint is not adopted.
- G3 quantization tax: **PASS both** — (i) selected A700
  val12 QAT-sim 2.783122 - float 2.794103 = **-0.0110**
  (<=+0.020; negative is selection noise among 11
  candidates — per-candidate taxes ranged -0.011..+0.055,
  mostly positive, see below); (ii) val28 integer -
  QAT-sim = **-0.0361** (<=+0.020). Bridge val28 sets-off:
  float 3.098933, QAT-sim 3.099977 (tax +0.0010), integer
  3.063916 (integer - float -0.0350, alphabet
  normalization/Q12 as prior lanes). Ideal bits; range
  overhead ~+0.0007 bpsp (work-learn4); model side-info
  30,207 B incl SIG_LUT (22,011 excl), uncounted per
  prior convention, stated not hidden.
- G4 set gain: **PASS** — exact gain 0.1744 bpsp
  (>=0.12), exact switch-chosen 28/28, applied 83.5%,
  hit 74.9%, mean distinct exact keys 9,392/image
  (applied/hit/keys identical to learn7/8 — set layer is
  pixel-determined). Coarse 3.0237, never chosen. Gain
  -0.0006 vs learn8.
- Per-channel sets-off: G 1.4218 / R 0.8487 / B 0.7935.
  Vs learn8 (1.4116/0.7849/0.7968): G +0.0102,
  R **+0.0638**, B -0.0033 — the regression is
  concentrated in the R head.

## Secondary c512 (descriptive, no gate, pre-committed)
Val28 center-512 integer, same frozen constants, 28 images,
7,310,336 px: switched/exact **2.672072**, sets-off
**2.892024**, coarse 2.857021, exact gain **0.2200**,
exact switch-chosen 28/28, applied 90.2%, hit 81.0%,
mean distinct exact keys 15,850/image; per-channel
sets-off G 1.3577 / R 0.7877 / B 0.7466. Lower than c256
because larger crops give the set layer more accumulation
and borders amortize — not comparable to the c256 G1 bar,
and learn7/8 did not evaluate c512, so no delta vs best
causal is claimed. No c512 bridge (pre-committed).

## What longer training did (mechanism evidence)
- Val12 float trajectory (every 50): 50:3.0451,
  100:2.7706, 150:2.7409, 200:2.7184, 250:2.7215,
  300:2.7831, 350:2.7595, 400:2.8149, 450:2.8944,
  500:2.7639, 550:2.8303, 600:2.8217, 650:2.8174,
  700:2.7941, 750:2.7907, 800:2.7968, 850:2.8166,
  900:2.7807, 950:2.8084, 1000:2.7772. Early steps track
  learn8 closely (2.7184 @200 vs learn8 2.7282) then
  diverge as the stretched schedule holds lr near peak:
  learn8 annealed 1.4e-3 -> 2.5e-4 over steps 32-400;
  this lane was still at 1.16e-3 @300 and 8.7e-4 @450.
  The anneal to 5e-5 over steps 700-1000 recovered only
  to ~2.78-2.81, never to the @200 level, let alone
  learn8's 2.7055.
- Candidates (own raw-cal scales, val12): step
  float/QAT-sim — 500:2.7639/2.7895, 550:2.8303/2.8697,
  600:2.8217/2.8770, 650:2.8174/2.8455,
  **700:2.7941/2.7831 (selected)**, 750:2.7907/2.7963,
  800:2.7968/2.8149, 850:2.8166/2.8584,
  900:2.7807/2.7932, 950:2.8084/2.8103,
  1000:2.7772/2.8130. Selected val12 QAT-sim is +0.0728
  worse than learn8's selected 2.7103. No candidate was
  close; selection is not the failure point.
- Activation scales grew monotonically with training:
  sa1 0.0785 @500 -> 0.0946 @1000 (learn8 selected
  0.0528); sa2 median 0.2146 -> 0.3243 (learn8 0.1075),
  sa2 min/med/max at selection 0.0191/0.2633/1.0893.
  Sustained high lr + grad clip 1.0 grew weights/
  activations ~2-3x past learn8's, and per-candidate
  QAT-sim tax grew with it (+0.0256 @500 to +0.0358
  @1000, peak +0.0553 @600) vs learn8's +0.0048 —
  post-hoc grids still work (clip1 0.099% / clip2 0.072%
  at selection) but coarser relative grids on a worse
  host cost more. QAT phase and EMA were dropped per
  pre-commit; nothing here rehabilitates either as
  configured in learn7/8.
- Protocol: batch 8 tile 96 halo, 1000 float steps,
  56,352,000 loss px-samples (750 halo steps x 50,560 +
  250 full x 73,728; 2.5x learn8 phase A; PRECOMMIT's
  "~63M" was an overestimate, exact count here), Adam
  wd 1e-5 clip 1.0, warmup32 -> 1.4e-3 cosine -> 5e-5.

## Stability (G5 FAIL as written)
- G5(i) excursion <=0.10: **FAIL** — worst +0.1759 @450
  over running min 2.7184 @200 (learn8 raw worst +0.036).
- G5(ii) grad norms (steps 801-1000 only, post-restart
  accounting; not comparable to learn8's 251-600 window):
  median 49.05, p95 98.15, max 157.17, clipped at 1.0 on
  100% of those steps. Train log shows the same regime
  earlier (gn 20-123 through steps 470-1000, vs <1.5 in
  the first 150 steps): the recurrent instability that
  learn7/8 contained at 400 steps is not contained at
  1000 steps under this schedule.
- G5(iii) selected clip1 0.0989% / clip2 0.0717% val12.

## Correctness (G6 PASS)
- Causality audit: features/pred/NR/G-candidates
  invariant to current+future pixels at 7 positions incl
  borders, synthetic + val0; trunk features invariant to
  current G.
- Blockwise integer trunk v2 == trunk_image byte-exact
  (oadj/cand/R) on flat/noise/1x1/1x7/7x1/val0/val1 c256.
  C eval-bits == Python integer eval on palette64/
  noise48/val0_64/val1_64 (totals + applied/hit/keys).
- Serial-causal full-RGB roundtrip SHA-256 exact: 16x16
  palette (B applied 252/256, hit 1.0), val0 12x12 crop
  (applied 13/144, hits 5), 11x9 noise; decoder
  recomputes trunk from decoded-so-far per channel stage.
- qat.py vs proto3 synthetic: bits diff 5e-8, grad rel
  diff <1e-6, mask invariance exact (test_qat.log).

## Honest gates going forward
- Best causal integer baseline remains **learn8: val28
  c256 switched 2.8184, sets-off 2.9933** (ckpt_Afinal_raw,
  raw-cal scales, constants.npz v2). G1 bar (<=2.80/
  <=2.97) still unmet by +0.018/+0.023 on that baseline.
- Killed as configured: longer phase A via stretched
  cosine at unchanged 1.4e-3 peak (1000 steps). The
  binding constraint is stability at sustained high lr,
  not step count or integer format (tax ~+0.001 bridge).
  Next-lane hypotheses, each own pre-commit, val12-only
  selection: (a) learn8's exact 400-step schedule +
  low-lr float continuation (e.g. 400 more steps cosine
  2.5e-4 -> 2e-5, post-hoc raw cal — isolates "longer"
  without high-lr exposure); (b) lower peak (~7e-4) with
  longer cosine; (c) data scale per HOST_SCALE_PLAN.
  None claimed here; (a) is the cleanest attribution.
- 5-10% all fronts NOT achieved. Learned host+sets
  remains a component, not an archive codec (broad not
  re-measured here; learn6 broad vs merge12 gaps stand).

## What is NOT proven
- Whether low-lr continuation / lower peak reaches G1;
  single seed/protocol only. Longer training in general
  is not killed — this schedule is.
- Broad classes, Kodak (not evaluated); c512 vs learn8
  (no learn8 c512 baseline); alpha coding; actual-stream
  bytes on val28 (ideal bits + header; roundtrip streams
  on small crops only).
- C trunk decode for format-v2 constants (Python integer
  trunk + C CDF/set eval proven); decode ns/px on named HW.
Install/site Joshua go.

## Reproduce
```
gcc -O3 -march=native -fopenmp -shared -fPIC -o fastgemm.so fastgemm.c
python3 test_qat.py            # qat.py vs proto3 (synthetic)
OMP_NUM_THREADS=2 python3 train.py   # 1000 float steps + selection val12 (--resume if VM restarts)
python3 gen_constants.py       # selected ckpt + scales -> constants.npz
gcc -O3 -march=native -I../work-learn4 -o eval_bits eval_bits.c -lm
python3 test_causal.py         # G6 audits/roundtrip (dev data)
python3 eval_val28.py 2        # val28 c256 integer + bridge, then c512 (once)
python3 analyze.py             # gate table from results/selection
```
