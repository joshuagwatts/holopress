# HoloPress — lossless compression lab, first results

Rule of the lab: **lossless means hash-identical after decode, or it's FAIL.** Every row below was encode → decode → SHA-256 compare on this VM, real runs, no projections.

## Images (bytes; PASS = bit-exact round-trip)

| image | raw | PNG | JPEG-XL lossless | WebP lossless | paeth-zlib | med-zlib | gap-zlib | med-zstd | ycocg-med-zstd | ycocg-gap-zstd | ycocg-med-arith |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gradient (512x384) | 589,824 | 2,441 ✓ | 2,607 FAIL | 1,558 ✓ | 4,011 ✓ | 4,011 ✓ | 7,462 ✓ | 678 ✓ | 478 ✓ | 2,988 ✓ | — |
| photo-ish (512x384) | 589,824 | 171,304 ✓ | 42,454 FAIL | 118,818 ✓ | 198,597 ✓ | 196,583 ✓ | 189,988 ✓ | 172,621 ✓ | 169,419 ✓ | 165,319 ✓ | — |
| flat-shapes (512x384) | 589,824 | 1,644 ✓ | 3,310 FAIL | 550 ✓ | 1,899 ✓ | 1,899 ✓ | 2,871 ✓ | 1,053 ✓ | 1,075 ✓ | 1,521 ✓ | — |
| noise (512x384) | 589,824 | 591,070 ✓ | 111,244 FAIL | 589,904 ✓ | 827,980 ✓ | 826,178 ✓ | 812,901 ✓ | 794,645 ✓ | 808,795 ✓ | 789,810 ✓ | — |
| cathedral-deco-mandala (480x270) | 388,800 | 155,893 ✓ | 38,645 FAIL | 94,024 ✓ | 163,111 ✓ | 168,239 ✓ | 182,814 ✓ | 142,950 ✓ | 151,998 ✓ | 160,446 ✓ | 152,529 ✓ |
| cathedral-nave-coffer (480x270) | 388,800 | 143,795 ✓ | 32,272 FAIL | 82,434 ✓ | 138,714 ✓ | 144,398 ✓ | 156,799 ✓ | 124,577 ✓ | 131,140 ✓ | 138,816 ✓ | 137,932 ✓ |
| cathedral-nave-crypt (480x270) | 388,800 | 119,234 ✓ | 25,742 FAIL | 79,146 ✓ | 132,891 ✓ | 135,466 ✓ | 147,044 ✓ | 114,000 ✓ | 122,177 ✓ | 130,116 ✓ | 122,258 ✓ |
| cathedral-nave-curved (480x270) | 388,800 | 117,051 ✓ | 29,968 FAIL | 75,850 ✓ | 129,786 ✓ | 133,313 ✓ | 151,422 ✓ | 116,044 ✓ | 124,743 ✓ | 135,799 ✓ | 117,460 ✓ |
| cathedral-nave-helix (480x270) | 388,800 | 116,979 ✓ | 25,944 FAIL | 75,142 ✓ | 139,875 ✓ | 140,365 ✓ | 131,847 ✓ | 115,403 ✓ | 122,258 ✓ | 114,831 ✓ | 126,187 ✓ |
| cathedral-nave-mirror (480x270) | 388,800 | 118,650 ✓ | 28,586 FAIL | 72,266 ✓ | 127,163 ✓ | 130,417 ✓ | 147,371 ✓ | 109,055 ✓ | 115,486 ✓ | 125,071 ✓ | 117,177 ✓ |

## Video (48 frames, 480×272, synthetic shader-like motion; per-frame hash verified)

| codec | bytes | verdict |
|---|---:|---|
| holopress-delta | 522,600 | PASS |
| holopress-motion16 | 480,865 | PASS |
| FFV1 | 2,450,296 | PASS |
| x264 lossless | 2,735,649 | PASS |

Raw: 18,800,640 bytes.

## Honest read

- **We beat PNG** with med-zstd on every cathedral preview (e.g. mirror nave 109,055 vs PNG 118,650; mandala 142,950 vs 155,893) and crush it on smooth gradients (478 vs 2,441 with YCoCg-R). PNG's filters+zlib are 1996 tech; zstd entropy alone is most of the win.
- **WebP lossless beats us** on the real previews (72–94k vs our 109–143k). It has spatial prediction modes + context-adaptive arithmetic coding we haven't built yet. That's the next rung, and it's known engineering, not magic.
- **JPEG-XL via ffmpeg FAILed every hash** — this build's libjxl path isn't delivering bit-exact output through ffmpeg (noise 'compressed' to 111k, which is impossible losslessly — it's silently lossy). The engine caught it; that's what it's for. Real cjxl would need installing to measure the true frontier.
- **Noise is incompressible** and our variants expand it (789k vs 591k raw-ish PNG) because zigzag 16-bit residuals double the data before entropy coding. A real format needs a stored/raw fallback mode. Lesson logged.
- **Video:** on smooth synthetic motion our delta+motion codec is 5× smaller than FFV1/x264-lossless here — but this content (smooth gradients, two moving discs) is exactly what delta prediction eats alive. Real camera footage would narrow or reverse that. Don't quote it as a general win.
- The arithmetic coder works and is bit-exact, but in Python it's slow and not yet better than zstd — context modeling is where the gains live, and ours is only 6 contexts.

## The bridge: shaders ↔ video editors ↔ compression

A shader is a prediction: a tiny program that regenerates every pixel. A video codec is the same idea run backwards — predict the frame from neighbors/previous frames, store only the residual error. The cathedral previews compress well precisely because they're shader output: smooth, structured, predictable. The frontier version of this idea is literally shipping the shader + residuals. That's the bridge Joshua named, and it's real: prediction + residual is the shared engine under GLSL, FFV1, and JPEG XL alike.

## The actual frontier (the bar for 'pioneer a standard')

JPEG XL lossless (modular mode, MAANS entropy, learned predictors), FLIF (MANIAC context trees), H.264/HEVC lossless, FFV1 (archival standard). Beating PNG is table stakes — done above. Beating WebP lossless needs context-adaptive arithmetic + better predictors. Beating JPEG XL is a research program. The lab now exists to measure every step honestly.

## Files
- `holopress.py` — codec variants (Paeth/MED/GAP predictors, YCoCg-R, zlib/zstd, adaptive range coder)
- `bench.py` / `bench_video.py` — hash-verified test engine
- `results-images.json` / `results-video.json` — raw measured data
## v2 — context-adaptive arithmetic + alpha (2026-12-29)

`holopress2.c` (C, compiles with `gcc -O3 -o holopress2 holopress2.c`):
YCoCg-R + alpha plane, MED predictor, JPEG-LS-style quantized-gradient
contexts (729/channel class) with sign canonicalization, adaptive binary
range coder, stored fallback so noise never expands. RGBA in/out, bit-exact.
Bench: `bench2.py`, raw data `results-v2.json`. Same test set as v1
(alpha=255) plus 4 alpha images. Bytes; PASS = bit-identical RGBA.

| image | PNG | WebP lossless | med-zstd v1 (RGB) | holopress2 ctx | holopress2 noctx |
|---|---:|---:|---:|---:|---:|
| gradient | 2,866 ✓ | 1,570 ✓ | 678 ✓ | 75,300 ✓ | 75,272 ✓ |
| photo-ish | 185,169 ✓ | 118,816 ✓ | 172,621 ✓ | 124,722 ✓ | 130,079 ✓ |
| flat-shapes | 1,898 ✓ | 548 ✓ | 1,053 ✓ | 964 ✓ | 1,200 ✓ |
| noise | 687,631 ✓ | 589,904 ✓ | 794,645 ✓ | 661,053 ✓ | 652,227 ✓ |
| cathedral mandala | 164,510 ✓ | 93,928 ✓ | 142,950 ✓ | 148,738 ✓ | 168,426 ✓ |
| cathedral mirror | 124,793 ✓ | 71,692 ✓ | 109,055 ✓ | 115,030 ✓ | 128,732 ✓ |
| alpha-logo (junk RGB under α=0) | 584,990 ✓ | 826 FAIL | — | 576,280 ✓ | 594,451 ✓ |
| alpha-gradient | 2,868 ✓ | 578 FAIL | — | 75,365 ✓ | 75,345 ✓ |
| alpha-photo | 334,105 ✓ | 111,202 FAIL | — | 256,256 ✓ | 269,996 ✓ |
| alpha-cathedral | 177,476 ✓ | 106,568 FAIL | — | 158,723 ✓ | 178,816 ✓ |

(Full 14-image table in results-v2.json.)

Honest read:
- **Context modeling works**: ctx beats noctx by ~11–16% on cathedral/photo
  content (mirror 115,030 vs 128,732). It is the single biggest lever so far
  after the predictor.
- **Still behind WebP lossless** on shader previews (115k vs 72k mirror) and
  behind our own med-zstd there too. WebP's edge is LZ77 back-references +
  spatial prediction modes + color cache — none built yet. On photo-ish
  content we nearly match WebP (124,722 vs 118,816) and crush v1 (172,621).
- **Gradient/flat content exposes the missing LZ layer**: per-symbol
  arithmetic coding cannot exploit exact repetition; zstd/WebP dictionary
  matching wins by 50–100× there. Next rung = match/run coding over the
  residual stream.
- **Alpha finding**: WebP lossless via ffmpeg FAILed the hash on every alpha
  image — it rewrites RGB hidden under transparency. Visually lossless,
  not bit-exact. HoloPress2 exact mode preserves hidden RGB (alpha-logo
  576k, PASS); `--visual` mode zeroes it like WebP does, labeled, 2,752
  bytes, FAILs the exact hash by design. A real standard needs both modes
  named honestly — this is exactly the kind of silent behavior the engine
  exists to catch.
- GAP/CALIC predictor and JPEG-LS bias correction were tried and measured
  worse on this content; reverted. Numbers above are MED + contexts.
## v3 — LZ dictionary + color cache + mode selection (2026-12-29)

`holopress3.c` (C; `gcc -O3 -o holopress3 holopress3.c -l:libzstd.so.1`):
single raster pass, per-position token choice — MATCH (LZ77 back-reference
to exact RGBA pixel sequence, hash-chain finder, near distances 1/w-1/w/w+1
coded cheap), CACHE (1024-entry WebP-style color cache), LITERAL (v2
YCoCg-R+A MED residuals, gradient contexts). Token choice is cost-model
driven (estimated literal bits vs match/cache bits). Encoder then also
builds Mode B (plane residual varint stream + zstd-19, dictionary over
residuals) and Mode C (v2 plane-order context arithmetic) and ships
whichever of the three is smallest, flagged in the header. Stored fallback
kept; alpha exact/visual modes preserved. Bench `bench3.py`, data
`results-v3.json`. Bytes; PASS = bit-identical RGBA. (Ablation rows include
mode selection, so they only isolate LZ/cache where token mode wins.)

| image | PNG | WebP lossless | med-zstd v1 | holopress2 ctx | **holopress3** | v3 nolz | v3 nocache |
|---|---:|---:|---:|---:|---:|---:|---:|
| gradient | 2,866 ✓ | 1,570 ✓ | 678 ✓ | 75,300 ✓ | **511 ✓** | 511 | 511 |
| photo-ish | 185,169 ✓ | 118,816 ✓ | 172,621 ✓ | 124,722 ✓ | **124,722 ✓** | 124,722 | 124,722 |
| flat-shapes | 1,898 ✓ | 548 ✓ | 1,053 ✓ | 964 ✓ | **780 ✓** | 780 | 780 |
| noise | 687,631 ✓ | 589,904 ✓ | 794,645 ✓ | 661,053 ✓ | **661,053 ✓** | 661,053 | 661,053 |
| cathedral mandala | 164,510 ✓ | 93,928 ✓ | 142,950 ✓ | 148,738 ✓ | **101,360 ✓** | 111,127 | 124,655 |
| cathedral coffer | 152,238 ✓ | 82,374 ✓ | 124,577 ✓ | 137,801 ✓ | **88,921 ✓** | 93,725 | 119,533 |
| cathedral crypt | 125,471 ✓ | 78,254 ✓ | 114,000 ✓ | 120,132 ✓ | **82,415 ✓** | 98,777 | 93,062 |
| cathedral curved | 124,892 ✓ | 74,638 ✓ | 116,044 ✓ | 115,699 ✓ | **83,772 ✓** | 93,041 | 98,979 |
| cathedral helix | 123,998 ✓ | 73,694 ✓ | 115,403 ✓ | 117,773 ✓ | **76,435 ✓** | 99,547 | 87,505 |
| cathedral mirror | 124,793 ✓ | 71,692 ✓ | 109,055 ✓ | 115,030 ✓ | **79,810 ✓** | 87,496 | 94,680 |
| alpha-logo (junk RGB under α=0) | 584,990 ✓ | 826 FAIL | — | 576,280 ✓ | **574,573 ✓** | 574,959 | 574,632 |
| alpha-gradient | 2,868 ✓ | 578 FAIL | — | 75,365 ✓ | **509 ✓** | 509 | 509 |
| alpha-photo | 334,105 ✓ | 111,202 FAIL | — | 256,256 ✓ | **250,315 ✓** | 256,256 | 247,834 |
| alpha-cathedral | 177,476 ✓ | 106,568 FAIL | — | 158,723 ✓ | **129,461 ✓** | 135,706 | 144,159 |

Honest read:
- **The exposed gradient gap is closed and reversed**: 511 bytes, beating
  WebP lossless (1,570) and med-zstd (678) — residual-stream dictionary
  (Mode B) does what pixel-LZ cannot on smooth ramps. Alpha-gradient 509.
- **Cathedral/shader content: LZ+cache is the win v2 predicted.** Mirror
  nave 115,030 → 79,810 (WebP 71,692; gap narrowed from 60% to 11%).
  Ablations: removing LZ costs ~10%, removing cache costs ~19% there.
  All six previews now land 4–12% behind WebP instead of 40–60%.
- **Photo-ish unchanged at 124,722** (Mode C = v2 stream wins; token
  overhead makes LZ mode lose there) — 5% behind WebP's 118,816.
- **v3 is never worse than v2 on any test image** — mode selection
  guarantees it, at ~3× encode cost (three streams built, smallest kept).
- Flat-shapes 780 still behind WebP 548. Noise 661,053: beats PNG
  (687,631), behind WebP (589,904) — incompressible content, stored
  fallback caps worst case at raw+9.
- Alpha: exact mode PASS everywhere, visual mode FAILs exact hash by
  design (alpha-logo 1,762 vs exact 574,573 — the junk-RGB price, named).
  WebP still FAILs every alpha hash.
- Tried and reverted/logged: greedy match/cache acceptance without a cost
  model (photo 188,606, gradient 89,249 — cache index bits cost more than
  near-zero residuals); literal-cost coefficient sweep 4/6/8/10/12/15 —
  15 best on cathedral, photo flat ≥6. Remaining gap to WebP is spatial
  prediction modes + entropy-group/context refinement; JPEG XL frontier
  still unmeasured (ffmpeg path silently lossy, cjxl not installed).
## v4 — real JPEG XL measured + spatial modes (2026-12-29)

**cjxl installed for real**: `cjxl v0.13.0 5a7da83` static binary from
libjxl GitHub release (tools/cjxl, tools/djxl; deb route blocked on
libgif/libOpenEXR, static tarball worked). Bench `bench_cjxl.py`,
data `results-cjxl.json`; `bench4.py` / `results-v4.json` full table.
Hash-verified RGBA, PASS everywhere for cjxl — including junk RGB
under alpha=0 (alpha-logo PASS, unlike WebP).

| image | PNG | WebP | cjxl e9 | holopress3 | **holopress4** |
|---|---:|---:|---:|---:|---:|
| gradient | 2,866 | 1,570 | 14,313 | 511 | **511 ✓** |
| photo-ish | 185,169 | 118,816 | 119,596 | 124,722 | **124,722 ✓** |
| flat-shapes | 1,898 | 548 | 401 | 780 | **780 ✓** |
| noise | 687,631 | 589,904 | 629,236 | 661,053 | **661,053 ✓** |
| cathedral mandala | 164,510 | 93,928 | 117,764 | 101,360 | **101,360 ✓** |
| cathedral mirror | 124,793 | 71,692 | 91,341 | 79,810 | **79,810 ✓** |
| alpha-logo | 584,990 | 826 FAIL | 545,344 | 574,573 | **574,573 ✓** |
| alpha-gradient | 2,868 | 578 FAIL | 14,308 | 509 | **509 ✓** |
| alpha-photo | 334,105 | 111,202 FAIL | 156,445 | 250,315 | **246,287 ✓** |
| alpha-cathedral | 177,476 | 106,568 FAIL | 122,069 | 129,461 | **129,461 ✓** |

Honest read:
- **The frontier is not where we assumed.** Real cjxl lossless LOSES to
  WebP lossless and to HoloPress on every cathedral preview (mirror:
  cjxl 91,341 vs WebP 71,692 vs ours 79,810) and is 28x worse than us on
  gradient (14,313 vs 511). JXL modular mode is tuned for photos, not
  shader/flat content. It wins flat-shapes (401) and alpha-photo
  (156,445 vs our 246,287) and alpha-logo exact (545,344).
  WebP lossless remains the bar on this content, 4–12% ahead on previews.
- **v4 spatial modes**: Mode D added (16x16 tiles, 8 directional
  predictors chosen by cost, gradient contexts x prev-error bucket).
  It wins alpha-photo (250,315 -> 246,287) and is mode-selected, so v4
  is never worse than v3. Integrating spatial modes / error-bucket
  contexts into the token literal path measured WORSE on cathedral
  (mirror 79,810 -> 81,407 spatial, 80,208 err-ctx) — context dilution
  + mode overhead; reverted, numbers logged here.
- Remaining WebP edge on shader content is entropy coding efficiency
  (ANS + symbol clustering) and match coding refinement, not predictors.
## v5 — rANS entropy coding + symbol clustering (2026-12-29)

`holopress5.c` (C; `gcc -O3 -o holopress5 holopress5.c -l:libzstd.so.1 -lm`):
two new modes, mode-selected against all v4 modes (A token-arith, B
residual-zstd, C plane-arith, D spatial), so v5 is never worse than v4.
- **Mode E**: rANS (12-bit freq precision) over the exact v4 token stream
  (match/cache/literal events unchanged). Residual contexts are
  4ch x 729 gradient contexts x 4 prev-error/cross-channel buckets
  (11,664 contexts), clustered into K shared histograms by cross-entropy
  assignment (K swept 4/8/16/32/64, smallest total incl. overhead wins;
  K=8 chosen on cathedral). Symbols are hybrid-integer tokens
  (split=2: token + raw extra bits). Token type / match length / distance
  class+slot / cache index (1024-symbol histogram) get their own ANS
  histograms. Histogram tables + context assignment ship as a
  zstd-compressed blob (~0.9KB on mirror nave).
- **Mode F**: same ANS/clustering, plane-order residuals (no LZ/cache).
Bench `bench5.py`, data `results-v5.json`. Bytes; PASS = bit-identical RGBA.
cjxl e9 via real tools/cjxl binary (not ffmpeg).

| image | PNG | WebP | cjxl e9 | holopress4 | **holopress5** | v5 ANS-token | v5 ANS-plane |
|---|---:|---:|---:|---:|---:|---:|---:|
| gradient | 2,866 | 1,570 | 14,313 | 511 | **511 ✓** (B) | 69,121 | 69,301 |
| photo-ish | 185,169 | 118,816 | 119,596 | 124,722 | **124,722 ✓** (C) | 155,830 | 126,617 |
| flat-shapes | 1,898 | 548 | 401 | 780 | **664 ✓** (F) | 1,572 | 664 |
| noise | 687,631 | 589,904 | 629,236 | 661,053 | **649,285 ✓** (F) | 649,324 | 649,285 |
| cathedral mandala | 164,510 | 93,928 | 117,764 | 101,360 | **96,891 ✓** (E) | 96,891 | 152,342 |
| cathedral coffer | 152,238 | 82,374 | 113,588 | 88,921 | **84,914 ✓** (E) | 84,914 | 138,289 |
| cathedral crypt | 125,471 | 78,254 | 94,745 | 82,415 | **80,865 ✓** (E) | 80,865 | 122,344 |
| cathedral curved | 124,892 | 74,638 | 89,353 | 83,772 | **81,012 ✓** (E) | 81,012 | 117,966 |
| cathedral helix | 123,998 | 73,694 | 78,469 | 76,435 | **74,154 ✓** (E) | 74,154 | 119,140 |
| cathedral mirror | 124,793 | 71,692 | 91,341 | 79,810 | **77,494 ✓** (E) | 77,494 | 117,734 |
| alpha-logo | 584,990 | 826 FAIL | 545,344 | 574,573 | **563,108 ✓** (E) | 563,108 | 566,290 |
| alpha-gradient | 2,868 | 578 FAIL | 14,308 | 509 | **509 ✓** (B) | 69,191 | 69,362 |
| alpha-photo | 334,105 | 111,202 FAIL | 156,445 | 246,287 | **240,360 ✓** (E) | 240,360 | 261,226 |
| alpha-cathedral | 177,476 | 106,568 FAIL | 122,069 | 129,461 | **122,342 ✓** (E) | 122,342 | 164,363 |

Honest read:
- **ANS + clustering is the win v4 predicted.** Cathedral gap to WebP
  lossless narrowed from 4-12% to **0.6-8.5%** (helix 74,154 vs WebP
  73,694; mandala/coffer/crypt ~3.2%; mirror/curved ~8%). Mode E wins
  every cathedral + alpha image; alpha-cathedral 122,342 now essentially
  ties cjxl e9 (122,069) and beats v4 by 7,119. Noise and flat-shapes
  improve via Mode F. Encode ~0.6s/cathedral preview (all modes + K
  sweep), decode ~0.02s.
- **Where the gain actually came from** (ablations on mirror): cache
  index as ANS symbol instead of adaptive-binary substream
  (79,878 -> 78,284) and finer contexts made cheap by clustering
  (ctx4 buckets: 78,284 -> 77,494). Pure ANS-vs-arithmetic on identical
  modeling was a wash — the modeling is the lever, ANS is what makes
  many-context modeling affordable. Hybrid split 1 and 3 measured worse
  than split 2 (mirror E 77,666 / 77,607 vs 77,494); ctx4 off measured
  worse everywhere on cathedral. K>8 measured worse (histogram overhead
  beats finer clusters at this image size).
- **Photo-ish unchanged** (Mode C 124,722; ANS plane 126,617 still
  behind adaptive arithmetic there — static clustered histograms lose
  to per-context adaptation on noisy photo content). Gradient unchanged
  (Mode B dictionary, 511, still beats WebP 1,570 and cjxl 14,313).
- **Never worse than v4 on any image**, by mode selection. Alpha exact
  PASS everywhere; visual FAILs exact hash by design; WebP still FAILs
  every alpha hash; cjxl e9 PASSes everything including junk RGB.
- Bug caught by the engine during development: histogram alphabet stored
  as u8 truncated the 1024-symbol cache alphabet to 0, desyncing decode
  on cathedral content (photo passed). Fixed to u16; all rows above are
  post-fix hash-verified.
- Remaining WebP edge (~3-8% cathedral, 5% photo): match/literal cost
  model was tuned for arithmetic coding, not ANS symbol costs; WebP also
  has per-tile entropy groups and transform/palette modes. Next rungs:
  ANS-aware token cost model, palette/transform modes for flat content
  (cjxl 401 / WebP 548 vs our 664), cross-channel contexts for plane
  mode (photo).

## Real video benches (2026-12-29) — Joshua's alpha clip + 4K phone footage

Synthetic-frame video numbers above do NOT survive real content. Measured:

### Alpha VJ clip: ProRes 4444, yuva444p12le, 1920x1080, 24fps, 250f, 10.42s, 178,552,139 B source
Reference = decoded RGBA8 (raw 2,073,600,000 B). Alpha: 82.0% fully transparent,
14.1% fully opaque, hidden nonzero RGB under alpha=0 in all 250 frames.
Per-frame SHA-256 verify incl. alpha. Bench `bench_alpha_video.py`,
data `results-alpha-video.json`. (Ours at zstd-9; zstd-19 impractical at 1080p
in the Python harness. Motion16 scoped to 48f, labeled.)

| codec | bytes | frames | verdict |
|---|---:|---:|---|
| holopress-delta-zstd9 | 253,852,544 | 250 | PASS |
| holopress-delta-zstd9 | 47,454,218 | 48 | PASS |
| holopress-motion16-zstd9 | 41,038,957 | 48 | PASS |
| **FFV1 RGBA (bgra)** | **79,409,634** | 250 | **PASS** |
| x264 lossless RGB | 87,128,370 | 250 | RGB PASS, alpha DROPPED |
| FFV1 native yuva444p12le | 193,607,172 | 250 | PASS |

### 4K phone footage: HEVC Main10, yuv420p10le BT2020 HLG, 3840x2160, ~60fps, 1082f, 18.04s, 117,253,730 B source, no alpha
Reference = decoded RGB24, first 240f (raw 5,971,968,000 B). Ours at zstd-3
(zstd-9 measured >11s/frame at 4K in harness), scoped frames labeled.
Bench `bench_footage_video.py`, data `results-footage-video.json`.

| codec | bytes | frames | verdict |
|---|---:|---:|---|
| holopress-delta-zstd3 | 1,582,838,274 (raw60 1,492,992,000 — EXPANDS) | 60 | PASS |
| holopress-motion16-zstd3 | 317,245,858 (raw12 298,598,400 — EXPANDS) | 12 | PASS |
| **FFV1 RGB (bgr0)** | **2,569,775,195** | 240 | **PASS** |
| x264 lossless RGB | 4,172,220,682 | 240 | PASS |

Honest read:
- **Our video codec loses on real content, badly.** Inter-frame delta +
  zigzag + zstd has no intra prediction; hidden RGB junk under transparency
  (alpha clip) and sensor grain (phone footage) are incompressible residual
  noise, and 16-bit zigzag doubles it — phone delta/motion literally expand
  the raw. FFV1's intra prediction + context range coding wins the alpha clip
  3.2x over our delta (79.4MB vs 253.9MB) and beats even the ProRes source
  (178.5MB, itself only visually lossless) by 2.25x at RGBA8.
- FFV1 native 12-bit (193.6MB) is bigger than the ProRes 4444 source because
  ProRes is lossy; mathematically lossless 12-bit costs more. At 8-bit RGBA
  (the VJ pipeline format) FFV1 is the clear archival winner here.
- x264-lossless: no alpha ever; on 4K grain it loses to FFV1 by 62%.
- The synthetic 5x win was content selection, exactly as warned. A real
  HoloPress video codec needs the image codec's intra machinery (MED/context/
  ANS, v5) as keyframes + inter prediction on residuals, alpha-aware
  (visual vs exact hidden-RGB modes), and stored fallback. Until then:
  images near-best, video not competitive — FFV1 is the standard to beat.

## v6 (2026-12-29): DP optimal parse + tile predictors + context tree + symmetry tokens + palette

Mode G: DP optimal token parse (match / hash-cache / literal / MTF /
symmetry-residual runs) with true rANS costs iterated to convergence,
variant sweep over color transform (YCoCg-R / subtract-green / identity) x
predictor x MTF size x cache bits x 32x32 tile predictors (14 predictors
chosen per tile) x MA-style learned context tree (greedy entropy splits over
channel/gradient-quantizer/err-bucket/gradient-bucket/predictor/alpha
properties, tree serialized in file and counted). Palette mode for
<=256-color images. Per-image linear predictor adapter (least-squares,
int8 weights, 32 B counted) fitted and offered to tile/variant choice —
measured: never chosen on cathedral/photo, no gain. Mode-selected against
all v5 modes, never worse than v5. Alpha exact; `--visual` zeroes hidden
RGB and FAILs exact hash by design. Encode is slow (~20-40 s per cathedral
preview, full variant sweep); decode ~0.02 s. Bench `bench6.py`,
data `results-v6.json` (pre-symmetry/adapter build; final sizes below
re-measured with the shipped binary, all hash PASS).

| image | WebP lossless | cjxl e9 | holopress5 | **holopress6** | vs WebP |
|---|---:|---:|---:|---:|---:|
| gradient | 1,570 | 14,313 | 511 | **511** | -67% |
| photo-ish | 118,816 | 119,596 | 124,722 | **120,391** | +1.3% |
| flat-shapes | 548 | 401 | 664 | **444** (palette) | -19% |
| noise | 589,904 | 629,236 | 649,285 | **623,306** | +5.7% |
| cathedral-deco-mandala | 93,928 | 117,764 | 96,891 | **84,073** | **-10.5%** |
| cathedral-nave-coffer | 82,374 | 113,588 | 84,914 | **75,659** | -8.2% |
| cathedral-nave-crypt | 78,254 | 94,745 | 80,865 | **69,373** | **-11.4%** |
| cathedral-nave-curved | 74,638 | 89,353 | 81,012 | **69,462** | -6.9% |
| cathedral-nave-helix | 73,694 | 78,469 | 74,154 | **64,182** | **-12.9%** |
| cathedral-nave-mirror | 71,692 | 91,341 | 77,494 | **65,680** | -8.4% |
| alpha-logo | 826 FAIL | 545,344 | 563,108 | **526,385** | beats cjxl -3.5% |
| alpha-gradient | 578 FAIL | 14,308 | 509 | **509** | beats cjxl |
| alpha-photo | 111,202 FAIL | 156,445 | 240,360 | **213,392** | loses cjxl +36% |
| alpha-cathedral | 106,568 FAIL | 122,069 | 122,342 | **108,169** | beats cjxl -11.4% |

Cathedral set mean **-9.7% vs WebP lossless**; three of six past -10%.
Photo-ish is at its entropy floor: iid noise sigma6 alone is ~4.63 bits/px
x 196,608 px ~ 113.8 KB before the smooth component; WebP 118,816 is
already within ~4% of that floor, so -10% there is information-theoretically
unreachable. Alpha-photo (noise + soft alpha) is the weak spot vs cjxl.
WebP FAILs every alpha hash (rewrites RGB under transparency).

Measured worse, reverted/env-only: copy-predict token (shared or separate
histograms), entropy bands 2/4, 8 err buckets, per-channel tile predictors,
tile size 8/16/64 (32 best), chain 1024, K>64 clustering, tile re-choice
with real costs, gradient-extrapolation tile predictors, symmetry
fold-delta image transform (destroys spatial structure; symmetry as DP
token kept, small gain), linear adapter (never chosen).

### v6 video prototype (keyframe + delta-frame G residuals, fast single-variant)
Bench `bench_video6.py`. Alpha clip 1920x1080 24f: ours **19,816,069 PASS**
vs FFV1 bgra **7,587,499 PASS** — loses 2.6x. Footage 3840x2160: intra
frame 22.3 MB, delta ~22.8 MB/frame vs FFV1 8.96 MB/frame avg (8f
71,643,545). Delta-as-image coding has no motion compensation and hidden
RGB junk / sensor grain dominate; FFV1 remains the video standard to beat.
Real inter coding (motion-compensated residuals with intra contexts) is
the next video step, not delta frames.

## v7 video — motion-compensated residuals (2026-12-29)

Creator: **Joshua Garrett Watts / Holowatts**. Design calls that are his:
exact-vs-visual alpha honesty (visual tier drops invisible RGB under
transparency for cheap delivery; exact tier is the hard differentiator),
never-expand, and honest batch copy ("keep your original" when we can't
beat your file). Credit lives in docs/manifests, not per-file bytes.

`holopress7.c` (C; `gcc -O3 -march=native -o holopress7 holopress7.c -lm`):
keyframe MED+contexts; inter 32x32 blocks splitting to 4x4, modes
SKIP/COPY(MV exact)/MC(MV+residual)/INTRA, diamond motion search with
neighbor+global MV predictors, residuals in YCoCg-R+A, adaptive binary
arithmetic, contexts = channel x pred-gradient(8) x neighbor-residual(4)
x alpha-class(3, alpha coded first — cross-channel context). Alpha exact
default; `--visual` zeroes RGB under alpha=0. `HP_GOP=N` keyframe interval
for seek/edit tiers. Defaults MINB=4 TOPB=32. Hash-verified per frame.

### Alpha VJ clip (ProRes 4444 src, 1920x1080, RGBA8 reference)
| codec | bytes | frames | verdict |
|---|---:|---:|---|
| holopress7 exact | 7,731,946 | 24 | PASS |
| FFV1 bgra | 7,587,499 | 24 | PASS |
| holopress7 exact | 82,045,284 | 250 (full) | PASS (SHA-256 match) |
| holopress7 visual | 81,667,114 | 250 (full) | PASS vs visual ref |
| **FFV1 bgra** | **79,409,634** | 250 | **PASS** |
| v6 delta prototype | 19,816,069 | 24 | PASS (2.6x behind FFV1) |

From 2.6x behind FFV1 to **+1.9% (24f) / +3.3% (full)**. Visual tier only
0.5% smaller than exact on this clip: hidden RGB under transparency is
mostly static/predictable, so exact costs little here — exact is cheap
insurance on real VJ content, unlike synthetic junk-under-alpha.
Encode ~12.5s/24f uncontended (~0.5s/frame 1080p), decode ~2.8s/24f
(~8.6 fps single-thread; edit tier needs faster decode / GOP).
GOP=12 costs +0.45% (7,766,603 vs 7,731,946, 24f) for seekability.
Measured worse, reverted/off: JPEG-LS bias correction (7,997,702),
neighbor-residual prediction (8,046,673). Alpha-class contexts: -1.6%.
32-top blocks and 4x4 split each helped.

### 4K phone footage (3840x2160, 8f, RGBA ref; source HEVC lossy)
| codec | bytes | verdict |
|---|---:|---|
| holopress7 exact | 136,509,176 | PASS |
| **FFV1 (bgr24)** | **71,643,545** | **PASS** |
Grain still beats us 1.9x: FFV1 intra contexts >> our residual contexts
on sensor noise. Alpha/VJ content is near-parity; camera grain is not.

## Real frames bench (2026-12-29) — hp6 fast tier vs WebP vs cjxl e9
Bench `bench_real.py`, data `results-real.json`. Hash-verified; decode =
min of 3. Encode times contended (parallel benches), decode comparable.
hp6 default (full sweep) alpha-1 exact: 262,936 B, enc 521s, dec 0.579s —
default sweep is impractical at 1080p; fast tier is the edit-tier path.

Alpha frames 1920x1080 RGBA (~82% transparent), bytes:
| frame | hp6 fast exact | hp6 fast visual | WebP lossless | cjxl e9 exact |
|---|---:|---:|---:|---:|
| alpha-1 | 279,326 PASS | 279,315 | 289,110 FAIL exact | **230,995 PASS** |
| alpha-2 | 260,090 PASS | 260,081 | 284,378 FAIL exact | **215,648 PASS** |
| alpha-3 | 344,051 PASS | 344,035 | 389,734 FAIL exact | **289,370 PASS** |
| alpha-4 | 286,228 PASS | 286,216 | 297,974 FAIL exact | **238,396 PASS** |
Decode: hp6 ~0.25-0.30s, WebP ~0.28-0.30s, cjxl ~0.64-0.71s.
**cjxl wins exact on real alpha frames by ~17%** (opposite of cathedral
previews, where we beat it). We beat WebP size and WebP FAILs exact on
every alpha frame (also FAILs visual-ref: its hidden-RGB rewrite is not
zeroing). Visual tier saves ~0% here — hidden RGB is predictable.

Footage frames 2160x3840 portrait RGB (exact vs extracted 8-bit frame;
source HEVC lossy), bytes:
| frame | hp6 fast exact | WebP lossless | cjxl e9 |
|---|---:|---:|---:|
| footage-1 | 9,982,826 PASS | 10,391,150 PASS | **8,907,548 PASS** |
| footage-2 | (OOM under contention; visual 5,139,767 PASS exact) | 5,364,396 PASS | **4,164,041 PASS** |
| footage-3 | 5,140,134 PASS | 5,354,850 PASS | **4,179,538 PASS** |
| footage-4 | 5,192,230 PASS | 5,431,350 PASS | **4,194,614 PASS** |
We beat WebP lossless ~4% on real footage frames; cjxl e9 beats us ~19%.
Decode 8.3MP: hp6 1.6s (footage-1 11.6s outlier under contention),
WebP 0.9-3.1s, cjxl 2.8-4.6s. Encode hp6 fast 79-190s contended vs
WebP 13-20s, cjxl 35-69s. Decode speed/seekability/edit tiers matter
alongside ratio (Joshua's dissemination vision): fast tier + GOP +
faster decoder are product requirements, not afterthoughts.

## Never-expand store fallback (2026-12-29)
hp6 output bound, hash-verified: **<= RGBA raw + 9** always; **<= RGB
raw + 10** when alpha is constant (new stored-RGB submode). Noise row
explained: RGB uniform noise entropy floor = 589,824 B; WebP 589,904
(raw+80); hp6 was 623,105 (+33,281: YCoCg transform expands noise —
Co/Cg entropy >8 bits/ch — plus coded alpha plane). Now stored-RGB:
589,834 PASS. Random RGBA noise: 786,441 = raw+9 PASS.
Joshua's pushback stands: raw-in-our-container is less accessible than
PNG today — fallback is a safety floor, not a selling point. HoloAlley
rule: if we can't beat the user's existing file, say "keep your
original" and don't convert (batch copies it unchanged).

## v8 video — FFV1 BEATEN on alpha clip (2026-12-29)
Joshua's headline target: "we have to beat ffv1". Three parallel attacks
(work-vid entropy, work-img motion/RD, work-speed transform), winners
integrated into `holopress8.c` (HPV8 header; entropy defaults + subtract-
green transform + Paeth intra, all header-signaled, env-overridable).

24f alpha clip (FFV1 7,587,499):
- entropy/contexts alone: 6,882,776 (-9.3% vs FFV1). Biggest lever: sign
  context from neighbor residual signs (-340,641), then adaptation rate
  1/16 (-105,430), remainder bit-position contexts (-68,701),
  alpha-neighbor ctx (-45,965), INTRA/MC context split (-40,215),
  prob persistence across frames (-22,827), finer buckets in combo.
- motion/RD alone: 7,384,891 (-2.7% vs FFV1; rect splits biggest lever,
  encode 9m33s/24f — NOT merged yet, headroom remains).
- transform alone: subtract-green 7,333,824; Paeth intra 7,403,401.
- **integrated v8: 6,456,114 PASS (-14.9% vs FFV1)**. Ablations on top of
  entropy: SG -340,929, Paeth -90,796. Visual 6,413,771; GOP=12
  6,499,974 (+0.68% seekability). Encode ~21s/24f 1080p.

**Full 250f alpha clip exact: 67,422,190 bytes, cmp + SHA-256 PASS**
(56c5b7a0... both). FFV1 bar 79,409,634 (re-measured this session:
79,750,427, hash PASS). **HoloPress beats FFV1 by ~15% on Joshua's
alpha VJ clip, exact alpha included.** Encode 3m47s, decode 40s
(~6.3 fps single-thread — decode speed still the edit-tier gap).

4K grain footage 8f: v8 89,270,515 PASS vs FFV1 71,643,545 — behind
1.25x (was 1.9x in v7). Grain remains FFV1's home turf; alpha/VJ is ours.
Next headroom: merge motion/RD wins (rect splits, half-pel, min-2) into
v8 contexts; faster decoder; image-side cjxl real-frame gap unchanged
this round (priority was FFV1).

## Test environment + cross-test + v9 + cjxl-gap round (2026-12-30)
Creator: Joshua Garrett Watts / Holowatts. Exact-vs-visual honesty,
never-expand, honest batch copy are his design calls.

### hpbench.py — one-command environment
`python3 hpbench.py` = synthetic14 + real8 + alpha 24f + footage 8f;
--quick/--images/--video/--real/--full/--resume/--only. Hash-verified
(SHA-256 exact RGBA, visual vs visual ref), table + results-cross.json,
versions + binary hashes recorded, cathedral six pinned, seeds fixed.
Corpus expanded: corpus/ 11 extra extracted frames (manifest.json).
Docs: BENCH.md. 16-bit trap caught: real-frames PNGs are 16-bit;
cjxl must be fed 8-bit PNG from RGBA8 reference or it inflates ~5x.

Cross-test headline (default run, % vs best exact-passing competitor):
gradient WIN -67.5% (511 vs WebP 1,570); shader/cathedral WIN -9.7%
total (428,429 vs WebP 474,580); noise tie (589,834 vs 589,904);
photo lose +1.3% (120,391 vs WebP 118,816); flat lose +10.7% vs cjxl;
alpha-synthetic lose +1.2% total (wins 3/4, alpha-photo +36.4%);
alpha-vj images lose +20.0% vs cjxl (WebP FAILs exact+visual all 4);
grain images lose +18.7% vs cjxl, beat WebP -4.1%; alpha video 24f
WIN -14.9% vs FFV1; grain video 8f measured WIN -6.2% (see below).
All HoloPress exact rows PASS.

⚠ Footage discrepancy UNRESOLVED: hpbench measured hp8 footage 8f
67,170,109 PASS twice byte-identical (FFV1 71,639,232), vs v8 section
89,270,515. Orientation ruled out 2026-12-30: 2f portrait 16,988,633
vs landscape 17,046,742, decode SHA PASS. Same binary sha in hpbench
JSON; alpha clip reproduced exactly. hpbench is canonical harness
going forward; treat 89.27M as suspect (pre-integration/different env).

### v9 — motion/RD merged (work-merge/holopress9.c)
HP9_MOTION=1 (header-signaled; default-off byte-identical to v8
verified): DP partition quad+rect splits, half-pel, min-2, merge MV,
RD retuned for v8 entropy. 24f alpha exact 6,303,087 PASS (-2.37% vs
v8, -16.9% vs FFV1). Full 250f exact 66,285,868 cmp+SHA PASS
(-1.69% vs v8 67,422,190; -16.5% vs FFV1 79,409,634; encoded 5x50f
segments GOP50, single-stream slightly smaller). Decoder +20%:
6.6->7.9 fps 1080p (format-neutral opts, decodes v8 streams).
Bug fixed: top-right sign ctx reading uncoded pixel desynced seek/
segment concat; memset RES=0 per keyframe — port to holopress8.c.
4K grain 2f: motion +813 B worse, encode 20x slower — grain gains
nothing from motion/RD. Encode speed remains edit-tier gap.

### cjxl real-frame gap shrunk ~4x (work-cjxl/, Mode D+)
Bug found: fast-tier tilepred argmin p<15 scored only 0-13, unscored
predictor 14 always won -> G was broken in fast tier; fix format-
neutral, land regardless. Mode D+ levers: subtract-green, adapt 1/16,
alpha-bucket+pattern ctx, fine gradient quantizer, N-err/mode ctx,
mode-continuity. Exact PASS: alpha-1 242,074 (cjxl 230,995, gap
+20.9%->+4.8%; beats 521s default sweep 262,936 at ~2s encode),
alpha-3 306,201 (cjxl 289,370, +5.8%), footage-3 4,483,503 (cjxl
4,179,538, +7.3%). Configs content-dependent: trial-encode both D+
configs, mode-select, never worse. Not yet merged into holopress6.c.

## Rival cross-test round (2026-12-30)
Philosophy (Joshua): learn and do better — bench rivals, steal ideas
license-clean, beat them measured. Honest copy-if-can't-compress batch
stays. All benches hash-verified exact on our corpus vs results-cross.

- **fm4 v0.1.0 (Apache-2.0) BEATS hp6 everywhere**: cathedral6
  384,803 vs hp6 428,429 (-10.2%); photo 118,266 (beats WebP/cjxl);
  gradient 460 vs 511; alpha-1 bytes-mode 261,607 (no alpha mode;
  cjxl 230,995 still wins); footage-3 4,256,137 (cjxl 4,179,538,
  +1.8%). Claim ~5% vs JXL photos NOT general (vs e9: -1.1% photo,
  +1.8% footage). Cost: 0.38 MB/s enc/dec, ~240-350MB tables.
  Steal: bit-level context-mixing max-ratio tier, online OLS predictor
  blend, 2-D match as soft probability, exact-colour/disagreement ctx,
  APM/SSE calibration. rivals/fm4/RESULTS.md
- **ZX-Codec 2.2.2 (closed encoder, EULA 30-day eval used; expires
  2027-01-28, delete rivals/zx venv/wheel/zxi by then)**: hp6 beats it
  on size everywhere (cathedral RGB 841,150 vs 428,429; alpha-1
  436,106 vs 279,326; footage RGB parity 5,127,813). ZX wins speed
  (decode 16-125x hp6). Steal: named fast/compact presets, tiles,
  constant-channel elision, decode-into-buffer. rivals/zx/REPORT.md
- **NBLI/fNBLI v0.4 (GPL-3.0 ideas only, RGB no alpha)**: cathedral
  708,244 best vs hp6 428,429; gradient catastrophe 31,630 vs 511;
  footage-3 4,489,990 (-ga) beats hp6-fast, cjxl still wins; photo
  beats hp6 ~1%. "Beat JXL" false vs e8/e9. Steal: few contexts +
  rich bias correction, activity quantization, online LS predictor.
  rivals/nbli/RESULTS.md
- **Recursor RARE-V5: untestable** — no public code/license, author
  abandoned; +41% ratio claim = -28.9% bytes vs FFV1 on 1s YUV clip,
  x264 59.7% smaller than RARE. rivals/recursor/REPORT.md
- **QLIC 1.5.0 (encoder AGPL, decoder Apache): NOT YET BENCHED** —
  execution-risk block; needs Joshua explicit go to build/run cloned
  Rust (rustup install + cargo build in rivals/qlic/). Claims RGB
  -8.1%, RGBA -15.9% vs JXL e10 on their 5,997-image corpus.

Next targets: fm4 is the size bar on cathedral/photo (context-mixing
tier + OLS blend); cjxl remains bar on real alpha/footage frames;
QLIC pending approval.

### QLIC rival bench (2026-12-30, approved by Joshua)
Built + benched hash-verified exact, workers=1 (rivals/qlic/REPORT.md,
bench_raw.json). QLIC cathedral x6 442,734 vs hp6 428,429 (hp6 wins);
photo 118,070 beats WebP/cjxl/hp6; footage-3 4,161,189 edges cjxl;
gradient 8,752 / flat 901 / alpha-1 289,967 lose badly. Vendor
−8.1%/−15.9% vs JXL claims do not generalize to our corpus. fm4 remains
cathedral size bar (384,803). Ideas only (AGPL encoder).

## Rivals + D+ merge + grain + audio + adopt round (2026-12-30)
Creator: Joshua Garrett Watts / Holowatts. Philosophy (his words):
learn from everyone, do better; take what's already better where
license allows. Exact-vs-visual honesty, never-expand, honest batch
copy are his design calls. Headline: "Lossless media compression,
pushing towards the limit." Three fronts: images, video, audio.

### Rivals measured on our corpus (hash-verified exact)
- **fm4 (Apache-2.0)**: cathedral6 384,803 (hp6 428,429, WebP
  474,580), gradient 460 (hp 511), photo 118,266 (beats WebP),
  footage-3 4,256,137 (cjxl 4,179,538), alpha-1 bytes-mode 261,607.
  Slow ~0.3 MB/s. Context-mixing archive tier — ADOPTED (below).
- **QLIC 1.5.0 (encoder AGPL, ideas only)**: cathedral 442,734
  (+3.3% vs hp6), photo 118,070 (win), footage-3 4,161,189 (win,
  -0.44% vs cjxl), gradient 8,752 / flat 901 / alpha +24-25% vs cjxl
  (weak). Vendor "16% under JXL" claim does not hold on our corpus.
  Steal: fitted-predictor photo engine, budgeted tournament.
- **ZX 2.2.2 (closed EULA, eval expires 2027-01-28, delete
  rivals/zx venv/wheel/zxi then)**: ~2x hp6 size cathedral/alpha,
  parity footage-3; wins speed 16-125x decode. Steal: named speed
  tiers, tiles/parallel decode (public spec ideas).
- **NBLI/fNBLI (GPL-3.0, ideas only)**: cathedral ~722k total,
  gradient 31-39k — not size-competitive here; photo ~118.8k tie.
- **Recursor RARE-V5**: no public code, untestable; claim audit in
  rivals/recursor/REPORT.md (ratio-vs-size framing trap noted).

### Mode D+ merged into holopress6.c
Trial-encode original D + both D+ configs + all modes, smallest wins,
never worse by construction; tilepred argmin bug fixed. Fast tier:
alpha-1 242,074 (+4.8% vs cjxl, was +20.9%), alpha-3 306,201
(+5.8%), footage-3 4,483,503 (+7.3%); cathedral fast total 448,714
(beats WebP fast). Default sweep byte-identical (cathedral 428,429).
Details work-cjxl/MERGE.md.

### fm4 archive tier adopted (work-adopt/)
License audit: fm4 Apache-2.0 code usable w/ attribution; QLIC
encoder AGPL / NBLI GPL ideas-only; ZX closed. Vendored fm4 verbatim
+ LICENSE/NOTICE, tournament hpmax.py: cathedral6 384,899;
**alpha-1 split routing 229,762 beats cjxl 230,995 exact** (needs
alpha-2/3/4 verification); footage-3 4,256,153. Never-worse by
construction. Integration: hdr[3]=2 signaling, --archive flag,
scout gate. Plan work-adopt/PLAN.md.

### Grain footage vs FFV1: discrepancy resolved, -18.6%
89.27M was wrong-dims encode (portrait stream, landscape header).
Real hp8 67,170,109 (-6.2% vs FFV1 71,639,232). Bugs fixed: PREV
stride (W%32!=0), top-right uncoded reads, const-alpha coding.
hpG grain config (fitted 8-tap predictor, per-channel predictors,
adapt 1/64, cross-channel ctx): **58,310,474 PASS, -18.6% vs FFV1**;
GOP1 all-intra 58,864,207 (-17.8%, seekability ~free). hp9 motion
63,723,548 (-11%, 30min enc — wrong lever). Details work-grain/.

### Audio front opened (work-audio/)
Prototype hpa (LPC+LMS+context-mixed arithmetic) beats FLAC-12 on
8/10 files hash PASS: sketch (his WAV, dual-mono) -9.1%,
footage-aac -0.4% (exact vs decoded PCM, lossy source), pad -18.8%;
loses syn-sweep +8%. fm4 audio beats hpa everywhere (empirical bar;
FLAC->fm4 gap 6.5% footage / 11.4% sketch). Indie FLAC successors
researched (FLQ, PETAL/Junco most credible, claims unverified, not
run). Third bar justified as gap-to-best-known with caveats, after
real stereo/24-bit masters + reference WavPack -hx.

### Blindspot roadmap (handled vs queued, evidence only)
1. Name collision: HoloPress exists (Holograph Press Works EPUB).
   QUEUED: trademark/domain/package check before dissemination.
2. Rival sandboxing/license audit: DONE above; ZX deletion
   scheduled 2027-01-28 expiry.
3. Decoder safety: PARTIAL (invalid cfg rejected, never-expand);
   QUEUED fuzzing/corrupt/bomb tests.
4. Metadata/color: QUEUED ICC/EXIF/16-bit/HDR/premultiply, GPS
   strip option. (16-bit trap documented in hpbench.)
5. Format governance: PARTIAL (header signaling, old-decoder
   rejection verified); QUEUED frozen spec + conformance files.
6. Corpus fairness/speed/memory/battery: PARTIAL (hpbench,
   decode times); QUEUED broader corpus, memory/battery metrics.
7. Batch safety: PARTIAL (hash PASS, copy-if-can't-beat, manifest);
   QUEUED resume/>4GB/never-delete hardening tests.
8. Adoption: QUEUED decoder distribution, thumbnails, seek
   (GOP measured), error resilience.

## Round 2026-12-30b — archive routing v2 beats cjxl on all real frames; hardening; audio parked
Creator: Joshua Garrett Watts / Holowatts. Joshua: "Keep going", then
audio waits until after image+video updates (parked, work-audio2/PARKED.md).

### Images (work-img2/RESULTS.md, hash-exact PASS)
Archive routing v2: alpha plane as fm4 image (width W/3) + level 5 beats
cjxl e9 exact on all 4 alpha frames (225,852 / 212,337 / 286,915 /
230,344; total 955,448 vs 974,409, -1.95%). Subtract-green + L5 beats
cjxl on all 4 grain frames (8,597,127 / 3,976,677 / 3,995,490 /
4,029,435; total -3.95%). SG is content-dependent (loses alpha, wins
grain) — tournament, never force. Dead: per-plane bytes, RGBA-as-image,
bands, bytes-RGBA, hybrid, L5 bytes. Archive decode ~241MB RSS,
single-thread batch tier; remaining gap is speed, not size.
Site IMAGES bar 96.6% -> ~97.8% (equal class weight vs best measured);
VIDEO at best measured (true floor unknown, labeled as such).

### Hardening (work-harden/RESULTS.md, SPEC.md, METADATA.md, conformance/)
Original decoders crash-prone under fuzz (hp9: 100 crashes/200 iters).
Hardened copies: hp6 300/300 + hp9 200/200 ASan/UBSan clean, 1778
truncation/bit-flip variants 0 bad, 10/10 bombs rejected, valid files
byte-identical (54 hp6 + 14 hp9), format unchanged. Image decode
alpha-1 Mode G 0.285->0.152s (-47%); video decode neutral. SPEC v1
frozen draft + 46 conformance vectors (hardened 46/46, orig 36/46).
Metadata: HPM1 sidecar prototype, GPS stripped by default. Merge of
hardened sources into holopress6.c/work-merge still pending decision.

### Audio parked (work-audio2/)
hpaudio2 Hann-windowed LPC: sweep -40.5%, pad -39.2%, 24-bit verified;
beats FLAC-12 17/19 (18/19 tournament), 167 rows hash-PASS. No headline
bar: no true-stereo/24-bit master on VM, dirty-mp3 +3.1% vs FLAC-12,
fm4 audio still ahead. Resume conditions in PARKED.md.

## Research batches 2+3 (2026-12-30) — classical + neural steals, adoption
Full docs: research/batch2-classical-adoption.md, research/batch3-neural.md.
Batch 2 ranked: CALIC/JPEG-LS bias cancellation retry with texture+energy
contexts (prior HP_BIAS/GAP dead on wrong contexts); online OLS multi-tap
fixed-point deterministic (zero transmitted coeffs, float desyncs — int
only); JXL weighted predictor + MA-tree properties (WGH, Prev-channel,
local diffs; learned tree vs 221k-context dilution; BSD-3 ideas); delta
palette (143 exact entries) + large palette to 4096 RGBA for flat gap
(+10.7%); interleaved rANS lanes (Giesen, bounded renorm) + slices for
decode speed. Adoption decoder-first: frozen spec+vectors+fuzz (have
draft+46), single-file C reference decoder Apache-2.0 (dual-license
LGPL-2.1+ for FFmpeg path — Apache alone blocks it), WASM viewer,
FFmpeg decoder+FATE, royalty-free patent pledge modeled on libjxl
PATENTS, name-collision check before dissemination.
Batch 3 ranked: value sets (PerLIC arXiv:2611.37389 / FLIF) cheapest big
win alpha/shader — membership+escape adaptation to binary coder, zero
transmitted set; tiny int8 MLP head ~11.5k params integer-only (offset+
scale, FMT integer CDF costs 0.0023 b/v); per-image/GOP low-rank adapter
archive tier bytes honestly counted, tournament vs fm4; online logistic
mixing + APM over existing models. Avoid transformers/LLM predictors.
Exact alpha untested in lit = differentiator bench. Audio parked
(FLQ/PETAL later). Nothing claimed until hash-exact measured.

## Drive corpus broadening (2026-12-30c, corpus-drive/)
Joshua approved grabbing test material from his Drive. 12 items under
generic class labels only (privacy: aggregate numbers published, no file
contents/names): 6 photos, 5 flat/logo (4 measured + 24MP logo), 1
screenshot. hp6-fast + archive (hpmax fm4 routing L4, <=6.5MP only) vs
WebP lossless vs cjxl e9, SHA-256 exact RGBA8 (JPEG sources: exact vs
decoded pixels). Data: corpus-drive/results-drive.json, bench_drive.py.
- PHOTO (6): HoloPress smallest on ALL 6. Total ours 11,920,961 vs
  cjxl 13,252,266 (-10.0%) vs WebP 13,967,540 (-14.7%). Archive only
  ran on 2/6 (>6.5MP skipped), so more headroom unmeasured.
- SCREENSHOT (1): archive 242,714 smallest, -17.1% vs cjxl 292,922,
  -19.6% vs WebP.
- FLAT/LOGO (4 measured): ours 773,148 vs best-per-item 764,193
  (+1.17%); cjxl wins 2 transparent logos, we win flat-art + 1 logo.
  WebP FAILs exact alpha on transparent logos (again). 24MP logo:
  hp6 encode timed out 900s / OOM under parallel load (not measured
  solo); cjxl 57,633 exact, WebP 57,426 FAIL. Encode speed/memory on
  huge flat alpha is a real gap.
- Site build 12: real photo/flat/screenshot classes added alongside
  synthetic (no swapping), IMAGES bar 97.8% -> 98.3% (equal class
  weight vs best measured; floor=best measured, true floor lower).

## Implementation round 2026-12-30c — ranked steals + flat swarm + encode speed
Creator: Joshua Garrett Watts / Holowatts. Audio parked. All rows
hash-exact SHA-256 PASS, never-worse tournament, measured only.

### Images (work-img3/RESULTS.md, 168/168 PASS)
- **Value sets KEEP** (win of round): per-class auto-off membership
  model; alpha-1..4 total 1,024,337 -> 1,017,041 (-0.71% vs fast),
  alpha-photo -0.96%, neutral gradient/grain/noise controls. Still
  behind cjxl/archive on alpha-1 (240,313 vs 230,995/225,852). Next:
  host in G literal path (D-hosting caps cathedral).
- **CALIC bias KILL**: wins photo only; cathedral +3.4%, alpha +1.1%.
- **Online OLS KILL raw** (RLS diverges, collinear taps), tile form
  marginal (cathedral -1.5% vs D base, alpha-photo +8.4%).
- **Delta+large palette KEEP gated**: flat-shapes 439 (hp6 444,
  cjxl 401 still ahead); gated out >16,384 uniques.

### Grain video (work-vid3/RESULTS.md)
- **Variance-scale contexts KEEP**: 8 activity buckets replacing
  gradient dimension; foot8 58,310,474 -> **57,946,080 PASS
  (-19.1% vs FFV1)**, GOP1 seekable -0.92% on crop4, alpha control
  -0.44%. Dec +15-25% (inline set_var before integration).
- **Clean-reference prediction KILL**: all forms lose (grain is
  correlated texture MC exploits, not independent noise).

### Interleaved rANS (work-rans/RESULTS.md)
Real alpha-1 symbol stream: 4 lanes decode 3.07x single-lane,
+0.003% size (+4B/lane); 8 lanes 3.92x. Entropy ~63% of plane
decode => end-to-end est. 1.75x @4 lanes (predictor-bound after).
Per-slice static CDFs shrink alpha-1 -6.9% (8 slices). Adopt
4-lane + alias decode in hp6 ANS; slices = parallel tier.

### Flat logos (work-flat/RESULTS.md)
13 real items: hp6flat 1,478,608 vs cjxl 1,472,436 (+0.42%);
best-known per item incl archive 1,384,738 (-5.96%). **24MP
flat-alpha timeout/OOM fixed: 42,774 PASS vs cjxl 57,633 (-25.8%)**.
New site class (bar dips honestly as corpus broadens).

### Encode speed (work-speed/RESULTS.md)
Hotspot: fast tier trial-encoded 8 modes, ~95% losing-mode time on
photo. Exact fixes byte-identical 1.4-1.9x; tiers: fast 4.0-7.4x
less CPU size delta 0 (cathedral +100B), edit 18-32x less CPU.
610s photo -> edit tier identical 1,521,633 B at 2.39s enc_cpu.
24MP encodes all tiers, RSS bounded. Parallel bands need >=512 rows.

### Packaging
Single zip + one Download button on site (Joshua direction):
holopress.zip = README + build.sh + image/video sources + REPORT.

## Image get-better round 2026-12-30d (candidates only, no install/push)
Joshua: get better first. Five lanes on work-cjxl2 base, hash-exact,
never-worse tournament, mainline/site untouched.
- **Value sets in G (work-vs2) KEEP big**: mirror fast 69,672->65,321,
  archive 65,680->64,397; coffer archive 75,659->72,571; alpha-photo
  archive 213,392->177,581 (cjxl 156,445 ahead). Exact-G keyed sets lever.
  Alpha-1..4/screenshot gated (=base). 175/175 PASS.
- **G contexts (work-gctx) KEEP small**: prevres cathedral6 -0.30%
  isolation, maxerr+prevres alpha isolation -5.1%; tournament wins
  mirror fast 69,342, alpha-photo fast 225,027. Product contexts KILL.
- **fm4 predictor mid-tier (work-mid) KILL**: never wins, +36-45% vs
  fm4 except photo +6.6%; premise corrected — fm4 gain is bit-mixer
  contexts, not predictor alone. Decode 4.6-6.5 MB/s/core.
- **Tiny int8 MLP (work-mlp) KILL standalone**: loses everywhere
  (+6.4% photo to +77.6% alpha-photo), decode 0.4 MP/s. Revival only
  as context/mixer inside G/D.
- **Per-image adapter (work-adapt) KILL ship**: 0.2-1.9% vs G base,
  0/7 vs fm4; photo near-miss 118,495 vs fm4 118,282.
Next: combine VS2+Gctx candidate, exact-G cascade in D+/J host for
real alpha, cathedral remaining six, then Joshua go for install/push.

## Image round 2026-12-30e (candidates only, no install/push)
Joshua parallel with Grok — measured, hash-exact, never-worse, clean
for cross-learning. Mainline/site untouched.
- **Cathedral six (work-cath6) 48/48 PASS**: VS2 generalizes all six.
  vs2-archive total 410,985 vs base-archive 424,949 (-3.29%), WebP
  474,580 (-13.40%), cjxl e9 585,260 (-29.78%); vs2-fast 417,514
  (-5.52% vs base-fast). Gctx-fast -0.32% only. fm4 384,803 still bar
  (+6.80% behind). Keep both VS2 channel orders.
- **Combine VS2+Gctx (work-combine) 102/102 PASS**: union+fusion.
  Cathedral6 fast 417,453; alpha-photo fast 174,128, archive 171,393
  (cjxl 156,445, gap +9.6%); alpha-cathedral 94,627 beats cjxl/WebP;
  mirror archive 64,135. Maxerr-in-VS2 KEEP, prevres-in-VS2 KILL
  (redundant with exact-G key). CPU cost ~5x base-fast; scout gate next.
- **Exact-G cascade (work-cascade) 217/217 PASS**: D+ host wins real
  alpha, J-core wins alpha-photo/cathedral. Alpha-1..4 fast total
  1,017,041->994,482 (-2.2%, +2.1% vs cjxl); alpha-photo 173,892
  (+11.2% vs cjxl); mirror 63,613. Mechanism: low prob floor 1..4095
  flipped alpha-1 247,792->239,378 (membership tax).
- **Flat2 (work-flat2) gaps closed**: flat-shapes archive 423->324
  (cjxl 401), screenshot 294,028->291,999 (cjxl 292,922), 13-item
  flat/logo best-known 1,402,190 (-4.77% vs cjxl), fast -2.51%
  never-worse 14/14. Eq6 neighbor-equality main lever. Remaining
  cjxl wins: flat-art-13, flat-logo-10 (+0.4%), alpha-4.
Next: merge combine+cascade+flat2 into one candidate (hdr12 collision
cascade vs flat2 to resolve), scout gates for CPU, then Joshua go
for install/push.

## Image merge3 round 2026-12-30f (candidate only, no install/push, site frozen)
Joshua: codec only, keep getting better toward perfect lossless.
combine+cascade+flat2 merged into ONE candidate (work-merge3):
cascade hdr[3]=12, flat2 renumbered 12->13, HP_MERGE3=1 enables all,
cand_hdr8 reset fixed, exact-token HP_CAND. Hash-exact, never-worse
tournament vs combine base.
- Fast 34 items 68/68 PASS: total 6,311,036 vs base 6,396,700
  (-1.34%), 24 wins/10 ties/0 losses. Alpha-cathedral 83,825,
  alpha-1..4 994,482, flat-shapes 325, screenshot 291,999.
- Archive 32 items 64/64 PASS: 4,714,479 vs 4,769,169 (-1.15%),
  16/16/0. Cathedral six 408,568 (WebP -14.7%, cjxl -30.2%, fm4
  384,803 still bar +6.2%). Archive photo-phone-1 1,484,249 Mode J
  (-5.7% vs cjxl), 24MP logo archive 38,135.
- Vs fresh cjxl e9/WebP exact: best-of-tiers 6,265,334 vs public
  best-per-item 6,416,109 (-2.35%), win 22/lose 12. Flat14 -4.89%
  vs cjxl. Losses: footage crops +11-12%, alpha-photo +9.6%,
  art-13 +4.8%, alpha frames +2.1% total.
- Scout gates CPU: fused VS2 only if plain<=tournament best;
  cascade skipped when flat2 winning (lost 9/9); cascade single-host
  (J if VS2 winning or const alpha, D if alpha-varying; first rule
  regressed photo-phone, caught+fixed+reverified); flat2 var44 skip
  uniq<=4096. Scout re-bench sizes identical, wall sum ~halved.
Next: cascade in full Mode J, gctx in cascade D host, per-tile
cascade gate, flat2 DP token choice, photo/footage predictor.
Install/push still Joshua go.

## Image round 2026-12-30g — 30f next levers (candidates only, no install/push)
Creator: Joshua Garrett Watts / Holowatts. Five lanes on merge3 base,
hash-exact SHA-256, never-worse tournament, site frozen. NOTE: four
lanes independently took hdr[3]=14 — integrator must renumber
(jcasc/cascgctx/tilegate/photopred); flatdp is format-free.
- **Cascade in full Mode J (work-jcasc) KEEP gated**: stripped-J/SG
  form wins, full-mask KILL (cluster init poison, RCT scout
  cascade-blind). Fast 15 items -0.53%, archive 8 -1.25%;
  alpha-photo 169,346 (cjxl gap +8.2%), cathedral six archive
  404,200 (fm4 384,803, +5.0%). 356/356 PASS.
- **Gctx in cascade D (work-cascgctx) KEEP**: max_error replaces
  W/N-err slots + esc split; prevres KILL host-relative. Alpha-1..4
  994,482->975,830 (-1.88%, cjxl gap +2.1%->+0.15%, fm4 +2.13%).
  358/358 PASS.
- **Per-tile cascade gate (work-tilegate) KEEP both-mode**: 64x64
  tile-channel flags, fast 12 items -0.24%, flat-art-13 -4.0%
  (cjxl +1.6%), alpha-cathedral 82,439. Replace-mode + encode-CPU
  claim KILL; decode -12..-39%. 36/36 PASS.
- **Flat2 DP tokens (work-flatdp) KEEP, no format change**: DP over
  prev-token-class state, alternating empirical/true rANS costs.
  Flat14 iso archive -2.67%, screenshot 281,070 (cjxl -4.0%),
  flat-logo-10 71,628 (gap closed, cjxl -7.6%). 71/71 PASS.
  Encode trial 4-5x greedy, decode unchanged.
- **Photo/footage Mode P (work-photopred) KEEP**: per-channel x24
  regime LS correction on MED, 25-tap stencil + cross-channel
  terms. Footage-1 262,933 beats cjxl -1.5% (was +11-12% loss),
  footage-3 +1.4%, alpha-photo 166,287 (+6.3%), photo-ish 116,727
  beats cjxl/WebP. Guards tie; B/px gate skips cascade content.
Next: merge five lanes (renumber hdr14s, resolve overlaps:
jcasc vs tilegate vs cascgctx alpha/cathedral wins, photopred vs
jcasc alpha-photo), full-corpus bench, fitted predictor inside
G/cascade host. Install/push still Joshua go.

## Image merge4 round 2026-12-30h (candidate only, no install/site push)
Five 30g lanes merged into ONE candidate (work-merge4), hdr14
collisions renumbered: jcasc=14, cascgctx=15 (9B, byte8 gctx),
tilegate=16 (12B, hdr[8]=32), photopred=17, flatdp format-free
(hdr13). HP_MERGE4=1 all lanes; plain/HP_MERGE3=1 byte-identical
to merge3. Chained asserted patch scripts, regen byte-identical.
Flatdp cascade-skip gate bug found by smoke + fixed (mirror
regressed before fix). Full corpus hash-exact 140/140 PASS,
never-worse vs merge3: fast 34 items 6,170,195 vs 6,311,036
(-2.23%, 27W/7T/0L); archive 32 items 4,604,162 vs 4,717,338
(-2.40%, 23/9/0); edit subset -0.13%. Cathedral six archive
404,200 (fm4 384,803 bar, +5.0%); alpha-1..4 975,830 (-1.88%).
Encode CPU up (more trials); scout-gate tuning next. Pushed to
github joshuagwatts/holopress lab/ for Grok. Install/site still
Joshua go.

## Image merge5 round 2026-12-30i (candidate only, no install/site push)
Creator: Joshua Garrett Watts / Holowatts. fitpred (hdr18) +
cathfm4 (hdr19) + alpha2 (hdr20) + scout2 salvage merged into ONE
candidate (work-merge5) on merge4 base. HP_MERGE5=1 all lanes +
scout level 2; plain/HP_MERGE4 byte-identical merge4 (compat
38/38). Chained asserted patches, regen byte-identical, ASan 4/4.
Full corpus hash-exact 66/66 PASS, never-worse vs merge4: fast 34
items 6,106,996 vs 6,170,195 (-1.02%, 14W/20T/0L, enc_cpu 312.4 vs
merge4-fast 439.8 scout-lane measure = 0.71x); archive 32 items
4,541,667 vs 4,604,162 (-1.36%, 12/20/0); edit subset identical.
Lane headlines reproduced: alpha-photo archive 155,659 hdr18 beats
cjxl 156,445; cathedral six archive 368,504 beats fm4 384,803
(-4.24%); alpha-1..4 970,857 hdr20 beats cjxl 974,409. New wins:
alpha-logo fast fitpred -52, flat-art-13 alpha2 41,882.
Scout2 recovered honestly: lane errored, final-fast only 23/34
(ties, 0.50x cpu same-23), archive never benched. Salvaged gates
corpus-measured size-preserving here; GGATE/GSWEEP demoted
turbo-only (G pre-runs perturb shared state: flat-ui-12 fast
+25,251 measured, flat-shapes archive +1 mtf leak fixed).
Fitpred const-alpha scout gate added. Pushed to github
joshuagwatts/holopress lab/ for Grok. Install/site still Joshua go.

## Image merge6 round 2026-12-30j (candidate only, no install/site push)
Creator: Joshua Garrett Watts / Holowatts. mixg (hdr21) + search
(WP pred18/19 + deep trials) + decode2 (size-neutral opts; rANS
lanes/GMIX env-gated scout) + Kodak findings merged into ONE
candidate (work-merge6) on merge5 base. HP_MERGE6=1 all lanes;
plain/HP_MERGE5 byte-identical merge5 (compat 23/23, ASan 3/3,
regen byte-identical). Overlap resolved: tournament fitpred ->
mixg -> search; flat-ui-12 archive mixg 88,587 beats search
101,039 / merge5 106,496, search spends 0 trials there (gap gate);
search's only lane win subsumed by mixg (0 fast / 8 archive trials,
0 wins; HP_MIXG=0 fallback 101,039 measured). Full corpus
hash-exact 70/70 PASS, never-worse vs merge5: fast 34 items
6,088,816 vs 6,106,996 (-0.30%, 3W/31T/0L, enc_cpu 490.8 vs pub
312.4); archive 32 items 4,521,766 vs 4,541,667 (-0.44%, 3/29/0,
enc_cpu 1,750.1 vs pub 1,017.3); edit subset identical. Wins all
hdr21: flat-ui-12, helix (archive 62,542), flat-art-13 (40,920).
Cathedral six archive 367,474 (fm4 384,803, -4.50%).
Honest 5-10% gap status: NOT achieved on all fronts, and no class
aggregate is 5-10% behind best-known. Archive corpus +0.12% vs
best-rival-per-item (cjxl/WebP/fm4), fast +0.43%. Kodak held-out
natural photos +2.89% behind cjxl e9 (merge5-fast measured; merge6
not re-run on Kodak, no claim; Kodak images not redistributed,
aggregates only). Flat/logo archive gap +2.49% -> +0.66% (flat-ui
hole closed, -12.16% vs fm4). Remaining holes vs fm4: screenshot
+15.81% archive (worst class), flat-art-1 ~+15.6%, helix +13.43%,
gradient +11.09% (51B); Kodak 4/24 +5.0-5.5% vs cjxl. Next:
mixer in fitpred/cath/photo escape residuals, screenshot/flat-art
context mixing, Kodak property contexts, mixg gate CPU tightening.
Pushed to github joshuagwatts/holopress lab/ for Grok. Install/site
still Joshua go.

## Image merge7 round 2026-12-31k (candidate only, no install/site push)
Creator: Joshua Garrett Watts / Holowatts. escmix (hdr22) +
longmatch (lane hdr22 renumbered hdr23, collision) + kodak2
(photo ctx25/29/42) + cpugate merged into ONE candidate
(work-merge7) on merge6 base. HP_MERGE7=1 all lanes; plain/
HP_MERGE6 byte-identical merge6 (compat 33/33, ASan 4/4, regen
byte-identical). Overlaps: tournament flat2-lm pool -> mixg ->
mixg-lm -> search (cpugate-skipped, 0 trials) -> escmix host
re-run; esc flat2 blocked on lm vars (screenshot keeps lm win
exact); esc x kodak2 stack (photo-ish fast 117,033 hdr22,
footage-1 262,343); cpugate GGATE x lm accepted loss: flat-art-1
fast ties merge6 363,130 instead of lm lane 362,634 (cap64-proxy
gate tried, reverted: screenshot CPU 21.3 -> 69.0, no bytes;
HP_CPUGATE=0 recovers 362,634). Full corpus hash-exact 70/70
PASS, never-worse vs merge6, ties file-identical: fast 34 items
6,076,031 vs 6,088,816 (-0.21%, 9W/25T/0L, enc_cpu 443.5 vs pub
490.8); archive 32 items 4,512,450 vs 4,521,766 (-0.21%,
7/25/0, enc_cpu 940.1 vs pub 1,750.1, cpugate-alone 689.2);
edit identical. Wins hdr23 screenshot (archive 274,093),
flat-ui-12 (87,777), hdr22 photo/footage/logo stack. Cathedral
six archive 367,474 unchanged (-4.50% vs fm4). Kodak held-out
check for cpugate thresholds: fast all-24 10,091,405 (+0.78%
vs cjxl e9, held +0.99%, 10/24 beat cjxl, worst +4.17%),
HP_CPUGATE=0 ablation identical 24/24 fast and 12/12 archive
held (archive held 5,075,176, +0.64% vs cjxl) — gates skip no
Kodak winner, CJXL archive 1.70 included; Kodak images not
redistributed, aggregates only. Honest 5-10% gap status: NOT
achieved on all fronts. Archive corpus -0.08% vs
best-rival-per-item (merge6 +0.12%), fast ~+0.22%, Kodak +0.78%
behind cjxl. Remaining holes vs fm4 archive: flat-art-1
+15.63% (359,522 vs 310,913, unchanged), helix +13.43%
(unchanged), screenshot +12.94% (was +15.81%), gradient
+11.09%. Next: long-match inside Mode J / pixel-bit context
mode for screenshot/flat-art (entropy layer and match coverage
both proved non-binding), mixg-vs-cjxl Kodak predictor, lm
loser-trial CPU on cathedral class. Pushed to github
joshuagwatts/holopress lab/ for Grok. Install/site still
Joshua go.

## Image merge8 round 2026-12-31l (candidate only, no install/site push)
Creator: Joshua Garrett Watts / Holowatts. jlm (hdr24) + pixbit
(hdr25) + holes (hdr26) + kodak3 (hdr27) merged into ONE
candidate (work-merge8) on merge7 base. HP_MERGE8=1 all lanes;
plain/HP_MERGE7 byte-identical merge7 (compat 43/43, ASan 4/4
incl hdr24/hdr25, regen byte-identical). Tournament: mixg ->
kodak3 -> mixg-lm -> escmix -> holes -> pixbit -> jlm, final
min-selection. Wiring: jlm delta default OFF verified
(flat-art-1 archive 358,053 exact-only vs 358,120 delta-on;
fast 358,052); pixbit gate tightened measured (n<=4M,
<=0.5bpp, <=1024 uniq — lane gate spent trials on every loser;
probe showed pixbit wins whole flat-logo class + flat-art-13,
not only flat-logo-3, still kill as fm4-hole closer); kodak3
state bug found by bench + fixed (k3 trial overwrote
g_mix_best_xf, flat-ui-12 archive lm xf0 instead of xf2 =
+810 loss; save/restore, back to 87,777 tie, never-worse
restored). Full corpus hash-exact 70/70 PASS, never-worse vs
merge7, ties file-identical: fast 34 items 6,061,719 vs
6,076,031 (-0.24%, 11W/23T/0L, enc_cpu 524.5 vs pub 443.5,
dec 17.82 vs 11.54 pixbit decode price); archive 32 items
4,503,439 vs 4,512,450 (-0.20%, 10/22/0, enc_cpu 1,152.1 vs
940.1); edit identical. Wins: hdr24 flat-art-1, hdr25
flat-logo class + flat-art-13 38,928, hdr26 screenshot
(archive 273,743) + flat-logo-10 archive 71,305, hdr27 helix
fast 63,180. Cathedral six archive 367,474 unchanged (-4.50%
vs fm4). Kodak fast all-24 10,038,328 (+0.25% vs cjxl e9,
held +0.56%, tune -0.06%, hdr27 20/24, other lanes 0 trials
spent; per-item identical to kodak3 lane), archive held-out
5,058,761 (+0.31% vs cjxl, -16,415 vs merge7 archive held;
Kodak images not redistributed, aggregates only). Honest
5-10% gap status: NOT achieved on all fronts. Archive corpus
-0.28% vs best-rival-per-item (merge7 -0.08%), fast ~tied,
Kodak +0.25% behind cjxl. Remaining holes vs fm4 archive:
flat-art-1 +15.16% (358,053 vs 310,913), helix +13.43%
(unchanged), screenshot +12.79%, gradient +11.09%. Next:
host token/literal coding cost (all four lanes proved their
mechanism is not the binding constraint), k3 archive best-xf
trial, pixbit cfg/CPU trim, jlm flag-cost. Pushed to github
joshuagwatts/holopress lab/ for Grok. Install/site still
Joshua go.

## Leap gates round 2026-12-31m (diagnostics only, no install/site)
Creator: Joshua Garrett Watts / Holowatts. Three kill gates from
research/leap-2026-12-31.md, measured; candidates untouched.
(1) Learned probability prototype (work-leap-learn): int-sim MLP
11,541 params, 11,360 MACs/px, trained ONLY license-clean
(Joshua corpus-drive photos + procedural; Kodak test-only, no
downloads). Held-out Kodak float 3.620 bpsp, int-sim 3.629
(+0.25% vs float — integer decode not the problem), gate
<=2.80 FAILED and largely uninformative: training residual
mean|r| ~1.0 (denoised phone JPEGs) vs Kodak G 8.7 film grain,
a regime clean data never shows; learning curve ~0.08/doubling
needs ~1000x same-distribution samples to reach 2.80 — not
credible. Adapter oracle -0.42 bpsp (409 B counted) confirms
miscalibration, no credible path to <=2.70 from this base.
Blocker = license-clean grainy natural-photo corpus (Open
Images CC subset + manifest), then re-run same gate. Lane 1
neither proven nor killed.
(2) Pattern dictionary oracle (work-leap-pattern): FAIL all
three, do not build lane 3 as specified. Oracle upper-bound
saving screenshot-1 1.07%, flat-art-1 0.48%, helix 1.00% vs
>=5% gate; fm4 parity needs 11.3-13.2%. Exact/near/dihedral/
delta/remap copies + correction + token honestly counted, 1D-LZ
baseline credited first; sensitivities <=1.22%, double-counting
max 2.40%. Expensive pixels are unique; hole-closer must be
probability modeling (lane 2 mixing / lane 1 learned), not copy.
(3) Bit-allocation/oracle diag (work-leap-diag, instrumented
merge8 copy, sizes byte-exact, SHA PASS): photo/Kodak bits
76-95% literal-residual (Kodak literal 76.4%, token 23.5%,
side ~0%; alpha-1 95.1% literal; flat-art-1 ~93%); header/
side <=1.6% everywhere; helix exception 75.6% event-coded;
mirror 45.8% literal / 43.4% value-set / 10.1% escape.
Quadrant oracle never beats whole-image (+1.5 to +22.3%);
tile-64 predictor oracle headroom Kodak 0.65% of proxy literal
stream, cathedral 3.9-4.6%; context-refinement proxy signal
nearly exhausted on photos, structured gain mostly banked.
fm4 ablation known only cathedral (OLS +14.2%, mixer/APM
+4.6%, 2D match +1.8%); screenshot/flat/helix attribution
unknown, shares don't transfer. Net: leaps must come from
probability modeling of literals; pattern copy killed by
oracle; learned lane gated on clean grainy data. Pushed to
github joshuagwatts/holopress lab/ for Grok. Install/site
still Joshua go.

## Leap lane2 + learned gate2 round 2026-12-31n (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts. Pattern copy oracle-killed
(31m), so both leaps are probability modeling.
(1) Full context-mixing bit engine archive tier (work-bitmix, hdr28,
clean-room fixed-point, no rival code): all three fm4 holes beat
merge8 archive, none reaches fm4. flat-art-1 358,053 -> 353,965
(-1.14%, fm4 310,913 still +13.85%), helix 62,542 -> 60,304
(-3.58%, fm4 55,135 +9.38%), screenshot 273,743 -> 265,279
(-3.09%, fm4 242,698 +9.30%); flat-shapes 324 -> 279. Bench scope
9 items 4W/5T/0L min-selection never-worse, 18/18 SHA-256 exact
hostile decode; not full corpus. Palette-id coding biggest win;
weight-saturation/adaptation fixes load-bearing. Cost: decode
0.32-1.17 MB/s holes, RSS 53-68MB, archive enc CPU ~2x large
items. Caveat: merge8 decoder segfaults on hdr28 (unknown mode);
decoder ships with encoder. Lane2 direction proven, magnitude
short of fm4 parity — model set/host still not fm4-class.
(2) License-clean grainy corpus + learned gate rerun
(work-leap-learn2): Open Images validation, 640 images selected
(600/40 whole-image split, 221MB local only, not redistributed),
every image verified CC BY 2.0 in metadata, manifest.jsonl with
id/URLs/license/author/sha256/residual stats. Train G residual
mean|r| 5.16 vs Kodak 5.81 (gate1 ~1.0) — distribution matched.
Gate rerun pre-committed, YCoCg-R, 13,937 params, checkpoint by
clean grainy val only: Kodak float 3.186, int-sim 3.185 bpsp vs
gate <=2.80 FAILED (cjxl e9 2.885; gate1 3.629, data fix -0.44).
Classical same-host 3.471, learned +8.2% over it; adapter oracle
-0.07 only, no path to <=2.70. Verdict: this configuration killed;
data exonerated, lane1 blocked on architecture/host (MED, no
recurrent state/value sets, JPEG-vs-film-grain character), not
data. 5-10% all fronts NOT achieved. Pushed to github
joshuagwatts/holopress lab/ for Grok (manifest/results only, no
corpus images/checkpoints). Install/site still Joshua go.

## Image merge9 round 2026-12-31o (candidate only, no install/site push)
Creator: Joshua Garrett Watts / Holowatts. Photo-first pattern
round lanes merged into ONE candidate (work-merge9) on merge8
base: hostcost (J adapt/K trials) + kodak4 (archive extra-xf) +
pixbit2 (cfg subset/exact abort/hot loop) + jlm2 (fctx6) +
pattern-ctx (hdr28) + pattern-basis (renumbered hdr29, internal
ext256, archive-only). Pattern-dict/pattern-nl excluded (kill).
HP_MERGE9=1 all lanes; plain/HP_MERGE8 byte-identical merge8
(compat 47/47, regen byte-identical). Overlaps: hostcost trials
reuse jlm2 plan — flat-art-1 fast 351,742 / archive 351,703
hdr24, beats either lane alone (hostcost 352,247/352,255, jlm2
357,416/357,366); pattern-ctx folds ext128/var1 into kodak3
trial by replacement (no extra trial), kodak4 archive extras
stay plain hdr27 min-selected (flat-ui-12 archive 86,687 exact
lane size); basis gate tightened to measured isolation form
(1 xf, 2 passes, mixg within 2%, >=2bpp, archive-only) after
first bench showed lane defaults (2xf x 4 passes) costing
flat-art-13 archive enc_cpu 115.8 vs 34.0 for a rejected trial
(re-benched: helix 59,629 hdr29, flat-art-13 tie cpu 49.7);
pixbit2 subset/abort at updated cur_best, sizes preserved.
Full corpus hash-exact hostile decode, never-worse vs merge8:
fast 34 items 6,055,263 vs 6,061,719 (-0.11%, 2W/32T/0L,
enc_cpu 556.7 vs pub 524.5, dec 18.51 vs 17.82); archive 32
items 4,493,086 vs 4,503,439 (-0.23%, 3/29/0, enc_cpu 1,271.2
vs 1,152.1, dec 13.79 vs 12.10); edit identical. Wins:
flat-art-1 both tiers, helix fast 63,034 hdr28 + archive
59,629 hdr29 (basis, -2,913), flat-ui-12 archive. Cathedral
six archive 364,561 (-5.26% vs fm4). Kodak fast all-24
10,028,570 (+0.15% vs cjxl e9, held +0.47%, tune -0.16%,
per-item identical to pattern-ctx lane, other lanes 0 trials);
Kodak archive held-out 5,033,998 (-0.49% vs merge8, 10W/2T/0L,
hdr29 basis wins 6/12 gate 10/12) = -0.18% AHEAD of cjxl e9
held (merge8 +0.31% behind) — basis held+tournament measured
never-worse, included archive-only; Kodak images not
redistributed, aggregates only. Honest 5-10% gap status: NOT
achieved on all fronts. Archive corpus -0.51% vs
best-rival-per-item, fast ~-0.1%; Kodak fast +0.15% behind
cjxl, archive held -0.18% ahead (not 5-10%). Holes vs fm4
archive: flat-art-1 +13.12% (was +15.16%), screenshot +12.79%
unchanged, helix +8.15% (was +13.43%), gradient +11.09%.
Next: basis fast form at measured CPU, basis+ctx combined
trial, hostcost plan-rebuild, screenshot host. Pushed to github
joshuagwatts/holopress lab/ for Grok. Install/site still
Joshua go.

## Leap bitmix2 + learned v2 round 2026-12-31p (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts. Two probability-modeling
leaps, clean-room, no rival code.
(1) Bitmix magnitude (work-bitmix2, hdr28 env-gated on merge8 base,
archive tournament min-selection): binding constraint was adaptation
rates, not model count — mixer lr shift 18->16, successor slots on
literal, OLS shift 7->11, table-rate/profile retunes, plus kept
mixx (+8 models, 32->40), olsx (+6 OLS taps), copyx (+6 copy
candidates). Palette direction killed whole (cap 8192/16384/65536,
hash-cache, ring, transpose/xor-id all lose; first-appearance id
locality is the mechanism). Full archive corpus 32 items
4,437,374 vs merge8 4,503,439 (-1.47%, 17W/15T/0L), 32/32 SHA-256
exact hostile decode; also -1.24% vs merge9 archive 4,493,086
(31o, landed during this lane; bitmix2 not yet merged into merge9).
Holes: flat-art-1 342,283 (merge8 358,053, fm4 310,913, +10.09%
was +13.85% bitmix1), screenshot-1 250,389 (+3.17% vs fm4, was
+9.30%), helix 58,805 (+6.66%, was +9.38%), flat-shapes 222,
mirror 54,255, cathedral six 361,062 (-6.17% vs fm4). Fast tier
gate-off byte-identical merge8. Cost: archive enc CPU 2.06x merge8,
hdr28 decode 0.23-0.78 MB/s holes, decode RSS 59-175MB. Compat
0 failures, ASan/UBSan harness clean, regen byte-identical. hdr28
collides with pattern-ctx lane — renumber on merge, decoder ships
with encoder. Next: copy-bit modeling (36% of flat-art-1 bits),
trial-trim CPU, merge into merge9 base.
(2) Learned architecture v2 (work-learn3, pre-committed gate):
per-column gated SSM/GRU-lite recurrent state dim32 + EMA states +
value sets (K=6, R/B renormalized by G, membership counted) +
direct-mu, SG order, 19,126 params, 18,828 MACs/px archive-tier.
Data reused read-only Open Images CC BY 2.0 manifest/corpus
(work-leap-learn2, 600/40, local only, not redistributed); Kodak
test-only, checkpoint/int-calibration on clean val only. Kodak
float 3.055, int-sim 3.063 bpsp vs gate <=2.80 FAILED (cjxl e9
2.885, prior lane 3.185, classical same-host 3.452); val int 2.629.
Learned-vs-classical 11.3% Kodak. Ablations val: no-state +0.324
(recurrent load-bearing), no-EMA +0.072, no-value-sets +0.029;
GAP host rejected measured. Adapter oracle ~0 headroom, no path
to <=2.70. Verdict: configuration killed, no C integration; next
gate needs >=0.27 bpsp lever (scale/stability/data character/
horizontal recurrence), val target <=2.36 pre-committed.
5-10% all fronts NOT achieved. Pushed to github
joshuagwatts/holopress lab/ for Grok (no corpus images/checkpoints/
Kodak per-item rows). Install/site still Joshua go.

## Image merge10 + copybit + learned v3 round 2026-12-31q (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts.
(1) Merge10 (work-merge10): bitmix2 merged into merge9,
renumbered hdr28->hdr30 (pattern-ctx/basis keep 28/29), plus
copy-bit modeling (work-copybit cfg8, models 40-63 copy-only,
12 trials). HP_MERGE10=1 archive tournament; plain/merge9
byte-identical, compat 18/18. Full corpus SHA-256 exact
hostile decode, never-worse vs merge9: archive 32 items
4,412,988 vs 4,493,086 (-1.78%, 18W/14T/0L; bitmix2-only
intermediate 4,437,374), fast 34 per-item identical
6,055,263. Cathedral six archive 354,686 (-7.83% vs fm4).
Holes vs fm4: flat-art-1 336,330 (+8.17%), screenshot
245,842 (+1.30%), helix 57,361 (+4.04%). Copy bits were
38.7% of flat-art-1; copyctx contexts (candidate color/pair
hash, prev-hit/run, equality pattern, segment/color-age)
cut every hole -1.45..-2.46% vs bitmix2. Cost: archive
enc_cpu 3,441.9, dec 103.5, 12 trials gated items.
(2) Learned v3 (work-learn3/learn_v3_*): >=0.27 bpsp lever
identified (true PerLIC decoder-collected B value sets per
exact (R,G), not neighbor sets) and implemented post-hoc,
pre-committed, val first: Kodak int-sim 3.063 -> 2.575 bpsp
(-0.487, gate <=2.80 PASSED, -10.7% vs cjxl 2.885), val
2.629 -> 2.439. Honest caveat: Kodak Photo-CD lattice +
host B head blind to exact (R,G) inflate gain; PerLIC
general saving 0.79%; not a general -5% photo claim.
Integer spec/roundtrip/C costing/broad corpus before any
mainline claim; no Kodak re-eval for tuning.
5-10% all fronts NOT achieved. Pushed to github
joshuagwatts/holopress lab/ for Grok (no corpus images/
checkpoints/Kodak per-item rows). Install/site Joshua go.

## Learned v3 broad + integer + bitmix3 round 2027-01-01r (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts.
(1) Broad corpus (work-v3broad, pre-committed, Kodak not
re-evaluated, 104 items): B value-set gain generalizes off
Kodak lattice. OI val28 center256 -6.1%, center512 -8.1%;
photo-drive -11.7%; alpha RGB -6.7%; screenshot -18.6%;
cathedral6 -24.8%; flat -5.7%. Dead only on grain footage
(+0.09%, switch rejects, forced exact +0.3% worse). Switch
exact 98/98 non-grain, none 6/6 grain; coarse never wins.
Host-blindness caveat stands (gain >> PerLIC general -0.79%;
expect shrinkage if B head sees exact (R,G)). Tournament vs
merge10 archive: host+sets still loses every comparable item
(cathedral +57%, screenshot +64%, flat-art +19% bpsp-eq) —
component worth keeping, not a rescue on current weights.
(2) Integer spec (work-v3int/SPEC.md): trunk delivers CDF[257]
uint16 TOT=32768, freq>=1 by construction; escape-flag +
conditional factorization (no 256-CDF rebuild); eps Q14;
sorted sets cap16 overflow freeze; direct-address store
1.062MB. Roundtrip 29/29 SHA-256 exact (range coder, synthetic
+ val/photo crops, Python/C vectors byte-identical).
Quantization tax exact mode +0.0005..+0.0017 bpsp ideal,
end-to-end +0.0008..+0.0020. C set-layer decode 73-77ns/px
direct (14k keys, ~12.5Mpx/s shared VM), 38-40 low-|V|,
92-98 hash 1M keys; naive rebuild ~12x slower. Open: trunk
fixed-point CDF evaluator spec still owed.
(3) Bitmix3 (work-bitmix3, hdr31 cfg9, HP_BITMIX3=1; plain/
merge10 exact path): archive 32 items 4,383,928 vs merge10
4,412,988 (-0.66%, 19W/13T/0L, 32/32 SHA-256 exact hostile),
enc_cpu 2,070.8 vs 3,441.9 (-39.8%), dec_cpu +17.4%.
Cathedral six 347,570 (-9.68% vs fm4). Holes vs fm4:
flat-art-1 332,386 (+6.91% was +8.17%), screenshot 243,426
(+0.30% was +1.30%), helix 55,781 (+1.17% was +4.04%).
Lever adaptation retune per stage class; trial prune 12->4
corpus-exact with stated unseen-class risk. Compat 23/23,
ASan/UBSan clean.
5-10% all fronts NOT achieved. Next: merge bitmix3 as merge11
candidate, trunk CDF spec + learned host scale/data, flat-art
host. Pushed github joshuagwatts/holopress lab/ for Grok (no
corpus images/checkpoints/Kodak rows). Install/site Joshua go.

## Merge11 + flathost + learned trunk round 2027-01-01s (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts.
(1) Merge11 (work-merge11): merge10 + bitmix3 (hdr31 cfg9,
4 trials) + flathost (hdr32 cfg10, 5th archive trial),
HP_MERGE11=1 archive tournament; plain/merge10 and fast
byte-identical merge10, compat 34/34, ASan/UBSan clean
(two UB fixes output-identical: negative left-shift,
succ-slot OOB read). Full corpus SHA-256 exact hostile
decode, never-worse vs merge10: archive 32 items
4,370,569 vs 4,412,988 (-0.96%, 19W/13T/0L; bitmix3-only
4-trial 4,383,928, flathost trial -13,359), fast 34
per-item identical 6,055,263. Enc_cpu -30.6%, dec_cpu
+18.9% vs merge10. Cathedral six archive 347,570
(-9.68% vs fm4). Holes vs fm4: flat-art-1 319,027 hdr32
(+2.61%, was +8.17% merge10 / +6.91% bitmix3),
screenshot 243,426 (+0.30%), helix 55,781 (+1.17%).
Trial-prune unseen-class risk stands.
(2) Flathost (work-flathost): flat-art-1 host lane,
128 configs tuned on that item alone. Main lever
bias729: predictor bias context = full 9x9x9 quantized
gradient (was coarse 27) + slow adapt bsh8; alone
332,386 -> 322,978, +bsh 321,207. Full stack (hash-wide,
lit/copy ext models 72-87, succ slots 4-7, smap+1,
channel order 1,2,0,3, cfg tweaks) 319,026 env-form
(-4.02% vs bitmix3, +2.61% vs fm4). Forced FH loses
9/10 holes+controls — class-specific, tournament-trial
only, never global; overfit risk stands, bias729 is
the principled part. Next: bias729 on screenshot/helix
trial cfgs as added trials.
(3) Learned lane C (work-learn4, pre-committed, Kodak
not re-evaluated): trunk fixed-point CDF spec
(SPEC_TRUNK_CDF.md) — Q12 mixture params -> CDF_at(k),
Q20 internal, pointwise boundary evaluation
normative-equivalent to CDF[257], Python+C byte-
identical, B exact-set roundtrip SHA-256 exact.
Evaluator error +0.000001 bpsp; B integer switched tax
+0.0014 bpsp TOT32768 / +0.0007 TOT65536 (gate
<=+0.002 PASS); TOT=65536 recommended (262144 next
amendment candidate). Gate G3 max CDF deviation 42
units vs <=4 FAILED as written (tail amplification,
mean 0.04-0.05, bits impact ~0). Alphabet normalization
gains 0.034 bpsp val28 vs prior float accounting
(content-dependent; do not subtract from Kodak).
True integer switched val28 2.7170 TOT32768 / 2.7133
TOT65536. Pointwise decode ~0.40-0.58 us/chan-px vs
materialize ~2.0-2.1. RG shrinkage probe (frozen
trunk, exact-(R,G) correction MLP vs identical h2-only
control): shrinkage NONE (set gain 0.15695 vs 0.15687;
RG total +0.0007 worse) — smooth exact-(R,G) head
rejected at this scale, sets remain the exact-color
mechanism; control refit alone -0.0161 switched shows
B head undertrained. Host scale/data plan + gates
G0-G4 in HOST_SCALE_PLAN.md; host+sets still loses to
merge10 archive everywhere comparable.
5-10% all fronts NOT achieved. Next: bias729 added
trials, decode-CPU trim, trunk upstream integer spec
+ C skeleton, data Phase A audit. Pushed github
joshuagwatts/holopress lab/ for Grok (no corpus
images/checkpoints/Kodak rows). Install/site Joshua go.

## Merge12 + flatart2/holes2/bitmixlite + learned causal-leak round 2027-01-01t (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts.
(1) Merge12 (work-merge12): HP_MERGE12=1 opt-in on merge11;
plain/merge10/merge11 byte-identical, compat 49/49,
ASan/UBSan clean (hdr33+hdr32 mutations 0 reports). Archive:
merge11 5 trials + deduped added 5 (holes2 level2 cfg10
18/27/19/27, then flatart2 fh-xf2 last for tightest abort;
flatart2 cfg10=3 trio dropped as family duplicates --
superset cfg10 stacks beat them on their win items, known
cost curved 11 B), holes2 CPU gate (added trials only if a
merge11 trial completed; no scout, threshold on one win
item = overfit). Full corpus SHA-256 exact hostile decode,
never-worse vs merge11: archive 32 items 4,362,702 vs
4,370,569 (-0.180%, 18W/14T/0L), enc_cpu +36.5%, dec_cpu
+20.0%. Fast: bitmixlite hdr33 unchanged under merge12,
34 items 5,967,301 vs 6,055,263 (-1.453%, 16W/18T/0L),
enc_cpu +20.8%, dec_cpu 3.64x -- the fast price, stated.
Cathedral six archive 345,244 (-10.28% vs fm4). Holes vs
fm4: flat-art-1 315,878 (+1.60%, was +2.61%), screenshot
243,144 (+0.18%), helix 55,484 (+0.63%). hdr33 only new
format (merge11 decoder clean-rejects); archive hdr31/32
files read by merge11 decoder.
(2) Lanes merged: flatart2 (bias729+hashwide trials,
fh-xf2 raw transform flat-art-1 -3,149, flat-only evidence,
CPU price stated), holes2 (screenshot cfg10=18 no-bias,
helix cfg10=27, level2 archive -4,718 gated enc +26.7%),
bitmixlite (fast hdr33, 20-item -1.82%, dec 4.36x subset).
(3) Learned lane (work-learn5, NOT merged): integer trunk
specified + Python/C byte-identical + serial-causal
roundtrip exact, but host v2 features are non-causal (edge
padding reads current/future px, mincand reads current G);
making it decodable costs +0.166 bpsp val28 c256 (2.8788
vs 2.7133), rate gate FAILED. All prior learned rates
carried the leak; B exact-set gain survives (+0.172).
Scaled host must train causal from the start, gates
re-baselined. No Kodak re-eval.
5-10% all fronts NOT achieved. Next: archive/fast CPU trim,
screenshot copy-ext depth, causal learned retrain. Pushed
github joshuagwatts/holopress lab/ for Grok (no corpus
images/checkpoints/Kodak rows). Install/site Joshua go.

## Tech Keys VidMaker lessons + test harness 2027-01-01u (lab only, no install/site)
Creator: Joshua Garrett Watts / Holowatts.
VidMaker 0.7.0 (Drive VIDSHIT, fparistk5) = EffectCraft (ArtCraft,
pure Rust AE-style editor) Inno installer; statically unpacked
LZMA2 payload, scripts/docs/strings read, NO executable run. Own
h264enc/hevcenc/av1enc crates, no ffmpeg. Philosophy: intent-named
templates (High Quality / Lossless / with Alpha / Alpha Only),
Constant Quality vs Target Bitrate, keyframe auto, alpha channels
first-class. Numeric defaults compiled in, not recovered/guessed.
Adopted into work-techkeys/harness.py: image/sequence/video input;
lossless + lossless-alpha EXACT framemd5-PASS tiers; hq-x264 CRF16
slow / x265 CRF20 / SVT-AV1 CRF24 / VP9-alpha / ProRes4444 tiers
labeled visually lossless NOT lossless, PSNR/SSIM; HDR tonemap
(x264) / keep bt2020 10-bit (x265/AV1). Bench: alpha 24f exact
7,587,243 vs x264 496,109 (15.3x, SSIM 0.9947); seq alpha-1..4
exact PASS 1,277,794 vs x264 121,073 PSNR 50.62; footage 12f
exact 106,793,613 PASS vs x264 6,877,727 (grain binds PSNR y
24.49), x265 5,477,883, av1 5,515,583. Metric traps fixed:
framemd5 map video only; PSNR timestamp sync pairs wrong frames.
Ready for Joshua's image/sequence/video; his eye judges beautiful.
Pushed github lab/ only. Install/site Joshua go.

## Merge13 + holes3/fastdec + learned causal-retrain round 2027-01-01u (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts.
(1) Merge13 (work-merge13): HP_MERGE13=1 opt-in on merge12
(= HP_HOLES3 + HP_MERGE12, explicit lane env wins; fastdec
exact opts unconditional in engine, output-identical every
config). Plain/merge11/merge12 byte-identical merge12,
compat 115/115, ASan/UBSan clean (hdr35+hdr33 mutations
0 reports), regen md5-stable. Full corpus SHA-256 exact
hostile decode, never-worse vs merge12: archive 32 items
4,352,335 vs 4,362,702 (-0.238%, 12W/20T/0L, file_sha =
holes3 lane 32/32), enc_cpu 2,422.9 vs 3,260.7 (-25.7%
cross-session), dec_cpu 83.3 vs 147.7 (-43.6%). Fast 34
items 5,967,301 size+file_sha identical merge12 34/34,
enc_cpu -5.6%, dec_cpu 46.1 vs 62.3; prof-9 hdr33 decode
interleaved A/B ratio 0.624 (-37.6%, fastdec lane 0.586),
est. fast dec ~2.3-2.7x merge11 (was 3.64x) -- still the
fast price, stated. Cathedral six archive 344,456
(-10.49% vs fm4). Holes vs fm4: flat-art-1 312,700
(+0.57%, was +1.60%), screenshot 240,918 (-0.73% CLOSED),
helix 55,054 (-0.15% CLOSED). hdr34/cfg11 + hdr35/cfg12
only new formats (merge12 decoder clean-rejects).
(2) Lanes merged: holes3 (3 hdr35 archive trials after
merge12's 10, exact-abort, gate refine-completed-best;
lever APM-off -- screenshot APM2-off, helix/flat both-off
-- plus copyord4, hash-x4, ext28, predmode1, clamp x2,
hash-rate-1; archive -0.238% at lane enc +15.2% before
fastdec trim), fastdec (exact decode trim, no format
change: packed entries, full stretch/squash tables, shift
tables, compact act lists, succ-entry cache, val-row
cache, flat-equal shortcut, sentinel-exact calloc;
adapted to cfg11/cfg12 -- ext-model act lists, APM-off,
clamp x2, hash-rate-1 shift table -- byte-identical
verified vs holes3/merge12). Pareto cheaper-hdr33 gates
measured in lane, not shipped.
(3) Learned lane (work-learn6, NOT merged, no code taken):
causal retrain same host/budget, pre-committed gates,
Kodak not evaluated. G1 FAILED: val28 c256 integer
switched 2.9199 bpsp vs gate <=2.80 (sets-off 3.1101 vs
<=2.97), worse than old leaked-trained weights made
causal (2.8788) -- leak recovery negative. Exact-(R,G) B
set gain survives/grows 0.1902 bpsp (G2 PASS, exact
28/28); host is the bottleneck (training instability +
scalar int8 activation-grid tax). Best causal baseline
remains 2.8788; leaked rates not decodable, do not quote.
Next: stability/QAT/per-channel grids/border-aware tiles,
gates re-baselined, own pre-commits.
5-10% all fronts NOT achieved (flat +0.57% vs fm4, fast
dec ~2.3-2.7x merge11). Next: flat APM-off trial variants,
archive enc scout, fast dec Pareto gate decision, learned
host fix. Pushed github joshuagwatts/holopress lab/ for
Grok (no corpus images/checkpoints/Kodak rows).
Install/site Joshua go.

## Merge13/fastdec2 + learned causal + TechKeys beautiful round 2027-01-01v (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts. Consolidates
round u (merge13) with fastdec round 2 and the TechKeys
beautiful-tier lane; all candidates, nothing installed,
site untouched.
(1) Merge13 archive 32 items 4,352,335 (-0.238% vs
merge12 4,362,702, never-worse, SHA-256 exact hostile
decode). Holes vs fm4: screenshot -0.73% CLOSED, helix
-0.15% CLOSED, flat-art-1 +0.57% remaining (the last
archive hole vs fm4). Cathedral six -10.49% vs fm4.
Fast 34 items 5,967,301, size/file_sha identical to
merge12 34/34.
(2) Fastdec round 2 (work-fastdec, exact decode trim on
round 1, no format change): prof-6 hdr33 decode
interleaved A/B ratio 0.547x merge12 (-45.3%; 0.847x
round 1), sizes identical (fast 5,967,301, file_sha
34/34 vs merge12/round 1), compat 69/69, ASan/UBSan
clean. Est. fast decode ~2.2x merge11 (was 3.64x
merge12) -- still the fast price, stated. Candidate for
next merge; round 1 already in merge13.
(3) Learned causal retrain (work-learn6, NOT merged):
pre-committed gate G1 FAIL -- val28 c256 integer
switched 2.9199 bpsp vs gate <=2.80. Exact-(R,G) B
value-set gain 0.1902 bpsp survives (G2 pass). Kodak
not evaluated; the earlier leaked (non-causal) rate is
not decodable and must not be quoted. Host is the
bottleneck; next stability/QAT/per-channel grids with
re-baselined gates.
(4) TechKeys beautiful tier (work-techkeys RESULTS2,
visually lossless NOT lossless): PSNR bug fixed --
harness frame pairing dragged x264 footage PSNR y to
24.49; true x264 CRF16 y38.57, grain never binding at
CRF16-24. AV1 film-grain synthesis -4.8% bytes at
preset6 CRF24, added as opt-in tier hq-av1-grain
(default unchanged until Joshua judges by eye).
Alpha: stacked-alpha x264 MP4 781,523 B, composite
PSNR 52.60 (26% smaller than VP9 alpha CRF18, plays
anywhere, needs unstack); VP9 alpha true alpha PSNR
54.91 via libvpx decode (ffmpeg native drops alpha).
HEVC alpha not producible in this stack (libx265/
SVT-AV1/libaom expose no alpha format; yuva silently
flattens) -- no HEVC-alpha claim.
5-10% all fronts NOT achieved (flat-art +0.57% vs fm4,
fast decode ~2.2x merge11, learned G1 failed). Next:
flat-art host, fastdec2 into next merge, learned host
fix, Joshua's eye on AV1 grain + stacked alpha. Pushed
github joshuagwatts/holopress lab/ for Grok (no corpus
images/checkpoints/Kodak rows). Install/site Joshua go.

## Merge14 flatclose + learned QAT + beautiful grain/alpha round 2027-01-01w (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts.
(1) Flatclose (work-flatclose, HP_FLATCLOSE=1 implies merge13,
hdr36): flat-art-1 310,625 vs fm4 310,913 (-0.09% CLOSED,
was +0.57%); screenshot 240,403 (-0.95% fm4), helix 54,978
(-0.28%). Archive 32: 4,345,848 vs merge13 4,352,335
(-0.149%, 11W/21T/0L), SHA-256 exact hostile decode 32/32,
never-worse, compat 25/25, ASan/UBSan clean. Cathedral six
344,380 (-10.51% fm4). Lever logit temperature 38/64 (mixer
overconfident) + OLS shift/smap/copy-wctx bits. Enc CPU
+12.0% indicative, dec +1.4%. All three fm4 archive holes
closed; flat margin thin (-288 B).
(2) Learned (work-learn7, NOT merged): causal QAT/stability,
pre-committed. G1 FAIL val28 c256 int switched 2.8436 vs
<=2.80 (sets-off 3.0199 vs <=2.97); G2 PASS new best causal
(-0.0352 vs learn5 2.8788); set gain 0.1763 exact 28/28;
stability PASS no spike. Calibration flaw (EMA grids, a2
clip 45-50%) named; fix raw calibration next. Kodak not
evaluated.
(3) Beautiful tier (work-techkeys RESULTS3, visually lossless
NOT lossless, defaults unchanged): AV1 grain knee 8-16
(grain8 -1.7%, grain16 -4.4%, >=32 cliff; saving from
denoise=1); x264 psy-rd0 -5.1% metric-equal eye call;
VP9 alpha CRF30 650,381 (-38% vs CRF18, compB 51.85);
stacked AV1 CRF24 796,679 no win vs x264; premul/split
rejected. Opt-in tiers hq-av1-grain-light,
hq-alpha-vp9-small, hq-alpha-stacked-av1.
5-10% all fronts NOT achieved. Next: merge14 wiring,
learned raw-calibration, Joshua eye grain/alpha.
Pushed github joshuagwatts/holopress lab/ for Grok
(no corpus images/checkpoints/Kodak rows).
Install/site Joshua go.

## Merge14 wiring + learned raw-calibration + tempgen round 2027-01-01x (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts.
(1) Merge14 (work-merge14, HP_MERGE14=1 implies flatclose
implies merge13, hdr36): flatclose + fastdec round-2 exact
trim adapted. Archive 32: 4,345,848 file_sha identical 32/32
vs flatclose, 11W/21T/0L vs merge13 (-0.149%), SHA-256
hostile PASS 32/32; enc_cpu 2,406.2 (-11.3% vs flatclose,
-0.7% vs merge13), dec_cpu 67.2 (-20.4%/-19.3%). Fast 34:
5,967,301 file_sha identical 34/34 vs merge13, dec_cpu 39.1
(-15.1%). Holes flat 310,625 (-0.09% fm4), screenshot
240,403 (-0.95%), helix 54,978 (-0.28%); cathedral six
344,380 (-10.51% fm4). Interleaved dec A/B hdr36 0.768x,
hdr33 0.897x vs flatclose harness. Compat 123/123,
ASan/UBSan clean, regen md5-stable, plain/merge13
byte-identical.
(2) Learned raw calibration (work-learn8, NOT merged):
pre-committed, Kodak not evaluated. G1 FAIL val28 c256 int
switched 2.8184 vs <=2.80, sets-off 2.9933 vs <=2.97 --
miss halved vs learn7 (2.8436/3.0199, -0.025/-0.027), new
best causal baseline. Raw-calibrated grids: quant tax
+0.0054 bpsp (was +0.50), solved; selected = A-final raw,
phase-B QAT net harmful as configured. Set gain 0.1749
exact 28/28. Remaining gap is float-host quality; next
longer phase-A + post-hoc raw calibration, QAT dropped/
low-lr, EMA dropped/redesigned.
(3) Tempgen study (work-tempgen, candidate, no format
change): temperature bit alone 0 wins/143 screens, hurts
48/49 pairs; temp+APM-off+clamp (+OLS cathedral/ui) wins.
HP_TEMPGEN=1 3 gated trials: archive 4,344,545 (-1,303,
-0.030%, 7W/25T/0L vs flatclose), gated-8 hostile SHA
8/8, rest gate-unchanged (full-32 not run, VM contention,
stated); cathedral six 343,681. Enc +62.9 CPU-s gated-8.
Compat 21/21. Candidate for merge15.
5-10% all fronts NOT achieved. Next: merge15 tempgen,
learned longer phase-A, Joshua eye grain/alpha + test.
Pushed github joshuagwatts/holopress lab/ for Grok
(no corpus images/checkpoints/Kodak rows).
Install/site Joshua go.

## Fundamental discovery round 2027-01-01y (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts. Portfolio disabled.
(1) Bit ledger + 12 oracles (work-discovery-ledger): header/side
no pool (288 B total). Cathedral/idcode token pool copy+palette-id
80-99.9%; photo/alpha literal 95-99%; trivial stored 25.7% archive.
KILL palette-16k, copy8, tile-mode. Graduate O2 per-tile64 predictor
selection (scaled 1.37% archive, UB 3.07%) + O10 tile-OLS alpha/photo
rider, O11 scan watch. Large UBs context/alpha-split/matchrun banked/
artifact. No unbanked mechanism credibly reaches 5-10%.
(2) Residual MI mining (work-discovery-mi, 32 items): no proven
unbanked discovery; known controls pass same magnitude as novel.
Trial priority N4 normalized position +1.206% projected, N10 far-
diagonal residual +0.963%, geometry orientation x Laplacian.
Killed tile-edge/border/parity/phase.
(3) Integer causal synthesis (work-discovery-synth, 37,152 evals):
KEEP cathedral med3+prevres program +18.01% vs LS-lite entropy proxy,
+16.22% held-out, hash-exact roundtrip; trial inside cath/bitmix only,
standalone loses to merge archive. Kill photo/alpha/flat/generalist/
context-program.
5-10% all fronts NOT achieved. Next gated trials O2, synth feature,
N4/N10 vs merge14 never-worse.

## Fundamentals falsify round 2027-01-01y (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts. Five cheap-kill
lanes, controls mandatory, held-out MDL, hash-exact.
(1) 2D program grammar (work-fund1-grammar): KILL.
Held-out grammar 1,952,835 B vs Paeth 1,495,280 (1.306x),
2.151x merge15 reference subset; permuted/shuffled controls
behave; helix serialized roundtrip SHA PASS. Reopen gate:
beat Paeth+shared coder >=10% train + <=1.20x merge15.
(4) Quotient-fiber exact alpha (work-fund4-alpha): KILL.
Best QF +17.7% vs subtract-green held-out 15.03M px;
quotient saves 11.7% colour, fiber costs 2.46x saving;
cherry-pick bound +10.2%. SHA exact incl hidden RGB.
(5) Color-manifold oracle (work-fund5-manifold): KILL.
Best manifold +1.35% vs subtract-green held-out aggregate,
photo +3.7%; cathedral curve real but host palette/MTF
already below oracle. SHA exact 8/8 x5.
(2) Causal states (work-fund2-causal): KEEP weak.
K=125 adaptive +1.04% vs matched standard, +0.75% vs
best standard any-K held-out; static +4.04% mostly pooling
adaptation fixes. Table 1,716 B offline constant. rANS
SHA exact. Next stronger-standard control, then host trial.
(3) D4 orbit pooling (work-fund3-d4): KEEP weak/fragile.
Online 2.432290 vs unpooled49 2.456320, random-orbit
2.546946 bits/sample held-out DEV; ex-gradient loses to
unpooled49, photo margin +0.001369, static pretrained
loses. Adaptation-speed effect. SHA exact.
Net: 3 killed, 2 weak keeps (causal states, D4) with
expected transfer <=~1% isolated, mixer may already
capture part. 5-10% all fronts NOT achieved.
Pushed github joshuagwatts/holopress lab/ for Grok
(no corpus images/checkpoints/Kodak rows).
Install/site Joshua go.

## Merge15 tempgen full-32 + learned longer phase-A round 2027-01-01y (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts.
(1) Merge15 (work-merge15, HP_MERGE15=1 implies tempgen
implies merge14, no format change): FULL archive 32
4,344,545 vs merge14 4,345,848 (-1,303, -0.030%,
7W/25T/0L never-worse), SHA-256 hostile PASS 32/32;
fast 34 5,967,301 byte-identical 34/34, PASS 34/34.
Cathedral six 343,681 (was 344,380); holes unchanged
flat 310,625 (-0.09% fm4), screenshot 240,403 (-0.95%),
helix 54,978 (-0.28%). Enc_cpu archive +1.82%
indicative cross-session, dec +0.16%. Compat 155/155,
ASan/UBSan clean 420 mutations, regen md5-stable,
plain/merge14 byte-identical.
(2) Learned longer phase-A (work-learn9, NOT merged):
pre-committed, Kodak not evaluated, causal only.
1000-step phase-A + post-hoc raw cal, QAT/EMA dropped:
G1 FAIL val28 c256 int switched 2.8895 vs <=2.80
(sets-off 3.0639 vs <=2.97), +0.071 worse than learn8
best causal 2.8184 -- longer as configured is a
regression, killed. Set gain 0.1744 exact 28/28 PASS.
Mechanism: stretched cosine held lr high, blowout
@450, stability binds not step count. Next: learn8
400-step schedule + low-lr float continuation.
5-10% all fronts NOT achieved. Next: low-lr learned
continuation, archive enc scout, Joshua eye/test.
Pushed github joshuagwatts/holopress lab/ for Grok
(no corpus images/checkpoints/Kodak rows).
Install/site Joshua go.

### Held-out corpus (2027-01-01/02, work-heldout/)
Freeze pushed BEFORE download (b2eef25, manifest sha256 0366d4dd…):
600 images 256x256 RGBA8, Tier A OI-test photo 240 CC BY author-split,
Tier B graphics 240, Tier C gradient/texture 120 procedural seeds frozen.
300 dev un-benched / 300 test benched hash-exact: merge15-fast
15,575,194 (299/300) vs cjxl-e9 14,972,342, e10 14,997,718,
WebP-m6 16,400,884, fm4 14,957,100; fast geomean/best 1.0554.
Archive first-10/class (70): merge15 2,965,626 = merge14 −2B, 65/70
(5 timeouts 600s counted), geomean/best 0.9378. Per-class arch/best:
flat 0.583, screenshot 0.607, palette 0.704, texture 1.010,
photo 1.029, alpha 1.038, gradient 2.489 WORST (smooth sine regime,
fm4/cjxl crush us — prior linear-ramp gradient misled). Fast hash
fail gradient-test-024 unreproduced under contention. Held-out verdict:
graphics dominate, photo/alpha/gradient behind; 5–10% all fronts NOT
achieved. Images local only; manifest/results pushed lab.

## Gated trials O2/synthfeat/N4N10 round 2027-01-02z (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts. Base merge15 archive
4,344,545 (merge14 4,345,848), archive 32 hash-exact hostile,
never-worse each.
(1) O2 per-tile64 predictor (work-o2, HP_O2=1 hdr37): KILL.
4,344,462 (-83, -0.002%, 1W/31T/0L), enc +11.0%; oracle gain
does not transfer, incumbent med+OLS+bias+mixer already captures
it, switching disrupts adaptation. O10 rider not cheap in correct
hosts, not faked. Compat 303/303 ASan 48/48.
(2) Synth med3+prevres feature (work-synthfeat, HP_SYNTHFEAT=1):
KEEP candidate. 4,343,741 (-804 vs merge15, 6W/26T/0L),
cathedral six 343,681->342,877 (-0.234%), blend-final-pred
mode9; prevres scaling carries, most discovery 18% already banked.
Enc +14.7% cathedral (~+2% archive-equiv). Compat 48/48 ASan clean.
(3) N4/N10 contexts (work-n4n10, HP_N4N10): N4 4,343,989 (-556),
N10 4,343,927 (-618), combined 4,343,396 (-1,149, -0.026%,
9W/23T/0L), enc +10.9%; realized ~2% of MI projection, most
already banked. Flat-art-1 -745 combined. Compat 196/196 ASan clean.
Note synthfeat/N4N10/O2 each use hdr37 independently -- merging
needs renumber + combined re-bench, gains may overlap (helix/
cathedral shared wins). 5-10% all fronts NOT achieved.
Pushed github joshuagwatts/holopress lab/ for Grok
(no corpus images/checkpoints/Kodak rows). Install/site Joshua go.

## Merge16 synth+N4N10 combined round 2027-01-02aa (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts.
(work-merge16-synthn4n10, HP_MERGE16SN=1; naming: concurrent
work-merge16 held-out lane owns gradfix hdr39/photoalpha
hdr40, this lane separate, no hdr collision.)
Renumber: synthfeat keeps hdr37/ext7/cfg13; N4/N10
hdr37->hdr38/ext8/cfg14 (bit0=N4 models 100/101, bit1=N10
102/103, +1 header byte vs lane). Combined synth+N4 trials
A9/C9/A7 cfg13+cfg14=3 hdr38 band-gated. Order synth ->
N4N10 -> combined, exact abort, min-selection.
Archive 32: 4,342,589 vs merge15 4,344,545 (-1,956,
-0.045%, 11W/21T/0L never-worse), exact decomposition
19 gated measured hostile SHA PASS + 13 gate-closed banked.
Stages: synth 4,343,741 (-804, lane-exact), +N4N10
4,342,674, +combined 4,342,589 (-85 cathedral extra;
overlap ~zero vs lane sum -1,953). Cathedral six
342,792 (-889 vs merge15); flat-art-1 309,881 (-0.33%
fm4), helix 54,797 combined, screenshot unchanged.
Trial CPU 310.15 (+12.7% archive enc, cross-session);
fast untouched. Host smoke helix 54,797 + flat-logo-7
7,299 hdr38 hostile PASS = decomposition sizes.
Compat 36/36 (hdr37/38/combined exact, merge15
clean-reject, cfg13/14=0 + host merge15 byte-identical,
invalid rejects, 60 mutations), ASan/UBSan clean.
5-10% all fronts NOT achieved. Next: combine with
work-merge16 hdr39/40 + portfolio, trial CPU trim.
Pushed github joshuagwatts/holopress lab/ for Grok
(no corpus images/checkpoints/Kodak rows).
Install/site Joshua go.

## Merge16 held-out fixes round 2027-01-02 (candidates only, no install/site)
Creator: Joshua Garrett Watts / Holowatts. Integrates the three
held-out lanes on merge15 (work-merge16, HP_MERGE16=1 implies
gradfix+photoalpha+merge15; HP_TIMEOUTFIX budget/scout opt-in):
(1) Gradfix hdr39 smooth-gradient fitted-stencil trials.
(2) Photoalpha appended trials, alpha-route renumbered
hdr39->hdr40. (3) Timeoutfix esc registry fix ALWAYS ON (stale
prob-base registry cleared per esc host trial/decode + overlap
eviction; fixes undecodable hdr22 class, no format change) +
HP_TIMEOUTFIX budget/scout/proj-abort. Timeoutfix dev bench
finished: 18 dev x2 tiers 36/36 hash, archive 810,719 vs
merge15 825,077 enc_cpu 183 vs 429, fast +2,508 enc 48 vs 63.
Dev tuning only (13 items x4 variants, 52/52 hash): merge16
archive/fast 0 losses vs merge15 (geo 0.908/0.834); budget
allowance archive +8.0+n*8e-5 + bitmix 25% reserve for
appended trials (first allowance lost photoalpha archive
wins) retains all lane wins under merge16tf at +492/+357 B
for -29/-32% enc_cpu. Compat 78/78 (hdr39/40 merge15-ref
clean-reject, lanes-off = merge15 sizes, trunc no-crash;
found+fixed photoalpha fitpred tiny-image crash, n>=16384
gate). Curated merge16: fast34 5,964,999 vs merge15
5,967,301 (-2,302, 3W/31T/0L, wins hdr40 route), archive
subset9 stated 866,772 ties 9/9 (flat-art-1 310,625, helix
54,978 preserved; full archive32 not rerun, contention).
ONE test-split run merge16tf: archive first-10/class 70/70
PASS (merge15 65/70 timeouts, all complete), 3,109,903,
geo/best-rival 0.8509 (merge15 0.9378), gradient class
2.489->1.193, photo 1.025, alpha 1.037, graphics dominate;
fast gradient/photo/alpha 180/180 PASS (merge15 179/180,
gradient-test-024 hdr39 13,535 exact), 10,173,846 vs
cjxl-e9 10,131,727 / fm4 10,247,395, vs merge15-fast
-651,240 geo 0.882. Enc_cpu archive mean 14.3/max 32.0,
fast mean 6.8/max 12.4 -- timeouts/hash fail eliminated.
5-10% all fronts NOT achieved (gradient/photo/alpha still
behind best rival). Pushed github joshuagwatts/holopress
lab/ (work-merge16 + timeoutfix RESULTS, no corpus images).
Install/site Joshua go.
