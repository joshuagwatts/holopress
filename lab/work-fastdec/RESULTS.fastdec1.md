# HoloPress fastdec — exact decode-cost trim of merge12 hdr33

Creator: Joshua Garrett Watts / Holowatts. Candidate only, no
mainline install, no site. Clean-room fixed-point; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code.

Base = merge12 (`bitmix.merge12.inc.c` md5 cc70ff28…,
`holopress6.merge12.c` 04a6a5cd…, fast 34 items 5,967,301,
enc_cpu 659.6, dec_cpu 62.3 = 3.64× merge11 17.1).
`patch_fastdec.py` regenerates `bitmix.inc.c` (md5 6981cb36…)
from the pristine merge12 copy with asserted replacements;
host/harness sources unchanged. Every change is
output-identical for every config, not just hdr33: encoded
bytes and decoded pixels are unchanged, so fast size stays
**5,967,301 (−1.453% vs merge11, never-worse per item)** and
archive semantics/sizes are untouched. No format change;
merge12/merge11 decoder compatibility is exactly as merge12
(hdr33 still clean-rejected by merge11).

## Headline

- **Prof-9 hdr33 decode (84% of hdr33 dec_cpu, interleaved
  A/B, per-child rusage, SHA-exact): 60.11 → 35.21 CPU-s,
  ratio 0.586 (−41.4%)** vs merge12 harness, same files.
  Per item ratio 0.50–0.65 (table below). VM was heavily
  contended by parallel lanes (absolute CPU inflated vs the
  merge12 lane measure); interleaved ratio is the claim.
- **Full fast corpus bench (34/34 SHA-exact hostile decode):
  size 5,967,301, file_sha identical to merge12 on 34/34,
  enc_cpu 643.6 vs merge12 lane 659.6 (−2.4%), dec_cpu 48.89
  vs 62.34 (−21.6% cross-session)**. Cross-session CPU is
  contended/noisy (non-hdr33 photo-phone-1 dec inflated
  2.22→3.05 in this session), so the interleaved prof-9
  ratio 0.586 is the dec claim; bench dec is a floor check.
- Estimated full-corpus dec at prof ratio: hdr33 55.42 →
  ~32.5, total ~39.4 vs merge11 17.1 = **~2.3×** (was 3.64×).
  Still a real fast-tier price, stated plainly; 5–10% better
  on all fronts NOT achieved.
- Archive spot check (flat-shapes/flat-logo-5/flat-logo-7/
  helix, merge12 archive): 4/4 PASS, size/file_sha identical
  to merge12 (66,125 total), enc_cpu 134.3 vs 164.7,
  dec_cpu 4.88 vs 7.64 (cross-session, contended).

| item | trial | px | base dec | fastdec dec | ratio |
|---|---|---:|---:|---:|---:|
| flat-logo-alpha-4 | id | 5,595,136 | 20.199 | 11.302 | 0.560 |
| screenshot-1 | lit | 2,462,400 | 8.403 | 5.478 | 0.652 |
| flat-logo-10 | id | 3,600,000 | 7.163 | 4.374 | 0.611 |
| flat-art-1 | lit | 1,458,000 | 8.851 | 5.080 | 0.574 |
| flat-ui-12 | id | 4,000,000 | 7.973 | 4.776 | 0.599 |
| flat-logo-3 | id | 1,166,400 | 2.246 | 1.434 | 0.639 |
| flat-art-13 | lit | 763,560 | 1.929 | 1.042 | 0.540 |
| cathedral-nave-helix | id | 129,600 | 1.998 | 0.994 | 0.498 |
| flat-logo-5 | id | 718,620 | 1.351 | 0.733 | 0.542 |

## Where the time was (counters, merge12 engine)

Copy bits dominate; each copy bit evaluates 41 models (id:
mask15+mixx8+copyctx18) or 33 (lit), id bits 23, lit bits 15.

| item | copy bits/px | mtf bits/px | lit bits/px | copy-hit | id-hit | lit | flat-eq |
|---|---:|---:|---:|---:|---:|---:|---:|
| helix | 3.39 | 3.40 | 0.21 | 71% | 28% | 1% | 17% |
| flat-logo-5 | 1.03 | 0.05 | 0.00 | 99.6% | 0.4% | 0% | 95% |
| screenshot-1 | 1.66 | 0 | 1.05 | 92% | 0 | 8% | 76% |
| flat-art-1 | 1.87 | 0 | 1.73 | 84% | 0 | 16% | 45% |

Helix ≈222 model-evals/px, screenshot ≈70, flat-logo-5 ≈43.

## Exact optimizations (all byte-identical)

1. Packed model/APM entries: one `uint32` `(p^8192)|(n<<16)`
   per entry instead of separate p/n arrays — one cache line
   per model access instead of two; calloc = p8192/n0, so
   table init is lazy zero pages.
2. Full stretch/squash tables (16K/4K) generated at state
   init by the original functions; lookup replaces interp.
3. Precomputed adaptation-shift tables `sh[n]` per
   rate/adaptprof/cprof/hash-bonus and per APM rate; compact
   active-model lists (copy/lit/noncopy) replace range +
   actmask scans; int (not long) mixer sum/weight update;
   entry prefetch ahead in the sum loop.
4. Successor-map entry pointers cached per pixel (was up to
   11 hash+lookup per pixel: get/ent/ent/put); vote/dup
   precomputed once per pixel; candidate fields gated to the
   model groups that read them; dead succage computation
   removed; lite-unused succ-slot fetches skipped.
5. Transformed-value row cache (4 rows): neighbor channel
   values read from cache instead of 6–8 `bm_vals` transforms
   per pixel.
6. Flat-equal channel shortcut: when a copy/id/pend hit
   equals all six neighbors, taps/act/grad are provably zero;
   replicate only bias/EMA/resrow + every state field the
   channel loop sets. Covers 45–95% of flat/logo/screenshot
   pixels.
7. Literal source-model predbits precomputed per channel;
   packed id-map entries (one line); calloc successor maps
   with valid bitmap; APM/weight pattern memcpy init;
   branchless OLS/bias rounding (same formula).

Sentinel trap found and emulated: the original successor map
is memset 0xFF, so an empty slot has key=~0 and
val/pos=0xFFFFFFFF — a white/white neighbor pair (key ~0)
false-hits the sentinel. That is format semantics; the
calloc+valid-bitmap version reproduces it exactly, including
the MRU put branch on a sentinel entry. A white-pair
regression is in `compat_fastdec.py`.

## Pareto options (size tradeoff, NOT shipped)

Cheaper hdr33 trials are just cfg/mask in the existing
payload (copyctx in cfg8, mixx in cfg6, mask word) — no new
format, decoder unchanged. Measured on 4 items (helix id,
screenshot lit, flat-ui-12 id, flat-logo-10 id; isolation
encode + decode, SHA-exact, `pareto.py`/`pareto.log`):

| variant | size | Δsize | enc | dec | Δdec |
|---|---:|---:|---:|---:|---:|
| full (shipped exact) | 457,385 | — | 16.7 | 16.29 | — |
| nomixx | 460,796 | +0.75% | 14.4 | 14.49 | −11.0% |
| cc1 (drop copyctx&8) | 462,091 | +1.03% | 13.0 | 12.47 | −23.5% |
| cc1-nomixx | 466,925 | +2.09% | 10.8 | 11.35 | −30.3% |
| cc0 (no copy models) | 468,623 | +2.46% | 11.1 | 10.96 | −32.7% |
| cc1-mask-nohash | 470,738 | +2.92% | 11.3 | 10.69 | −34.4% |

(mask-nohash alone: +1.70%/−19.1%, dominated by cc1.)
Per item cc1: screenshot +0.56% size/−28% dec, logo-10
+0.74%/−19%, helix +0.90%/−8%, ui-12 +2.83%/−25%. All four
still beat merge11 size per item, and tournament
min-selection vs the host incumbent keeps never-worse vs
merge11 regardless — the tradeoff is only win margin.
Gate option if Joshua wants dec-first: cc1 for mode-2/lit
class and large flat items, full for cathedral/small-margin
items; needs a full-corpus gate bench before adoption
(evidence here is 4 items). Not implemented in the host.

## Compat / robustness

- `compat_fastdec.py` **69/69 PASS** (`compat.log`; run in
  two parts under VM contention, tail checks 22/22):
  plain/merge11/merge12-off fast + merge11-archive
  byte-identical vs merge11 ref (flat-shapes/helix/photo-ish);
  hdr31 helix 55,781 + hdr32 flat-art-1 319,027 isolation
  unchanged, hostile-env SHA-exact; all 5 merge12 added
  trials forced → merge11 harness decoder hostile-exact;
  hdr33 isolation helix 57,639 / flat-art-13 34,340,
  hostile-exact, clean-reject rc=1 in merge11 decoder,
  truncations (half/20/9) + bitflip rc=1, hdr34 clean
  reject; lite edges 1×1/64×1/1×64/16×16/37×23/128×96 exact
  both trials; merge12 host archive flat-shapes 204 hdr32,
  host fast 325; synthetic byte-identity vs merge12 harness
  20/20 (white/white sentinel, alpha, random, blocks ×
  id/lit/archive cfgs) with hostile decode exact.
- ASan+UBSan harness (`bmh-fastdec-asan`,
  `-fno-sanitize-recover=all`, leak detection off,
  `asan.log`): hdr33 helix + flat-art-13 and all 5 added
  hdr32 trials encode + hostile decode SHA-exact; 60 hdr33
  mutations ×2 files + 60 hdr32 mutations, 0 sanitizer
  reports.
- Bench decode hostile-env (bench.py HOSTILE incl.
  `HP_MERGE12=0 HP_BITMIXLITE=0 HP_BITMIX_LITE=1`):
  format-driven, env cannot change hdr32/hdr33 semantics.

## Files / reproduce

`patch_fastdec.py` (regen), `bitmix.merge12.inc.c` /
`holopress6.merge12.c` / `harness.merge12.c` (pristine),
`mkprof.py` + `prof/` (hdr33 files, sha-checked vs merge12
fast.jsonl), `dectime.py`, `pareto.py`/`pareto.log`/
`pareto.json`, `compat_fastdec.py`/`compat.log`,
`asan_check.py`, `bench.py` (fastdec variant),
`fastdec.jsonl`, `bench-fastdec.log`, `archive-spot.jsonl`,
`ref-fast.jsonl`, `ref-archive.jsonl`, `dectime-r1.json`.

```sh
cd ~/workspace/holopress/work-fastdec
python3 patch_fastdec.py
gcc -O3 -march=native -o bmh-fastdec harness.c -lm
gcc -O3 -march=native -o hp6-fastdec holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 dectime.py 1 ./bmh12:base ./bmh-fastdec:fastdec
python3 pareto.py ./bmh-fastdec cathedral-nave-helix,screenshot-1,flat-ui-12,flat-logo-10
python3 compat_fastdec.py
gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o bmh-fastdec-asan harness.c -lm
timeout 7200 python3 bench.py fastdec-fast all 4 fastdec.jsonl
```

Verdict: **keep as candidate** — exact trim, fast size
5,967,301 unchanged (−1.453% vs merge11, never-worse),
hdr33 dec −41% interleaved A/B (est. fast dec ~2.3× merge11
vs 3.64×), enc also faster; Pareto gate options measured
above, none shipped. Install/site Joshua go.
