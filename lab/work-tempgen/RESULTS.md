# HoloPress lane — tempgen: temperature generalization (candidate only)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: REPORT.md,
mainline, site untouched, no install/push (parent merges).
Base = flatclose (`work-flatclose/`, archive 4,345,848), copied
to `work-tempgen/` (regen md5-stable: holopress6.c 83492a7a…,
bitmix.inc.c 3642f999…, harness.c 80c69540… = flatclose lane).
`patch_tempgen.py` on pristine flatclose copies
(`*.flatclose.*`) via `./regen-tempgen.sh` → `hp6tempgen` +
`bmh-tempgen`, refs `hp6flatclose-ref` + `bmh-flatclose-ref`.
Patched md5: holopress6.c e0c93aa9…, bitmix.inc.c eb6c5f78…,
harness.c unchanged. No format change: new trials use existing
hdr36 cfg12 bits; flatclose decoder decodes them (compat).

## Answer: temp alone does NOT generalize; temp+APM-off+clamp does

Temperature bit alone (cfg12 bit4, logit×38/64) added to every
existing merge13/flatclose archive bitmix trial that lacked it
(T0–T9 + H2; H0/H1+temp already exist as flatclose F0/F1),
forced-trial screened on cathedral six, photo-ish, alpha-photo,
alpha-cathedral, footage-3, flat-art-13, flat-logo-11,
flat-ui-12 (143 trials, NODEC): **0 wins**. Best temp trial vs
flatclose incumbent: coffer +54, logo-11 +50, mirror +81,
art-13 +140, crypt +206, deco +244, ui-12 +616, curved +838,
helix +892; photo/alpha/footage +9.6…+24.6% (bitmix already
loses those classes to host candidates; gate skips them).
Paired base-vs-temp controls (49 pairs): temperature hurts
48/49, median +0.63%, range −0.04…+2.39% (only photo-ish T7
−48, still +15,126 vs host). Hdr36 controls (screenshot,
flat-art-1, flat-logo-5 × T5/T6/T7/T8/T9/H2+temp): 0 wins,
best +97 (logo-5) / +2,655 (screenshot) / +4,607 (flat).
So a temperature-only trial set shrinks the archive by
**exactly 0** — the flatclose wins were not temperature alone:
every flatclose winning cfg also had APM-off + clamp×2.

Interaction screen (T6/T8 × cfg12 {11 APMoff+clamp, 19
APMoff+temp, 27 APMoff+clamp+temp}, then c27 for all other
trial cfgs, T8 cfg12 neighbours {25,26,31,59,91,155,255},
lit-cfg stack neighbours + controls; 54+160+46 trials):
temperature helps once APM is off and clamp is on, and the
OLS-shift bit (cfg12=59) helps the cathedral/ui cfg further.
Winning forced trials vs flatclose incumbent:

| item | incumbent | winning trial | size | Δ |
|---|---|---|---|---|
| flat-art-13 | 32,726 hdr35 | T7+cfg12=27 | 32,284 | −442 |
| cathedral-nave-mirror | 51,855 hdr32 | T8+cfg12=59 | 51,642 | −213 |
| cathedral-nave-coffer | 57,583 hdr32 | T8+cfg12=59 | 57,397 | −186 |
| cathedral-deco-mandala | 63,336 hdr32 | T8+cfg12=59 | 63,170 | −166 |
| flat-ui-12 | 74,976 hdr32 | T8+cfg12=59 | 74,834 | −142 |
| cathedral-nave-crypt | 57,477 hdr32 | T8+cfg12=59 | 57,343 | −134 |
| flat-logo-11 | 7,925 hdr32 | T6+cfg12=59 | 7,905 | −20 |

No win: curved (best T6+c59 +71), helix (+442), screenshot,
flat-art-1, flat-logo-5, photo, alpha, footage (controls
+0.6…+24% vs incumbent). Component check on T8/cathedral:
c11 (APMoff+clamp, no temp) −36…+73, c19 (APMoff+temp, no
clamp) −34…+136, c27 −116…−193, c59 −134…−213 — temp,
APM-off and clamp each needed; OLS bit adds −13…−174
(ui c27 +32 → c59 −142). T8+c255 (all bits) is better on
crypt/mirror (−237/−225) but worse on ui (+195); not shipped
(one T8 trial, c59, chosen on aggregate). Art-13: T7+c11
−345 → c27 −442 (temp adds −97 there), c59 −337.

## Candidate trial set + archive headline

`HP_TEMPGEN=1` (implies flatclose) adds 3 archive trials after
the flatclose trials — T8+cfg12=59, T7+cfg12=27, T6+cfg12=59 —
exact abort vs min(best, host_limit), min-selection
never-worse, gate: completed bitmix best with best_hdr≠36
(temperature not yet on the incumbent; 8 of 32 archive items:
cathedral deco/coffer/crypt/curved/mirror, art-13, logo-11,
ui-12; the 11 hdr36 items and 13 host-won/gate-skipped items
are untouched by construction).

Archive bench (`archive-gated8.jsonl`, hostile-env SHA-256
decode; remaining 24 items unchanged by gate construction —
11 hdr36 best_hdr=36 skip, 13 bitmix best=NULL/gate-go=0
skip, per flatclose lane log — with 6/24 spot-benched
size+file_sha identical PASS in `archive-rest-spot.jsonl`;
full-32 bench not run under VM CPU-quota contention).
Gated-8 exact: 405,029 → 403,726
(−1,303), 7W/1T/0L, 8/8 PASS, sizes exactly as screened;
curved ties at 59,151 hdr35. Archive total 4,345,848 →
**4,344,545 (−1,303, −0.030%, 7W/25T/0L)**, cathedral six
344,380 → 343,681 (−699). Enc CPU (per-child rusage;
flatclose CPU from its lane jsonl, cross-session, VM
contended — sizes exact, CPU indicative): gated-8
776.7 → 839.6 (+62.9; ui-12 +29.7 of it), i.e. +2.3% on
flatclose archive enc_cpu 2,713.9 — not the +12% flatclose
paid. Gated-8 dec_cpu 22.87 → 22.73 (flat).

Overfit check: trial cfgs are the existing winner cfgs for
their classes (T8 cathedral/ui, T7 screenshot-family/art-13,
T6 logo/helix-family), cfg12=59/27 is one common bit stack,
not per-item tuned (c255/c25/c26/c31 neighbours screened and
rejected on aggregate); wins are broad (7 items, 4 classes)
but small (−0.03% archive). Joshua's 5–10%-better-on-all-
fronts bar still NOT achieved. Fast tier unchanged (same
archive-only gate as flatclose; byte-identical spot in compat).

## Compat / exact decode

`compat_tempgen.py` **21/21 PASS** (`compat.log`):
tempgen-off archive byte-identical vs flatclose ref
(flat-shapes, mirror), HP_TEMPGEN=0 = flatclose, fast
byte-identical spot, tempgen-on mirror 51,642 / logo-11
7,905 hdr36 hostile-exact and flatclose-decoder exact (no
format change), forced T8+c59/T7+c27/T6+c59 exact screen
sizes (mirror/deco/ui/art-13/logo-11) decode exact under
flatclose harness, trunc/bitflip no-crash.

Screening rows are NODEC size-only unless PASS; headline
sizes are hostile-env SHA-256 decode PASS in the archive
bench + compat forced trials. Total forced screens: 470
trials (143 temp + 49 paired base + 18 hdr36 controls +
54 interaction + 160 stage3 + 46 stage4), evidence
`screen-*.jsonl` + `screen-*.log`.

## Files / reproduce

- `patch_tempgen.py`, `regen-tempgen.sh`, `trials.py`,
  `run_screen.py`, `run_apmoff.py`, `run_stage3.py`,
  `run_stage4.py`, `analyze.py`, `compat_tempgen.py`,
  `bench.py` (tempgen/flatcloseref variants added).
- `./regen-tempgen.sh` then `python3 compat_tempgen.py`,
  `timeout 7200 python3 bench.py tempgen-archive archive 3 archive-tempgen.jsonl`
  (run here as gated-8 + rest spot under VM contention).
- Evidence: `archive-gated8.jsonl`, `archive-rest-spot.jsonl`,
  `archive-spot.jsonl`, `archive-flatclose.jsonl`
  (flatclose lane copy), `screen-temp/base/ctrl36/apmoff/
  stage3/stage4.jsonl`, `compat.log`, `bench-gated8.log`, `bench-rest-spot.log`,
  `flatclose-RESULTS.md` (base lane copy).

Verdict: **keep as candidate** — temperature alone generalizes
nowhere (0/143, archive Δ0); temperature+APM-off+clamp(+OLS)
trial set shrinks archive by 1,303 B never-worse at +2.3%
enc CPU cross-session. Install/site/push = parent/Joshua go.
