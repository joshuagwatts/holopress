# HoloPress O2 per-tile64 predictor selection — gated trial

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: no install,
no site, no push. Base = merge15 archive **4,344,545 B**
(merge14 4,345,848), `ref-merge15-archive.jsonl`.
Discovery input: REPORT 2027-01-01y + work-discovery-ledger
RESULTS — O2 per-tile64 predictor selection graduated
(UB 3.07% archive, scaled 1.37%; cathedral 4.47, flat 2.48,
alpha 2.22, photo −0.90), unbanked in bitmix. O10 tile-OLS
alpha/photo rider: **not implemented — not cheap in the
right host** (alpha/photo winners are alpha2 hdr20 /
escmix-photo hdr22 / fitpred hdr18, not bitmix; alpha2's D
host already has per-16×16 tile predictors. A bitmix rider
would not address those classes). Stated, not faked.
Joshua's 5–10%-better-on-all-fronts bar is **not** achieved.

## Mechanism (hdr37, cfg13)

Bitmix extension: cfg13 byte after cfg12, then a packed
3-bit-per-entry predictor map after the const-channel
int16s, before the arithmetic stream. Entry per 64×64 tile
(joint channels, oracle form; cfg13=1) or per tile×channel
(cfg13=2); cfg13=3..6 = tile32/tile128 sensitivity.
Candidates: W / N / NW / NE / incumbent med
(predbase+predmode+baserule) / avg(W,N) / grad W+N−NW.
Choice replaces the med base before OLS taps/bias.
Encoder scoring is encoder-only (map transmitted, side
charged in size): heuristic residual cost over transformed
planes, const channels skipped, exact-neighbor-copy pixels
downweighted ×1/8 (token pool pays there). Decode reads no
env; old decoders clean-reject hdr37; new decoder rejects
cfg13=0/invalid, map values >6, truncated map.

Gated trial: `HP_O2=1` implies `HP_MERGE15=1`. After all
merge15 bitmix trials, if a completed best exists, beats
the host limit, and baserule=0, run joint64+perch64 on the
winning cfg, exact abort vs incumbent + min-selection ⇒
never-worse by construction. Predicted-gain gate (scorer
saving > map+32 B) is in code but proved uncalibrated
(below) — it passes essentially everywhere bitmix wins.

## Screen (forced winning cfg via bmh, hostile decode)

Base cfg13=0 reproduced the merge15 winner size exactly
8/8 items. Deltas vs merge15 winner (bytes):

| item (class) | joint64 | perch64 |
|---|---:|---:|
| screenshot-1 (lit flat) | +1,023 | +1,711 |
| flat-art-1 (lit flat) | +1,963 | +3,538 |
| flat-art-13 (lit flat) | +165 | +413 |
| flat-ui-12 | +297 | +1,430 |
| cathedral-nave-helix | +50 | +113 |
| cathedral-nave-mirror | +69 | +124 |
| cathedral-nave-curved | **−83** | **−32** |
| flat-logo-3 (idcode) | +39 | +367 |

1W/7L both modes. Variants (33 rows, 0 wins): scorer
gentle-log/abs, copy-downweight off, penalty ladder
8192→1048576 q8 on screenshot/flat-art-13/helix — penalty
only approaches the all-incumbent map (pen1048576 joint
screenshot +231 = map230+cfg1 exactly, stream identical;
plumbing sanity). Tile32/tile128 (8 rows) all lose.
Scorer predicted gain is uncorrelated with outcome
(screenshot pred +36,905 B vs actual −1,023; flat-art-13
pred +187 vs −165; curved pred +20,680 vs +83): the proxy
residual cost is not mixer-coded literal cost — OLS/bias,
source/vote models and token bits already capture what
per-tile med switching offers, and switching disrupts
adaptation. This is the ledger pool warning in action:
cathedral/idcode literal is 0.1–4.5% of file; literal-flat
is already context-mixed far beyond order-0 residual
entropy. The one win (curved, holes3 cfg) is real but
isolated.

## Archive 32 (gated, hostile SHA-256 decode)

Archive 32, gated `HP_O2=1`, bench hostile-env decode +
SHA-256 per item (`archive.jsonl`, `compare-archive.log`;
VM restart killed the first bench at 24/32 rows, remaining
8 items resumed and appended — same binary/env):

- **4,344,462 B** vs merge15 4,344,545: **−83 B (−0.002%)**
- **W/T/L 1/31/0**, never-worse, 31/32 size+file_sha
  identical to merge15, **pass 32/32** hostile SHA-256
- enc CPU **2718.92 s** vs 2450.03 (**+268.89, +11.0%**);
  dec CPU 70.58 vs 67.33 s; maxrss 837,980 KB
- Only win: cathedral-nave-curved 59,151 → **59,068**
  (hdr37 joint64; perch64 59,119 also beat base).
  Cathedral six 343,681 → 343,598. Holes unchanged:
  flat-art-1 310,625, screenshot-1 240,403, helix 54,978.
- O2 trials ran on all 18 bitmix-winner items ×2 modes
  (predgain gate passed everywhere — uncalibrated, see
  screen); 17/18 lost or exact-aborted vs incumbent.

## Compat / safety

- `compat_o2.py`: **303/303** — synth kinds/sizes ×
  cfg13 0..6 hostile roundtrip SHA-exact, cfg13=0
  byte-identical vs merge15 ref harness, hdr37
  clean-rejected by merge15 ref, invalid cfg13/map7/
  truncated map/stream rejected, full binary merge15-mode
  byte-identical vs ref + O2 hostile roundtrip.
- ASan/UBSan harness (`asan_o2.py`, detect_leaks=0 —
  harness slurp leaks pre-existing): **48/48**, cfg13
  1..6 roundtrip + corrupted-stream decode clean.
- Screen 65/65 hostile PASS; archive 32/32 hostile PASS.

## Verdict

**Kill O2 as a med-replacement in bitmix.** The oracle
1.37% scaled / 3.07% UB does not transfer: measured
archive gain is −83 B (−0.002%, one cathedral item) for
+11% encode CPU. Per-tile predictor switching loses on
literal-flat, idcode and 5/6 cathedral items in every
scorer/penalty/tile-size variant tried; the incumbent
med+OLS+bias+mixer already extracts what the oracle
proxy credits to predictor choice. Do not merge; hdr37
stays in this lab dir only. If per-tile adaptivity is
revisited, it belongs as mixer context / OLS state, not
med replacement — and O10 alpha/photo tile-OLS remains
unprobed in its correct hosts (alpha2/escmix-photo),
not cheap here. Candidate only; parent/Joshua decision.
No install, no site, no push; nothing outside
`work-o2/` edited.

## Files / reproduce

- `patch_o2.py` (pristine merge15 → hdr37 cfg13),
  `regen.sh` → `hp6o2` + `bmh` + `hp6merge15-ref` +
  `bmhmerge15-ref`; md5s in `regen1.log`.
- `screen.py core|variants|tiles` → `screen-*.jsonl/log`
  (65 rows, all hostile-decode PASS).
- `compat_o2.py` → `compat.log`; ASan harness → `asan.log`.
- Archive: `python3 bench.py o2-archive archive 2 archive.jsonl`,
  compare `python3 compare_o2.py`.
