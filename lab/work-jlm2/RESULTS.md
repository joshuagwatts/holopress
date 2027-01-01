# HoloPress jlm2 — JLM flag-cost reduction (work-jlm2, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate
only, no mainline install, no site/GitHub push. Base = merge8
candidate (pristine merge7 `base.c` + `*.inc.c.orig`, chained
patch_kodak3 → patch_holes → patch_pixbit → patch_jlm →
patch_merge8, then `patch_jlm2.py`; `./regen.sh` regenerates +
builds `hp6jlm2` and `hp6merge8-ref`, md5 holopress6.c
5b6b2450…, mixg.inc.c 0ea6f05b… = merge8). Clean-room integer;
no Grok/fm4/libjxl/AGPL/GPL code. Every size is a real run,
SHA-256 exact RGBA PASS, decode under hostile env. Encode CPU =
per-child user+sys rusage; wall is contended upper bound (shared
VM, parallel lanes). Photo-first direction respected: no scope
expansion — the jlm gate/tournament is unchanged, so only items
where merge8 already spent a jlm trial can change; all other
classes are never-worse by min-selection and measured tied below.

## Env (exact)

- **Candidate: `HP_MERGE8=1 HP_JLM2=1 HP_TIER=fast|archive`**
  (fctx6 flag format inside existing hdr24 payload; selector =
  existing 3-bit fctx field, J header out[10] bits3-5, value 6
  previously unused; ship decoder with encoder, hdr[8]=1 guard).
- **Plain and `HP_MERGE8=1`-only encode byte-identical to
  merge8** (compat below; HP_JLM2=0 also = merge8 bytes).
  Edit tier byte-identical to merge8.
- Scout-only, never default: `HP_JLM2_CFG=7` (fctx7 elision,
  measured kill below), `HP_JLM2_ELIDE=2|3`, DP knobs
  `HP_JLM_PEN/FLAGLIT/FLAGTOK`, `HP_JLM_FCTX`, meter/dump knobs.

## What changed (patch_jlm2.py, asserted atomic)

1. **fctx6 flag model**: 48 binary features (prev-covered, exact
   seen-2/3-gram, neighbor equality, edge buckets, since-covered
   hazard buckets, last-token len/dist class, alpha change,
   run/texture) → integer logistic-style mixer blended with an
   adaptive table context (prev_cov × seen3 × seen2 × equality
   pattern × since bucket × edge bucket; table init 40 ≈ token
   base rate). Decoder-reproducible, integer only.
2. **Token header v2** (fctx≥6): exact-only (delta forced off,
   merge8 kill), distance first, length exp-coded with probs by
   distance class × last-len bucket.
3. **DP cost retune under HP_JLM2** (measured sweep):
   `HP_JLM_FLAGLIT 30→0`, `HP_JLM_PEN 700→350` (FLAGTOK 400
   unchanged); env knobs still win.
4. Meter split (`HP_JLM_METER`, encoder-only, byte-inert): flag
   bits by bit value, token len vs dist bits, elide/seen counts.

## Measured verdict — tournament vs merge8 (results.jsonl, 15/15 PASS)

5-item lane set (the merge8 lane winners + cathedral pair);
merge8-fast re-run here, merge8-archive = published merge8 rows
(deterministic; fast re-run reproduced published sizes exactly).

| tier | item | jlm2 | merge8 | diff | hdr |
|---|---|---:|---:|---:|---:|
| fast | flat-art-1 | **357,416** | 358,052 | **−636 (−0.18%)** | 24 |
| fast | screenshot-1 | 278,644 | 278,644 | 0 (byte-identical) | 26 |
| fast | cathedral-nave-helix | 63,180 | 63,180 | 0 (byte-identical) | 27 |
| fast | cathedral-nave-mirror | 54,807 | 54,807 | 0 (byte-identical) | 19 |
| fast | flat-art-13 | 38,928 | 38,928 | 0 (byte-identical) | 25 |
| archive | flat-art-1 | **357,366** | 358,053 | **−687 (−0.19%)** | 24 |
| archive | screenshot-1 | 273,743 | 273,743 | 0 | 26 |
| archive | cathedral-nave-helix | 62,542 | 62,542 | 0 | 21 |
| archive | cathedral-nave-mirror | 54,807 | 54,807 | 0 | 19 |
| archive | flat-art-13 | 38,928 | 38,928 | 0 | 25 |

Totals: fast 792,975 vs 793,611 (−636), enc_cpu 94.7 vs 93.6
(+1.1%), dec_cpu 2.71 vs 2.49. Archive 787,386 vs 788,073
(−687), enc_cpu 237.5 vs 224.6 published (+5.8%, flat-art-1
jlm trial 68.7 vs 64.3; cross-run variance on this VM is real),
dec_cpu 2.45. W/T/L = 1/4/0 both tiers, never-worse. JLM trials
spent: flat-art-1 only, both tiers (gate skips elsewhere,
unchanged from merge8) — so the full-corpus effect is exactly
−636 fast / −687 archive on merge8 totals (6,061,719 →
6,061,083 fast; 4,503,439 → 4,502,752 archive) provided the
gate behaves corpus-wide as in merge8 (1 trial/tier, measured
there); other classes cannot lose (min-selection, no state
perturbation: jlm runs last). Flat-art-1 vs fm4 310,913:
+14.94% archive (was +15.16%) — still the worst hole; this lane
trims it, does not close it. 5–10% over public best: **not
achieved**, unchanged verdict.

## Where the bytes came from (isolation, HP_ONLY_JLM ci1 archive)

Metered sweeps sweep1–5.jsonl (33 rows, all PASS, hostile
decode). Flat-art-1 isolation: merge8 fctx5 358,053 (flag
5,554 B = flag0 624 + flag1 4,930; tok 7,491; lit 334,063).
fctx6 at the same DP plan: 358,261 (+208 — flag 5,659, the
richer model alone does **not** pay on flat-art-1; on
screenshot-1 isolation it does: 285,605 → 284,624, flag
9,077 → 7,944). Token-len class coding + table-init 40:
358,076. The win is the DP cost retune interacting with the
new model: FLAGLIT=0 → 357,951 (coverage 0.396 → 0.092, far
fewer, longer-value tokens), PEN=350 → **357,366** (tok 5,315,
cov 0.163, flag 6,185 B of which flag1 5,587 — flag cost is
now mostly the token-start bits themselves, ~1.05 B/token;
flag0 is down to 599 B over 1.22M literal flags). Screenshot-1
isolation at PEN=500: 281,625 (−3,980 vs fctx5) but tournament
gate still skips jlm there (holes winner 273,743 archive), so
no tournament gain — not claimed. Kills measured: fctx7
elision (flat-art-1 359,769, screenshot 288,339 — coverage
restriction costs more than the elided flags save; kept
scout-only), PEN=200 (357,483) / 500 / 900, FLAGTOK=800,
FLAGLIT=−10/5, mixer LR, table shift/ctx/bias variants — all
≥ final or neutral. Corpus-fit risk: PEN/FLAGLIT tuned on
flat-art-1 (+ screenshot isolation); held-out flat-art items
are the test before any mainline merge.

## Compat / robustness

compat.py **21/21 PASS** (`compat.log`): plain and
`HP_MERGE8=1`-only byte-identical to merge8 ref on
cathedral-nave-mirror / alpha-photo / flat-shapes / photo-ish
(fast, file bytes equal); `HP_JLM2=0` flat-art-1 fast =
merge8 bytes (358,052); headlines flat-art-1 fast 357,416 /
archive 357,366 hdr24 and screenshot-1 fast 278,644 hdr26
hostile-env decode exact; fctx6 isolation (357,366) hostile
decode exact + deterministic re-encode; fctx6 file in merge8
decoder rc=1 reject, no crash (ship decoder with encoder);
truncation half/20B rc=1; mid bit-flip rc=1 no crash; merge8
hdr24 file decodes exact in jlm2 decoder under hostile env;
edit tier byte-identical to merge8 (flat-shapes, alpha-photo).
Bench decode is likewise hostile-env SHA-256 exact on all
15 tournament rows and 33 sweep rows.

## Caveats / next

- Candidate only; install/site still Joshua's go. Ship decoder
  with encoder (fctx6 in hdr24; merge8 decoder no-crash per
  compat, pixels not guaranteed).
- Next flag-cost lever is token-start cost itself (flag1
  5,587 B / 5,315 tokens) or DP true-cost feedback from the
  metered model; literal cost (333,521 B isolation) remains
  the binding constraint vs fm4, not flags.
- Kodak not re-run: jlm gate spent 0 trials there in merge8
  and the gate is unchanged, so Kodak is byte-identical by
  construction (not measured here).

## Reproduce

```sh
cd ~/workspace/holopress/work-jlm2
./regen.sh
python3 bench.py "jlm2-fast" "flat-art-1,screenshot-1,cathedral-nave-helix,cathedral-nave-mirror,flat-art-13" 3 results.jsonl
python3 bench.py "merge8-fast" "flat-art-1,screenshot-1,cathedral-nave-helix,cathedral-nave-mirror,flat-art-13" 3 results.jsonl
python3 bench.py "jlm2-archive" "flat-art-1,screenshot-1,cathedral-nave-helix,cathedral-nave-mirror,flat-art-13" 3 results.jsonl
python3 compat.py
```
Data: `results.jsonl` (15 rows), `sweep1–5.jsonl` (33),
`bench-fast.log`, `bench-fast2.log`, `bench-archive.log`,
`compat.log`, `regen.log`. Corpus: `../work-cjxl2/corpus/*.rgba`
+ `../work-flat2/corpus.py`.
