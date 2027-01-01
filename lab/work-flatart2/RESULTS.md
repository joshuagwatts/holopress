# HoloPress flat-art lane 2 (work-flatart2) — bias729 added trials + xf diversity

Creator: Joshua Garrett Watts / Holowatts. Candidate only: no
mainline install, no site, no github push (coordinator does).
Base = merge11 (`work-merge11`, archive 4,370,569, flat-art-1
319,027 hdr32, +2.61% vs fm4 310,913; its RESULTS kept as
`RESULTS-merge11-copy.md`). Work only in this dir;
merge11/mainline/site untouched. Clean-room fixed-point; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Change = trial-list only
(`patch_flatart2.py` on merge11 `bitmix.inc.c` md5 bcfd6ebb… →
ab00f4ad…; `bitmix.merge11.inc.c` kept pristine). No format
change: hdr31/32 + cfg10 already signal everything; decoder
unchanged; merge11 decoder reads fa2 files (compat below).
Binaries `hp6fa2` (host) + `bmhfa2` (harness).

## Headline (holes+controls, 10 items, hostile SHA-256 exact)

Bitmix tournament (9 trials = merge11 5 + 4 added, exact abort,
`tourn.jsonl`, **10/10 PASS** hostile-env decode) vs merge11
archive sizes; host-min = min(merge11 archive, fa2 tournament)
(photo-ish archive winner is non-bitmix hdr22, so host-min ties):

| item | merge11 | fa2 tourn | Δ host-min | enc_cpu | dec_cpu |
|---|---:|---:|---:|---:|---:|
| flat-art-1 | 319,027 | **315,878** hdr32 | **−3,149** | 169.7 | 21.4 |
| screenshot-1 | 243,426 | 243,426 hdr31 | 0 | 191.0 | 20.6 |
| cathedral-nave-helix | 55,781 | **55,537** hdr32 | **−244** | 34.9 | 3.5 |
| flat-art-13 | 33,041 | **32,752** hdr32 | **−289** | 34.3 | 3.8 |
| flat-ui-12 | 76,018 | **75,443** hdr32 | **−575** | 115.6 | 12.5 |
| cathedral-nave-mirror | 52,188 | **52,076** hdr32 | **−112** | 35.2 | 4.1 |
| cathedral-nave-curved | 59,803 | **59,498** hdr32 | **−305** | 36.2 | 3.7 |
| flat-logo-10 | 68,964 | **68,865** hdr32 | **−99** | 94.2 | 11.0 |
| flat-shapes | 206 | 206 hdr31 | 0 | 3.3 | 0.4 |
| photo-ish | 116,642 | 131,812 hdr32 | 0 (host) | 95.4 | 9.6 |
| **sum** | **1,025,096** | 1,035,493 | **1,020,323 (−4,773, −0.47%)** | 809.8 | 90.7 |

7W/3T/0L host-min. Never-worse vs merge11 archive by
construction in host tournament (added trials only, min +
exact abort); measured never-worse on these 10. Full archive-32
NOT run (CPU, below); other 22 items unmeasured — if none wins,
archive would be 4,370,569−4,773=4,365,796 (projection, not a
measurement). Holes vs fm4: flat-art-1 **315,878 (+1.60%**,
was +2.61%), screenshot 243,426 (+0.30%, fm4 242,698),
helix 55,537 (+0.73%, fm4 55,135, was +1.17%). 5–10% better
on all fronts NOT achieved.

CPU is the cost: fa2 bitmix-tournament enc_cpu 809.8 on these
10 vs merge11 **host-archive total** 1,000.6 for the same 10
(all candidates, `archive.jsonl`) — i.e. bitmix alone now
approaches the whole merge11 host bill; per-item flat 169.7 /
screenshot 191.0 bitmix-only vs merge11 host 166.5 / 158.8.
9 trials, exact abort is row-granular and several trials run
near-best to completion. Decode dec_cpu 90.7 vs merge11 host
72.1 on these 10 (winning cfg10 trials decode slower).
Coordinator gate decision needed (scout-gate added trials, or
accept archive CPU for −0.47% on this subset).

## Added trials (after merge11's 5, in order)

```
5 fh-xf2        2,11,253,0,9,64,36,255,104,255
6 t1bias-xf3-hw 3,15,255,0,9,224,42,239,40,3
7 t2bias-hw     13,15,255,64,73,194,42,255,241,3
8 t3bias-xf3-hw 15,15,255,0,201,66,42,239,241,3
```

cfg10=3 = bias729+bsh8 (bit0) + hash-wide (bit1). xf = cfg
bits0-1 transform: xf1 YCoCg-R (merge11 trials), xf3
(G,B−G,R−G), xf2 raw (G,R,B).

## How measured (screening NODEC, finals decoded)

Forced single trials via harness `bmh11` `HP_BITMIX_CFG`,
holes+controls = flat-art-1/screenshot-1/helix + flat-art-13/
flat-ui-12/mirror/curved/flat-logo-10/flat-shapes/photo-ish.
Screening rows NODEC (pass=null in jsonl; log prints FAIL for
NODEC rows — sizes only), final tournament + compat hostile
SHA-256 exact. 112 forced rows total (sweep-a 40, b 8, c 28,
d 9, e 25, sanity 2), enc_cpu sum ≈1,277 (rusage; wall
VM-contended, not quoted).

1. **Bias729 alone (cfg10=1) on each merge11 trial** (sweep-a,
   4×10; t0 rows decoded 10/10 PASS, rest NODEC): t0bias wins
   0/10 (flat 321,197); t1bias wins flat-art-13 32,808 (−233),
   screenshot 243,598 (+172, no win); t2bias wins helix
   55,659 (−122), curved 59,674 (−129), logo-10 68,944 (−20);
   t3bias wins mirror 52,111 (−77), flat-ui 75,709 (−309).
   Bias729 generalizes across classes, small; screenshot hole
   does not close. t0bias excluded (FH dominates it on flat).
2. **Structural FH axes, flat-art-1 screen** (sweep-b):
   Paeth 322,295 / grad 320,842 / baserule1 324,190 /
   baserule2 323,727 / ols9 319,848 / mtf512 343,676 all worse
   than FH 319,027 — killed. xf0 318,624 (−403), **xf3
   316,934 (−2,093), xf2 315,878 (−3,149)** win. Attribution:
   t0bias-xf3 flat 320,212 vs t0bias 321,197; t0bias-xf2
   318,547 — xf axis helps bias-only too, not just FH stack.
3. **xf confirm** (sweep-c/e): fh-xf3 loses all 9 controls
   (screenshot 246,023, flat13 33,429, …) like FH — class-
   specific, tournament-only. fh-xf2 loses controls
   catastrophically (screenshot 406,790, flat13 53,474:
   near-gray items duplicate raw R/B; flat-art-1 is saturated
   dark, mean RGB 25/17/39 vs screenshot gray 229/229/229).
   xf3 on bias trials: t1bias-xf3 flat13 32,757, screenshot
   243,586; t3bias-xf3 flat-ui 75,594, mirror 52,163;
   t2bias-xf3 worse than t2bias (helix 55,738) — xf3 kept
   for t1/t3 only. fh-xf3 dropped as redundant once fh-xf2
   is in (xf2 < xf3 on flat; both lose controls).
4. **Hash-wide companion (cfg10 1→3)** (sweep-d): helps every
   winning pair — t1bias-xf3-hw screenshot 243,482 (+56 vs
   merge11, still no win), flat13 32,752; t2bias-hw helix
   55,537, curved 59,498; t3bias-xf3-hw mirror 52,076,
   flat-ui 75,443. Principled pair (more bias contexts →
   wider hash tables); stopped there, no further cfg10
   one-bit stack creep in this lane.
5. Killed also: fh-xf3-rate1 318,153 / wshift1 319,511
   (worse than fh-xf3 316,934); xf2 on t1/t2/t3 bias trials
   (screenshot 568,736, flat13 68,155, cathedral ~neutral-
   worse). Prior lane kills not redone: biasfp/bias1331/
   bias×act/bias81-add (work-flathost, all worse on flat).

## Overfit / risk (plain)

- bias729+hashwide trials: principled, wins across flat/
  cathedral/ui/logo classes (6 items), each −99…−575.
- fh-xf2: transform-diversity trial, but evidence is
  flat-art-1-only (1W/9 catastrophic losses). Tournament +
  exact abort protect size, not CPU (screenshot-class items
  burn ~60% of a trial before abort). If coordinator wants
  principled-only, drop trial5 and flat-art-1 stays 319,027
  (+2.61%); fh-xf3 (316,934, +1.94%) is the milder
  substitute, also flat-only. Keep/drop is a CPU-vs-hole call.
- Screenshot hole unchanged (+0.30%); t1bias-xf3-hw 243,482
  is +56 — cfg10 subset search on that trial is the obvious
  next lever (parallel holes lane territory, not done here).
- Unseen-class risk: added trials can only win or abort in
  tournament; size never-worse by construction, CPU is the
  exposure. Full archive-32 + fast-tier re-bench owed before
  any merge (fast untouched by construction, compat below).

## Compat / robustness

- `compat_fa2.py` 11/11 (`compat-fa2.log`): merge11 harness
  decoder hostile-SHA-exact on fa2 fh-xf2 flat-shapes (372),
  t2bias-hw helix (55,537), t3bias-xf3-hw flat-shapes (211);
  hp6fa2 plain-fast / merge10-fast / merge11-fast byte-
  identical to hp6merge11 (flat-shapes 325, helix 63,034;
  plain helix 66,933), merge10-archive flat-shapes identical
  222; host archive flat-shapes 206 hdr31 hostile-exact
  (enc_cpu 24.1, dec_cpu 0.45).
- ASan+UBSan harness (`bmhfa2-asan`, `-fno-sanitize-recover=all`,
  leak detection off, `asan-fa2.log`): fh-xf2 flat-shapes +
  t2bias-hw helix encode + hostile decode SHA-exact, half-
  truncation decode rc=1, no sanitizer reports.
- Trial-list-only change: no new decode paths, no new UB
  surface beyond cfg values already exercised by merge11
  decoder (xf2/xf3/cfg10=3 all pre-existing fields).

## Files / reproduce

`patch_flatart2.py`, `sweep.py`, `analyze.py`, `compat_fa2.py`,
`sweep-{a,b,c,d,e}.jsonl/.log`, `tourn.jsonl/.log`,
`compat-fa2.log`, `asan-fa2.log`, `analyze-all.log`,
`bitmix.merge11.inc.c` (pristine), copied merge11
`archive.jsonl`/`fast.jsonl` (reference sizes).

```sh
cd ~/workspace/holopress/work-flatart2
cp bitmix.merge11.inc.c bitmix.inc.c   # pristine merge11 engine
python3 patch_flatart2.py
gcc -O3 -march=native -o hp6fa2 holopress6.c -l:libzstd.so.1 -lm -lpthread
gcc -O3 -march=native -o bmhfa2 harness.c -lm
HP_BIN=$PWD/bmhfa2 python3 sweep.py tourn.jsonl 3 \
  flat-art-1,screenshot-1,cathedral-nave-helix,flat-art-13,flat-ui-12,cathedral-nave-mirror,cathedral-nave-curved,flat-logo-10,flat-shapes,photo-ish \
  "fa2-tourn=TOURN"
python3 compat_fa2.py
```

Verdict: **keep as candidate** — flat-art-1 +2.61%→+1.60% vs
fm4, helix +1.17%→+0.73%, holes+controls −4,773 (−0.47%)
7W/3T/0L hostile-exact, never-worse by construction; price
is archive encode CPU (9 trials) and fh-xf2's flat-only
evidence. Full archive-32 bench + CPU gate decision before
merge; install/site Joshua go.
