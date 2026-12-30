# HoloPress cross-bench (`hpbench.py`)

Creator: **Joshua Garrett Watts / Holowatts**. One-command, hash-verified
cross-test of HoloPress against PNG / WebP lossless / cjxl e9 (images) and
FFV1 (video). Measured numbers only; every row is SHA-256 verified against
the exact RGBA reference, visual tier against the visual reference (RGB
zeroed where alpha=0).

## How to run

```sh
cd ~/workspace/holopress
python3 hpbench.py            # default: synthetic14 + real8 images
                              #          + alpha clip 24f + footage 8f
python3 hpbench.py --quick    # synthetic 14 only, hp6 fast tier
python3 hpbench.py --images   # synthetic14 + real8
python3 hpbench.py --video    # alpha 24f + footage 8f
python3 hpbench.py --real     # real8 images + both videos
python3 hpbench.py --full     # all + corpus extras, alpha 250f,
                              # footage 24f, x264-lossless (RGB only)
python3 hpbench.py --resume   # reuse completed items in results-cross.json
python3 hpbench.py --only footage-8f --video   # substring filter (debug)
```

Output: per-item log lines, markdown tables per content class on stdout,
and `results-cross.json` (rewritten after every item, so a kill keeps
partial data; includes codec versions, hp6/hp8 binary SHA-256, timeouts,
per-item bytes / enc_s / dec_s / exact+visual pass / % vs best
exact-passing competitor).

Codec settings: PNG = PIL `compress_level=9` (no `optimize`; sizes differ
slightly from bench6.py's optimized PNG). WebP = ffmpeg libwebp lossless
q100. cjxl = `tools/cjxl -d 0 -e 9`. holopress6: default sweep on the
small synthetic set, fast tier on real/corpus frames
(`HP_GONLY=1 HP_TILEPRED=1 HP_ITER=2 HP_NOSWEEP=1 HP_FAST=1`, from
bench_real.py — the default sweep measured 521 s on one 1080p frame).
holopress8 exact (+visual on the alpha clip) vs FFV1 (bgra alpha /
bgr24 footage, matroska). Sequential by design (footage frames are
2160x3840; parallel runs contend/OOM). Per-codec timeouts are recorded
in the JSON instead of hanging. On opaque images the visual tier is not
re-encoded (visual reference == exact reference; noted in the JSON).

**16-bit trap (caught in this run):** `real-frames/*.png` are 16-bit PNGs
(ffmpeg from 12/10-bit sources) while the reference is RGBA8. Feeding the
source PNG to cjxl makes it encode 16-bit losslessly — alpha-1 measured
1,247,067 B that way vs 230,995 B correct. hpbench always feeds cjxl an
8-bit PNG written from the RGBA8 reference, and corpus extraction forces
`-pix_fmt rgba/rgb24`.

## Corpus

- **Synthetic 14** (bench6.py generators, seeds rng 7 / rng 11):
  gradient, photo-ish, flat-shapes, noise (512x384); the original six
  cathedral previews pinned by name (480x270; the nye-shaders glob has
  grown past six); alpha-logo, alpha-gradient, alpha-photo,
  alpha-cathedral (junk/soft alpha).
- **Real 8** (`real-frames/`): alpha-1..4 (1920x1080, ~80-83%
  transparent), footage-1..4 (2160x3840 portrait grain).
- **Video**: alpha clip `alpha-test/alpha_src.mov` (24f default, 250f
  `--full`), footage `footage-test/src.mp4` (8f default, 24f `--full`;
  rotation -90, decoded 2160x3840).
- **Corpus extras** (`corpus/`, extracted once, `corpus/manifest.json`
  with class/source/seek/SHA-256; included in `--full`): alpha-x1..x4
  (t=2.5/5/7.5/9.5 s), alpha-x2-half (960x540), footage-x1..x5
  (t=3/6/9/12/15 s), footage-x3-half (1080x1920). Classes: alpha-vj,
  grain-camera. Other classes: shader/cathedral, photo, flat, gradient,
  noise, alpha-synthetic.

## Headline results (default run, 2026-12-30, `results-cross.json`)

Bytes; % = holopress vs best exact-passing competitor. All holopress
exact rows PASS; all visual rows PASS vs visual reference. No timeouts,
no codec errors in the final 24 items.

| class | items | holopress exact | best competitor exact | verdict |
|---|---:|---:|---:|---|
| gradient | 1 | 511 (hp6 default) | WebP 1,570 | **WIN -67.5%** |
| photo | 1 | 120,391 | WebP 118,816 | lose +1.3% |
| flat | 1 | 444 | cjxl 401 (WebP 548) | lose +10.7% vs cjxl |
| noise | 1 | 589,834 | WebP 589,904 | tie -0.0% (never-expand floor) |
| shader/cathedral | 6 | 428,429 total | WebP 474,580 total | **WIN -9.7%** (range -6.9..-12.9%) |
| alpha-synthetic | 4 | 848,455 total | cjxl 838,166 total | lose +1.2% total; wins 3/4 items, alpha-photo +36.4% drags |
| alpha-vj images | 4 | 1,169,695 total (hp6 fast) | cjxl 974,409 total | lose +20.0% vs cjxl; -7.3% vs WebP size, but WebP FAILs exact+visual on all 4 |
| grain-camera images | 4 | 25,454,957 total (hp6 fast) | cjxl 21,445,741 total | lose +18.7% vs cjxl; **-4.1% vs WebP** (26,541,746) |
| alpha-vj video 24f | 1 | 6,456,114 (hp8) | FFV1 bgra 7,587,121 | **WIN -14.9%** (visual 6,413,771, -15.5%) |
| grain-camera video 8f | 1 | 67,170,109 (hp8) | FFV1 bgr24 71,639,232 | **WIN -6.2%** — see note below |

Visual tier: alpha-synthetic total 226,907 B (alpha-logo 796 vs exact
526,385 — junk RGB under transparency is the whole cost there);
alpha-vj frames visual saves only ~0% (48 B total over 4 frames; hidden
RGB is predictable). WebP lossless FAILs the exact hash on every alpha
item; it passes the *visual* hash only on alpha-logo/alpha-gradient and
fails both on alpha-photo, alpha-cathedral, and all real alpha frames.

**Grain video discrepancy to reconcile:** REPORT.md's v8 section says
footage 8f hp8 = 89,270,515 (behind FFV1 1.25x). This harness measured
67,170,109 PASS, and an independent re-run reproduced it byte-identical
(67,170,109 PASS, FFV1 71,639,232 PASS both times). Same binary
throughout (holopress8 sha256 `8eb2d1fd…`, mtime 2026-12-30T00:48:36),
alpha clip matched REPORT exactly (6,456,114). So either the REPORT
footage number came from a pre-integration build / different dims or
env, or something else differs — flagging, not resolving. FFV1 here is
7,587,121 / 71,639,232 vs REPORT 7,587,499 / 71,643,545 (sub-0.01%
matroska muxing difference; we feed raw RGBA at -r 24).

Cross-checks against REPORT that reproduced exactly: all six cathedral
sizes, alpha-1..4 hp6-fast/WebP/cjxl sizes, footage-1..4 sizes
(footage-2 hp6 exact 5,139,767 PASS here; it OOM'd in bench_real),
hp8 alpha exact+visual. PNG sizes differ from bench6 (level 9, no
optimize).

## Runtime honesty

This default run executed in three segments (`--resume`): segment 1
stopped after synthetic14 when the cjxl 16-bit bug was caught; segment 2
was killed by a VM restart at footage-4; segment 3 finished. Other
agents were running benches concurrently throughout, so enc/dec times
in the JSON are contended (roughly 2-5x uncontended: hp6 fast footage
enc 244-395 s vs 79-190 s in bench_real; hp8 alpha enc 62 s vs ~21 s
reported). Sizes and hashes are deterministic and unaffected.
`meta.elapsed_s` in the JSON is the last segment only (890.3 s);
`meta.resumed_items` lists what was reused. Total wall across segments
was ~74 min. Budget a default run at ~30-45 min contended, less alone;
`--quick` is the fast sanity check.
