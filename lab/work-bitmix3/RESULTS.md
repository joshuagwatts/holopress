# HoloPress bitmix3 lane C — adaptation retune + trial prune (hdr31)

Creator: Joshua Garrett Watts / Holowatts. Candidate only, no
mainline install, no REPORT.md/site/git edits, work-merge10
untouched. Clean-room fixed-point; no fm4/PAQ/libjxl/AGPL/GPL/Grok
code. Base = merge10 (`bitmix.merge10.inc.c` md5 484a65db…).
`HP_BITMIX3=1` (implies merge10+bitmix, archive tournament only)
selects the new trial set; plain/HP_MERGE10 without it is the
exact merge10 12-trial path. Regen: `./regen.sh` (asserted
`patch_merge10.py` → hp6merge10-ref, then `patch_bitmix3.py` +
`patch_host3.py` → hp6bitmix3 + bmh3; regen md5-stable:
holopress6.c 71cd5e2b…, bitmix.inc.c 6d6d7541…).

## Headline (archive 32, SHA-256 exact hostile decode)

- **Archive 32: 4,383,928 vs merge10 4,412,988 (−29,060,
  −0.66%, 19W/13T/0L, 32/32 PASS)** — never-worse per item on
  corpus. Enc_cpu **2,070.8 vs 3,441.9 (−39.8%)**; dec_cpu
  **121.5 vs 103.5 (+17.4%)** (per-child rusage, VM-contended
  wall not quoted). Intermediate 10-trial form measured same
  sizes, enc_cpu 3,170.3 (`archive-bitmix3-10trials.jsonl`).
- Holes vs fm4 archive: flat-art-1 **332,386** (merge10
  336,330, −1.17%; fm4 310,913, **+6.91%** was +8.17%),
  screenshot-1 **243,426** (245,842, −0.98%; fm4 242,698,
  **+0.30%** was +1.30%), helix **57,361→55,781** (−2.75%;
  fm4 55,135, **+1.17%** was +4.04%), mirror 53,469→52,188,
  flat-shapes 222→206, flat-ui-12 77,355→76,018.
- Cathedral six archive **347,570** (merge10 354,686; fm4
  384,803, −9.68%). Curved now wins its host (59,803 hdr31
  vs 60,015). Biggest corpus win flat-logo-alpha-4 −9,720.
- Fast untouched: subset (flat-shapes/helix/photo-ish)
  bitmix3-fast file-SHA identical to merge10-fast, 6/6 PASS
  (`fast-subset.jsonl`); archive-only by construction.
- 5–10% better on all fronts NOT achieved: flat-art-1 still
  +6.91% vs fm4, decode CPU up.

## What was wrong: adaptation, again

Copybit trials inherited cprof1 table adaptation + APM rate 1
tuned pre-copyctx. Retuning per stage class was the lever, not
more copy contexts:

- **cprof (table count-bonus profile)**: cprof1→cprof0 flat
  336,330→334,579, screenshot →244,146, mirror →52,907;
  cprof2 helix →56,514. KEEP (per-trial cfg4).
- **APM rate per stage class (cfg9 bits4–7, hdr31)**: literal
  APM slower helps flat/screenshot (apm2/3), non-literal
  (copy/id/mtf) APM much slower helps idcode cathedral
  (apm10: helix 56,514→55,805 with lit apm4). Global slow APM
  is a disaster on literal trials (flat apm6 363,765) — the
  per-stage split is load-bearing. KEEP.
- **Weight shift**: flat wshift−2 (cfg7 36) −296 on cprof0;
  wshift−3/0 and screenshot/helix wshift variants lose. KEEP
  flat only.
- **Lit/id-ext models 68–71 (cfg9 bit3)**: prev-hit-class ×
  sc × ch, hitabove-class × streak, neighbor-residual sign
  pattern × sc, hbase[13] (WWW/NNN/W, previously unused) hash.
  Flat −453, screenshot −83 on best bases. KEEP in lit trials.
- **Rich weight/APM contexts** (cfg6 bit7): screenshot
  −161, helix −24 on best bases. KEEP in those trials.
- New adaptation profiles (cfg9 bits0–1): profile1
  (thresholds 2/8/32/128/224) in idcode trials; profiles
  2/3 measured worse on helix. KEEP profile1 only.

Final 4 trials (best-first, exact abort, see CPU):
`1,15,255,0,9,64,36,255,104` (lit, flat winner),
`1,15,255,0,9,224,42,239,40` (lit olsx+rich, screenshot),
`13,15,255,64,73,194,42,255,241` (id+extra+rich, helix),
`13,15,255,0,201,66,42,239,241` (id copyx, mirror).
cfg9: bits0–1 adapt profile, bit2 copy-ext, bit3 lit-ext,
bits4–5 literal APM code {1,2,3,4}, bits6–7 non-literal APM
code {1,2,6,10}. cfg9=0 payload/decode identical to merge10
hdr30 (verified sizes); hdr31 carries cfg9 byte, merge10
decoder clean-rejects hdr31, unknown hdr32 clean reject.

## CPU: exact abort + trial prune + loop ranges

- **Exact abort**: trial encode aborts at row granularity when
  partial range-coder output ≥ min(host cur_best, best trial
  so far) — payload only grows, so an aborted trial cannot
  win or tie for size. Size-preserving by construction.
  Gradient/alpha-gradient enc_cpu 26.2/29.1 → 2.1/1.7.
- **Trial prune 12→4**: merge10 trial-log analysis showed
  legacy trials {1,3,6,7} never won any archive item and
  {0,2,8,9,10,11} preserve every final; with retuned trials
  added (10-trial bench), legacy trials won **0/32** (retuned
  won 19, host 13), so dropping all 6 legacy trials is
  corpus-exact (final sizes identical 10- vs 4-trial bench).
  Subset CPU: flat-art-1 231→151, screenshot 226→130,
  alpha-3 183→87 (10→4 trials, pre loop-opt).
  **Risk**: never-worse vs merge10 is proven on the 32-item
  corpus, not unseen images — a class where legacy
  cprof1/APM1 adaptation beats retuned+host would regress
  vs merge10. Retune direction was consistent across
  cathedral/flat/logo/screenshot classes; insurance cost of
  keeping legacy trials was ~35% of archive enc_cpu.
- **Loop ranges**: mixer/table/weight loops iterate only
  active model ranges (0–39, copyctx 40–63 on copy stages,
  ext 64–71 by cfg9 bit) instead of all 72 with mask checks.
  Exact-output (hole sizes identical, decode PASS).
- Decode CPU is the price: +17.4% corpus (litext models,
  rich contexts, curved switching host→hdr31). Archive-tier
  only remains right.

## Killed after measurement (sweeps.jsonl + sweep-*.log)

- Copy-ext models 64–67 (cand-type × fine run/segment-rem,
  prev/hitabove class, diagonal-phase × source-age hash):
  flat exactly neutral (333,118 = base), helix −1,
  screenshot +23. KILL — code present behind cfg9 bit2, no
  final trial enables it. (Bug caught: segremfine −1 from
  seglen=length−1 convention; clamped, ASan-found.)
- predsel (+2,251 flat), baserule succ/match/nearest
  (+3,900/+5,083), predbase Paeth/grad (+2,665/+2,040),
  xf0/xf2/xf3 (+2,720/+1,674/+3,206 on cprof0 flat),
  rate−1 on flat (+1,977), rate−2 (358,874), cprof3
  no-bonus (377,864), APM faster (helix +336), olsx/rich on
  flat (+296/+152 on cprof0; rich kept only where it won),
  iddelta helix (62,394), palmode5 xor-id (60,542),
  palmode7 swap (59,288), copyx on helix id+extra (55,968),
  extra candidates on screenshot (244,058 vs 243,426 form).
- Adaptation profiles 2/3, APM codes beyond per-trial optima
  (flat lit apm4 332,464 > apm3 332,386; screenshot lit apm4
  worse), copyorder variants (order7 retained from copybit).

## Compat / robustness

- `compat3.py` 23/23 (`compat.log`): plain-fast and
  HP_MERGE10-fast byte-identical vs merge10 ref
  (flat-shapes/helix/photo-ish); hdr31 isolation helix
  55,781 hostile-env SHA-exact; merge10 hdr30 file decodes;
  truncations (half/20/9) and bitflip rc=1 no crash; edges
  1×1/64×1/1×64/16×16/37×23 exact under trials3.
- Plain-archive byte-identity is **not** claimed: merge10
  host plain-archive is nondeterministic in both binaries
  (helix mode6, same binary/same size/different bytes on
  repeat; size-identical 64,182). Pre-existing, not this lane.
- ASan+UBSan harness (`bmh3-asan`, leak detection off):
  helix + mirror cfg9 trials encode+decode SHA-exact,
  truncated decode rc=1, no sanitizer reports.
- Half-truncation garbage / no checksum: unchanged known
  property (hdr31 truncations here returned rc=1).

## Files / reproduce

`archive-bitmix3.jsonl` (final 32), `archive-bitmix3-10trials.jsonl`,
`archive-trials4.jsonl`, `fast-subset.jsonl`, `sweeps.jsonl`,
`sweep-*.log`, `bench-*.log`, `compat.log`, `patch_bitmix3.py`,
`patch_host3.py`, `sweep.py`, `compat3.py`, `bench.py`.

```sh
cd ~/workspace/holopress/work-bitmix3
./regen.sh
python3 compat3.py
timeout 7200 python3 bench.py bitmix3-archive archive 4 archive-bitmix3.jsonl
NODEC=1 python3 sweep.py x bmh3 flat-art-1 "1,15,255,0,9,64,36,255,104"
```

Next levers: decode-CPU trim (litext model subset / rich
contexts), flat-art-1 literal modeling (still +6.91% fm4;
copy bits no longer the only story), APM/table adaptation
per model group. Verdict: **keep as candidate** — every hole
down, corpus −0.66% at −39.8% encode CPU, decode +17.4%.
