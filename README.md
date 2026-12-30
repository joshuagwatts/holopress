# HoloPress

Lossless media compression, pushing towards the limit.

Three fronts — images, video, and audio (new front, in progress, being
measured; no audio numbers yet) — smaller files for storage, editing, and
rendering, with nothing thrown away. By **Joshua Garrett Watts / Holowatts**.

Live progress page (gap-to-entropy bars, regenerated from bench data):
https://joshuagwatts.github.io/holopress/

Tested across real content: cathedral art, photos, gradients, flat graphics,
grainy 4K footage, and transparent (alpha) images and clips.

Measured, hash-verified highlights:
- Images: beats WebP lossless by 9.7% on cathedral art, 67% on gradients.
- Video: beats FFV1 by 16.5% on a full 250-frame transparent clip, exact alpha.
- Audio: new third front, being measured — no numbers claimed yet.
- Named exact/visual alpha tiers; never-expand; honest copy-if-can't-compress.

Build:
```sh
cc -O3 -o holopress6 src/holopress6.c -lm -l:libzstd.so.1
cc -O3 -o holopress9 src/holopress9.c -lm -l:libzstd.so.1
```

Update the page: rerun `hpbench.py`, then `python3 update_data.py`, then push.
Full history in REPORT.md; bench docs in BENCH.md.
