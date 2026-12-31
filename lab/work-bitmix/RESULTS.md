# HoloPress lane 2 — bit-mixer (hdr28) results

Creator: Joshua Garrett Watts / Holowatts.
Status: archive-tier tournament **candidate only** in this lane.
No mainline install, no REPORT.md/site/git edits. Clean-room,
fixed-point decode; no rival code read, copied, or run.

Base: merge8 (`base.c`, pristine merge8 `holopress6.c`).
Candidate: `bitmix.inc.c` (md5 `29f97e64a3a284d9552c605ebf7b3ca3`,
58,924 B) wired by `patch_bitmix.py` into `holopress6.c` /
`hp6bitmix`. Regen: `./regen.sh` (patch chain from
`bitmix.v1.inc.c.bak`, verified byte-identical in a temp dir,
then `patch_bitmix.py` + build).

## Wiring

- `HP_BITMIX=1`: hdr28 candidate in the archive-tier tournament.
  Not implied by `HP_MERGE8=1`, so plain/merge8-only paths are
  untouched. Gate: archive tier, current best ≤ 2.5 B/px,
  n ≤ 16 MP (`HP_BITMIX_FORCE` bypasses). Min-selection against
  the merge8 winner ⇒ never-worse by construction, bench-verified
  below.
- `HP_BITMIX_ONLY=1`: isolation encode. `HP_BITMIX_CFG=a,b,c,d,e,f`
  forces one trial; `HP_BITMIX_TRIALS=n` caps trials (default 6);
  `HP_BITMIX_MASK` ablates models; `HP_BITMIX_STATS=1` is an
  encode-only per-stage bit-cost meter (sole `log2` user).
- Payload: `[cfg][cfg2][cfg3][cfg4][cfg5][cfg6][mask32]
  [constmask][const int16s][stream]`. Decode reads everything
  from the payload; hostile env (wrong cfg/mask/tier, lane off)
  does not affect it.
- Lane decoder clean-rejects unknown `hdr[3]>28` (rc=1). The old
  merge8 decoder **segfaults** on hdr28 (compat rc=-11): decoder
  must ship with encoder; that crash is base behavior for any
  unknown mode, not bitmix-specific.

## Design

Per-pixel, in order: 12 copy candidates (W, hash-match, N,
4-entry MRU successor slots from hash(W,N), NW, NE, succW,
succN, succW slot1) → palette-id coding (static first-appearance
palette, cap 2048, id bits MSB→LSB) or literal residual
(MED predictor + OLS correction, exponent/mantissa split,
per-channel clamp so |residual| ≤ 510). Every bit is coded by a
32-model logistic mixer (fixed-point weights) + APM stage.
Color transforms xf0 (G,R−G,B−G,A) / xf1 (YCoCg-like) per trial.

Six archive trials:
`76,13,255,0,73,2` / `76,13,255,0,73,0` / `92,13,255,0,73,2`
(idcode xf0, rate0/rate1, ±activity split),
`80,13,255,0,41,0` / `81,13,255,0,41,0` (literal xf0/xf1),
`77,13,255,0,73,2` (idcode xf1).

## What was broken in the inherited engine

Mixer weights were small integers (~12–20) with updates ~9
units/bit → saturation/oscillation; table adaptation mis-scaled
for sparse hash contexts; OLS learning truncated to ~zero;
residual clamp allowed exponent 9, colliding stage classes and
desyncing contexts. Fixes: fp64 fixed-point weights (init
384–768, gradient shift 17+code, clamp [−2048,4096]), table
shift `2+rate`, OLS shift `5+2*code`, residual clamp ≤510,
node-LSB context splits, 4-entry successor slots (was 1),
palette-id coding (was MTF gamma position — the single biggest
win: helix 63,713 → 60,377). Rejected after measurement: faster
OLS, Paeth/gradient predictor, candidate-base residual, run
extension, MTF transpose, palette-id delta, MTF position limit.

## Bench (final.jsonl, 18/18 SHA-256 exact, hostile decode env)

Holes:

| item | merge8 archive | bitmix archive | Δ | fm4 | vs fm4 |
|---|---|---|---|---|---|
| flat-art-1 | 358,053 (hdr24) | **353,965 (hdr28)** | −4,088 (−1.14%) | 310,913 | +13.85% |
| cathedral-nave-helix | 62,542 (hdr21) | **60,304 (hdr28)** | −2,238 (−3.58%) | 55,135 | +9.38% |
| screenshot-1 | 273,743 (hdr26) | **265,279 (hdr28)** | −8,464 (−3.09%) | 242,698 | +9.30% |

Controls (bitmix candidate loses, merge8 winner retained —
never-worse on all 9 items, 4 wins / 5 ties / 0 losses):

| item | merge8 = bitmix-archive | hdr | best bitmix trial |
|---|---|---|---|
| flat-shapes | 324 → **279** | 28 | 279 (win, −13.89%) |
| photo-ish | 116,642 | 22 | 127,078 |
| gradient | 511 | 0 | 6,299 |
| cathedral-nave-mirror | 54,807 | 19 | 56,570 |
| alpha-photo | 155,659 | 18 | 197,948 |
| flat-logo-3 | 23,417 | 25 | 23,821 |

## Compat (compat.log)

- Fast tier and `HP_MERGE8`-only archive: **byte-identical** to
  merge8 ref on flat-shapes, helix, photo-ish, alpha-photo.
- Plain archive: same size + both decode SHA-exact on all four.
  Not byte-identical because plain archive search is
  nondeterministic in the merge8 base itself (verified: 2 runs
  of each binary on helix → 4 different shas, all 64,182 B).
- Deterministic bitmix-only re-encode (helix 60,304, hdr28);
  hostile-env decode SHA-exact; truncation (half/20B/9B) and
  mid-file bitflip: rc=1, no crash.
- Edge round-trips exact: 1×1, 1×64, 64×1, constant,
  hidden RGB under alpha=0, 64×64 noise, all-white — each with
  all trials, iddelta cfg, and runext/literal cfg.
- ASan+UBSan harness (`bmh-asan`, leak detection off — leaks are
  harness buffer ownership): helix idcode and flat-shapes
  literal encode+decode clean, SHA-exact. Full-binary ASan not
  run.

## Cost (per-child CPU; wall time unreliable, VM contended)

Encode CPU, merge8 → bitmix-archive (6 trials added):
flat-art-1 63.6→116.6 s, screenshot-1 60.3→115.0 s,
helix 35.5→43.8 s, photo-ish 21.5→41.1 s, alpha-photo
51.3→86.8 s, gradient 0.5→12.9 s (gate runs trials even when
the winner is 511 B — a `cur_best` floor would fix this at the
cost of the flat-shapes win). Encode RSS up to ~401 MB
(screenshot, mostly merge8's own tournament).

hdr28 decode: helix 0.32 MB/s, flat-art-1 0.70 MB/s,
screenshot-1 1.17 MB/s, flat-shapes 4.54 MB/s. Decode RSS
53–68 MB. This is slow and heavy versus merge8 winners
(e.g. screenshot hdr26 decodes at 72 MB/s); archive-tier only
is the right home, and decode speed is the main adoption cost.

## Honest gaps

- All three holes improve over merge8 but **none reaches fm4**:
  flat-art-1 +13.85%, helix +9.38%, screenshot +9.30%.
- Palette-id gains are strongest on low-unique-color items
  (helix 1,154 colors, screenshot 396); flat-art-1 has 69,833
  unique colors against a 2,048 palette cap, and its win comes
  from the literal xf1 trial, not idcode. Corpus-fit risk is
  real; bench scope is 9 items, not the full corpus.
- Photo/alpha/mirror/logo bitmix trials lose outright; the
  candidate only pays on flat/palette/screenshot classes.
- Six trials roughly double archive encode CPU on large items.

## Reproduce

```sh
cd ~/workspace/holopress/work-bitmix
./regen.sh
timeout 3600 python3 bench_bitmix.py merge8-archive,bitmix-archive \
  flat-art-1,screenshot-1,cathedral-nave-helix,photo-ish,flat-shapes,gradient,cathedral-nave-mirror,alpha-photo,flat-logo-3 \
  4 final.jsonl
python3 -u compat.py
gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all \
  -o bmh-asan harness.c -lm
ASAN_OPTIONS=detect_leaks=0 HP_BITMIX_CFG=77,13,255,0,73,2 \
  ./bmh-asan e 480 270 < ../work-cjxl2/corpus/cathedral-nave-helix.rgba > /tmp/asan.hp
ASAN_OPTIONS=detect_leaks=0 ./bmh-asan d < /tmp/asan.hp | sha256sum
```

Data: `final.jsonl` (bench), `compat.log`, `sweep*.jsonl`
(cfg exploration; early sweeps predate payload changes),
`smoke.jsonl` (inherited engine). Patch chain:
`patch_dyn.py` … `patch_final.py` in `regen.sh` order.
