# HoloPress value sets deeper — Mode G literal host (work-vs2, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = `work-cjxl2/holopress6.c`
(copied to `base.c`). Candidate = base + `patch_vs2.py` (asserts every hunk,
re-runnable from pristine base) + `vs2.inc.c` (Mode VS2, hdr[3]=11).
Ideas only, clean-room. No mainline install, no site push; work only in
`work-vs2/`. Every size below is a real run, SHA-256 exact RGBA PASS
(incl. hidden RGB under alpha=0), decode under hostile `HP_VS2_*` env
(header params carry everything): 175/175 unique rows in `results.jsonl`.
Times are child user+sys CPU (`enc_cpu`) on a contended VM — upper bounds.
Build: `gcc -O3 -march=native -o hp6vs2 holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `HP_VS2=1` (or `HP_CAND=vs2`) enables tournament candidate;
`--only-vs2` isolation; `HP_VS2_CFG=o,key,set,tile,upd,adapt,iter,ksweep[;...]`.

## What was built

Mode VS2 hosts membership/escape value sets in the Mode G literal path —
the D-hosting cap from work-img3 (cathedral D-base 706k vs G 449k fast
total) is gone because the tokenization is G's: same prep (match/cache/
MTF candidates, 32×32 tile predictors), DP optimal parse, clustered rANS
for token/match/cache/sym/copy symbols and literal escape residuals.
Literal pixels code channels in a chosen order; per channel a binary
membership stream offers a decoder-derived MTF value set (zero transmitted
set, updates after every decoded pixel). Encoder picks per sample the
cheaper of {membership+index} vs {escape+ANS residual} by estimated bits
(ANS costs from previous DP iteration), so a hit is never forced — the
img3 always-on catastrophe mode cannot occur. DP literal cost is a
simulation of the same model, so parse choice sees VS prices.

Variants implemented and swept: channel orders (A,Y,Co,Cg / A,G,R-G,B-G /
G,R-G,B-G,A / G,R,B,A / R,G,B,A / A,R,G,B / G,B-G,R-G,A), set keys
(coarse32/16 prev-channel, exact prev, exact+coarse cascade, neighbor set
W/N/NW/NE/WW/NN, neighbor+MTF, coarse/exact first-channel key,
exact-first→coarse-first cascade, neighbor+exact-first, no-VS control),
set size 16/32/64/128, per-tile trial bitmap (32 or 64 px tiles; tile
kept only if simulated literal saving ≥0.5% of tile literal residual
cost; bitmap shipped and counted), literal-only vs all-pixel set update,
adapt shift, DP iterations, K-sweep. Integer decode; payload header
carries order/key/setmax/tile-shift/adapt/lengths + bitmap.

Default tournament set (env-gated, scout-gated): two configs
`3,9,64,2,0,3,iter,ksweep` (G,R,B,A) and `2,9,64,2,0,3,iter,ksweep`
(G,R-G,B-G,A); archive iter3+K-sweep, fast/edit iter2. Scout gate:
trial only if G size within 10% of current best, best in [n/16, 2n],
and (fast/edit) n≤1MP; `HP_VS2_NOGATE=1` overrides. Never-worse by
mode selection against the full existing tournament.

## Tournament vs base (never-worse, all PASS)

| item | base-fast | **cand-fast** | base-archive | **cand-archive** | public best (REPORT) |
|---|---:|---:|---:|---:|---|
| cathedral-nave-mirror | 69,672 | **65,321** (−6.3%) | 65,680 | **64,397** (−2.0%) | WebP 71,692; cjxl 91,341 |
| cathedral-nave-coffer | 77,420 | **73,160** (−5.5%) | 75,659 | **72,571** (−4.1%) | WebP 82,374; cjxl 113,588 |
| alpha-1 | 240,313 | 240,313 (gated) | — | — | archive fm4 225,852; cjxl 230,995 |
| alpha-2 | 223,280 | 223,280 (gated) | — | — | archive fm4 212,337; cjxl 215,648 |
| alpha-3 | 304,254 | 304,254 (gated) | — | — | archive fm4 286,915; cjxl 289,370 |
| alpha-4 | 249,194 | 249,194 (gated) | — | — | archive fm4 230,344; cjxl 238,396 |
| alpha-photo | 225,150 | **179,996** (−20.0%) | 213,392 | **177,581** (−16.8%) | cjxl 156,445 |
| photo-ish | 124,722 | 124,722 (VS2 trial lost) | — | — | QLIC 118,070; WebP 118,816 |
| screenshot-1 | 294,028 | 294,028 (gated >1MP) | — | — | archive 242,714; cjxl 292,922 |
| gradient | 511 | 511 (gated) | — | — | fm4 460 |
| flat-shapes | 423 | 423 (gated) | — | — | cjxl 401 |
| noise | 589,834 | 589,834 (gated) | — | — | WebP 589,904 |

Headline: **VS2 in G beats the archive sweep on cathedral at fast-tier
cost** (mirror cand-fast 65,321 < base-archive 65,680; coffer 73,160 <
75,659) and alpha-photo drops 225,150 → 179,996 fast (cjxl 156,445 still
ahead; gap +44% → +15% vs cjxl). Isolation best (iter4, not default):
mirror 64,318, coffer 72,534. Real alpha frames and screenshot: VS2
isolation loses (alpha-1 283,169 vs base 240,313; screenshot 297,447 vs
294,028) — G is the wrong host there (D+/palette win), scout gate skips
the trial, tournament keeps base. Photo-ish VS2 isolation 124,965 ≈
base 124,722, tournament keeps base.

enc_cpu (contended): cand-fast mirror 2.05s vs base 0.68s, coffer 1.94
vs 0.66, alpha-photo 4.47 vs 1.41, photo 3.09 vs 1.28 (losing trial),
gated items ≈ base (screenshot 5.94 vs 5.89, alpha-1 5.27 vs 4.65,
controls equal). cand-archive +2–4s over base-archive (mirror 27.0 vs
24.7, coffer 20.9 vs 19.4, alpha-photo 37.9 vs 33.5). Decode ~0.08s
cathedral, 0.21s alpha-photo. VS2-off (`plain-fast`) sizes identical to
base-fast on all 8 checked items.

## Sweep verdicts (mirror / coffer isolation, bytes)

Channel order at coarse32 key: A,Y,Co,Cg 70,293/78,969; A,G,R-G,B-G
70,393/79,119; **G,R-G,B-G,A 69,057/78,042; G,R,B,A 69,074/78,403;
R,G,B,A 69,020/78,872**; A,R,G,B 69,640/79,042; G,B-G,R-G,A
69,280/78,342. G-first orders win; A-first loses ~1.2k. No-VS control
(G,R-G,B-G,A order only) 68,810/78,143 — order alone already beats
G-fast (69,672/78,689), VS must beat that bar, not G.

Set key (the round's finding): **exact first-channel key is the lever.**
Coarse32 prev 69,057/78,042; coarse16 68,834/78,430; coarse-first
69,364/77,993; exact prev (G,R,B,A) 66,541/75,552; exact-first
(G,R,B,A) 66,066/74,711; exact-first (G,R-G,B-G,A) 66,580/74,869;
**cascade exact-first→coarse-first 65,554/74,327** at adapt4/iter2,
64,403/72,681–72,822 at adapt3/iter3/tile64. R|G and B|G value sets
keyed by exact G capture the color correlation coarse buckets smear.
Exact prev fails when prev is a diff (G,R-G,B-G,A exact-prev
70,367/79,305). Cascade exact-prev→coarse-prev 66,114/75,000 loses to
exact-first cascade. **KEEP exact-first cascade; KILL coarse-only and
exact-prev as defaults.**

Neighbor set: neighbor-only 68,827/78,209 ≈ no-VS control;
neighbor+coarse-MTF 68,876/78,409; neighbor+exact-first 68,602/—
(mirror, vs 65,554 cascade). **KILL neighbor set** — spatial neighbors
are already in the predictor/cache/MTF; index bits don't pay.

Per-tile trial: tile64 vs tile32 vs off at adapt3/iter3/K-sweep:
mirror 64,403 / 64,606 / 64,805; coffer 72,822 / 72,844 / 72,751.
Mixed ±0.3%, bitmap counted. **KEEP tile64 gate as guardrail** (it is
what makes always-on sets safe on mixed content), not a universal win.
Set size 64 keep (32 within ~10–30 B, 128 worse). Literal-only update
KILL (66,126/74,670 vs 65,554/74,327 at same cfg). Adapt shift 3 KEEP
(adapt5 catastrophic +1.1k/+2.3k, adapt2 worse). Iter3 archive /
iter2 fast KEEP (iter4 isolation −85/−247 B more, CPU); K-sweep small
keep archive-only.

## Compat / robustness

- VS2 off: byte-size identical to base on checked items; base files
  decode unchanged. VS2 files (hdr[3]=11) do **not** decode in base
  decoder (returns garbage rc0 — ship decoder with encoder).
- Truncation (half, 20 B), mid-stream bit-flip, bad order byte: all
  reject rc1, no crash (spot checks, not fuzz).
- Bug caught by bench: archive tier tile-predictor candidate 14 maps to
  adapter predictor 17 whose weights VS2 doesn't ship → alpha-photo
  cand-archive FAILed hash. Fixed by capping VS2 tile predictors at 14
  (`HP_TILEPRED_N=14` internal) + adapter off; re-measured PASS
  (177,581). Fast tier was unaffected (already 14).

## Integrator notes / open

- Env-gated only; default behavior unchanged. Enabling `HP_VS2=1` in
  fast/archive is measured never-worse on this bench; edit tier trials
  only ≤1MP under the same gate.
- Next levers, in order: (1) exact-G cascade sets in the D+/Mode-J host
  for real alpha frames, where G-host loses but alpha-photo shows the
  model itself is strong; (2) A|RGB coarse-combo key for alpha-last
  position; (3) iter4 archive config; (4) scout estimate from sampled
  exact-G hit rate instead of G-ratio gate (photo losing trial costs
  ~1.8s CPU); (5) cathedral remaining six + flat-art/logo corpus before
  any headline claim beyond mirror/coffer.

## Reproduce

```sh
cd ~/workspace/holopress/work-vs2
python3 patch_vs2.py   # base.c -> holopress6.c (asserts hunks)
gcc -O3 -march=native -o hp6base base.c -l:libzstd.so.1 -lm -lpthread
gcc -O3 -march=native -o hp6vs2 holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 run.py cathedral-nave-mirror,cathedral-nave-coffer,alpha-photo \
  "base-fast|cand-fast|base-archive|cand-archive"
python3 run.py alpha-1,alpha-2,alpha-3,alpha-4,photo-ish,screenshot-1,gradient,flat-shapes,noise \
  "base-fast|cand-fast"
# isolation: HP_FAST=1 HP_VS2_CFG=3,9,64,2,0,3,3,1 ./hp6vs2 e W H --only-vs2
```
Corpus: `../work-cjxl2/corpus/*.rgba` + `meta.json`. Data: `results.jsonl`.
