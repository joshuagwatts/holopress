# HoloPress cathedral vs fm4 gap (work-cathfm4, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Codec only; no mainline,
site, or GitHub changes. Base = merge4 candidate copied from
`work-merge4/` (source + `hp6merge4` as `hp6merge4-ref`). Candidate
adds `cath.inc.c` + tournament/isolation/decode wiring in
`holopress6.c`. Clean-room integer ideas only; fm4 was NOT routed
to and no fm4/libjxl/AGPL/GPL code was used — the native mode below
beats the fm4 cathedral bar on its own.

**Verdict: KEEP hdr[3]=19 spatial/joint cascade as gated tournament
candidate.** Cathedral six archive **368,504** vs merge4 404,200
(**−8.83%**) and fm4 384,803 (**−4.24%**, gap closed and passed).
Fast six **369,451** vs merge4-fast 405,675 (−8.93%). Hash-exact
SHA-256 RGBA, hostile-env decode: **36/36 bench rows PASS**
(archive cath+merge4 paired 24/24, fast cath 12/12 vs merge4-fast
published sizes), compat 17/17 after hdr[8] fix below, ASan/UBSan
spot encode+decode+truncation clean. Wall times in
`results.jsonl` are heavily contended upper bounds; sizes are
deterministic (merge4 rerun reproduced its published sizes exactly).

Build: `gcc -O3 -march=native -o hp6cath holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `HP_MERGE4=1 HP_TIER=archive|fast` (cath candidate appended
after jcasc, before photo; edit tier untouched). `HP_CATH=0`
disables (byte-identical merge4, verified). `--only-cath`
isolation, `HP_CATH_CFG=12 ints` override.

## Diagnosis

Cathedral six are 480×270, const alpha, only ~1,100–1,500 unique
colors. R-G/B-G given exact G hit ~99.5% in MTF value sets
(avg index ~0.3) — nearly free. The cost is G, whose cascade key
is exact alpha: at alpha=255 const that is one global MTF set.
Spatial keys are far stronger (measured on the six): joint
pixel|(W,N) hit 49–60% avg-index ~0.2, pixel|N hit 73–80%,
G|(W_G,N_G) hit 61–74% avg-index <0.8. No symmetry/periodicity
beyond neighbors (mirror/flip/offset match ≈ neighbor rates).

## What was built (hdr[3]=19, hdr[8]=32)

J-core host (subtract-green, pixel-major, per-16×16-tile predictors
incl. 4 extra modes, grad729 × max_error × prev-residual contexts,
exact-G channel cascade key4, casc_adapt=3, warm=1) plus cheaper-of
**joint pixel value-set layers** keyed by neighbor pixels —
layers (W,N), N, W, NE, NW, (N,NE), (W,NW), NN, hashed buckets
(16k/32k), MTF RGBA sets (setmax 32), decoder-derived (zero
transmitted set), updated after every pixel on every path. A joint
hit skips all four channels (cascade/spatial sets, errmaps, and
host probs still warm-updated). Esc/tree probs are keyed by coarse
neighbor-equality contexts, not the exact bucket (per-bucket esc
measured much worse: adaptation dilution). Encoder picks min
estimated Q8 cost among joint-hit vs escape+channels, accounting
sequential esc-bit taxes exactly, with a −64 Q8 joint-hit bias
(encoder-only; option value of keeping sets/probs warm).
Payload: 12B cfg `[joint_mask,joint_setmax,spatial_mask,
spatial_setmax,casc_adapt,warm,host_adapt,prevmode,flags,key,
joint_adapt,flags2]` + tile-mode bits + one binary stream.
Per-channel spatial sets (keyed (W_ch,N_ch)) are implemented behind
`spatial_mask` but default off (see kills).

Tournament trials (gate: J-host scout hint AND cascade trial within
8% of current best, `HP_CATH_GATE`/`HP_CATH_NOGATE` override;
never-worse by min-selection): archive 3 cfgs — joint N+W+NE,
WN+N+W+(W,NW), WN+N+W+NN (all sp0, key4, casc_adapt3,
joint_adapt4); fast first 2. Plain (no env) and `HP_CATH=0`
byte-identical to merge4 (verified mirror/alpha-photo/photo-ish
plain, mirror fast tournament).

## Bench (hash-exact PASS, hostile decode)

Cathedral six + controls, archive (paired rerun, 24/24 PASS):

| item | merge4-archive | cath-archive | hdr |
|---|---:|---:|---:|
| cathedral-deco-mandala | 77,888 | **68,438** | 19 |
| cathedral-nave-coffer | 72,213 | **61,156** | 19 |
| cathedral-nave-crypt | 65,849 | **60,516** | 19 |
| cathedral-nave-curved | 61,841 | **60,015** | 19 |
| cathedral-nave-helix | 63,572 | 63,572 | 11 VS2 (cath trials lost, kept) |
| cathedral-nave-mirror | 62,837 | **54,807** | 19 |
| **six total** | **404,200** | **368,504** | fm4 384,803 |
| alpha-cathedral | 81,957 | **71,226** | 19 |
| alpha-photo | 166,287 | 166,287 | 17 tie |
| alpha-1 | 229,849 | 229,849 | 15 tie |
| photo-ish | 116,727 | 116,727 | 17 tie |
| footage-1-crop512 | 262,933 | 262,933 | 17 tie |
| flat-art-13 | 42,349 | 42,349 | 16 tie |
| 12-item total | 1,304,302 | **1,257,875** | −3.56%, 6W/6T/0L |

Fast (12/12 PASS; merge4-fast = published merge4 sizes):
six **369,451** (68,513 / 61,245 / 60,516 / 60,015 / **64,355
hdr19 helix** / 54,807) vs merge4-fast 405,675; alpha-cathedral
**71,545** vs 81,957; controls tie (alpha-photo 166,746, alpha-1
229,849, photo-ish 117,916, footage-1 263,063, flat-art-13
42,349). 6W/6T/0L both tiers, never worse than merge4 measured.

Isolation sweep trail (six total, hash-verified each): first
default (WN+N, spatial-G) 374,856 → joint WN+N+W/no-spatial/key4
373,102 → +bias−64 372,454 → +tile-bonus16 372,133 → joint_adapt4
371,370 → best single cfg N+W+NE/sp0/jadapt4 **370,494**;
tournament trial diversity reaches 368,504 (helix VS2 kept).

## Keep / kill

- **KEEP** joint pixel layers (N/W/NE core; (W,NW)/NN trial
  diversity), coarse-context esc/tree probs, joint_adapt=4 vs
  casc_adapt=3 split, key4 (R-G/B-G cascade only), extra tile
  modes, bias−64/tile-bonus16 encoder defaults.
- **KILL as default** per-channel spatial layer: sp0 371,009 vs
  spG-pair 371,370 vs spAll 373,329 (joint layer preempts it;
  code retained behind cfg for alpha/photo-class retest).
- **KILL** per-bucket esc probs (joint 389,948 / spatial 407,077
  isolation), transpose (382,807) and move-ahead-4 (378,472) set
  updates vs MTF, WN-only joint (403,140), key0/no-cascade
  (545,298), tile-score cap, warm3/low-floor (389,028),
  casc_adapt2 (387,600).
- Side findings (not shipped, jcasc isolation six): casc_adapt=3
  at warm1 = 405,812 vs adapt4 408,002 (coffer 70,975 beats VS2
  archive); tile-bonus0 = 406,774. Integrator may add an adapt3
  jcasc trial; cath supersedes it on cathedral.

## Compat / robustness

- Merge4 files decode in cath binary; hdr19 hostile-env decode
  exact; deterministic; bad cfg isolation rejects rc2.
- hdr19 in merge4-ref: initially segfaulted via mode-A fallthrough
  at hdr[8]=0; candidate now emits **hdr[8]=32** (tilegate
  precedent) so merge4 decoder rejects cleanly rc1
  ("bad hdr[3]=19 for mode D"). Bench rows were the hdr[8]=0
  build — sizes/pass unchanged, only that header byte differs.
  Ship decoder with encoder, same class as hdr14–17.
- Corrupt hdr19 (trunc half/20B, mid bit-flip, bad
  joint_mask/setmax/key/flags2): rc1, no crash. ASan/UBSan
  (`-fno-sanitize-recover=all`, detect_leaks=0) only-cath
  encode+decode exact, truncation rc1.

## Caveats / next

- Full 34-item corpus not run; gate opens only on J-hint items
  with cascade within 8% (photo-phone-1 untested — cath trial is
  O(n) with small constants vs tournament, but scout-gate CPU
  tuning is integrator work). Edit tier untouched.
- Next levers: esc/tree context enrichment (gradient bucket),
  weighted-predictor tile mode, spatial layer retest on
  alpha/photo class, joint layer for alpha frames (alpha-1
  isolation 250,873 vs 229,849 — D-host/gctx still wins there).

## Reproduce

```sh
cd ~/workspace/holopress/work-cathfm4
gcc -O3 -march=native -o hp6cath holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 bench.py "cath-archive|merge4-archive" cathedral-deco-mandala,cathedral-nave-coffer,cathedral-nave-crypt,cathedral-nave-curved,cathedral-nave-helix,cathedral-nave-mirror,alpha-cathedral,alpha-photo,alpha-1,photo-ish,footage-1-crop512,flat-art-13 4 results.jsonl
python3 bench.py "cath-fast" cathedral-deco-mandala,cathedral-nave-coffer,cathedral-nave-crypt,cathedral-nave-curved,cathedral-nave-helix,cathedral-nave-mirror,alpha-cathedral,alpha-photo,alpha-1,photo-ish,footage-1-crop512,flat-art-13 4 results.jsonl
python3 compat.py
# isolation: HP_CATH_CFG=14,32,0,16,3,1,4,1,1,4,4,0 ./hp6cath e 480 270 --only-cath
```
Data: `results.jsonl` (36 rows). Corpus: `../work-cjxl2/corpus/*.rgba`
+ `../work-flat2/corpus.py` (flat-art-13).
