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

## Follow-up survey

These are published claims or measurements on the tuning split. They are not new held-out HoloPress results.

### JPEG XL modular mode

Lossless JPEG XL uses modular mode. Effort 9, the comparison setting, adds more reversible color transforms, more MA-tree properties, and more weighted-predictor parameters on top of effort 8. The MA tree chooses both the predictor and the entropy context. Predictors include clamped gradient, the weighted self-correcting predictor, and a fixed set of neighbor averages. There are 42 RCT variants: 7 transforms times 6 channel permutations. Residuals use hybrid unsigned integers and ANS, with LZ77 available at higher effort. JPEG XL uses static signaled histograms, not a continuously mixed context model.

Measured on the tuning split only, `cjxl -d 0`:

| File | HoloPress | e3 | e4 | e5 | e7 | e9 |
|---|---:|---:|---:|---:|---:|---:|
| kodak-01 | 465,611 | 496,291 | 489,289 | 488,775 | 469,919 | 461,741 |
| clic22-01 | 3,102,438 | 3,145,976 | 3,097,410 | 3,034,255 | 2,972,498 | 2,958,496 |

On `kodak-01`, this branch already beats JPEG XL through effort 7 and loses to effort 9 by 3,870 bytes. On `clic22-01`, it beats effort 3, loses to effort 4 by 5,028 bytes, and loses to effort 9 by 143,942 bytes. Effort 9 took 73.2 s on `clic22-01`. Effort 7 took 7.1 s and wrote 2,972,498 bytes, still 129,940 bytes smaller than HoloPress.

A full Mode G sweep on tuning `clic22-01` wrote 3,055,531 bytes in 286 s. That is between JPEG XL effort 4 and effort 5, and still 97,035 bytes behind effort 9.

### Local palette check

On tuning photos, a 32x32 local palette is rarely small. Median unique colors per tile: `clic22-01` 803, `kodak-01` 505, `kodak-08` 660. Tiles with at most 64 colors: 29 of 2,752 on `clic22-01`, 0 of 384 on `kodak-01`, 2 of 384 on `kodak-08`. Local palette is not the CLIC gap.

### Cheap previous-channel probe

A tuning-only entropy estimate of weighted-predictor residuals, not a compressed file:

| File | WP + previous residual | Plus previous channel | Current HoloPress file | JPEG XL e9 |
|---|---:|---:|---:|---:|
| kodak-01 | 505,794 | 503,984 | 465,611 | 461,741 |
| clic22-01 | 3,251,583 | 3,178,703 | 3,102,438 | 2,958,496 |
| clic22-00 | 3,832,515 | 3,635,340 | 3,483,337 | 3,107,999 |

Previous-channel context reduced the estimate by about 2% on `clic22-01` and 5% on `clic22-00`. The estimate still lost to the current HoloPress file on every tuning photo above. Held-out files were not encoded with this probe, because it did not beat the current codec on tuning images.

### Learned codecs

These numbers are from the papers. They were not reproduced here.

- DLPR, TPAMI 2024, reports 2.55 bits per subpixel on DIV2K and 2.86 on Kodak, against JPEG XL 2.79 and 2.87 in that table.
- A 2025 LLM residual model, arXiv 2502.16163, reports 2.29 bpsp on DIV2K and 2.83 on Kodak. The paper says training took 3 days on 4 A100 GPUs, and Kodak encode/decode for the 8B model is 21.12 s / 495.6 s.
- PerLIC, arXiv 2611.37389, November 2026, reports PerLIC-S 8.4% smaller than JPEG XL on 250 images, with decode about as fast as JPEG XL on eight AVX-512 cores. Encoding the adapted model takes 2.15 s per image on an H20 GPU. The paper evaluates 8-bit RGB only.

A learned codec is the only surveyed method with a published gain large enough to beat JPEG XL by more than the current 5.5% CLIC gap. It is not a small patch to this C codec. The practical classical target remains JPEG XL effort 7 to 9: learned MA trees, wider RCT search, and better hybrid-uint ANS. On the tuning CLIC file, reaching effort 7 would need about 4% fewer bytes than the current HoloPress file. Reaching effort 9 would need about 4.6% fewer bytes.

### Updated next direction

1. Build a photo mode whose MA tree can choose predictor and context, including weighted-predictor error and the previous channel. Measure it on tuning CLIC before any held-out run.
2. Search more than the current three color transforms.
3. Keep the short large-image path unless a slower search wins on tuning files by enough to justify the time.
4. Treat learned codecs as a separate decoder project. Do not quote their paper bitrates as HoloPress results.

## Neural photo mode

This is an independent implementation in the spirit of PerLIC (arXiv 2611.37389). PerLIC code is not public. This is not PerLIC, and it does not reproduce PerLIC's reported 8.4% gain.

- Decoder and encoder of the neural stream are integer C in `src/hp_neural.c`. The binary arithmetic coder, feature extractor, and logistic table are integer-only.
- The Python trainer is `tools/hp_neural_train.py`. It uses CUDA when `torch.cuda.is_available()`, otherwise CPU.
- `tools/hp_photo.py` encodes with the classical codec and the neural mode, verifies the neural stream with the C decoder, and keeps the smaller file. A neural file is prefixed with `HP10`. Older HP4–HP9 files still decode through the classical decoder.
- The base model was trained for 40 CPU steps on Kodak tuning images 01–04 only. Those images are from the Kodak unrestricted release. Held-out images were not used for training.
- This VM has no GPU: `nvidia-smi` is missing and `torch.cuda.is_available()` is false. Timings below are CPU timings.

Held-out neural results, opaque images only. Two held-out files with non-opaque alpha were not sent through the neural mode.

| Class | Classical HoloPress | Neural | Neural / classical |
|---|---:|---:|---:|
| Kodak photos | 5,202,701 | 18,286,203 | 3.515 |
| CLIC 2024 photos | 19,979,226 | 102,756,839 | 5.143 |
| Medical gray | 124,557 | 3,920,739 | 31.477 |
| Gradient | 113 | 482,145 | 4266.770 |

The neural mode won on 0 of 38 held-out files. The combined encoder therefore kept the classical size, 28,449,567 bytes, still 1.036 times JPEG XL 27,465,702. Neural held-out encode took 399.5 s and decode took 395.7 s on this CPU. Every opaque held-out neural stream round-tripped, and a flipped checksum was rejected.

A 15-step adapter fit on tuning `kodak-01` changed the neural size from 1,288,835 to 1,288,883. The float fit did not survive as a useful integer adapter.

### How to run on a GPU

```bash
# CUDA build of PyTorch matching the installed driver
pip install torch --index-url https://download.pytorch.org/whl/cu124
python3 -c "import torch; print(torch.cuda.is_available())"
cc -O3 -o hpneural src/hp_neural.c
cc -O3 -o holopress src/holopress6.c -lm -l:libzstd.so.1
python3 tools/hp_neural_train.py train --images path.rgba:W:H --steps 200 --out models/hp_neural_base.bin
python3 tools/hp_photo.py e W H --classical ./holopress --neural ./hpneural < image.rgba > image.hp
python3 tools/hp_photo.py d --classical ./holopress --neural ./hpneural < image.hp > image.rgba
```

Use only freely licensed training images, and keep the held-out set out of training and adapter tuning.

