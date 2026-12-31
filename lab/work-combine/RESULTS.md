# HoloPress combine — VS2 value sets + Gctx contexts in ONE candidate (work-combine, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = `work-cjxl2/holopress6.c`
(copied to `base.c`, md5 b08b5d7d…). Candidate = base + `patch_gctx.py`
(work-gctx, verbatim hunks) + `patch_vs2.py` (work-vs2, anchors adapted,
cand_hdr8 reset added) + `patch_fused.py` (new: gctx contexts fused inside
VS2 residual coding, `vs2-orig.inc.c` → `vs2.inc.c`). All patch scripts
assert every hunk and write atomically (tmp + replace), re-runnable from
pristine copies. Ideas only, clean-room; no libjxl/fm4/AGPL/GPL code.
No mainline install, no site/REPORT edit; work only in `work-combine/`.
Every size below is a real run, SHA-256 exact RGBA PASS incl. hidden RGB
under alpha=0, decode under hostile `HP_GCTX=7/HP_GCTX_FOLD=1/HP_VS2_*`
env (header carries params): 102/102 unique rows in `results.jsonl`,
plus `rivals.jsonl`. Times are child user+sys CPU on a contended VM
(parallel lanes) — upper bounds.
Build: `gcc -O3 -march=native -o hp6comb holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `HP_COMBINE=1` = full candidate (gctx trial + VS2 plain + VS2 fused
trials in the existing never-worse tournament). `HP_VS2=1` alone = plain
VS2 defaults as work-vs2; `HP_VS2_GCTX=0/1/2/4` forces fused off/enum;
`HP_VS2_CFG=o,key,set,tile,upd,adapt,iter,ksweep,gctx[;...]` isolation.

## What was built

Two layers, both never-worse by trial selection:

1. **Union tournament**: work-gctx candidate (factored prevres/maxerr
   contexts in Mode G, alpha-aware g2/g4, gated) and work-vs2 candidate
   (exact-first cascade value sets in G literal path, hdr[3]=11, scout
   gated) in one binary. Reproduces both lanes exactly before fusion:
   mirror gctx-fast 69,342, vs2-fast **65,321**, plain (both off) =
   base-fast 69,672.
2. **Fused mode (new)**: VS2 escape/copy/sym residuals coded with factored
   gctx sub-histograms (`ans_build_c` P path, cluster restarts, K-sweep
   lists). Prop = **max_error** (bucket of max |predictor residual| over
   W/N/NW/NE, same channel, resmag ring in decoder) + optionally
   **prev-residual of the previous coded channel** (literal-order
   position p−1; plane-order ch−1 for copy/sym). Plane-order prevres is
   NOT decoder-computable in VS2 literal order (G coded first, its
   plane-order predecessor R not yet decoded) — coded-order prevres is
   the fix. Enum in cfg field 9 / VS2 payload byte 7 (was 0), cross-checked
   against the ANS blob enum; DP literal cost and membership-vs-escape
   choice are prop-aware via previous-iteration AnsCosts. Default fused
   trials = maxerr-only copies of both plain configs (measured below),
   appended alongside plain, min wins.

## Tournament vs base (never-worse, all PASS)

Fast tier:

| item | base-fast | gctx-fast | vs2-fast | **comb-fast** | cjxl e9 / WebP (fresh) |
|---|---:|---:|---:|---:|---|
| cathedral-mirror | 69,672 | 69,342 | 65,321 | **65,321** | 91,341 / 71,692 |
| cathedral-coffer | 77,420 | 77,420 | 73,160 | **73,160** | 113,588 / 82,374 |
| cathedral-mandala | 88,231 | 87,900 | 81,780 | **81,780** | – |
| cathedral-crypt | 73,284 | 72,880 | 68,092 | **68,052** | – |
| cathedral-curved | 65,982 | 65,982 | 64,353 | **64,332** | – |
| cathedral-helix | 67,296 | 66,933 | 64,808 | **64,808** | – |
| **cathedral6 total** | 441,885 | 440,457 | 417,514 | **417,453** | fm4 archive 384,803 (REPORT) |
| alpha-photo | 225,150 | 225,027 | 179,996 | **174,128** (−22.7% vs base) | 156,445 / 208,766 |
| alpha-cathedral | 116,156 | – | 99,082 | **94,627** (−18.5%) | 122,069 / 106,302 |
| alpha-1..4 total | 1,017,041 | gated | gated | 1,017,041 (gated) | archive fm4 955,448 (REPORT) |
| photo-ish | 124,722 | 124,722 | 124,722 | 124,722 | 119,596 / 118,888 |
| screenshot-1 | 294,028 | – | gated | 294,028 | archive fm4 242,714 (REPORT) |
| flat-art-1 | 363,229 | – | gated | 363,229 | archive J 359,522 (work-cjxl2) |
| gradient / flat-shapes / noise | 511 / 423 / 589,834 | – | =base | =base | 14,313/1,036 · 401/494 · – |

Archive tier: mirror base 65,680 → vs2 64,397 → **comb 64,135**;
alpha-photo base 213,392 → vs2 177,581 → **comb 171,393** (cjxl gap
+16.8% base-archive → +9.6% comb-archive; fast gap +44% → +11.3%).
Edit tier: comb = base exactly (mirror 70,642, alpha-photo 256,256) —
edit runs no G, so the VS2 scout gate (ansG within 10% of best) never
opens; same in work-vs2, not a combine regression.

Headline: **the two lanes stack where their hosts differ, and fusion adds
a third win on varying-alpha structured content** (alpha-photo −5,868
fast / −6,188 archive vs VS2 alone; alpha-cathedral −4,455 fast).
Cathedral fast total 417,453 already beats base-archive total 428,429
(REPORT) at fast-tier cost. Real alpha frames/screenshot/flat/photo:
gates keep base, never worse, CPU ≈ base on alpha-1..4.

## Fusion isolation (VS2 only, `--only-vs2`, o3 cfg, bytes, all PASS)

| item | plain g0 | g1 maxerr | g2 prevres | g4 both |
|---|---:|---:|---:|---:|
| mirror (fast cfg) | 65,407 | 65,439 | 65,495 | 65,894 |
| coffer (fast cfg) | 73,364 | 73,431 | 73,470 | 73,809 |
| mirror (archive cfg iter3+K) | 64,403 | **64,320** | – | – |
| alpha-photo (fast) | 179,991 | **174,139** | 180,230 | 175,326 |
| alpha-photo (archive cfg) | 178,121 | **172,442** | – | – |
| alpha-cathedral | 98,726 | **94,424** | – | 95,646 |
| alpha-1 | 298,766 | – | – | 289,897 (still ≫ tournament 240,313) |
| photo-ish | 129,269 | 129,445 | – | 129,468 |
| flat-art-1 | 408,876 | 387,580 | – | **385,135** (still ≫ tournament 363,229) |

Verdicts:
- **maxerr inside VS2 — KEEP, default fused enum.** Wins big where alpha
  varies / structure is strong (−3.3% alpha-photo, −4.4% alpha-cathedral,
  −5.2% flat-art isolation), near-neutral on cathedral fast (+32/+67,
  dilution), wins mirror at archive config (−83). This is the gctx
  property that VS2's own contexts don't already carry.
- **prevres inside VS2 — KILL as default.** Loses alone everywhere tested
  (mirror +88, alpha-photo +239) and dilutes maxerr in g4 except
  flat-art. Reason: VS2 literal bucket already keys on first-channel
  (exact G) residual and the set key is exact-G — prev-channel residual
  is redundant information here, unlike in plain G where g2 was the
  cathedral winner. Cross-learning: property value is host-relative.
- **Union without fusion would have left alpha-photo at 179,996** —
  fusion is worth −3.3% there; union alone only adds gctx's small
  cathedral wins, which VS2 already covers (comb-fast cathedral =
  vs2-fast except crypt −40 / curved −21 from fused trials).

## CPU cost (honest)

comb-fast enc_cpu: cathedral ~3.3–3.9 vs vs2 ~1.8–2.1 vs base ~0.7;
alpha-photo 7.64 vs 4.39 vs 1.40; photo-ish 5.16 vs base 1.27 (losing
VS2+fused trials — scout gate passes, trials lose); screenshot 8.79 vs
5.67 (losing gctx trial, pre-existing work-gctx behavior). Archive comb
+2.6 CPU mirror / +5.7 alpha-photo over vs2-archive. Decode ≈ VS2
(0.08 cathedral, 0.23–0.25 alpha-photo; resmag ring only when fused
file). Next lever if CPU matters: scout fused trials from sampled
maxerr-bucket entropy / alpha variance instead of always doubling VS2
trials; cathedral const-alpha fast is where fused trials mostly lose.

## Compat / robustness

- Plain (gctx+VS2 off) sizes = base on checked items; base files decode
  in comb (hash PASS); plain VS2 files from comb (byte7=0) decode in
  work-vs2 binary (PASS) — fusion is additive, old VS2 stream unchanged.
- Fused files do **not** decode in base/gctx binaries (garbage rc0, same
  class as gctx/VS2 files before) and are rejected rc1 by work-vs2
  binary. Ship decoder with encoder.
- Truncation (half, 20 B), mid-stream bit-flip, bad payload byte7
  (enum mismatch vs blob), bad order byte: all reject rc1, no crash
  (spot checks, not fuzz). Decoder bounds-checks ctxe/assign×P+combo.
- Latent bug noted, fixed for VS2 win only: gctx patch's cand_hdr8 is
  not reset when recomp/cjxl wins after flat; hdr[3] branch returns
  first so it appears harmless, integrator should reset on every win.

## Integrator notes / open

- Enabling `HP_COMBINE=1` in fast/archive is measured never-worse on
  this bench (102/102 PASS); default behavior without it = work-gctx
  candidate only. Edit tier unchanged (gate never opens).
- Next levers, in order: (1) exact-G cascade + maxerr-fused sets in the
  D+/Mode-J host for real alpha frames (alpha-1 fused isolation
  289,897 shows the model gains −3% even in the wrong host; tournament
  240,313 is D+/palette territory); (2) fused-trial scout for CPU;
  (3) g4 fused trial only for flat-art-class content (alpha variance +
  uniq gate) if archive CPU allows; (4) cathedral remaining gap to fm4
  (417,453 fast / mirror 64,135 archive vs fm4 384,803 total) is still
  bit-mixer territory per work-mid, not contexts.

## Reproduce

```sh
cd ~/workspace/holopress/work-combine
python3 patch_gctx.py    # base.c -> holopress6.c
python3 patch_vs2.py     # + VS2 candidate
python3 patch_fused.py   # vs2-orig.inc.c -> vs2.inc.c (fused contexts)
gcc -O3 -march=native -o hp6base base.c -l:libzstd.so.1 -lm -lpthread
gcc -O3 -march=native -o hp6comb holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 run.py cathedral-nave-mirror,alpha-photo "base-fast|gctx-fast|vs2-fast|comb-fast"
python3 run.py alpha-1,alpha-2,alpha-3,alpha-4,gradient,flat-shapes,noise,photo-ish,screenshot-1,flat-art-1 "base-fast|comb-fast"
python3 run.py cathedral-nave-mirror,alpha-photo "base-archive|vs2-archive|comb-archive"
python3 rivals.py cathedral-nave-mirror,alpha-photo   # cjxl e9 + WebP
# isolation: python3 run.py alpha-photo "vs2iso:3,9,64,2,0,3,2,0,1"
```
Corpus: `../work-cjxl2/corpus/*.rgba` + `meta.json`. Data: `results.jsonl`, `rivals.jsonl`.
