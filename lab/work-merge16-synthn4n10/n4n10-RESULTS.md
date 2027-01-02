# HoloPress N4 + N10 gated trials (candidate only)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: REPORT.md,
mainline, site untouched, no install/push. Base = merge15
(`work-merge15/`, HP_MERGE15=1, hdr36, archive 32 items
4,344,545; merge14 4,345,848) copied pristine to
`work-n4n10/`; `patch_n4n10.py` + `./regen.sh` -> hp6n4n10
+ bmh (host compat binary here built -O1 under VM contention;
regen.sh is the canonical -O3 build; trial sizes are
build-flag-independent integer paths, bmh -O3).

Discovery-MI ranked trials (work-discovery-mi RESULTS,
REPORT 2027-01-01y): N4 normalized position (projected
+1.206%, retention 0.21) and N10 far-diagonal residual
(x+2,y-1) (+0.963%, retention 0.40), each separately and
combined, as gated archive trials vs merge14/merge15.

## Design

New format hdr37 + cfg13 byte after cfg12 (bit0=N4,
bit1=N10; decode ext7 rejects cfg13 outside 1..3; merge15
host/harness clean-reject hdr37, verified rc=1 on every
winner + synthetic). Four new mixer models 100-103
(BM_NM 100->104), literal stage except model 100:
- 100 N4: normpos16 (4x4 quadrant of x/W,y/H) x sc x ch
  x node, copy+lit+non stages (position composition);
- 101 N4xorientation: normpos x dir(W/N vs NW) x sc x ch;
- 102 N10: signed-mag bucket of residual at (x+2,y-1)
  (prev-row resrow, fallback NE residual at right edge)
  x sc x ch x node;
- 103 N10: mag(fdres) x mag(neres) x sc x ch.
`HP_N4N10=1|2|3` (N4|N10|both) implies HP_MERGE15=1
(explicit lane env wins). Gated trials after tempgen in
bitmix_encode3: 4 base cfgs = winner families
A tempgen-T8, D flatclose-screenshot, E flatclose-helix,
F flatclose-flat, exact abort vs min(incumbent,host
limit), min-selection never-worse; gate = completed
bitmix best (holes3/flatclose pattern).

Measurement = exact decomposition, not a re-run of all
merge15 trials: banked merge15 archive logs show the
bitmix best completes exactly on the 19 hdr35/36 items;
on the other 13 every bitmix trial exact-aborts
(best=NULL, merge12 gate) or the bitmix gate is go=0, so
added trials never run there and size/CPU are
merge15-exact. On gated items the incumbent is the
merge15 size and the trial loop (same cfgs, order,
tightening exact-abort limit) was measured via bmh
forced cfg + HP_BITMIX_LIMIT (`bench_trials.py`).
Winner files hostile-decoded (HP_N4N10=0 + full HOSTILE
env) SHA-256 exact; ties/gate-closed keep the banked
merge15 hostile PASS file. Enc CPU = banked merge15
enc_cpu + measured trial CPU; dec CPU = banked merge15
dec_cpu with win items replaced by measured hostile
decode CPU (cross-session, VM heavily contended by
parallel lanes; rusage CPU, sizes exact).

## Headline: combined -1,149 B archive, never-worse

Archive 32 items, SHA-256 hostile PASS (19/19 gated
measured per variant; 13 gate-closed banked):

| variant | size | vs merge15 4,344,545 | W/T/L vs15 | W/T/L vs14 4,345,848 | enc_cpu (trial) | dec_cpu |
|---|---:|---:|---|---|---:|---:|
| merge15 base | 4,344,545 | — | — | 7/25/0 | 2,450.03 | 67.33 |
| N4 (cfg13=1) | **4,343,989** | -556 (-0.013%) | 7/25/0 | 13/19/0 | 2,714.49 (+264.46, +10.8%) | 72.22 |
| N10 (cfg13=2) | **4,343,927** | -618 (-0.014%) | 9/23/0 | 11/21/0 | 2,711.12 (+261.09, +10.7%) | 72.34 |
| N4+N10 (cfg13=3) | **4,343,396** | **-1,149 (-0.026%)** | 9/23/0 | 14/18/0 | 2,716.00 (+265.98, +10.9%) | 72.90 |

Never-worse vs merge14 and merge15 in all three variants
(0 losses; min-selection + gate). Dec CPU +7-8% vs banked
merge15 is cross-session inflated: measured win-item
decode vs banked same-item decode = N4 45.26 vs 40.38,
N10 41.96 vs 36.95, combined 49.44 vs 43.88 (+12-14%
on win items, contention + 2-4 extra models; no
interleaved A/B run, stated). Enc trial CPU ~261-266
CPU-s per variant is the real price: 4 added trials on
19 gated items, exact-abort bounded.

Wins (merge15 -> variant, base cfg):
- N4: flat-logo-alpha-4 385,979->385,765 (-214, E),
  flat-art-1 310,625->310,436 (-189, F), helix
  54,978->54,913 (-65, E), flat-ui-12 -41 (A),
  flat-logo-10 -39 (E), curved -6 (E), flat-logo-7 -2 (D).
- N10: flat-art-1 310,625->310,050 (-575, F; the single
  biggest win, far-diagonal residual is real on flat
  art), flat-ui-12 -33 (A), cathedral five -1..-4 each
  (A/E), flat-logo-7 -1, alpha-4 -1.
- Combined: flat-art-1 310,625->309,880 (-745, F;
  near-additive), alpha-4 -214 (E, = N4 alone),
  flat-ui-12 -70 (A, additive), helix -67 (E),
  flat-logo-10 -39 (E), curved -8, flat-logo-7 -4,
  crypt -1, flat-logo-3 -1. Combined >= each alone on
  every win item except cathedral mandala/coffer/mirror
  (N10-only -4/-1/-1, combined ties: model dilution).
Cathedral six: N4 343,610, N10 343,673, combined
343,605 vs merge15 343,681. Holes: flat-art-1 combined
309,880 (fm4 310,913, -0.33%), screenshot 240,403
unchanged (no trial beat D incumbent), helix combined
54,911.

Read vs MI projection: realized -0.013/-0.014/-0.026%
archive vs projected +1.206/+0.963% — the calibrated
verdict in work-discovery-mi holds: ~98% of the proxy
gain was already banked by merge15 hosts / copy regime;
the residual is real but small, concentrated in
flat-art-1 (N10) and alpha-4/helix/ui (N4). Screenshot
and cathedral A-cfg items barely move. Joshua's
5-10%-better-on-all-fronts bar still NOT achieved.
Keep combined as candidate only if the +10.9% archive
enc CPU (4 trials) is acceptable for -0.026%; a
cheaper gate (e.g. F/E cfgs only, or flat-class scout)
would keep most of the win — not measured here.

## Compat / ASan

`compat_n4n10.py` **196/196 PASS** (`compat.log`):
synthetic 4 kinds x 3 sizes x 4 cfgs x cfg13 1/2/3
hdr37 hostile SHA-exact + merge15 harness clean-reject;
cfg13=0 byte-identical vs merge15 harness (48);
host plain + merge15 byte-identical vs merge15 host
(synthetic 96x80); host hdr37 hostile exact + merge15
host clean-reject; 200 trunc/bitflip mutations no crash.
ASan+UBSan (`asan_n4n10.py`, `asan.log`,
detect_leaks=0): 6 forced cfg13 encodes + hostile
decodes exact, 300 mutations, 0 sanitizer reports.
Host end-to-end HP_N4N10=3 archive smoke
(`host-smoke.log`): cathedral-nave-helix 54,911 hdr37
(n4n10 trial2/E wins, exactly the decomposition size),
hostile decode SHA-256 exact.

## Files / reproduce

- `patch_n4n10.py`, `regen.sh`, `bench_trials.py`,
  `compat_n4n10.py`, `asan_n4n10.py`, pristine merge15
  copies (`*.merge15.*`), `ref-merge15-archive.jsonl`,
  `ref-merge14-archive.jsonl`.
- Evidence: `trials.jsonl` (57 gated rows with per-trial
  sizes/CPU), `bench-trials.log`, `win-*.hp` (25 winner
  files), `compat.log`, `asan.log`, `host-smoke.log`.
- `./regen.sh`, then `python3 bench_trials.py 3`,
  `python3 compat_n4n10.py`,
  `gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o bmh-asan harness.c -lm && python3 asan_n4n10.py`.

Verdict: **keep combined (cfg13=3) as candidate** —
archive 4,343,396 (-1,149 vs merge15, -2,452 vs
merge14), never-worse 9/23/0, hostile SHA-exact,
at +266 enc CPU-s (+10.9%) and hdr37 format cost.
N4/N10 separately also never-worse (-556/-618).
Install/site/push = parent/Joshua go.
