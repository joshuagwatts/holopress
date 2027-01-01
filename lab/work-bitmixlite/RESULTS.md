# HoloPress bitmixlite — fast-tier lite bitmix trial (hdr33)

Creator: Joshua Garrett Watts / Holowatts. Candidate only, no
mainline install, no site, no github push (coordinator pushes).
Clean-room fixed-point; no fm4/PAQ/libjxl/AGPL/GPL/Grok code.
Base = merge11 (`holopress6.merge11.c` md5 f2d2fa53… +
`bitmix.merge11.inc.c` md5 bcfd6ebb…, fast 6,055,263
byte-identical merge10, bitmix archive-only). Partial work from
the errored lane was pristine merge11 sources + `probe.py`
(no results); reused. `./regen.sh` (asserted `patch_lite.py`
from pristine copies, md5-stable) builds `hp6lite` + `bmh` +
`hp6merge11-ref`. Final md5: holopress6.c 92d14d2d…,
bitmix.inc.c 0245f0a5…, harness.c 95977b65….
`HP_TIER=fast HP_MERGE11=1 HP_BITMIXLITE=1` enables; without
`HP_BITMIXLITE` byte-identical merge11 (compat below).

## Headline (20 representative+control items, SHA-256 exact
## hostile decode, per-child rusage CPU, 40/40 PASS)

- **Size 4,495,612 vs merge11-fast 4,578,984 (−83,372,
  −1.82%, 12W/8T/0L)** — never-worse per item by tournament
  min-selection + exact abort vs incumbent. All 8 controls
  tie byte-size (gate skips or trial loses).
- Win-12 subset: **1,380,008 vs 1,463,380 (−5.70%)**.
- **Enc CPU 529.19 vs 445.81 (+83.38, +18.7%)** on the set;
  win-12 enc add 3.72 µs/px. Controls enc +3.4% (footage-3
  id-trial abort waste +4.26 CPU-s; rest noise/gate-skip).
- **Dec CPU 58.15 vs 13.33 (4.36×)** on the set; win-12 dec
  2.53 µs/px avg, max cathedral-mirror 13.91 µs/px (small
  id/literal-heavy), all non-cathedral winners ≤3.97 µs/px.
  Bounded vs archive bitmix dec (helix 25.8, screenshot 7.7,
  flat-ui-12 2.58 µs/px published) but still far above fast
  winners' dec — this is the price, stated plainly.
- Not full-corpus: 20 items chosen representative (cathedral,
  screenshot, flat-art, flat-ui, logos) + controls (flat-shapes,
  gradient, photo-ish, noise, alpha-1, alpha-logo,
  photo-phone-1, footage-3). Fast-corpus total would need the
  remaining 14; gate excludes most by construction (below).

Per item (fast → lite bytes, Δ%, enc CPU fast→lite,
dec CPU fast→lite, lite dec µs/px):

| item | bytes | Δ% | enc | dec | dec µs/px |
|---|---|---|---|---|---|
| cathedral-nave-helix | 63034→57639 | −8.56 | 7.50→9.42 | 0.250→1.514 | 11.68 |
| cathedral-nave-mirror | 54807→54239 | −1.04 | 4.65→6.62 | 0.083→1.803 | 13.91 |
| cathedral-nave-coffer | 61245→60686 | −0.91 | 4.78→6.66 | 0.089→1.621 | 12.51 |
| screenshot-1 | 278644→250478 | −10.11 | 29.81→46.84 | 0.137→7.877 | 3.20 |
| flat-art-1 | 351742→340204 | −3.28 | 43.38→51.56 | 0.761→5.800 | 3.97 |
| flat-art-13 | 38928→34340 | −11.79 | 19.05→22.89 | 0.811→1.587 | 2.08 |
| flat-ui-12 | 90957→80014 | −12.03 | 120.14→128.66 | 1.116→7.134 | 1.78 |
| flat-logo-10 | 72046→69254 | −3.88 | 42.22→46.60 | 2.408→5.727 | 1.59 |
| flat-logo-3 | 23417→22106 | −5.60 | 12.55→15.44 | 0.973→2.220 | 1.90 |
| flat-logo-11 | 9894→8021 | −18.93 | 7.85→9.72 | 0.636→1.632 | 1.58 |
| flat-logo-alpha-2 | 12896→9967 | −22.71 | 7.74→9.44 | 0.694→1.605 | 1.41 |
| flat-logo-alpha-4 | 405770→393060 | −3.13 | 56.64→82.78 | 1.676→16.139 | 2.88 |
| 8 controls (tie) | 3115604→3115604 | 0.00 | 89.49→92.54 | 3.70→3.49 | — |

Lite vs archive on winners: still behind archive except
flat-logo-alpha-2 (9,967 < archive 10,041); e.g. helix
57,639 vs archive 55,781, flat-art-1 340,204 vs 319,027,
screenshot 250,478 vs 243,426. 5–10% better on all fronts
NOT achieved (dec CPU regression is the blocker).

## Design

Hdr33 = hdr31 payload layout (cfg9 carrier, no cfg10 byte),
lite semantics; merge11 decoder clean-rejects hdr33, hdr34
clean-reject here. Two trials, mask15 `0x800f70fd`
(models 0,2,3,4,5,6,7,12,13,14,16,17,18,19,31), copyctx9
(groups 40–45 + 52–63, no col-map group):
id `13,15,255,64,73,66,42,233,241` (mixx on), lit
`1,15,255,0,9,0,36,233,96`. Gate (fast tier only):
incumbent ≤0.55 B/px, ≥1024 B, n≤6MP, incumbent not alpha2
(hdr20). Mode: incumbent <0.03 or >0.35 B/px → id only;
else id, then lit exact-abort vs min(incumbent, id) when id
aborted or id result 0.03–0.30 B/px (lit wins screenshot/
flat-art class; id-only elsewhere saves the second trial).
Exact abort at row granularity vs incumbent ⇒ enc waste on
losers bounded by one partial trial; min-selection ⇒
never-worse size by construction.

Lite semantics vs archive engine: candidate set capped at
base 12 (no copyx/succ-slots-4–7), model tables capped
2^18 (idx masked), successor maps 2^18/2^17 (vs 2^19/2^18),
active-model-only allocation (tables/smap/col/idmap/indres
sized by cfg+mask in `bm_tabs_init`), masked-idx skip,
unused-hbase skip, vote skip when models 16/62/83 off,
OLS taps 6 when olsx off, lazy Mv/Sv/WWW/NNN, fused
tab+weight update. Every skip except the lite caps/candidate
cap is output-identical for non-lite paths (masked idx and
unused hashes are never read); archive isolation sizes
unchanged (compat). Hostile-cfg fix: cfg7 could drive
adaptation rate to −3 (negative shift UB, pre-existing in
merge11, found by ASan mutation); clamped at trial minimum
−1, output-identical on all trial cfgs.

## Probe findings that set the design (`probe.py`, `probe.jsonl`)

- Mask-only lite (15 models, no copyctx) already won
  flat-art-13 −10.9% at dec 1.85 µs/px, but per-pixel walk/
  init dominated (flat-shapes dec 0.34 CPU-s for a 286 B
  file): model count alone is not the CPU lever.
- Copyctx is the main size lever for id (helix −4.4%→−7.6%,
  flat-ui-12 −4.0%→−12.7% adding copyctx15) at ~+75% dec;
  copyctx9 ≈ copyctx13/15 size at lower dec. Ultra-8 mask
  lost too much size for ~no CPU saving. Mixx on id:
  helix 58,608→57,317 pre-cap. Dropping succ slots
  (noslots) cost flat-ui-12 +3,049 B — slots kept.
- Table cap 2^17 + smap 2^17/2^16 cost id ~+1% size;
  cap 2^18 + smap 2^18/2^17 recovered most (helix 57,639
  vs 57,317 full-table) at similar dec. Kept 2^18.
- Lit trial wins only screenshot/flat-art class; id wins
  cathedral/logos/ui. Single-trial lite cannot cover both;
  mode gate above is the measured compromise. Mode2
  double-trial enc is the main enc cost (screenshot +17.0,
  flat-logo-alpha-4 +26.1 CPU-s incl. lit abort).

## Compat / robustness

- `compat_lite.py` 40/40 (`compat.log`): plain-fast,
  merge11-fast, lite-off byte-identical vs merge11 ref
  (flat-shapes/helix/photo-ish); hdr31 helix 55,781 +
  hdr32 flat-art-1 319,027 isolation unchanged; hdr33
  isolation helix 57,639 / flat-art-13 34,340, hostile-env
  SHA-exact decode, hdr33 clean-reject rc=1 in merge11
  decoder, truncations (half/20/9) + bitflip rc=1 no crash,
  hdr34 clean reject; lite edges 1×1/64×1/1×64/16×16/
  37×23/128×96 exact both trials.
- ASan+UBSan (`bmh-asan`, `-fno-sanitize-recover=all`,
  leak detection off): helix + flat-art-13 lite encode +
  hostile decode SHA-exact; 120 hdr33 header-byte mutations
  + truncations, 0 sanitizer reports after rate clamp
  (`asan_check.py`, `asan.log`).
- Bench decode is hostile-env (bench.py HOSTILE incl.
  `HP_BITMIXLITE=0 HP_BITMIX_LITE=1`): format-driven, env
  cannot change hdr33 semantics.

## Files / reproduce

`patch_lite.py`, `regen.sh`, `bench.py` (lite-fast /
merge11ref-fast variants), `bench-lite.jsonl` (40 rows;
flat-art-1 lite row re-run post mode2-fix in
`bench-art1.jsonl`), `bench-lite.log`, `compat_lite.py` /
`compat.log`, `asan_check.py` / `asan.log`, `probe.py` /
`probe.jsonl`, pristine `*.merge11.*` copies.

```sh
cd ~/workspace/holopress/work-bitmixlite
./regen.sh
python3 compat_lite.py
gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o bmh-asan harness.c -lm
python3 asan_check.py
python3 bench.py lite-fast\|merge11ref-fast <items> 4 bench-lite.jsonl
```

Next levers: cathedral dec µs/px (id literal path), mode2
enc (lit-first ordering / scout), full fast-corpus bench,
gate tuning on remaining 14 fast items. Verdict: **keep as
candidate** — fast size −5.70% on the win class / −1.82%
representative+controls, never-worse, enc +18.7%, dec
4.36× on the set; whether that CPU trade belongs in fast
tier is Joshua's call. Install/site Joshua go.
