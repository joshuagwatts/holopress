# HoloPress flatdp — cost-aware DP token choice for flat2 (work-flatdp, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Codec only; no install, no
site push, REPORT.md/mainline/other dirs untouched. Base =
`work-merge3/holopress6.c` (copied `base.c`, md5 a92de0ce…; binary
`hp6merge3-ref`). Candidate = base + `patch_flatdp.py` (asserts every
hunk, atomic write, byte-identical regeneration verified md5
02d813e6…; splices `flat2.inc.c` = `flat2.inc.c.orig` + `dp_block.c`
into base, plus 3 tournament-gate hunks). Ideas only, clean-room
integer; no libjxl/fm4/AGPL/GPL code. Every size is a real run,
SHA-256 exact RGBA PASS incl. hidden RGB under alpha=0, decode under
hostile `HP_*` env, and every bench row also decoded with the merge3
binary (`pass_ref`): 56/56 flat2-iso rows + 15/15 tournament rows.
Times are wall under 4-way parallel on a heavily contended VM (load
>13, other lanes) — upper bounds; sizes deterministic (±1 B
iso-vs-tournament context effect, measured).
Build: `gcc -O3 -march=native -o hp6flatdp holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `HP_MERGE3=1` + tier as merge3; DP vars replace their base vars
in flat2's sets. `HP_FLATDP_OFF=1` restores merge3 flat2 sets exactly
(size-verified). Isolation `HP_FLAT2_ONLY=<var> --only-flat2`.

## Verdict: KEEP — greedy priority was leaving 2–8% on flat2 items

Flat2-isolation, flat14 (work-flat2 corpus), DP sets vs merge3 flat2
sets, same tier, 56/56 PASS + ref-decode PASS:

| tier | flatdp | merge3 flat2 | diff | W/T/L | cjxl e9 (corpus) |
|---|---:|---:|---:|---|---:|
| archive iso | **1,508,627** | 1,550,007 | **−41,380 (−2.67%)** | 12/2/0 | 1,472,837 |
| fast iso | **1,530,376** | 1,560,186 | **−29,810 (−1.91%)** | 12/2/0 | 1,472,837 |

(Iso totals include flat-art-1, where flat2 loses the tournament to
J/fm4 either way; excl. art-1 archive 1,049,731 vs cjxl 1,123,379,
−6.6%.) Tournament subset measured (archive+fast+edit ×
flat-shapes/screenshot-1/flat-art-13/flat-logo-10, fast ×
art-1/alpha-4/ui-12; 15/15 PASS), vs merge3 known sizes:

| item | merge3 arch | flatdp arch | merge3 fast | flatdp fast | cjxl |
|---|---:|---:|---:|---:|---:|
| flat-shapes | 324 | **324** | 325 | **325** | 401 |
| screenshot-1 | 291,999 | **281,070** | 291,999 | **284,395** | 292,922 |
| flat-art-13 | 43,482 (J) | **43,482** (J) | 44,131 (casc) | **44,131** (casc) | 41,692 |
| flat-logo-10 | 77,788 | **71,628** | 78,050 | **72,508** | 77,504 |
| flat-art-1 | — | — | 363,229 | **363,229** | 349,458 |
| flat-logo-alpha-4 | — | — | 415,897 | **414,517** | 407,534 |
| flat-ui-12 | — | — | 112,524 | **112,524** | 150,674 |

Screenshot archive now beats cjxl by 4.0% (was −0.3%); flat-logo-10
archive beats cjxl by 7.6% (was +0.4% behind — that named gap is
closed). Edit spot: shapes 329, screenshot 294,028 (pal wins),
art-13 44,922, logo-10 73,682, all PASS.
Projected flat14 tournament totals (min(merge3 tournament, DP iso)
per item; measured subset matches projection within 1 B): archive
1,399,655 → **1,381,055 (−1.33%)**, fast 1,414,111 → **1,398,395
(−1.11%)**; vs cjxl corpus total −6.2% / −5.1%. Projection, not a
full tournament re-bench (archive tournament wall is hours under
current contention; subset + construction below is the evidence).

## What was built

DP vars 111–120 map to base vars (111=74, 112=101 NN, 113=100
palblob, 114=103 grad, 115=43, 116=20, 117=44 pal16384,
118=103+VM, 119=20+LZ, 120=74+delta). Default sets: archive
{20,43,44,111,112,113,114}, fast {20,43,111,112,114}, edit
{43,111,114}, >8MP {20,43} unchanged (no DP at 24MP: memory/time,
neighbor-dominated). **No format change**: the stream is stored
under the base var id — every DP token (neighbor 0–5, idxres 6,
literal 7, run 8, vm 9, MTF 10, LZ 11, delta 12) is already legal in
the base var's decoder with the same ctx formula, so merge3 decodes
DP files (verified every row + compat.py both directions).

Why DP state is tiny: neighbor idx, eq6, alpha-class and the
per-pixel MTF list are functions of the image alone (MTF updates once
per token with its first pixel; adv=1 tokens and run tokens — covered
pixels share the first idx — keep the per-pixel MTF simulation exact).
Only prev-token class is choice-dependent: forward DP over
position × prev-class (4 for prevtok-ctx vars, 2 prev0, 1 no-prev),
options = every legal token at i (all neighbor hits, MTF rank<64,
idxres, literal for non-palette, gated run; VM/LZ only in 118/119
with MTF offer off, since adv>1 with differing covered idx breaks
MTF determinism), priced by estimated rANS symbol cost + hybrid
extra bits. Pass 1 is the base var's greedy stream; costs from its
counts, alternating per iteration (`HP_FLATDP_COSTSEQ`, archive
`0101`, fast `01`, edit `0`): mode 0 = per-ctx empirical with
family-prior shrinkage M=16; mode 1 = true clustered rANS costs
(`AnsCosts` from `ans_build_c` at the winning K); mode 2 = mean.
Each DP stream is recount → new costs → DP again; every DP blob and
the greedy blob are `ans_build`'d for real (DP final-iter K sweep
{16,32,64} for n≥500k, mid-iter {32,64}) and the min kept — a DP var
is never worse than its base var by construction.

Never-worse vs merge3 tournament needed one fix: gates/hints that
read the flat2 candidate length (gctx limit, VS2 fused hint, cascade
flat2-winner skip) must see the **greedy** flat2 length, not the DP
length — a smaller DP flat2 could otherwise skip a cascade/VS2/gctx
trial that would have won in merge3. `g_flat2_gate_len` = min greedy
blob over the pool (= merge3 flat2 length exactly: same greedy pool,
same greedy K sweep); `flat2_gate_adjust` makes gates permissive
(extra trials only). Measured never-worse on every row above.

## Ablations (iso, archive, seq01 unless noted; all PASS)

- **Cost mode**: ctx-only (0) wins screenshot (295,192 vs cluster
  296,011, blend 296,680 on var111); cluster-only (1) wins logo-10
  (72,192 vs ctx 73,154) and art-13. Alternating `01` beats both
  single modes on the subset; `0101` archive gains another ~0.5%
  (screenshot var112 284,395→281,069, logo-10 72,509→71,629 via
  var113); `010101` still gains (280,288 / 71,639 var112) — archive
  iteration count is a CPU/size knob left at 4.
- **Shrinkage M** (ctx mode): M=1/4/16/64 all within ~0.4% on subset;
  M=16 kept.
- **Run token, DP-priced + start-gated: KEEP small.** Ungated run
  edges cost ~5× DP time for 136 B on logo-10; gated (near run
  start, geometric lengths) keeps screenshot −1,256 B vs run-off,
  mixed ±50 B elsewhere. Run tokens chosen: ~10–140/item.
- **MTF rank<64 offer: KEEP** (vs <32: logo-10 −131 B, screenshot
  tie). Literal-for-palette-px: chosen 0–1×/item, gated off
  (non-palette literal is load-bearing on art-1/ui-12).
- **VM (118): KILL.** 0 vm tokens chosen on screenshot/logo-10 —
  eq6 ctx prices copy-up cheaper than vm length coding, DP confirms
  the greedy kill. **LZ (119): KILL as default.** LZ tokens do get
  chosen (2,833 screenshot) and var119 beats its base20 greedy
  (291,704 vs 298,978 screenshot; shapes 324) but loses to DP112
  everywhere and LZ prep is the slowest path measured. **Delta
  (120): KILL.** 0–8 delta tokens/item, sizes ≥ var111 — even with
  the table bug below fixed, neighbor/MTF/idxres already capture it.
- **Prev-class state approximation (S=2/1): KILL.** Much worse
  (logo-10 76,379/76,611 vs 72,509) — prevtok ctx pricing is
  load-bearing. (First S<4 attempt also broke exactness by emitting
  rep-state ctx; emit now recomputes true ctx from the actual prev
  token, hash PASS, size still kills it.)
- **K=64 in DP final sweep: KEEP gated n≥500k** (screenshot/logo-10
  win, shapes/art-13 blob overhead loses — hence the gate; greedy
  sweep unchanged for gate-length exactness).

## Bugs found in base (fixed here, default-set neutral)

1. flat2 learned-delta table was never copied into `deltas[][]` —
   delta vars transmitted uninitialized bytes (hash-exact only
   because the decoder used the same transmitted table; didx matched
   garbage). Fixed; delta still kills on size (above).
2. `allvars` has 91 entries but `nv=79` — vars 109/110 unreachable
   via `HP_FLAT2_ALL`/`HP_FLAT2_ONLY` in merge3. Fixed to 91.

## Compat / robustness / CPU

- merge3 file → flatdp decode PASS; DP file → merge3 decode PASS;
  `HP_FLATDP_OFF=1` iso size == merge3 iso size (shapes/logo-8).
  Truncation half/20B and mid bit-flip on DP files: rc1 reject, no
  crash (compat.py). ASAN+UBSAN (`-fno-sanitize-recover=all`):
  shapes var111/118/119/120 + logo-8 var112/114 encode+decode PASS.
  Full fuzz remains integrator scope (work-harden pattern).
- Encode CPU is the cost: flat2-iso wall sums (contended, 4-way)
  archive 831s vs ref 170s, fast 458s vs 118s — DP flat2 trial is
  ~4–5× greedy flat2. Archive tournament subset walls are dominated
  by contention + existing candidates; direction is the claim.
  Decode unchanged (same token loop, same format).
- Memory: DP arrays ~35 B/px × states at S=4 (dp/back/prep);
  alpha-4 (5.6MP) iso ran fine; >8MP DP off by set choice.

## Integrator notes / next levers

- Candidate only. Install/push still Joshua's go; site frozen.
- Remaining flat gaps vs cjxl: flat-art-13 (J/cascade-hosted,
  43,482 vs 41,692; DP flat2 iso 46,947 — prevclass/grad ctx inside
  Mode J is still the lever), alpha-4 (VS2 413,038 / DP flat2
  414,064 vs cjxl 407,534), art-1/ui-12 (other hosts win).
- Cheap next knobs: archive seq `010101` (+~0.3% on subset, +50%
  DP CPU), DP115/116 replacing greedy 43/20 in sets (shapes-class
  gain, more CPU), per-tile palette recomp in this ANS host,
  DP-priced tokens inside cascade/J hosts (same state argument
  applies where contexts are image-determined).

## Reproduce

```sh
cd ~/workspace/holopress/work-flatdp
python3 patch_flatdp.py
gcc -O3 -march=native -o hp6flatdp holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 bench.py "flat2iso@archive|flat2iso@fast|flat2isoref@archive|flat2isoref@fast" all 4 results.jsonl
python3 bench.py "flatdp-archive|flatdp-fast|flatdp-edit" "flat-shapes,screenshot-1,flat-art-13,flat-logo-10" 4 tourn.jsonl
python3 compat.py
```
Data: `results.jsonl`, `tourn.jsonl`, ablation jsonls
(`smoke/cost/seq/seq010/seq6/abl/s/v113/k/k2/speed*.jsonl`).
Corpus: `../work-flat2/corpus.py` (flat14).
