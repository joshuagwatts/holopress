# HoloPress decode2 — decode speed at merge5 size, rANS lanes, learned G mixer (2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Candidate only; no mainline
install, no site push. Base = merge5 (`base.c` md5 8eab56f9… +
`*.inc.c.orig` pristine merge5 incs). Candidate = `patch_decode2.py`
(asserted hunks, atomic writes) → `holopress6.c` cd5a4508… +
cascade 81d828d2…, cath af0d39b4… (= merge5), fitpred 1d8fbf0c…,
photo 79759993…, vs2 2d26eb72…. `./regen.sh` regenerates + builds
`hp6decode2` and `hp6merge5-ref` (pristine merge5, same flags).
Build: `gcc -O3 -march=native -o hp6decode2 holopress6.c -l:libzstd.so.1 -lm -lpthread`.
Ideas only, clean-room integer; no libjxl/fm4/AGPL/GPL code.
Every size/hash below is a real run, SHA-256 exact RGBA incl. hidden
RGB under alpha=0. Timing: contended VM (load 0–16, other lanes);
metric = per-child user+sys CPU (wait4 rusage), best-of-3 interleaved
reps unless noted; wall is contended and not claimed. Ratios are the
deliverable.

## Verdicts

1. **Decode speedup at merge5 size: KEEP.** Default encode is
   byte-identical to merge5 (verified subset + by construction);
   decode of the 16 merge5 winner files (52.91 MP) is **1.13×**
   best-of-3 CPU sum (8.44 → 7.47 cpu-s; 6.27 → 7.08 MP/s).
   Binary grows 602 → 745 KB (+24%, always_inline) and compile time
   grows; one file regresses (flat-logo-alpha-1, below).
2. **rANS lanes: integrated, opt-in, default OFF.** Correct in every
   ANS path (G/VS2/flat2/photo/fitpred), hash-exact, old decoder
   rejects cleanly, but decode is neutral-to-slower scalar
   (0.83–1.01×) at +8…+55 B/file. Same conclusion as work-merge2-rans,
   now measured on merge5 paths. Flip on only with SIMD/slices.
3. **Learned mixer inside G: KILL for default/tournament, keep
   env-gated scout.** Real but small: −0.13% vs maxerr4 gctx and
   −1.19% vs gctx0 on 10 only-G items; wins alpha-1/cathedral-class,
   loses screenshot/footage; changes no tournament winner (G still
   loses to cascade/cath there by 15–25%). A tournament trial would
   cost a full G encode for no measured winner change.

## Decode profile (merge5, gprof -O2 -pg, shares are the point)

Merge5 winners are mostly **binary-arithmetic cascade family**, not
rANS: fast corpus dec_cpu hdr15/16/20 ≈ 73% of total; hdr13 flat2,
hdr19 cath, hdr17/18 photo/fitpred the rest; plain G/VS2 rare.
alpha-1 (hdr20): casc_decode_d loop/ctx 22%, img3_residual_adapt
(warm adapt on hits) 17%, casc_update_one 13%, context_of_q 10%,
casc_cls 8%, casc_dec_sample2 8%, dec_bit ~7%, casc_gb 5% (recomputed
per channel — same gb all 4ch), exp-capped 3%, predict_mode 3%.
flat-logo-alpha-4 (hdr15) same shape, dec_bit 4% + exp 4%.
screenshot (hdr13): flat2_decode 57%, rans_dec_sym 14%, ctx 14%,
hyb_decode 14%. helix (hdr11 VS2): vs2_decode 50%, vs2_update_one
25%, context_of 25%. alpha-logo (hdr18): ph/fitpred sample 47%,
fp_decode 20%, hyb 13%, ctx 13%.
Root cause class: hot helpers are out-of-line calls per bit/sample/
symbol at -O3 (dec_bit, img3_prob_adapt, casc_*, context_of_q,
rans_dec_sym, hyb_decode all present as symbols), TLS adapt globals
read per bit, per-pixel `%w`/`/w` divisions, ans_parse building
4096-entry slot tables for every histogram up front.

## What changed (all size-neutral at defaults)

- `HP_INLINE` (always_inline) on the hot set: dec/enc_bit,
  img3_prob_adapt/residual_adapt, casc_dec/enc_bit, casc_cls/keyval/
  find/update_one/gb, casc_dec_exp_capped, context_of(_q),
  quant_grad(_q), predict_mode/var, med, err buckets, gctx helpers,
  px/planes converters, rans_dec_sym, hyb_decode/token, bitrd,
  dec/enc_residualD2, zz_dec, vs2 find/update/gb.
- Adapt params (`g_adapt_shift/num`, `g_prob_floor`) plain static,
  not TLS (binary coder is single-threaded; G band workers use rANS
  only — verified by inspection, banded encode unchanged path).
- dec_bit local prob + renorm `__builtin_expect`; quant_grad(_q)
  LUTs (identical thresholds, clamped ±510).
- rANS slot tables lazy per histogram on first use (was: all hists
  in ans_parse); u16 sym slot kept — u32 packed sym|cum measured
  slower (cache) and reverted. Trace getenv branch expect-guarded,
  counter only when tracing.
- bitrd 32-bit window (bounds-checked fallback); hyb_decode shifts
  instead of div/mod by power-of-two.
- Cascade D-host gb cached in a byte array (computed on ch0, reused
  ch1–3; encode too). casc_update_one manual shift vs memmove call.
- photo/fitpred/flat2 decode x/y tracking (no per-pixel division).
- Main decode: planes allocated lazily (hdr9–20 modes own theirs;
  was 4×calloc(n) before dispatch), 1 MB stdio buffers.
- ans_parse hardening (reject-only): lens[0]≥12, Kc≥1, assign<Kc,
  v2 flag consistency, pred high-bit only in v2. Valid merge5 files
  unaffected (16/16 hostile-env decode PASS below).

## Decode bench: 16 merge5 winner files (decbench.py)

Files encoded once with merge5 env (fast; helix archive), sizes =
merge5 published sizes exactly (total 4,457,350 B, 52.91 MP).
Best-of-3 CPU s, interleaved, hash-checked per binary:

| item | hdr | size | ref | cand | ratio |
|---|---:|---:|---:|---:|---:|
| cathedral-nave-mirror | 19 | 54,807 | 0.108 | 0.077 | 1.40× |
| cathedral-nave-helix | 11 | 63,572 | 0.074 | 0.068 | 1.09× |
| alpha-photo | 18 | 155,675 | 0.185 | 0.173 | 1.07× |
| alpha-logo | 18 | 538,361 | 0.213 | 0.187 | 1.14× |
| photo-ish | 17 | 117,916 | 0.052 | 0.042 | 1.24× |
| footage-1-crop512 | 17 | 263,063 | 0.173 | 0.153 | 1.13× |
| alpha-1 | 20 | 228,675 | 0.785 | 0.699 | 1.12× |
| alpha-3 | 20 | 292,222 | 0.783 | 0.657 | 1.19× |
| flat-art-13 | 20 | 41,882 | 0.245 | 0.225 | 1.09× |
| flat-logo-alpha-4 | 15 | 405,770 | 1.840 | 1.579 | 1.17× |
| flat-art-1 | 16 | 363,130 | 0.600 | 0.489 | 1.23× |
| photo-phone-1 | 16 | 1,496,898 | 2.573 | 2.282 | 1.13× |
| screenshot-1 | 13 | 284,395 | 0.103 | 0.109 | 0.94×* |
| flat-ui-12 | 0 (G) | 112,524 | 0.124 | 0.109 | 1.14× |
| flat-shapes | 13 | 325 | 0.008 | 0.008 | 1.00× |
| flat-logo-alpha-1 | 13 | 38,135 | 0.571 | 0.615 | 0.93× |
| **total** | | **4,457,350** | **8.44** | **7.47** | **1.13×** |

\* screenshot re-measured after u16-slot revert: 0.100 → 0.095
(1.05×); table total uses the earlier run, so 1.13× is conservative.
flat-logo-alpha-1 (4134×5847, 24.17M flat2 tokens ≈ 1/px) regresses
~7% despite x/y tracking — gprof shows flat2_decode self-time up
with inlined rANS; code-layout/icache class, not chased further.
Encode CPU also improves where measured (compat: mirror 2.86→2.65,
alpha-photo 10.00→9.02, photo-ish 3.82→3.58 cpu-s, contended).

## rANS lanes + alias (HP_LANES=2/4/8, default 1)

Alias table already existed in merge5 (HP_SPEED default on decode);
this lane adds lazy build (above) + interleaved lanes at the single
choke point (`rans_encode`/`rans_dec_sym`/`ans_parse`), so G, VS2,
flat2, photo, fitpred, E/F all inherit it. Symbol i → lane i mod N,
independent state + byte-renorm stream per lane (same renorm/freqs;
16-bit renorm not taken). Gate: lanes only when nsym ≥ 16,384 and
cache_bits ≤ 15 (tiny streams stay 1-lane; flat-shapes still laned
at 324 B because its token count passes the gate — raise gate if
lanes ever default on).
Signaling (ANS v2, no HP7 needed): `lens[2]` high bit set + blob
cb byte bits4=v2, bits5–6=log2(lanes), cache_bits in bits0–3.
Old decoders reject cleanly: their ans_parse length sum overflows
the payload → rc=1 (verified every case below). New decoder
validates lane lengths exactly (sum, each ≥4, acc==len).
Measured (only-* isolation, fast tier, hash PASS all, old_rc=1
for L>1, L1 sizes = merge5 sizes):

| case | L1 | L2 | L4 | L8 | dec_cpu L1→L4 |
|---|---:|---:|---:|---:|---:|
| flat-ui-12 only-g | 112,524 | 112,534 | 112,552 | 112,579 | 0.111→0.122 (0.91×) |
| screenshot-1 only-flat2 | 284,395 | 284,406 | 284,417 | 284,448 | 0.100→0.108 (0.93×) |
| helix only-vs2 | 64,808 | 64,816 | 64,831 | 64,861 | 0.063→0.075 (0.83×) |
| photo-ish only-photo | 117,916 | 117,923 | 117,938 | 117,968 | 0.046→0.045 (1.01×) |
| alpha-photo only-fitpred | 155,675 | 155,683 | 155,697 | 155,727 | 0.160→0.160 (1.00×) |
| flat-shapes only-flat2 | 324 | 333 | 347 | 379 | 0.010→0.010 |

Overhead ≈ 8 B/lane (state + length table) ± rounding, as in
work-merge2-rans. Predictor/context work between symbols hides the
rANS state chain scalar-ly; lanes pay only with SIMD rANS or
row-band slices parallelizing predictor+entropy. Keep opt-in.

## Learned mixer inside G (HP_GMIX=1, scout)

Form: integer linear score → bucket 0–3 replacing the maxerr bucket
in the gctx packed prop (P=4 sub-hists via existing clustering;
enum7 combo also works, measured worse). Features (causal,
decoder-known, xf=0 planes A/Y/Co/Cg, MED-family residuals):
bias, channel one-hot, lb(mag)=min(8,bit_length) of maxerr / W-err /
N-err / prev-channel residual, lb(|grad|)×3, prevval bucket, alpha
bucket. Weights×64 `[0,2,1,-2,-1,3,6,4,11,8,4,7,1,-1]`, thresholds
`[0,16,32]` (score×64, ≥). ~14 MACs per literal sample, integer-only
decode. Signaled ANS v2: blob pred-byte high bit + lens[2] high bit;
old decoder rc=1 verified. VS2 suppresses mixer (its packed prop
lacks prevval/alpha features); G/tree/copy/sym paths use it.
Training (`mixer_train.py`, ridge on log2(1+|res|)): license-clean
ONLY — Joshua's corpus/alpha-x2/x4, real-frames/alpha-2,
corpus/footage-x2/x5, corpus-drive/photo-png-1 crops + 2 procedural
(fit); held-out alpha-x3, alpha-4, footage-x4, real-frames/footage-2,
photo-png-1 other crop + 2 procedural. G test items excluded.
Caveats: alpha-x*/alpha-2/4 are siblings of alpha-1/3 (same clip);
photo crops same image both sides; stride-8 subsample (~2.4M fit /
2.1M held samples); thresholds picked in-sample on fit proxy.
Offline proxy (unclustered ctx ch×grad729×errb, token bits,
held-out): none 1.3392, maxerr4 1.3138 (−1.89%), gctx7-16 1.3375,
**mixer4 1.2930 (−3.45% vs none, −1.58% vs maxerr4)**,
mixer8 1.2931 (no gain over 4). Bucket scale separation held-out:
frac .15/.47/.10/.29, mean|res| .02/.03/.33/4.35.
In-code only-G fast tier (hash PASS all, mixer old_rc=1):

| item | gctx0 | gctx1 maxerr | gctx7 | mixer4 | mixer+gctx7 |
|---|---:|---:|---:|---:|---:|
| cathedral-mirror | 69,672 | 70,204 | 69,939 | 69,770 | 69,776 |
| cathedral-helix | 67,296 | 67,926 | 67,939 | 67,519 | 67,712 |
| cathedral-coffer | 78,689 | 79,368 | 79,121 | 78,753 | 79,127 |
| cathedral-curved | 73,160 | 73,983 | 73,902 | 73,317 | 73,788 |
| alpha-photo | 232,172 | 225,675 | 228,996 | 225,860 | 231,095 |
| photo-ish | 131,320 | 131,171 | 131,173 | 131,186 | 131,082 |
| screenshot-1 | 298,446 | 299,761 | 299,980 | 300,235 | 300,325 |
| flat-ui-12 | 112,524 | 113,323 | 115,014 | 112,770 | 115,003 |
| alpha-1 | 287,616 | 274,080 | 274,630 | **272,525** | 277,735 |
| footage-1-crop512 | 313,401 | 311,196 | 312,218 | 312,591 | 312,339 |
| **total** | 1,664,296 | 1,646,687 | 1,652,912 | **1,644,526** | 1,657,982 |

Mixer4 = −2,161 B vs maxerr4 (−0.13%), −19,770 vs gctx0 (−1.19%);
proxy gain mostly eaten by clustering + DP parse (literals are a
subset; clustered hists already absorb scale). No item crosses its
merge5 tournament winner (alpha-1 G-mixer 272,525 vs cascade
228,675; mirror 69,770 vs cath 54,807). **Kill** as default/trial;
keep `HP_GMIX=1` scout. Plausible revival: mixer bucket as esc/ctx
prop inside cascade/cath hosts (where winners live) — untested here,
different lane. Decode cost of mixer G ≈ gctx G (alpha-1 0.377
cpu-s only-G decode, best-of-3, contended).

## Compat / robustness

- Candidate decodes all 16 merge5 files hash-exact under hostile env
  (HP_LANES=8 HP_GMIX=1 HP_GCTX=7 HP_TIER=edit …): 16/16 PASS.
- Candidate encode merge5 env byte-identical to ref: mirror,
  alpha-photo, photo-ish, flat-shapes (4/4; full corpus not re-run —
  byte-identity by construction at defaults: lanes/mixer env-gated,
  all other changes semantics-preserving; scout gates untouched).
- Lanes/mixer files: old ref decoder rc=1 every case (no silent
  misdecode). Corruption: trunc-half/20B rc=1 both; laned bitflip +
  lane-length corruption rc=1; mixer mid bitflip rc=0 (decodes to
  wrong pixels, no crash — same class as existing modes).
- ASan+UBSan (-fno-sanitize-recover=all, detect_leaks=0): decode
  7/7 winner files OK; mixer+lanes4 mirror and lanes8 screenshot
  encode+decode hash-exact OK.
- Regen byte-identical (md5s above).

## Caveats / next

- Candidate only; install/site still Joshua's go. If merging, take
  decode opts + ans_parse hardening; lanes/mixer stay env-gated
  (format v2 signaling is in place if ever enabled).
- Timing is best-of-3 CPU on a contended shared VM; re-measure on
  quiet hardware before quoting MP/s. Screenshot/flat-logo-alpha-1
  flat2 decode is the weak spot (~0.93–1.05×).
- Next decode levers: cascade ctx specialization (casc_d_ctx params
  hoist), MTF ring buffer in G/VS2/flat2, dec_store_resmag shortcut
  for literals, row-band slices (parallel predictor+entropy — the
  only route past scalar ceilings, and what makes lanes pay).
- Mixer revival only inside cascade/cath or with per-image adapter;
  standalone G mixer is measured dead for tournament purposes.

## Reproduce

```sh
cd ~/workspace/holopress/work-decode2
./regen.sh
python3 decbench.py prep            # merge5 winner files (once)
python3 decbench.py bench 3 ./hp6merge5-ref ./hp6decode2
python3 gbench.py lanes
python3 gbench.py mixer
python3 gbench.py compat
python3 mixer_train.py              # weights + offline proxy
```
Data: `files/` (16 .hp + meta.json), `mixer_weights.json`,
`decbench-last.json`. Corpus: `../work-cjxl2/corpus/*.rgba` +
`../work-flat2/corpus.py` (same as merge5).
