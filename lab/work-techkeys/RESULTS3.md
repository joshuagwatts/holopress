# Lane C — grain strength sweep + alpha options (beautiful tier)

Creator: Joshua Garrett Watts / Holowatts. Candidate/lab only, no
install, no site, no push. Every row is **visually lossless, NOT
lossless**. Exact tiers untouched; harness defaults unchanged (new
tiers are opt-in only). Bench: `lane_c_bench.py`, raw rows
`bench-lane-c-results.json` (encodes deleted after measuring).
Extends RESULTS2.md — rows marked † are RESULTS2 baselines, same
sources/metrics. Encode seconds were measured on a shared VM under
parallel load: relative order within a section is meaningful,
absolute seconds are inflated (one OOM kill mid-run; bench resumed).

Sources: footage 3840×2160 HLG 60fps 12f (x264 tonemapped SDR,
x265/AV1 HLG 10-bit — x264 is a different domain); alpha 1920×1080
ProRes4444 24f (alpha avg ~41/255, hidden RGB near black);
real-frames 4-frame PNG sequences (distinct stills, intra-heavy,
NOT comparable to the clips). Alpha metric: alpha-plane PSNR +
composite-over-black AND over-white PSNR/SSIM (white exposes matte
error that black hides). PSNR/SSIM vs the grainy source penalizes
grain synthesis by construction — synthesized grain is not the old
grain pixelwise; the look is Joshua's eye call.

## Footage grain strength

### AV1 film-grain level (CRF24 preset8; grain 0/16 †)

| grain | bytes | vs grain 0 | PSNR y | SSIM Y | enc s |
|---|---|---|---|---|---|
| 0 † | 5,786,668 | — | 39.84 | 0.9933 | 68 |
| 4 | 5,746,103 | −0.7% | 39.74 | 0.9931 | 107 |
| 8 | 5,688,848 | −1.7% | 39.47 | 0.9926 | 111 |
| 16 † | 5,530,166 | −4.4% | 38.63 | 0.9909 | 67 |
| 32 | 5,266,137 | −9.0% | 36.66 | 0.9855 | 93 |
| 50 | 4,994,826 | −13.7% | 34.90 | 0.9780 | 92 |
| 16, denoise=0 | 5,787,962 | 0.0% | 39.32 | 0.9921 | 94 |

- Saving scales with level, metric falls off a cliff past 16
  (SSIM Y 0.978 at 50 — synthesized grain far stronger than source).
  **Knee is 8–16.** Grain 8 added as opt-in `hq-av1-grain-light`.
- **The saving comes from `film-grain-denoise=1`, not synthesis
  alone**: grain16 with denoise=0 costs the same bytes as no grain
  (encoder still codes the real grain, then adds synthesized grain
  on top). Never ship film-grain without denoise.

### x264 psy-rd / aq / tune grain (CRF16 slow tonemapped; baseline †)

| variant | bytes | vs base | PSNR y | SSIM Y | enc s |
|---|---|---|---|---|---|
| baseline † | 6,875,374 | — | 38.57 | 0.9920 | 69 |
| psy-rd 0:0 | 6,523,396 | −5.1% | 38.62 | 0.9921 | 69 |
| psy-rd 1.5:0.25 | 7,226,123 | +5.1% | 38.45 | 0.9919 | 66 |
| aq-mode 0 | 10,304,542 | +49.9% | 41.48 | 0.9948 | 78 |
| aq-mode 3 | 6,132,133 | −10.8% | 37.49 | 0.9909 | 64 |
| tune grain † | 11,977,388 | +74.2% | 42.08 | 0.9960 | 80 |
| CRF20 plain | 4,258,292 | −38.1% | 35.48 | 0.9843 | 26 |
| CRF20 tune grain | 7,527,487 | +9.5% | 38.96 | 0.9922 | 76 |

- **psy-rd off is −5.1% bytes at equal-or-better metric** on this
  footage. psy-rd exists for perceived texture, so this is an eye
  call, but there is no metric cost to turning it off here.
- aq-mode is a quality/size dial, not a win: aq0 buys +2.9 dB for
  +50% bytes; aq3 sells −1.1 dB for −10.8%.
- Tune grain at CRF20 ≈ plain CRF16 quality (38.96 vs 38.57) at
  +9.5% bytes — grain preservation costs size at every CRF; only
  worth it if the eye says plain CRF16 grain looks wrong.

### x265 psy-rd / aq (CRF20 medium; baseline †)

| variant | bytes | vs base | PSNR y | SSIM Y | enc s |
|---|---|---|---|---|---|
| baseline † | 4,902,563 | — | 38.51 | 0.9917 | 44 |
| psy-rd=0 | 4,807,038 | −1.9% | 38.49 | 0.9917 | 251* |
| psy-rd=2.5 | 4,927,797 | +0.5% | 38.50 | 0.9917 | 170* |
| aq-mode=0 | 5,250,623 | +7.1% | 39.02 | 0.9916 | 95 |
| aq-mode=3 | 4,871,527 | −0.6% | 38.44 | 0.9918 | 90 |
| aq-mode=4 | 3,269,681 | −33.3% | 35.59 | 0.9849 | 74 |

*enc s inflated by shared-VM load/OOM restart, ignore absolutes.

- x265 defaults are already at the knee: psy-rd/aq tweaks move
  ≤2% bytes at equal metric. aq-mode=4 is just ≈ +4 CRF
  (same point as CRF24 †: 3,203,558 / 35.53) — a relabel, not a win.
  Nothing adopted for x265.

## Alpha options (24f; comp = composite PSNR/SSIM)

### VP9 alpha CRF sweep (12/18/24 †) + speed knob

| variant | bytes | alpha PSNR | compB | compB SSIM | compW | enc s |
|---|---|---|---|---|---|---|
| CRF6 | 2,069,711 | 61.16 | 55.75 | 0.99917 | 55.55 | 38 |
| CRF12 † | 1,363,801 | 57.33 | 54.87 | 0.99904 | — | 30 |
| CRF18 † (default) | 1,055,293 | 54.91 | 53.99 | 0.99889 | — | 28 |
| CRF24 † | 861,701 | 53.12 | 53.17 | 0.99873 | — | 28 |
| CRF30 | 650,381 | 50.67 | 51.85 | 0.99840 | 51.13 | 61 |
| CRF36 | 473,251 | 48.17 | 50.22 | 0.99788 | 49.36 | 65 |
| CRF18 cpu-used 2 | 1,114,574 | 54.38 | 53.81 | 0.99886 | 53.31 | 45 |
| CRF18 cpu-used 4 | 1,233,364 | 53.99 | 53.64 | 0.99882 | 53.10 | 45 |

- **CRF30 is the small native-alpha tier**: −38% vs CRF18, compB
  still 51.85. Added opt-in as `hq-alpha-vp9-small`; CRF18 stays
  default. CRF36 (−55%, compB 50.22) is the floor before matte
  error shows on white (compW 49.36).
- cpu-used 2/4 cost +5.6%/+16.9% bytes for −0.2/−0.35 dB; encode
  time inconclusive under shared load. Not adopted.

### Stacked alpha (color top + matte bottom, NOT native alpha)

| variant | bytes | alpha PSNR | compB | compB SSIM | compW | enc s |
|---|---|---|---|---|---|---|
| x264 CRF12 | 1,128,671 | 52.82 | 54.18 | 0.99894 | 53.34 | 27 |
| x264 CRF16 † | 781,523 | 49.61 | 52.60 | 0.99866 | — | 20 |
| x264 CRF20 | 541,002 | 46.55 | 50.62 | 0.99818 | 49.26 | 20 |
| x264 CRF24 | 374,804 | 43.54 | 48.41 | 0.99736 | 46.79 | 17 |
| x265 CRF16 | 1,099,934 | 51.66 | 52.71 | 0.99889 | 53.57 | 82 |
| x265 CRF20 † | 772,699 | 49.38 | 51.52 | 0.99853 | — | 92 |
| x265 CRF24 | 529,437 | 46.80 | 49.86 | 0.99790 | 49.41 | 87 |
| AV1 CRF20 p8 | 972,625 | 50.63 | 52.32 | 0.99873 | 52.80 | 39 |
| AV1 CRF24 p8 | 796,679 | 49.66 | 51.78 | 0.99855 | 51.86 | 37 |
| AV1 CRF28 p8 | 604,873 | 48.39 | 50.87 | 0.99824 | 50.69 | 42 |
| premul x264 CRF16 | 715,905 | 49.65 | 52.26 | 0.99852 | 49.00 | 18 |
| premul x264 CRF20 | 487,643 | 46.59 | 49.87 | 0.99782 | 47.08 | 10 |
| side-by-side x264 CRF16 | 786,954 | 49.67 | 52.60 | 0.99867 | 51.50 | 18 |

- Stacked AV1 CRF24 ≈ stacked x264 CRF16 bytes, alpha equal,
  compB −0.8 dB, compW better (51.86 vs ~51.5 side-by-side proxy).
  No size win, worse player compatibility than x264 MP4 — added
  opt-in `hq-alpha-stacked-av1` for AV1 pipelines only.
- Stacked x265: best compW at CRF16 (53.57) but 4× x264 encode
  time and no compB win. Not adopted.
- **Premultiplied stacked saves ~9% bytes** (715,905 vs 781,523)
  with compB nearly held (52.26) but compW drops to 49.00 —
  matte error lands directly on light backgrounds. Black-bg-only
  trick; not added as a tier (needs premul-aware unstack math).
- Side-by-side = stacked within noise; stacked keeps native width.

### Alpha bitrate split (two-stream x264: color track + matte track)

| color/matte CRF | total bytes | color B | matte B | matte % | alpha PSNR | compB | compW | enc s |
|---|---|---|---|---|---|---|---|---|
| 16/12 | 900,185 | 479,835 | 418,122 | 47% | 52.82 | 52.41 | 51.84 | 15 |
| 16/20 | 692,114 | 479,835 | 210,051 | 30% | 46.58 | 51.48 | 49.87 | 15 |
| 16/28 | 583,859 | 479,835 | 101,796 | 18% | 40.71 | 49.19 | 46.10 | 14 |
| 16/36 | 534,800 | 479,835 | 52,737 | 10% | 35.66 | 45.77 | 41.73 | 12 |
| 20/16 | 630,842 | 330,019 | 298,595 | 47% | 49.70 | 50.71 | 49.97 | 16 |
| 12/24 | 856,274 | 707,974 | 146,072 | 17% | 43.56 | 51.19 | 16 |
| 20/28 | 434,043 | 330,019 | 101,796 | 24% | 40.71 | 48.44 | 45.71 | 10 |

- Matte is ~half the bytes when coded at color quality; alpha
  PSNR is the expensive part, composites tolerate matte CRF20–28.
- Balanced split beats color-heavy: 20/16 (630,842, alpha 49.70,
  compW 49.97) dominates 16/20 (692,114, alpha 46.58) on size,
  alpha and compW. Color-heavy 12/24 is dominated everywhere.
- But single-stream stacked shares bits adaptively and still wins:
  stacked x264 CRF20 is 541,002/compB 50.62 vs split 20/16
  630,842/compB 50.71. And VP9 CRF30 (650,381, compB 51.85,
  native alpha) dominates every split row near its size.
  Split is only for pipelines that must have separate tracks.

## Real-frames stills (4f sequences, intra-heavy)

| variant | bytes | PSNR y / alpha | SSIM Y / compB | compW | enc s |
|---|---|---|---|---|---|
| rf VP9 alpha CRF18 | 265,019 | a 54.83 | compB 54.34 | 53.81 | 7 |
| rf VP9 alpha CRF30 | 171,994 | a 50.76 | compB 52.22 | 51.46 | 6 |
| rf stacked x264 CRF16 | 188,796 | a 49.51 | compB 52.74 | 51.56 | 3 |
| rf stacked AV1 CRF24 | 176,651 | a 50.18 | compB 52.33 | 52.53 | 11 |
| rf AV1 grain 0 | 2,950,815 | 43.43 | 0.9896 | — | 66 |
| rf AV1 grain 8 | 2,907,969 | 43.03 | 0.9886 | — | 70 |
| rf AV1 grain 32 | 2,652,544 | 39.74 | 0.9792 | — | 64 |
| rf x264 CRF16 plain | 3,955,866 | 42.55 | 0.9906 | — | 40 |
| rf x264 CRF16 tune grain | 5,561,728 | 45.72 | 0.9939 | — | 25 |

Same shapes as the clips: VP9 CRF30 −35% at compB 52.22, AV1 grain
8 −1.5% / grain 32 −10.1% with metric cliff, tune grain +41% bytes.

## Metric traps found (new)

1. ffmpeg `unpremultiply` reconstruction is broken in this build:
   no-codec premultiply→unpremultiply roundtrip scored comp PSNR
   32. Premul rows here use direct composite math instead
   (black = top half; white = clip(top + 255 − matte)).
2. `geq` expression output **wraps** past 255 instead of clipping
   (260 → 4): unclipped comp-white faked 24.9 dB vs true 47.4 dB.
   Always `min(255,…)` in geq composite math.

## Harness changes (opt-in only, defaults unchanged)

- `hq-av1-grain-light` — SVT-AV1 CRF24 p6 film-grain=8 + denoise.
- `hq-alpha-vp9-small` — VP9 alpha CRF30 (−38% vs CRF18 default).
- `hq-alpha-stacked-av1` — stacked-alpha AV1 CRF24 p8, unstack metric.
- Not adopted: premul stacked (white-bg penalty), split tracks
  (dominated), x265 psy/aq (defaults at knee), VP9 cpu-used,
  grain ≥32, x264 aq/psy changes (eye call, defaults kept).

## Next (Joshua's eye)

Grain 8 vs 16 vs none on his footage; x264 psy-rd off (−5% bytes,
metric-equal) vs default texture; VP9 CRF30 vs CRF18 in his
playback path. Defaults stay until he judges.

Verified through harness on alpha clip (24f): `hq-alpha-vp9-small`
650,398 B, `hq-alpha-stacked-av1` 796,679 B (byte-identical to bench,
alpha PSNR 49.66 in harness metric), `hq-av1-grain-light` encodes
clean (297,444 B on alpha clip; footage grain numbers above).
