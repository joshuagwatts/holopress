# HoloPress fundamentals falsify lane 1 — parameterized 2D program grammar

Creator: Joshua Garrett Watts / Holowatts. Date: 2027-01-01/02.
Lab only: no install/site/push, no corpus redistribution (images read in
place from work-cjxl2/corpus + work-flat2/corpus.py; item names/sizes
only below). REPORT.md tail + hpbench corpus layout read first;
merge15-archive sizes from work-merge15/archive.jsonl are the host
reference.

## Verdict: KILL

Parameterized 2D tile programs (const / affine plane / quadratic /
periodic / 2-color shape / copy-with-affine-transform, oracle-selected
per tile, program+params+selection+residual all counted) do not beat a
plain causal Paeth residual baseline under an identical residual coder
on held-out data, and sit ~2.15x above merge15-archive where a
reference exists. Both pre-committed KEEP gates fail by wide margins,
on every held class (cathedral incl. helix, flat-art, screenshot,
photo, footage). No niche class exception. Do not build a host
integration trial on this grammar.

Held-out aggregate (8 items, generous param accounting):
grammar 1,952,835 B vs paeth 1,495,280 B (**1.306x**, gate was
<=0.97x best control); reference subset grammar 1,724,168 B vs
merge15 801,718 B (**2.151x**, gate was <=1.05x).

## Question / pre-committed gates

Are tiles/regions cheaper as parameterized 2D programs than
matched-capacity controls, on held-out data? KEEP iff held aggregate
grammar (generous entropy-coded param accounting) <= 0.97 x best
control (paeth / matched-capacity PCA) AND <= 1.05 x merge15-archive
on the subset with a reference; otherwise KILL. Gates were written in
grammar.py's docstring before the held-out run. A single class beating
merge15 would be a niche exception, not a KEEP — none did.

## Method

- Per 32x32 tile, one primitive, params per channel: const; affine
  plane; quadratic; periodic (plane + sin/cos in x and y, period in
  {8,12,16,24,32}); 2-color shape (half-plane 16 angles x 16
  thresholds / disk / rect, region-mean colors; prescreened to tiles
  with <=160 unique RGB colors); copy-with-transform from a causal
  neighbor tile (left/above/above-left/mirrored-left/mirrored-above),
  pred = gain*src + a + b*x + c*y, gain step 1/64. Regression coefs
  quantized step q=2, predictor rounded/clipped. Oracle selection per
  tile by selection-proxy bits + param bits (selection counted).
- Residual: zigzag, per-method min(planar, interleaved) layout
  (1 layout bit counted), LZMA preset 6 — one shared residual coder
  for grammar and every control.
- Param accounting, both reported: (a) universal code per quantized
  coef (decodable as-is); (b) generous: per-coef-position empirical
  entropy + 16 b/position header + 3 b/tile selection. Verdict uses
  (b); (a) is only ~0.6% higher in aggregate, so accounting choice
  does not drive the verdict.
- Controls, same residual coder: paeth causal baseline (zero side
  info); PCA matched-capacity (randomized-SVD basis learned on train
  tiles only, fixed codec basis like the grammar primitive
  definitions; K=5 chosen so train param bits 40,759 ~= grammar
  38,880, +4.8% to PCA); permuted-program (grammar predictions
  permuted across tiles, identical param bits = random-program
  control); shuffled-pixel (pixels permuted within tile, grammar
  refit — destroys 2D structure, keeps histogram; 4-item subset,
  CPU-bound).
- Held-out protocol: T/q/layout/selection-score/PCA-K selected on
  train only, frozen, then held items evaluated once per frozen
  config (v1/v2 sensitivity below). Train: cathedral-nave-mirror,
  flat-art-13, screenshot-top crop, photo-ish. Held:
  cathedral-nave-helix/curved/coffer/crypt, flat-art-1,
  screenshot-bottom crop, photo-phone center crop, footage-1-crop512.
  Screenshot halves are 768x768 crops of each half (CPU bound under
  lane contention; halves not fully independent — stated);
  photo-phone is a 768x768 center crop. Per-tile program choice on a
  held item is encoding with counted bits, not training.
- Hash-exact: helix grammar encoding serialized to an actual byte
  stream (program records as varints + LZMA residual blob), decoded
  from the stream alone: 99,993 B serialized vs 99,217 B generous
  estimate / 99,400 B universal estimate (accounting honest to
  <0.8%), SHA-256 recon == orig
  `541ae540bf8387ff620cd4b0355c35490b82c994d6207714df0f290f6d19c903`
  ROUNDTRIP PASS (roundtrip.log). Synthetic shape/copy/periodic/
  const/plane roundtrips also PASS.

## Train selection (all decisions train-only)

- Tile size / coef step (planar layout, generous accounting, train
  4): T32 q2 403,671 < T32 q1 403,918 < T16 q1 420,264. T16 lost on
  every train item. Frozen T=32, q=2.
- Residual layout: paeth preferred interleaved (237,232 vs planar
  263,576 on mirror+photo-ish); grammar preferred planar on
  flat/screenshot/photo. Frozen: per-method min-layout, 1 bit counted
  (fair to every method).
- Selection proxy: v1 residual histogram-entropy; a train-only check
  found diff-histogram entropy much better on cathedral mirror
  (89,835 vs 104,965) but much worse on photo-ish (142,989 vs
  119,949 min-layout); combined score 0.5*(hist+diffhist) best on
  train aggregate min-layout (364,617 vs hist 366,939 vs diffhist
  ~374.8k). Frozen score=both for held v2; held v1 (hist,
  interleaved-only) is reported as sensitivity — same verdict.
- PCA capacity: K=2/4/5/6/8 train param bits
  16,482/32,827/40,759/48,569/64,418 vs grammar 38,880 -> K=5.

## Held-out results (v2 frozen config; bytes, generous accounting)

| item | grammar | grammar-uni | paeth | PCA K5 | permuted | shuffled-px | merge15 | gram/paeth | gram/merge15 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cathedral-nave-helix 480x270 | 99,217 | 99,400 | 99,208 | 203,202 | 108,873 | 140,383 | 54,978 | 1.000 | 1.80 |
| cathedral-nave-curved | 107,113 | 107,378 | 96,796 | 240,865 | 112,405 | – | 59,151 | 1.107 | 1.81 |
| cathedral-nave-coffer | 108,442 | 108,722 | 102,740 | 227,390 | 117,286 | – | 57,397 | 1.055 | 1.89 |
| cathedral-nave-crypt | 107,351 | 107,596 | 95,304 | 208,736 | 121,383 | – | 57,343 | 1.126 | 1.87 |
| flat-art-1 1350x1080 | 702,268 | 706,764 | 491,744 | 1,286,902 | 927,928 | 1,251,607 | 310,625 | 1.428 | 2.26 |
| screenshot-bottom crop 768x768 | 87,960 | 89,520 | 86,368 | 388,659 | 90,408 | 179,717 | – | 1.018 | – |
| photo-phone crop 768x768 | 140,708 | 143,012 | 82,980 | 355,277 | 157,336 | 250,530 | – | 1.696 | – |
| footage-1-crop512 | 599,776 | 601,354 | 440,140 | 615,726 | 661,332 | – | 262,224 | 1.363 | 2.29 |
| **aggregate** | **1,952,835** | **1,963,746** | **1,495,280** | **3,526,757** | **2,296,951** | subset below | ref below | **1.306** | **2.151** |

- Cathedral-4 subtotal: grammar 422,123 vs paeth 394,048 vs merge15
  228,869. Helix is the grammar's best item and it only ties paeth.
- Controls behave as controls should: permuted-program +17.6%
  aggregate vs grammar (programs carry real locality), shuffled-pixel
  +76.9% on its 4-item subset (1,822,238 vs grammar 1,030,153;
  2D structure is real). The grammar captures structure — just far
  less than causal pixel prediction already does.
- PCA control is very weak (mixed-class basis, mean-tile predictor);
  beating it (grammar is 0.55x PCA) proves little. Paeth is the
  binding control, and grammar loses to it on 7/8 held items, ties
  helix.
- Primitive mix is const-dominated where grammar is closest
  (screenshot 523/576 const, cathedral ~90/135 const): the wins are
  flat-region constancy the host already exploits, not program
  structure. Where programs are chosen often (flat-art plane/quad/
  copy, photo shape 323/576, footage periodic 160/256) grammar loses
  worst — smooth/periodic/shape fits leave residuals whose spatial
  structure LZMA (and by extension a causal mixer) codes worse than
  Paeth residuals.
- Sensitivity v1 (hist proxy, interleaved-only): aggregate grammar
  2,017,780 vs paeth 1,539,492 (1.311x), ref ratio 2.197x. Selection
  proxy + layout improvements bought 3.2% aggregate; the gap is
  ~30% to paeth and ~115% to merge15. Proxy choice is not the
  explanation.
- A context-entropy residual estimate H(r | left/up magnitude
  buckets) was computed and discarded: it is not a lower bound
  (LZMA dictionary coding beats it everywhere, e.g. helix grammar
  ctx 187,800 vs actual 99,217). Not used in the verdict.

## Interpretation / gate for any revival

The falsified claim is the standalone/oracle form: tiles are not
cheaper as parameterized 2D programs + residual than as causal
residuals, at matched side-info, held-out. Caveat stated plainly:
the residual coder here is LZMA, weaker than the host mixer — but
that weakness applies equally to the paeth control, and merge15
(2.15x below grammar) shows what the host already extracts from
causal prediction. A grammar predictor that cannot beat Paeth under
a shared coder has no demonstrated signal to add inside the host
mixer; host integration would be building on a negative oracle.

Reopen only if a materially different grammar (e.g. true bit-cost
selection inside the host mixer, region segmentation instead of
fixed tiles, or primitives fitted to host-residual domain) first
passes this cheap gate on TRAIN items with exact serialized bytes:
beat paeth+shared-coder by >=10% aggregate across cathedral/flat/
screenshot/photo train items AND reach <=1.20x merge15 on train
cathedral+flat-art items. Until then: KILL, no host trial, no
format work.

## Files (work-fund1-grammar/)

grammar.py (grammar + controls + corpus loaders), train2.py +
train.log (T/q/layout selection), score_test.py/score_test2.py + logs
(selection-proxy check), held.py + held.log/held.json (v2 frozen),
held_v1.log/held_v1.json (sensitivity), roundtrip.py + roundtrip.log
(hash-exact serialized proof). CPU note: runs were heavily contended
by parallel lanes (load ~10-19 on 4 cores); sizes/hashes are
deterministic, timings not reported.
