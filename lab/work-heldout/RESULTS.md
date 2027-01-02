# Held-out corpus bench — RESULTS (2027-01-01/02)
Creator: Joshua Garrett Watts / Holowatts. Candidates only, no install/site.

Freeze before download: commit b2eef25 (manifest.jsonl sha256
0366d4dd…c7b45, seeds, gen.py, DESIGN.md). 600 images 256x256 RGBA8:
Tier A photo 240 (Open Images TEST, CC BY 2.0, author-split dev/test),
Tier B screenshot/flat/alpha/palette-text 240 procedural, Tier C
gradient/texture-noise 120 procedural. 300 dev frozen un-benched /
300 test benched. Images local only, never pushed.

Bench: merge15-fast + cjxl e9/e10 keep_invisible + WebP m6 exact + fm4
on all 300 test; merge14/15-archive on predeclared first-10-per-class
subset (70) — archive encode is compute-bound (see timeouts).
Hash-exact RGBA8 round-trip required.

## Totals (300 test, fast/rivals)
| codec | pass | total bytes |
|---|---:|---:|
| merge15-fast | 299/300 | 15,575,194 |
| cjxl-e9 | 300/300 | 14,972,342 |
| cjxl-e10 | 300/300 | 14,997,718 |
| webp-m6 | 300/300 | 16,400,884 |
| fm4 | 300/300 | 14,957,100 |
merge15-fast geomean/best-rival-per-item 1.0554 (n=300).
Archive subset (70): merge15-archive 65/70 pass, 2,965,626 B;
merge14-archive 65/70, 2,965,628 B (merge15 = merge14 −2 B here).
Archive geomean/best-rival 0.9378, wins 35/65 completed.

## Per-class geomean ratio (archive subset n=10/class)
| class | arch/best | arch/cjxl-e9 | fast/best |
|---|---:|---:|---:|
| alpha | 1.0377 | 0.9238 | 1.0912 |
| flat-art | 0.5832 | 0.5234 | 0.9073 |
| gradient | **2.4891 worst** | 2.0359 | 2.5905 |
| palette-text | 0.7044 | 0.4593 | 0.8595 |
| photo | 1.0290 | 1.0237 | 1.0425 |
| screenshot-ui | 0.6072 | 0.5601 | 0.6786 |
| texture-noise | 1.0098 | 0.9732 | 1.0204 |

## Findings / failures (counted, not dropped)
- **Gradient hole is real held-out**: smooth sine gradients fm4/cjxl
  crush us (e.g. 9,166 / 9,922 vs our 37,939). Prior "gradient" was a
  linear ramp — different regime. Worst class by far.
- Photo held-out: +2.9% arch / +4.3% fast vs best rival geomean —
  worse than Kodak/curated numbers. Alpha +3.8% arch (WebP best).
- Graphics classes dominate: flat −41.7%, screenshot −39.3%,
  palette-text −29.6% vs best rival (archive).
- Archive timeouts 600s: 5/70 (photo-test-000/004/005,
  alpha-test-001/002, both merge14/15) under VM contention; single
  retry also exceeded minutes — pathological encode cost, counted fail.
- merge15-fast hash FAIL 1/300: gradient-test-024. Not reproduced
  (re-run timed out under contention) — needs isolated repro.
- cjxl e10 total > e9 on this corpus (photo e10 worse than e9).
- 5–10% better on all fronts: NOT achieved held-out. Ahead on
  graphics, behind photo/alpha/gradient/texture.
