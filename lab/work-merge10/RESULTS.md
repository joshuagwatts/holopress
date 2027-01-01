# HoloPress merge10 — merge9 + bitmix2/copybit (hdr30) (2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Candidate only, no
mainline install, no site push. Clean-room fixed-point; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code.

Base = merge9 candidate (`base9.c` md5 bab7981e…, archive
4,493,086, fast 6,055,263; REPORT 2026-12-31o). Bitmix2 engine
(work-bitmix2, hdr28 in its lane) renumbered **hdr30** — hdr28 =
pattern-ctx, hdr29 = pattern-basis in merge9. Copy-bit modeling
(work-copybit, cfg8 ext, models 40–63 copy-stage-only, 12 trials
= 8 bitmix2 verbatim + 4 copyctx) integrated as final
`bitmix.inc.c` (md5 484a65db…; `bitmix2.inc.c` = pre-copybit
engine d1eaf47c…). Wiring `patch_merge10.py` asserted/atomic on
base9.c; `./regen.sh` rebuilds hp6merge10 + hp6merge9-ref.
`HP_MERGE10=1` implies HP_MERGE9 + HP_BITMIX (archive tournament
only, gate cur_best ≤2.5 B/px, n≤16MP); plain/HP_MERGE9
byte-identical merge9 (compat 18/18, fast corpus per-item
identical). Decoder ships with encoder; hdr30 in merge9 decoder
no-crash (pixels not guaranteed); unknown hdr>30 clean reject;
half-truncation rc0 garbage (no checksum, known).

## Full corpus, SHA-256 exact hostile decode, never-worse vs merge9

- **Archive 32: 4,412,988 vs merge9 4,493,086 (−1.78%,
  18W/14T/0L, 32/32 PASS)**, enc_cpu 3,441.9, dec_cpu 103.5
  (VM-contended wall not quoted). Intermediate bitmix2-only
  merge measured 4,437,374 (−1.24%, 17/15/0); copybit adds
  −24,386 (−0.55%, 15W/17T/0L vs that).
- **Fast 34: 6,055,263, per-item identical to merge9, 34/34
  PASS** (bitmix archive-only by construction).
- Cathedral six archive **354,686** (fm4 384,803, −7.83%).
- Holes vs fm4 archive: flat-art-1 **336,330** (+8.17%, was
  +13.12% merge9), screenshot-1 **245,842** (+1.30%, was
  +12.79%), helix **57,361** (+4.04%, was +8.15%),
  flat-shapes 222, flat-ui-12 77,355, mirror 53,469.
- 5–10% better on all fronts NOT achieved; archive holes
  remain above fm4, encode/decode CPU is the price
  (12 bitmix trials on gated archive items).

Files: archive-copybit.jsonl (final), archive-all.jsonl
(bitmix2 intermediate), fast.jsonl, compat.log, bench logs.
Kodak not re-benched (archive gate would spend trials; merge9
Kodak numbers stand, no claim). Next: trial trim / gate
tightening for CPU, adaptive candidate ordering, learned v3
value-set host integration (see REPORT round q).
