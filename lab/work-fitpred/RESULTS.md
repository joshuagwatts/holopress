# HoloPress fitted predictor inside cascade (work-fitpred, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Lane A: fitted predictor
inside G/cascade host, goal the alpha-photo gap (Mode P 166,287,
cjxl e9 156,445, +6.3%). Base = merge4 candidate copied here
(`base.c` = merge4 `holopress6.c` md5 5026d052…; cascade/flat2/vs2
incs pristine merge4, md5s match merge4 RESULTS.md). Candidate =
base + `patch_fitpred.py` (asserted, atomic) + `fitpred.inc.c`
(hdr[3]=18) + photo.inc.c extensions (ctxmodes 5–12, feat2 bits
4/8/16, res_prev2 param; Mode P files unchanged — ph_decode still
rejects ctx>4/feat2>3, encoder never emits them). Ideas only
(fitted predictor + exact-key membership/escape value sets),
clean-room integer; no AGPL/GPL/libjxl code. No mainline/site/
github changes. Every size is a real run, SHA-256 exact RGBA PASS
incl. hidden RGB under alpha=0, decode under hostile env:
**36/36 bench rows, 25/25 compat checks**, ASan/UBSan spot PASS.
Wall times under heavy parallel-lane contention (load up to ~16) —
upper bounds only; sizes deterministic.
Build: `gcc -O3 -march=native -o hp6fitpred holopress6.c
-l:libzstd.so.1 -lm -lpthread` (or `./regen.sh`, also builds
`hp6merge4ref` from base.c; regen byte-identical, md5
holopress6.c c6c477d8…, photo.inc.c 11b266c8…,
fitpred.inc.c e4b1b1ed…).

## Verdict: KEEP — alpha-photo gap closed, beats cjxl

Tournament candidate appended after Mode P (never-worse vs merge4
by construction + measured): **alpha-photo archive 155,659
hdr18 vs merge4 166,287 (−6.39%) and cjxl e9 156,445 (−0.50%);
fast 155,675 vs merge4-fast 166,746 (−6.64%)**. Every other
measured item ties merge4 exactly (fitpred trials lose or gate
skips; min wins). Price is encode CPU on gated items (below).

| tier | item | merge4 | cand | hdr | cjxl e9* |
|---|---|---:|---:|---:|---:|
| archive | alpha-photo | 166,287 | **155,659** | 18 | 156,445 |
| archive | footage-1-crop512 | 262,933 | 262,933 | 17 | 266,874 |
| archive | footage-3-crop512 | 144,469 | 144,469 | 17 | 142,410 |
| archive | photo-ish | 116,727 | 116,727 | 17 | 119,596 |
| archive | alpha-cathedral | 81,957 | 81,957 | 14 | — |
| archive | cathedral-nave-mirror | 62,837 | 62,837 | 14 | — |
| fast | alpha-photo | 166,746 | **155,675** | 18 | 156,445 |
| fast | footage-1 / footage-3 | 263,063 / 145,077 | tie | 17 | — |
| fast | photo-ish | 117,916 | tie | 17 | — |
| fast | alpha-cathedral / mirror | 81,957 / 62,837 | tie | 14 | — |
| fast | alpha-1 | 229,849 | tie | 15 | — |
| fast | flat-shapes / screenshot-1 | 325 / 284,395 | tie | 13 | — |
| edit | alpha-photo / photo-ish / flat-shapes | 256,256 / 124,722 / 329 | tie | 0/0/13 | — |

*cjxl from merge3/photopred rivals (fresh there). Merge4 sizes
reproduced exactly by hp6merge4ref here. Data: `results.jsonl`
(36 rows). Full corpus NOT run (CPU, below); exact command at end.

## What was built (hdr[3]=18)

Mode P fitted residuals as the cascade **escape path**: per sample
(pixel-major, ch 0–3, const planes elided) cheaper-of {exact-layer
hit} vs {coarse-layer hit} vs {escape bits + fitted residual},
Q8-bit estimates from live adaptive esc/tree probs vs empirical
per-context rANS token cost. Two streams: adaptive-binary decision
stream (esc bits + hit indices, cascade.inc.c core reused
verbatim: CascState MTF sets, casc_enc/dec_bit/exp) + Mode P
clustered-rANS stream carrying escape residuals only, in sample
order. Keys generalized to any xf (cur[] = plane values): ch1
keyed exact A, ch2 exact ch1, ch3 exact ch1 (key4) or exact ch2
(key3 exact-prev); new key12 = ch2/3 exact-prev only (ch0/ch1
off), key13 = +alpha gb, key14–17 pair-hash variants. Weights
zstd-shipped and counted as Mode P. Header 20B carries xf/
regimes/dirsplit/feat/ctx/const-mask/feat2/key/setmax/adapt/
asplit/warm/esc-split/hyb-split/signflip/bias/decision-bias;
decoder validates all + value ranges, integer-only.
Env: `HP_MERGE4=1` (or `HP_FITPRED=1` / `HP_CAND=fitpred`) adds
the candidate after photo, same B/px gate as photo (archive
>0.25, fast >0.5 B/px; `HP_FP_NOGATE` overrides), edit excluded,
`HP_FITPRED=0` disables. `--only-fitpred` isolation;
`HP_FITPRED_CFG=xf,key,setmax,adapt,asplit,warm,ctx,feat2,esc,K,
split,signflip,bias,bias_q8` forces one config.
Scout (archive): xf {4,2,0,1} varying / {1,0,3} const preps
(+feat2=0 best-xf prep) × key {12,3} × ctx {8,2} × decision-bias
{−256,0} decision-simulated, top-3 full-encoded (K sweep
24/32/48/64×2 seeds). Fast: 2 xf × key12 × ctx8 × bias{−256,0},
top-1, K=32. Defaults: adapt4, warm2 (low prob floor), split3,
setmax64.

## Mechanism / what actually paid (isolation, alpha-photo archive)

Alpha-photo structure: RGB only 376 colors, alpha smooth blob
(51% zero). Mode P xf4 (A,B,R−B,G−B) bits: A ~5kB, B ~103kB,
R−B ~32kB, G−B ~23kB. Fitted residuals on ch2/3 are already
~1.3 bit/sample, so naive cascade (key4, bias0) chose almost no
hits: 166,281 vs Mode P 166,287 (−6B). Three things paid:
1. **Exact-prev key12** (ch3 keyed exact R−B, palette
   determinism; ch0/ch1 membership tax removed): 163,839.
   Key3 164,126, key8 165,427, pair-hash keys 14–17 all worse
   (163,933–165,157), asplit/esc-split/setmax≥16 neutral-to-worse.
2. **Decision bias −256 Q8 (favor hits by 1 bit)**: 163,839 →
   ~155.8k. The esc-prob adaptation is myopic: hits rare ⇒ esc
   prob collapses to floor ⇒ hit estimate ~12 bit ⇒ never chosen
   ⇒ prob stays collapsed. Forcing hits raises the prob and the
   actual coded cost falls below the escape estimate. Bias sweep
   (adapt4): 0→162,985, −192→156,238, **−256→155,859**,
   −320→156,436, −512→158,941, −768→214,097 (cliff). Scout
   simulation ranks bias correctly (est 155,304 vs 162,802), so
   bias is scouted per image, not forced. Bias hurts cathedral
   isolation (93,137→96,429) and footage slightly (264,094→
   264,355), neutral photo-ish — scout + tournament absorb it.
3. **ctx8 signed-prev-residual contexts** (act8 × signed-prev7 ×
   maxerr4): −711B vs ctx2 at bias0 (163,128 vs 163,839);
   hyb-split3 −162B. ctx5/6/7/9/10/11/12 all ≥ ctx8/ctx2.
   Final scout winner xf4 key12 ctx2 bias−256 split3: 155,659
   (ctx8 variant 155,830 full-encoded in same scout).
Dead ends measured: feat2 prev-prev cross / radius-5/6 ring /
nonlinear prev level (+1.3k to +8.5k, weights+overfit), bias
offsets (+428B; one real bug found+fixed: main pass used
pre-bias res_prev), signflip (+119B), regimes 4/16, quant
64/128, ridge 3/30, feat255, dirsplit0, passes5 (all worse),
palette-index fitted (index MED-residual H=6.43 b/px, dead),
G copy tokens (exact RGBA repeat only ~2–3%).
Fitpred isolation elsewhere (archive, forced xf): footage-1
264,094 (P 262,933 wins), photo-ish 116,746 (P 116,727),
alpha-cathedral 103,348 key3 (jcasc 81,957 wins), cathedral
93,137 (jcasc 62,837). The win class is varying-alpha +
palette-ish RGB at high B/px; const-alpha photo/footage stays
Mode P. Alpha-1/screenshot/flat gate-skip (≤0.5 B/px fast).

## Compat / robustness (compat.py, 25/25 PASS)

Plain and `HP_FITPRED=0` byte-identical to merge4 (4 items,
fast). Merge4 files decode in candidate. hdr18 deterministic,
hostile-env exact, does not decode exact in merge4 (rc0 garbage,
no crash — ship decoder with encoder, same class as 11–17).
Truncation half/20B and mid-stream bit-flip: rc1, no crash.
Bad xf/key/esc/split/reserved bytes reject rc1. ASan/UBSan
(`-fno-sanitize-recover=all`, detect_leaks=0) encode+decode
alpha-photo PASS.

## Cost / integrator notes

- Encode CPU is the price: archive cand wall ≈1.7–2.6× merge4 on
  gated items under contention (alpha-photo 852s vs 503s wall,
  load ~10 — ratios indicative, absolutes upper bounds). Scout
  sims are O(n) each (40 archive); fit preps dominate. Decode ≈
  Mode P + decision stream.
- Next lever (CPU, not size): gate tuning — const-alpha items
  never won (3/3 measured: footage/photo-ish/cathedral), so
  skip fitpred when alpha const; alpha-cathedral-class
  (varying alpha, jcasc-winning) still wastes a trial. Scout
  prune: bias0 sims only needed when bias−256 est is close.
- Next size lever: decision model instead of constant bias
  (esc-prob smoothing toward empirical hit rate, or two-pass
  decision with probs warmed by a first pass), then
  entropy-weighted refit excluding hit samples; B-channel
  predictor/contexts remain the bulk (~103kB of 155.7kB).
- Candidate only; install/push still Joshua's go; site frozen.
  Full corpus + alpha-2/3/4 archive + cathedral six archive
  unmeasured here (gate analysis says ties except alpha-photo
  class, but headline claims wait for the bench).

## Reproduce

```sh
cd ~/workspace/holopress/work-fitpred
./regen.sh        # base.c + patch -> candidate + merge4ref, builds both
python3 bench.py "cand-fast|merge4-fast" alpha-photo,footage-1-crop512,footage-3-crop512,photo-ish,alpha-cathedral,cathedral-nave-mirror,alpha-1,flat-shapes,screenshot-1 4 results.jsonl
python3 bench.py "cand-archive|merge4-archive" alpha-photo,footage-1-crop512,footage-3-crop512,photo-ish,alpha-cathedral,cathedral-nave-mirror 4 results.jsonl
python3 compat.py
# full corpus (next step):
python3 bench.py "cand-fast|merge4-fast" all 4 results.jsonl
python3 bench.py "cand-archive|merge4-archive" "$(cat ../work-merge3/archive-items.txt)" 4 results.jsonl
```
Isolation sweeps: `sweep.py` (forced configs, hash-checked).
