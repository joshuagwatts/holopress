# HoloPress learned lane C — PRE-COMMIT
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Written before any work-learn4 evaluation. Inputs: REPORT.md round
2027-01-01r, work-v3int/SPEC.md (§10 open dependency: trunk
fixed-point CDF evaluator), work-v3broad/RESULTS.md (B exact-(R,G)
value-set gain generalizes; host-blindness caveat), work-learn3
(host v2, ckpt_13.76M int-sim, 19,126 params, 18,828 MACs/px).

Two deliverables, candidates only. No install/site/push, no corpus
redistribution, no mainline/REPORT edit by this lane.

## Hard rules (frozen)
- **Kodak: test-only, NOT re-evaluated in this lane, no tuning on
  it.** Known aggregates (host int-sim 3.063, +exact sets 2.575 bpsp)
  are cited, never re-measured here.
- License-clean data only: reuse read-only Open Images CC BY 2.0
  corpus/manifest from work-leap-learn2 (600 train / 40 val whole
  images, per-image license/author/sha256 in manifest). No
  DIV2K/Flickr2K/CLIC. Images/checkpoints/derived per-pixel arrays
  stay local, aggregates only in RESULTS.md.
- Split discipline: val images 0-11 = Quant-calibration set (as
  learn_v3/v3broad). Primary eval = **val28** (val 12-39, center
  256 crops; c512 secondary if time). Any fitting in this lane uses
  train split only. No parameter is selected on val28.
- Mechanism frozen where inherited: B exact-(R,G) sets cap16, eps
  20 contexts Q14, switch >=1%, TOT=32768 CDF interface
  (work-v3int/SPEC.md). Coarse mode not re-litigated (never won).

## Deliverable 1 — trunk fixed-point CDF evaluator (SPEC_TRUNK_CDF.md + prototype)
Interface (per pixel, per channel; symbol = channel value 0..255):
integer mixture params on fixed grids — mu1/mu2 Q10 clipped
[-64,64], log-scale ls1/ls2 Q10 clipped [-1.5,5], w/a/neighbor
logits Q8 clipped [-12,12], neighbor candidate residuals cand[6]
int, alphabet residual floor rmin int. Output CDF[257] uint16,
TOT=32768, exactly the work-v3int §2/§3 contract.
Evaluator: integer-only. Sigmoid/exp/inv-scale via normative
constant tables (generated once from the stated double formulas,
shipped as constants, hashed; decoder computes no exp/sigmoid),
linear interpolation, Q20 internal probability, one reciprocal for
alphabet renormalization, neighbor mass only for in-alphabet
candidates (matches float p_base definition). Conversion from the
current int-sim float oadj to the integer interface is
round-to-nearest (half away from zero) after the stated clips;
that requantization tax is part of what is measured, not hidden.
Upstream trunk arithmetic (matmuls/state/features/adjust) is NOT
claimed integer by this spec; the spec states exactly what the
trunk must emit and what remains owed upstream.

Gates (val28 c256, pixel-weighted bpsp = bits/(3*px)):
- G1 correctness: CDF monotone, freq>=1, CDF[256]=32768 on every
  evaluated pixel/channel; scalar Python == vectorized Python ==
  C on test vectors (byte-identical CDFs); B exact-set stream
  roundtrip SHA-256 exact on >=2 val crops using integer CDFs.
- G2 tax: all-channel integer-CDF ideal bits (no sets) minus float
  host bits <= +0.002 bpsp; and B switched (integer CDF + integer
  sets, GR float proxy as in work-v3int) minus float switched
  <= +0.002 bpsp. (Set gain on val28 c256 was -0.178 bpsp; the
  evaluator must keep >=98.8% of it.)
- G3 CDF fidelity: max |CDF_int - CDF_floatref| reported; gate
  <=4 units of 32768 (floatref = work-v3int cdf_from_collect rule).
- G4 cost: C materialization ns/px/channel measured on this VM
  (synthetic + real val params); no pass number pre-claimed, but
  if >500 ns/px/channel the RESULTS must cost the pointwise
  alternative before recommending materialization.

## Deliverable 2 — host scale/data plan + B-head (R,G) shrinkage probe
HOST_SCALE_PLAN.md: scaled host design in which (a) the B head
sees exact current (R,G) (and R head exact G), (b) exact-(R,G)
B value sets remain a switch-protected component, (c) training
data is license-clean at scale with per-image license verification
and whole-image splits, (d) decode price tiers and integer
contract (Deliverable 1 + work-v3int) are designed in, not bolted
on. Pre-committed gates for that future build are stated in the
plan (val28/broad first; Kodak one-shot only after val gates pass;
no Kodak tuning loop).

Shrinkage probe (diagnostic, this lane): frozen host v2 trunk
(int-sim h2), train ONLY a zero-init correction MLP on the B head
inputs [h2, exact-(R,G) features] -> delta to 12 B params.
Fitting: train split only, deterministic subset (96 train images,
center 256 crops, pixel subsample with fixed seed), fixed budget
(Adam, fixed steps/lr, grad clip; no checkpoint selection on any
val). Eval once on val28 c256: base host vs RG-head host, each
with sets off (normalized base) and exact sets on (float set_pass
accounting, as v3broad). Report set gain before/after
(G0, G1), shrinkage 1-G1/G0, and total switched bpsp both ways.
Interpretation frozen in advance:
- Probe is a lower bound on a retrained host (frozen trunk, small
  correction, float params); it can show direction/magnitude of
  shrinkage, it cannot kill or certify the scaled host.
- Shrinkage claimed only if G1 < G0 AND RG-head switched total
  improves on base switched. If total does not improve, the
  correction design is rejected at this scale (sets stay).
- Either way the plan keeps sets switch-protected: a global
  (R,G) head cannot memorize per-image exact-color repeats, so
  zero shrinkage is a possible honest outcome.

## Reporting
RESULTS.md: honest bpsp tables (float vs integer, sets on/off,
probe), costs, what is NOT proven, next gates. Aggregates only.
No Kodak rows, no per-image val rows in RESULTS.md.

## Amendment 2027-01-01 (pre-eval, found on calibration val0)
Neighbor (softmax) logits are NOT clipped to [-12,12]: host oadj
wv logits reach ~80 and clipping destroys softmax diffs (CDF error
up to 21k units on val0). wv logits use full Q8 int16 range
[-128,128); softmax subtracts max and exp clips diffs at -16.
w/a logits keep [-12,12] (sigmoid saturation, <=6 Q20 ulp).
No val28 data was touched before this fix.

## Amendment 2 (pre-eval, calibration val0/1 only)
Interface grids widened Q10/Q8 -> uniform Q12 int32 (mu/ls/logits):
at Q10, mu requantization at sharp scales (s=0.223) moved CDF by
up to 17 units (bits tax still ~0). Evaluator parameterized by TOT
(32768 default per work-v3int; 65536/262144 measured as options)
because all-channel accounting may revisit the TOT choice that
work-v3int made on B exact-mode tax alone. Gates unchanged.

## Amendment 3 (pre-probe)
Shrinkage probe gets an identical h2-only control arm (RG features
zeroed, same seed/budget/data order): extra head capacity alone may
improve the B head and shrink set gain; only RG-vs-control
differences are attributed to exact (R,G) information.

## Amendment 4 (probe restart, gradcheck catch)
Probe gradient lacked mu/ls clip masks (ls floor binds often);
first probe run killed at CTL step ~1, no val touched. Fix:
correction delta applies to clip(mu/ls) base params (head outputs
params directly in scaled host), gradient masked where
clip+delta exceeds bounds. Same budget/seed/data.
Boundary refinement: clip mask includes boundary (right/left
derivative at floor/ceiling), since delta applies after clip.
