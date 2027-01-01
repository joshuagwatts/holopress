# HoloPress copy-bit modeling lane (work-copybit, hdr28)

Creator: Joshua Garrett Watts / Holowatts.
Status: archive-tier tournament **candidate only** in this lane.
No mainline install, no REPORT.md/site/git edits, nothing in
work-bitmix2/work-merge9 touched. Clean-room, fixed-point integer
decode; no fm4/PAQ/libjxl/GPL/AGPL/Grok code read, copied, or run.
Exact alpha incl. hidden RGB; never-worse by trial gating
(8 bitmix2 trials kept verbatim + 4 copyctx trials, min-selection,
plus merge8 tournament min-selection in `hp6bitmix`).

Base: work-bitmix2 final (`bitmix2.inc.c`, md5 `d1eaf47c…`, itself
regen'd from `bitmix.orig.inc.c` + `patch_bitmix2.py` +
`patch_ext.py`). Candidate: `bitmix.inc.c` (md5 `484a65db…`,
79,589 B) = `patch_copybit.py` (asserted, atomic) on bitmix2,
wired by `patch_bitmix.py` into `holopress6.c` / `hp6bitmix`;
harness `bmh` from `harness.c`. Regen: `./regen.sh` (rebuilds
bitmix2.inc.c md5-identical, then copybit, then hp6bitmix+bmh;
verified byte-identical in a temp dir, same md5s).

## Headline (isolation, 12-trial min, SHA-256 exact hostile decode)

| item | bitmix2 | **copybit** | vs bitmix2 | fm4 | vs fm4 |
|---|---|---|---|---|---|
| flat-art-1 | 342,283 | **336,330** | −5,953 (−1.74%) | 310,913 | +8.17% (was +10.09%) |
| screenshot-1 | 250,389 | **245,842** | −4,547 (−1.82%) | 242,698 | +1.30% (was +3.17%) |
| cathedral-nave-helix | 58,805 | **57,361** | −1,444 (−2.46%) | 55,135 | +4.04% (was +6.66%) |
| cathedral-nave-mirror | 54,255 | **53,469** | −786 (−1.45%) | — | — |
| flat-logo-3 (control) | 23,401 archive | **22,767** isolation | −634 | — | — |
| flat-shapes (control) | 222 | **222** tie | 0 | — | — |

Controls isolation (bitmix-only; archive tournament retains the
merge8 winner where smaller, as in bitmix2): photo-ish 127,078
(merge8 archive 116,642), alpha-photo 199,842 (merge8 archive
155,659), gradient 2,518 (merge8 511). All 9/9 SHA-256 exact
RGBA under hostile-env decode (`isolation-trials.log`).
5–10% over public best is **not** claimed; flat-art-1 remains
the worst hole at +8.17% vs fm4.

Archive tournament (`HP_MERGE8=1 HP_BITMIX=1`, `holes.jsonl`,
6/6 SHA-256 exact hostile decode): flat-art-1 **336,330**,
screenshot-1 **245,842**, helix **57,361**, mirror **53,469**,
flat-shapes **222**, flat-logo-3 **22,767** — hdr28 copybit
chosen on all six, identical sizes to isolation.

## What was wrong with copy bits

Stage-cost meter on the bitmix2 flat-art-1 winner
(`1,15,255,32,9,64,34`): copy stages 0–11 = 1,058,964 bits =
132,371 B = 38.7% of file (W 501,172 / N 238,518 / succ slots
~111k / tail NW·NE·succW·succN·succW1 202,434). 83.8% of pixels
copy-hit; only 236,649 go literal. But in `bm_bit` copy stages
ran with `node=1, ch=0, sc=0, wv=nv=…=0, grad729=364,
prevres=0`, so ~14 of 40 mixer models were constant or
literal-shaped on copy bits, the candidate's own color was
never hashed (except via W/N/succ/match bases), APM2 copy
context was activity-only, and weight context was stage-only.
Previous-pixel copy outcome, vertical/segment run geometry,
candidate equality pattern, tried-set, and color age/frequency
were all unmodeled.

## Mechanism (cfg8 ext byte, all copy-stage-only)

cfg7 copyorder field ==7 (never emitted by bitmix2 trials)
signals a cfg8 byte after cfg7: bits0–4 mode, bits5–7 actual
copyorder. cfg8=0 ⇒ payload format and decode identical to
bitmix2 (verified byte-identical encode vs bitmix2 ref harness
on old cfgs, `compat.log`). Models 40–63 are active **only** on
copy stages (0–15, 144–159); literal/idcode probabilities are
unchanged given the same copy outcomes.

- **bit0 models A (40–45)**: candidate-color hash, (W,cand)
  pair hash, prev-hit × cand-type × run, candidate equality
  pattern (eq W/N/NW/NE/WW/NN/succ/match) × stage × activity,
  tried-candidate-mask hash, run lengths (h-run/v-run/
  candidate-source run).
- **bit1 models B (46–51)**: candidate color age/frequency
  (2^19 probe-capped color map, deterministic eviction),
  candidate distance to W/N, succ/match ages, position block,
  cand × prev-hit hash, cand-delta hash.
- **bit2 copy weight/APM contexts**: mixer weights per
  stage × activity × prev-hit-class (new wctx range ≥640,
  BM_NWCTX 640→1024) + per-stage APM2 contexts.
- **bit3 models C+D (52–63)**: prev-row hit type at x, prev-row
  segment geometry (length/offset/remaining of the N-color
  segment, computed from the decoded prev row), literal/copy
  streak, exact (W,N,cand) transition hash, diagonal-delta
  hash, prev2-hit, cand × hitabove/prev-hit hash, segment
  boundary flags, W−N gradient sign pattern, cand vs
  match/succ delta, vote fraction, cand vs WW/NN delta.
- **bit4 extra candidates (types 18–20)**: successor of
  (W,NW), (NW,N), (N,NE) (3 new successor maps), inserted
  after the match candidate. Wins flat/helix, loses
  screenshot (+351) and mirror (+171) — trial-gated both ways.
- **copyorder 7**: NE early (`W,N,NE,succ0-3,match,NW,succN,
  succW1,succW`); orders 5/6 (NE/NW swap, tail-by-hit-rate)
  measured −25/−20 on flat, order7 −379.

Final trials (12 = 8 bitmix2 + 4): lit+extra
`1,15,255,32,9,64,34,255` (flat winner), olsx
`1,15,255,32,9,96,42,239` (screenshot), idcode+extra
`13,15,255,32,73,66,42,255` (helix), idcode-copyx
`13,15,255,32,201,66,42,239` (mirror). cfg8 239 = mode15
order7, 255 = mode31 order7. `HP_BITMIX_CFG` now takes 8
values; `HP_BITMIX_TRIALS` cap/default 12.

## Ablation ladder (flat-art-1, forced cfg, encode size)

342,283 base → A 340,844 (−1,439) → B 340,198 (−2,085) →
A+B 339,011 → +wctx 338,881 → +C 337,850 → +order7 337,471 →
+D 336,798 → +extra candidates **336,330**. Screenshot:
250,389 → mode15/order1 246,303 → order7 245,989 → +D 245,842
(extra candidates 246,182, gated out). Helix: 58,805 →
57,962 (mode15/order7) → 57,361 (+D+extra). Mirror: 54,255 →
53,579 → 53,469 (+D; extra 53,640 gated out).
Logs: `sweep1.log` … `sweep5c.log`, `analyze.py` (offline
candidate hit-rates / prev-hit transitions).

## Killed after measurement (honest losers)

- Skip tail candidates (NW/NE/succW/succN/succW1): +96 alone,
  +850 on top of A+B+wctx — tail barely pays but does pay.
- Skip successor slots 1–3: +3,630.
- Copy-stage adaptation one shift faster (weights+tables+APM):
  +4,844 — adaptation was already tuned; faster pollutes.
- runext on flat winner: 354,705 (+12,422). copyx on flat
  literal: 343,663 (+1,380, as bitmix2 found).
- Extra candidates succW2/3, succN1/2, WW, NN, x±2/y−1, x−3,
  y−3: offline conditional hit 0.5–5.9% at tail reach
  (`analyze.py`); only the three pair-successors paid.

## Compat / robustness (`compat.log`, FAILURES 0)

- Old cfgs byte-identical encode vs bitmix2 ref harness
  (helix + flat-shapes × 4 cfgs incl. copyx/old lit/old
  idcode); old payloads decode SHA-exact in new decoder.
- cfg8 payloads hostile-env decode SHA-exact; truncation
  half/13B/9B and mid-file bitflip: rc 0/1, no crash.
- Plain archive-m8 + fast byte-identical to merge8 ref
  (flat-shapes/helix/photo-ish). Fast tier untouched by
  construction (candidate archive-only, env-gated).
- Edge round-trips exact: 1×1, 1×64, 64×1, constant,
  hidden RGB under alpha=0, 64×64 noise, all-white — each
  with 12 trials, two cfg8 cfgs, one old cfg.
- ASan+UBSan harness (`bmh-asan`, leak detection off): helix
  cfg255 + mirror copyx239 encode+decode SHA-exact, truncated
  decode rc=1, no sanitizer reports. (UBSan caught one signed
  shift overflow in idx44 during the lane; fixed with a
  uint32 cast, sizes unchanged.) Full-binary ASan not run.
- Bug caught in-lane: copyx cstage (12–17) overflowed five
  direct-index copy tables (mirror crash); tables enlarged,
  indices unchanged for non-copyx cfgs.

## Cost

Encode CPU (per-child rusage, archive tournament incl. merge8
candidates, VM contended): flat-art-1 214.4 s (bitmix2 holes
146.3 s), screenshot-1 222.6 s (144.2 s), helix 61.5 s
(50.3 s) — 12 trials vs 8 plus 24 extra copy-only models,
color map, segment pass. Decode CPU: flat-art-1 0.35 MB/s
(bitmix2 0.57), screenshot-1 0.59 (0.78), helix 0.18 (0.25),
mirror 0.16 (0.23); decode RSS ~106–114 MB on holes. State
adds 3 successor maps, 2^19 color map (~6 MB), hit/segment
rows. Archive-tier only remains right. Trial trim (old
lit/idcode/xf0 rarely win) is the obvious CPU lever, but
dropping old trials would void per-item never-worse vs
bitmix2, so they stay until a merge decision.

## Caveats / next

- hdr28 still collides with unmerged pattern lanes; cfg8
  signal (cfg7 copyorder 7) and copyorder 5–7 were never
  emitted by bitmix2, but a bitmix2 decoder cannot read cfg8
  payloads — decoder ships with encoder, renumber on merge.
- Trial set tuned on holes+controls; no full-corpus run in
  this lane (encode CPU + contention), so no corpus claim.
  flat-logo-3 −634 isolation suggests the win generalizes
  beyond holes, unproven at corpus scale.
- Remaining fm4 gap: flat-art-1 +8.17% (25,417 B),
  screenshot +1.30% (3,144 B), helix +4.04% (2,226 B).
  Copy bits are still ~1/3 of flat-art-1; next levers:
  adaptive candidate ordering by prev-hit/hitabove class,
  per-type hit-rate EMA contexts, literal-side modeling of
  the 236k non-copy pixels — not more blind models.
- Verdict: **keep as candidate** — material, generalizing
  magnitude on every hole (−1.45% to −2.46% vs bitmix2) at
  archive-only cost. Not fm4 parity.

## Reproduce

```sh
cd ~/workspace/holopress/work-copybit
./regen.sh
python3 run.py trials flat-art-1,screenshot-1,cathedral-nave-helix,cathedral-nave-mirror,flat-shapes,photo-ish,gradient,alpha-photo,flat-logo-3
python3 run.py "1,15,255,32,9,64,34,255" flat-art-1
timeout 3600 python3 bench_bitmix.py bitmix-archive \
  flat-art-1,screenshot-1,cathedral-nave-helix,cathedral-nave-mirror,flat-shapes,flat-logo-3 \
  3 holes.jsonl
python3 compat_copybit.py
gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all \
  -o bmh-asan harness.c -lm
ASAN_OPTIONS=detect_leaks=0 HP_BITMIX_CFG=13,15,255,32,73,66,42,255 \
  ./bmh-asan e 480 270 < ../work-cjxl2/corpus/cathedral-nave-helix.rgba > /tmp/asan.hp
ASAN_OPTIONS=detect_leaks=0 ./bmh-asan d < /tmp/asan.hp | sha256sum
```

Data: `isolation-trials.log`, `holes.jsonl`, `compat.log`,
`sweep*.log`, `analyze.py`. Corpus: `../work-cjxl2/corpus/*.rgba`
+ `../work-flat2/corpus.py`; fm4 bytes from bitmix2 RESULTS
(flat-art 310,913 / helix 55,135 / screenshot 242,698).
