# work-gradfix — smooth-gradient mode (hdr39), candidate

Creator: Joshua Garrett Watts / Holowatts. Clean-room own code; no
fm4/PAQ/libjxl/AGPL/GPL code. Candidate only: REPORT.md, mainline,
site untouched, no install/push (coordinator merges). Base merge15
(`work-merge15/`, archive 4,344,545 / fast 5,967,301) copied to
`work-gradfix/`; `patch_gradfix.py` + `gradfix.inc.c` add hdr39.
`HP_GRADFIX=1` implies `HP_MERGE15=1`. hdr39 chosen because parallel
lanes already used 37/38 — renumber at merge if needed.
Tuning used ONLY `gradient-dev-*` (30); test split never touched.

## Diagnosis: why fm4/cjxl crush smooth sine

Held-out gradient class was 2.489x geomean vs best rival (archive).
Existing hosts' predictors are all first-order (MED / plane
L+T−TL / averages; Mode J sub-predictors likewise). On a steep
smooth field the plane residual is the mixed second derivative:
clean dev plane-residual H = 1.33–2.28 bits/sample (mean |r| ≈1.45),
MED H ≈4.44. Gradient contexts cannot recover curvature, and
color transforms mix channels with different wavevectors. Result
dev-000: merge15 archive/fast 33,999 vs fm4 11,814 / cjxl-e9 11,630.
Noisy third of dev (σ≈2) was much closer: 93,477 vs fm4 82,442.

What works: a large causal stencil (rows −R..−1 × cols −R..R,
current row −R..−1; R=5 ⇒ 60 taps) with per-channel ridge-LS
fitted weights. It averages rounding noise over ~60 neighbors and
extrapolates curvature — interior residual H ≈0.41–0.48
bits/sample clean dev (vs plane 1.33–2.28). Fixed polynomial
stencils (deg3–4, R4–8) only reached 0.72–0.99: per-image
adaptation to the local wavevector is the key. Per-tile polynomial
fits lose on coefficient cost (16×16 deg5: residual H 0.26 but
≈28KB total with coefficients). NLMS/block-refit causal adaptation
trailed transmitted weights. Two traps measured: (1) fitting
weights on border-fallback samples contaminates the Gram
(interior H 0.62 vs 0.48 interior-only fit); (2) ridge λ choice is
erratic per image (ill-conditioned Gram) — tournament λ exactly.

## What was built

hdr39 payload: cfg byte (bits0–2 cfg, bit4 const-alpha, bits5–7
ridge-λ index), [alpha byte], per-channel μ, arithmetic stream
(weights, then pixel-major residuals).

- Model/channel: pred = μ + a·(m−μ) + Σ wᵢ·(fᵢ−m), m=(L+T)/2,
  fᵢ causal neighbors with clamp fallback at borders. a,w Q10,
  entropy-coded (adaptive exp coding, tap-ring contexts).
- Interior weight set fit on interior samples only; separate
  border weight set fit on border samples (worth ≈900B on dev-000
  vs no border set). Gram cached across λ trials.
- Residuals: zigzag adaptive exp coding, contexts
  channel × gradient-bucket × border × (pred≥μ), adapt shift 5,
  P(nonzero) init 1024. Integer fixed-point decode.
- Trials (exact size, abort vs incumbent): archive
  (R5,λ∈{300,1000,3000}), (R4,1000), (R4-tile128,1000);
  fast (R5,1000), (R4,1000) with smaller fit-sample cap.
  R6/R7 and tile64/32 measured worse, not trialed.
- Gate: smooth scout (sampled plane-residual mean <4 fast / <5
  archive, gradient mean >1), n≤4MP, incumbent >n/16;
  `HP_GF_NOGATE=1` bypasses. Min-selection vs merge15 incumbent
  ⇒ never-worse by construction. `--only-gradfix` isolation.
  Probing envs (HP_GRADFIX_CFG/ADAPT, HP_GF_*) are encode-only;
  files made with non-default adapt/ctxbit/pinit are not format.

## Measured dev (30 gradient-dev, hash-exact 30/30)

Isolation (`--only-gradfix` equivalent, bench-iso.jsonl) vs rivals
on dev (bench-rivals.jsonl; fm4 RGB24 image mode, cjxl e9
keep_invisible):

| split | gradfix | fm4 | cjxl-e9 | geo vs fm4 | geo vs cjxl | geo vs best |
|---|---:|---:|---:|---:|---:|---:|
| all 30 | 1,040,363 | 1,020,498 | 1,106,570 | 1.144 | 0.957 | 1.145 |
| clean 20 | 252,024 | 203,400 | 263,025 | 1.246 | 0.968 | 1.248 |
| noisy 10 | 788,339 | 817,098 | 843,545 | 0.965 | 0.935 | 0.965 |

Wins: vs fm4 10/30 (all noisy), vs cjxl-e9 21/30. Clean dev mean
12,601 B vs merge15 ≈34–38KB class sizes (≈2.8x smaller); the
2.489x held-out hole is mostly closed — remaining gap is fm4 on
clean sine (+24.6% geomean), while noisy gradients now beat both
rivals. Joshua's 5–10%-better-on-all-fronts bar still NOT achieved
on this class vs fm4.

Tournament (integrated binary, bench-tourn.jsonl + retest):
dev-000 fast 13,091 hdr39 (merge15-fast 33,999), archive 12,924
(merge15-archive 33,999); dev-002 fast 12,872 hdr39 (merge15-fast
38,716, hash-fail there in merge15-fast; gradfix hash-exact);
dev-001 fast: scout gate initially closed at plane_resid 3.29
(kept merge15 93,904, missing the 78,997 gradfix win) — gate
relaxed to <4.0 fast / <5.0 archive; retest dev-001 fast
78,997 hdr39 hash-exact (vs merge15-fast 93,904).
Hostile-env decode exact; merge15 decoder clean-rejects hdr39
(rc=1). HP_GRADFIX off ⇒ byte-identical to merge15 ref on
synthetic rand/smooth/alpha/tiny cases; gate-closed content
(random/alpha) unchanged with HP_GRADFIX=1; smooth64 3,630→1,302.
ASan+UBSan stub: encode/decode exact, 60 mutations, 0 reports.
Encode CPU: isolation ≈5–19s/item wall under heavy VM contention
(load ~13, parallel lanes; indicative only) — Gram fit dominates;
decode is a 60-tap dot product/sample.

## Files / reproduce

- `gradfix.inc.c`, `patch_gradfix.py`, `regen.sh` (pristine
  merge15 → hp6gradfix, -O3; dev binary built -O1, sizes identical),
  `gf_stub.c` (standalone gradfix harness), `proto.c` (predictor
  diagnosis prototype), `bench_iso.py`, `bench_rivals.py`,
  `bench-iso.jsonl`, `bench-rivals.jsonl`, `bench-tourn.jsonl`.
- `./regen.sh`, then `HP_GRADFIX=1 HP_TIER=fast ./hp6gradfix e 256 256
  < ../work-heldout/corpus/gradient-dev-000.rgba > out.hp` and
  `./hp6gradfix d < out.hp | sha256sum` vs the .rgba.
- Next steps if adopted: full-corpus archive/fast bench (gate CPU
  on photo/flat classes), fm4-clean gap (context mixing over
  residuals / second-order correction contexts), renumber hdr if
  37/38 lanes land first.

Verdict: **keep as candidate** — hdr39 closes most of the gradient
hole on dev (clean ≈2.8x smaller than merge15, beats cjxl-e9
geomean, noisy beats fm4), never-worse tournament, hash-exact.
Install/site/push = coordinator/Joshua go.
