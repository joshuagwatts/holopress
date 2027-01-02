# HoloPress merge16 synth+N4N10 combined (candidate only)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: no install,
no site change. Base merge15 (archive 32 = 4,344,545, fast
5,967,301). Naming note: `work-merge16/` is a concurrent
held-out-fixes lane (gradfix hdr39 + photoalpha hdr40); this
lane is `work-merge16-synthn4n10/`, env `HP_MERGE16SN=1`,
so the two do not clobber each other. A later merge must
combine both (hdr37/38 here, hdr39/40 there — no collision).

## Renumber / integration

Both lanes independently used hdr37/cfg13. Here:
- synthfeat keeps **hdr37/ext7/cfg13** (med3+prevres modes
  1..11, `patch_synthfeat.py` unchanged);
- N4/N10 renumbered **hdr38/ext8/cfg14** (bit0=N4 models
  100/101, bit1=N10 models 102/103, `patch_merge16sn.py`
  on synth-patched source). cfg14 files carry one extra
  header byte vs the N4 lane (+1 B/win item, visible below).
- Combined trials: synth bases A9/C9/A7 with cfg13 mode +
  cfg14=3 in one file (hdr38), synth band gate.
- Tournament order: synth trials (band gate) -> N4N10
  trials (4 base cfgs, completed-best gate) -> combined
  trials (band gate); exact abort vs tightening incumbent,
  min-selection never-worse vs merge15.
- `HP_MERGE16SN=1` implies merge15; `HP_SYNTHFEAT=1` and
  `HP_N4N10=1|2|3` keep lane behavior (N4N10 now hdr38).
  Plain/merge15 paths byte-identical (compat-verified).
  Merge15 decoder clean-rejects hdr37 and hdr38.
- `./regen.sh`: pristine merge15 copies -> synth patch ->
  merge16sn patch -> `hp6merge16sn` + `bmh` (-O3).
  md5 holopress6.c 72343525…, bitmix.inc.c 41eafa51…,
  harness.c db462ebc… (`md5.txt`).

## Headline: archive 4,342,589 (−1,956 vs merge15), never-worse

Exact decomposition (same method as work-n4n10): added
trials run only on the 19 gated items (completed bitmix
best hdr35/36 in banked merge15 logs); other 13 items
never run them, size/CPU merge15-exact. Gated items
measured via `bmh` forced cfg + `HP_BITMIX_LIMIT`, same
order/abort; winner files hostile-env decoded SHA-256
exact 19/19 measured (13 banked merge15 PASS unchanged).

| stage | archive 32 | Δ vs merge15 |
|---|---:|---:|
| merge15 | 4,344,545 | — |
| + synth trials | 4,343,741 | −804 (matches synth lane exactly) |
| + N4N10 trials | 4,342,674 | −1,871 |
| + combined synth+N4 | **4,342,589** | **−1,956 (−0.045%), 11W/21T/0L** |

Lane sum was synth −804 + N4N10 −1,149 = −1,953;
combined −1,956: overlap is ~zero, combined cathedral
trials add −85 beyond the two stages, renumber costs
+1 B on each of 5 N4-only wins. Cathedral six
343,681 -> **342,792** (−889, −0.259%; synth alone
342,877). Holes: flat-art-1 310,625 -> **309,881**
(fm4 310,913, −0.33%), helix 54,978 -> **54,797**,
screenshot 240,403 unchanged.

Wins: deco 62,977 + coffer 57,270 + mirror 51,513
(synth hdr37); crypt 57,247 + curved 58,988 + helix
54,797 (combined hdr38, each beats synth-alone and
N4-alone); flat-art-1 309,881, flat-logo-10 67,243,
flat-logo-7 7,299, flat-logo-alpha-4 385,766,
flat-ui-12 74,765 (N4N10 hdr38).

CPU price, stated: measured trial CPU 310.15 CPU-s on
gated items (+12.7% archive enc_cpu vs banked merge15
2,450.03; cross-session, VM contended). Dec CPU
71.68 vs banked 67.33 (win items replaced, cross-
session inflated). Fast tier untouched by construction
(archive-only gates; fast = merge15 hdr33).

Host end-to-end smoke (`bench.py merge16sn-archive`,
hostile decode SHA PASS): helix **54,797 hdr38**,
flat-logo-7 **7,299 hdr38** — exactly decomposition
sizes (`host-smoke.jsonl`). A first smoke including
flat-art-1 was killed by a runtime restart with no rows;
flat-art winner is hostile-verified in decomposition.

## Compat / ASan

`compat_merge16sn.py` **36/36 PASS** (`compat.log`):
synth A9/C9/A7 hdr37, N4/N10/both hdr38, combined
A9/C9/A7+N4 hdr38 forced-cfg hostile SHA-exact +
merge15 harness clean-reject rc=1 each; cfg13=cfg14=0
byte-identical vs merge15 harness; cfg14=4 and
cfg13=12+cfg14=3 decode-reject; 60 mutations/
truncations no crash; synthetic 1x1/17x9/64x64/33x65
combined exact; host merge15 byte-identical
flat-shapes archive.
ASan+UBSan (`asan_merge16sn.py`, `asan.log`): cfg13/
cfg14 (9,0),(0,3),(9,3),(7,3),(11,3) encode+decode
exact, 40 mutations, 0 sanitizer reports, bad=0.

5–10% better on all fronts still NOT achieved
(archive −0.045%). Next: combine with work-merge16
held-out fixes (hdr39/40) + portfolio; CPU trim of
added trials (310 CPU-s for −1,956 B) is Joshua's call.
Install/site Joshua's go.

## Files / reproduce

`patch_synthfeat.py`, `patch_merge16sn.py`, `regen.sh`,
`bench.py`, `bench_trials.py` (`trials.jsonl`,
`bench-trials.log`, `win-*.hp`), `compat_merge16sn.py`
(`compat.log`), `asan_merge16sn.py` (`asan.log`),
`host-smoke.jsonl`, `push_lab.sh`, lane RESULTS copies.
`./regen.sh && python3 bench_trials.py 2 &&
python3 compat_merge16sn.py`.
