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

## Round 2 (2027-01-01, on top of round 1 below)

`patch_fastdec2.py` regenerates `bitmix.inc.c` (md5 807e8bf7…)
from round-1 `bitmix.fastdec1.inc.c` (6981cb36…); `./regen.sh`
runs both patches in order, md5-stable. Again every change is
output-identical for every config: fast size stays
**5,967,301 (−1.453% vs merge11, never-worse per item)**,
file_sha identical to merge12 and round 1 on 34/34, no format
change. (Round 1 already merged into merge13; round 2 is a
further exact trim for the next merge, same patch shape.)

- **Prof-6 hdr33 decode interleaved A/B (2 reps median,
  per-child rusage, SHA-exact, `dectime-r2.json`): merge12
  26.21 → round1 16.93 → round2 14.34 CPU-s; round2/merge12
  ratio 0.547 (−45.3%), round2/round1 0.847 (−15.3%)**, per
  item vs merge12 0.48–0.63. VM contended by parallel lanes;
  interleaved ratio is the claim.
- **Full fast corpus bench (34/34 SHA-exact hostile decode,
  `fastdec2.jsonl`): size 5,967,301, enc_cpu 624.65,
  dec_cpu 41.48** (round1 lane 643.6/48.89, merge12 lane
  659.6/62.34, cross-session). Estimated fast dec vs merge11
  at prof ratio: hdr33 55.42×0.547≈30.3 + non-hdr33 ~6.9 ≈
  37.2 vs 17.1 = **~2.2×** (was 3.64× merge12, ~2.3× round1).
  Still a real fast-tier price; 5–10% better on all fronts
  NOT achieved.
- Archive spot (flat-shapes/flat-logo-5/flat-logo-7/helix,
  merge12 archive): 4/4 PASS, size/file_sha identical
  (66,125), enc_cpu 121.85, dec_cpu 3.01 (`archive-spot2.jsonl`;
  round1 spot 134.3/4.88 cross-session).

| item | trial | merge12 dec | round1 | round2 | r2/m12 |
|---|---|---:|---:|---:|---:|
| cathedral-nave-helix | id | 1.679 | 0.978 | 0.811 | 0.483 |
| screenshot-1 | lit | 8.314 | 4.805 | 4.175 | 0.502 |
| flat-logo-5 | id | 0.948 | 0.678 | 0.598 | 0.631 |
| flat-art-13 | lit | 1.516 | 1.045 | 0.858 | 0.566 |
| flat-ui-12 | id | 7.199 | 4.991 | 4.248 | 0.590 |
| flat-art-1 | lit | 6.553 | 4.433 | 3.648 | 0.557 |

Stage A/B (4 items, 2 reps, median-sum vs round1 7.584):
stage1 mixer core 6.728, +stage2 smap32 6.484, +stage3 walk
arrays 6.839 (noise, contended), +stage4 arena 6.378
(ratio 0.841); stage5 hash-sharing in prof-6 above.

Round-2 exact optimizations (all byte-identical):
1. Mixer core: BmAct entries (tab ptr/mask/shift-table/model)
   replace tab_e/tabmask/sh_of indirection; entry pointers
   prefetch-all then values cached from sum loop into update
   loop (no reload/re-address); tab update specialized by bit
   (sign of diff known, p∈[2,16382]); APM updates from loaded
   entries; weight update skipped when logit==0 (identity,
   W already clamped).
2. Successor entries 48B→32B: val[4..7] moved to parallel
   smapx allocated only cfg10&32 (depth-8 MRU semantics
   preserved); slot passed from hash (no ptr-diff); put
   reuses hit status from pixel start; MRU fast path when
   val already slot 0.
3. Walk arrays removed: prev-row segment + horizontal-run
   derived from a monotonic equal-run pointer over prev-row
   pixels (seglen=pe−ps, segoff=x−ps, segrem=pe−x−1,
   hrun_prev[x]=x−ps; exact incl. segrem=−1 bucket edge);
   hitrow uint8, vrun uint8 capped at bucket cap 64; dead
   spreadbk/grad729 skips on copy/mtf/id hits.
4. Table arena: tabs+smaps+valid+smapx+idmap+indres+col in
   one mmap with MADV_HUGEPAGE on Linux (TLB reach over
   ~40MB random-access tables), calloc fallback per object;
   allocation strategy only, no semantics. Encode benefits
   too (enc_cpu above).
5. Hash sharing: hash32(cur) once per pixel serves
   end-of-pixel id lookup + next pixel succ-W entry +
   hbase[1]; hash32(cN) serves succ-N entry + hbase[2] +
   id cid lookup; id-lookup skip on hits while palette not
   full (cur is a prior pixel value, already inserted).

Compat/robustness round 2: `compat_fastdec.py` **69/69 PASS**
(`compat-r2.log`, same suite as round 1: byte-identity vs
merge11 ref, hdr31/32/33 isolation, hostile-env SHA-exact,
clean rejects, truncations/bitflip, lite edges, synthetic
byte-identity incl. white/white sentinel); ASan+UBSan
(`asan-r2.log`): hdr33 helix/flat-art-13 + all 5 merge12
hdr32 trials encode + hostile decode SHA-exact, 60+60 hdr33
+ 60 hdr32 mutations, 0 sanitizer reports. Bench decode
hostile-env as round 1. Pareto cheaper-hdr33 gate options
from round 1 unchanged, still NOT shipped.

Files round 2: `patch_fastdec2.py` (BM_STAGE_MAX caps stages
for A/B), `bitmix.fastdec1.inc.c`, `dectime-r2.json`,
`fastdec2.jsonl`, `bench-fastdec2.log`, `archive-spot2.jsonl`,
`compat-r2.log`, `asan-r2.log`, `bmh-fastdec1`/`hp6-fastdec1`
(round-1 builds for A/B).

```sh
cd ~/workspace/holopress/work-fastdec
./regen.sh
python3 dectime.py 2 ./bmh12:merge12 ./bmh-fastdec1:fd1 ./bmh-fastdec:fd2 -- cathedral-nave-helix screenshot-1 flat-logo-5 flat-art-13 flat-ui-12 flat-art-1
python3 compat_fastdec.py
gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o bmh-fastdec-asan harness.c -lm
python3 asan_fastdec.py
rm -f fastdec2.jsonl; timeout 7200 python3 bench.py fastdec-fast all 4 fastdec2.jsonl
```

Verdict round 2: **keep as candidate** — exact trim, fast
size 5,967,301 unchanged (−1.453% vs merge11, never-worse),
hdr33 dec 0.547× merge12 / 0.847× round1 interleaved (est.
fast dec ~2.2× merge11 vs 3.64×), enc also faster.
Install/site Joshua go. Round-1 detail below.

## Headline (round 1)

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
