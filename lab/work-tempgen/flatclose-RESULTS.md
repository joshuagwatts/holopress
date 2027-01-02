# HoloPress lane A — flatclose (candidate only)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: REPORT.md,
mainline, site untouched, no install/push (parent merges).
Base = merge13 (`work-merge13/`, archive 4,352,335), copied to
`work-flatclose/`; `patch_flatclose.py` on pristine merge13
copies (`holopress6.merge13.c` md5 35878d9b…,
`bitmix.merge13.inc.c` md5 888fd2cb…, = merge13 RESULTS) via
`./regen.sh` (md5-stable on rerun) → `hp6flatclose` + `bmh`,
refs `hp6merge13-ref` + `bmh13-ref`. Patched md5:
holopress6.c 83492a7a…, bitmix.inc.c 3642f999…,
harness.c 80c69540…

## Headline: flat-art-1 hole CLOSED, archive −0.149%

Archive tier, `HP_FLATCLOSE=1` (implies merge13), 3 added
tournament trials only, exact abort vs incumbent/host limit,
min-selection never-worse. Full archive-32 bench
(`archive.jsonl`), SHA-256 hostile-env decode 32/32 PASS:

| item | merge13 | flatclose | Δ | fm4 | vs fm4 |
|---|---|---|---|---|---|
| flat-art-1 | 312,700 | **310,625** | −2,075 | 310,913 | **−288 / −0.09% CLOSED** (was +0.57%) |
| screenshot-1 | 240,918 | **240,403** | −515 | 242,698 | −0.95% (was −0.73%) |
| cathedral-nave-helix | 55,054 | **54,978** | −76 | 55,135 | −0.28% (was −0.15%) |
| archive 32 total | 4,352,335 | **4,345,848** | **−6,487 / −0.149%** | — | 11W/21T/0L |
| cathedral six | 344,456 | 344,380 | −76 | 384,803 | −10.51% |

All three fm4 archive holes now closed. Wins beyond holes
(all hdr36): flat-logo-alpha-4 −2,578, flat-logo-10 −710,
flat-logo-alpha-2 −202, flat-logo-3 −193, flat-logo-5 −83,
flat-logo-8 −30, flat-shapes −15, flat-logo-7 −10. 21 ties,
0 losses — never-worse held on the corpus.

CPU (per-child rusage user+sys; merge13 CPU from its lane
jsonl, cross-session, VM contended — sizes/file_sha exact,
CPU ratios indicative): archive enc_cpu 2,422.9 → **2,713.9
(+291.0, +12.0%)**, dec_cpu 83.3 → 84.5 (+1.4%). Per-hole
archive enc_cpu: flat 206.2→240.6, screenshot 197.9→233.8,
helix 65.4→71.9 (3 added abort-bounded trials; forced-trial
enc_cpu flat 10.1 / scr 9.5 / helix 2.0). Max RSS 836,644 KB.
Fast tier unchanged: spot flat-shapes/helix/flat-art-13/
flat-logo-5 size + file_sha identical to merge13 fast 4/4
(`fast-spot.jsonl`).

## The lever: logit temperature (mixer was overconfident)

Screening path (forced trials, NODEC unless PASS noted;
flat winner cfg `2,15,253,0,9,64,36,159,248,191,29,7`
= 312,700 reproduced exact):

1. **APM-off variants of merge12 trials** (80 screens):
   best t9 (fh-xf2) + cfg11=29 + cfg12=7 = 312,978; no
   merge12 trial + APM-off reaches the holes3 flat stack.
2. **Winner 1-field neighbors** (61): cfg12=13 (APM2-on +
   clamp×2 + hash-rate−1) −131 → 312,569; cfg11 copy-ext
   off −29; cfg10 copy84-87 off −14; predmodes, copy
   order/ctx, adaptprof, cfg10/cfg11 toggles all worse/tie.
   Stack cfg12=13+cfg11=21 = 312,481.
3. **Exp surface** (~150 screens, env-gated `patch_exp*.py`):
   bias729 bsh/clamp inert on flat (bsh≥8 identical, bsh7
   +38); OLS acc shift 9/10 −100/−167; smap−1 −38;
   hash-all/subset x2 +244/+4; wshift per class, weight
   clamp, init scale, succ depth, chorder perms, table
   rates, grad-coarse, wctx-eqbits all worse/tie. APM2
   benefit is lit-stages only (−134 alone); APM rates are
   cliffs (lit rate 4 best, 5:+241, 6:+1,264, 8:+10,443;
   nonlit 10 best, 8:+12,050 — overfit-prone, not used).
   APM2 lit ctx +prev-hit class −168; finer stage/ch/eq/
   grad ctx worse. Weight-decay −719 was an asymmetric-
   shift artifact (identical all k≥13: negative weights
   +1/update), hurt at optimum — dropped.
4. **Logit temperature** `logit *= 38/64` before squash:
   smooth curve on flat stack (60/64:−255, 56:−481,
   52:−682, 48:−853, 44:−25 vs fm4 in combo, 40:−32,
   38:−288 final stack, 36:−270, 34:−199) and generalizes
   on other winners' cfgs: screenshot temp38 −515
   (curve 30:−487, 34:−518, 38:−515, 42:−484, 46:−426),
   helix temp38 −76 (34:−35, 42:−95, 46:−101). One common
   constant 38/64 ≈ 0.59, not per-item tuned.
5. **Final flat stack**: cfg12=15 (APM both-off + clamp×2 +
   hash-rate−1; APM-ctx/only-lit parts become inert and
   were dropped) + cfg11=29 + temperature 38/64 + OLS acc
   shift 10 + smap−1 + copy wctx `896+cstage*8+actbk`
   = **310,625**. Component ablation at temp40 stack:
   OLS −151, copy-wctx −154, smap −34, temperature is the
   bulk (−706 alone on that cfg: 310,994). Interactions
   flip vs pre-temperature stack (cfg11 copy-ext off was
   −29, now on is −74; cfg12=13 was best, now 15) —
   re-swept under temperature, not assumed.

## Signaling: hdr36 / cfg12 bits4-7 (renumber risk)

New env-gated format, archive only, only emitted when a
flatclose trial wins (or forced): **hdr36** = hdr35 payload
layout, cfg12 bits4-7: bit4 temperature 38/64, bit5 OLS
acc shift 10, bit6 smap−1, bit7 copy-wctx-act. Merge13
decoder clean-rejects hdr36 (host `hdr[3]>35`, harness
range; verified rc=1, no output). New decoder rejects
cfg12 bits4-7 under hdr35, hdr36 without them, hdr37.
**Renumber risk:** concurrent lanes may also claim hdr36 —
renumber on merge if needed. cfg12 bits4-7 = 0 paths are
merge13 byte-identical (compat below); lite/fast forces
cfg12=0, hdr33 unchanged.

Added trials (`HP_FLATCLOSE=1` only, after holes3 trials,
gate: only refine a completed merge12/holes3 best; exact
abort vs min(best, host_limit); flat last, catastrophic
off-class):
- screenshot `0,207,255,0,9,160,42,143,40,18,1,26`
  (holes3 scr cfg + temperature bit)
- helix `13,15,191,64,73,226,42,155,241,31,61,27`
  (holes3 helix cfg + temperature bit)
- flat `2,15,253,0,9,64,36,159,248,191,29,255`
  (xf2, actsplit, ord4, cfg10=191, hash-x4+ext28,
  APM-both-off, hash-rate−1, clamp×2, all flatclose bits)

Exact trim in engine (unconditional, byte-identical every
config): skip APM table updates when that APM is off
(tables never read while off).

## Controls / overfit check (forced trials, NODEC, `controls.jsonl`)

Flat trial cfg+bits forced off-class vs merge13 archive
size: flat-art-13 53,888 vs 32,726; flat-ui-12 90,057 vs
74,976; mirror 74,321 vs 51,855; curved 80,770 vs 59,151;
flat-logo-10 76,299 vs 67,991; photo-ish 159,484 vs
116,642 — catastrophic off-class (fh-xf2 precedent), kept
last, abort-protected; tournament min-selection protects
size everywhere, CPU is the price (+12.0% archive enc).
Temperature alone generalizes (screenshot/helix above;
logo class wins in bench via scr/helix temp trials).
OLS/smap/wctx bits do not generalize as a bundle
(screenshot mini +861, helix mini +48 vs base) — they are
signaled separately and only bundled in the flat trial.
Overfit risk: temperature constant chosen on flat +
screenshot + helix curves (all smooth, common optimum
34–42/64); flat margin −288 (0.09%) is thin but the
archive win is broad (11W/0L, logo class). Joshua's
5–10%-better-on-all-fronts bar still NOT achieved (flat
−0.09% vs fm4; fast decode price unchanged from merge13).

## Compat / ASan

`compat_fc.py` **25/25 PASS** (`compat.log`): flatclose-off
archive/fast byte-identical vs merge13 ref (flat-shapes,
helix; APM-skip exactness), HP_FLATCLOSE=0 = merge13,
hdr36 forced trials exact sizes 310,625 / 240,403 /
54,978, hostile-env SHA-256 exact, merge13 harness + host
clean-reject rc=1, trunc/bitflip no-crash, hdr35+fcbits /
hdr36-no-bits / hdr37 rejects. Plain-tier helix is
nondeterministic in merge13 ref itself (same size 64,182,
sha varies run-to-run; verified) — checked size-eq +
decode-exact instead of byte-identity there.
`asan_fc.py` (ASan+UBSan, detect_leaks=0, `asan.log`):
3 hdr36 cfgs encode + hostile decode exact, 180 mutations,
0 sanitizer reports. Archive bench hostile decode 32/32.

## Files / reproduce

- `patch_flatclose.py`, `regen.sh` (regen-merge13.sh = old
  merge13 regen, kept), `bench.py` (flatclose/merge13/
  merge13ref variants), `compat_fc.py`, `asan_fc.py`,
  `sweep.py` + `gen_specs.py` / `exp*_run.py` /
  `patch_exp*.py` (screening surfaces, env-gated, not
  shipped format).
- `./regen.sh` then
  `timeout 7200 python3 bench.py flatclose-archive archive 4 archive.jsonl`,
  `python3 compat_fc.py`,
  `gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o bmh-asan harness.c -lm && python3 asan_fc.py`.
- Evidence: `archive.jsonl` (32), `archive-merge13.jsonl`,
  `fast-spot.jsonl`, `controls.jsonl`, `verify-forced.jsonl`,
  `screen-*.jsonl` + `sweep-*.log` / `exp*.log`,
  `compat.log`, `asan.log`, `bench-archive.log`.
  Screening rows NODEC size-only unless PASS; headline
  numbers hostile-decode PASS.

Verdict: **keep as candidate** — flat-art-1 +0.57% →
−0.09% vs fm4 (last archive hole closed), archive
−6,487 (−0.149%) never-worse 11W/21T/0L at +12.0% enc
CPU cross-session, dec +1.4%; fast byte-identical spot.
Install/site/push = parent/Joshua go.
