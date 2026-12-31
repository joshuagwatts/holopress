# HoloPress grain-video steals round (work-vid3, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Measured only; every row below
SHA-256 hash-exact PASS vs the input RGBA (run.py verifies) unless marked
FAIL. Wall times heavily contended (parallel agents, load up to ~14);
user-CPU is the comparable number and is what is quoted.

Worked only in work-vid3/: `holopressV3.c` = copy of work-grain/
holopressG.c + env-gated extensions (patch_v3.py), binary `hpV3n`.
Originals, REPORT.md, site/, corpus-drive/ untouched. New modes signaled
by HPV3 magic + 4-byte ext2 header word (counted in all sizes); with no
new mode on, output is byte-identical HPVG (baseline reproduced exactly).

Grain config (all rows): HP_PRED=14 HP_CALPHA=1 HP_RATE=6 HP_PREDC=1
HP_XCTX=4 HP_XFORMX=4 HP_SIGN=5 HP_RICE=1 HP_FINE_X=2 HP_TOPB=64
HP_RC1=0.8 HP_RC0=0.6 HP_TILEPRED=32 (grain.env).
Material: crop4 = 1080x1920x4f, foot2/foot8 = 2160x3840x2f/8f,
crop1 = 1080x1920x1f, alpha1 = 1920x1080x1f, all from work-grain/.

Baseline reproduced: crop4 inter 7,530,491 PASS (matches work-grain
7,530,491), crop4 GOP1 7,605,692, foot2 14,893,800, alpha1 GOP1 352,225.
hpG foot8 reference 58,310,474; FFV1 foot8 71,639,232.

## 1. Variance-scale contexts (HP_VARCTX) — KEEP (mode 15)

Design: activity scale from causal neighbor residuals of the same
channel (left, top, diag, left-2, top-2; all already coded in intra-tile
and inter-block order, RES=0 for skip/copy both sides). Quantized to
8 buckets with per-channel thresholds (chroma residuals are ~10x smaller
than G). Conditional stats on crop1 justify it: current |residual| mean
rises 2.4 -> 11.3 across meanabs5 buckets. Variants screened on crop4
inter (bytes, delta vs 7,530,491):

| mode | design | bytes | delta | enc/dec user |
|---|---|---:|---:|---|
| 1 | meanabs5 bucket replaces nr=max(\|l\|,\|t\|) bucket | 7,486,489 | -44,002 (-0.58%) | 11.8/4.7 |
| 2 | nr coarsened to 2 x var4 | 7,537,242 | +6,751 | 12.0/4.7 |
| 3 | pure addition: var binary on top (ctx count x2) | 7,523,855 | -6,636 (-0.09%) | 11.6/4.6 |
| 5 | (sum5+max) bucket replaces nr | 7,483,788 | -46,703 (-0.62%) | 11.8/4.5 |
| 6 | RMS (sumsq5) bucket replaces nr | 7,494,656 | -35,835 (-0.48%) | 12.1/4.3 |
| 7 | meanabs5 bucket replaces gradient bucket, nr kept | 7,472,288 | -58,203 (-0.77%) | 11.5/4.2 |
| 9 | mode 1 but G channel only | 7,527,614 | -2,877 (-0.04%) | 11.7/4.5 |
| 10 | meanabs3 (l,t,d) replaces nr | 7,544,712 | +14,221 | 11.5/4.1 |
| 11 | mode 1, finer low thresholds | 7,485,745 | -44,746 | 11.9/4.6 |
| 12 | var replaces both gradient and nr | 7,499,631 | -30,860 | 11.2/4.2 |
| 14 | RMS bucket replaces gradient | 7,490,206 | -40,285 | 11.5/4.2 |
| **15** | **(sum5+max) bucket replaces gradient, nr kept** | **7,471,353** | **-59,138 (-0.79%)** | 11.4/4.8 |

All PASS. Base crop4 enc/dec user 10.4/3.7s for comparison.
Lessons: (a) pure addition (mode 3) barely wins — context dilution at
221k contexts eats it, and probs memory/init doubles (an early parallel
run OOM-killed at x2 contexts); replacement at constant context count
is the right shape. (b) The gradient bucket is the weakest existing
dimension — activity scale carries strictly more signal. (c) Most of
mode 1's win is chroma (mode 9 G-only keeps almost none of it).
(d) 5 neighbors > 3; sum+max >= meanabs > RMS.

Mode 15 thresholds (sum of |res| over 5 causal neighbors + max):
G {7,14,21,30,43,63,94}, R-G {1,4,8,15,26,42,69},
B-R {1,5,11,19,32,54,86}, A {1,4,9,19,38,76,151};
bucket 0-7 mapped into the 12-wide gradient slot as bucket*12/8.

Confirmation of mode 15 (all PASS):
- foot2: 14,769,752 vs base 14,893,800 = -124,048 (-0.83%),
  enc/dec user 18.3/8.9 vs base 16.7/7.4. (Mode 7: 14,771,406, -0.82%.)
- **foot8: 57,946,080 vs hpG 58,310,474 = -364,394 (-0.63%);
  -19.1% vs FFV1 71,639,232.** Enc/dec user 101.2/33.7
  (hpG reported 86.4/23.9 in work-grain, less contended).
- crop4 GOP1 (seekable): 7,536,018 vs base GOP1 7,605,692 =
  -69,674 (-0.92%). Seekability cost vs mode-15 inter +64,665 (+0.87%),
  slightly cheaper than base's +75,201 (+1.00%).
- alpha1 control (grain config, GOP1): 350,683 vs 352,225 =
  -1,542 (-0.44%) — wins off-grain too, one frame only.

Cost: enc user ~+10%, dec user ~+15-25% (per-pixel set_var + context
cache pattern). Context count and probs memory unchanged (replacement).
Integration should inline/optimize set_var and re-measure decode.

Verdict: KEEP mode 15 as a grain-config candidate. Never-worse by
construction: trial-encode {grain, grain+VARCTX=15} per sequence, keep
smaller (ext2 4 B counted). Do not force on other configs unmeasured —
thresholds are tuned to grain-config residual scales (FINE_X=2 buckets,
NRB=8 assumed).

## 2. Clean-reference prediction (HP_CLEAN / HP_CLEANINTRA / HP_CLEANPRED) — KILL

All integer-only deterministic, decoder reproduces the cleaned
reference bit-exactly (hash PASS on every row — the designs are correct,
they just lose). Screened on crop4 inter vs 7,530,491 unless noted:

Cleaned previous frame as MC/COPY/SKIP reference (RD, motion search,
exactness all vs cleaned ref; alpha copied raw):
- CLEAN=1 binomial 3x3: 7,577,509 (+47,018, +0.62%)
- CLEAN=2 cross (2c+l+r+t+b)/6: 7,587,295 (+56,804)
- CLEAN=3 edge-aware bilateral-ish (weights by |diff|): 7,597,772 (+67,281)
- CLEAN=4 50% blend raw/binomial: 7,582,302 (+51,811)
- CLEAN=5 25% clean blend: 7,550,875 (+20,384, +0.27%) — least bad
- CLEAN=6 binomial G only, chroma raw: 7,578,569 (+48,078)
Monotone in cleaning strength: the "grain" is spatially correlated
grass texture that MC matching exploits; smoothing the reference
destroys signal, it does not remove independent noise.

Intra predictor taps on denoised causal neighbors (HP_CLEANINTRA):
clean value per pixel = fixed base pred (8-tap13 G / MED chroma, tr
excluded so block/tile order cannot desync) + soft-threshold-shrunk
residual; fitted/tile taps then read clean neighbors.
crop1 GOP1 vs base 1,938,724: T=2 2,109,785 (+8.8%), T=4 2,148,547
(+10.8%), T=4 with taps refit against clean neighbors (HP_FITCLEAN=1)
2,150,776, half-shrink 2,367,738. Alpha1 control T=2: 394,101 vs
352,225 (+11.9%). Catastrophic everywhere: large alternating-sign taps
amplify neighbor shrinkage error, and the texture detail removed was
predictive. Refit does not rescue it.

Intra-in-inter blend toward (clean) prev same-position
(HP_CLEANPRED, pred += (ref-pred)*k/8): raw prev k=2: 8,521,652
(+991,161); clean1 k=1: 8,556,703. Walking-shot motion makes
same-position prev a poison tap and the RD cost model underestimates
the resulting residual entropy, so bad intra blocks still get chosen.

Interaction (both on): VARCTX=1+CLEAN=5 7,506,382 (vs var1 alone
7,486,489, +19,893); VARCTX=15+CLEAN=5 7,492,779 (vs var15 alone
7,471,353, +21,426). Clean reference hurts with or without variance
contexts; no synergy. GOP1 seekable cost of the winner is in section 1.

Verdict: KILL clean-reference for grain in all three forms. Revisit
only for content with truly independent sensor noise over smooth
signal (not this corpus); the env gates stay in the lab source.

## Bug found en route
First combined smoke FAILed hash: set_var was inserted twice at the
encoder sites and never at the decoder sites (patch replace matched the
same site twice). Fixed; every number above is post-fix PASS. Same
family as work-grain's tr/RES desyncs — encoder/decoder context inputs
must be audited site by site.

## Reproduce
```
cd ~/workspace/holopress/work-vid3
gcc -O3 -march=native -o hpV3n holopressV3.c -lm
G=$(cat grain.env)
python3 run.py base_crop4  ./hpV3n ../work-grain/crop4.rgba 1080 1920 $G
python3 run.py var15_crop4 ./hpV3n ../work-grain/crop4.rgba 1080 1920 $G HP_VARCTX=15
python3 run.py var15_foot8 ./hpV3n ../work-grain/foot8.rgba 2160 3840 $G HP_VARCTX=15
python3 run.py var15_crop4_gop1 ./hpV3n ../work-grain/crop4.rgba 1080 1920 $G HP_VARCTX=15 HP_GOP=1
python3 run.py clean5_crop4 ./hpV3n ../work-grain/crop4.rgba 1080 1920 $G HP_CLEAN=5
python3 run.py ci2_crop1g1 ./hpV3n ../work-grain/crop1.rgba 1080 1920 $G HP_GOP=1 HP_CLEANINTRA=2
```
Env gates: HP_VARCTX=0..15, HP_CLEAN=0..7 (7=binomial twice, untested),
HP_CLEANINTRA=0..20, HP_CLEANPRED=0..7, HP_FITCLEAN=0/1.
Kept streams: var15_crop4.hp8, var15_foot8.hp8. Raw rows: results.jsonl.
