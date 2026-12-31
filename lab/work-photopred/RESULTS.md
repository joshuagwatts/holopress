# HoloPress photo/footage fitted predictor (work-photopred, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = `work-merge3/holopress6.c`
(copied to `base.c` + its `cascade.inc.c`/`vs2.inc.c`). Candidate =
base + `patch_photo.py` (asserts every hunk, atomic write, byte-identical
regeneration verified md5 9fac45b1…) + `photo.inc.c` (Mode P, hdr[3]=14).
Ideas only (fitted/weighted predictor, activity contexts, RCT variants —
QLIC/fitted-predictor class), clean-room integer; no AGPL/GPL/libjxl code.
No install/site push; REPORT.md/mainline/other dirs untouched.
Every size is a real run, SHA-256 exact RGBA PASS incl. hidden RGB under
alpha=0, decode under hostile env. Times are wall on a heavily contended
VM (parallel lanes) — upper bounds only, sizes deterministic.
Build: `gcc -O3 -march=native -o hp6photo holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `HP_MERGE3=1` + `HP_TIER=archive|fast` (candidate default-on in the
tournament, edit tier excluded); `--only-photo` isolation;
`HP_PHOTO_CFG=xf,regimes,feat,ctx,irls,quant,ridge,K,dirsplit,signflip,bias,feat2`
forces one config; `HP_PHOTO=0` disables, `HP_PHOTO_NOGATE=1` drops the gate.

## Verdict: KEEP — tournament candidate, wins all four target items

Mode P wins the tournament on every target item at both tiers and never
loses anywhere measured (superset tournament + gate). It closes the
footage-1 gap to cjxl entirely and most of footage-3/photo-ish; alpha-photo
improves but remains behind cjxl.

Archive tier (merge3 archive from work-merge3/results.jsonl; cjxl e9 /
WebP lossless from work-merge3/rivals.jsonl, fresh there):

| item | merge3-arch | cand-arch (Mode P) | vs merge3 | cjxl e9 | vs cjxl | WebP |
|---|---:|---:|---:|---:|---:|---:|
| footage-1-crop512 | 298,630 | **262,933** | −11.9% | 266,874 | **−1.5%** | 320,480 |
| footage-3-crop512 | 158,431 | **144,469** | −8.8% | 142,410 | +1.4% | 181,592 |
| alpha-photo | 171,393 | **166,287** | −3.0% | 156,445 | +6.3% | 211,024 |
| photo-ish | 120,391 | **116,727** | −3.0% | 119,596 | **−2.4%** | 118,894 (−1.8% vs) |

Fast tier (merge3-fast re-run here, sizes match its RESULTS.md):

| item | merge3-fast | cand-fast (Mode P) | vs merge3 |
|---|---:|---:|---:|
| footage-1-crop512 | 299,134 | **263,063** | −12.1% |
| footage-3-crop512 | 158,431 | **145,077** | −8.4% |
| alpha-photo | 173,892 | **166,746** | −4.1% |
| photo-ish | 124,722 | **117,916** | −5.5% |

Never-worse guards (cand-fast = merge3-fast, gate skips or ties):
flat-shapes 325, gradient 511, cathedral-nave-mirror 63,613,
alpha-cathedral 83,825, alpha-1 233,772, screenshot-1 291,999 — all PASS.
Edit tier: photo candidate excluded; photo-ish 124,722 = merge3-edit PASS.
Photo subset limit, honest: photo-phone-1 (9MP real photo) Mode P isolation
1,833,474 vs merge3-fast 1,512,720 — fitted literals lose where
cascade/LZ wins; the B/px gate (below) correctly skips it in tournament.

## What was built

**Mode P (hdr[3]=14)** — per-channel × activity-regime least-squares
correction on top of MED, integer decode:
- RCT variants scouted per image: const-alpha {subtract-G, YCoCg-R,
  subtract-R}, varying-alpha {subtract-B, identity, YCoCg-R, subtract-G};
  alpha plane first, constant planes elided.
- Regimes: 8 activity buckets × 3 direction classes = 24 weight sets
  per channel. Features (39 + intercept): neighbor taps as diffs from
  MED out to radius ~4 (corr9/13/17/25 rings), neighbor residuals
  (actual-residual feedback, fit iterated 3 passes archive / 2 fast so
  fit features match decode features), previous-channel MED-residual +
  actual residual + gradient cross terms, previous/alpha channel level.
  Weights Q8 int16, ridge 10, shipped zstd-compressed and counted;
  fit subsampled above ~0.6MP.
- Entropy: existing clustered-histogram rANS; contexts scouted
  {act8×prev4×maxerr8, act16×prev4} × sign-flip × per-context bias
  offset table; archive full-encodes top-3 scouted variants with
  K∈{24,32,48,64}×2 cluster seeds, fast top-1 K=32. Archive also
  prepares a no-wide-taps (feat2=0) variant for the best xf — wide
  taps hurt photo-ish-class content.
- Gate: trial only when current tournament best > 0.25 B/px (archive)
  / 0.5 B/px (fast). All four targets are 0.57–1.14 B/px; flat,
  cathedral, alpha frames, screenshot, photo-phone all skip.

## Mechanism / what actually paid (isolation measurements)

- **Wide stencil is the lever**: corr9→13→17→25 taps took footage-1
  271,290 → 266,022 → 264,171 → 263,255 (feat2=3) and footage-3
  147,458-ish → 144,785. The existing global LS adapter (pred17, 6 taps,
  one weight set) and tile predictors never had the radius or regimes.
- **Cross-channel MED-residual, not just actual residual**: alpha-photo
  xf4 was 206,366 with actual-residual-only cross; adding prev-channel
  MED-residual + level terms → 170,084, then wide taps/ridge/passes →
  166,287 archive. Alpha level predicting RGB is the alpha-photo story.
- **Direction-split regimes** −2.1k footage-1; regimes 16 loses
  (weight-table cost), regimes 4 loses. **IRLS (Laplace) loses** in
  python entropy estimates; **blend-of-base-predictors features lose**
  vs tap diffs; **weighted-average predictor alone loses badly**
  (python est 353k footage-1); per-tile LS neutral-to-worse.
- Contexts: act8×prev4×maxerr8 ≈ act16×prev4 (scouted per image);
  grad729 contexts lose (python split-half + C ctx4 272,157/153,997).
  Sign-flip and bias offsets are ±small, scouted, sometimes win.
- Quantizing weights to Q6 grid ≈ neutral; Q8 kept. Ridge 10 > 30 > 300;
  ridge 3 mixed. Hybrid split 2 kept (1 loses, 3 mixed).

## Compat / robustness (compat.py)

- Merge3 files decode in candidate PASS (photo-ish/alpha-photo).
  Mode P hdr14 files do not decode in merge3 (rc0 garbage, hash
  mismatch — ship decoder with encoder, same class as VS2/J/cascade).
- Deterministic repeated encodes byte-identical. Truncation half/20B
  reject rc1, mid-stream bit-flip rc0 hash mismatch, no crashes.
  Decoder validates xf/regimes/dirsplit/ctx/signflip/feat2/const-mask/
  bias flag, weights-blob length, assign < Kc, nctx match.
- Plain (no HP_MERGE3) behavior: photo joins the default candidate set
  like flat2/gctx do in merge3; gate still applies. `HP_CAND=...`
  without `photo`, or `HP_PHOTO=0`, restores merge3 candidate set.

## Cost / integrator notes

- Encode CPU is the price: archive scouts 3–4 xf fits (3-pass) + finish
  variants + top-3 full encodes. Single-config isolation was ~4–15 s
  wall under heavy contention for 0.2–0.26MP; archive tournament rows
  42–165 s wall contended (merge3 archive itself was 126–178 s in its
  bench). Fast tier scouts 2 xf, 2 passes, K=32, top-1 finish.
  Decode ≈ 0.1–1.8 s wall contended on targets, integer-only.
- Candidate only; install/push still Joshua's go. Remaining gaps:
  alpha-photo +6.3% vs cjxl, footage-3 +1.4%. Next levers if pursued:
  fitted predictor inside G literal path / cascade host (LZ + fitted
  residuals, the photo-phone lesson), per-group RCT with shared
  weights, entropy-weighted (not MSE) fit, match/cache token layer
  in Mode P.
- Analysis scripts `analyze.py`/`analyze2.py` (entropy estimates that
  picked the design); bench data `iso*.jsonl`, `tourney.jsonl`.

## Reproduce

```sh
cd ~/workspace/holopress/work-photopred
python3 patch_photo.py
gcc -O3 -march=native -o hp6photo holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 bench.py tourney footage-1-crop512,footage-3-crop512,alpha-photo,photo-ish "merge3-fast;cand-fast" 2 tourney.jsonl
python3 bench.py tourney footage-1-crop512 "cand-archive" 1 tourney.jsonl
python3 bench.py only footage-1-crop512,alpha-photo "default" 2 iso.jsonl
python3 compat.py
```
