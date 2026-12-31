# HoloPress merge5 — fitpred + cathfm4 + alpha2 + scout2 salvage (work-merge5, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate only,
no mainline install, no site push. Base = merge4 candidate
(`base.c` = merge4 `holopress6.c` md5 5026d052…, `*.orig` pristine
merge4 incs). Lanes merged: work-fitpred (hdr[3]=18), work-cathfm4
(hdr[3]=19), work-alpha2 (hdr[3]=20), work-scout2 (recovered, see
salvage section). Candidate = chained asserted patch scripts
(alpha2 → fitpred → cath → profile → scout → scout2 → scout3 →
merge5 wiring), atomic writes, `./regen.sh` regenerates + builds
`hp6merge5` and `hp6merge4-ref`. Generated md5s: holopress6.c
8eab56f9…, cascade.inc.c 1d4f350c…, flat2.inc.c f8846e5f… (= merge4),
vs2.inc.c fac188fc…, photo.inc.c d62b5f0b…, fitpred.inc.c ada6c612…,
cath.inc.c af0d39b4…. Lane inputs: `lane-fitpred.inc.c` e4b1b1ed…,
`lane-fitpred-photo.inc.c` 11b266c8…, `lane-cath.inc.c` 5225f454…
(only change vs lane files: HP_MERGE4 enable retargeted to
HP_MERGE5). Ideas only, clean-room integer; no libjxl/fm4/AGPL/GPL
code. Every size is a real run, SHA-256 exact RGBA PASS incl. hidden
RGB under alpha=0, decode under hostile env. Encode CPU is per-child
user+sys rusage; wall is contended upper bound (1.5 shared CPUs).

Build: `gcc -O3 -march=native -o hp6merge5 holopress6.c -l:libzstd.so.1 -lm -lpthread` (or `./regen.sh`).

## Env (exact)

- **All lanes + scout: `HP_MERGE5=1 HP_TIER=archive|fast|edit`**
  (implies HP_MERGE4=1 unless explicitly set; scout level 2:
  fast gates + archive gates, turbo gates off).
- **Plain (no env) and `HP_MERGE4=1`-only encode byte-identical to
  merge4** (compat-verified below; by construction: new candidates
  MERGE5-gated, scout off, alpha2 coder arithmetic identity at
  floor16/num1, fitpred photo extensions never emit in Mode P,
  scout tilegate reorder conditional on gate).
- Lane alone: `HP_MERGE4=1` + `HP_FITPRED=1` / `HP_CATH=1` /
  `HP_ALPHA2=1`; explicit `=0` wins over HP_MERGE5. Isolation:
  `--only-fitpred`, `--only-cath`, `--only-casc` + `HP_ALPHA2=1`.
- Scout override: `HP_SCOUT2=0` off (sizes = merge5 lanes, CPU up),
  `=1` fast gates only, `=2` default under MERGE5, `=3` turbo
  (measured size tradeoff, never default). Per-gate
  `HP_SCOUT2_<NAME>=0|1`. `HP_PROFILE=1` CPU checkpoints (stderr).
- Edit tier: fitpred/cath/photo/jcasc excluded as in lanes; alpha2
  D-hint gate does not open in edit (cascade family off there);
  scout gates off in edit except recomp exact-dup skip.

## hdr[3] map (new)

| hdr[3] | mode | payload |
|---:|---|---|
| 18 | fitpred (fitted predictor in cascade) | 20B cfg + decision stream + rANS residuals, hdr[8]=0 |
| 19 | cath (spatial/joint cascade) | 12B cfg + tile bits + binary stream, hdr[8]=32 |
| 20 | alpha2 (cascgctx D + host retune) | 12B [8B CascCfg][gctx][floor][qmode][adapt], hdr[8]=1 guard |

Tournament order: merge4 order through cascgctx, then alpha2, jcasc,
cath, photo, fitpred; min wins. Scout gates may skip merge4 trials
(measured size-preserving on this corpus, below) and the new
fitpred trial on const-alpha items.

## Full corpus bench (results.jsonl, 66/66 PASS, never-worse vs merge4)

Merge4 baseline = published merge4 sizes (deterministic; ref binary
byte-identity spot-checked in compat). Hash-exact, hostile decode.

| tier | items | merge5 | merge4 | diff | W/T/L | enc_cpu |
|---|---:|---:|---:|---:|---|---:|
| fast | 34 | **6,106,996** | 6,170,195 | **−63,199 (−1.02%)** | 14/20/0 | 312.4 |
| archive | 32 | **4,541,667** | 4,604,162 | **−62,495 (−1.36%)** | 12/20/0 | 1017.3 |

Fast enc_cpu 312.4 vs merge4-fast 439.8 measured by scout lane on
same corpus (rusage, different runs) = **0.71× despite three new
trial families**. Archive CPU is G-sweep-dominated (scout GSWEEP
turbo-only, below); no paired merge4 archive CPU claim.

Headlines, all lane numbers reproduced exactly in the merge:
- **alpha-photo archive 155,659 hdr18** (merge4 166,287, cjxl e9
  156,445 — beats cjxl), fast 155,675. Fitpred also wins alpha-logo
  fast 538,361 (−52, new; archive alpha-logo ties merge4 hdr0).
- **Cathedral six archive 368,504** (merge4 404,200, fm4 384,803 —
  beats fm4 by 4.24%), fast 369,451. Helix archive ties VS2 63,572
  (cath trials lost, kept), fast cath wins 64,355.
- **alpha-1..4 970,857 hdr20 both tiers** (merge4 975,830, cjxl e9
  974,409 — beats cjxl total; alpha-3 still +0.99% vs cjxl).
  Alpha2 also wins flat-art-13 41,882 (−467 vs tilegate, new).
- alpha-cathedral 71,226 archive / 71,545 fast hdr19.
- Every other item ties merge4 exactly. Decode CPU fast 12.1 /
  archive 7.9 total.

Wins (fast/archive): cathedral ×6/×5, alpha-photo, alpha-cathedral,
alpha-1..4, flat-art-13, alpha-logo (fast only).

## Scout2 salvage (lane errored on restart; no RESULTS.md existed)

Recovered from work-scout2 files (patch_profile/scout/scout2/scout3,
bench_scout.py, jsonls). What the lane had actually measured:
- `full-fast.jsonl` (pre-scout3 gates): base-fast 34 items
  6,170,195 / 439.8 cpu; scout1 6,172,665 (+2,470, cathedral-curved
  jcasc gate) / 277.7 cpu (0.631×); turbo +3,046 / 258.6 (0.588×).
- `final-fast.jsonl` (scout3: VS2SAMPLE + GGATE cap64 + …): only
  **23/34 items**, all size-ties vs merge4, 90.9 cpu vs 183.2 base
  same-23. The missing 11 are the big flat/photo items — exactly
  where GGATE regresses (below). **Archive scout was never benched**
  (profile-archive 4 items only). Sample-test trail: early VS2SAMPLE
  build failed 5/8 rows (size 0), fixed by sample-test2/3 + final;
  FLAT2DPSAMPLE measured bad (screenshot +9,383) and is dormant
  env-only in code. GGATE band-sample and iter1 forms measured
  garbage/too dear in patch comments; cap64 form shipped in lane.
- Salvaged as default (level ≤2): FLAT2VARS, FLAT2DP gate, PALFLAT,
  RECOMP, CJXL varying-alpha, GCTX, FLAT2WIN, CASCSKIP (tilegate
  first + skip plain cascade), CASCGCTXGATE, JCASCGATE + JCASC1,
  PHOTOSAMPLE (f=1.90), PHOTOEST, VS2FUSED (fast), VS2SAMPLE,
  TGEXTRAJ, profile labels. Full-corpus merge5 bench above is the
  first complete measurement: size-preserving on fast34+archive32
  (0 losses; wins are the new lanes).
- **GGATE + GSWEEP demoted to turbo-only** (opt-in HP_SCOUT2=3 or
  per-gate =1; GSWEEP archive needs explicit HP_SCOUT2_GSWEEP=1):
  scout G pre-runs perturb shared encoder state. Measured here:
  GGATE cap64 pre-run regressed flat-ui-12 fast 112,524 → 137,775
  (+25,251; G itself degraded 112,515 → 145,508, dirty color-cache
  class); GSWEEP leaked g_mtf_size=128 into sweep restore and
  regressed flat-shapes archive +1B (mtf leak fixed in patch_scout2
  save/restore, verified 324, but archive GSWEEP remains
  corpus-unmeasured so it stays opt-in). Re-benched the 12 fast
  items where GGATE had fired on the final binary: all restored.
- Turbo gates (level 3, measured tradeoffs): VS2O2, CASCGCTX1,
  VSCFG1, PHOTOPREP, GGATE, plus dormant FLAT2DPSAMPLE env-only.

## Scout gates for new trials (CPU)

- Fitpred: B/px gate (lane) + **const-alpha skip** (lane measured
  const-alpha never wins 3/3; win class varying-alpha palette-ish
  RGB). Fired on 5 fast / 10 archive items; alpha-photo/alpha-logo
  trials kept. `HP_FP_NOGATE` overrides. Archive fitpred trial is
  the single most expensive new trial (alpha-photo archive total
  78.4 cpu incl. everything).
- Cath: lane gate kept (J-host hint + cascade/tilegate length
  within 8% of cur; under CASCSKIP the gate length is tilegate's —
  cathedral/alpha-cathedral still open and win). 3 archive / 2 fast
  trials when open.
- Alpha2: D-hint gate only (same as cascgctx), 2 trials; cascgctx
  trials kept (dropping them is unmeasured on non-alpha D-hint
  items; flat-art-13 alpha2 win shows the class is wider than
  alpha frames).

## Conflicts resolved

1. **Enable keys**: lanes keyed fitpred/cath on HP_MERGE4 — would
   break merge4 byte-identity. Retargeted to HP_MERGE5; alpha2
   gained MERGE5 enable with explicit-off wins.
2. **photo.inc.c**: fitpred version is the base (ctx5–12, feat2
   bits, res_prev2); scout profile/PHOTOEST/PHOTOPREP anchors
   applied on top unchanged. Mode P hdr17 bytes unchanged.
3. **cascade.inc.c**: alpha2 version is the base; scout profile/
   TGEXTRAJ/CASCGCTX1 anchors unchanged. Cath/fitpred decision
   streams run at prob floor 16 (alpha2 restores after its trials;
   cath/fitpred after alpha2 in tournament order).
4. **JCASC1 anchor collision**: cath added a second
   `int ntr=g_tier==0?3:2;` — scout anchor widened with
   HP_JCASC_TRIALS context.
5. **Tilegate reorder**: scout moved tilegate before plain cascade
   unconditionally (tie-break byte change when scout off). Made
   conditional: scout-on = tilegate-first + skip plain; scout-off =
   merge4 order exactly.
6. **GSWEEP mtf leak** + **GGATE state perturbation**: above.
7. **Gate interactions**: cath gate length = tilegate length under
   CASCSKIP; jcasc JCASC1 (1 trial) superseded by cath on
   cathedral, alpha-cathedral cath wins anyway; fitpred gate sees
   cur_best after cath/photo (stricter, can only skip a win vs
   merge4, never regress). CASCGCTXGATE does not gate alpha2
   (alpha2 must not be skipped together with cascgctx).

## Compat / robustness

compat.py **38/38 PASS**: plain and HP_MERGE4-only byte-identical to
merge4 ref on mirror/alpha-photo/flat-shapes/photo-ish/alpha-1
(fast, file bytes equal); merge5 archive mirror hdr19 54,807 /
alpha-photo hdr18 155,659 / fast alpha-1 hdr20 228,675 hostile-decode
exact + deterministic; hdr18/19/20 files in merge4 decoder rc0/1 no
crash (ship decoder with encoder, same class as hdr11–17);
truncation half/20B + mid bit-flip rc1 no crash; merge4 files decode
exact in merge5 (hdr13/14/15/17); isolation --only-fitpred 155,659
hdr18, --only-cath 54,807 hdr19/8=32, --only-casc alpha2 228,675
hdr20/8=1; HP_CATH=0 / HP_FITPRED=0 win over HP_MERGE5. ASan/UBSan
(-fno-sanitize-recover=all, detect_leaks=0) encode+decode exact
4/4: only-cath mirror, only-casc alpha2 alpha-1, merge5-fast
flat-shapes, only-fitpred alpha-photo (fast cfg 155,675). Regen
byte-identical (md5 check).

## Caveats / next

- Candidate only; install/site still Joshua's go.
- Archive encode CPU is the price (G sweep + fitpred scout sims);
  fixing GGATE/GSWEEP state isolation (snapshot/restore color
  cache + globals, or forked scout) is the next CPU lever, then
  re-measure flat-ui/archive before re-enabling by default.
- Scout gates are corpus-measured, not proven: skip-gates can in
  principle lose a win on unseen content (never-worse vs merge4 is
  measured on this corpus, not by construction, wherever scout
  skips a merge4 trial). HP_SCOUT2=0 restores by-construction
  never-worse at full CPU.
- Edit tier: subset 4 items merge5-edit = merge4-edit 619,034 exactly (8/8 PASS,
edit.jsonl); full edit corpus unmeasured.
- Next size levers (lane notes): fitpred decision model vs constant
  bias + B-channel contexts; cath esc-context enrichment + spatial
  layer on alpha/photo; alpha-3 cross-channel predictor / alpha ctx.

## Reproduce

```sh
cd ~/workspace/holopress/work-merge5
./regen.sh
python3 bench.py "merge5-fast" all 3 results.jsonl
python3 bench.py "merge5-archive" archive 3 results.jsonl
python3 analyze.py
python3 compat.py
```
Data: `results.jsonl` (66 rows), `smoke.jsonl`, `ablation.jsonl`.
Corpus: `../work-cjxl2/corpus/*.rgba` + `../work-flat2/corpus.py`
(34 fast / 32 archive).
