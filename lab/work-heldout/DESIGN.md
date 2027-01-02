# HoloPress held-out corpus — frozen design (2027-01-01)
Creator: Joshua Garrett Watts / Holowatts. Candidates only, no install/site.

## Freeze protocol
Manifest (manifest.jsonl), generator code (gen.py), seeds and this design are
written and SHA-256 hashed (FREEZE.sha256) BEFORE any image download or
procedural generation. Per-image SHA-256 is recorded at acquire time in
acquired.jsonl; Open Images items also verify OriginalMD5 from metadata.
Only manifest + code + aggregate results are pushed to GitHub lab; no
restricted/third-party images are redistributed (all local only).

## Corpus: 600 images, 256x256 RGBA8 reference
Reference pixels = decoded RGBA8, center-crop 256x256 (photo: decode JPEG,
center crop; no resize). Hash-exact = SHA-256 of RGBA8 round-trip.

- Tier A photo (240): Open Images TEST split (never used for training/tuning;
  prior work used validation), CC BY 2.0 only, deterministic selection
  seed 20270101 over metadata sorted by ImageID.
- Tier B graphics (240): procedural screenshot-ui / flat-art / alpha /
  palette-text, 60 each, seeds frozen in manifest.
- Tier C stress (120): procedural gradient / texture-noise, 60 each.

## Dev/test split by source
Photo: split by Author (hash of author profile URL) — no author in both.
Procedural: split by generator family variant (even variants dev, odd test).
300 dev / 300 test. Headline bench = TEST split only (held-out). Dev is
frozen for future tuning and is not benched here, so test stays untouched
by any selection decision in this round.

## Bench (test split, 300)
merge14-archive, merge15-archive, merge15-fast, cjxl e9 + e10
(--keep_invisible=1 lossless), WebP lossless method 6 exact (PIL/libwebp),
fm4 level 4 (RGB24 image mode for opaque; RGBA bytes mode when alpha<255 —
mode stated per item, fm4 has no alpha image mode).
Report geomean size ratio per class vs best rival and vs cjxl e9, worst
class, total bytes, hash PASS counts. Failures/timeouts counted, not dropped.
