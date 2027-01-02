# HoloPress synthfeat gated trial (candidate only)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: REPORT.md,
mainline, site untouched, no install/push (parent merges).
Base = merge15 (`work-merge15/`, `HP_MERGE15=1`, archive
4,344,545, cathedral six 343,681) copied pristine to
`work-synthfeat/` (`holopress6.merge15.c` md5 8bd46b69…,
`bitmix.merge15.inc.c` 5175609f…); `patch_synthfeat.py` +
`./regen.sh` → `hp6synthfeat` + `bmh` (patched md5
holopress6.c fcc0c58d…, bitmix.inc.c ac9ffe07…, harness.c
eaf06d7b…). Refs `hp6merge15-ref`/`bmhmerge15-ref` are the
pristine merge15 binaries copied with the base (regen rebuilds
them only if missing).

Question (round 2027-01-01y / work-discovery-synth KEEP):
does the cathedral med3+prevres synthesized program buy
anything as a feature inside cath/bitmix, tournament bytes as
gate? Answer: **yes, small — cathedral six −804 B (−0.234%),
archive −804 B (−0.019%), 6W/26T/0L vs merge15, never-worse
by min-selection.** The prevres scaling carries it; the med3
ch0 program alone hurts in bitmix's transformed-channel space
(screen below).

## Implementation (hdr37 / cfg13, bitmix only)

New format hdr37 = bitmix ext7 with a cfg13 byte after cfg12;
merge15 decoder clean-rejects it (compat-verified, both
harness and host). `HP_SYNTHFEAT=1` implies `HP_MERGE15=1`;
explicit lane env wins. Plain/merge15 paths byte-identical
(archive 26/32 file_sha-identical vs merge15; compat
flat-shapes byte-identical).

Program in bitmix transformed-channel space (ch = bitmix
channel index; winning cathedral cfgs are xf1, order
0,1,2,3; prevres = previous decoded channel actual−MED,
westres = same-channel W actual−MED, leaves vs MED,
borders x<2|y<2|x=w−1 corr=0, arithmetic/floor shifts as in
synth.py):

```
ch0 med3(med3(med3(eN,dWW,gNE),med3(gW,gN,-westres),eN),eN+dNN,eW)
ch1 avg(prevres,prevres>>1)   # 3/4 prevres
ch2 (prevres-(prevres>>2))>>1 # 3/8 prevres
ch3 0
```

cfg13 modes screened: 1 synth corr replaces MED base (OLS
taps/act vs synth med), 2 synth pred replaces final pred,
3 corr added to final pred, 4/5 hand-simple
med3(eW+dWW,eN+dNN,0)+prevres as 1/2, 6 ch0-only MED-base,
7 prevres-only MED-base, 9 blend final pred with synth pred
`(pred+med+corr)>>1`, 11 synth residual as source feature
(candres[7]/src_ind slot, pred unchanged). Actual−MED rows
(`medresrow`) allocated only when cfg13≠0.

Gated trials (archive bitmix tournament, after tempgen
trials, exact abort vs incumbent/host limit, min-selection):
gate = completed best hdr≥35 and 0.30 ≤ best_len/n ≤ 0.60
B/px (shader band; in archive exactly cathedral six — next
hdr36 item flat-art-1 is 0.213 B/px, alpha-cathedral's
winner is hdr19 cath, not bitmix, so it never gates).
Trials, in order:

1. A9: T8+cfg12=59 (13,15,255,0,201,66,42,239,241,27,0,59) cfg13=9
2. C9: helix/curved base (13,15,191,64,73,226,42,155,241,31,61,27) cfg13=9
3. A7: T8+cfg12=59 cfg13=7

## Headline: archive 32, SHA-256 hostile decode 32/32

Full bench (`bench.py synthfeat-archive archive 4`, HOSTILE
incl. `HP_SYNTHFEAT=0`, per-child rusage CPU; VM heavily
contended, one alpha-2 encode SIGKILLed by global OOM at
jobs=4 and the 7200 s timeout cut the run at 22/32 — resumed
jobs=3 for the remaining 10 + alpha-2 rerun, 11/11 PASS,
rows merged in `archive.jsonl`; `archive-part1.jsonl` +
`archive-resume.jsonl` kept):

| | synthfeat | merge15 | merge14 |
|---|---:|---:|---:|
| archive 32 size | **4,343,741** | 4,344,545 | 4,345,848 |
| Δ | — | **−804 (−0.019%)** | −2,107 (−0.048%) |
| W/T/L | — | **6/26/0** | 9/23/0 |
| identical file_sha | — | 26/32 | 23/32 |
| enc_cpu (cross-session) | 2,577.86 | 2,450.03 | 2,406.21 |
| dec_cpu (cross-session) | 71.70 | 67.33 | 67.23 |
| cathedral six | **342,877** | 343,681 | 344,380 |
| cathedral enc_cpu | 381.74 | 332.81 | 320.71 |
| cathedral dec_cpu | 9.42 | 8.13 | 8.28 |
| max RSS KB | 837,004 | 836,704 | 838,216 |

Cathedral per item (all hdr37, hostile SHA PASS):
deco 63,170→**62,977** (−193, trial0 A9), coffer
57,397→**57,270** (−127, A9), crypt 57,343→**57,249**
(−94, trial2 A7; A9 was 57,312), curved 59,151→**59,004**
(−147, trial1 C9), helix 54,978→**54,864** (−114, C9),
mirror 51,642→**51,513** (−129, A9). Holes unchanged:
flat-art-1 310,625 hdr36, screenshot-1 240,403 hdr36;
helix hole improves to 54,864.

CPU price, stated honestly: attributable encode cost is the
cathedral delta, **+48.93 CPU-s (+14.7% cathedral encode,
≈+2.0% archive-equivalent)** for 3 gated trials × 6 items
(exact abort cuts the losers; trial1 aborts on the four A9
items, trial0/2 abort on curved/helix). The archive-total
enc_cpu delta (+127.83) overstates it — gate-off items are
byte-identical, their CPU delta is cross-session contention
noise. Decode: cathedral dec_cpu +1.29 cross-session
(screen forced-cfg dec ≈1.43→1.54 s/item A0→A9); synth
decode adds corr + medres-row work per literal channel.
Fast tier untouched (no fast bench; gate is archive-bitmix
only, fast = merge15 hdr33 by construction).

## Screen (forced cfg, cathedral six, `screen.py`)

Bases A=T8+59, B=T7+27, C=helix-fc, D=T6+59; sizes are
cathedral-six totals, all SHA-exact (`screen1/2.jsonl`):

| base/mode | size | vs base0 |
|---|---:|---:|
| A0 | 345,242 | — |
| A1 synth MED-base | 344,815 | −427 |
| A2 synth final | 344,782 | −460 |
| A3 corr added | 344,986 | −256 |
| A4 hand MED-base | 344,857 | −385 |
| A5 hand final | 344,791 | −451 |
| A6 ch0-only | 345,809 | **+567** |
| A7 prevres-only | 344,581 | −661 |
| A9 blend | **344,540** | **−702** |
| A11 source feature | 345,155 | −87 |
| C0 | 349,506 | — |
| C1 | 348,995 | −511 |
| C2 | 349,101 | −405 |
| C7 | 348,890 | −616 |
| C9 | **348,566** | **−940** |
| C11 | 349,426 | −80 |
| B0 / B9 | 464,913 / 445,010 | lit base hopeless on cathedral |
| D0 / D9 | 351,218 / 350,417 | −801, still loses to A/C winners |

Mechanism read: in raw RGB the synth program beat LS-lite
by 18% (discovery lane); inside bitmix the OLS taps already
include prevres (olsx tap8) and the mixer contexts already
see prevres/west/north residuals, so most of that pool is
banked. What remains is the conditional-median flavor:
blending the OLS/bias pred with the synth pred (mode9)
beats either alone, and prevres-only (mode7) beats the full
program as MED-base (mode1) because the med3 ch0 tree —
fit on raw R — hurts on xf1's t channel (mode6 +567).
Source-feature mode11 is near-neutral (−87/−80): the
src_ind slot was already earning its keep. Per-item best of
{A9,C9,A7} = archive result exactly (screen = tournament).

## Compat / ASan

`compat_synthfeat.py` **48/48 PASS** (`compat.log`):
merge15 byte-identical flat-shapes + hostile decode; hdr37
modes 1,2,3,4,5,6,7,9,11 forced on helix SHA-exact,
merge15 harness+host clean-reject rc=1; 30 hdr37
mutations/truncations no crash; cfg13=0/12/200 reject;
synthetic 1×1/3×3/17×9/64×64/33×65 (flat/rand/grad/alpha)
modes 1/2/11 exact.
ASan+UBSan (`bmh-asan`, detect_leaks=0, `asan.log`): modes
9/7/1/11 helix encode+decode SHA-exact, 30 mutations/
truncations, 0 sanitizer reports, bad=0.

## Verdict / next

KEEP as gated candidate for next merge: −804 B archive,
cathedral −0.234%, never-worse, at +14.7% cathedral encode
(3 trials; dropping A7 saves ~1/3 of that for −63 B on
crypt only — CPU call is Joshua's/parent's). It does not
move the 5–10%-all-fronts bar (archive −0.019%); the
discovery-lane 18% was vs a lean predictor, and bitmix had
already banked most of it. Untested: raw-RGB-space synth
(xf2/order problem), alpha-cathedral (cath host, gate
excludes), blend weight ≠ 1/2, prevres scalings refit in
transformed space.

## Files / reproduce

- `patch_synthfeat.py`, `regen.sh`, `screen.py`
  (`screen1/2.jsonl/.log`), `bench.py`, `compare.py`
  (`compare.log`), `compat_synthfeat.py` (`compat.log`),
  `archive.jsonl` (+ part1/resume), `ref-merge15/14-archive.jsonl`.
- `./regen.sh` then
  `timeout 10000 python3 bench.py synthfeat-archive archive 3 archive.jsonl`
  (jobs=3: jobs=4 OOM-killed alpha-2 under contention),
  `python3 compare.py`, `python3 compat_synthfeat.py`,
  `python3 screen.py screen.jsonl A:0,1,2,7,9,11 C:0,9`.
