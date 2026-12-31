# HoloPress task C — cjxl real-frame gap (work-cjxl, 2026-12-29)

All bytes hash-verified exact (SHA-256 RGBA) unless noted. Times are
wall-clock on a contended VM (other agents running; load avg ~3) — treat
as upper bounds. User-CPU spot checks: alpha-1 D+ decode 0.43s,
footage-3 D+ encode 5.0s / decode 2.8s. cjxl = tools/cjxl -d 0 -e 9 on
8-bit RGBA PNG resave (as bench_real.py; source PNGs are 16-bit — feeding
them directly gives 1.25MB, not the bench number).

Build: `gcc -O3 -march=native -o hp6x holopress6.c -l:libzstd.so.1 -lm`
(copy of holopress6.c; REPORT.md and original holopress6.c untouched).

## Reproduced baselines (exact)

Fast tier = `HP_GONLY=1 HP_TILEPRED=1 HP_ITER=2 HP_NOSWEEP=1 HP_FAST=1`
(full mode selection A–G, as bench_real.py):

| frame | hp6 fast | winning mode | G alone | cjxl e9 | gap |
|---|---:|---|---:|---:|---:|
| alpha-1 1920x1080 | 279,326 PASS | D 279,317 | 528,578 | 230,995 PASS | +20.9% |
| alpha-3 1920x1080 | 344,051 PASS | D 344,042 | 823,480 | 289,370 PASS | +18.9% |
| footage-3 2160x3840 | 5,140,134 PASS | D 5,140,125 | 11,872,321 | 4,179,538 PASS | +23.0% |

**Key finding: the fast tier's winner is Mode D, not G.** G fast is
crippled by a tilepred bug: in fast mode predictors 0–13 are scored but
the argmin loop runs p<15, so unscored predictor 14 (adapter, zero
weights in fast mode, score 0) always wins → tile prediction = 0
everywhere. Fixing the argmin bound (`p<(g_fast?14:15)`):
G alpha-1 528,587 → 284,344. Default sweep (262,936, 521s) is non-fast,
so it never hit the bug; tier gap fast→default is mostly this bug +
variant/K sweep, not inherent. G with SG+K32 = 264,891 (~15–19s),
+q6 fine quantizer = 256,701 — still behind improved D (below).
G alpha-context (pattern) measured worse at iter1 (269,617 vs 268,558);
tree worse (267,546 at SG+K32, decode ~3s); copy token much worse
(333,096); bucket8/cache11/tilepred_ch all worse on alpha-1.

## Mode D+ levers (env-selected, cfg in payload, hdr[3]=1)

D = 16x16 tile predictors (per ch) + adaptive binary arithmetic,
grad729 ctx × err-bucket. Sequential deltas on alpha-1 from 279,326:

| lever | alpha-1 | delta |
|---|---:|---:|
| subtract-green (HP_DXF=1) | 267,377 | -11,949 |
| adapt rate 1/16 (HP_DADAPT=4; 1/8 and 1/64 worse) | 262,436 | -4,941 |
| alpha-bucket ctx (HP_DCTX=2) | 251,027 | -11,409 |
| alpha-pattern ctx (cur/W/N alpha==0, HP_DCTX=64) | 249,107 | -1,920 |
| fine gradient quantizer q6 {0,1,4,10} (HP_DQ=6) | 245,265 | -3,842 |
| +N-err +mode ctx (HP_DCTX=84) | 243,278 | -1,987 |
| mode-continuity bonus 16 + score2 | 242,070 | -1,208 |
| (+4B cfg extension to 16B) final | **242,074** | |

Footage-3 sequential from 5,140,134: SG 5,044,744 (-95,390);
adapt6 5,021,110 but adapt4 worse (+74k vs SG) — adapt optimum is
content-dependent; N-err ctx 5,001,815; +mode ctx 4,967,879;
fine quantizer q6 4,680,349 (-287,530, biggest single footage lever);
adapt5 4,651,997; cross-channel err ctx (HP_DCTX=52) 4,589,814;
bonus48 4,507,644; bonus96 4,488,824; signed cross-err ctx2=4
**4,483,503**.

Measured worse / dropped: identity transform (351,202 alpha),
tile8/tile32, expanded 16 predictors (278,029 alone but 247,148 on
best alpha cfg; 4,628,256 on best footage cfg), weighted predictor
(266,850 on SG alpha, ~neutral-to-worse on best cfgs, decode ~2–3x),
bias correction (271,780), err8, grad-mag ctx, signed-err ctx (alpha),
interleave alone (neutral), pbits14 (-~90 alpha, tiny).

Encode speed fix: tile scoring used log2() per sample per mode;
log table → same bytes, alpha D encode ~1.5s wall uncontended-ish.

## Best configs vs cjxl (exact, PASS)

Alpha cfg: `HP_DXF=1 HP_DADAPT=4 HP_DCTX=84 HP_DQ=6 HP_DBONUS2=32 HP_DSCORE=2`
Footage cfg: `HP_DXF=1 HP_DADAPT=5 HP_DCTX=52 HP_DQ=6 HP_DBONUS2=96 HP_DCTX2=4`

| frame | hp6 fast | best D+ | cjxl e9 | gap before | gap after |
|---|---:|---:|---:|---:|---:|
| alpha-1 | 279,326 | **242,074** | 230,995 | +20.9% | **+4.8%** |
| alpha-3 | 344,051 | **306,201** | 289,370 | +18.9% | **+5.8%** |
| footage-3 | 5,140,134 | **4,483,503** | 4,179,538 | +23.0% | **+7.3%** |

Gap does not close, but shrinks ~4x. Best D+ also beats the 521s
default sweep on alpha-1 (242,074 vs 262,936) at ~2s encode.
Configs are content-dependent (alpha cfg on footage 4,667,248;
footage cfg on alpha-1 259,134) → trial-encode both D+ configs and
mode-select against existing modes: never worse, +~2 D encodes
(alpha ~1.5–2.5s wall each contended; footage user-CPU ~5s).
Full-path check alpha-1 (all modes + D+ env): D chosen, 242,074 PASS,
decode user 0.43s. Footage D+ decode user 2.8s vs cjxl dec wall 4.5s
(contended) / bench 2.8–4.6s.

## Format changes in this copy (integration notes)

- D+ cfg: 16-byte config prepended to Mode D payload, signaled by
  hdr[3]=1 (was unused 0). No env → original D payload byte-identical
  (279,326 reproduced). Old decoders would misread D+ files.
- G experiment: ANS blob gained flags byte (qmode/actx) + nctx u32
  (was u16; alpha-pattern ctx needs 93,312 ctx). Breaks old ANS-mode
  files in this copy only.
- Tilepred argmin bug fix is format-neutral and should land regardless.

## Files

- holopress6.c (experiment copy), orig6.c (pristine), hp6x, hp6orig
- holopress6-workcjxl.diff (787 lines vs orig)
- run.py / prep.py / meta.json / results.jsonl (135 measured rows)
- best-alpha-1.hp6x (242,074), best-footage-3.hp6x (4,483,503)
- dplus.c.inc, patch_qmode.py (patch sources)
