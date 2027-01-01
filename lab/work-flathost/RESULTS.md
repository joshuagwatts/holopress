# HoloPress flat-art host lane (work-flathost) — salvaged + finished

Creator: Joshua Garrett Watts / Holowatts. Candidate only: no
mainline install, no site, no push, no REPORT.md edit. Base =
bitmix3 (hdr31, REPORT round 2027-01-01r: flat-art-1 332,386 vs
fm4 310,913, +6.91%). Experiment surface = `patch_fh_exp.py`
(HP_FH / HP_FH2 / HP_FH3 bitmasks on bitmix3 `bitmix.inc.c`,
md5 e388e87e…; harness `bmh2`, md5 e046d3e5…). The errored lane
left sweeps fh1–fh5 (96 rows, flat-art-1 only, NODEC screening);
this salvage added fh6–fh9 stacking (32 rows; 128 total in
`sweeps.jsonl`, logs `sweep-fh*.log`) plus holes+controls
verification (`verify_fh.py`, `verify-fh-final.log`,
`verify-fh.jsonl`).

## Headline

Best measured config (forced single trial, flat-art-1):

```
HP_BITMIX_CFG=1,11,253,0,9,64,36,255,104
HP_FH=204081169  HP_FH2=16785409  HP_FH3=1
```

- flat-art-1 **319,026** vs bitmix3 332,386 (**−13,360, −4.02%**),
  vs merge10 336,330 (−5.14%), vs fm4 310,913 (**+8,113, +2.61%**,
  was +6.91%). Still behind fm4; 5–10% all fronts NOT achieved.
- Same-env decode SHA-256 exact (see verification caveat below).
- Enc CPU (rusage, single forced trial): ~21.5s vs 17.1s baseline
  trial (+~26%). Decode wall in verify runs was VM-contended and
  is not quoted; expect decode up (12 extra active models).
- **Never-worse only as an added tournament trial.** Forced FH
  loses 9/10 holes+controls (below). Do NOT enable globally and
  do NOT replace any bitmix3 trial with it.

## What the best config is (bit decode)

cfg vs bitmix3 trial0 `1,15,255,0,9,64,36,255,104`: cfg2 15→11
(actsplit off), cfg3 255→253 (copymask bit1 off). Rest identical.

HP_FH=204081169 = 1|16|2048|131072|524288|2097152|67108864|
134217728:
- 1: copy-stage weight-adapt shift +1 (slower copy weights)
- 16: hash-model table rate +1 (slower hash tables)
- 2048: successor maps +1 bit (smap tables ×2)
- 131072: literal ext models 72–75 (residual-mag pair ×sc×ch,
  residual hash, gradient-direction ×activity, W/NW hash)
- 524288: copy ext models 80–83 (cand-type × type-EMA bucket,
  prev/hitabove class, cand/NW/NE hash, vote × cand-type)
- 2097152: extra copy candidates = successor slots 4–7
  (BmSEnt val[4]→val[8])
- 67108864: copy ext models 84–87 (run/segrem-fine × cand-type,
  cand freq-fine, cand age-fine, cand/match/succ hash)
- 134217728: channel order 1,2,0,3 (was 0,1,2,3)

HP_FH2=16785409 = 1|8192|16777216:
- 1: **bias729** — predictor bias context = full 9×9×9 quantized
  gradient (g1=W−NW, g2=N−NW, g3=NE−N; grad729 already computed
  for models 2/35) instead of the coarse 27-context bias. This
  is the main lever.
- 8192: hash-wide — main hash models (4,5,6,26,30,32,37; copy
  40,55) get +1 index bit with real hash bits, tables ×2.
- 16777216: bias adapt shift bsh=7 — **redundant**: HP_FH3=1
  (bsh=8) is applied after it in code and wins. Integration
  should drop this bit and keep bsh=8 only (code-equivalent;
  the dropped-bit form was not separately measured).

HP_FH3=1: bias adapt shift bsh=8 (very slow bias learning;
bias729 has 729 contexts/channel to fill, fast adapt thrashes).

## Lever milestones (flat-art-1, forced trial)

| step | size | Δ vs prev |
|---|---:|---:|
| bitmix3 trial0 baseline | 332,386 | — |
| bias81 alone (fh 8192) | 331,417 | −969 |
| bias729 alone (fh2 1) | 322,978 | −9,408 vs base |
| bias729 + bsh7 (fh2 16777217) | 321,207 | −1,771 |
| + full fh combo incl. bit64 | 319,826 | −1,381 |
| drop fh bit64 (non-hash faster) | 319,395 | −431 |
| + bsh8 (fh3 1) | 319,383 | −12 |
| + hash-wide (fh2 8192), bsh8 | 319,210 | −173 |
| cfg2=11 (actsplit off) | 319,085 | −125 |
| cfg3=253 (copymask) | **319,026** | −59 |

Simpler fallback if complexity budget is tight: bias729+bsh7
alone = 321,207 (−3.36% vs bitmix3) with no new models, no
candidate changes, no table growth. The full combo buys a
further −2,181 (−0.68%) for 12 models + wider tables/maps.

## Holes + controls verification (final best config)

Forced FH trial vs bitmix3 archive size (`work-bitmix3/
archive-bitmix3.jsonl`). Same-env decode **SHA-256 exact 10/10**.

| item | FH forced | bitmix3 archive | Δ | tournament min |
|---|---:|---:|---:|---:|
| flat-art-1 (hole) | 319,026 | 332,386 | **−13,360** | 319,026 |
| screenshot-1 (hole) | 246,034 | 243,426 | +2,608 | 243,426 |
| cathedral-nave-helix (hole) | 69,891 | 55,781 | +14,110 | 55,781 |
| flat-art-13 | 33,485 | 33,041 | +444 | 33,041 |
| flat-ui-12 | 84,057 | 76,018 | +8,039 | 76,018 |
| cathedral-nave-mirror | 71,573 | 52,188 | +19,385 | 52,188 |
| cathedral-nave-curved | 81,718 | 59,803 | +21,915 | 59,803 |
| flat-logo-10 | 72,588 | 68,964 | +3,624 | 68,964 |
| flat-shapes | 369 | 206 | +163 | 206 |
| photo-ish | 133,855 | 116,642 | +17,213 | 116,642 |

Tournament wins 1/10. Screenshot/helix holes are unchanged
under tournament min (screenshot stays +0.30% vs fm4, helix
+1.17%). An earlier near-best config (fh2 without hash-wide,
cfg trial0) measured the same pattern: 10/10 exact, 1/10 win
(flat-art-1 319,383) — `verify-fh.log`.

**Hostile-decode caveat (load-bearing):** FH/FH2/FH3 are env
only, not in the file. Hostile decode (env stripped) fails
10/10 on the final config (rc=1; on the near-best config
flat-shapes even returned rc=0 with wrong bytes). This is NOT
yet a shippable format. Integration must signal the config in
hdr32/cfg10 (below) and re-verify hostile-exact before any
never-worse claim on files.

## Killed / neutral after measurement (flat-art-1)

- Count-adaptive bias shift (fh2 268435456): 320,940 / 320,764
  stacked — much worse than fixed bsh8. KILL.
- Dropping fh bit1 (copy wshift): 319,662. KEEP bit1.
- cfg7 36→34 / 38: 321,518 / 319,607. cfg8 255→223: 319,461.
  cfg6=192 (rich+mixx): 319,138 — close but worse than cfg2=11
  stack; cfg2=11+cfg6=192 identical 319,138 (actsplit moot
  under rich). KILL all.
- fh3 err-clip 4/8/16, bsh9: all exactly 319,383 on the
  pre-hash-wide base (same as bsh8). OLS shift +2/+4: neutral
  319,395. OLS err-clip16: 319,410. KILL.
- fh1 single bits ~neutral/worse: APM3 (1024) 334,691, lit
  models 76–79 (262144) 332,484, extra WWW/NNN/NW2/NE2
  candidates (4194304) 334,265, weight-clamp half (32768)
  339,078, APM1 stage-split (8388608) / col-table ×4
  (1048576) / OLS clamp (16384) / pseudo hash-×2 (4096) all
  exactly 332,386, stage-prior init (65536) 332,387, hash
  weight-init 256 (536870912) 332,391. KILL — none in best.
- Bias variants in patch but not in best (bias81-alt, bias729
  ×activity, bias1331, fixed-point bias, bias-act/prev, grad
  blend): unmeasured or superseded; do not carry into
  integration without fresh measurement.

## Integration notes for merge11

1. **Form**: merge11 = bitmix3 + ONE added archive trial
   (5th): cfg `1,11,253,0,9,64,36,255,104` + cfg10 FH bits.
   Keep the 4 bitmix3 trials and host tournament untouched;
   exact-abort applies to the new trial as to others. Expected
   corpus effect if no unmeasured item wins: archive
   4,383,928 − 13,360 = 4,370,568 (−0.31%). The other 22
   archive items are unmeasured for FH — full archive-32 bench
   required; large flat items (flat-logo-alpha-4 391,627) are
   the plausible extra wins, cathedral/photo classes will
   abort. Archive-tier only; fast tier untouched.
2. **Signaling**: hdr32 + cfg10 byte. Suggested cfg10 bits:
   bit0 bias729+bsh8, bit1 hash-wide, bit2 lit-ext 72–75,
   bit3 copy-ext 80–83, bit4 copy-ext 84–87, bit5 succ
   slots 4–7, bit6 smap+1, bit7 (copy-wshift+1, hash-rate+1,
   channel-order 1,2,0,3 bundle). Only the all-bits form is
   measured; sub-forms need their own sweeps if ever enabled.
   cfg10=0 must be byte-identical to bitmix3 hdr31 path;
   merge10/bitmix3 decoders must clean-reject hdr32; unknown
   cfg10 bits clean-reject. Re-verify: compat (plain/merge10/
   bitmix3 byte-identical), hostile SHA-256 exact full corpus,
   ASan/UBSan (exp code has known sharp edges: idx bounds for
   models 72–87, bias81 index clamp, succ-slot reads).
3. **Strip exp dead weight** in `patch_flathost.py` (do not
   copy `patch_fh_exp.py` wholesale): models 76–79, APM3,
   apm1 ×3 allocation, bias81/bias1331/biasfp/biasact/
   biasprev, colbits, stage-prior, channel-order alternatives
   beyond 1,2,0,3. Shrink `bias729[4][5832]` → `[4][729]`
   (5832 only served the killed ×activity variant). Keep
   BmSEnt val[8], hbase[14..15], type_ema, cand freq/age-fine.
4. **CPU/memory**: +1 archive trial at ~+26% single-trial enc
   CPU on flat-art-1 before abort savings; hash tables ×2 and
   smap ×2 on this trial only. Gate consideration: if full
   archive enc_cpu regresses >~10% for −0.31%, consider
   scout-gating the FH trial to flat/literal-leaning items —
   but gating risks unseen-class wins; measure first.
5. **Overfit risk (state it plainly)**: 128 configs were tuned
   on flat-art-1 alone. Controls prove the config is
   class-specific, not general. Tournament min protects size
   on unseen items, not CPU. bias729 itself is the principled
   part (finer gradient context, −2.83% alone, slow adapt
   −3.36%); the remaining −0.68% stack is the overfit-prone
   part. A second flat-art-class item winning would de-risk
   it; flat-art-13 does not (−444 forced, i.e. loses).
6. **Next lever if pursued**: flat-art-1 still +2.61% vs fm4
   (8,113 bytes). bias729 suggests host predictor context was
   under-resolved; try bias729 on the screenshot trial cfg
   (trial1) and helix trial cfg (trial2) as separate added
   trials — unmeasured, controls above only forced trial0-FH.
   That, not more flat-art-1 knob-twiddling, is the honest
   next step.

Files: `sweeps.jsonl` (128 rows), `sweep-fh1..fh9.log`,
`verify_fh.py`, `verify-fh.log`, `verify-fh-final.log`,
`verify-fh.jsonl`, `patch_fh_exp.py`, `analyze.py` (offline
residual/candidate stats from the errored lane).
