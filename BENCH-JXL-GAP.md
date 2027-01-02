# JPEG XL gap check (2026-12-31)

Creator context: Joshua Garrett Watts / Holowatts. This note records a
fresh, hash-verified measurement. It does **not** replace the original
`hpbench.py` corpus, which is not in this repository.

## What could not be reproduced

The published repo has `src/holopress6.c`, `REPORT.md`, `BENCH.md`, and
`data.json`, but not `hpbench.py`, the synthetic generators, the original
480x270 cathedral previews, the real alpha/footage frames, or the Drive
corpus. Byte-for-byte claims from those sets therefore cannot be
re-measured here.

Claims that stay **unverified on this VM**:

- README: transparent-frame class +3.9% behind JPEG XL; grain-frame class
  +5.9% behind JPEG XL.
- `data.json` archive-tier wins vs JPEG XL on the 8 real frames.
- The original synthetic14 / cathedral-six byte counts.

Also found: `src/holopress6.c` on `main` was the older 120094-byte source.
The download zip already contained Mode D+. This branch starts from the
zip source, then adds the HP7 changes below.

## Fair comparison used here

- JPEG XL: static `cjxl v0.13.0 5a7da83`, flags `-d 0 -e 9`.
- Input to `cjxl`: 8-bit PNG written from the same RGBA8 reference
  HoloPress encodes. This avoids the 16-bit inflation trap in `BENCH.md`.
- Decode: `djxl` back to PNG, convert to RGBA8, SHA-256 against the
  reference. HoloPress decode is compared the same way.
- Both sides passed on every row below.
- Ubuntu `cjxl` 0.7.0 was **not** used. ffmpeg JPEG XL was **not** used.

Stand-in corpus, labeled as such:

- synthetic generators written for this run (not the missing `bench6.py`
  seeds)
- six cathedral shader stills rendered at 480x270, `iTime=2`
- three 480x270 cathedral JPEGs from `assets/`, decoded to RGBA
- Kodak kodim01-08, 19, 23
- two grainy Kodak variants
- logo, UI flat, screenshot-like image, holopress-test `sample.png`

Tune vs held-out is marked in the per-image table. Held-out images were
not used to choose the WP / palette design.

## Per class: before / after / JPEG XL

Bytes. Before = zip/D+ mainline rebuilt on this VM. After = this branch.
Default HoloPress encode (full tournament), not the fast tier.

| class | n | before | after | JPEG XL e9 | after vs JXL | held-out? |
|---|---:|---:|---:|---:|---:|---|
| shader / cathedral stills | 6 | 463654 | 463654 | 679423 | **-31.76%** | tune renders |
| screenshot-like | 1 | 632 | 432 | 1363 | **-68.31%** | held-out |
| synthetic gradient/photo/flat/noise | 4 | 937457 | 937457 | 981597 | **-4.50%** | tune |
| flat UI + logo | 2 | 2548 | 2461 | 3237 | **-23.97%** | tune |
| Kodak photos | 10 | 4285956 | 4207453 | 4177552 | **+0.72%** | 4 tune / 6 held-out |
| grainy Kodak | 2 | 1703715 | 1703715 | 1677571 | **+1.56%** | held-out |
| synthetic alpha | 4 | 849484 | 849484 | 835105 | **+1.72%** | tune |
| cathedral JPEG previews | 3 | 189518 | 189518 | 179844 | **+5.38%** | tune, lossy source |
| sample.png | 1 | 221214 | 220556 | 211959 | **+4.06%** | held-out |

Photo class total moved from +2.59% vs JPEG XL to +0.72%. Six of ten
Kodak images are still larger than JPEG XL. Grain, synthetic alpha,
JPEG cathedral previews, photo-ish, flat-shapes, and sample.png still
trail JPEG XL.

## Per image

| split | image | before | after | JPEG XL e9 | after vs JXL | HP hash |
|---|---|---:|---:|---:|---:|---|
| tune | gradient | 1310 | 1310 | 14196 | -90.77% | PASS |
| tune | photo-ish | 345348 | 345348 | 339408 | +1.75% | PASS |
| tune | flat-shapes | 965 | 965 | 567 | +70.19% | PASS |
| tune | noise | 589834 | 589834 | 627426 | -5.99% | PASS |
| held-out | screenshot | 632 | 432 | 1363 | -68.31% | PASS |
| tune | alpha-logo | 393368 | 393368 | 406980 | -3.34% | PASS |
| tune | alpha-gradient | 9632 | 9632 | 10272 | -6.23% | PASS |
| tune | alpha-photo | 381244 | 381244 | 356428 | +6.96% | PASS |
| tune | alpha-cathedral | 65240 | 65240 | 61425 | +6.21% | PASS |
| tune | cathedral-deco-mandala | 79953 | 79953 | 115446 | -30.74% | PASS |
| tune | cathedral-nave-coffer | 86532 | 86532 | 163434 | -47.05% | PASS |
| tune | cathedral-nave-crypt | 77821 | 77821 | 106620 | -27.01% | PASS |
| tune | cathedral-nave-curved | 73170 | 73170 | 100120 | -26.92% | PASS |
| tune | cathedral-nave-helix | 75900 | 75900 | 98043 | -22.58% | PASS |
| tune | cathedral-nave-mirror | 70278 | 70278 | 95760 | -26.61% | PASS |
| tune | cathedral-coffer JPEG | 64548 | 64548 | 61347 | +5.22% | PASS |
| tune | cathedral-mirror JPEG | 58604 | 58604 | 55766 | +5.09% | PASS |
| tune | cathedral-rose JPEG | 66366 | 66366 | 62731 | +5.79% | PASS |
| tune | kodim01 | 470123 | 465611 | 454892 | +2.36% | PASS |
| tune | kodim02 | 402552 | 400312 | 405505 | -1.28% | PASS |
| tune | kodim03 | 319029 | 313142 | 328095 | -4.56% | PASS |
| tune | kodim04 | 423617 | 413912 | 413980 | -0.02% | PASS |
| held-out | kodim05 | 527399 | 505034 | 485347 | +4.06% | PASS |
| held-out | kodim06 | 432992 | 428430 | 419608 | +2.10% | PASS |
| held-out | kodim07 | 356477 | 345641 | 357118 | -3.21% | PASS |
| held-out | kodim08 | 521506 | 519153 | 501813 | +3.46% | PASS |
| held-out | kodim19 | 447469 | 441516 | 437795 | +0.85% | PASS |
| held-out | kodim23 | 384792 | 374702 | 373399 | +0.35% | PASS |
| held-out | grain-kodim01 | 850478 | 850478 | 838288 | +1.45% | PASS |
| held-out | grain-kodim08 | 853237 | 853237 | 839283 | +1.66% | PASS |
| tune | ui-flat | 773 | 686 | 1428 | -51.96% | PASS |
| tune | logo_keyed | 1775 | 1775 | 1809 | -1.88% | PASS |
| held-out | sample | 221214 | 220556 | 211959 | +4.06% | PASS |

33/33 HoloPress rows and 33/33 JPEG XL rows hash-PASS. No after-size is
larger than the before-size.

## Speed

Default encode is slower because WP is an extra Mode G candidate
(3 transforms, 8 parse iterations). On this corpus, summed HoloPress
encode went from about 890 s to 978 s. JPEG XL e9 encode on the same
images is about 36 s total. Decode stayed well under 0.3 s per image
here. These times are single-thread wall clock on this VM, not a
controlled speed bench.

## What landed

- Weighted self-correcting predictor (`pred 18`) inside Mode G, integer
  only, from the public JPEG XL modular description. Not a libjxl copy.
- Compact palette + zstd index mode for images with at most 256 colors.
- Format version `HP7` only when one of those modes wins. The decoder
  still reads HP4/5/6. An HP6 file from the previous git source decoded
  correctly with the new decoder.

## What failed or did not hold

- Compact palette on flat-shapes: 996 B vs current G 965 B, so G still
  wins. JPEG XL is 567 B. The lab `flat2` candidate reports 324 B on its
  own flat-shapes; that candidate is not installed here.
- WP did not win on photo-ish, alpha-photo, grain, shader stills, or the
  JPEG cathedral previews.
- Putting WP into the old top-3 ranking made helix 75900 -> 76694. That
  ranking change was reverted. WP is now an extra candidate only.
- A first WP decoder committed state once per token, not once per pixel.
  kodim03 failed the hash until that was fixed.

## Best next steps

1. Re-run the original `hpbench.py` corpus when it is available, with
   the same `cjxl -d 0 -e 9` rules.
2. The lab already has stronger unpublished candidates (`flat2`, Mode J
   with weighted prediction, merge3). Those notes report larger flat and
   alpha gains than this mainline patch. They need an owner decision
   before install.
3. Remaining measured holes on this stand-in set: flat-shapes vs JPEG XL,
   alpha-photo, grain, photo-ish, and several held-out Kodak images.
4. Encode time: scout WP instead of always trying 3 transforms.
