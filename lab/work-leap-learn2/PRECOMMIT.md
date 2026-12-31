# Pre-commit — HoloPress learned gate rerun (work-leap-learn2)
2026-12-31, written before any Kodak evaluation in this lane.
Creator: Joshua Garrett Watts / Holowatts.

## Corpus (Task A, done before this file)
- Source: Open Images validation metadata (2018_04,
  storage.googleapis.com/openimages/2018_04/validation/validation-images-with-rotation.csv;
  v6 CSVs 403). All 41,620 rows license = CC BY 2.0 per-image in metadata.
- Images fetched from AWS Open Images mirror
  (open-images-dataset.s3.amazonaws.com/validation/<id>.jpg, max dim 1024;
  Flickr originals 429/404). Manifest records source URL, original URL,
  landing URL, license, author, author profile, title, download date,
  sha256, bytes, dimensions, residual stats, split.
- Pool: 1,797 downloaded (583 MB), candidates OriginalSize 250KB–5MB,
  shuffled seed 20261231. Filter measured MED/subtract-green residual:
  G mean|r| in [3.2, 11], chroma mean|r| <= 3.2, min dim >= 448 ->
  801 eligible. Stratified select 640 (G bins [3.2,4)/[4,5)/[5,6.5)/[6.5,11]
  = 192/180/160/96 + fill), 221 MB kept, rejects deleted.
- Split whole images: 600 train / 40 val (stratified). Train G mean|r|
  mean 5.16, median 4.71; R-G 1.07, B-G 1.24. Val G mean 5.02.
- Images local only (corpus-oi/ gitignored); manifest.jsonl + aggregates
  are the shareable record. No DIV2K/Flickr2K/CLIC. Kodak test-only.
- No Joshua corpus-drive / procedural data in this run (label: OI-only),
  to isolate the distribution fix.

## Transform choice (clean data only)
Classical MED + activity-bucket logistic, fitted on clean train tiles,
clean val (12 held-out images, center 256 crops):
subtract-green 3.0985 bpsp vs YCoCg-R 3.0942 bpsp -> **YCoCg-R**.
(YCoCg-R roundtrip verified exact; gradcheck passed incl. new params.)

## Model + training (fixed now)
- 53 causal features (gate1 47 + WW/NN neighbor residuals per channel)
  -> 88 -> 88 -> 15, ReLU, 13,937 params, 13,740 MACs/px.
- 2-component discretized logistic mixture per channel over MED residuals,
  freq floor 1/65536; same-pixel cross-channel correction (6 params);
  NEW linear neighbor-residual mu correction (3x4 params, raw W/N/NW/NE
  residuals clipped +-64).
- Train: 1,280 steps x batch 16,384 (20.97M pixel-samples), tile 192
  random crop from random train image, flip/transpose, 10% mild sharpen,
  25% gain/offset, noise sigma in {0,0,0,0.5,1,1.5}. No blur.
  Adam, LR 3e-3 cosine to 8%, grad clip 5, weight decay 1e-5 matrices.
  Per-step seed 700000+step (resumable).
- Checkpoints every 128 steps. **Checkpoint selection by clean val bpsp
  only** (12 held-out val images, center 256 crops, 786k px).
  Kodak is not evaluated until training + selection are complete.

## Evaluation (fixed now)
- Gate: int-simulated Kodak 24 mean bpsp <= 2.80 (float also reported).
  Int sim: int8 weights/activations, activation steps calibrated on clean
  val only, outputs mu 1/16 / log-scale 1/64 / logit 1/16, lin 1/512,
  extra 1/64.
- Classical same-host: MED + activity-bucket logistic (YCoCg-R), fitted
  clean train, Kodak + val.
- Adapter oracle: kodim01/08/23 (same pre-committed set as gate 1),
  ranks 4/8, fit on test image, adapter bytes counted. Oracle label.
- References: cjxl e9 2.885, merge8 ~2.892, gate1 int-sim 3.629.
- Verdict language: proven / killed / still-blocked, honest either way.
  No REPORT/mainline/site edits, no git push (coordinator).

## Amendment 2026-12-31 (before any Kodak eval, step ~40 of run 1)
VM restarted mid-run (run 1 killed ~step 40, no checkpoint); shared-CPU
pace measured ~4.7 s/step at load ~14. Total steps 1,280 -> **640**
(10.49M samples, cosine completes) rather than an un-annealed partial
1,280. If clean val is still improving >0.01 bpsp over the last 128
steps, one extension phase (+256 steps, LR 8e-4 cosine, resume from
selected checkpoint) may be run, decided by val only, before Kodak eval.
Everything else unchanged.
