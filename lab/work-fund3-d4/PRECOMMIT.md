# HoloPress fund3 D4 orbit pooling — precommit (before any numbers)
Creator: Joshua Garrett Watts / Holowatts. Candidate only, no install/site/push.
Work only in this dir. Corpus read in place from ../work-heldout/corpus.

## Hypothesis
Residual statistics given causal gradient context are (approx.) invariant
under D4 (rotations/reflections = signed permutations of the gradient pair),
so pooling context counts over D4 orbits beats capacity-matched controls.
Note exactness caveat: only the transpose subgroup {id, swap W<->N} closes
on the raster-causal tap set {W,N,NW} with MED invariant; full D4 is a
statistical-isotropy claim, which is what is being falsified.

## Frozen design
- Data: held-out corpus DEV split only (300 imgs 256x256 RGBA8); TEST split
  untouched (no selection on it). Train/eval split inside dev: photo by
  author-hash mod 3 (eval=0, no author overlap), procedural by index mod 3
  (eval=2). Expect ~200 train / ~100 eval.
- Symbol: per RGB channel (alpha excluded), interior x=1..254,y=1..255,
  MED predictor median(W,N,W+N-NW), residual r = v - pred in [-255,255].
- Gradient context: gx = N-NW (horizontal), gy = W-NW (vertical).
  Signed log quantization, magnitude bins
  0,1,2,3-4,5-7,8-12,13-20,21-33,34-54,55-88,89+ -> mag 0..10,
  q = sign*mag in -10..10. Base unpooled context (qx,qy): 441 cells.
- Canonical symbol s = sign(dominant q) * r, dominant = larger |q|
  (tie -> qx; both zero -> s=r). Decoder knows (qx,qy) causally, so
  r = sign(dominant)*s exactly. All models code s (same symbol stream;
  only context grouping differs), except full-unpooled also codes s.
- Models (context = grouping of the 441 cells unless stated):
  1. D4: canonical (hi,lo)=(max|q|,min|q|) -> 66 contexts.
  2. Unpooled-full: 441. Unpooled-81: coarser signed quant mag0..4
     (9x9, MORE contexts than D4 = advantage to control).
     Unpooled-49: mag0..3 (7x7, fewer). 49/81 bracket the 66 count;
     signed-symmetric grids cannot hit 66 exactly (odd levels/axis).
  3. Random-orbit: random partition of 441 cells into 66 groups with the
     exact D4 orbit-size multiset, 8 seeds. Exact matched capacity.
  4. Orientation-label-only: (hi magnitude, octant of (qx,qy)) -> 81
     contexts; minor magnitude discarded, orientation kept.
  Diagnostics (not gate): transpose-only pooling (231), octant-only (9),
  global no-context (1).
- Primary metric: per-image ONLINE (prequential) MDL on eval images,
  counts reset per image (codec-realistic adaptation), prior =
  beta * P_global_train(s), beta=16, P(s|ctx) = (cnt_ctx(s)+beta*Pg(s)) /
  (cnt_ctx + beta). Bits/sample over RGB samples; also per class.
- Secondary: static train->eval cross-entropy, same prior form, counts
  from all train images (invariance-truth check; dilution negligible at
  ~38M train samples, so this favours unpooled by construction).
- Count tables reported: contexts x 511 symbol alphabet per model,
  orbit-size multiset, train/eval sample counts.
- Roundtrip: s->r identity on all eval samples; reconstructed interior
  RGB (pred+r) SHA-256 == original interior RGB SHA-256; symbol-stream
  SHA-256 recorded.

## Gate (cheap kill)
KEEP only if D4 online bits/sample beats EVERY matched control
(unpooled-81, random-orbit mean AND max seed, orientation-label-only)
by >= 0.005 bits/sample overall, and also beats random-orbit mean on
the photo class alone. Otherwise KILL (full D4 pooling as specified).
Transpose-only diagnostic reported either way; it cannot rescue a KILL
into KEEP, only suggest a narrower follow-up.
