# HoloPress cathedral six — VS2 + Gctx best candidates vs base/WebP/cjxl (work-cath6, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Purpose: close the open item in
`work-vs2/RESULTS.md` ("cathedral remaining six + … before any headline claim
beyond mirror/coffer") and give a clean cross-learning table. Note on scope:
the cathedral set is **six pieces total**; mirror/coffer were already done in
work-vs2, so the genuinely new pieces are mandala/crypt/curved/helix. All six
were re-run here in one harness so totals are comparable; mirror/coffer are
anchors and reproduce the lane numbers exactly. No mainline/site/REPORT.md
edits, no install/push; work only in `work-cath6/`.

Every row is a real run: encode → decode → SHA-256 exact RGBA **PASS**
(48/48 rows, `results.jsonl`). HoloPress decodes ran under hostile
`HP_VS2_*`/`HP_GCTX_*` env (header carries params). Corpus:
`../work-cjxl2/corpus/*.rgba`, 480×270, alpha=255 constant, raw 518,400 B each.
Times are child user+sys CPU on a contended VM — upper bounds, not wall.

## Column definitions (exact configs)

| column | binary / tool | config |
|---|---|---|
| WebP | ffmpeg 9.1 libwebp | `-lossless 1 -quality 100` (hpbench.py method) |
| cjxl e9 | `../tools/cjxl` v0.13.0 | `-d 0 -e 9`, fed 8-bit PNG from RGBA ref; `djxl` decode |
| base-fast / base-archive | `../work-vs2/hp6base` (md5 `37ac57ad…`, = work-gctx hp6base) | `HP_TIER=fast` / `archive`. Base = work-cjxl2 lineage (merged tiers + Mode J/flat/palette candidates), **not** the older v6 binary behind REPORT.md's 428,429 total |
| vs2-fast / vs2-archive | `../work-vs2/hp6vs2` (md5 `c959a52d…`) | `HP_VS2=1` + tier; default tournament set: cfg `3,9,64,2,0,3,iter,ksweep` (order G,R,B,A) and `2,9,64,2,0,3,iter,ksweep` (G,R−G,B−G,A), exact-first→coarse-first cascade key, set64, tile64 gate; iter2 fast / iter3+K-sweep archive. Never-worse tournament |
| gctx-fast | `../work-gctx/hp6gctx` (md5 `ee50077f…`) | `HP_TIER=fast`, gctx candidate default-on; constant alpha → **g2 prevres** (prev-channel residual bucket, factored contexts). Never-worse tournament. No gctx-archive column: lane verdict gates archive gctx out at n ≤ 0.5 MP (mirror isolation +730 B, +29% CPU) |
| gctx-g2-iso | same | `--only-g HP_GCTX=2` isolation (Mode G only, no tournament) — diagnostic, not a candidate |

VS2 and Gctx are **separate candidates on the same base, not stacked** in one
binary/model. "Best-of" below is per-item min of the two fast candidates
(an oracle bound for a future stacked tournament, not a shipped result).

## Results (bytes, all PASS)

| item | WebP | cjxl e9 | base-fast | base-archive | **vs2-fast** | **vs2-archive** | gctx-fast | gctx-g2-iso |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cathedral-deco-mandala | 93,928 | 117,764 | 88,231 | 84,073 | **81,780** | **80,307** | 87,900 | 87,900 |
| cathedral-nave-coffer † | 82,374 | 113,588 | 77,420 | 75,659 | **73,160** | **72,571** | 77,420 | 78,628 |
| cathedral-nave-crypt | 78,254 | 94,745 | 73,284 | 69,373 | **68,092** | **66,700** | 72,880 | 72,880 |
| cathedral-nave-curved | 74,638 | 89,353 | 65,982 | 65,982 | **64,353** | **63,438** | 65,982 | 73,278 |
| cathedral-nave-helix | 73,694 | 78,469 | 67,296 | 64,182 | **64,808** | **63,572** | 66,933 | 66,933 |
| cathedral-nave-mirror † | 71,692 | 91,341 | 69,672 | 65,680 | **65,321** | **64,397** | 69,342 | 69,342 |
| **total, all six** | **474,580** | **585,260** | **441,885** | **424,949** | **417,514** | **410,985** | **440,457** | **448,961** |
| **total, remaining four** (mandala/crypt/curved/helix) | **320,514** | **380,331** | **294,793** | **283,610** | **279,033** | **274,017** | **293,695** | **300,991** |

† anchor pieces already measured in work-vs2 — reproduced exactly here
(vs2-fast 65,321/73,160; vs2-archive 64,397/72,571; base and WebP/cjxl also
match REPORT.md). Base-archive total 424,949 < REPORT.md v6 total 428,429
solely because curved now picks the flat candidate (65,982 vs v6 69,462);
the other five base-archive sizes match REPORT.md exactly.

## Deltas

| comparison | all six | remaining four |
|---|---:|---:|
| vs2-fast vs base-fast | **−5.52%** | −5.35% |
| vs2-archive vs base-archive | **−3.29%** | −3.38% |
| gctx-fast vs base-fast | −0.32% | −0.37% |
| vs2-fast vs WebP | −12.02% | −12.94% |
| vs2-archive vs WebP | **−13.40%** | **−14.51%** |
| vs2-archive vs cjxl e9 | −29.78% | −27.95% |
| base-archive vs WebP (context) | −10.46% | −11.51% |

Per-item vs2-archive vs base-archive: mandala −4.48%, coffer −4.08%,
crypt −3.85%, curved −3.86%, mirror −1.95%, helix −0.95%.
Per-item vs2-fast vs base-fast: mandala −7.31%, crypt −7.08%, mirror −6.24%,
coffer −5.50%, helix −3.70%, curved −2.47%.
vs2-fast beats base-**archive** on 5/6 pieces (all but helix, +0.98%) —
the work-vs2 "archive quality at fast cost" finding generalizes.
Best-of(vs2-fast, gctx-fast) = vs2-fast on every piece (417,514 total):
on cathedral, Gctx adds nothing over VS2; its value stays on
varying-alpha content (work-gctx alpha isolation −5.1%).
Context bar: fm4 cathedral6 total 384,803 (REPORT.md, Apache-2.0 archive
tier) — vs2-archive 410,985 is still +6.80% behind fm4 on this set.

Encode CPU totals (contended, upper bounds): base-fast 4.34 s, gctx-fast
5.21 s, vs2-fast 12.08 s, base-archive 127.68 s, vs2-archive 141.94 s,
WebP 7.65 s, cjxl e9 7.96 s. Decode ≈0.04–0.11 CPU-s/piece for all
HoloPress rows.

## Cross-learning notes (for Grok / integrator)

1. **Exact-first cascade value sets generalize across the whole cathedral
   set**, not just mirror/coffer: VS2 wins every piece at both tiers,
   never-worse holds, hdr[3]=11 chosen on all 12 vs2 rows. Remaining-four
   gain (−5.35% fast / −3.38% archive) matches the anchor pieces — no
   mirror/coffer cherry-pick.
2. **Winning VS2 channel order is content-dependent, keep both configs:**
   archive order o3 (G,R,B,A) won all six archive rows (coffer by only
   12 B over o2); fast o2 (G,R−G,B−G,A) won coffer/helix, o3 the rest.
   Dropping o2 would cost fast coffer/helix; dropping o3 would cost
   everywhere else.
3. **Gctx g2 is real but small on constant-alpha shader content**
   (−0.32% tournament total; wins mandala/crypt/helix/mirror by
   330–404 B, ties coffer/curved where palette/flat candidates already
   beat Mode G — gctx gate correctly skipped curved, ansG 73,151 vs
   limit 65,973). Isolation g2 total 448,961 reproduces work-gctx
   exactly. Do not stack-expect VS2+Gctx gains to add on cathedral:
   both models attack the same literal-residual redundancy, and VS2's
   exact-G sets subsume most of prevres' signal here. Stacking value,
   if any, is on varying-alpha frames where Gctx isolation was −5.1%
   and VS2's G-host was gated out — that is the untested combination.
4. **Curved is the flat-candidate piece**: base winner is flat var8
   (65,982, hdr[3]=3) at both tiers, Mode G isolation is 73,160/73,278.
   VS2 still beats it (64,353 fast / 63,438 archive) because VS2 trials
   against the tournament best, not just G. Any future candidate gated
   on "G competitiveness" alone (gctx-style) will miss curved-class
   pieces; gate on tournament-best instead.
5. **Helix is VS2's weakest piece** (−0.95% archive, only piece where
   vs2-fast loses to base-archive): base-archive's sweep already fits
   helix well. Mandala/crypt are the strongest (−4.48%/−3.85% archive,
   −7.3%/−7.1% fast) — deco/repeating-color structure is where exact-G
   membership sets pay most.
6. **cjxl e9 is not the bar on this content class** (585,260 total,
   loses every piece to WebP and to every HoloPress column); WebP
   lossless is, and vs2-archive beats it by 13.40% total. fm4 remains
   the size bar (+6.80% gap) at ~0.3 MB/s encode.

## Reproduce

```sh
cd ~/workspace/holopress/work-cath6
python3 bench.py   # all six items x 8 variants; cache-skips done rows
FORCE=1 python3 bench.py cathedral-nave-crypt base-fast,vs2-fast,gctx-fast,webp,cjxl-e9
```

Data: `results.jsonl` (48 rows: bytes, pass, sha256 of source RGBA,
enc/dec CPU, hdr3, chosen/cand log lines). Binaries are the existing lane
builds (md5 above); nothing was rebuilt or modified in work-vs2/work-gctx.
