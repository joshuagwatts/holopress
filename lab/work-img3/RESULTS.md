# HoloPress work-img3 — image steals round (2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Measured only. Every encoded row
below SHA-256 exact RGBA (incl. hidden RGB under alpha=0) PASS: 168/168 rows
in results4.json. Palette "gated" = encoder refused (unique colors > 16,384),
tournament falls back, never-worse preserved.

## Setup

- Work dir only: ~/workspace/holopress/work-img3/. Originals untouched.
  Final source `holopress6.c` here (= holopress6_v4.c; v1-v3/v5 kept for
  the iteration record, orig6.c is the pristine copy).
- Build: `gcc -O3 -march=native -o hp6img3 holopress6.c -l:libzstd.so.1 -lm`
  Baseline binary hp6base built identically from orig6.c.
- Corpus: bench6.py synthetic generators (gradient/photo-ish/flat-shapes/
  noise 512x384, cathedral6 480x270 first six previews, alpha-logo/
  gradient/photo/cathedral), real-frames alpha-1..4 full 1920x1080
  (8-bit RGBA reference via PIL convert, 16-bit PNG trap avoided),
  footage-3/footage-1 center 512x512 crops (grain negative control).
- Baselines reproduced: alpha-1 fast 242,074, alpha-3 fast 306,201,
  cathedral6 fast total 448,714, flat 444, gradient 511, noise 589,834 —
  all match REPORT.md. Default-sweep headline (cathedral6 428,429) not
  re-run; fast tier is the comparison baseline here.
- Times: VM load was extreme during the bench (other agents; baseline
  alpha encodes 57-141 s vs ~2 s in REPORT). Sizes/hashes deterministic;
  enc/dec times in results4.json are contended upper bounds, not quoted
  as codec speed. Relative: palette encode/decode fastest by far
  (sub-0.5 s even contended on cathedral); OLS slowest (prepass +
  __int128 RLS update per sample); VS decode adds set search/accounting.

## Architecture: steals ride Mode D/D+, tournament vs everything

VS/BIAS/OLS are variants of Mode D/D+ plane coding (tile predictors,
gradient contexts, adaptive binary coder), trial-encoded over D configs
(D+ alpha, D+ footage; OLS: alpha+orig) and selected against the full
existing tournament (A/B/C/D/D+/E/F/G/palette-256) when HP_IMG3 is set
without HP_IMG3_FORCE. Signaled hdr[3]=9, payload [mask][cfg][param].
No-env output byte-size identical to baseline on tested items
(flat 444, alpha-photo 227,338). Tournament verified end-to-end:
flat HP_IMG3=all -> 439 (palette wins, baseline 444), alpha-photo
HP_IMG3=all -> 225,150 (VS wins, baseline 227,338), both hash PASS.
"D base" column = same D-config trial with mask=0 (+3 B payload header),
the clean attribution baseline for VS/BIAS/OLS. Note D base is far
behind Mode G on cathedral (706,168 vs 448,714 fast total): steals
hosted on D cannot win cathedral overall no matter their D-relative
gain. That hosting choice is the main structural finding.

## Results (bytes, hash-exact PASS all rows)

| item | size | uniq | hp6 fast | D base | VS | BIAS | OLS tile | OLS lam127 | PAL | COMBO |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| flat-shapes | 512x384 | 2 | 444 | 918 | 919 | 929 | 927 | 927 | 439 | 937 |
| gradient | 512x384 | 92,854 | 511 | 1,269 | 1,269 | 1,353 | 1,278 | 1,278 | gated | 1,362 |
| photo-ish | 512x384 | 160 | 124,722 | 125,177 | 125,172 | 124,445 | 125,192 | 125,192 | 158,442 | 124,464 |
| cathedral-deco-mandala | 480x270 | 1,519 | 87,981 | 139,971 | 122,067 | 144,076 | 138,831 | 136,736 | 91,530 | 124,776 |
| cathedral-nave-coffer | 480x270 | 1,330 | 78,589 | 134,932 | 109,866 | 138,816 | 131,279 | 128,681 | 77,420 | 112,367 |
| cathedral-nave-crypt | 480x270 | 1,104 | 72,776 | 111,526 | 103,735 | 115,211 | 111,541 | 110,977 | 83,686 | 106,543 |
| cathedral-nave-curved | 480x270 | 1,376 | 73,102 | 107,185 | 99,891 | 111,424 | 107,199 | 107,173 | 74,557 | 103,104 |
| cathedral-nave-helix | 480x270 | 1,154 | 66,745 | 104,912 | 100,893 | 109,715 | 105,847 | 105,247 | 85,122 | 103,738 |
| cathedral-nave-mirror | 480x270 | 1,116 | 69,521 | 107,642 | 97,031 | 111,105 | 107,627 | 106,493 | 70,642 | 99,704 |
| alpha-logo | 512x384 | 168,772 | 547,769 | 581,006 | 579,679 | 580,990 | 581,020 | 581,020 | gated | 579,617 |
| alpha-gradient | 512x384 | 92,854 | 509 | 1,342 | 1,342 | 1,448 | 1,351 | 1,351 | gated | 1,456 |
| alpha-photo | 512x384 | 37,849 | 227,338 | 227,325 | 225,150 | 228,410 | 246,305 | 246,307 | gated | 229,670 |
| alpha-cathedral | 480x270 | 17,270 | 115,820 | 145,928 | 127,690 | 151,678 | 144,788 | 142,693 | gated | 131,405 |
| alpha-1 | 1920x1080 | 55,714 | 242,074 | 242,061 | 240,313 | 244,952 | 242,104 | 242,121 | gated | 242,981 |
| alpha-2 | 1920x1080 | 61,182 | 225,122 | 225,109 | 223,280 | 226,815 | 225,144 | 225,143 | gated | 224,843 |
| alpha-3 | 1920x1080 | 118,375 | 306,201 | 306,188 | 304,254 | 309,025 | 306,231 | 306,223 | gated | 306,987 |
| alpha-4 | 1920x1080 | 66,100 | 250,940 | 250,927 | 249,194 | 254,650 | 250,967 | 250,959 | gated | 252,807 |
| footage-3-crop512 | 512x512 | 35,750 | 158,440 | 158,427 | 158,431 | 158,597 | 163,260 | 163,260 | gated | 163,488 |
| footage-1-crop512 | 512x512 | 82,640 | 311,080 | 311,090 | 311,090 | 310,416 | 313,486 | 313,443 | gated | 313,378 |
| noise | 512x384 | 195,416 | 589,834 | 666,111 | 665,772 | 665,963 | 666,119 | 666,126 | gated | 665,632 |

Totals: alpha-1..4 hp6 fast 1,024,337; D base 1,024,285; VS 1,017,041
(-0.71% vs fast); BIAS 1,035,442; OLS tile 1,024,446; COMBO 1,027,618.
Cathedral6 hp6 fast 448,714 (default 428,429 per REPORT); D base
706,168; VS 633,483 (-10.3% vs D base); BIAS 730,347; OLS lam127
695,307 (-1.5% vs D base); PAL 482,957 (+7.6% vs fast G); COMBO 650,232.

## 1. Value sets (batch3 #1) — KEEP, the win of the round

Design (final v4): per class (channel x alpha-class x prev-channel
bucket, 512 classes) decoder-derived MTF set <=64 plane values, zero
transmitted set. Escape bit adaptive per class; in-set index exp-coded
(idx+1, adaptive probs per class); out-of-set normal D residual, then
insert at front. Two mechanisms were required to make it work, both
measured: (a) per-class auto-off — classes start INACTIVE, benefit
accounted in Q8 bits vs residual-only over 256-sample blocks using
pre-sample prob snapshots (decoder-identical), activate only if saving
> 1/16 bit/sample; esc/tree and residual probs warm-adapted (simulated
updates) while inactive/on-hit so models never starve; (b) exp index
instead of fixed 6-bit tree (prob-clamp floor made tree cost ~0.034
bit/sample even for idx 0). V1 (always-on, 6-bit tree) was catastrophic:
gradient 57,210 vs D base 1,269; alpha-1 413,569 vs 242,061. V4:
gradient 1,269 = D base exactly (auto-off), footage crops/noise neutral
(negative controls pass).
Wins: alpha-1..4 all four, -0.64..-0.82% each, total -0.71% vs hp6 fast
(alpha-1 240,313 vs 242,074; cjxl 230,995, archive fm4 routing 225,852
still ahead); alpha-photo 225,150 vs 227,338 fast (-0.96%);
alpha-cathedral -12.5% vs D base (127,690 vs 145,928; G fast 115,820
still wins overall); cathedral6 -10.3% vs D base (G still wins);
alpha-logo -0.23% vs D base. Photo/flat/gradient/grain/noise neutral.
Verdict: KEEP. Next: host VS in Mode G literal path or D+ merge so
cathedral-class content can actually collect the -10%; try residual
value sets and larger sets for alpha.

## 2. CALIC bias cancellation retry (batch2 #1) — KILL as designed

Design: bias keyed (alpha-class, channel, signed-quantized gx,gy 5x5
sign-canonicalized, energy bucket; 1,600 entries), mean of canonical
residual, count-decay halving at 2,048, outlier rejection |res|>32,
clip +-8, applied only N>=32. V1 (decay 256, clip 16, no outlier
rejection) poisoned flat interiors: 2,393 vs D base 918. V4 fixes that
(929) but still loses almost everywhere: cathedral6 +3.4% vs D base,
alpha-1..4 +1.1% total, gradient +6.6%, alpha-cathedral +4.0%.
Wins only photo-ish 124,445 vs D base 125,177 (-0.58%, beats hp6 fast
124,722) and footage-1 crop 310,416 vs 311,080 fast (-0.21%).
Verdict: KILL for D-hosted contexts — D gradient contexts (729) already
absorb the systematic bias CALIC targets; remaining bias is mostly
edge/outlier-driven and correction poisons neighbors. Photo/grain
micro-wins do not justify merge. Revisit only inside a context-poor
mode (e.g. palette literal or G copy residuals).

## 3. Online OLS predictor, fixed-point (batch2 #2) — KILL raw, tile form marginal

Design: recursive LS, 8 causal taps (W N NW NE NN WW prev-channel
[ch>=2] NNE), Q12 coeffs, P matrix Q32 int64, __int128 intermediates,
no float in decode, ridge prior = fixed fitted-ish taps
[0.6,0.6,-0.2,0.1,-0.05,-0.05,0,0], forgetting lambda 255/256
(param1: 127/128), err clip +-16, per-sample dw clip, trace cap,
border skip, err=0 skip. As tile-tournament candidate (mode 8, chosen
only if log-cost < 0.90x best tile mode; OLS state advances every
sample regardless). Tile form: cathedral6 lam127 -1.5% vs D base
(coffer -4.6%), alpha-cathedral -2.2% vs D base; but alpha-photo
+8.4% vs D base (tile scoring mispicks), footage crops +3.0%, alpha
real ~neutral (+0.01% total), photo/flat/gradient neutral.
Raw OLS forced every tile (HP_IMG3_PARAM=3) is catastrophic and
unstable: gradient 239,029, alpha-1 514,088, footage-3 crop 403,990
vs D base 158,427; weights diverge to clip bounds on collinear taps
(float RLS simulation diverges too; forgetting inflates P in the tap
null space, clipping breaks LS consistency). Five iterations
(const-tap removal, robust clips, trace cap, ridge scaling, prevch
restriction) did not stabilize raw form.
Verdict: KILL raw OLS; tile form not worth merge as-is (cathedral gain
uncollectable on D host, alpha-photo/footage regressions). If revisited:
normalized/directional forgetting or LMS with proper step control,
hosted where fitted taps already win (grain), scoring by true bits.

## 4. Delta palette + large palette (batch2 #4) — KEEP for flat, gated elsewhere

Design: up to 4,096 exact RGBA palette entries (freq-sorted, exact
alpha in entry), palette block zstd or raw whichever smaller, counted;
raster tokens RUN (repeat prev pixel, len exp-coded), VMATCH (row-above
match), PAL (index adaptive tree, ceil(log2(np)) bits), DELTA (128
entries: all -1..1 RGBA deltas + single-channel +-2,3,4,8,16,32 vs
per-channel MED predictor, exact-match only), LIT (MED residuals,
gradient contexts). Pal vs delta chosen by estimated tree cost.
Gate: unique colors > 16,384 -> refuse (gradient, alpha-*, real alpha,
footage, noise all gated; tournament unaffected). Per-tile local
palettes not implemented (global+delta measured first).
Wins: flat-shapes 439 vs hp6 fast/default 444 (-1.1%; cjxl 401 still
ahead, flat gap +10.7% -> +9.5% vs cjxl); cathedral coffer 77,420 vs
78,589 fast. Cathedral6 total 482,957 vs fast G 448,714 / default
428,429 — palette alone does not beat G DP matches on shader content
despite only ~1.1-1.5k uniques/image. Photo-ish 158,442 loses badly
(160 uniques but noisy index stream; gate should also require trial
win, which tournament already enforces).
Verdict: KEEP as tournament candidate for flat/graphics (never-worse,
fastest encode/decode measured); next: per-tile local palettes +
index-channel value sets, screenshot/logo corpus from Drive to test
the actual flat gap class.

## Combo (VS+BIAS+OLS together)

Never the best variant on any item (alpha total 1,027,618 worse than
VS alone 1,017,041; cathedral 650,232 worse than VS 633,483). BIAS/OLS
poison VS gains. Tournament should trial VS and PAL only.

## Reproduce

```sh
cd ~/workspace/holopress/work-img3
gcc -O3 -march=native -o hp6base orig6.c -l:libzstd.so.1 -lm
gcc -O3 -march=native -o hp6img3 holopress6.c -l:libzstd.so.1 -lm
python3 bench_v4.py            # full table -> results4.json (resumable)
# single variant, forced (raw variant size, hash-checked by bench):
#   HP_IMG3=vs|bias|ols|pal|combo|base HP_IMG3_FORCE=1 ./hp6img3 e W H < in.rgba > out.hp
#   HP_IMG3_PARAM=1 OLS lambda 127/128; =3 OLS forced every tile
# tournament (never-worse vs full hp6):
#   HP_GONLY=1 HP_TILEPRED=1 HP_ITER=2 HP_NOSWEEP=1 HP_FAST=1 HP_IMG3=all ./hp6img3 e W H
# decode: ./hp6img3 d < out.hp > out.rgba
```
