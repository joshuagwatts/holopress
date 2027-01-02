# Broad lossless benchmark

Date: 2026-12-31. Codec: `src/holopress6.c` on branch `cursor/close-jxl-image-gap-c353`.
Rival: `cjxl v0.13.0 -d 0 -e 9`, fed an 8-bit PNG written from the same RGBA8 reference.
Both sides were decoded back to RGBA8 and compared byte-for-byte with the reference.

## Corpus

72 images, 34 tuning and 38 held-out. Reported class totals below are held-out unless noted.

| Class | Source | License / note |
|---|---|---|
| Kodak photos | kodim01–24 from r0k.us | Kodak unrestricted release. 01–12 tune, 13–24 held-out |
| Large photos | CLIC 2022 image test (8) and CLIC 2024 image test (8) | Unsplash license, as stated by CLIC. 2022 tune, 2024 held-out |
| Large stitch | Kodak kodim01–04, nearest-neighbor x2, 3072x2048 | Derived from Kodak |
| Medical gray | NIH Visible Human sample CT PNGs, 512x512, stored as replicated gray RGBA | NLM public sample data |
| Rendered | Owner shader stills from the previous bench, plus `sample` | Repo / owner sources |
| Screenshots, scans, pixel art, icons, alpha, grain, noise, gradients, tiny, solid, odd sizes | Generated for this bench | Not a substitute for a photographed screenshot corpus |
| 16-bit | A 64x80 gray ramp was generated | Not encoded. This CLI is 8-bit RGBA only |

Not included, and why:

- DIV2K: the ETH page says the set is for academic research only.
- Tecnick TESTIMAGES: the public zip is 536 MB and the set is CC BY-NC-SA 4.0. Not downloaded.
- Kenney pixel-art packs: the download returned HTTP 403. Pixel-art and icon cases are generated.

## Held-out result vs JPEG XL

Held-out total: HoloPress 28,450,442 bytes, JPEG XL 27,465,702 bytes, ratio 1.036.
All 72 files round-tripped on both codecs. All 72 HoloPress outputs were at most raw+10 bytes.

| Class | n | HoloPress | JPEG XL | HP/JXL |
|---|---:|---:|---:|---:|
| photo (Kodak held-out) | 12 | 5,202,701 | 5,193,966 | 1.002 |
| photo-large (CLIC 2024) | 8 | 19,979,226 | 18,929,202 | 1.055 |
| large stitch | 1 | 1,562,917 | 1,658,075 | 0.943 |
| rendered | 4 | 439,904 | 449,789 | 0.978 |
| screenshot | 1 | 196 | 322 | 0.609 |
| scan-text | 1 | 3,321 | 3,665 | 0.906 |
| pixel-art | 1 | 1,074 | 1,250 | 0.859 |
| icon | 1 | 277 | 282 | 0.982 |
| alpha | 1 | 2,897 | 2,656 | 1.091 |
| medical-gray | 2 | 124,557 | 115,362 | 1.080 |
| grayscale photo | 1 | 170,451 | 162,616 | 1.048 |
| grain | 1 | 888,535 | 871,326 | 1.020 |
| noise | 1 | 73,354 | 76,803 | 0.955 |
| gradient | 1 | 988 | 325 | 3.040 |
| edge (tiny / solid) | 2 | 44 | 63 | 0.698 |

Tuning totals, not used as the headline: HoloPress 31,249,941, JPEG XL 29,926,105, ratio 1.044.
Kodak tuning was 4,901,362 vs 4,966,030 (ratio 0.987).

## Worst 10 files by size ratio

Ratio is a bad ranking for tiny files. The byte gap is listed too.

| File | Split | HoloPress | JPEG XL | Ratio | Byte gap |
|---|---|---:|---:|---:|---:|
| gradient-held | held-out | 988 | 325 | 3.040 | +663 |
| gradient-odd | tune | 994 | 426 | 2.333 | +568 |
| logo | tune | 1,775 | 1,011 | 1.756 | +764 |
| alpha-soft | tune | 8,242 | 4,745 | 1.737 | +3,497 |
| shader-cathedral-nave-mirror | held-out | 70,278 | 62,319 | 1.128 | +7,959 |
| clic24-06 | held-out | 5,644,388 | 5,012,754 | 1.126 | +631,634 |
| ct-0 | tune | 42,730 | 37,993 | 1.125 | +4,737 |
| clic22-00 | tune | 3,483,337 | 3,107,999 | 1.121 | +375,338 |
| alpha-hard | held-out | 2,897 | 2,656 | 1.091 | +241 |
| ct-2 | held-out | 58,747 | 54,021 | 1.087 | +4,726 |

The largest byte losses are CLIC photos. `clic24-06` alone is 631,634 bytes behind JPEG XL.

## Speed

Held-out HoloPress encode 1,116.6 s, decode 12.0 s. Held-out JPEG XL encode 785.8 s.
Images over 1 megapixel use a shorter path: D+, plane zstd, a 4-iteration Mode G search, and palette. `HP_FULL=1` restores the full tournament. On `clic22-00`, the full tournament took 406 s and wrote 3,383,766 bytes. The short path took 27 s and wrote 3,483,337 bytes. JPEG XL wrote 3,107,999 bytes in about 48 s on the earlier timing of a different CLIC file; this bench did not retime every JPEG XL encode after the large-image change.

## What changed

- Decoder rejects empty or huge dimensions, truncated entropy streams, out-of-range matches, and malformed rANS headers. A 42-case fuzz run had 0 crashes and 0 timeouts. Some bit-flipped streams still decode to a different image, because the format has no checksum.
- Output stays within raw+10 bytes on every corpus file. Noise can select the stored fallback.
- Large images no longer spend about 7 minutes in the full Mode G sweep. The short Mode G search recovered part of the D+-only loss. `large-kodak-stitch` moved from 1,692,070 to 1,562,917 and now beats JPEG XL.

## What did not close the gap

- A 4096-color palette was tried and reverted. It lost to Mode G on the logo, alpha, and shader files that have more than 256 colors.
- Smooth gradients are 2–3x JPEG XL, but the absolute gap is under 700 bytes.
- CLIC photos remain about 5.5% behind on the held-out set. Full Mode G on `clic22-00` was still 8.9% behind JPEG XL.

## Next steps

1. A real modular photo path for 2K images: stronger weighted prediction, MA-style context trees, and local palettes, measured on held-out CLIC.
2. Alpha and >256-color graphics, where JPEG XL is still well ahead on small files.
3. A checksum or stricter end-of-stream check, so corrupt files fail instead of decoding to the wrong pixels.
4. Native 16-bit, if the owner wants that format. It is not in this CLI.

# Follow-up, same held-out set

Tuning stayed on the tuning split. Held-out files were only measured after the changes.

## Held-out before vs after

| Class | Before | After | JPEG XL | Before/JXL | After/JXL |
|---|---:|---:|---:|---:|---:|
| Kodak photos | 5,202,701 | 5,202,701 | 5,193,966 | 1.002 | 1.002 |
| CLIC 2024 photos | 19,979,226 | 19,979,226 | 18,929,202 | 1.055 | 1.055 |
| Large stitch | 1,562,917 | 1,562,917 | 1,658,075 | 0.943 | 0.943 |
| Rendered | 439,904 | 439,904 | 449,789 | 0.978 | 0.978 |
| Screenshot | 196 | 196 | 322 | 0.609 | 0.609 |
| Scan/text | 3,321 | 3,321 | 3,665 | 0.906 | 0.906 |
| Pixel art | 1,074 | 1,074 | 1,250 | 0.859 | 0.859 |
| Alpha | 2,897 | 2,897 | 2,656 | 1.091 | 1.091 |
| Medical gray | 124,557 | 124,557 | 115,362 | 1.080 | 1.080 |
| Grayscale photo | 170,451 | 170,451 | 162,616 | 1.048 | 1.048 |
| Gradient | 988 | 113 | 325 | 3.040 | 0.348 |
| **Held-out total** | **28,450,442** | **28,449,567** | **27,465,702** | **1.036** | **1.036** |

The held-out total barely moves because the gradient file is tiny. The gradient class now beats JPEG XL. CLIC, medical, grayscale, and held-out alpha are unchanged.

### Worst 10 held-out files by ratio, before

| File | Before | JPEG XL | Ratio |
|---|---:|---:|---:|
| gradient-held | 988 | 325 | 3.040 |
| shader mirror | 70,278 | 62,319 | 1.128 |
| clic24-06 | 5,644,388 | 5,012,754 | 1.126 |
| alpha-hard | 2,897 | 2,656 | 1.091 |
| ct-2 | 58,747 | 54,021 | 1.087 |
| ct-1 | 65,810 | 61,341 | 1.073 |
| clic24-05 | 2,586,620 | 2,430,256 | 1.064 |
| clic24-02 | 2,043,070 | 1,920,739 | 1.064 |
| clic24-04 | 2,277,071 | 2,142,895 | 1.063 |
| clic24-01 | 2,279,724 | 2,148,896 | 1.061 |

### Worst 10 held-out files by ratio, after

| File | After | JPEG XL | Ratio | Byte gap |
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

## What changed

- Smooth mode: clamped-gradient residuals, run-length coded, then zstd. Tuning `gradient-odd` went from 994 to 110 bytes. Held-out `gradient-held` went from 988 to 113, against JPEG XL 325. Both round-trip.
- Alpha split: if alpha varies, encode opaque RGB and a gray alpha image separately. Tuning `alpha-soft` went from 8,242 to 3,820, against JPEG XL 4,745. Held-out `alpha-hard` stayed 2,897, still behind JPEG XL 2,656. The split did not win on that file.
- HP9 streams carry a CRC32 of the decoded pixels. A flipped checksum is rejected. Older HP4–HP7 files still decode. The decoder still has no checksum on those older streams.
- `eg W H` reads 8-bit gray and expands it to RGBA. `e16 W H` reads 16-bit RGBA, encodes high and low bytes separately, and `d` writes 16-bit samples back. A 10x12 random 16-bit image and a 3x2 gray image round-tripped. This is not a 16-bit corpus bench against JPEG XL.

## What failed

- A WP + context modular coder was implemented and left behind `HP_MODULAR=1`. On tuning files it lost to the existing modes: `kodak-01` 498,822 vs 465,611, `ct-0` 48,140 vs 42,730, `alpha-soft` 9,652 vs 8,242.
- Order-0 WP residuals on tuning CLIC were larger than the current HoloPress files, so WP alone does not close the photo gap.
- A medium Mode G search on tuning `clic22-01` matched the full sweep, 3,055,531 bytes, in 68 s. JPEG XL e9 was 2,958,496. Held-out CLIC gained about 36 KB with that search, and encode rose from about 23 s to about 68 s on `clic24-06`. The default stayed on the short search.
- Medical and grayscale held-out files did not move. `ct-0` stayed 42,730 against JPEG XL 37,993.

## Speed and checks

- Held-out round trips: 38/38 after the change. Every held-out output stayed within raw+10 bytes.
- Fuzz: 69 cases, 0 crashes. Three older streams still decoded after a header flip that did not change the pixels. HP9 checksum failures were rejected.
- `clic24-06` encode was 24.4 s on the kept short path. JPEG XL e9 on tuning `clic22-01` was 74.2 s.
