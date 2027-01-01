# HoloPress pattern-ctx — causal local-pattern class in mixg (hdr28) (work-pattern-ctx, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate
only, no mainline install, no site/GitHub push. Base = merge8
candidate generated sources (`holopress6.c.base` md5 fe2c1369… +
`mixg.inc.c.base` md5 0ea6f05b…, other `*.inc.c` merge8
verbatim). `patch_pattern.py` applies asserted hunks (20 mixg +
4 main, atomic writes); `./regen.sh` regenerates byte-identical
(`holopress6.c` 388b3704…, `mixg.inc.c` 091e944e…, verified
2026-12-31 after restart-drain interruption) and builds `hp` +
`hp6merge8-ref`. Clean-room integer; no fm4/PAQ/libjxl/GPL/AGPL
code, no Grok code. Kodak images read in place from
`../work-kodak/kodak`, never copied/redistributed; aggregates
only here, per-item rows stay in local `*.jsonl`.

Build: `gcc -O3 -march=native -o hp holopress6.c -l:libzstd.so.1 -lm -lpthread` (or `./regen.sh`).

## Design (frozen before held-out)

Causal, sign-canonical, decoder-computable 8-bit local pattern
(ext bit 128, hdr28), computed in mixg `ctx_fill` from neighbor
residuals already in context: signs of rw, rn, rnw, rne;
second-ring continuation (W−WW)·sign>0, (N−NN)·sign>0;
(W−N)·sign>0; prev-channel residual>0 (ch0: (NE−W)·sign>0).
`pat16` = rw>0 | rn>0<<1 | contH<<2 | contV<<3.

Final variant **var1** (default): model11 key enlarged
eqpat16 → pat256 (tab 4·256·64, faster tab adapt s0=3/smax=6)
+ model14 key runbk8 → pat16. Tournament: `HP_PATTERN=1` adds
one extra mixg trial after kodak3 — kodak3 cfg (xf = mixg best
xf, flags 96, ext 2) + ext128 + var<<13, 4 passes
(`HP_PATTERN_VAR`/`HP_PATTERN_PASSES` scout knobs) — same spend
gate as kodak3 (n≥65536 and mixg ≤102% of current best),
min-selection, hdr28. Env-gated only; without `HP_PATTERN`
every path is byte-identical to merge8 (compat below).
Edit tier excluded (g_tier!=2).

## Screen (tune only, only-mixg passes=2, kodim01/03/05/07)

Base (kodak3 cfg, ext2) 1,642,199. All rows SHA-256 exact,
hostile-env decode. Dead ends kept honest: mixer-weight split16
+2,549, APM split16 +3,757, weight split8 +2,858, APM16+model11
+2,682 — splitting mixer/APM state by pattern starves it.
Model-key pattern wins:

| variant | bytes | vs base |
|---|---:|---:|
| **v1 model11pat(s0=3)+model14pat16** | **1,638,056** | **−4,143 (−0.252%)** |
| v7 model11pat fast-adapt only | 1,638,171 | −4,028 (−0.245%) |
| v0 model11pat s0=2 | 1,638,414 | −3,785 (−0.230%) |
| v4 model11pat+model14pat16 (s0=4) | 1,638,567 | −3,632 (−0.221%) |
| v2 model11pat (s0=4) | 1,638,671 | −3,528 (−0.215%) |
| v3 extra model22=pat256 | 1,639,956 | −2,243 (−0.137%) |
| v5 model11pat+extra model22 | 1,639,938 | −2,261 (−0.138%) |

(screen1/2/3.jsonl; v1 redesigned after screen1's APM16 v1
died, re-screened in screen3, then frozen as default.)

## Final Kodak fast (`HP_MERGE8=1 HP_PATTERN=1 HP_TIER=fast`)

Tune = odd kodim (design split), held = even kodim, run once
after freeze (resume after drain kill completed the same run;
skip-done, no re-runs). Merge8/cjxl aggregates from
work-merge8/work-kodak RESULTS (cjxl e9 `-d 0 -e 9`; tune cjxl
= all-24 − held). 24/24 SHA-256 exact RGBA, hostile-env decode.

| split | pattern | merge8 | vs merge8 | vs cjxl e9 | W/T/L vs merge8 | hdr |
|---|---:|---:|---:|---:|---|---|
| tune (12) | **4,962,125** | 4,967,220 | **−5,095 (−0.103%)** | −0.164% (ahead) | 10/2/0 | 28×10, 22×2 |
| held (12) | **5,066,445** | 5,071,108 | **−4,663 (−0.092%)** | +0.467% | 10/2/0 | 28×10, 22×2 |
| all 24 | **10,028,570** | 10,038,328 | **−9,758 (−0.097%)** | **+0.154%** (merge8 +0.25%) | 20/4/0 | 28×20, 22×4 |

Gate spent the trial on 20/24; pattern beat the kodak3 trial
head-to-head **20/20** (−9,758 aggregate, exactly the
tournament gain); the 4 ties are escmix-photo hdr22 items where
the gate correctly skipped. Held generalizes at tune rate
(−0.092% vs −0.103%) — not a tune-set artifact. Still behind
cjxl e9 on held/all; this closes ~40% of merge8's remaining
Kodak gap, it does not close it. Joshua's 5–10%-over-best bar
is **not** met on photos by this lane.

## CPU (honest)

Encode: the tournament form costs one extra full 4-pass mixg
trial on every gate-go item (20/24 Kodak) — sequential
photo-ish only-mixg passes=4: kodak3 cfg 40.5s vs pattern cfg
40.9s contended wall, i.e. the trial itself is ~free to swap,
expensive to add. Summed Kodak enc_wall (9,560 tune / 8,536
held) is restart-drain/shared-VM contended and not a usable
ratio vs merge8's published sums. Decode: hdr28 photo-ish
12.5s vs hdr27 8.9s sequential contended (~+40%, pattern
compute + larger model11 table); Kodak decode sums likewise
contended. Archive tier not run.

## Compat / robustness (compat-final.log, 22/22 PASS)

Plain and `HP_MERGE8=1` byte-identical to merge8 ref on
flat-shapes/photo-ish/cathedral-nave-helix (file bytes equal).
All 8 pattern variants hdr28 photo-ish hostile-env decode
exact; var0 deterministic; hdr28 in merge8 decoder rc=0 no
crash (ship decoder with encoder); truncation half/20B rc=1;
mid bit-flip rc=1 no crash. Tournament never-worse spot:
helix **63,034 hdr28** (−146 vs merge8 63,180 — pattern also
wins the corpus k3 item), photo-ish 117,033 tie (gate skip),
flat-shapes 325 tie. Full corpus guard bench not run.

## Verdict: KEEP (env-gated), merge by replacement, not addition

Keep the context — real, held-out-generalizing −0.09…−0.10%
on photos, 20/20 vs the trial it extends, never-worse by
construction. Kill the extra-trial form for fast tier: a whole
4-pass mixg trial for −0.097% is poor CPU economics. Merge
path: fold ext128/var1 into the kodak3 trial itself (replace
ext2 cfg, same trial count, ~zero added encode CPU) after a
corpus never-worse check at merge time (helix already wins;
the other k3-gate corpus items are the risk), keeping
`HP_PATTERN` tournament form for archive tier if replacement
shows any corpus loss. Decode +~40% on hdr28 items is the
standing price; a pat16-only model11 (smaller table) is the
obvious decode-cost follow-up scout, unrun.

## Reproduce

```sh
cd ~/workspace/holopress/work-pattern-ctx
./regen.sh
python3 bench_kodak.py final-tune.jsonl 4 "patfast=hp::HP_MERGE8=1,HP_PATTERN=1,HP_TIER=fast" -- tune
python3 bench_kodak.py final-held.jsonl 4 "patfast=hp::HP_MERGE8=1,HP_PATTERN=1,HP_TIER=fast" -- held
python3 compat_pattern.py
```

Data: `screen1/2/3.jsonl` (24+16+8), `final-tune.jsonl` (12),
`final-held.jsonl` (12), `compat-final.log`, `regen-final.log`.
Kodak rows local only, aggregates above.
