# HoloPress mid tier (fm4 predictor + symbol rANS) — KILL

Creator: Joshua Garrett Watts / Holowatts. Lane C, 2026-12-30.
Work only in `work-mid/`; mainline/site untouched, nothing installed.
Base reference: `work-cjxl2/holopress6.c` (hp6cjxl) tiers measured
fresh; fm4 L4 sizes are published (work-adopt/PLAN.md, REPORT.md),
not rerun. All sizes below are real runs, SHA-256 exact RGBA PASS
(incl. hidden RGB) unless noted. Times are child CPU seconds (VM
capped ~1.5 cores, wall throttled — CPU is the honest unit).

## Verdict: KILL as a tier

The premise — fm4's gain is its predictor, so predictor + symbol
rANS lands within +3–8% of fm4 L4 at >10 MB/s decode — does not
hold as measured. Best mid config per item (trial of SG × 2D-match):

| item | fm4 L4 pub | mid best | vs fm4 | base fast | base archive | tournament |
|---|---:|---:|---:|---:|---:|---|
| cathedral-nave-mirror | 58,089 | 82,156 | **+41.4%** | 69,672 | 65,680 | base-fast |
| cathedral-nave-coffer | 69,857 | 95,200 | **+36.3%** | 77,420 | — | base-fast |
| alpha-1 | 229,762 | 326,304 | **+42.0%** | 240,313 | — | base-fast |
| photo-ish | 118,266 | 126,027 | +6.6% | 124,722 | 120,391 | base-fast |
| screenshot-1 | 242,714 | 352,673 | **+45.3%** | 294,028 | — | base-fast |

Tournament never-worse holds by construction (min of mid/base-fast
= base-fast on all 5) — which is the problem: mid never wins, and
its decode (4.6–6.5 MB/s per CPU-core, 1-thread; ~same CPU at
4 threads, wall 1.5–2× better under the cap) is also slower than
base fast decode (13–143 MB/s CPU). Only photo-ish meets the
+3–8%-of-fm4 size target, and base archive already beats it there.
Memory is fine: isolated screenshot decode RSS 42 MB (<64 MB).
Integer/no-float decode: yes (fixed-point OLS, below).

## Why the premise fails (measured decomposition, mirror)

fm4 level ladder run fresh on mirror RGB: L1 (MED + 6 ctx, bit
mixing) 84,316; L2 (blend + 12 ctx + 2D match) 70,584; L3 67,956;
L4 (+OLS etc.) 58,073. Our blend+OLS+match predictor with symbol
rANS: 93–97k before LZ. So fm4's *bit-level context mixing alone*
(L1, weak predictor) already beats our strong predictor + symbol
rANS. OLS removal +14.2% measures OLS's marginal value *inside*
the mixer; it does not imply the predictor carries the gain.
Empirical floor check: H(residual sym | ch×act×OLS-disagree×mq,
1280 ctx) on mirror = 82,868 B — our predictor's residual stream
simply does not contain fm4's 58k; the mixer extracts it via
thousands of hashed bit contexts (exact colour, match APM,
per-bit neighbour-residual contexts) that a 1–4k-context symbol
model does not reproduce.

## What was built (mid.c, ~700 lines, single file)

- Predictor layer adapted from fm4 (Apache-2.0, NOTICE/LICENSE in
  dir, modifications marked): 9-predictor error-weighted blend
  (1/s² weights), cross-channel predictor, 2D match predictor
  (measured harmful in this model — off by default, trial flag),
  OLS taps 10/14/15 per channel.
- **Integer OLS** (fm4 uses double): normal equations in fixed
  point (M,b scaled 2^8, λ=1−1/512/update), Gaussian elimination
  with partial pivoting in int64, w in Q14, ε=(trace/n)>>10.
  Update stride 4 / solve stride 32 default (size-neutral vs
  stride 1/4, ~2× decode). Deterministic, no float in decode.
- Entropy: symbol rANS, prob total 2^14, 1280 contexts
  (ch × activity16 × OLS-disagreement5 × match4), block-adaptive
  histograms (chunk = 2048→8192 px budget, decoder-derived, zero
  side info), prior pseudo-counts by activity. Const-alpha elision;
  subtract-green trial config (wins photo/screenshot, loses
  cathedral/alpha — content-dependent, tournament it).
- LZ match-copy token layer (added after predictor-only measured
  +50% vs fm4): pixel-sequence matches (hash chains, len≥4,
  special distances 1/W±1/2W±1 + bucket/extra), flag/len/dist
  block-adaptive models, covered-pixel residuals folded into the
  literal histogram. Mirror 93,172 → 82,156 with LZ+config tuning.
- Bands of 256 rows, per-band state reset, pthread parallel
  encode/decode. Header carries every decode parameter.

## Dead ends measured (do not retry as-is)

- Nibble-symbol rANS with 4 mixed adaptive context sets
  (distribution mixing, exact-sum counts): mirror 105,317 — worse
  than block histograms (93k). Adaptation noise + dilution.
- 1024-ctx block histograms with heavy prior (384 pseudo) and
  +1 smoothing in quantization: 97–113k mirror. Smoothing/prior
  swamping is a real trap; prior 48 + no +1 smoothing fixed it.
- Predictor switching (match/N-agree copy rules): exact-match rate
  and cross-entropy both worse than blend. Blend stays.
- 2D-match predictor in blend: +3–4k mirror, worse everywhere
  tested. fm4's match value is as mixer context, not predictor.

## Ablations (mirror, SHA PASS)

blend-only 110,260 · +match 115,242(no-OLS) · OLS+blend+match
rANS 93,172 · +LZ 90,065 · +band256/chunk8k/minlen4 86,502 ·
2D-match off 82,867 · OLS stride 4/32 82,156. OLS is worth
~17% here (no-OLS 111,365 in final config) — real, but not
enough. SG: photo 138,679→126,027, screenshot 404,196→352,673,
mirror 82,156→97,994.

## Speed / memory

Decode 4.6–6.5 MB/s/CPU-core (target >10 missed single-thread;
4-thread wall would be ~18–25 MB/s unthrottled if scaling holds —
unverified under cap). Profile: pred_commit (OLS update) 39%,
pred_sample (blend) 37%, ols_solve 12%. Encode CPU 0.13–2.3 s/item
(4 config trials ≈ 4× that). RSS 42 MB isolated screenshot decode.
Base fast decode is 3–20× faster per CPU-core — mid has no speed
story either.

## Keep/kill

**KILL the mid tier.** It loses to base fast on size and decode
speed on every bench item, and misses fm4 by +36–45% except photo.
Salvageable pieces if a future lane wants them: (1) integer OLS
implementation (proven exact, ~17% on cathedral-class content —
candidate for a base-tier literal mode, but base G/LZ already
covers that ground at 65,680); (2) SG config trial idea;
(3) block-adaptive histogram rANS with touched-ctx rebuild.
Do not integrate; no mainline change recommended.

Files: mid.c, bench.py, final_bench.py, final_results.json,
results.jsonl, analyze.py, NOTICE, LICENSE, backups
mid_v1_blockhist.c.bak / mid_v3_predrans.c.bak.
Build: `gcc -O3 -march=native -o mid mid.c -lpthread`
Use: `mid e W H in.rgba out.hpmd` / `mid d in.hpmd out.rgba`,
env MID_SG/MID_MATCH/MID_THREADS/etc. (see mid.c header).
