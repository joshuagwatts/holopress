# HoloPress merge11 — merge10 + bitmix3 (hdr31) + flathost (hdr32)

Creator: Joshua Garrett Watts / Holowatts. Candidate only, no
mainline install, no site, no github push (coordinator pushes).
Clean-room fixed-point; no fm4/PAQ/libjxl/AGPL/GPL/Grok code.

Base = merge10 candidate (`base9.c` merge9 md5 bab7981e… +
`bitmix.merge10.inc.c` md5 484a65db…, archive 4,412,988, fast
6,055,263; REPORT 2026-12-31q). Regen chain (`./regen.sh`,
md5-stable): `patch_merge10.py` → hp6merge10-ref (pristine
merge10); `patch_bitmix3.py` (hdr31 cfg9 engine, work-bitmix3,
REPORT 2027-01-01r) → `patch_flathost.py` (cfg10/hdr32,
work-flathost bias729 stack stripped of exp dead weight) →
`patch_merge11.py` (host wiring) → hp6merge11 + bmh11.
Final md5: holopress6.c f2d2fa53…, bitmix.inc.c bcfd6ebb….
`HP_MERGE11=1` implies HP_BITMIX3 + HP_MERGE10 (archive
tournament only, gate cur_best ≤2.5 B/px, n≤16MP; explicit lane
env wins). Plain / HP_MERGE10 byte-identical merge10;
merge11-fast byte-identical merge10-fast (compat 34/34, fast
corpus per-item file_sha identical).

## Headline (full corpus, SHA-256 exact hostile decode)

- **Archive 32: 4,370,569 vs merge10 4,412,988 (−42,419,
  −0.96%, 19W/13T/0L, 32/32 PASS)** — never-worse per item.
  Enc_cpu 2,388.8 vs 3,441.9 (−30.6%); dec_cpu 123.1 vs 103.5
  (+18.9%) (per-child rusage, VM-contended wall not quoted).
- Intermediate 4-trial form (bitmix3 only, `archive-4trial.jsonl`):
  4,383,928 (−0.66% vs merge10, 19/13/0), sizes identical to
  work-bitmix3 lane on all 32. Flathost 5th trial adds
  −13,359 (−0.30%, 1W/31T/0L vs 4-trial) at enc_cpu +6.7%
  measured (2,239.2→2,388.8, contention variance included;
  exact-abort kills the FH trial early on non-flat items).
- **Fast 34: 6,055,263, per-item identical to merge10, 34/34
  PASS** (bitmix archive-only by construction).
- Cathedral six archive **347,570** (merge10 354,686; fm4
  384,803, −9.68%).
- Holes vs fm4 archive: flat-art-1 **319,027** hdr32 (merge10
  336,330; fm4 310,913, **+2.61%**, was +8.17% merge10 /
  +6.91% bitmix3), screenshot-1 **243,426** (+0.30%),
  helix **55,781** (+1.17%), mirror 52,188, flat-shapes 206,
  flat-ui-12 76,018.
- 5–10% better on all fronts NOT achieved: flat-art-1 still
  +2.61% vs fm4, decode CPU up ~19% vs merge10.

## What merged

Bitmix3 (hdr31 cfg9): per-stage-class adaptation retune
(cprof0/1, literal vs non-literal APM rates), lit/id-ext models
68–71, rich weight/APM contexts, exact-abort trial encode,
trial prune 12→4. Trials:
`1,15,255,0,9,64,36,255,104`, `1,15,255,0,9,224,42,239,40`,
`13,15,255,64,73,194,42,255,241`, `13,15,255,0,201,66,42,239,241`.
Prune risk stands: never-worse vs merge10 proven on the 32-item
corpus, not unseen images (legacy trials won 0/32; insurance
cost ~35% of archive enc_cpu). Detail: work-bitmix3/RESULTS.md.

Flathost (hdr32 cfg10, 5th trial `1,11,253,0,9,64,36,255,104,255`):
cfg10 bits 0 bias729+bsh8 (main lever, full 9×9×9 gradient
bias context, slow adapt), 1 hash-wide (+1 index bit, tables
×2), 2 lit-ext models 72–75, 3 copy-ext 80–83, 4 copy-ext
84–87, 5 succ slots 4–7, 6 smap+1 bit, 7 bundle (copy weight
shift+1, hash table rate+1, channel order 1,2,0,3). Only
cfg10=255 measured; sub-forms decode by construction,
unmeasured; all 8 bits defined (no unknown-bit case).
Env-form flat-art-1 was 319,026; file form is 319,027 (+1 cfg10
byte). FH won only flat-art-1 of 32 — class-specific as
work-flathost controls predicted (forced FH loses 9/10
holes+controls; tournament min + exact abort protect size/CPU).
Overfit risk stands: stack tuned on flat-art-1 alone;
bias729 is the principled part. Detail: work-flathost/RESULTS.md.
cfg10=0 byte-identical to hdr31 path (smap val[8] depth gated
by bit5, all levers bit-gated, table-size bumps output-neutral).

## Deviations from source lanes (UB fixes, output-identical)

- bitmix3 idx67 `(cstage<<8)` with cstage<0 on literal stages
  (left-shift of negative, UB) → `((uint32_t)cstage<<8)`.
  work-bitmix3's UBSan-clean claim does not reproduce: its
  bmh3-asan also halts rc=1 on helix under
  `-fno-sanitize-recover=all`. Same fix in flathost idx82/87.
- Flathost exp read `spos[t-15]` OOB for succ-slot candidates
  t=21–24 → age vs spos[0] (their source map). Feeds only
  inactive cfg9 copy-ext idx67 in measured trials.
- Sizes after fixes identical (helix 55,781, mirror 52,188,
  flat-art-1 319,027; full corpus above).

## Compat / robustness

- `compat11.py` 34/34 (`compat.log`): plain-fast, merge10-fast,
  merge11-fast byte-identical vs merge10 ref
  (flat-shapes/helix/photo-ish); plain-archive size-identical
  (merge10 host plain-archive nondeterministic in both
  binaries, pre-existing); hdr31 helix 55,781 + hdr32
  flat-art-1 319,027 isolation, hostile-env SHA-exact; hdr31
  and hdr32 clean-reject rc=1 in merge10 decoder; hdr33 clean
  reject; truncations (half/20/9) + bitflip rc=1 no crash both
  formats; merge10 hdr30 file decodes; edges
  1×1/64×1/1×64/16×16/37×23 exact under 5 trials.
- ASan+UBSan harness (`bmh11-asan`, `-fno-sanitize-recover=all`,
  leak detection off): helix + mirror 5-trial and flat-art-1
  forced-FH encode + hostile decode SHA-exact, truncated
  decode rc=1, no sanitizer reports (`asan.log`).
- Half-truncation garbage / no checksum: unchanged known
  property (truncations here returned rc=1).

## Files / reproduce

`archive.jsonl` (final 32), `fast.jsonl` (34),
`archive-4trial.jsonl`, `fast-4trial.jsonl`, `compare.py` /
`compare.log`, `bench.py`, `bench-*.log`, `compat11.py` /
`compat.log`, `asan.log`, `patch_merge10.py`,
`patch_bitmix3.py`, `patch_flathost.py`, `patch_merge11.py`,
`harness.c`, `regen.sh` / `regen.log`.

```sh
cd ~/workspace/holopress/work-merge11
./regen.sh
python3 compat11.py
timeout 7200 python3 bench.py merge11-archive archive 4 archive.jsonl
timeout 7200 python3 bench.py merge11-fast all 4 fast.jsonl
python3 compare.py
```

Next levers: bias729 on screenshot/helix trial cfgs as added
trials (work-flathost note 6), decode-CPU trim, flat-art-1
remaining +2.61% vs fm4, learned-v3 host integration.
Verdict: **keep as candidate** — archive −0.96% vs merge10
never-worse, flat-art-1 hole +8.17%→+2.61% vs fm4, encode CPU
down ~31%, decode CPU up ~19%. Install/site Joshua go.
