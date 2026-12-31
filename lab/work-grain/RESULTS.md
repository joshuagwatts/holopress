# HoloPress grain footage vs FFV1 (work-grain, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Exact-vs-visual honesty,
never-expand, honest batch copy are his design calls. Measured only;
every headline row SHA-256 verified exact vs the decoded RGBA8 reference
(source HEVC is lossy; exact = vs decoded frames). Wall times are
contended (parallel agents, load 4-8); user-CPU is the comparable number.

## Setup (documented, reproducible)

- Source `footage-test/src.mp4`: HEVC Main10 yuv420p10le BT2020 HLG,
  stored 3840x2160, rotation -90 -> decoded **2160x3840 portrait**.
- Reference: `ffmpeg -i src.mp4 -frames:v N -f rawvideo -pix_fmt rgba`
  (autorotate). foot8 SHA-256
  `a36a679f72a7242c5cab901e7506a38ffc1c4f335a101ca842f5b805744be4ec`
  = hpbench `footage-8f` reference exactly. foot24 SHA-256
  `a27ccc313b34e62e53733e40127a31b30bf4a933659348a0747014d9c0e13b79`.
- Content: grass texture, walking shot. Frame diff meanabs 48.6,
  exact pixels 0.04%. Alpha constant 255. G residual std 12.1;
  R-G std 0.77, B-G std 1.24 (420 chroma) - G dominates bytes.
- FFV1: hpbench settings `ffmpeg -f rawvideo -pix_fmt rgba -s 2160x3840
  -r 24 -c:v ffv1 -pix_fmt bgr24 -f matroska` (defaults), plus tuned
  `-level 3 -slices 24`. Decode to rgba, SHA-256 vs reference.
- hp8 = `../holopress8` (sha256 8eb2d1fd...), hp9 = `../work-merge/hp9`.
  hpG = `holopressG.c`/`hpG9` in this dir (copy of holopress8.c + grain
  extensions, HPVG magic + ext header word; env-selected, header-signaled).
- Screening: center crop 1080x1920 of first 4 frames (`crop4.rgba`),
  sizes only (noverify); winners re-measured full-size hash-verified.
  Sweep data `results.jsonl` (125+ rows), harness `run.py`/`sweep.py`.

## The 89,270,515 discrepancy: RESOLVED (wrong dims fed to encoder)

`scratch/foot8.hp8` (89,270,515 B) has header **3840x2160** but decodes
byte-identical to the portrait foot8 raw (SHA-256 a36a679f... both).
The portrait byte stream was fed to the encoder with landscape dims;
row-wrap destroyed spatial prediction. The orientation check
(land2 17,046,742 vs port2 16,988,633) transposed pixels properly, so
it could not reproduce it. work-merge `foot2` 22,479,866 = that same
stream's first two frames + header, and the hp9-motion grain "+813 B"
was measured on that wrong-dims content. **Real hp8 footage 8f =
67,170,109 PASS, beating FFV1 71,639,232 by 6.2%.** Grain was never
1.25x behind; it was already a win, just a thin one.

## Clean re-measure, footage 8f (2160x3840, hash PASS all rows)

| codec | bytes | vs FFV1 | enc user | dec user |
|---|---:|---:|---:|---:|
| FFV1 bgr24 (hpbench defaults) | 71,639,232 | - | 6.8s | 6.7s |
| FFV1 bgr24 level3 slices24 | 71,588,893 | -0.07% | 6.2s | 6.3s |
| hp8 default | 67,170,109 | -6.2% | 80.9s | 26.1s |
| hp9 default (motion off) | 67,170,109 | -6.2% | 69.6s | 19.7s |
| hp9 HP9_MOTION=1 | 63,723,548 | -11.0% | 1805.2s | 20.5s |
| hpG default (stride fix only) | 65,158,918 | -9.0% | 90.7s | 26.2s |
| **hpG grain config** | **58,310,474** | **-18.6%** | 86.4s | 23.9s |
| hpG grain GOP=1 (all-intra/seek) | 58,864,207 | -17.8% | 32.4s | 23.9s |

Restart-drain verification (2026-12-30, finish8.sh/log): the grain file
left by the crashed run (51,294,208 B, kept as
`hpGgrain_foot8.partial-desync.hp8`) **FAILED** - truncated (6 full
frames, frame 6 1,103 B short, frame 7 missing; decoder rc=1) and
already desynced in frame 0 at x=32 (TILEPRED tile edge, bug 2 below)
under both hpG8 and hpG9 decoders. The hpGdef file from that run
(65,160,539 B, kept as `hpGdef_foot8.hpG8.hp8`) PASSes under hpG8 but
FAILs under hpG9 (bug-2 tr fix is format-breaking); the table row is
the hpG9 re-encode (-1,621 B vs hpG8). `hp9motion_foot8` from that run
(24,981,504 B, kept as `.partial.hp8`) was a clean partial: 2 exact
frames, frame 2 3,486 B short, rest missing. All five rows below the
FFV1/hp8 lines were re-encoded and SHA-256 PASS-verified in this pass
(hpG9 / work-merge hp9, uncontended; user times not comparable to the
contended hp8/FFV1 rows to better than ~15%). hp9 default is
byte-identical to hp8 (same per-frame sizes). Grain inter beats GOP1
by 553,733 B (+0.95% for all-intra seekability) at 2.7x encode user.

Per-frame hp8: key 8,595,598; inter 8,393,007 / 8,558,136 / 8,251,088 /
8,513,455 / 8,215,620 / 8,482,938 / 8,160,215. Inter barely beats intra
(GOP1 frame1 intra 8,426,870 vs inter 8,393,007): prev-frame-shifted
residual entropy 6.80 bits/G-px vs intra plane 5.46; blending temporal
into intra predictor measured worse at every weight. hp9 motion does
help (-5.1% vs hp9 default) but at 1805s encode user (26x hp9
default, ~4 min/inter frame) and still 8.5% larger than grain config
at 86s - motion search is the wrong lever on this content, verified.

## Bugs found

1. **PREV stride bug (v8+v9 base paths)**: planes stored at padded
   stride SW=2176, PREV indexed `py*W+px` (W=2160) at 6 sites -
   inter prediction sampled a vertically warped previous frame
   (drift up to ~28 rows at frame bottom). Motion search partly
   compensated. Fix (`py*SW+px`): foot2 inter -11,949 B, foot8 total
   **-2,009,570 B** (compounds via MV state), alpha 1920 wide
   (W%32=0) byte-identical. hp9 motion code already used SW; its
   v8-base paths did not. Format-breaking for W%32!=0 streams:
   needs magic/flag bump on integration (HPVG here).
2. **Top-right neighbor reads uncoded pixels** (same family as hp9's
   RES-stale bug): sign-context top-right residual and any
   tr-using predictor read future pixels at leaf/tile right edges.
   Encoder saw originals, decoder saw stale/uninitialized - desync
   (caught by alpha4 hash FAIL; crop sweeps were noverify).
   Fix: tr predictor falls back to top neighbor and sign-tr = 0 at
   leaf/tile right edge, both sides. Cost +1,576 B on crop4 grain
   final; alpha4 default actually -198 B. Also memset RES=0 on
   keyframe (hp9 fix) ported.
3. Constant alpha was coded per-pixel (~11 KB/frame at 4K). Per-frame
   const-alpha flag (type bit + value byte, skip alpha plane):
   -11,114 B on crop4 GOP1. SKIP/COPY exactness already guards
   alpha-change frames.

## Grain levers (crop4 screening, bytes; intra GOP1 base 8,671,131)

Intra, sequential winners:
- PRED=3 linear (7a+7b-6c)/8: 8,335,295. MED (true JPEG-LS) 8,352,593;
  plane 8,454,130; Paeth (v8 default) is a poor grass predictor.
- PRED=8 6-tap (15a+10b-5c+3tr-4ll-3tt)/16: -223,665 on combo.
- **PRED=13 8-tap (18a+16b-17c+2tr-6ll-7tt+4l2t+6lt2)/16** and
  **PRED=14 fitted 8-tap** (per-keyframe least-squares on G plane,
  int8 coeffs /32 in keyframe prefix, 8 B): residual entropy
  5.86 Paeth -> 5.09 bits/G-px, consistent frames 0-7. Fitted beats
  fixed on inter crop4 by 7,907 B. On alpha content fitted/8-tap
  hurts (alpha4 PRED13 1,291,481 vs default 1,147,703) - config
  select, never force.
- PREDC=1 (MED for chroma, G keeps 8-tap): -107,308. Chroma 6-tap
  is a disaster (+1.35M). Per-channel predictor choice matters.
- RATE=6 (adapt 1/64; alpha tuned 1/16): -142,726 on combo.
  RATE=7 worse (and unrepresentable in v8 header). Count-based
  adaptation (ADAPT 1/2/3) all worse.
- XCTX=4 cross-channel context (chroma ctx += G-residual bucket,
  on top of nz pattern): -28,132. XCTX replacing nz: +4% (nz pattern
  is load-bearing). XPRED cross-channel prediction: worse.
- XFORMX=4 (G, R-G, B-R chain): -33,522 on combo. YCoCg-R worse,
  identity catastrophic (2x). Subtract-green family confirmed.
- SIGN=5 (sign ctx + left-2): -27k intra / -7.7k on combo.
  SIGNRED=2 won alone, not on combo. GCTX signed-gradient ctx won
  alone (-55,597), lost on combo. FINE_X=2 grain-shifted buckets:
  -5k. FINE=1/2, NZCTX=2 (subsumed by XCTX4), RICE=1 (-9.8k combo),
  ONE=0 worse, REM variants worse, INIT/SEP/ANCTX neutral-ish.
- TILEPRED=32 (per-tile G predictor select, 4 bits/tile, chroma
  keeps MED): -10k intra combo, -2.5k inter final. Tile 8/16/64
  worse. Cost model (res_cost) misranks candidates - better tile
  RD is headroom.
- Intra combo total: **7,602,797 (-12.3% vs v8 intra)** crop4 GOP1.
  cjxl e9 frame0 full-size 7,641,689 vs hp8 intra 8,595,622;
  grain intra is now in cjxl's neighborhood (different frames,
  do not over-claim).

Inter (crop4 base default 8,499,518 -> grain config 7,530,491 PASS):
- Grain config inter beats GOP1 intra by ~1% (7,530,491 vs
  ~7,602,797) at 3x encode user time. Edit tier: GOP1 is nearly
  free seekability on grain; GOP2 measured worse than both
  (7,595,463, keyframe prob reset + no persist benefit).
- RD cost model retune for grain entropy: RC1 1.6->0.8 (-10,338),
  RC0 0.25->0.6 (-3,649 more). INTRABIAS worse (RD already
  chooses intra enough). TOPB=64 -224; MINB 8/16 worse; TOPB16
  worse. CSTEP=4 coarse search -3,463 at +60% enc user (skip).
  SSTEP=1 worse +2.6x enc. RANGE=48 worse. RESPRED +206k,
  BIAS +20k - both dead on grain. PERSIST=0 +29k (persist wins).
  SEP=3 identical (cls relabel only here).
- FRAMESEL per-frame intra/inter trial (prob snapshot/restore):
  greedy pick saved 24 B frame1, cost +763 B frame2 (state reset)
  = net worse. With 4 KB margin: byte-identical to inter on crop4,
  +3.0s enc user (snapshot is 244 MB at XCTX4 ctx count - compact
  prob rows needed before this is practical). Keep as safety net
  for scene cuts, margin-gated; not a grain win.
- Mode stats (alpha4 default): skip7282 copy2108 mc6106 intra5198.

## Final grain config (env; all header-signaled except RC/TOPB-in-hdr)

HP_PRED=14 HP_CALPHA=1 HP_RATE=6 HP_PREDC=1 HP_XCTX=4 HP_XFORMX=4
HP_SIGN=5 HP_RICE=1 HP_FINE_X=2 HP_TOPB=64 HP_RC1=0.8 HP_RC0=0.6
HP_TILEPRED=32

**Mode-select never worse**: grain config on alpha4 = 1,370,873
(pre-fix binary; +19% vs default) - trial-encode {v8-default,
grain} per sequence and keep smaller, exactly like image mode
selection. Within grain config, FRAMESEL margin-gated and GOP
choice are the seek/size knob. Default hpG (stride+tr fixes only)
is never worse than hp8 on either content measured
(foot8 -3.0%, alpha4 -198 B).

## Costs / honest limits

- Encode user ~10s/frame 4K inter (crop4 10.5s/4f quarter-size;
  foot8 hp8 80.9s/8f) vs FFV1 0.85s/frame. Decode user ~3.7s/frame
  vs FFV1 0.84s/frame. Size win, speed loss - same story as alpha,
  worse ratio. GOP1 encode ~3x faster than inter, decode similar.
- XCTX=4 => 221,184 contexts; prob arrays ~244 MB touched,
  probs_init and FRAMESEL snapshot pay for it. Compact rows
  (sign 486->324 used, rem 512->320, one 81->1) + dynamic alloc
  by actual ctx count are integration prerequisites.
- 8-tap predictor coefficients are grass/HEVC-texture fitted;
  PRED=14 refits per keyframe so it generalizes as a mechanism,
  but alpha/VJ content must mode-select away from it (measured).
- Padding columns (SW-W=16) still coded: ~0.7% waste at 2160 wide.
  Block clipping at right edge is unclaimed headroom.
- One clip, 8-24 frames, one texture. Do not generalize the
  -11% crop number beyond grain/texture camera content without
  more corpus.

## Files

holopressG.c (hpG9 binary), run.py, sweep.py, ffv1.py, final8.sh,
finish8.sh/finish8.log (verification re-encodes), results.jsonl,
foot{1,2,4,8,24}.rgba, crop{1,2,4}.rgba,
patch_g*.py (incremental, atomic writes). REPORT.md / holopress6.c /
site/ untouched.
