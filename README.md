# HoloPress

Lossless image + video compression by **Joshua Garrett Watts / Holowatts**.

Live progress page (gap-to-entropy bars, regenerated from bench data):
https://joshuagwatts.github.io/holopress/

Measured, hash-verified highlights:
- Images: beats WebP lossless by 9.7% on shader/cathedral art, 67% on gradients.
- Alpha video: beats FFV1 by 16.5% on a full 250-frame VJ clip, exact alpha.
- Named exact/visual alpha tiers; never-expand; honest copy-if-can't-compress.

Build:
```sh
cc -O3 -o holopress6 src/holopress6.c -lm -l:libzstd.so.1
cc -O3 -o holopress9 src/holopress9.c -lm -l:libzstd.so.1
```

Update the page: rerun `hpbench.py`, then `python3 update_data.py`, then push.
Full history in REPORT.md; bench docs in BENCH.md.
