# HoloPress work-photoalpha — held-out photo/alpha gap lane

Creator: Joshua Garrett Watts / Holowatts. Clean-room only; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: no REPORT.md edit,
no push, no install, no site change.

Base: merge15 (`work-merge15/`). Dev split only
(`work-heldout/corpus/photo-dev-*`, `alpha-dev-*`); test split never
used for tuning or selection. All counted sizes are real runs,
hash-exact RGBA round-trip; candidate decode under hostile env
(`HP_MERGE15=0 HP_PHOTOALPHA=0 HP_TIER=edit`).

## Verdict

Keep, as appended min-selected tournament trials (`HP_PHOTOALPHA=1`
implies merge15; never-worse by construction vs the merge15
incumbent, exact-abort where the host supports a limit):

1. **Archive bitmix cfg-stack (photo)**: T4 flathost cfg
   `{1,11,253,0,9,64,36,255,104,255}` + cfg12 ∈ {59, 27, 11}
   (hdr36/36/35), const-alpha only. Tempgen trials cover T8/T7/T6
   only; T4 is the photo archive winner cfg and was never stacked.
2. **Archive bitmix cfg perturbations (alpha)**: T9 winner cfg
   `{2,11,253,0,9,64,36,255,104,255}` with mtf2 (cfg0=10), mtf1
   (cfg0=6), cfg9=40 (hdr32), varying-alpha only.
3. **Fitpred const-alpha trial** when incumbent > 1 B/px. The merge5
   scout gate skips fitpred on const-alpha; at high bpp it wins
   photo-dev outright.
4. **Alpha-route hdr39 (fast tier only)**: alpha values whose RGB is
   unique (flat translucent shapes) are signaled in a map, routed
   RGB zeroed, inner bitmixlite/lit-cfg, RGB restored from map at
   decode. Archive route killed (loses, below).
5. **Fast mixg adapt trials**: ext130 adapt1 var0 (xf01) + adapt1
   alt-xf var1, const-alpha, >0.5 B/px, ≤4 MP.

Measured tournament (dev subsets, hash PASS everywhere):

Archive subset (photo-dev-000/024/048, alpha-dev-000/002/004):

| id | merge15-archive | candidate | hdr | delta | best rival |
|---|---|---|---|---|---|
| photo-dev-000 | 53,532 | 53,122 | 36 | −410 | 51,142 cjxl |
| photo-dev-024 | 27,818 | 27,579 | 35 | −239 | 28,323 cjxl |
| photo-dev-048 | 42,700 | 42,433 | 36 | −267 | 40,242 cjxl |
| alpha-dev-000 | 31,042 | 30,960 | 32 | −82 | 30,088 webp |
| alpha-dev-002 | 32,887 | 32,783 | 32 | −104 | 32,228 fm4 |
| alpha-dev-004 | 24,882 | 24,863 | 32 | −19 | 24,088 webp |

- Photo archive: total 124,050 → 123,134 (−916), geomean vs best
  rival 1.0294 → **1.0217** on this subset.
- Alpha archive: total 88,811 → 88,606 (−205), geomean vs best
  rival 1.0284 → **1.0261** on this subset.
- 6/6 wins, 6/6 hash PASS. Gap shrinks, does not close: cjxl/WebP
  still lead most items.

Fast subset (photo 000/024/048/072/012/060, alpha 000/002/004):
total 521,119 → 510,975 (−10,144), geomean ratio 0.9852, 8W/1T/0L,
9/9 PASS. Wins: fitpred hdr18 on 072 (−1,191), 012 (−5,038),
060 (−1,184); mix adapt hdr28 on 048 (−2,326), 000 (−182);
route hdr39 on alpha 000 (−128), 002 (−88), 004 (−7).

## Dev context

Rival bench, predeclared steps (photo every 6th = 20, alpha every
2nd = 15), all hash PASS (`rivals-dev.jsonl`):

- Photo-dev: cjxl-e9 1,203,470 (15/20 wins), fm4 1,240,294,
  WebP 1,360,112; best-per-item 1,190,573.
- Alpha-dev: WebP 593,048 (13/15), fm4 598,881, cjxl 667,665;
  best-per-item 590,600.
- merge15-fast same subsets: photo geo 1.059 vs best rival,
  alpha geo 1.0578 (`m15-fast-dev.jsonl`, 35/35 PASS).

Alpha-dev structure: ≤8 alpha values/image, ~20.5% alpha=0 with
nonzero hidden RGB, and for alpha>0 each alpha value maps to exactly
one RGB (flat translucent shapes over noise-like background). That
motivated the route; it only pays against the fast bitmixlite
incumbent, not archive bitmix.

## Isolation evidence (kill/keep)

- Alpha route inner bitmixlite-lit + azero: 6 alpha-dev total
  245,055 vs bitmixlite 246,535, geo 0.9957, 6/6 wins
  (`iso-alpha2.jsonl`). agray/aidx smaller; azero with plain
  bitmixlite loses (+245) — killed as sole combo.
- Route with archive bitmix inner (T4/T9 azero): loses archive
  incumbent on alpha 000/002/004 (e.g. 31,411 vs 31,042) — archive
  route killed, default hosts archive=0, fast=96.
- Photo mixg: adapt1+var0 / adapt1 alt-xf min beats ext130 min on
  photo-dev-000/024/048/072 (by 64–187) but loses archive bitmix
  badly (30,372 vs 27,818 on 024) — fast-tier only. Killed:
  ext131/ext3/ext6, weighted flags100, var2–6, lr14/lr17, adapt2,
  cache11, Mode P prep variants (feat2=15/31, regimes16, ctx42;
  irls2 best of Mode P but still far above incumbent), cath.
- Bitmix screens (`iso-bm*.jsonl`): all 19 archive trial cfgs on
  alpha-000/002 + photo-048 identified T9 (alpha) / T4 (photo)
  winners. T4+cfg12 stack wins photo 000/024/048; T9 mtf2 wins
  alpha 000/002/004 (−82/−104/−19), cfg9=40 wins 3/3 small.
  Killed: rate1/rate2, wshift+1, cfg11=1/28 as photo default
  (small, superseded by cfg12 stack), cfg12 stack on alpha
  (loses), T9 on photo (catastrophic, xf2), route-azero archive.
- Fitpred high-bpp photo (`iso-photo4.jsonl`): fitpred vs bm-stack
  complementary — fitpred wins 012 (107,045), 060 (93,398),
  072 (88,607); stack wins 006/054/084/108. Candidate min beats
  merge15-fast 7/7 and best rival 4/7 in isolation. Note tournament
  fitpred sizes run ~900–1,000 above isolation (fp state differs
  in-tournament); tournament numbers above are the counted ones.

## Candidate design

`patch_photoalpha.py` (asserted, atomic) applied to pristine
merge15 copies by `regen.sh`. Trials append after the merge15
bitmix block, before final selection; min-selection vs incumbent
is the never-worse argument. Env: `HP_PHOTOALPHA=1` (implies
merge15), `HP_PA_BM` mask (default 63), `HP_PA_FP` (1),
`HP_PA_PHOTO` mask (default 5120 = bits10+12), `HP_PA_HOSTS`
(archive 0 / fast 96), `HP_PA_TMODE` (0), `HP_PA_COV` permille
(300), `HP_PA_FORCE`, `HP_PA_PHOTO_ARCH` (0).

hdr39 route payload: K, tmode, inner hdr, reserved 0, K×(A,R,G,B),
inner payload. Decoder validates K 1..32, tmode ≤2, reserved 0,
no duplicate alpha, inner hdr ∈ {17,18,20,21,30..36}. Exactness:
routed alpha had unique RGB; inner codec preserves alpha and
transformed RGB; decoder overwrites RGB from map. Hidden RGB under
alpha=0 preserved unless alpha=0 itself routed (then in map).
hdr39 may collide with parallel lanes (alphatile/pal4096/colorres/
rdls/copymix used hdr37/38 territory) — renumber at merge time.

Build (`regen6.log`, rc=0): holopress6.c md5
97b8ea7da18b65deea3db29ee81e6653, bitmix.inc.c unchanged from
merge15 (5175609facbd80accee222d6e4498905), hp6photoalpha
822ecfcb9504add16488106e5b35387d, bmh
3993d02a5cdef7daaa775ae254e6d211.

## Compat / exactness

- Tournament rows: archive 6/6 + fast 9/9 hash PASS, candidate
  decode hostile-env in `bench_dev.py`.
- Synthetic compat (`compat.log`, 128x128 seed-7 alpha-route +
  photo, fast+archive): candidate-off byte-identical to merge15
  ref in all 4; candidate hostile-env decode exact in all 4;
  synthetic alpha fast wins via hdr39 route (13,206 vs 14,008);
  merge15 ref clean-rejects hdr39 (rc1, no output); truncations
  rc1/no output except last-byte cut (inner codec tolerates, no
  crash); bad K=200 rc1. ASan/UBSan not run.

## CPU caveat

VM heavily contended all session (parallel lanes, load 10–28 on
~1.5 effective cores). Wall times are upper bounds; parallel
`enc_cpu` rusage aggregates other children and is inflated — no
CPU claims from those fields. Added work: archive +3 bitmix trials
(exact-abort vs incumbent) on gated items + fitpred when >1 B/px;
fast +2 mix trials / route inner hosts / fitpred when gated.
Sequential CPU rerun needed before any CPU verdict.

## Reproduce

```
cd ~/workspace/holopress/work-photoalpha
./regen.sh
IDS=photo-dev-000,photo-dev-024,photo-dev-048,alpha-dev-000,alpha-dev-002,alpha-dev-004 \
  OUT=cand-archive-sub.jsonl python3 bench_dev.py cand-archive 3
IDS=photo-dev-000,photo-dev-024,photo-dev-048,photo-dev-072,photo-dev-012,photo-dev-060,alpha-dev-000,alpha-dev-002,alpha-dev-004 \
  OUT=cand-fast-sub.jsonl python3 bench_dev.py cand-fast 3
```

Evidence: `rivals-dev.jsonl`, `m15-fast-dev.jsonl`,
`m15-archive-sub.jsonl`, `cand-archive-sub.jsonl`,
`cand-fast-sub.jsonl`, `iso-*.jsonl` (alpha1/2, photo1–4,
bm1–4, bmA), `bench_dev.py`, `iso.py`, `patch_photoalpha.py`,
`regen.sh`, `regen6.log`, `compat.log`.
