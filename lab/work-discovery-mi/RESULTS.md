# Lane B — residual conditional-MI mining (measured)

Creator: Joshua Garrett Watts / Holowatts. Context: merge14
archive 32 items, 4,345,848 B (`work-merge14/RESULTS.md`).
No install/site/push. Method + gates pre-committed in
`GATES.md` (amendments 2–9b disclosed there, all before the
full-corpus run that produced these numbers; three estimator
designs were rejected on smoke calibration — see below).

## Headline

**No proven unbanked discovery.** In the proxy, almost every
candidate passes the literal discovery gate — but so do
known controls that merge14 already banks (NE-residual
+1.59% projected, qgrad-pair +0.94%, N-residual +0.84%), at
the same magnitude as the best novel features. The proxy
baseline is far weaker than merge14's hosts, so projected
bytes are an upper-bound ranking signal, not a saving
estimate. Ranked trial priority (novelty × noise-clean ×
literal-stream retention): **(1) normalized position
(N4, esp. N4×orientation), (2) far-diagonal residual
(x+2,y−1), (3) orientation×Laplacian/curvature geometry
interaction (strongest on literal stream, but noise-fail —
likely already banked), (4) local-variance ratio,
alpha-class.** Killed: tile64-edge phase, border distance,
residual parity/mod-4 structure, position phase (x/y mod,
phase64 — already banked, negative).

## Method (as run)

- Corpus: archive-32, deterministic 16-row bands,
  ≤262,144 px/item sampled, features on full image.
  Primary pool = 31 items minus `noise`, 3,756,014 merge14
  bytes, 26,313,664 sampled channel-samples. Projection =
  per-item gain/sample × full samples, minus gated-trial
  signaling 5 bits/item. Cluster bootstrap over items
  (2000 reps, seed fixed) for CIs.
- Target: MED residual on planes [G, R−G, B−G, A], signed
  magnitude bin, 29 symbols. Within-bin offset excluded
  (parity/mod-4 probed separately).
- Baseline C0b (7,200 ctx): channel × activity8 ×
  grad-sign-pattern9 × prev-channel-residual5 ×
  W-residual5, hierarchical shrinkage a=16.
  NLL/sample primary pool: weak (channel×activity) 0.6421,
  C0b prequential 0.5282.
- Primary estimator: IPF conditional adjustment,
  P1(s|C0b,F) ∝ P0cf(s|C0b)·exp(θ[strata,F,class(s)]),
  strata = channel×activity4 (16), 7 symbol classes,
  θ fit on opposite 8192-block fold by iterative
  proportional fitting (8 iters, smoothing 64, cap ±3),
  net of strata-only recalibration. Lower bound on
  I(S;F|C0b) in the mixer/APM model class; does not
  double-count baseline-mediated effects.
- Rejected estimators (smoke calibration, `GATES.md`
  amendments 4/7/8): prequential full-split (shuffled
  −0.024…−0.037 bits/sample), full-split crossfit
  (shuffled −0.08…−0.10), unconditioned ratio adjustment
  (double-counts; alpha class −0.008…−0.028/sample).
  Final shuffled nulls: −0.0004…−0.0021/sample pooled
  (parameter penalty, L-dependent). Noncausal ceiling
  (residual at x+1, invalid): +0.0190/sample, +4.07%
  projected — causal candidates are well below it.
- Sensitivities: copyhit=0 subset (literal stream, 10.2%
  of primary samples; retention = nocopy gain / primary
  gain, <0.5 = copy-proxy downgrade), `noise` item
  (geometry features must beat their noise gain/sample),
  excl-`alpha-logo`, per-class projections, oracle-gated
  (per-item trial selection) projection ≈ always-on for
  top features (sign consistency is high).

## Ranking (primary pool, IPF; proj = projected % of
3,756,014 B, gated signaling charged)

Novel:
| feature | gain/s | proj | 95% CI % | posB | nocopyRet | noise/s |
|---|---:|---:|---|---:|---:|---:|
| N4 normpos (4×4) | +0.00416 | **+1.206%** (45,306 B) | [+0.70,+1.82] | 0.76 | 0.21 | −0.0009 |
| N10 res (x+2,y−1) | +0.00373 | +0.963% | [+0.63,+1.39] | 0.97 | 0.40 | −0.0012 |
| N14 locvar ratio | +0.00195 | +0.868% | [+0.41,+1.40] | 0.85 | 0.14 | +0.0006 |
| N20 alpha class (W) | +0.00099 | +0.679% | [+0.25,+1.17] | 0.56 | 0.13 | 0.0000 |
| N23 MED mod 4 | +0.00080 | +0.508% | [+0.28,+0.80] | 0.85 | −0.14 | −0.0001 |
| N8 res (x−2,y−1) | +0.00246 | +0.499% | [+0.28,+0.77] | 0.74 | 0.30 | +0.0014 |
| N22 neighbor LSB | +0.00136 | +0.492% | [+0.26,+0.78] | 0.83 | 0.31 | −0.0007 |
| N9 res (x−1,y−2) | +0.00199 | +0.464% | [+0.26,+0.71] | 0.86 | 0.29 | +0.0012 |
| N13 orientation/coherence | +0.00158 | +0.353% | [+0.16,+0.61] | 0.83 | 0.78 | −0.0008 |
| N21 cross-channel grad | +0.00072 | +0.272% | [+0.15,+0.41] | 0.90 | 0.19 | −0.0000 |
| N5 border dist | −0.00024 | +0.051% | [−0.02,+0.11] | 0.77 | — | +0.0015 |
| N25 tile64 edge | −0.00005 | −0.011% | [−0.04,+0.02] | 0.43 | — | +0.0007 |

Partial (OLS taps already use the information for the mean):
N12 Laplacian +0.885% (noise/s +0.0159 — **noise-fail**),
N7 res (y−3) +0.524%, N6 res (x−3) +0.452%,
N11 curvature +0.433% (noise-fail, retention 1.15),
N17 since-zero +0.231% (nocopy projection negative).

Combos (exploratory): C_N13×N12 +1.909% (nocopy proj
27,186 B, retention 0.53, noise-fail), C_N4×N13 +1.766%
(retention 0.23, noise-clean), C_N4×N14 +1.731%,
C_N14×N13 +1.493%, C_N11×N13 +1.124% (nocopy proj
29,360 B, retention 0.81, noise-fail), C_N20×N21 +0.908%,
C_N22×N23 +0.621% (nocopy negative), C_N6×N7 +0.563%,
C_N8×N9 +0.496% (retention 0.04).

Known controls (already in merge14; calibration only):
K4 NE-res +1.587%, K1 qgrad-pair +0.939%, K7 N-res
+0.839%, K3 NN-res +0.676%, K2 WW-res +0.532%,
N15 win-ratio +0.457%, K8 W-res +0.360%, N24 prev-zero
+0.203%, N16 sign-run +0.168%; position N1 x-mod4
−0.088%, N2 y-mod4 −0.476%, N3 phase64 −1.712%.
Event features (copy/run/recency, already signaled):
K5 copyhit +9.91%, N19 recency +3.61%, K6 hrun +3.09%,
N18 vrun +3.07% — the proxy's missing copy machinery is
its largest single gap, which is why absolute projections
cannot be read as merge14 savings.

Parity/mod-4 probe (given C0×mag-bin, IPF net of
recalibration): parity gains N22 +0.00002, N23 +0.00005,
K1 −0.00013 /sample; mod-4 −0.00022…+0.00029.
**No within-bin parity structure left** — killed. (Raw
adjustment without recalibration subtraction falsely
showed +0.035…+0.056 on cathedral; that was baseline
miscalibration, not feature signal.)

Class pattern: alpha items dominate projections
(alpha class = 1.72M of 3.76M primary bytes; N4 alpha
+24,082 B of its +45,306 B; cathedral +6,630 B, flat
+13,745 B, photo +863 B). Excl-alpha-logo percentages
are uniformly slightly higher (N4 +1.404%), so no single
item drives the ranking. Nocopy fraction by class:
photo 0.255, cathedral 0.229, alpha 0.163, flat 0.009 —
flat-class gains are almost entirely copy-regime proxy
artifact; discount flat projections accordingly.

## Gates (pre-committed, literal)

Discovery = proj ≥0.10% (≥3,756 B) AND bootstrap CI of
pooled gain/sample >0 AND positive on ≥50% of primary
bytes. Promising ≥0.03% + CI>0. Kill <0.01% or CI∋0.

- Literal DISCOVERY (proxy): N4, N10, N14, N20, N23, N8,
  N22, N9, N13, N21; all partials; all combos.
- KILL: N25 tile64 (−0.011%, CI∋0), N5 border (CI∋0,
  nocopy negative), parity/mod-4 probe, position phase.
- **Calibrated verdict overrides the literal gate for
  build decisions**: known controls pass the same gate at
  0.53–1.59%, so passing it is evidence of proxy-baseline
  weakness, not of unbanked merge14 structure. No novel
  feature exceeds the known-control band. Downgrades:
  retention <0.5 (most features — gain concentrated in
  copy regime), noise-fail (N11, N12, C_N13×N12,
  C_N11×N13 — predictor-geometry, likely banked by
  grad729/OLS), flat-class concentration.

## Recommended next trials (in order, each as gated
archive trial vs merge14, keep only if archive improves
and never-worse holds)

1. **N4 normalized position** (4×4 quadrant of x/W, y/H)
   as mixer/APM context index, alone and ×N13
   orientation. Novel (merge14 position models are
   absolute x/y phase, which measured negative here),
   noise-clean, broad across classes. Risk: retention
   0.21 — may mostly proxy copy-regime composition.
2. **N10 far-diagonal residual** (x+2,y−1) signed-mag
   bucket as context/model input; posB 0.97, retention
   0.40, nocopy proj 10,547 B. Check overlap with
   existing neighbor-residual hashes first.
3. **Geometry interaction** orientation×Laplacian (or
   curvature×orientation) as APM index — strongest
   literal-stream signal (nocopy +0.047…+0.053/sample)
   but noise-fail; build only if integration is cheap,
   expect grad729/OLS to have banked most of it.
4. N14 locvar ratio / N20 alpha-class only bundled with
   1–2 (retention 0.13–0.14 alone = copy-proxy).
Do not build: tile64 phase, border, parity/mod-4,
since-zero, LSB/MED-mod4 as literal contexts (nocopy
negative), far-axial residuals alone (partial, OLS).

## Limits

Proxy ≠ merge14: MED residual bins vs bitmix bit-coding
with OLS/copy/successor; C0b weaker than hosts (known
controls quantify the overstatement, ~0.5–1.6% projected
for already-banked features); IPF model class is a lower
bound on conditional MI but the projection to archive
bytes assumes proxy gain/sample transfers 1:1, which the
known controls refute. Band sampling assumes row bands
represent unsampled rows. Estimator amendments were
driven by smoke items (mandala/noise/alpha-1/cathedral)
and disclosed in `GATES.md`; feature list and gates were
fixed before any full-corpus gain was seen.

## Files / reproduce

`GATES.md` (pre-commitment + amendments), `mine.py`
(feature construction; archive loaders), `preq.c`/`preq`
(estimators), `analyze.py` → `summary.json`, `analyze.log`,
per-item `results-<item>.json` (32), `run_stream.sh`
(resumable, per-item process; VM restarts/OOM survived by
skipping banked items).
Reproduce: `gcc -O3 -ffast-math -march=native -o preq preq.c -lm`,
then `./run_stream.sh <items...>` (two streams used),
`python3 analyze.py`.
