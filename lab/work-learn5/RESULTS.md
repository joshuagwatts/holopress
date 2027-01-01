# HoloPress learned lane — trunk upstream integer spec + C skeleton: RESULTS
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.
Pre-commit: PRECOMMIT.md (+2 amendments). Inputs: HOST_SCALE_PLAN
§8.2, SPEC_TRUNK_CDF §7, work-v3int set/range spec. **Kodak not
re-evaluated, no tuning on it.** Data: Open Images CC BY 2.0
read-only (work-leap-learn2); val0-11 calibration/dev/ablation,
val28 (12-39) primary eval. Aggregates only. No install/site/
github, no corpus redistribution. Candidates only.

## Verdict
The integer trunk is **specified, implemented in Python + C
byte-identically, and roundtrips end-to-end** — but the rate
gate **FAILED as written**, and the failure is the finding:
host v2's trained features are **not causal**. Edge padding
reads the current/future pixels on the top row and left column,
and mincand R/B features read current G before it is decoded.
Every prior learned-lane rate (float, int-sim, integer-CDF)
was measured with those leaks in place. Making the trunk
actually decodable at current weights costs **+0.166 bpsp**
on val28 c256 (switched 2.8788 vs int-sim-converted 2.7133).
The integer arithmetic itself is not the problem (decomposed
below); the architecture's feature definition is. A scaled
host must train with causal features from the start, and its
gates must be re-baselined against causal-integer numbers,
not the leaked ones.

## 1. What was built (SPEC_TRUNK_UPSTREAM.md)
Pure-integer trunk upstream of the CDF evaluator: causal-fetch
integer features (76) + state inputs (14), int8-weight matmuls
with Q31-multiplier requantization to Q12 pre-activations,
int8 activation grids (sa1/sa2 calibrated val12), per-column
recurrent state (/127, SIG_LUT sigmoid/tanh), EMA states
(154/256 fixed-point), integer adjust (lin /512, extra /64,
tanh(R/6) via SIG_LUT), emitting Q12 mixture params exactly
per SPEC_TRUNK_CDF §1. Constants generated offline from host
v2 weights + Quant scales (`gen_constants.py`); multiplier
relative error <5e-10. Side info 21,616 B trunk + 8,196 B
SIG_LUT (shared with CDF tables) = 29,812 B, uncounted in
bpsp per prior convention (at val28 c256 scale that is
29,812 B over 1.835M px if charged to one image-set; a real
format amortizes it in the decoder, stated not hidden).
Channel order/staging: G, R|G, B|G coding values G,R,B;
adjust staged as G/R residuals become known. (Prior
work-learn4 accounting coded rgb[:,ch]=(R,G,B) against SG
channels; symbol-shift invariance makes the bits differ
~1e-5 bpsp, measured val0 — baseline comparisons below are
unaffected at quoted precision, and this lane uses the
decodable mapping.)

## 2. Correctness (G1 PASS)
- Python trunk == C trunk byte-identical (oadj_q12 + final
  state, SHA-256 of dump) on 9 synthetic extremes (flat,
  black, white, noise, checker, gradient, 1x1/1x7/7x1) +
  val0/val1 c256 crops.
- Pointwise CDF == materialized CDF (2,000 px x 3 ch x 7
  boundaries, TOT=65536).
- Serial-causal full-RGB roundtrip SHA-256 exact: 16x16
  palette pattern (B set applied 252/256, hit rate 1.0) and
  val0 12x12 crop (applied 13/144, hits 5). Decoder recomputes
  trunk from decoded-so-far image per channel stage and asserts
  params equal encoder's — this test is what caught the
  causality leaks. Streams: G/R range-coded, B exact-set
  stream (work-v3int), TOT=65536.
- Features Xq/Uq matched int-sim float quantization exactly
  on val0 before the causality fixes (interior unchanged by
  the fixes).

## 3. Rate (G2 FAIL)
val28 c256, TOT=65536, ideal bits, pixel-weighted bpsp:

| measure | bpsp | vs int-sim baseline |
|---|---:|---:|
| int-sim trunk converted, switched (work-learn4) | 2.7133 | — |
| **causal integer trunk, switched** | **2.8788** | **+0.1655** |
| int-sim converted, sets-off | 2.8835 | — |
| causal integer, sets-off | 3.0510 | +0.1675 |
| causal integer exact sets (all 28 chosen) | 2.8788 | set gain 0.1722 |

Per-channel sets-off contributions: G 1.4606 (int-sim 1.3248,
+0.1358), R 0.7941 (0.7783, +0.0158), B 0.7962 (0.7804,
+0.0159). Gate was switched <=2.7153 and sets-off <=2.8855:
**both failed by ~0.16 bpsp.** Exact-set gain survives
(0.1722 vs 0.1702 int-sim switched-vs-sets-off gap) — sets
remain the exact-color mechanism, switch chose exact on
28/28 images.
Secondary c512 causal baseline: **not completed** — first
attempt OOM-killed (539 MB CDF materialization per worker;
chunked set layer implemented and validated identical vs
intset on val0, b_exact 82704.1086998463 both), second
attempt killed after ~9 min at shared-VM CPU quota with
workers at ~90 CPU-s each (full run estimated ~1 h wall).
No c512 number is claimed; float c512 switched 2.540 cited
from work-v3broad carries the same leaks.

## 4. Decomposition (calibration val0-11 c256, sets-off)
Ablations on calibration split only; val28 not used for any
design choice, and not re-evaluated with ablation variants.

| variant | bpsp | delta |
|---|---:|---:|
| true-G mincand + edge-pad fetch (trained features, non-causal) | 2.6158 | — |
| true-G mincand + causal fetch | 2.6534 | border causality +0.0376 |
| pred-G mincand + causal fetch (shipped spec) | 2.7572 | mincand causality +0.1038 |
| best other surrogate (cap12) | 2.7568 | noise, not adopted |
| W-G / N-G / zero / cap6 / half surrogates | 2.7582–2.7934 | none recovers |

- Mincand causality (+0.104) is mostly G-channel damage
  (+0.098 of it): shared trunk hidden layers read the shifted
  mincand R/B features and misprice G. No decoder-known
  surrogate (neighbor G, caps, scaling, zero) recovers it.
  Two-pass staging cannot fix G either (G params come from
  the placeholder-feature pass).
- Border causality (+0.038) is far larger than the 0.78%
  border-pixel share: top-row/left-column feature changes
  propagate through EMA_v and per-column state down the image.
- Integer arithmetic (requant multipliers, LUT sigmoid/tanh,
  Q12 output vs int-sim out_steps) is inside the residual
  between true+edge integer (2.6158 val12) and the int-sim
  accounting; no separate int-sim val12 baseline was run, so
  no exact arithmetic-tax number is claimed — but the two
  causality terms (+0.141 val12) already explain the val28
  failure magnitude (+0.166) without it.

## 5. Cost (G3, measured, no pass number pre-claimed)
18,828 MACs/px (inside archive-tier ~25k cap as a count),
but **per-pixel serial**: EMA_h and left-residual features
make row-batched decode impossible for this host (corrects
HOST_SCALE_PLAN §2.4's row-batch assumption; a scaled host
wanting row batching must drop/replace horizontal-EMA and
left-residual features, or accept serial). C skeleton
(`trunk.c`, gcc -O3 -march=native, synthetic 512x512, shared
VM under other lanes' load): 15.5–26.1 us/px across runs
(0.04–0.06 Mpx/s) for trunk only, before CDF pointwise
(~0.40–0.58 us/chan-px, work-learn4) and B set layer
(38–81 ns/px, work-v3int). Treat absolute ns/px as
pessimistic shared-VM numbers; the shape conclusion stands:
serial matvec trunk dominates decode cost by an order of
magnitude over CDF+sets, and any scaled-host decode tier
must be designed around that (VNNI dot-product layout,
feature-division removal, or architecture change), not
assumed row-batched.

## 6. Honest vs merge11 / plan implications
- Learned host+sets remains a component/research track, not
  an archive codec: it lost every comparable item vs merge10
  archive (work-v3broad), merge11 archive is 4,370,569 B /
  32 items (-0.96% vs merge10, REPORT 2027-01-01s), and the
  causal-integer correction widens the learned gap by a
  further ~0.17 bpsp on photo content. val28 is not in the
  merge corpus; no direct tournament claimed. Kodak cited
  2.575 +sets carries the same feature leaks plus lattice/
  host-blindness caveats — do not quote it as a decodable
  rate at current weights.
- HOST_SCALE_PLAN gates G1/G2 were written against leaked
  baselines (val28 c512 switched float 2.540, c256 integer
  2.7133). Causal-integer baselines from this lane (c256
  switched 2.8788; c512 not completed, §3) are the honest starting line;
  gate targets need re-derivation by Joshua/plan owner, not
  silent movement here.
- Next in plan order, with corrections: (§8.3) data Phase A
  acquisition + G0 audit — not done here, no download in
  this lane; (§8.4) GPU harness must reproduce the **causal**
  feature definition (causal fetch, pred-G feature
  candidates, serial EMA_h) or explicitly redesign features
  for row batching and train that; training with proto3
  features would re-create the leak. Scale probe remains
  gated behind G0 + harness, none claimed.
- What survives intact: CDF evaluator + TOT=65536, B exact
  sets (gain preserved under causal trunk), integer trunk
  arithmetic/spec/C skeleton as the format contract for a
  retrained host, RG-head probe conclusion (sets are the
  exact-color mechanism).

## 7. What is NOT proven
- No retrained causal host exists; whether training with
  causal features recovers the +0.14–0.17 bpsp (the leaked
  information is genuinely unavailable, so some of it is a
  real architecture-rate increase, not just distribution
  shift) is unmeasured.
- Actual-stream bytes for val28 (ideal bits + header byte
  only; range overhead ~+0.0007 bpsp at TOT=65536 measured
  work-learn4 on val12/13 sets-off).
- C decode of CDF+sets integrated with trunk (components
  proven separately; trunk C + Python end-to-end roundtrip
  proven; full C codec not built).
- Broad classes (grain/screenshot/cathedral/alpha) under
  causal trunk; no Kodak, broad, or alpha re-evaluation.
- Decode ns/px on uncontended/named hardware.
5-10% all fronts NOT achieved. Install/site Joshua go.

## Reproduce
```
python3 gen_constants.py     # constants.npz/.h + meta
gcc -O3 -march=native -o trunk trunk.c
python3 test_trunk.py        # hash/pointwise/serial roundtrip
./trunk bench 512 512 10     # C trunk ns/px (shared VM)
python3 eval_trunk.py 256    # val28 c256 (pool 4, ~5 min shared)
python3 eval_trunk.py 512    # val28 c512 baseline (slow, pool 2)
python3 ablate_mincand.py    # calibration val0-11 surrogates
python3 ablate_border.py     # calibration border isolation
```
