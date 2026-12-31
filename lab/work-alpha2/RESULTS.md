# HoloPress alpha2 — host-coder retune closes cjxl gap (work-alpha2, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = merge4 candidate
(`work-merge4/holopress6.c` md5 5026d052…, copied to `base.c`;
`cascade.inc.c.orig` md5 0e497900…). Candidate = base +
`patch_alpha2.py` (asserts every hunk, atomic writes, byte-identical
regeneration verified; generated `holopress6.c` md5 fa1c380b…,
`cascade.inc.c` md5 7370aa9f…). Work only in `work-alpha2/`; no
mainline install, no site/REPORT edit, no push. Ideas only, clean-room
integer; no libjxl/fm4/AGPL/GPL code. Every size is a real run,
SHA-256 exact RGBA PASS incl. hidden RGB under alpha=0, decode under
hostile env (header carries params): 30/30 tournament rows + 8/8
isolation rows + 23/23 compat checks + ~150 sweep rows. Times are wall
under heavy multi-lane contention — not comparable; sizes
deterministic, trial counts are the CPU claim.
Build: `gcc -O3 -march=native -o hp6alpha2 holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `HP_MERGE4=1 HP_ALPHA2=1 HP_TIER=fast|archive` appends alpha2
trials to the merge4 tournament. Without `HP_ALPHA2`, encode is
merge4 byte-identical (verified below). Isolation:
`HP_ALPHA2=1 HP_CASC_CFG=0,3,64,2,0,1,3,4,62 ./hp6alpha2 e W H --only-casc`.

## Headline: alpha-1..4 beat cjxl e9

| item | merge4 | **alpha2** | cjxl e9 | vs cjxl | fm4 |
|---|---:|---:|---:|---:|---:|
| alpha-1 | 229,849 | **228,675** hdr20 | 230,995 | −2,320 (−1.00%) | 225,852 |
| alpha-2 | 213,642 | **211,954** hdr20 | 215,648 | −3,694 (−1.71%) | 212,337 |
| alpha-3 | 293,252 | **292,222** hdr20 | 289,370 | +2,852 (+0.99%) | 286,915 |
| alpha-4 | 239,087 | **238,006** hdr20 | 238,396 | −390 (−0.16%) | 230,344 |
| **alpha-1..4** | **975,830** | **970,857** | **974,409** | **−3,552 (−0.36%)** | 955,448 |

Gap was +1,421 (+0.15%) at merge4; now −3,552. Vs merge4: −4,973
(−0.51%), every frame wins (−1,174/−1,688/−1,030/−1,081). Fast and
archive tiers identical alpha sizes (both measured). Alpha-3 is the
remaining drag (+2,852 vs cjxl; 7.0% mid-alpha vs 2–3% on the other
frames, 118k unique RGBA vs 56–66k); alpha-2 now beats fm4 too.
fm4 total still ahead (+1.61% behind it).

Controls (never-worse, all PASS): alpha-photo fast 166,746 = merge4
(hdr17), archive 166,287 =; alpha-cathedral 81,957 = (hdr14);
cathedral-nave-mirror 62,837 = both tiers; flat-shapes 325 =;
photo-ish 117,916 =. Alpha2 trials fire only on D-hint items (the
four alpha frames here) — same scout gate as cascgctx; controls
never trial. CPU: +2 D-host trial encodes where the gate opens,
0 elsewhere (`HP_ALPHA2_TRIALS=1` halves it: g62-only total 970,970,
+113 B). Integrator option after full-corpus bench: drop the two
cascgctx trials when alpha2 is on (alpha2 beat cascgctx on every
alpha frame by >1k; unmeasured on other D-hint items, so not done
here — keeping both is what makes never-worse vs merge4 exact).

## What was built (hdr[3]=20)

Bit accounting on alpha-3 (merge4 cfg, Q8 estimate): residual escapes
dominate — G 105.5kB, R-G 67.3k, alpha 57.1k, B-G 52.6k; esc+tree
only ~7k. Cascade hits ≈ the alpha=0 region (83% of samples);
visible-region residual coding is the whole game, and its host coder
had three merge3-era settings never retuned against the gctx ctx:

1. **Host prob floor 16 → 4.** Same membership-tax mechanism the
   cascade esc/tree low floor fixed (work-cascade), one level down:
   host residual/mode probs clamp at 16/4096, so deterministic
   stretches (alpha channel residual-codes all 2.07M samples, mostly
   m=0) pay ≥0.0056 bit/sample/bit. Floor 4 alone (g62/g53 best):
   975,830 → 973,452. Floors 1/2/3/5/6/8 all win, 4 ≈ optimal
   (973,512 g62-only; 3: 973,513, 5: 973,528, 1: 973,9xx class).
2. **Gradient quantizer q6 → q3** (thresholds {0,1,4,10} →
   {0,2,6,18}): with floor4, 973,452 → 973,082 best-of-pair.
   q0/q2/q5/q7 all lose; ctxmask drops (mode/alpha-pattern factors)
   lose big (525k–542k on alpha-3+1 vs 522k base) — dilution was
   not the problem, quantizer shape was.
3. **Fractional host adapt 5/64** (vs shift4 = 4/64) + tile-mode
   score0/bonus32 (encoder-only): → 970,857 final. Adapt grid is
   sharp: 4/64 = 972,747, 5/64 = 971,402, 6/64 = 972,629,
   9/128 ≈ 972,510, 3/32 = 972,293 (g62, pre-final payload);
   repeat runs deterministic. Score0 alone −175 on alpha-3+1;
   bonus16 trials would add ~100 B/frame-class wins on alpha-3/4
   at +2 trials — not adopted.

Format: hdr[3]=20, hdr[8]=1, payload 12B =
`[8B CascCfg][gctx][floor][qmode][adapt num<<4|shift]` + cascade D
stream (g62/g53 trials, cfg `{0,3,64,2,0,1,3,host_adapt4}` as
cascgctx). hdr[8]=1 is an old-decoder guard: merge4's decoder reads
it as stored, hits short input, rc1 — without it, unknown-hdr20
fallthrough into the generic mode-A path segfaulted on alpha-1
(measured rc139; stored files are hdr3=0, so the new decoder gates
stored handling on hdr3=0). Score/bonus are encoder-only and not
carried. Decode integer-only; decoder validates host=0, gctx>0,
floor 1–16, qmode 0–7, adapt num 1–15/shift 1–8/num≤2^shift.

## Sweep verdicts (isolation, alpha frames, bytes)

- **KEEP floor/q3/adapt5-64/score0** as above; each step measured
  on all four frames, both g62 and g53 (g62 wins 1/2/4, g53 wins 3 —
  two-trial default kept).
- **KILL prob-init priors**: biased residual-bit inits (P0/exp-unary
  presets) lose catastrophically (+43k to +65k total) — escape
  residuals are not small-m-biased enough; 2048 init stands.
- **KILL cascade adapt fractional** (3/8, 5/16, 3/16 vs 1/4: all
  lose, +1.4k to +3.4k) and **asplit2/3** under floor+q3
  (973,659–975,015 vs 973,082 asplit1), **setmax 32/128** (±70),
  **key2/7/8/10/11** (+1.2k to +2.1k on alpha-3+4), **warm1/2**,
  **casc_adapt1/3** — merge4 cfg otherwise stands.
- Extra-trial pool measured but not adopted: floor3/5, q6, bonus16
  variants each win one frame by 50–200 B; per-frame best of the
  whole pool ≈ 970.5k at 6+ trials. Diminishing; CPU not worth it
  unless archive-only.

## Compat / robustness (compat.py)

- Merge4 hdr15 files decode exact in alpha2 binary; alpha2-off
  (`HP_MERGE4=1`) and plain encode byte-identical to merge4 binary
  (alpha-photo/mirror/flat-shapes, file SHA equal).
- hdr20 in merge4 decoder: rc1 via hdr8 guard, no crash, not exact
  (ship decoder with encoder, same class as hdr12/14–17).
- Bad bytes reject rc1: host=1, gctx=99/0, floor=0/17, qmode=8,
  adapt num=0/shift=0/num>2^shift. Mid-stream bit-flip, trunc-half,
  trunc-20B: no crash (rc0-garbage class inherited; no stream
  checksum, hardening scope).

## Integrator notes / open

- **KEEP**: fold in as `HP_ALPHA2=1` candidate after cascgctx
  (or always-on under HP_MERGE4 — measured never-worse, scout-gated,
  edit tier untouched). This closes the cjxl alpha gap merge4 left
  at +0.15%; headline alpha claim can now read −0.36% vs cjxl e9.
- Next levers for alpha-3/fm4 gap: cross-channel predictor modes
  for R-G/B-G (exact G known channel-major; pred_R − G_cur),
  alpha-channel-specific ctx (W/N alpha class vs zero-pattern),
  per-channel adapt. None measured here.
- Full corpus not run (alpha + 5 controls, both tiers); D-hint
  items beyond alpha frames (flat-art/logo class) unmeasured —
  gate means they may trial alpha2; never-worse by construction,
  CPU is the only risk.

## Reproduce

```sh
cd ~/workspace/holopress/work-alpha2
python3 patch_alpha2.py   # base.c+cascade.inc.c.orig -> candidate
gcc -O3 -march=native -o hp6alpha2 holopress6.c -l:libzstd.so.1 -lm -lpthread
mkdir -p /tmp/alpha2-ref && cp base.c /tmp/alpha2-ref/holopress6.c
cp cascade.inc.c.orig /tmp/alpha2-ref/cascade.inc.c
cp flat2.inc.c vs2.inc.c photo.inc.c /tmp/alpha2-ref/
gcc -O3 -march=native -o hp6merge4ref /tmp/alpha2-ref/holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 bench.py "merge4-fast|alpha2-fast" alpha-1,alpha-2,alpha-3,alpha-4,alpha-photo,alpha-cathedral,cathedral-nave-mirror,flat-shapes,photo-ish 4 results.jsonl
python3 bench.py "merge4-archive|alpha2-archive" alpha-1,alpha-2,alpha-3,alpha-4,alpha-photo,cathedral-nave-mirror 4 results.jsonl
HPX_ALPHA2=1 python3 sweep.py 4 iso-final.jsonl 0,3,64,2,0,1,3,4,62 0,3,64,2,0,1,3,4,53
python3 compat.py
```
Corpus: `../work-cjxl2/corpus/*.rgba` + `meta.json`. cjxl/fm4
per-frame numbers from work-cascade RESULTS.md (cjxl e9 total
974,409). Data: `results.jsonl`, `iso*.jsonl`.
