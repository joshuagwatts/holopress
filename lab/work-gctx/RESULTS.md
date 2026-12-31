# HoloPress Mode G context properties (work-gctx, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = `work-cjxl2/holopress6.c`
(merged tiers + Mode J), copied to `base.c`. Candidate `holopress6.c` =
base + `patch_gctx.py` (asserts every hunk, re-runnable from pristine
base). Work only in this dir; no mainline install, no site push.
Ideas only, clean-room integer reimplementation (JXL MA properties
max_error / previous-channel); no libjxl code, no fm4 code touched
(Apache attribution n/a), no AGPL/GPL code. Every size below is a real
run, SHA-256 exact RGBA PASS incl. hidden RGB under alpha=0, decode
under hostile `HP_GCTX=7/HP_GCTX_FOLD=1` env (header carries params).
Times are child user+sys CPU on a contended VM — upper bounds.
Build: `gcc -O3 -march=native -o hp6gctx holopress6.c -l:libzstd.so.1 -lm -lpthread`
Bench: `run.py item,... variant,...`, data `results.jsonl`
(+ `results-product.jsonl`, `results-factored1.jsonl`, `results-seed.jsonl`
for killed intermediate designs).

## What was built

**Factored gctx contexts in Mode G** (literal/copy/sym residual tokens,
where LZ/DP/ANS already win). Properties, all decoder-computable
regardless of tokenization (residual-mag ring of 2 rows in decoder):

- **max_error**: bucket(0 / ≤2 / ≤8 / >8) of max |predictor residual|
  over W/N/NW/NE, same channel.
- **prev-residual**: bucket of |residual| of previous channel, same
  pixel (ch0 = 0; ch1 gets alpha residual, ch3 gets ch2 — existing
  bucket only gave ch≥2 the ch1 error).
- **prev-value**: bucket of previous channel value (ch0: W alpha;
  ch1: alpha; ch2: Y/G/R value; ch3: Co/R−G signed / G value by xform).

Env enum `HP_GCTX`: 0 off, 1 maxerr, 2 prevres, 3 prevval,
4 maxerr+prevres, 5 maxerr+prevval, 6 prevres+prevval,
7 maxerr4+prevres2+prevval2. `HP_GCTX_FOLD=1` drops the legacy err
bucket; `HP_GCTX_K` = base cluster K; `HP_GCTX_SHRINK`,
`HP_GCTX_RESTARTS` encoder-only knobs (below).

**Factored, not product** (first attempt killed, measured): product
contexts (ctx ×16) improved the ANS stream (mirror −626 B) but the
assign blob grew +2,750 B (blob_z 2,633→5,383) and lost overall
(mirror g4 71,771 vs base 69,672; `results-product.jsonl`). Factored:
assign stays base-size (11,664, or 2,916 folded), prop combo selects a
sub-histogram inside the cluster family (`Kc_total = K_base × P`,
P = 4/16). Clustering runs over the joint (prop, token) distribution
per base context. Header: ANS blob rs bits 3–5 = enum, cache-bits
byte bit7 = fold; nctx unchanged u16. MA-tree mode gets the same
properties as tree props 8/9/10 (split only when enabled). Decode
arithmetic integer-only; ctx/hist indices bounds-checked.

**Cluster search** (needed to make factored pay): init by token-mean
quantile is prop-major garbage under the joint layout — mean fixed to
token-only, and factored builds run 4 hash-seed restarts
(`HP_GCTX_RESTARTS`, capped to 1 in sweep-ranking builds), best by
exact cross-entropy of the sub-histograms. Seed variance was ~1%
(alpha-photo g4: mean-init 228,677 → seed2 225,027). Note: hash-seed
init also helps plain base G (mirror g0 seed1 69,514 vs 69,672) — a
separate lever the integrator may want for base G itself; not applied
to base path here, so tournament deltas below include it only inside
the gctx trial.

**Tournament candidate** `HP_CAND=gctx` (default on archive/fast, off
edit): one extra G trial encode, alpha-aware config — constant alpha
→ g2 (prevres), varying alpha → g4 (maxerr+prevres) — gated on G
competitiveness (ansG within 6% fast / 2% archive of current best;
archive only when n > 0.5 MP, see sweep verdict). `HP_GCTX_CAND=2,4`
etc. overrides configs, `HP_GCTX_GATE` the gate. Never-worse by mode
selection.

## Isolation: Mode G only, fast config (`--only-g`, HP_TIER=fast)

Bytes, all PASS. g0 = base G.

| item | g0 | g1 maxerr | g2 prevres | g3 prevval | g4 max+prevres | g4f fold | g6f | g7f |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cathedral-mirror | 69,672 | 70,204 | **69,342** | 69,725 | 70,168 | 69,962 | 69,629 | 70,410 |
| cathedral-coffer | 78,689 | 79,368 | **78,628** | 78,773 | 79,324 | 78,849 | 78,629 | 79,791 |
| cathedral-mandala | 88,231 | – | **87,900** | – | 88,551 | – | – | – |
| cathedral-crypt | 73,284 | – | **72,880** | – | 73,532 | – | – | – |
| cathedral-curved | 73,160 | – | 73,278 | – | 73,908 | – | – | – |
| cathedral-helix | 67,296 | – | **66,933** | – | 67,833 | – | – | – |
| **cathedral6 total** | 450,332 | – | **448,961** | – | 453,316 | – | – | – |
| alpha-1 | 287,616 | – | 280,334 | – | **273,448** | – | – | – |
| alpha-2 | 270,414 | – | 266,107 | – | **258,153** | – | – | – |
| alpha-3 | 363,642 | – | 356,191 | – | **343,341** | – | – | – |
| alpha-4 | 296,506 | – | 287,756 | – | **281,541** | – | – | – |
| **alpha1–4 total** | 1,218,178 | – | 1,190,388 | – | **1,156,483** | – | – | – |
| alpha-photo | 232,172 | 225,675 | 228,104 | 230,393 | **225,027** | 225,887 | 228,210 | 235,852 |
| photo-ish | 131,320 | 131,171 | 131,176 | 131,185 | 131,198 | 131,240 | **130,919** | 131,253 |
| screenshot-1 | **298,446** | – | 299,064 | – | 299,870 | – | – | – |
| flat-art-1 | 391,184 | – | 389,043 | – | **382,387** | – | – | – |
| gradient | 70,656 | – | 65,791 | – | **61,592** | – | – | – |
| flat-shapes | **885** | – | 907 | – | 910 | – | – | – |

Encode CPU: g2/g4 add ~+0.05…+0.15 CPU on cathedral/photo items
(0.18→0.26/0.34 mirror), +0.3…+0.7 on alpha frames (2.55→2.91
alpha-1). Decode CPU: g4 +~50% on alpha-1 (0.22→0.33, resmag ring),
g2 ~neutral (prevres needs no ring). Tree mode: alpha-photo tree-g4
226,234 vs tree-g0 229,427 PASS. Copy/copy-sep/bands/bucket8 paths
PASS (bucket8+g4 alpha-photo 223,253, but bucket8 hurts alpha-1/
mirror — env lever only, not default).

Archive sweep isolation (mirror): ga0 65,680 (25.4 CPU) vs ga2
66,410 (32.9 CPU) — gctx inside the xf/pred/tree sweep **loses and
costs +29% CPU**; hence the archive candidate gate excludes
n ≤ 0.5 MP (sweep territory) by default. Explicit `HP_CAND=gctx`
overrides the gate.

## Tournament vs base candidate (never-worse)

| item | base-fast | cand-fast | base-edit | cand-edit | base-archive | cand-archive |
|---|---:|---:|---:|---:|---:|---:|
| cathedral-mirror | 69,672 | **69,342** | 70,642 | 70,642 | – | – |
| cathedral-coffer | 77,420 | 77,420 | – | – | – | – |
| photo-ish | 124,722 | 124,722 | – | – | – | – |
| alpha-photo | 225,150 | **225,027** | 256,256 | 256,256 | – | – |
| gradient | 511 | 511 | – | – | 511 | 511 |
| flat-shapes | 423 | 423 | – | – | 423 | 423 |
| alpha-1 | 240,313* | 240,313 | – | – | – | – |
| screenshot-1 | 294,028* | 294,028 | – | – | – | – |
| flat-art-1 | 363,229* | 363,229 | – | – | – | – |

*base-fast from work-cjxl2 RESULTS (same binary lineage); cand-fast
re-run here. Never worse on every row measured; wins mirror −330
(−0.47%) and alpha-photo −123. Gate behavior: alpha-1/flat-art
skipped (ansG +20%/+8% over best), screenshot/photo/coffer trialed
and lost, size unchanged. Fast encode CPU +0.2…+0.55/item where
trialed (mirror 0.66→0.87, alpha-photo 1.49→2.03).

Honest read: the properties are real inside G (alpha frames −4.5…
−5.6% isolation, cathedral6 −0.30% via prevres), but G is not the
tournament winner on alpha/photo/screenshot/flat-art — VS/D+/palette/
Mode J already cover those, so tournament wins are small and
cathedral/alpha-photo-shaped. This does not close the cjxl/fm4 gap:
cathedral6 archive base 428,429 / fm4 384,803 (fast-G g2 total
448,961 is a different, cheaper config); alpha1–4 fm4 archive routing
955,448 / cjxl e9 974,409 vs G-g4 isolation 1,156,483; alpha-photo
archive base 213,392; screenshot fm4-routing 242,714 vs base 294,028;
flat-art Mode J 359,522; photo fm4 118,266 / QLIC 118,070 vs base
archive 120,391; gradient fm4 460 vs 511; flat-shapes cjxl 401 vs 423.

## Verdicts

1. **prev-residual (g2) — KEEP, default for constant-alpha.**
   Cathedral6 −1,371 total (wins 5/6), alpha −2.3% alone, photo
   −144. Cheapest decode (no ring). Screenshot/flat controls lose
   (+618/+22 isolation) — tournament/gate absorbs.
2. **max_error — KEEP only combined with prevres on varying alpha
   (g4); KILL standalone/default.** Alone: alpha-photo −6,497 but
   cathedral +532/+679, coffer/mirror/photo mixed. Combined g4:
   alpha1–4 −5.1% total, alpha-photo −7,145, flat-art −8,797,
   gradient −9,064; cathedral6 +2,984, screenshot +1,424. Hence
   alpha-aware config selection, not a global default.
3. **prev-value — KILL as default, keep enum.** Alone wins
   alpha-photo (−1,779) and g6f wins photo (−401), but combined
   forms dilute (g7f alpha-photo 235,852, worst measured; g5f/g6f
   lose to g4/g2 on alpha/cathedral). Not in default candidate.
4. **Fold (drop legacy bucket) — KILL.** g4f loses to g4 on
   alpha-photo/mirror/coffer/photo; the legacy bucket carries
   information maxerr/prevres don't replace.
5. **Product contexts — KILL** (assign blob, above). **Histogram
   shrinkage toward parent — KILL** (worse at 16/64/256 on every
   item tested). **Cluster restarts + token-mean init — KEEP**
   (factored path only; seed lever noted for base G).
6. **Archive-sweep integration — KILL/gated out** (mirror +730,
   +29% CPU). Fast-config G is where gctx pays.

## Compat / robustness

- Base files decode in candidate (mirror/alpha-photo fast, hash PASS).
  gctx files do **not** decode in base decoder (hash mismatch, no
  crash) — ship decoder with encoder, same as Mode J/flat candidates.
- Truncation (half, 20 B) rejected rc=1; mid-file bit flip decodes
  to wrong pixels, no crash. Full fuzz of new paths is integrator
  scope (work-harden pattern); ans_parse now bounds-checks
  nhist/Kc/nctx/cache-bits/hist alphas/assign length, tree node
  indices/props validated, ctx/hist indices checked in decode_g.
- Old files: rs bits 3–5 were zero in base files (hyb_split ≤ 7
  assumed; a hypothetical HP_SPLIT>7 file would misread as gctx).
- Banded encode (HP_BANDS=2, threads) carries gctx through BandJob,
  PASS. Candidate restores g_gctx/fold/K/banded globals after trial.

## Integrator notes / open

- Default behavior change: fast/archive(>0.5 MP) +1 gated G trial
  encode; edit unchanged. `HP_CAND=vs,pal,flat,cjxl,recomp` restores
  base candidate set exactly.
- Next levers if pursued: hash-seed cluster restarts for base G
  (measured −158 mirror at seed1, needs its own tournament);
  signed prev-residual bucket; maxerr 2-bucket coarsening for
  cathedral (P=8 instead of 16); scout from alpha variance instead
  of const-alpha binary. Standalone Mode J tuning remains diminishing
  returns per work-cjxl2.
