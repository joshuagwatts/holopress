# HoloPress video merge — mainline candidate (work-merge2-vid, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Exact-vs-visual alpha honesty,
never-expand, honest batch copy are his design calls. Measured only; every
row SHA-256 hash-exact PASS vs input RGBA unless marked otherwise. Wall
times heavily contended (parallel agents); user-CPU quoted.

## Deliverable

`holopress9.c` (1,787 lines) = mainline `work-merge/holopress9.c`
(verified byte-identical to `site/src/holopress9.c`, md5
`e85ea4a2d7ae2e550f4042fd2980c74c`) + grain lineage
(`work-grain/holopressG.c`) + variance-scale contexts
(`work-vid3/holopressV3.c` HP_VARCTX, mode 15). Built by `patch_merge.py`
(asserted replacements, atomic write) + `main_new.c`; regenerate any time
with `python3 patch_merge.py`. Top-level, `work-merge/`, `REPORT.md`,
`site/` untouched. Audio parked, untouched.

Build:
```
cd ~/workspace/holopress/work-merge2-vid
gcc -O3 -march=native -o hp9m holopress9.c -lm
```

## Configs (env-gated; explicit HP_/HP9_ env overrides preset)

| config | env | content |
|---|---|---|
| alpha | `HP_CONFIG=alpha` (= HP9_MOTION=1, TOPB=64, MINB=2) | alpha VJ clip: motion9 DP quad+rect tree, half-pel, merge MVs |
| grain | `HP_CONFIG=grain` (= grain.env: PRED=14 CALPHA=1 RATE=6 PREDC=1 XCTX=4 XFORMX=4 SIGN=5 RICE=1 FINE_X=2 TOPB=64 RC1=0.8 RC0=0.6 TILEPRED=32) | grain footage |
| grainvar | `HP_CONFIG=grainvar` (grain + HP_VARCTX=15) | grain footage, current best |
| default | (none) | v8-base defaults + stride/tr fixes |

Never-worse: `tournament.py IN W H OUT --configs default,alpha,grain,grainvar`
trial-encodes each config, decode+SHA-256 verifies each, keeps smallest.
Never worse than any config tried, by construction. Pick configs appropriate
to content (motion on grain-sized content is very slow). Motion9 + grain
extensions combined is unmeasured and refused by encoder and decoder
(tournament the configs instead) rather than silently misdecoded.

## Format

New streams: `HPV9` magic + hdr[4] (same packing, motion = hdr[2] bit31)
+ grain ext word [+ ext2 word iff VARCTX, flagged ext bit30]
[+ motion word iff HP9_MOTION]. Header cost vs lineage: grain/grainvar
same total header bytes as HPVG/HPV3; alpha motion +4 B (ext word);
default +4 B.

Decoder accepts old files:
- `HPV8` hp8/hp9 incl. motion — legacy semantics preserved exactly
  (old PREV-stride `py*W` and top-right sign reads in base paths;
  motion paths already used SW).
- `HPVG` work-grain streams.
- `HPV3` work-vid3 variance-context streams. Clean-reference ext2 bits
  are rejected with an error (see Dropped).
- Unknown magic rejected (hp9 decoder previously ignored magic).

## Measured (merged binary hp9m)

Full = whole named sequence; subset labeled. Reference sizes are the
lineage results being reproduced.

### Grain (full foot8 + subsets)
| material | config | bytes | lineage ref | verdict |
|---|---|---:|---:|---|
| foot8 2160x3840x8f FULL | grainvar | **57,946,080** | V3 57,946,080 | PASS, exact; -19.1% vs FFV1 71,639,232; enc/dec user 86.0/23.4s (V3 reported 101.2/33.7) |
| foot2 2160x3840x2f | grainvar | 14,769,752 | V3 14,769,752 | PASS, exact |
| crop4 1080x1920x4f | grain | 7,530,491 | hpG 7,530,491 | PASS, exact |
| crop4 | grainvar | 7,471,353 | V3 7,471,353 | PASS, exact; payload byte-identical to var15_crop4.hp8 after 28 B header |
| crop4 GOP1 (seekable) | grainvar | 7,536,018 | V3 7,536,018 | PASS, exact |
| alpha1 1920x1080x1f GOP1 control | grainvar | 350,683 | V3 350,683 | PASS, exact (-0.44% vs grain 352,225) |

Grain-config foot8 full was not re-encoded here (hpG 58,310,474 stands;
crop4 grain exact reproduction + old-stream decode below cover the port).
Tournament on crop2 (subset): default 4,334,972 / grain 3,800,775 /
grainvar 3,768,162, all PASS, winner grainvar.

### Alpha (subset only — 250f NOT re-run)
| material | config | bytes | lineage ref | verdict |
|---|---|---:|---:|---|
| alpha4 1920x1080x4f | alpha (motion) | 1,129,416 | hp9 1,129,412 | PASS; +4 B = ext header word, payload byte-identical to best4.hp9 after header |
| alpha4 | default | 1,147,703 | v8 1,147,901 | PASS; -198 B = grain tr/stride fixes |
| alpha2 tournament | default/alpha/grainvar | 580,661 / **578,182** / 712,219 | — | all PASS, winner alpha; grainvar +23% on alpha — never force, tournament |

Full alpha 250f headline remains hp9's measured 66,285,868 vs FFV1
79,409,634 (-16.5%). Merged binary on alpha4 produces identical motion
payload (+4 B header), so no size regression is expected at 250f, but
that is an inference from the subset, not a full re-measure — re-run
250f before quoting a merged-binary full-clip number.

### Old files decode with merged binary (SHA-256 PASS)
| stream | magic | bytes | vs |
|---|---|---:|---|
| work-merge/def4.hp8 | HPV8 default | 1,147,901 | alpha4 PASS |
| work-merge/best4.hp9 | HPV8 motion | 1,129,412 | alpha4 PASS |
| work-grain/hpGgrain_foot8.hp8 | HPVG grain | 58,310,474 | foot8 PASS |
| work-vid3/var15_crop4.hp8 | HPV3 var15 | 7,471,353 | crop4 PASS |

Note: `work-grain/hpG_gop1_crop4.hp8` (early partial, pre-final header)
fails under both hpG9 and hp9m — invalid lab artifact, not a compat break.
Combo refusal, unknown-magic refusal, and clean-ext2 refusal verified
(rc=1 with message).

## Merged
- hp9 base entire: motion9, speed opts (interleaved probs, always-inline
  bit/residual paths, bucket tables), RES-memset keyframe fix.
- Grain: fitted 8-tap PRED=14 (coeffs in keyframe prefix) + full predictor
  family/PREDC/PREDC2, XFORMX transforms (incl. G/R-G/B-R chain), XCTX
  cross-channel ctx, GCTX, XPRED, ADAPT rate offsets, FINE_X buckets,
  CALPHA const-alpha frame type, TILEPRED tile predictor select,
  FRAMESEL per-frame intra/inter trial, HP_RC0/RC1/SSTEP/CSTEP/RANGE/
  INTRABIAS base-search knobs, PREV-stride + tr-edge fixes (new streams).
- Variance contexts: set_var inlined, all VARCTX modes kept for HPV3
  compat, mode 15 is the grainvar preset. Context count unchanged
  (replacement, not addition). Grain ctx indices identical to lineage
  (stride algebra generalized: GDIM/VMUL/NZF), hence exact sizes above.
- FRAMESEL bugfix vs work-grain: intra trial now resets probs to match
  decoder keyframe state (grain trialled intra from persisted probs,
  which the decoder never reproduced). FRAMESEL sizes will differ from
  grain lab rows; it was net-worse there and stays env-only, off in presets.

## Dropped
- Clean-reference prediction (HP_CLEAN/CLEANINTRA/CLEANPRED/FITCLEAN):
  measured KILL in work-vid3, all forms. Not ported; HPV3 streams using
  it are refused explicitly. No kept streams used it.
- VARCTX screening modes other than 15 as presets (code kept for decode
  compat; only 15 recommended — thresholds tuned to grain config,
  FINE_X=2/NRB=8 assumed).
- Motion+grain combination: unmeasured, refused (see above). Future work
  if wanted: varctx/xctx in motion residual path + RD retune, measured
  against tournament winner, never forced.

## Reproduce
```
cd ~/workspace/holopress/work-merge2-vid
gcc -O3 -march=native -o hp9m holopress9.c -lm
python3 run.py crop4_grainvar ./hp9m ../work-grain/crop4.rgba 1080 1920 HP_CONFIG=grainvar
python3 run.py foot8_grainvar ./hp9m ../work-grain/foot8.rgba 2160 3840 HP_CONFIG=grainvar
python3 run.py alpha4_alpha   ./hp9m ../work-merge/alpha4.rgba 1920 1080 HP_CONFIG=alpha
python3 tournament.py ../work-grain/crop2.rgba 1080 1920 tourn_crop2.hp9 --configs default,grain,grainvar
```
Raw rows: `results.jsonl`. Kept streams: alpha4_*, crop4_*, alpha1_*,
tourn_* (foot8/foot2 streams deleted, reproducible above).
