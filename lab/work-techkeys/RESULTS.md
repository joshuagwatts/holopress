# Tech Keys VidMaker lessons + HoloPress test harness

Creator: Joshua Garrett Watts / Holowatts. Candidate/lab only, no
install, no site. Joshua's ask 2027-01-01: learn from Tech Keys'
(Fabricio) shared encoder — beautiful + small MP4 — apply its
philosophy to HoloPress: environment that helps people not lose
beautiful work; ready to test Joshua's own image / image sequence /
video when he gives it.

## What VidMaker actually is (static inspection only, nothing run)

Drive VIDSHIT folder: VidMaker 0.7.0 zip (42,016,897 B, owner
fparistk5) contains ONE file: `VidMaker Setup 0.7.0.exe`, an Inno
Setup 6.7 installer. Statically decompressed its LZMA2 payload
(`unpack_inno.py`, sandboxed; 168,093,679 B concatenated app files)
and read embedded scripts/docs/strings only. No executable was run.

Findings:
- VidMaker = **EffectCraft** (ArtCraft, storytold/effectcraft),
  "Motion graphics & VFX in pure Rust" — an After Effects-style
  editor, not an ffmpeg wrapper. It ships its OWN encoders:
  `crates/h264enc`, `crates/hevcenc`, `crates/av1enc`,
  `crates/export` (avi/webm/hevc_av1). No libx264/ffmpeg strings.
- Export formats: H.264 MP4, HEVC (Main/Main10, level 4.1), AV1,
  ProRes (proxy/lt/standard/hq/4444/4444xq), AVI uncompressed,
  PNG/JPEG/TIFF/OpenEXR sequences, GIF, WebM VP9/AV1 + Opus
  (audio bitrate + opus application audio|voice), WAV/AIFF.
- **Intent-named output templates**: "High Quality", "High Quality
  with Alpha", "Lossless", "Lossless with Alpha", "Alpha Only",
  "H.264 - Match Render Settings", "PNG/TIFF/OpenEXR Sequence with
  Alpha", "WebM with Alpha", "Pre-render (ProRes 4444)". The user
  picks the job; codec knobs live underneath.
- Rate control offered as **Constant Quality vs Target Bitrate**
  (quality 1–100, bitrate kbps), keyframe interval frames
  (0 = auto), bframes 0..=3, channels rgb|rgba|alpha, color
  straight|premultiplied, crop/resize in the output module.
- Numeric defaults are compiled in, not in scripts/docs — not
  recovered, and not guessed here.

Philosophy lesson: beautiful+small comes from constant-quality
encoding (bits follow complexity, not a fixed bitrate), modern
codec choice per job, alpha as a first-class channel decision, and
templates named by intent so nobody has to know CRF to keep their
work beautiful. That maps 1:1 onto HoloPress tiers if labels stay
honest: exact lossless is hash-proved; "high quality" is visually
lossless and must never be called lossless.

## Harness (`harness.py`, ready for Joshua's file)

Input: one image, image-sequence folder (any naming), or video.
Tiers: `lossless` / `lossless-alpha` (FFV1, EXACT, framemd5
hash-verified incl. hidden RGB), `hq-x264` CRF16 slow + AAC192k
faststart, `hq-x265` CRF20 slow 10-bit, `hq-av1` SVT-AV1 CRF24
preset6 10-bit, `hq-alpha-vp9` CRF18 yuva420p + Opus160k,
`hq-alpha-prores` ProRes4444 — HQ tiers labeled visually lossless,
NOT lossless, PSNR/SSIM reported. HDR (HLG/PQ) detected: x264 tier
tonemapped to SDR bt709 (zscale hable), x265/AV1 keep 10-bit
bt2020. Rotation baked, rotate metadata cleared.

Bugs caught by measuring (kept as warnings): framemd5 must map
video stream only (audio lines fake a FAIL); PSNR filter syncs by
timestamp — mismatched timebases pair wrong frames (exact-lossless
"PSNR 16.8"); both fixed (settb/setpts frame-index sync).

## Bench on existing material

Alpha clip (ProRes4444 1920×1080 24fps, first 24f):
- lossless-alpha FFV1: 7,587,243 B, exact PASS
- hq-x264 CRF16: 496,109 B (15.3× smaller), PSNR avg 38.74,
  SSIM 0.9947 (alpha flattened — MP4 tier drops alpha, stated)
- hq-alpha-vp9 CRF18: 1,055,293 B, PSNR 28.09 / SSIM 0.9708
  (metric includes alpha/hidden-RGB mismatch; visually-lossless
  claim for this tier needs Joshua's eye, not this number)
- hq-alpha-prores4444: 16,165,844 B, SSIM 0.99998

Image sequence (real-frames alpha-1..4, 4f): lossless-alpha
1,277,794 B exact PASS; hq-x264 121,073 B, PSNR 50.62, SSIM 0.9974.
Sequence mode verified ready for Joshua's sequence.

Footage (HEVC 3840×2160 rot-90 HLG 10-bit 60fps, first 12f):
- lossless FFV1: 106,793,613 B, exact PASS
- hq-x264 CRF16 tonemapped: 6,877,727 B, PSNR y 24.49 / SSIM
  0.9290 — grain binds; constant quality spends bits on grain,
  exactly the beautiful-vs-small tension on his footage
- hq-x265 CRF20: 5,477,883 B; hq-av1 CRF24: 5,515,583 B
  (sizes measured; their PSNR from the pre-fix metric discarded)

## Next

Joshua gives image / sequence / video → run harness all tiers,
he judges beautiful with his eye; exact tier hash PASS is the
"never lose beautiful work" floor, HQ MP4 is the share copy.
HoloPress merge12 exact stills remain the image-exact lane;
VidMaker lesson adopted = intent templates + constant quality +
honest labels, not their encoder code.
