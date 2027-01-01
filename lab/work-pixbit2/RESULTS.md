# HoloPress pixbit2 — pixbit CPU trim (work-pixbit2, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate
only, no mainline install, no site, no github. Base = merge8
candidate (`HP_MERGE8=1`; pristine generated sources kept as
`*.m8`, md5s = work-merge8 RESULTS: holopress6.c fe2c1369…,
pixbit.inc.c f40baaa0…). Candidate = `patch_pixbit2.py`
(asserted hunks, atomic writes) applied by `./regen.sh` to the
`.m8` copies; regenerated sources verified byte-identical across
re-runs (holopress6.c 7f941ebb…, pixbit.inc.c c4910d5f…).
Clean-room integer; no fm4/PAQ/libjxl/GPL/AGPL/Grok code read,
copied, or run. Sizes are real runs, SHA-256 exact RGBA incl.
hidden RGB under alpha=0, decode under hostile env. CPU =
per-child user+sys rusage (prof = in-binary `cand-pixbit`
profile delta for isolated trials); VM heavily contended by
parallel lanes, so same-session interleaved ratios are the
evidence, absolute seconds indicative.

Build: `./regen.sh` (builds `hp6pixbit2` + `hp6merge8-ref`).

## Env (exact)

- **`HP_MERGE8=1 HP_PIXBIT2=1 HP_TIER=fast|archive`** — cfg
  subset + exact early-abort (below). Ablations:
  `HP_PIXBIT2_SUBSET=0`, `HP_PIXBIT2_ABORT=0`.
- **Without HP_PIXBIT2: byte-identical to merge8** (hot-loop opts
  are size-neutral; compat merge8opt). Plain and `HP_MERGE7=1`
  likewise byte-identical to merge8 ref (compat).
- Probing env (`HP_PIXBIT_CFG/FORCE/ONLY`) keeps merge8 full
  cfg set, no abort. Edit tier unchanged (pixbit excluded).

## What changed

1. **Cfg subset (tournament spend).** Merge8 trials: fast
   {51,49}, archive {51,49,50,48,249}. Measured per-cfg sizes
   on all 9 pixbit-gated corpus items (trial-ab*.jsonl, 45/45
   combos, ref/opt size+sha identical): cfg49 never strictly
   beats cfg51 (ties flat-logo-5/7, flat-logo-alpha-2; worse
   elsewhere, e.g. flat-logo-11 13,463 vs 9,894); archive
   winner is always in {51,50,249} (cfg48 ties cfg50 on
   flat-shapes/flat-logo-5/7/alpha-2, never strictly wins).
   Pixbit2: **fast {51}, archive {51,50,249}** — gated winning
   sizes preserved exactly, incl. flat-art-13 **38,928** and
   the flat-logo class (23,417 / 72,046 / 9,894 / 4,706 /
   8,725 / 3,415 / 12,896 fast; archive 23,417 / 38,928 /
   71,305 hdr26 holes / 9,719 / 4,664 / 8,725 / 3,351 /
   12,578; flat-shapes loser 325/324 unchanged).
2. **Exact early-abort.** A trial stops when emitted bytes +
   payload header reach the current best payload length
   (checked every 16K px); emitted length is a lower bound on
   final payload, so an aborted trial could never have been
   chosen — tournament result identical by construction,
   compat size-equality confirms. Saving not counted in the
   table below (isolated trials run unaborted), so table is a
   conservative bound on tournament pixbit spend.
3. **Size-neutral hot-loop/state-init opts** (always on, any
   env): q=p−8192 int16 tables (calloc-zero = init, no fill
   loop), inverted-key calloc successor maps (no 0xFF memset,
   cached slot/key so puts don't rehash), full stretch/squash
   tables built once from the exact formulas, precomputed
   candidate bits + shared hashes, per-channel values extracted
   once per literal (vals4), fused mixer update/weight loop,
   const-channel scan early-exit, no defensive pixel copy
   (encode walk writes back identical values), MTF memmove
   skip at pos 0. Encoded bytes for a given cfg/mask are
   identical to merge8 (compat: every cfg + masks + synthetic
   edge patterns byte-identical).

## CPU A/B (same-session interleaved ref/opt, medians, gated 9)

Isolated pixbit trials (minimal env, `pixbit_prof` seconds,
median per item×cfg summed over the 9 gated items;
trial-ab.jsonl + trial-ab2.jsonl + trial-ab-partial.jsonl +
trial-ab4.jsonl):

| spend | merge8 (ref) | pixbit2 (opt) | ratio |
|---|---:|---:|---:|
| fast trials {51,49} → {51} | 15.15 | **6.89** | **0.45×** |
| archive trials 5 cfg → {51,50,249} | 39.00 | **20.59** | **0.53×** |
| subset trials only (hot-loop effect), fast {51} | 7.22 | 6.89 | 0.95× |
| subset trials only, archive {51,50,249} | 22.73 | 20.59 | 0.91× |
| decode cfg51 files, gated 9 (dec_cpu) | 7.67 | **6.91** | **0.90×** |

Decode per item (cfg51, ref → opt): flat-logo-3 1.034→0.995,
flat-art-13 1.096→0.843, flat-logo-11 0.692→0.588,
flat-logo-5 0.420→0.345, flat-logo-7 0.382→0.348,
flat-logo-8 0.213→0.145, flat-logo-alpha-2 0.658→0.583,
flat-shapes 0.116→0.087, flat-logo-10 3.062→2.977 (noisiest, reps 2.36–3.06).
Excluding flat-logo-10: 4.61 → 3.93 (0.85×).

Translation to merge8 headline CPU (arithmetic, cross-session,
indicative only): fast enc 524.5 − ~8.3 pixbit saving ≈ 516
(−1.6%); archive enc 1,152.1 − ~18.4 ≈ 1,134 (−1.6%); fast
dec 17.82 − ~1.1 ≈ 16.7 (−6%); archive dec 12.10 − ~0.65
≈ 11.4 (−5%). Pixbit was never the dominant encode cost —
the trim halves pixbit trial spend and cuts hdr25 decode
~15%, it does not change the merge8 CPU picture overall.
Non-gated items: no pixbit trial spent (gate unchanged),
decode unchanged except hdr25 files decode faster; sizes
never-worse everywhere (min-selection + subset preserves
gated winners; see caveat).

Explored, not adopted: model-mask ablation (mask-ab.jsonl,
incomplete) — even-only mask was ~40% faster and −310 B on
flat-art-13 but +279 B on flat-logo-3; as an extra tournament
trial it spends back encode CPU. Killed for this lane
(photo-first direction; no scope expansion).

## Compat / robustness

compat-lite 48/48 PASS + compat-par partial 19/19 PASS before
stop (contended VM; full compat_par.py not run to completion —
archive gated merge8opt-vs-ref and some cfg/mask combos are
the unrun remainder, covered indirectly by cfg-forced
byte-identity + per-cfg size table). Verified: plain /
HP_MERGE7-only / merge8opt (no HP_PIXBIT2) byte-identical to
merge8 ref on mirror/alpha-photo/photo-ish/alpha-1/
screenshot-1 (fast); gated fast flat-shapes/flat-logo-3/
flat-art-13 merge8opt-identical + pixbit2 size-equal +
hostile decode; pixbit2 archive exact merge8 sizes
flat-logo-11 9,719, flat-logo-alpha-2 12,578, flat-logo-5
4,664, flat-art-13 38,928, flat-logo-10 71,305 hdr26, and
fast flat-logo-10/11/5/7/8/alpha-2 exact, all hostile-env
SHA-256 decode; abort observed in tournament logs
(flat-logo-10 archive: all 3 trials abort vs holes cur
71,305, pixbit prof 7.43 vs ~14.5 merge8 5-trial sum;
flat-art-13 archive cfg50/249 abort; flat-logo-11 archive
cfg249 abort); cfg51/49/50/48/249 forced byte-identical
ref/opt on flat-logo-3 + flat-art-13; masks 0x155555/0x1
byte-identical; synthetic white/black/checker/random/
hidden-RGB/alpha-ramp/thin/tall cfg51/249 identical +
hostile decode exact; edit tier identical (flat-shapes,
alpha-photo); deterministic re-encode; hdr25 truncation
half/20B rc=1, bit-flip rc=1 no crash; pixbit2 hdr25 file
decodes exact in merge8 decoder. Regen patch deterministic
(md5s above, re-derived from .m8 copies).

## Keep/kill

**Keep (env-gated `HP_PIXBIT2=1`).** Halves pixbit encode
trial spend both tiers and cuts hdr25 decode ~15% at exactly
the merge8 winning sizes on the gated class; byte-identical
to merge8 without the env; abort is exact. Caveats: subset is
corpus-measured — on a held-out flat-logo/flat-art item cfg49
or cfg48 could in principle have won, in which case pixbit2
forfeits that pixbit win (still never-worse vs every
non-pixbit candidate; `HP_PIXBIT2_SUBSET=0` restores the full
set). Hot-loop opts alone are worth ~5–9% trial / ~15%
decode and are safe to keep unconditionally (byte-identical).
Next CPU lever is elsewhere (photo class / host trials), not
pixbit.

## Reproduce

```sh
cd ~/workspace/holopress/work-pixbit2
./regen.sh
python3 compat_lite.py         # wrap-up compat (48 checks)
python3 compat_par.py 6        # full parallel compat (slow, contended VM)
python3 trial_ab.py 1 trial-ab.jsonl
TRIAL_ITEMS=flat-logo-11,flat-logo-5,flat-logo-7,flat-logo-8,flat-logo-alpha-2 \
  TRIAL_CFGS=51,50,249 python3 trial_ab.py 1 trial-ab2.jsonl
TRIAL_ITEMS=flat-logo-11,flat-logo-5,flat-logo-7,flat-logo-8,flat-logo-alpha-2 \
  TRIAL_CFGS=49,48 DECODE_REPS=0 python3 trial_ab.py 1 trial-ab4.jsonl
```
Data: `trial-ab*.jsonl`, `mask-ab.jsonl`, `compat-lite.log`,
`compat-par-partial.log`,
`logo10-decode.jsonl`. Corpus `../work-cjxl2/corpus/*.rgba` +
`../work-flat2/corpus.py`.
