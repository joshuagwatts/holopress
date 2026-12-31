# HoloPress encode speed — profile, fixes, tiers (2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Work dir only; originals untouched.
Code: `hp6-speed.c` (generated from `hp6-orig.c` = copy of holopress6.c by
`patch_speed.py`, every change env-gated for A/B), `hp6-prof.c`
(`patch_prof.py`, manual timers), `bench.py`/`exp1.py`/`exp2.py`.
Build: `gcc -O3 -march=native -o hp6-speed hp6-speed.c -lm -l:libzstd.so.1 -lpthread`.
Fast-tier env as specified: HP_GONLY=1 HP_TILEPRED=1 HP_ITER=2 HP_NOSWEEP=1
HP_FAST=1. Every encode below decode-verified SHA-256 exact RGBA (PASS)
unless noted. Items: cathedral 480x270 (nye coffer preview), alpha1-crop
960x540 (center crop of real-frames/alpha-1), flat2 = flat-logo-alpha-2
1066x1066 full, flat1-crop 1024x1024 (center crop of the 24MP logo),
photo-crop 1024x1024 (center crop of photo-phone-1 4000x2252).

**Timing honesty:** VM is 4 cores shared with other agents; load swung
1→19 during this work. Absolute wall times are contended and labeled as
such. Primary metric is **enc_cpu** = child user+sys CPU seconds
(getrusage), which is contention-robust; wall shown where it matters
(thread scaling, best-of-2). Ratios are the deliverable.

## 1. Hotspots (manual timers, hp6-prof, contended wall; shares are the point)

The "fast tier" trial-encodes **eight modes** every time: D-orig,
D+-alpha, D+-footage, A (greedy LZ+arith), B (residuals+zstd19),
C (arith), E (rANS token, 9-point K sweep), F (rANS plane, 9-point K
sweep), G (DP parse, iter2), P (palette). HP_GONLY/HP_FAST only prune
inside G. Winner on measured items: G on cathedral, D+-alpha on
alpha/flat/photo. B/C/E/F/A/D-orig/D-footage never won a measured item
(E was 2nd on cathedral, +8.0%; everything else lost by >20% somewhere).

Mode share of encode wall (prof timers):

| item | D x3 | A | B zstd19 | C | E sweep | F sweep | G | P | winner |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| cathedral 0.13MP | 21% | 2% | 9% | 1% | 9% | 21% | 37% | – | G 78,580 |
| alpha1-crop 0.52MP | 16% | 1% | 38% | 2% | 4% | 7% | 32% | – | D-a 141,344 |
| flat2 1.14MP | 18% | 0% | 7% | 1% | 1% | 7% | 65% | 1% | D-a 18,097 |
| flat1-crop 1.05MP | 31% | 0% | 9% | 0% | 0% | 6% | 53% | – | D-a 15,460 |
| photo-crop 1.05MP | 12% | 2% | 9% | 1% | 2% | 7% | 68% | – | D-a 133,296 |

Inside G (share of G): **match-candidate prep 56–72%** (hash chain 32
deep, `getenv("HP_CHAIN")` evaluated *per chain step*, full match_len
scans up to 8192), DP parse 13–33% (symmetry types evaluated at all 64
lengths ×2, match lengths 2..48 ×3 candidates, hyb_cost/clz per
length, per-pixel `%w`/`/w`), tilepred scoring + residual refill
~9–11% (14 predictors × 4ch on stride-4 samples + full refill),
costs+build the rest. Cache/MTF prep is small on flat/alpha (early
hits) but the MTF is a 128-entry linear scan + memmove per pixel —
photo cachemtf was still only ~0.4% of G; not the bottleneck here.

Inside D (share of D x3): tile-mode scoring 24–52% (8 modes rescanning
each 16x16 tile, double logtab), arithmetic encode 27–33%, init
10–25% — D+-alpha's prob table is 746,496 contexts × 4ch × 24 × 2B =
**143MB**, scalar-filled with 2048 and planes/errmaps calloc'd, per
trial. (The "221k contexts/244MB" guess: actual worst is D-alpha
746k ctx/143MB; G's res_cnt is only 11,664 ctx × 36 × 4B = 1.7MB.)

E/F sweeps: 9 K values × (cluster_contexts 10 iters + rANS encode +
zstd19 header blob). Cathedral cluster total 1.63s of 11.5s wall,
rANS-enc 0.96s, blob-zstd19 0.51s across all ANS builds.
B is pure zstd19 on the residual stream — 38% of alpha1-crop encode
for a mode that lost by 54%.

Decode hotspots: D decode pays the same 143MB prob init; G/E/F decode
paid `getenv` per rANS symbol and per hybrid token, plus binary search
over histogram cum per symbol.

### Memory (why 24MP OOMs — it's the whole tournament, not one mode)
Touched bytes/pixel, original: G prep ~117 (planes 8, m 16, ctx 16,
gb 1, cidx 4, mtf 4, cand 24, lit 4, m_sym 32, sym_prefix 8) + DP
56 (dp+choice 7×(4+4)) + g_build syms/extras allocated 8n×(12+8);
F syms/extras 4n×20=80; E up to 5n×20; A events 48B/px allocated
n+1; B rstream+zout ~16; D state 16 + probs. At 24.17MP: G alone
peaks ≈4.2GB touched, F ≈1.9GB, A events 1.16GB — sequential modes,
but each individually can OOM an 8GB VM under parallel load. The
24MP log confirms D finished (110,292) and it died later in the
tournament.

## 2. Fixes in hp6-speed.c (env-gated; size delta measured per item)

### Exact (byte-identical output, verified cathedral cmp + same sizes all items)
`HP_SPEED=1 HP_MTFFAST=1`:
- getenv hoists: HP_CHAIN (was per chain step), HP_TRACE in g_build,
  HP_TRACE_SYM/HP_TRACE in rANS/hybrid decode.
- G prep/parse: x/y tracking instead of per-pixel `%w`/`/w`; DP
  length-cost tables (hyb_cost precomputed for L=1..8192); hyb token
  table in g_costs; tilepred score table.
- DP ring buffer: dp reaches ≤8192 ahead, so 16384×7 floats instead
  of (n+1)×7 (−28B/px). Choice array remains 28B/px.
- Narrow types: m/m_sym/m_copy int16, ctx uint16, cidx/mtf int16,
  cand_len uint16, ASym 12→8B; g_build alloc 6n/5n syms/extras
  (was 8n/8n); m_copy/copy_prefix only allocated when HP_COPY on
  (was 80B/px virtual); planes freed before DP when copy/tree off.
  G prep touched 117→~75B/px, prep+DP 173→~103B/px.
- MTF hash+ring (HP_MTFFAST): O(1) miss instead of 128-scan+512B
  memmove; mtf[] values identical (byte-identical output proves it).
- D: lazy prob table (calloc, init context's 24 probs on first touch)
  + malloc instead of calloc for planes/errmaps (all reads are of
  already-written samples; byte-identical + hash PASS). Single-pass
  tile scoring (neighbors once, 8 predictors inline; same scores).
  Note: an early version had predictor 7 as (2a+b)/3 instead of
  (a+2b)/3 — caught by size drift, fixed, byte-identical re-verified.
- Decode: rANS slot table (4096-entry sym lookup per hist) + D lazy.
- Mode gates `HP_MODES` (letters d a f A B C E F G P) + events array
  only allocated when E runs. This is the tier mechanism.
- Banded G: HP_BANDROWS (auto band count by rows) + HP_THREADS
  parallel bands over the existing banded format (thread-local
  globals; decoder unchanged).

Exact-tier CPU (enc_cpu s, contended wall in exp logs):
cathedral 1.77→1.03, alpha1-crop 4.83→3.53, flat2 5.90→3.51,
photo-crop 7.73→4.04. **1.4–1.9x, zero size delta.** G alone:
cathedral 0.60→0.25, photo 4.49→1.77, flat2 4.17→1.56 (2.4–2.7x).
Decode CPU: cathedral 0.074→0.046, alpha 0.27→0.12, flat2
0.236→0.192, photo 0.261→0.217.

### Prunes (size delta honest, per item)
- `HP_MATCHCAP` (cap match_len): 256 → flat2 G +4.3% (long matches
  matter), photo +0.09%, cathedral −14B. 1024 → flat2 −11B, photo
  +5B, cathedral −14B, CPU ≈ cap256 on photo/cathedral, +17% on
  flat2 vs cap256. **Use 1024.** Cap64 is bad (+2.2% photo, +27.8%
  flat2 G).
- `HP_CHAIN=8` (was 32 fast): CPU −22–25% of G-prune; size cathedral
  +114B (+0.15%), photo −30B, flat2 −33B (vs cap256 prune baseline).
  Chain4: photo CPU −33%, cathedral +218B.
- `HP_SYMPRUNE=1 HP_MATCHSTEP=1` (stepped DP lengths, sym scout
  skip): included in prune numbers; combined prune (cap256+sym+step)
  vs exact G: cathedral −14B/−14% CPU, photo +132B/−6%, flat2
  +1,021B/−12% (mostly cap256, see above).
- `HP_KSINGLE=8` for E/F sweeps + `HP_BLEVEL=3` + `HP_BLOBLEVEL=3` +
  `HP_CLUSTER_ITER=4`: full-tournament prune CPU cathedral 0.54,
  alpha 1.33, flat2 2.08, photo 2.97 (2.6–3.6x vs base); sizes:
  cathedral +282B (+0.36%, E/F/B losers changed, G −14B), others
  **identical winning size**. B at level3: cathedral B 148,079→
  159,771 (still loses by 2x).
- Tilepred off (`HP_TILEPRED` unset): photo G **−1,990B and −20%
  CPU**, flat2 G −56B/−31% CPU, cathedral G +299B (+0.38%)/−19% CPU.
  Tilepred only earns its keep on shader/cathedral content.
- `HP_DSTRIDE=2` (tile scoring subsample): D CPU −10–21%, size
  +1.3–3.8%. Stride4: +3.9–20.8% size. Not worth it except edit tier.
- G iter1: size +5.2% cathedral, +10.5% photo, +6.4% flat2 for
  −19–28% G CPU. Bad trade; iter2 stays.

## 3. Parallel bands + size cost (G only, prune cfg, best-of-2 wall contended)
Slice independence size cost grows as bands shrink: photo-crop
(1024 rows) bands2 +0.94%, bands4 +2.24%, bands8 +5.11%; flat2
bands2 +1.21%, bands4 +2.03%, bands8 +6.55%; cathedral (270 rows)
bands2 +1.88%, bands4 +7.96%, bands8 +19.1%. **Band height must stay
>=256-512 rows** (HP_BANDROWS=512); banding small images is a size
bug, not a speed feature. CPU total is ~flat vs band count
(photo 1.47-1.58s). Thread wall scaling at bands8 (contended,
best-of-2): photo-crop t1 9.98 / t2 6.10 / t4 4.39s; flat2 t1 11.90 /
t2 5.10 / t4 3.10s. Format is the existing banded-G format; decoder
unchanged; banded decode CPU similar to unbanded. Tournament-level
parallelism (modes in threads) not implemented: peak memory would
sum across modes, and mode gating already removes most of that work.

## 4. 24MP flat-logo-alpha-1 (4134x5847) — encodes, no OOM
- edit (aP exact): **110,301 B PASS, enc_cpu 4.10s, RSS 463MB,
  dec_cpu 2.99s** (wall 28.9/12.6s contended). Palette returns NULL
  (>256 colors).
- fast (aGP, cap1024/chain8/sym/step, BANDROWS=512, THREADS=4):
  **99,305 B PASS (banded G wins over D-a 110,292), enc_cpu 35.4s,
  RSS 1,108MB, dec_cpu 0.46s** (wall 57.4/2.1s contended).
- Still 1.72x cjxl e9 exact (57,633) on this item — speed/memory gap
  closed, size gap on huge flat alpha remains (palette-4096/delta
  palette territory, per research batch 2). Original: 900s timeout /
  OOM under parallel load.
- Photo-full (4000x2252, the 610s item): edit-aP **1,521,633 B PASS
  (byte-size identical to reported fast-tier winner), enc_cpu 2.39s,
  RSS 192MB, dec_cpu 1.54s**; fast banded same size, enc_cpu 14.5s
  (banded G 1,823,020 loses to D-a). The winner was D+-alpha all
  along; ~95% of the original encode was modes that lost.

## 5. Speed tiers (measured)
Definitions (all HP_SPEED=1 HP_MTFFAST=1 + fast env):
- **archive**: all modes, exact opts. Size = original tournament
  exactly (never-worse contract intact), CPU 1.4-1.9x less than orig.
  (fm4 archive routing sits above this; unchanged.)
- **fast**: HP_MODES=aGP HP_MATCHCAP=1024 HP_CHAIN=8 HP_SYMPRUNE=1
  HP_MATCHSTEP=1 (+HP_BANDROWS=512 HP_THREADS=4 when h>512... note
  banding cost above; for h<=1024 use unbanded G). Drops B/C/E/F/A/
  D-orig/D-footage. Risk: grain/footage where D-footage wins, and
  gradient/flat where B wins — neither in measured set; route opaque
  grain to afGP, keep archive for never-worse.
- **edit**: HP_MODES=aP exact. Plus strip scout (below) to avoid the
  cathedral-class blowup.

| item | archive B / cpu / dec | fast B / cpu / dec | edit-aP B / cpu / dec |
|---|---|---|---|
| cathedral 480x270 | 78,589 / 0.90 / 0.041 | 78,689 (+0.13%) / 0.24 / 0.043 | 142,735 (+81.6%) / 0.077 / 0.086 |
| alpha1-crop 960x540 | 141,353 / 3.37 / 0.116 | 141,353 (0) / 0.77 / 0.125 | 141,353 (0) / 0.18 / 0.118 |
| flat2 1066x1066 | 18,106 / 3.32 / 0.126 | 18,106 (0) / 1.49 / 0.137 | 18,106 (0) / 0.32 / 0.123 |
| photo-crop 1024x1024 | 133,305 / 4.30 / 0.178 | 133,305 (0) / 1.55 / 0.206 | 133,305 (0) / 0.25 / 0.178 |
| alpha1-full 1920x1080 | 242,074 / 13.43 / 0.388 | 242,074 (0) / 3.29 / 0.338 | 242,074 (0) / 0.49 / 0.376 |
| flat1-crop 1024x1024 | 15,469 / 3.38 / 0.135 | 15,469 (0) / 1.45 / 0.148 | 15,469 (0) / 0.18 / 0.120 |

vs original fast-tier CPU (exp1 base): fast = 7.4x/6.3x/4.0x/5.0x
less CPU, size delta 0 except cathedral +100B. edit = 23x/26x/18x/
32x less CPU, size delta 0 except cathedral +81.6%.
fast-notile variant: same winning sizes on alpha/flat/photo, CPU
-4..-13% vs fast; cathedral winner becomes G-notile 78,978
(+0.50% vs archive). Recommend notile when scout says
photo/flat/alpha, tilepred for shader.

Strip scout (3x48-row strips concatenated, a vs G-fast): ranking
correct on all 4 items (cathedral G 36,328 vs a 63,600; alpha a
57,586 vs G 65,767; flat2 a 4,329 vs G 4,469; photo a 18,368 vs G
19,592). Scout CPU 0.16-0.26s at 144 rows — too much vs edit encode
itself; a single 32-row strip (~1/4.5 the pixels) is the proposed
edit scout (overhead estimate ~0.04-0.06s CPU, labeled estimate;
ranking at 32 rows unmeasured). Edit-with-scout cathedral would pick
G: ~78,689B at ~0.3s CPU estimated vs edit-aP 142,735B/0.077s.

## 6. What remains / recommendations
1. Merge exact opts unconditionally (byte-identical, format
   unchanged, decoder compatible both ways: old decoder reads new
   files because output bytes are identical for archive; pruned/banded
   outputs use existing mode/band formats).
2. Default fast tier = aGP prune cfg; scout alpha/grain for D-footage
   inclusion (afGP) and B for gradient-class; archive stays the
   never-worse tournament (+fm4 routing above it).
3. Memory bounds: mode gating + narrow types + DP ring + lazy D probs
   + BANDROWS=512 cap G at ~103B/px x band pixels (~220MB at
   4134x512) per thread; 24MP measured RSS 463MB edit / 1.1GB fast
   (4 threads). E/F/A/B at large n remain memory hazards — gate them
   off above ~4MP in any tier that includes them, or pack ASym/Extra
   to 32-bit (designed, not implemented).
4. Next speed levers not done: tournament mode-parallelism,
   interleaved rANS lanes (format change), D channel-parallel streams
   (format change), cluster early-exit, G choice-array packing
   (28B/px -> ~9B/px top-2), palette-4096 for the 24MP size gap.
