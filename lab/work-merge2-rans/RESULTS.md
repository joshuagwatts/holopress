# rANS lanes + alias decode — integration candidate (2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Candidate:
`work-merge2-rans/holopress6.c` (copy of top-level + patch, reproducible
via `patch.py`; top-level `holopress6.c`/`REPORT.md`/`site/` untouched).
Build: `cc -O3 -o hp6lanes holopress6.c -lm -l:libzstd.so.1` (mainline
comparison binary `hp6main` rebuilt from top-level source, same flags).

## Verdict

**Safe to merge, with lanes opt-in (default off).** Alias-table decode +
getenv hoist is the measured win: **1.5–1.7x decode on alpha-1 G,
~3.1x on cathedral F**, zero format change, byte-identical output.
4-lane interleaving is correctly integrated, format-signaled and
hash-exact, but **end-to-end neutral on top of alias in the current
scalar decoder** (best-of-runs ratio 1.00–1.03x) while costing
+20..27 B/file and an HP7 format break. So the candidate defaults
`HP_LANES=1`; `HP_LANES=2/4/8` enables lanes. Flip the default only
when slices/SIMD make entropy the bottleneck again (see below).
This contradicts the work-rans estimate of ~1.75x end-to-end for lanes:
that bench's 1-lane baseline was already alias-decoded with
precomputed contexts; in hp6 the predictor/context work between
symbols already hides the rANS state-chain latency once alias +
getenv removal land, so lanes have nothing left to unlock scalar-ly.

## What changed (single choke point: rans_encode / rans_dec_sym / ans_parse)

All ANS modes (E token, F plane, G DP, palette, banded G) share
`ans_build_c`/`ans_parse`/`rans_encode`/`rans_dec_sym`, so lanes slot
in once; modeling, freqs, extra-bits and cache streams untouched.

- **Lanes**: symbol i -> lane i&(lanes-1), independent state + renorm
  byte stream per lane. Same byte renorm, `RANS_L=2^23`, 12-bit freqs
  as mainline (16-bit renorm from work-rans deliberately NOT taken:
  it changes state bounds for no measured need; revisit with slices).
- **Signaling**: blob byte4 bits3-4 = log2(lanes), bit5 = ANS-stream-v2
  (both previously unused; split/adapter/tree bits unchanged), plus
  (lanes-1) u32 LE lane lengths at head of ANS section (last lane =
  remainder). **Outer header becomes `HP7` when lanes>1** — required
  for clean rejection: pre-lane decoders ignore blob flag bits and
  would silently misdecode; the version byte is the only hard gate
  they check (verified: mainline binary on HP7 files exits rc=1
  "bad header", no output). Non-ANS winners (A/B/C/D/stored) stay HP6
  even with HP_LANES=4. Decoder accepts HP4/5/6 (1 lane) + HP7, and
  rejects lanes>1 under HP6, lane bits without v2 flag, bad lane
  lengths.
- **Alias decode**: lazy per-histogram 4096-entry table,
  slot -> sym(12b)|cum(12b)<<12, freq via `hh->freq[sym]`.
  Trap found in testing: sym+cum+(freq-1) is 36 bits — it does NOT
  pack into u32 at hp6 alphabets (cache hist alpha=4096, freq up to
  4096; prototype's alpha was 11). First version overflowed
  (freq 4094 decoded as 254, flat palette hash FAIL); fixed packing
  above, re-verified. alpha>4096 (not producible by current encoder)
  falls back to binary search.
- **getenv hoist**: `HP_TRACE_SYM`/`HP_TRACE` were getenv()-per-symbol
  in `rans_dec_sym`/`hyb_decode`; now cached once. Likely a large
  share of the alias win — mainline F decode was ~4.9 Msym/s.
- **ans_parse hardening** (reject-only, valid files unaffected): blob
  bounds, Kc<=nhist, alpha>=1, per-hist freq sum == 4096 (alias needs
  exact CDF), assign<Kc, exact zstd output length, lane-length
  validation in `rans_dec_init` (now returns success/failure; all
  call sites check).

## Hash / compat results (SHA-256 exact RGBA, bench.py / bench.json)

| item | mode | mainline B | lanes4 B | delta | cand dec old | cand dec lanes4 | main dec lanes4 |
|---|---|---:|---:|---:|---|---|---|
| alpha-1 1920x1080, fast env tournament | D+ (non-ANS) | 242,074 | 242,074 | 0 | PASS | PASS (HP6) | PASS |
| alpha-1 `--only-g` fast env | G | 284,344 | 284,371 | +27 (+0.010%) | PASS | PASS | reject rc=1 |
| cathedral 480x270 default | G | 84,073 | 84,094 | +21 | PASS | PASS | reject rc=1 |
| cathedral `--force-ans-plane` | F | 152,133 | 152,156 | +23 | PASS | PASS | reject rc=1 |
| cathedral `--force-ans-token` | E | 96,773 | 96,793 | +20 | PASS | PASS | reject rc=1 |
| gradient 512x384 default | B (non-ANS) | 511 | 511 | 0 | PASS | PASS (HP6) | PASS |
| flat-shapes 512x384 default | palette | 444 | 467 | +23 (+5.2%) | PASS | PASS | reject rc=1 |

- Lane-count sweep (cathedral F): lanes2 152,143 (+10), lanes4
  +23, lanes8 152,186 (+53), all hash PASS. Overhead formula:
  (lanes-1)x8 B (extra states + length table) +/- ~3 B state-rounding
  variance. On tiny flat files +23 B is 5.2% — another reason lanes
  are not default-on; tournament still protects vs other modes.
- `HP_LANES=1` (and now default) output byte-identical to mainline on
  alpha-1-onlyG, cathedral E/F, gradient, flat-shapes; verified
  default encode == mainline file on alpha-1-onlyG. Cathedral G
  whole-file differs only in the cache-stream tail (151 B) with ANS
  section byte-identical — and mainline-vs-mainline re-encode differs
  at the same place: pre-existing encoder nondeterminism in that
  section, not a lanes effect. Both files hash PASS.
- Note alpha-1's fast-tier tournament winner is Mode D+ arithmetic,
  not ANS — lanes/alias do not affect that file at all. ANS decode
  speed matters where E/F/G/palette win (cathedral-class, flat,
  only-G/edit tier).
- Encode time: no material change (alpha onlyG 16.5s vs 16.8s wall
  under VM contention; cathedral cases within noise).

## Decode speed (decspeed.py, taskset -c 0, interleaved reps)

VM heavily contended by parallel merge work (load 3–6 on ~1.5 CPU;
bimodal 35/63 ms reps on cathedral). Best-of-runs is the reliable
statistic; medians in decspeed.json/log. Three runs, best times:

| file | mainline | alias, 1 lane | alias + 4 lanes |
|---|---:|---:|---:|
| alpha-1 onlyG 1920x1080 | 355–386 ms | 223–230 ms (**1.55–1.73x**) | 223–227 ms (1.59–1.70x) |
| cathedral F 480x270 | 104–105 ms | 33–34 ms (**3.06–3.16x**) | 33 ms (3.03–3.16x) |

Lanes vs alias-only: 1.00–1.03x — noise. always_inline
`rans_dec_sym` variant also measured: no gain, +20 KB binary, dropped.
Alias table memory: 16 KB per histogram actually used (lazy build;
~99 hists worst case in G, hot set far smaller), freed on encoder
side, leaked with the rest of AnsPayload on decoder side (existing
style; ASan leak report only, no memory errors).

## Safety checks

- Fuzz (fuzz.py): 363 truncations/byte-flips of a laned cathedral-F
  file — 0 crashes, 0 timeouts. Targeted lane-length corruption
  (0/1/3/0xFFFFFFFF/oversize) rejected rc=1.
- ASan+UBSan build: decode alpha-1/cathedral E/F/G/flat laned + old
  files clean (detect_leaks=0; leaks are pre-existing style).
- Old files decode: every mainline-encoded file above PASSes in the
  candidate decoder. New laned files: old decoder rejects cleanly.
  Default candidate output = mainline format, old decoders read it.

## Risks / open items for merge decision

1. **HP7 is a format break by design** when lanes are enabled:
   anything downstream that pattern-matches `HP6` (site viewer,
   HoloAlley, conformance vectors) must learn HP7 before lanes are
   ever default-on. With default lanes=1 nothing changes on disk.
2. Banded G (`HP_BANDS>1`): each band is an independent ANS payload,
   so lane overhead is +~24 B **per band**. Untested here (opt-in
   env path); code path is the same ans_build/ans_parse per band.
3. Lanes pay off only with a restructured decoder (precomputed
   contexts, SIMD rANS, or row-band slices parallelizing predictor +
   entropy — work-rans slice numbers still stand). The format
   signaling here (v2 bit + log2 lanes) leaves room: v2 with
   lanes=1 is accepted by the decoder for a future 16-bit-renorm
   stream.
4. If lanes ever default on for tiny/flat content, consider gating
   by payload size (e.g. lanes only when ANS section > 8 KB) to
   avoid the +5% flat-file cost.

## Reproduce

```
cd ~/workspace/holopress/work-merge2-rans
python3 patch.py            # regenerates holopress6.c from ../holopress6.c
cc -O3 -o hp6lanes holopress6.c -lm -l:libzstd.so.1
cc -O3 -o hp6main ../holopress6.c -lm -l:libzstd.so.1
python3 prep.py             # inputs + SHA-256 (inputs.json)
python3 bench.py small      # cathedral default/E/F (slow: full tournament)
python3 bench.py alpha      # alpha-1 --only-g fast env
python3 bench.py lanes248   # lane-count sweep
python3 decspeed.py         # interleaved decode timing
python3 fuzz.py             # corruption safety
HP_LANES=4 ./hp6lanes e 480 270 --force-ans-plane < cathedral.rgba > out.hp
./hp6lanes d < out.hp | sha256sum   # == cathedral.rgba hash in inputs.json
```
