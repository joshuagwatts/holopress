# Fund5 color-manifold oracle — KILL (general stage); cathedral exception already owned by palette/MTF

Creator: Joshua Garrett Watts / Holowatts. Lab only, no install/site/push.
Code: `oracle2.py`, data: `results2.json` / `rows2.jsonl`, logs `run2.log`,
`run2b.log`, `ctx.log`.

## Gate (pre-committed)
KEEP iff best manifold variant is ≥0.50% below best(subtract-green, YCoCg-R)
on held-out aggregate (all side info charged) AND ≥0.30% below matched
random-rotation/coefficient control. **Result: FAIL by a wide margin.**
Held-out ALL: best manifold (lin-img) 8.574 bpp vs subtract-green 8.460 bpp
= **+1.35% worse**. Random controls are far worse (randlin 11.71,
randline 12.81), so manifold signal is real where present — it just does not
beat the standard integer decorrelations once spatial prediction is in.

## Method
Corpus 36 items / 13.63 Mpx, RGB only: Kodak 24 + photo-ish + footage crop
(photo, 26), cathedral 6, flat-art-1 / screenshot-1 center crop 1080×1024 /
gradient / flat-shapes (flat, 4). Bits = MED-residual order-0 entropy per
stream (assignment maps: H(c|left,up) in-sample, cross-entropy held-out);
ideal arithmetic coding assumed for every variant equally. ALL side info
charged: lin coeffs 12 B/image or /tile, cluster lines 12 B/cluster,
palette 3 B/center, PCA basis+mean 24 B. Held-out: checkerboard 64px tiles,
fit on train tiles, cross-entropy on test tiles, full side info charged to
the test half (conservative). Plus Kodak split-half (fit 12 images, test 12).
Mild pro-manifold leaks, noted: lin channel order picked in-sample for the
held-out rows; in-sample assignment context entropy. Both favor manifold;
it still loses.

Exact constructions only (hash-verified, below):
- **lin-img / lin-tile64/128**: sequential conditional regression lifting
  (generalized subtract-green; order oracle-picked of 6 for lin-img, fixed
  G,R,B per tile), coeffs quantized /256. This is the fair exact form of a
  PCA/manifold rotation — see lattice tax below.
- **line-clust8/16**: k-means color clusters, per-cluster PCA line, dominant
  channel = manifold coordinate t, other two channels predicted from line
  slope. Assignment + t + 2 residuals all charged.
- **palette64/256**: k-means palette curve samples, assignment + residual RGB.
- Controls: subtract-green, YCoCg-R, randlin (same #coeffs, random),
  randline (same assignments, shuffled/sign-flipped slopes), shuffled-colors
  subset, pca-naive (rotation + correction stream, diagnostic).

## Numbers (bpp, in-sample / held-out)
| variant | photo (26) | cathedral (6) | flat (4) | ALL (36) |
|---|---:|---:|---:|---:|
| subtract-green | 10.194 / 10.186 | 9.503 / 9.589 | 2.412 / 2.382 | 8.466 / 8.460 |
| YCoCg-R | 10.249 / 10.242 | 9.316 / 9.405 | 2.516 / 2.488 | 8.518 / 8.513 |
| lin-img | 10.583 / 10.560 | **6.808 / 6.541** | 2.491 / 2.454 | 8.612 / 8.574 |
| lin-tile64 | 11.024 / — | **6.438 / —** | 2.587 / — | 8.932 / — |
| line-clust8 | 14.128 / 14.302 | 7.007 / 7.063 | 3.038 / 2.980 | 11.316 / 11.436 |
| line-clust16 | 14.655 / 14.786 | 7.171 / 7.252 | 3.127 / 3.040 | 11.727 / 11.811 |
| palette64 | 14.184 / 14.408 | 7.728 / 8.340 | 4.268 / 4.179 | 11.664 / 11.845 |
| palette256 | 12.932 / — | **5.012 / —** | 3.749 / — | 10.488 / — |
| randlin-img | 13.980 / 14.058 | 10.609 / 11.012 | 3.938 / 4.030 | 11.609 / 11.710 |
| randline-clust8 | 15.512 / 15.684 | 10.199 / 9.652 | 4.503 / 4.028 | 12.821 / 12.814 |
| pca-naive | 12.285 / — | 8.329 / — | 3.578 / — | 10.170 / — |

Kodak split-half held-out images (global fit, 12 test): subtract-green
10.759, YCoCg-R 10.828, lin-global 11.467 (+6.6% vs sg), line8-global
16.289, palette64-global 16.134 bpp.

## Why it dies
1. **Photo/flat: spatial interaction reverses the color gain.** Shuffled
   colors (spatial destroyed, color distribution kept): lin beats
   subtract-green on every Kodak sample (e.g. kodim01 19.14 vs 20.01 bpp) —
   pure color decorrelation is real. With spatial MED prediction restored,
   lin loses by +0.39 bpp photo (+3.8%): regression residuals
   (R − a·G, a≠1) carry scaled copies of the predictor channel's spatial
   structure and are less spatially predictable than R−G. Subtract-green's
   unit coefficients are not a compromise; they are what makes the residual
   spatially smooth.
2. **Cluster-line / palette-curve: assignment + residual-boundary cost
   swamps the manifold.** line-clust8 assignment alone is 0.80 bpp photo /
   0.69 cathedral / 0.29 flat (context-coded), and residual maps jump at
   cluster boundaries, wrecking MED prediction. K=16 worse than K=8 on
   photo. Palette64/256 same failure on photo/flat.
3. **Integer-lattice tax kills naive rotation.** PCA coordinates rounded to
   a rotated lattice need a correction stream: 1.43 bpp photo, 1.42
   cathedral (pca-naive 12.28 vs lin 10.58 photo). Any manifold stage must
   be lifting/predictive form, which is exactly what lin/line tested.
4. **Gradient-context check** (ctx.log, 4 Kodak + 4 cathedral): context
   conditioning shrinks all variants but does not change ranking — photo
   lin_ctx 11.07 vs YCoCg_ctx 10.60; cathedral lin_ctx 5.73 vs 7.70.

## Cathedral exception — real, but already owned
Cathedral lin-tile64 6.44 / palette256 5.01 vs YCoCg-R 9.32 bpp is a genuine
1-D color curve (G≈0.83·R, B≈0.45·G; H(G|R)=0.58–0.78 bits). But these
images have only **1,116–1,519 unique colors** — inside the host's existing
palette/MTF mechanism (pal4096 lane cap 4096), and merge14 archive already
codes cathedral six at 344,380 B = 3.54 bpp, far below every oracle variant
here (best 5.01). The oracle gain is against a weak MED+order-0 baseline,
not evidence of headroom vs the host. No new mechanism justified; if
anything, this confirms palette/MTF is the right cathedral color tool.

## Roundtrip (SHA-256 exact RGB)
8/8 items × 5 constructions (subtract-green, YCoCg-R, lin-img, line-clust8,
palette64) decode hash-exact: kodim01 a002107433535944…, kodim08
889c3740e4ed54ca…, kodim23 81992a83592267e6…, cathedral-nave-helix
7cdba8bcb2213fbc…, cathedral-nave-mirror 1df06dc975d876d2…, flat-art-1
24f589783a49cf4e…, screenshot-1-crop 4a6535f94fc96147…, gradient
d3614173f4a1496c… (full SHAs in results2.json).

## Verdict
**KILL** color-manifold coordinate+residual as a general stage (per-image,
per-tile, per-cluster, palette-curve all tested with side info charged,
held-out tiles and images, matched random controls). Do not spend a host
trial on regression-coefficient color transforms for photo/flat; the
colorres lane's fixed integer transforms (subtract-green family) sit at the
right point. Cathedral-class curve structure is palette territory and
already captured. Reopen only if a construction preserves unit-coefficient
spatial smoothness while adapting (e.g. slope restricted to {0,½,1} chosen
per tile — not tested here, expected gain bounded by lin's shuffled-color
margin minus spatial tax, i.e. small).
