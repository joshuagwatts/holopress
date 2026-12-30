# HoloPress

Lossless media compression, pushing towards the limit.

Three fronts — images, video, and audio (prototype measured; no headline
audio bar yet — corpus caveats named on the page) — smaller files for storage, editing, and
rendering, with nothing thrown away. By **Joshua Garrett Watts / Holowatts**.

Live progress page (gap-to-entropy bars, regenerated from bench data):
https://joshuagwatts.github.io/holopress/

Tested across real content: cathedral art, photos, gradients, flat graphics,
grainy 4K footage, and transparent (alpha) images and clips.

Measured, hash-verified highlights:
- Images: beats WebP lossless by 18.9% on cathedral art (archive tier;
  9.7% fast tier), 67% on gradients. Transparent-frame class now +3.9%
  behind JPEG XL (was +20%); grain-frame class +5.9%
  behind (was +18.7%).
- Video: beats FFV1 by 16.5% on a full 250-frame transparent clip, exact
  alpha, and by 18.6% on 8 frames of 4K grain footage, exact.
- Audio: prototype beats FLAC-12 on 8 of 10 files (sketch -9.1% dual-mono,
  footage-aac -0.4% AAC-decoded); fm4 audio still the bar. No headline
  audio bar until true-stereo / 24-bit masters are measured.
- Named exact/visual alpha tiers; never-expand; honest copy-if-can't-compress.

Build:
```sh
cc -O3 -o holopress6 src/holopress6.c -lm -l:libzstd.so.1
cc -O3 -o holopress9 src/holopress9.c -lm -l:libzstd.so.1
```

Update the page: rerun `hpbench.py`, then `python3 update_data.py`, then push.
Full history in REPORT.md; bench docs in BENCH.md.
