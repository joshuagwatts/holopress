# HoloPress lane B — holes3 (candidate only)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: REPORT.md,
mainline, site and other lanes untouched. Base
`~/workspace/holopress/work-merge12/` (`HP_MERGE12=1`), copied to
`work-holes3/`; `patch_holes3.py` applied to pristine merge12
copies (`bitmix.merge12.inc.c` md5 cc70ff289227667011ab99f6a4d13606,
`holopress6.merge12.c` md5 04a6a5cde8180dd4f1545945e05b2a72) via
`./regen.sh` → `hp6holes3` + `bmh3`, refs `hp6merge12-ref` +
`bmh-ref`. Patched md5s: holopress6.c
6ad4bba3e1807b5824729ede03d45fce, bitmix.inc.c
a2e1998e190f7f537080758d62dcbbcb, harness.c
a97580325b1661738788e78da057b3f2.

## Headline: 2 of 3 holes closed, flat narrowed to +0.57%

Archive tier, `HP_HOLES3=1` (implies merge12), added tournament
trials only, exact abort vs incumbent/host limit, min-selection
never-worse. Full archive-32 bench (`archive-holes3.jsonl`),
SHA-256 hostile-env decode 32/32 PASS:

| item | merge12 | holes3 | Δ | fm4 | vs fm4 |
|---|---|---|---|---|---|
| flat-art-1 | 315,878 | **312,700** | −3,178 | 310,913 | +1,787 / **+0.57%** (was +1.60%) |
| screenshot-1 | 243,144 | **240,918** | −2,226 | 242,698 | **−1,780 / −0.73% CLOSED** |
| cathedral-nave-helix | 55,484 | **55,054** | −430 | 55,135 | **−81 / −0.15% CLOSED** |
| archive 32 total | 4,362,702 | **4,352,335** | **−10,367 / −0.238%** | — | 12W/20T/0L |
| cathedral six | 345,244 | 344,456 | −788 | 384,803 | −10.5% |

CPU (rusage user+sys, contention-robust; wall inflated by other
lanes): archive enc_cpu 3,260.7 → **3,755.4 (+494.7, +15.2%)**,
dec_cpu 147.7 → 161.4. Max RSS 836,936 KB (flat-logo-alpha-4).
Per-hole archive enc_cpu: flat 273.4→367.7, screenshot
272.5→361.1, helix 81.3→100.9. Fast tier unchanged (spot:
flat-shapes/gradient/helix/flat-art-13 byte-identical file_sha
vs merge12 fast, `fast-spot.jsonl`).

Archive wins beyond the holes (all hdr35): flat-logo-alpha-4
391,579→388,557 (−3,022), flat-logo-10 −745, curved −358,
flat-logo-alpha-2 −225, flat-logo-7 −87, flat-logo-3 −49,
flat-logo-8 −34, flat-logo-5 −8, flat-art-13 −5. 20 ties,
0 losses — never-worse held on the corpus.

## What won (in discovery order)

1. **copyorder4** (cfg8 order bits 7→4): helix −100, flat −178,
   screenshot −63. Stacked with copyctx27, copymask191, olsx,
   predbase3-avg (screenshot −502, flat +1,342 kill there).
2. **hdr34/cfg11**: bit0 hash-x4 (extra index bit on hash-wide
   subset 4,5,6,26,30,32,37,40,55), bit1 smap+1, bits2–4
   lit/copy/id ext models 88–99, bits5–7 predmode (avg3 etc).
   hash-x4: screenshot −85, flat −157, helix −80. Helix
   hash28+predmode1-avg3 reached 55,120 (first below fm4).
3. **Nonlit APM rate10** (cfg9=232/248): flat −1,179 single
   change — then superseded by (4).
4. **APM-off (the big lever)**: the double-APM squash chain was
   hurting. APM1-off flat −990, APM2-off −848, both-off −1,121
   (on 314,072 base); screenshot APM2-off −1,282 (both-off
   loses there, +1,986 — screenshot needs one APM); helix
   both-off −56. APM rate landscape is sharp/non-monotonic
   (flat rate6 325,027, rate7 332,755, rate8 344,879 vs rate10
   314,514) — rate tuning alone was overfit-prone; APM-off is
   the principled form.
5. **Hash-table rate−1** (faster adaptation): flat −195 stacked
   on both-off; tie on screenshot/helix. **Weight clamp ×2**:
   screenshot −251 stacked, helix −11, flat +73 kill there.
6. actsplit + cfg10-191 stack: flat −57 more → 312,700.

## Signaling: hdr34 + hdr35 (renumber risk)

New env-gated formats, archive only, only emitted when a holes3
trial wins (or forced): **hdr34** = cfg9+cfg10+cfg11 payload;
**hdr35** = + cfg12 byte (bit0 apm1-off, bit1 apm2-off, bit2
hash-table rate−1, bit3 weight clamp ×2; bits4–7 reserved).
Merge12 decoder clean-rejects hdr34/hdr35 (host `hdr[3]>33`,
verified rc=1, no output). **Renumber risk:** concurrent lanes
may also claim hdr34/35 — renumber on merge if needed; payload
layout is self-describing only within this lane. cfg11=0/cfg12=0
paths are merge12 byte-identical (compat below). Lite/fast
forces cfg11=cfg12=0; hdr33 unchanged.

Added trials (`HP_HOLES3=1` only, after all 10 merge12 trials,
gate: only refine a completed merge12 best — merge12 CPU gate
preserved; exact abort vs min(best, host_limit); flat trial
last, catastrophic-loss class):
- screenshot `0,207,255,0,9,160,42,143,40,18,1,10`
  (xf0, predbase3-avg, mixxoff, ord4, hash-x4, apm2-off, clamp×2)
- helix `13,15,191,64,73,226,42,155,241,31,61,11`
  (idcode, copymask191, olsx, ord4/ctx27, cfg10=31, hash-x4+
  ext28+predmode1, apm-both-off, clamp×2)
- flat `2,15,253,0,9,64,36,159,248,191,29,7`
  (xf2, actsplit, ord4, nonlit-APM10 bits now inert, cfg10=191,
  hash-x4+ext28, apm-both-off, hash-rate−1)

cfg order: cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10,
cfg11,cfg12.

## Controls / overfit check (forced trials, NODEC, `controls.jsonl`)

Δ vs merge12 archive size; tournament min-selection protects
size everywhere, CPU exposure is the price (forced enc_cpu in
log; abort caps it in tournament):

| item | scr trial | helix trial | flat trial |
|---|---|---|---|
| flat-art-13 | **−5** | +2,495 | +23,508 |
| flat-ui-12 | +8,803 | +2,679 | +14,564 |
| mirror | +26,656 | +1,116 | +24,187 |
| curved | +29,226 | **−358** | +23,678 |
| flat-logo-10 | +7,144 | **−745** | +8,153 |
| flat-shapes | +57 | +5 | +10 |
| photo-ish | +14,639 | +22,971 | +50,899 |
| flat-art-1 | +19,192 | +19,384 | **−3,178** |
| screenshot-1 | **−2,226** | +12,652 | +192,127 |
| helix | +20,957 | **−430** | +17,819 |

Verdict: screenshot and flat trials are hole-class-specific
(flat trial catastrophic off-class, fh-xf2 precedent — kept
last, abort-protected; screenshot trial also wins flat-art-13
by 5 and the logo class in bench). Helix trial generalizes
(curved, logo-10, logo-alpha-4 −3,022 in bench). APM-off itself
is the generalizable finding — it won on all three holes in
different forms and across the logo/cathedral classes; a
future lane should try APM-off variants of the existing
merge12 trials rather than only these three.

## Killed losers (measured, do not retry as-is)

- Screenshot: xf2 569,042; MTF/id/palette hybrids 255,964–
  266,351; copyctx31/succ/copyx +510..+1,678; nonlit-APM rate6
  291,709; both-APM-off 243,436; hash28/ext stacks worse than
  hash-x4 alone (242,607 vs 242,508 pre-APM-off).
- Flat: predbase3/predmodes +1,154..+7,449; idcode/palette/MTF
  330,897–438,665; copyx +2,662; runext +12,362; baserule5
  +3,901; hash-all +282, hash-x8 +48; channel orders
  +223..+2,571; bsh7/9/10 ±0..+41; wshift±1 +741/+2,258;
  hash-rate+1 +663; ols-shift±1 +146/+763; table-rate±1
  copy/lit +156..+1,852; weight-shift copy/lit ±1 +320..+1,608;
  APM rates 6/7/8 explode (above); clamp×2 stacked +73.
- Helix: 102 one-field neighbors around two successive stacks
  — no improvement past the measured stack; predmodes 2–7,
  smap+1 tie, baserule5 in stack +42.
- General: ext models 88–99 individually −3..−26 (helix),
  kept only inside ext28 stacks where they measured net win.

## Compat / ASan

`compat3.py` 29/29 PASS (`compat3.log`): holes3-off
byte-identity vs merge12 ref (plain/merge11/merge12 fast,
merge12/holes3off archive; flat-shapes + helix); hdr35 winning
trials forced → exact sizes 240,918 / 55,054 / 312,700,
hostile-env SHA-256 exact, merge12 clean-reject rc=1; hdr34
helix 55,120 hostile exact + merge12 clean-reject; 80
trunc/bitflip no-crash; edge sizes 1×1..64×64 hdr35 exact.
`asan3.py` (ASan+UBSan, detect_leaks=0): helix + flat-shapes
winning cfgs encode/decode exact, 180 mutations, 0 sanitizer
reports (`asan3.log`). Archive bench hostile decode 32/32.

## Per-item archive table (merge12 → holes3)

flat-shapes 204→204, gradient 511→511, photo-ish
116,642→116,642, mandala 63,336→63,336, coffer 57,583→57,583,
crypt 57,477→57,477, curved 59,509→59,151, helix
55,484→55,054, mirror 51,855→51,855, alpha-logo
526,385→526,385, alpha-gradient 509→509, alpha-photo
155,659→155,659, alpha-cathedral 71,226→71,226, alpha-1
228,675→228,675, footage-3 143,764→143,764, alpha-2
211,954→211,954, alpha-3 292,222→292,222, alpha-4
238,006→238,006, noise 589,834→589,834, footage-1
262,224→262,224, screenshot-1 243,144→240,918, flat-logo-3
21,666→21,617, flat-art-1 315,878→312,700, flat-art-13
32,731→32,726, flat-logo-10 68,736→67,991, flat-logo-11
7,925→7,925, flat-logo-5 3,038→3,030, flat-logo-7
7,399→7,312, flat-logo-8 2,664→2,630, flat-logo-alpha-2
9,907→9,682, flat-logo-alpha-4 391,579→388,557, flat-ui-12
74,976→74,976. Total 4,362,702→4,352,335.

## Honest verdict

Screenshot and helix holes vs fm4 are closed with margin
(−0.73%, −0.15%); flat-art-1 narrowed +1.60% → +0.57% but
**not closed** (+1,787 B). Archive total −0.238% at +15.2%
enc CPU. Joshua's 5–10%-better-on-all-fronts bar is still not
achieved. Next flat lever candidates, in order: APM-off
variants of existing trials (generalization), single-APM with
finer context, mixer weight-context refinement, secondary
mixer. Candidate only — merge/mainline decision is Joshua's.

## Files / reproduce

- `patch_holes3.py`, `regen.sh`, `bench.py` (holes3/merge12ref/
  merge12new/plainnew variants), `sweep.py`, `compat3.py`,
  `asan3.py`, `patch_exp.py` (env-gated screening surface,
  `HP_H3EXP`/`HP_H3VAL`, not shipped format).
- `./regen.sh` then
  `python3 bench.py holes3-archive archive 4 archive-holes3.jsonl`,
  `python3 compat3.py`, `python3 asan3.py` (build bmh3-asan:
  `gcc -O1 -g -fsanitize=address,undefined
  -fno-sanitize-recover=all -o bmh3-asan harness.c -lm`).
- Evidence: `archive-holes3.jsonl`, `controls.jsonl`,
  `verify-cfg12.jsonl`, `screen-*.jsonl` + `sweep-*.log`,
  `compat3.log`, `asan3.log`, `bench-archive.log`,
  `fast-spot.jsonl`. Screening rows are NODEC size-only unless
  marked PASS; all headline numbers are hostile-decode PASS.
