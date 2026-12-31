# Interleaved rANS lanes — prototype results (2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Steal #5 from
research/batch2-classical-adoption.md (Giesen 2014 interleaved rANS).
Measured prototype only; no originals edited. All work in work-rans/.

## Method

- **Real symbol stream, not synthetic**: alpha-1 (1920x1080 RGBA,
  real-frames/alpha-1.png), plane-order, Paeth predictor per channel,
  zigzag + hybrid-integer split=2 tokens (hp v5 style). 8,294,400
  symbols, alphabet 11, residual zero-fraction 92.0%, mean |res| 0.60.
  Context = channel(4) x gradient-magnitude bucket(4) = 16 clusters —
  a coarse stand-in for hp6's clustered contexts (11,664 contexts ->
  K histograms). Coarse contexts make the stream *larger* than hp6's
  (373,846 B token stream + 45,943 B extra bits vs hp6 alpha-1
  ~242 KB all-in) but the symbol distribution/entropy rate
  (~0.36 bits/sym token) is the realistic decode workload shape.
  Extraction verified: C predictor bench reproduces extract.py tokens
  bit-exact (FNV-1a cb98f7c39fe949e1 both sides).
- **rANS**: 12-bit prob precision, **16-bit renorm radix, <=1 renorm
  step/symbol** (bounded, per Giesen caveat), state in [2^15, 2^31),
  uint32. Decode via per-context 4096-entry alias table
  (sym|cum|freq packed u32) — note current hp6 rans_dec_sym does a
  binary search over cum + byte renorm + getenv() per symbol; alias
  table alone is a separate decode win available at any lane count.
- **Lanes**: symbol i -> lane i mod N, independent state + 16-bit-word
  stream per lane, scalar unrolled decode (no SIMD). Context stream
  precomputed (decoder computes it in predictor work, costed
  separately below). Round-trip memcmp + FNV verified every config;
  generic any-lane-count decoder also verified PASS at every N.
- **Timing honesty**: this VM is heavily contended (load ~14 on ~1.5
  CPUs during measurement; serial mul-add chain calibrates at only
  91-162 M/s vs ~1 G/s on a quiet desktop core). Absolute MiB/s are
  VM-bound and roughly an order of magnitude under ryg_rans desktop
  numbers. Best-of-5 rounds x 3 reps, taskset -c 0. **Ratios between
  lane counts are the deliverable**; absolutes will scale up on real
  hardware.

## Results: decode speed + size overhead (measured)

| lanes | stream bytes | overhead vs 1 | decode MiB/s (best) | median | Msym/s | speedup |
|------:|-------------:|--------------:|--------------------:|-------:|-------:|--------:|
| 1 | 373,846 | — | 11.3 | 10.7 | 11.9 | 1.00x |
| 2 | 373,848 | +0.001% | 23.7 | 14.9 | 24.9 | 2.10x |
| 4 | 373,858 | +0.003% | 34.7 | 29.1 | 36.4 | 3.07x |
| 8 | 373,870 | +0.006% | 44.3 | 39.5 | 46.5 | 3.92x |
| 16 | 373,890 | +0.012% | 39.6 | 38.4 | 41.6 | 3.50x |

- Size overhead is exactly the extra final states: +4 B/lane, nothing
  else. Interleaving is size-free for practical purposes.
- Scaling saturates ~8 lanes scalar (superscalar issue width + alias
  table cache pressure: 16 ctx x 4096 x 4 B = 256 KB). 4 lanes is the
  sweet spot default (matches batch2 design); 8 for a fast tier.
- Encode (single-thread, reverse-order, division per symbol):
  ~7-15 MiB/s on this VM, roughly lane-count independent. Encode is
  not the target; lanes don't hurt it materially.
- Generic decoder (runtime lane count, modulo indexing): 11.9-19.3
  MiB/s — decodes any N correctly but leaves ~2x on the table vs
  unrolled. Ship unrolled 1/2/4/8 + generic fallback; format allows
  any N, scalar decoder decodes any N (requirement met).

## Honest bound: entropy fraction of decode (measured components)

Predictor+context work (Paeth + gradient bucket + zigzag/token,
pred_bench.c, same stream): **20.7 Msym/s** (0.402 s / 8.29M sym).
Entropy decode alone: 11.9 Msym/s 1-lane, 36.4 @4, 46.5 @8.
Serial sum estimate for a plane-mode decoder on this stream:

| config | entropy s | predictor s | total s | end-to-end |
|--------|----------:|------------:|--------:|-----------:|
| 1 lane | 0.697 | 0.402 | 1.10 | 1.00x |
| 4 lanes | 0.228 | 0.402 | 0.63 | **1.75x** |
| 8 lanes | 0.178 | 0.402 | 0.58 | **1.90x** |

Entropy is ~63% of 1-lane decode here; after 4 lanes the predictor
is the bottleneck (64% of remaining time). Caveats: hp6's real
context computation is richer than 16 buckets (729 gradient contexts
x prev-error buckets, tile predictors, cross-channel), so its
predictor share is likely *larger* and end-to-end lane gain somewhat
smaller than 1.75x; conversely hp6's current entropy decode (binary
search + byte renorm + getenv/symbol) is slower per symbol than this
bench's 1-lane alias decoder, so replacing it gains more than the
lane ratio alone. Net: **expect ~1.5-2x end-to-end scalar, not 4x**,
unless slices also parallelize the predictor across threads.
A gprof split of hp6's own ANS-plane decode was attempted but not
obtained: encoding alpha-1 with --force-ans-plane did not finish
within ~25 min wall (~3.5 min CPU) under VM contention (load ~14),
so no hp6-native profile is claimed. The component measurement above
is the grounded bound; rerun `hp6pg d` (built in work-rans/) on a
quiet machine for the native split.

## Slices: per-slice static CDF cost (measured on alpha-1 stream)

Row-band slices (band of rows x all channels = parallel unit), each
with own 16-cluster static CDFs; token bytes = cross-entropy with
+0.5 smoothing, tables zlib-9 compressed (hp6 ships zstd blob,
similar scale):

| slices | token bytes | tables | total | vs 1 slice |
|-------:|------------:|-------:|------:|-----------:|
| 1 | 373,200 | 277 | 373,477 | — |
| 4 | 356,039 | 606 | 356,645 | -4.5% |
| 8 | 346,545 | 1,213 | 347,758 | -6.9% |
| 16 | 343,180 | 2,179 | 345,359 | -7.5% |
| 32 | 341,571 | 4,156 | 345,727 | -7.4% |

Surprise: per-slice static CDFs *shrink* this stream — spatial
non-stationarity (alpha-1's transparent vs content bands) beats
table overhead up to ~16 slices. This is with coarse 16-cluster
contexts; hp6's finer clustered contexts already capture some of
this, so the slice gain there will be smaller (estimate, unmeasured).
Either way the batch2 gate (static-CDF cost <=0.5% for edit tier)
passes easily on this frame: slices are size-neutral-to-positive
before counting parallel-decode benefit. Predictor state at slice
boundaries: Paeth needs the row above — either store 1 boundary row
per slice or predict first row from left-only (tiny size cost,
unmeasured, standard practice). Contexts crossing slices similarly
reset.

## Integration plan

### hp6 ANS modes (E token / F plane / G) — low cost, do first
- Lanes slot into exactly two functions: `rans_encode` (partition
  ASym stream round-robin, N states, N word streams) and the decode
  loop calling `rans_dec_sym`. Symbol/context modeling untouched.
- Format: payload lens[5] header gains lane count (1 byte in the
  zstd blob header next to split/ctx4 flags, or a new lens entry for
  per-lane stream lengths: N x u32). Old decoders must reject
  lanes>1 cleanly — bump a flag bit; conformance vectors per lane
  count (work-harden discipline).
- Simultaneously: alias-table decode (replace binary search),
  16-bit renorm (replace byte renorm — changes bitstream, same flag
  bump), hoist getenv() out of per-symbol path. These three are
  probably worth as much as lanes at N=1 and stack with them.
- Encoder cost: none structural (same symbol stream, N reverse
  passes or one pass with N states buffered per lane).
- Mode E/G token streams have data-dependent symbol counts (matches
  consume pixels); round-robin by symbol index still works —
  decoder knows symbol order, lanes are just entropy states.

### Slices (parallel predictor + entropy) — format decision, second
- Slice = row band, independent context/predictor state + own lanes
  + own CDF blob section. Header: slice count + per-slice byte
  lengths (seekable, threadable). 8-16 slices measured size-positive
  above; threads then scale decode near-linearly until memory BW.
- This is the only route past the ~1.9x scalar ceiling, because it
  parallelizes the predictor too.

### hp9 video — bigger change, later
- hp9 entropy is adaptive binary range coding; lanes don't drop in.
  Options: (a) per-slice static-CDF rANS tier for edit/seek
  (batch2 design: adaptive binary stays max-ratio tier), gated on
  measured size cost vs adaptive on grain/alpha frames — unmeasured,
  the alpha-1 slice result suggests static CDFs are not obviously
  costly, but hp9's adaptation is doing real work on grain;
  (b) slice-parallel binary coder (independent slices, serial within
  slice) — no entropy change, thread scaling only.
  Recommend (b) first if video decode is the pain, (a) as a new
  tier flag after a size gate measurement.

## Verdict

Adopt 4-lane interleaved rANS + alias decode + 16-bit renorm in hp6
ANS modes: measured 3.07x entropy decode, +12 bytes, ~1.75x
estimated end-to-end scalar on alpha-1 plane stream. Add row-band
slices (8-16) as the parallel tier: measured size-positive on
alpha-1, unlocks thread scaling of predictor+entropy. Do not expect
4x end-to-end from lanes alone — predictor-bound after 4 lanes.
hp9: slices first, static-CDF rANS tier only after size gate.

## Reproduce

```
cd ~/workspace/holopress/work-rans
python3 extract.py            # tokens.u8/ctx.u8/extra.bin/stats.json
gcc -O3 -march=native -o rans_bench rans_bench.c && taskset -c 0 ./rans_bench
gcc -O3 -march=native -o pred_bench pred_bench.c && taskset -c 0 ./pred_bench
```
Files: rans_bench.c, pred_bench.c, extract.py, stats.json,
rowband.json, calib.c (VM calibration). alpha1.rgba = decoded
alpha-1 RGBA. hp6 copy + hp6pg built here for profiling; originals
untouched.
