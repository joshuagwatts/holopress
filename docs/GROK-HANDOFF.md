# Grok handoff

Branch: `cursor/close-jxl-image-gap-c353`. Pull request: https://github.com/joshuagwatts/holopress/pull/1. Not merged.

This note covers the Grok work on that branch. `main` has separate owner commits, including later lab candidates. Those are not part of this branch.

## Comparison setup

- Both codecs start from the same RGBA8 bytes.
- JPEG XL is `cjxl v0.13.0 -d 0 -e 9`, fed an 8-bit PNG written from that reference. A 16-bit PNG path would inflate the JPEG XL size.
- Both outputs are decoded back to RGBA8 and compared with the reference.
- Corpus: 72 images, 34 tuning and 38 held-out. Headline numbers are held-out.
- Kodak 01–12 are tuning, 13–24 are held-out. CLIC 2022 image-test samples are tuning. CLIC 2024 image-test samples are held-out.
- DIV2K was skipped because its page limits use to academic research. Tecnick was skipped because the zip is 536 MB and the license is CC BY-NC-SA. Some screenshot, pixel-art, scan, alpha, and edge cases are generated.

## Held-out result vs JPEG XL

| Class | HoloPress | JPEG XL | HP/JXL |
|---|---:|---:|---:|
| Kodak photos | 5,202,701 | 5,193,966 | 1.002 |
| CLIC 2024 photos | 19,979,226 | 18,929,202 | 1.055 |
| Large Kodak stitch | 1,562,917 | 1,658,075 | 0.943 |
| Rendered shaders | 439,904 | 449,789 | 0.978 |
| Screenshot | 196 | 322 | 0.609 |
| Scan/text | 3,321 | 3,665 | 0.906 |
| Pixel art | 1,074 | 1,250 | 0.859 |
| Alpha | 2,897 | 2,656 | 1.091 |
| Medical gray CT | 124,557 | 115,362 | 1.080 |
| Grayscale photo | 170,451 | 162,616 | 1.048 |
| Gradient | 113 | 325 | 0.348 |
| **Held-out total** | **28,449,567** | **27,465,702** | **1.036** |

Held-out round trips: 38/38. Every held-out output stayed within raw+10 bytes.

## Worst held-out files by ratio

| File | HoloPress | JPEG XL | Ratio | Byte gap |
|---|---:|---:|---:|---:|
| shader mirror | 70,278 | 62,319 | 1.128 | +7,959 |
| clic24-06 | 5,644,388 | 5,012,754 | 1.126 | +631,634 |
| alpha-hard | 2,897 | 2,656 | 1.091 | +241 |
| ct-2 | 58,747 | 54,021 | 1.087 | +4,726 |
| ct-1 | 65,810 | 61,341 | 1.073 | +4,469 |
| clic24-05 | 2,586,620 | 2,430,256 | 1.064 | +156,364 |
| clic24-02 | 2,043,070 | 1,920,739 | 1.064 | +122,331 |
| clic24-04 | 2,277,071 | 2,142,895 | 1.063 | +134,176 |
| clic24-01 | 2,279,724 | 2,148,896 | 1.061 | +130,828 |
| gray-kodim23 | 170,451 | 162,616 | 1.048 | +7,835 |

The largest byte loss is `clic24-06`, 631,634 bytes behind JPEG XL.

## What was added

- Weighted self-correcting predictor, used as an extra Mode G candidate. HP7 marks streams that need it.
- Compact palette mode for images with at most 256 colors.
- Decoder hardening: reject zero or huge dimensions, truncated entropy streams, out-of-range matches, and malformed rANS headers. Fuzz runs had no crashes.
- Images over 1 megapixel use a short path: D+, plane zstd, a short Mode G search, and palette. `HP_FULL=1` restores the full tournament.
- Smooth mode: clamped-gradient residuals, run-length coded, then zstd. Held-out `gradient-held` went from 988 to 113 bytes.
- Alpha split: if alpha varies, try opaque RGB plus a gray alpha image. Tuning `alpha-soft` went from 8,242 to 3,820. Held-out `alpha-hard` stayed 2,897.
- HP9 streams store a CRC32 of the decoded pixels. Older HP4–HP7 files still decode.
- `eg W H` reads 8-bit gray. `e16 W H` reads 16-bit RGBA. A small gray image and a small 16-bit image round-tripped. This is not a 16-bit JPEG XL corpus comparison.

## What failed

- A 4096-color palette lost to Mode G on the logo, alpha, and shader files, and was reverted.
- A weighted-predictor modular coder lost to the existing modes on tuning files, including `kodak-01` 498,822 vs 465,611 and `ct-0` 48,140 vs 42,730. It is off unless `HP_MODULAR=1`.
- Order-0 weighted-predictor residuals on tuning CLIC were larger than the current HoloPress files.
- A medium Mode G search matched the full sweep on tuning `clic22-01` at 3,055,531 bytes, still behind JPEG XL 2,958,496, and made large-image encode much slower. The default stayed on the short search.
- Medical, grayscale, CLIC, and held-out alpha sizes did not close.

## Recommended next direction

The remaining byte gap is high-resolution photos. On tuning `clic22-01`, HoloPress wrote 3,102,438 bytes and JPEG XL e9 wrote 2,958,496. JPEG XL e3 on that same file wrote 3,145,976, so this branch already beats the low-effort modular path and still loses to effort 9.

The useful next step is a photo path closer to JPEG XL effort 9: a learned MA tree that picks both predictor and context, a wider RCT search, and hybrid-uint ANS with per-context split settings. A cheap weighted-predictor pass is not enough. Learned lossless codecs report larger gains than JPEG XL, but they need trained models and are a separate project from this C codec.

Research notes from the follow-up survey are added below when that survey is done.
