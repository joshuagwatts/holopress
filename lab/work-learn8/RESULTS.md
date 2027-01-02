# HoloPress learned lane — raw calibration fix: RESULTS
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Pre-commit: PRECOMMIT.md (gates frozen before training/val28;
no amendments, no retry). Inputs: work-learn7 RESULTS/
PRECOMMIT (best causal baseline, EMA-calibration flaw),
work-learn5/6, work-v3int. Data: existing Open Images
CC BY 2.0 manifest/corpus read-only (work-leap-learn2, 600
train / 40 val; local only, not redistributed). Selection +
calibration on val0-11 only; val28 c256 integer evaluated
once with frozen checkpoint/constants (VM restarted during
the float/QAT-sim bridge after all 28 integer rows were
checkpointed in per_item.jsonl; resume reused those rows
and recomputed only aggregate + bridge — integer rows were
not re-evaluated). Broad NOT evaluated (scope); **Kodak not
evaluated** (test-only). Aggregates only here; per-image
rows/checkpoints local. No REPORT/mainline/site/other-lane
edits, no install/push, NOT merged. Candidates only.

## Verdict: G1 FAILED (miss halved), G2/G3/G4/G6 PASSED, G5 FAILED (EMA series) — new best causal baseline.
Raw calibration works exactly as diagnosed: quantization
tax at A-final is +0.0048 bpsp instead of learn7's +0.5009,
and the selected checkpoint is the A-final raw weights
themselves — phase-B QAT, no longer needed to recover clip
damage, actively degraded val12 and was not selected.
Numbers plainly (val28 c256 integer, TOT=65536, ideal bits
+ header byte):

| val28 c256 integer | sets-off | exact/switched | set gain |
|---|---:|---:|---:|
| leaked old weights (learn4, not decodable) | 2.8835 | 2.7133 | 0.1702 |
| causal old weights (learn5) | 3.0510 | 2.8788 | 0.1722 |
| causal retrained (learn6) | 3.1101 | 2.9199 | 0.1902 |
| learn7 (EMA-cal QAT, prior best) | 3.0199 | 2.8436 | 0.1763 |
| **this lane (selected A-final raw, raw-cal)** | **2.9933** | **2.8184** | **0.1749** |
| G1 gate | <=2.97 | <=2.80 | — |

Exact: switched 2.818359, sets-off 2.993306, coarse
2.953845. Vs learn7: switched **-0.0253**, sets-off
**-0.0266**.
- G1 primary: **FAIL both** — switched miss +0.0184
  (learn7 +0.0436), sets-off miss +0.0233 (learn7
  +0.0499). ~58% / ~53% of the remaining G1 gap closed.
  Switched still +0.105 above the leaked (not decodable)
  2.7133.
- G2 beat learn7: **PASS both** (-0.0253 / -0.0266).
  This checkpoint (ckpt_Afinal_raw + raw-cal scales,
  constants.npz format v2) is the new best causal baseline.
- G3 quantization tax: **PASS both** — (i) val12 A-final
  raw QAT-sim 2.7103 - float raw 2.7055 = **+0.0048**
  (<=+0.020; learn7 EMA-cal equivalent +0.5009, clip2
  53.7% -> 0.08%, clip1 0.83% -> 0.10%); (ii) val28
  integer - QAT-sim = **-0.0310** (<=+0.020). Bridge
  val28 sets-off: float 3.0189, QAT-sim 3.0243
  (tax +0.0054), integer 2.9933. Because the selected
  weights are float-trained (not QAT-adapted), float is a
  meaningful tier again: integer - float = -0.0256
  (alphabet normalization/Q12, as learn7). Ideal bits;
  range overhead ~+0.0007 bpsp (work-learn4); model
  side-info 30,207 B incl SIG_LUT (22,011 excl),
  uncounted per prior convention, stated not hidden.
- G4 set gain: **PASS** — exact gain 0.1749 bpsp
  (>=0.12), exact switch-chosen 28/28, applied 83.5%,
  hit 74.9%, mean distinct exact keys 9,392/image
  (applied/hit/keys identical to learn7 — set layer is
  pixel-determined). Coarse 2.9538, never chosen. Gain
  -0.0013 vs learn7 because the host improved.
- Per-channel sets-off: G 1.4116 / R 0.7849 / B 0.7968.
  Vs learn7 (1.4215/0.7989/0.7995): G -0.0099, R -0.0140,
  B -0.0027 — improvement across all channels, largest R.

## What the fix did, and what phase B / EMA did
- Determinism check: phase A was protocol-identical to
  learn7 and reproduced it exactly — val12 float raw at
  every checkpoint identical to all printed digits
  (50:3.0454, 100:2.7701, 150:2.7409, 200:2.7282,
  250:2.7130, 300:2.6992, 350:2.7351, 400:2.7055).
  Attribution for the raw path is therefore clean: the
  only raw-path change vs learn7 is calibration source.
  Raw-cal scales: sa1 0.05277 (EMA-cal 0.04123), sa2
  min/med/max 0.00756/0.10747/0.35326 (EMA-cal
  0.00370/0.05827/0.12609), matching the pre-training
  diagnosis exactly.
- Selection (val12 QAT-sim, frozen rule): A-final raw
  **2.7103** (selected; -0.0347 vs learn7 selected
  2.7450), A-final EMA 2.9584, B450 raw/EMA
  2.7618/2.9025, B500 2.7399/2.8204, B550 2.7271/2.7545,
  B600 2.7258/2.7251. No phase-B checkpoint beat A-final.
- Phase B QAT is now net harmful at this lr: val12
  QAT-sim raw degraded 2.7103 -> 2.7618 @450 -> 2.7258
  @600, while float raw stayed ~2.706. Mechanism visible
  in clip fractions: val12 clip2 raw 0.08% at A-final ->
  13.3% @450 -> 20.2% @600 (train clip2 0.06% @410 ->
  ~7.5% @460-510). QAT training at lr 3.5e-4 grows
  activations beyond the frozen grids; the latent float
  model is fine, the quantized one pays clip damage —
  the mirror image of learn7, where phase B recovered
  from mismatched grids. Post-hoc folded grids on
  float-trained weights (tax +0.005) beat QAT fine-tuning
  as configured. Lower phase-B lr / shorter B / mid-B
  recalibration are untested hypotheses, not claimed.
- EMA decay 0.99 + reset at step 32: helped early
  (val12 float EMA @250 2.7350 vs learn7 EMA 2.9102, raw
  2.7130) then degraded through late phase A
  (300:2.8179, 350:2.9377, 400:2.9553 — worse than
  learn7 EMA @400 2.8497) as it averaged across the
  unstable late-A trajectory; recovered in phase B to
  2.7251 @600, best EMA candidate, still +0.0148 above
  selected. EMA was never selected in learn7 or here.
  As configured in both lanes, EMA does not help this
  host; raw wins.

## Training + stability evidence (G5 FAIL as written)
Same arch/features/tiles/lr as learn7 (batch 8 tile 96
halo, ~33.8M loss px-samples, phase A 400 + B 200, Adam
carried, wd 1e-5, clip 1.0); changes only raw calibration
+ EMA 0.99/reset32 (passive). VM restarted mid-run;
resumed deterministically from step-250 checkpoint
(steps 260/270/280 grad norms recomputed identical:
5.566/6.521/5.987).
- G5(i) excursion <=0.10: phase-A raw PASS (worst +0.036
  @350, as learn7); **phase-A EMA FAIL** (worst +0.220
  @400 over running min 2.7350 @250); phase-B QAT raw
  and EMA PASS (both monotone improving within B — from
  a degraded start, see above). G5 pass=all, so **G5
  FAIL**, entirely on the EMA series; raw stability is
  unchanged from learn7.
- G5(ii) grad norms (steps 251-600 only, post-restart
  accounting; not directly comparable to learn7's
  101-600 window): median 8.89, p95 17.08, max 26.25,
  clipped at 1.0 on 100% of those steps. Late-A/B grad
  norms remain large; clip+lr contain val12 raw spikes
  but the instability is not eliminated.
- G5(iii) clip fractions: A-final val12 clip1 0.10% /
  clip2 0.08% (matched grids, vs learn7 A-final raw
  under EMA grids 0.83%/53.7%); phase-B growth above.
- G5(iv) EMA-vs-raw at selection: best EMA 2.7251 vs
  selected raw 2.7103, gap +0.0148 (learn7 gap +0.093).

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
- Best causal integer baseline is now **this lane: val28
  c256 switched 2.8184, sets-off 2.9933** (selected
  ckpt_Afinal_raw, raw-cal scales, constants.npz v2).
  Leaked rates (2.7133) still not decodable, do not quote.
- G1 bar (<=2.80/<=2.97) remains unmet by +0.018/+0.023.
  The quantization tax is now ~+0.005 — essentially
  solved at this size; the remaining gap is float-host
  quality (val28 float sets-off 3.0189), not integer
  format. Next-lane hypotheses, each own pre-commit,
  val12-only selection: longer phase A float training
  (400 -> 600/800 steps, post-hoc raw calibration, QAT
  phase dropped or low-lr polish only — phase B as
  configured costs +0.015 val12); lower peak lr for late-A
  stability; data scale per HOST_SCALE_PLAN. EMA as
  configured in learn7/8 should be dropped or redesigned,
  not retried as-is. None claimed here.
- 5-10% all fronts NOT achieved. Learned host+sets
  remains a component, not an archive codec (broad not
  re-measured here; learn6 broad vs merge12 gaps stand).

## What is NOT proven
- Whether longer float training / low-lr QAT polish
  reaches G1; single seed/protocol only. Phase-B harm is
  shown at lr 3.5e-4/200 steps only.
- Broad classes, c512, Kodak (none evaluated); alpha
  coding; actual-stream bytes on val28 (ideal bits +
  header; roundtrip streams on small crops only).
- C trunk decode for format-v2 constants (Python integer
  trunk + C CDF/set eval proven); decode ns/px on named HW.
Install/site Joshua go.

## Reproduce
```
gcc -O3 -march=native -fopenmp -shared -fPIC -o fastgemm.so fastgemm.c
python3 diag_raw_cal.py        # pre-training diagnosis (val12, learn7 ckpts)
python3 test_qat.py            # qat.py vs proto3 (synthetic)
OMP_NUM_THREADS=2 python3 train.py   # 600 steps, selection val12 (--resume if VM restarts)
python3 gen_constants.py       # selected ckpt + scales -> constants.npz
gcc -O3 -march=native -I../work-learn4 -o eval_bits eval_bits.c -lm
python3 test_causal.py         # G6 audits/roundtrip (dev data)
python3 eval_val28.py 2        # val28 c256 integer + bridge (once)
python3 analyze.py             # gate table from results/selection
```
