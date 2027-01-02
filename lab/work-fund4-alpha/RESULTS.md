# Fund4 — quotient-fiber exact alpha: KILL

Creator: Joshua Garrett Watts / Holowatts. Lab only; no install/site/push.
Code: `experiment.py`, raw: `results.json`, log: `run3.log`.

## Verdict: KILL (gate failed by a wide margin)

Pre-committed gate: KEEP iff best quotient-fiber (QF) arm beats best non-QF
control by ≥1.0% of held-out total bits incl. table MDL, and beats its
shuffled-alpha twin. Best QF (`qf_sg_apred`) is **+17.7% worse** than the
best control (subtract-green), losing on **all 6 held-out frames**. It does
beat independent RGB+A by 3.1% and crushes its shuffled twin, so the alpha
coupling is real — it just doesn't pay for the fiber.

## Idea tested

Per channel: quotient `Q = round(C·A/255)` (premultiplied/visible color),
fiber `F` = rank of `C` within `{c : round(c·A/255) = Q}` at that `A`.
Bijective given `A`, incl. hidden RGB under `A=0` (`Q=0, F=C`) and `A=255`
(fiber size 1, free). Claim: Q is smoother/more predictable than C, enough
to pay for coding F.

## Protocol (matched coder, held-out)

- Train (tables/contexts fit here only): real-frames alpha-1, alpha-2;
  corpus alpha-x1, alpha-x2; flat-logo-alpha-1 bands 1+4 of 6 (tile
  subsample, ~8.5Mpx, memory). Held-out: alpha-3, alpha-4, alpha-x3,
  alpha-x4, flat-logo-alpha-2, flat-logo-alpha-4 (15,025,892 px).
  No exact-duplicate frames across split (SHA checked; same VJ sequence,
  different frames).
- Every arm: A plane first (Paeth residual, gradient context), then colour
  streams, Paeth prediction, context tables (gradient×alpha-bucket for
  colour residuals — current-pixel A is decoder-known in ALL arms;
  alpha-bucket×fiber-size-bucket for fiber). Same estimator everywhere:
  exact prequential adaptive bits, Dirichlet(κ·p₀) prior per context with
  p₀ from train tables, reset per held-out frame, κ=128 headline
  (κ=16/1024 sensitivity: rankings unchanged, totals move <0.7%).
  Static-table cross-entropy also recorded in results.json — it is
  catastrophically harsh under distribution shift (logo-2 hidden-white
  fiber unseen in train) and is NOT the headline.
- Table MDL charged once over held-out set:
  Σ_ctx (M_ctx−1)/2·log₂(n_ctx+1), M = symbols seen in train context.
- Arms: `indep` RGB+A, `indep_noactx` (diagnostic), `subgreen`
  G/R−G/B−G, `qf_naive` (Q Paeth + F raw), `qf_ctxpred` (F−F̂, F̂ from
  Paeth-predicted C), `qf_sg_ctxpred` (subtract-green on Q planes),
  `qf_apred` (Q predicted A-aware: Q̂=round(ĉ·A/255)), `qf_sg_apred`
  (both), plus shuffled-alpha twins of naive/ctxpred (A′ = seeded
  within-tile permutation of A; decoder permutes decoded A identically,
  A cost/marginals/fiber sizes preserved, coupling destroyed).
- Exactness: reconstruction from (A,Q,F), from (A,subtract-green), and
  from shuffled-A′ QF verified pixel-exact on every train+held-out frame,
  SHA-256 of RGBA recorded in results.json. Hidden RGB included:
  logo-2 is 54.7% A=0 with 100% nonzero hidden RGB (white, mean 255);
  VJ frames ~80–83% A=0, hidden RGB ≈0; amid (0<A<255) is only
  1.3–9.4% of held-out pixels.

## Numbers (held-out, adaptive κ=128 data + table MDL)

| arm | total bits | bpsp | vs subgreen | table bits |
|---|---:|---:|---:|---:|
| subgreen (best control) | 16,069,896 | 1.0695 | — | 110,160 |
| indep RGB+A | 19,531,296 | 1.2998 | +21.5% | 170,527 |
| indep_noactx | 21,716,757 | 1.4453 | +35.1% | 76,480 |
| **qf_sg_apred (best QF)** | **18,917,506** | **1.2590** | **+17.7%** | 89,274 |
| qf_apred | 21,472,701 | 1.4290 | +33.6% | 109,877 |
| qf_sg_ctxpred | 22,729,948 | 1.5127 | +41.4% | 98,466 |
| qf_naive | 31,875,222 | 2.1214 | +98.4% | 122,170 |
| qf_ctxpred | 33,124,619 | 2.2045 | +106.1% | 137,974 |
| qf_naive_shuffled | 85,592,978 | 5.6964 | +432.6% | 325,228 |
| qf_ctxpred_shuffled | 62,153,981 | 4.1365 | +286.8% | 332,282 |

Per-frame (data bits): qf_sg_apred loses to subgreen on alpha-3
(3,695,900 vs 3,098,190), alpha-4 (2,823,446 vs 2,479,132), alpha-x3
(4,089,663 vs 3,431,506), alpha-x4 (3,611,360 vs 3,083,817), logo-2
(185,903 vs 179,725), logo-4 (4,421,956 vs 3,687,363). No frame wins.

## Mechanism (why it dies)

Stream decomposition (held-out data bits): A = 6,418,159 (shared).
Subtract-green colour = 9,541,576. Best quotient colour stream
(subtract-green on Q, A-aware prediction) = 8,423,086 — quotient
smoothing is real: **−1,118,490 bits (−11.7%)** vs subgreen colour.
But fiber costs 3,986,986 bits (ctxpred) or 2,753,394 (naive, the
cheaper fiber coding) — **2.46× the entire quotient saving**. Break-even
fiber budget is 1,118,490 bits; best measured fiber is 2.75M.
Cherry-pick bound (best Q stream + best fiber stream, ignoring that no
single arm achieves both): 17,594,639 data bits, still **+10.2%** vs
subgreen data. Fiber-free oracle bound would be −7.0% — the quotient
gain exists, the fiber tax eats it 2.5× over.

Two sub-lessons, both measured:
1. Naive Paeth-on-Q re-pays alpha noise in every channel (Q inherits A
   noise scaled by C; Q streams 7.4–7.8M bits/channel vs indep
   4.3–4.4M). A-aware prediction Q̂=round(ĉ·A/255) fixes most of it
   (→3.6–3.7M/channel) and is mandatory for any premul scheme.
2. Fiber-delta-from-ĉ coding is *worse* than raw fiber index
   (3.99M vs 2.75M): ĉ is bad exactly at alpha edges (hidden-RGB
   discontinuity), and the delta alphabet/contexts spread wider than
   the raw index distribution given (alpha, fiber-size).

Shuffled control confirms the coupling is real and large (QF naive
31.9M true-A vs 85.6M shuffled) — this is not an alphabet artifact;
the true-A gain is simply smaller than the fiber bill. Chain-rule view:
H(Q|A,ctx)+H(F|Q,A,ctx) = H(C|A,ctx) for a joint coder, so QF can only
win via modeling convenience; here the split destroys the cross-channel
(subtract-green) and spatial structure the fiber needs, and no context
in the matched coder recovers it.

## Caveats / what would have to change

- Matched coder is Paeth + context tables, not the HoloPress mixer.
  A fiber coder conditioned on Q-residual / ĉ-error / cross-channel
  fiber could close part of the gap, but it must cut fiber cost by
  >59% (2.75M→<1.12M) merely to tie subtract-green, and at that point
  it is direct colour coding reparameterized. No evidence for that here.
- Amid pixels are a small minority (≤9.4%); at A=0/A=255 QF is identity
  plus a fiber stream, so the idea's headroom is capped by the amid
  share on this corpus. A corpus dominated by mid-alpha (soft mattes,
  glows) would be the only place to retest — with the A-aware predictor
  and raw-fiber coding as the starting arm, gate ≥1% vs subgreen.

**KILL quotient-fiber as a general exact-alpha representation.**
Reusable residue: A-aware premultiplied prediction is the correct way to
predict a premul plane if one is ever coded; raw fiber index beats
fiber-delta. Nothing merged, no format change proposed.
