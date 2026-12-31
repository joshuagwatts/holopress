# HoloPress learned gate rerun — license-clean grainy corpus
2026-12-31. Creator: Joshua Garrett Watts / Holowatts.
Work only in `work-leap-learn2/`. No mainline/site/REPORT change, no git push.
Config pre-committed in `PRECOMMIT.md` before any Kodak evaluation
(one amendment, step-count only, also pre-Kodak). Numbers: `results2.json`,
`train_hist2.json`, `corpus_stats.json`, logs.

## Verdict: GATE FAILED again — but now informative. This configuration is killed.

| measure | bpsp (Kodak 24, held out) |
|---|---:|
| **gate threshold** | **≤2.80** |
| cjxl e9 reference | 2.885 |
| merge8 (≈+0.25% vs cjxl) | ≈2.892 |
| gate 1 int-sim (smooth phone corpus) | 3.629 |
| **this rerun, float** | **3.186** (+10.4% vs cjxl) |
| **this rerun, int-simulated** | **3.185** (+10.4% vs cjxl) |
| classical same host (MED + activity-bucket logistic, fitted clean train) | 3.471 |
| adapter oracle r4, 3 imgs, bytes counted (label: oracle) | 3.302 → 3.233 avg |

The distribution fix worked and was worth −0.44 bpsp (3.629 → 3.185), and
the learned head now beats its classical same-host baseline by 8.2% on
Kodak (gate 1: 5.7%). It still misses the gate by 0.385 bpsp and trails
cjxl by 10.4%. Unlike gate 1, this miss cannot be blamed on an 8× residual
mismatch (diagnostics below): residual scale is now matched within ~13%,
adapter recalibration headroom collapsed from −0.42 to −0.07 bpsp, and
clean-val bpsp plateaued (2.723 @ 6.29M samples → 2.711 @ 12.58M). The
binding constraint is now the architecture/host — MED predictor, 53 hand
features, 88-wide MLP, no recurrent state, no value sets, JPEG-trained —
not the corpus. **Do not proceed to C, and do not re-run this configuration
with more of the same.** Lane 1 revives only as a new gate with a
materially stronger host (below); as specified, it is killed, and the
lane is still-blocked on architecture, no longer on data.

## Task A — corpus acquired (license-clean, provenance manifest)

- Metadata: Open Images validation CSV (2018_04, storage.googleapis.com;
  v6 CSVs returned 403). All 41,620 rows carry per-image
  `License = https://creativecommons.org/licenses/by/2.0/` — verified from
  metadata, not assumed. No CC0/public-domain rows exist in this split.
- Images: Flickr originals dead (429/404); fetched from the AWS Open
  Images mirror (`open-images-dataset.s3.amazonaws.com/validation/<id>.jpg`,
  max dimension 1024, JPEG). `manifest.jsonl` (640 rows) records per image:
  image id, source URL, original URL, landing URL, license, author (present
  640/640), author profile URL, title, download date (2026-12-31), sha256
  (spot-verified), bytes, dimensions, residual stats, split.
- Pool: 1,797 candidates downloaded (583 MB; OriginalSize 250KB–5MB,
  shuffle seed 20261231). Measured MED/subtract-green residual filter:
  G mean|r| ∈ [3.2, 11], chroma mean|r| ≤ 3.2, min dim ≥ 448 → 801 eligible.
  Stratified select 640 (G bins [3.2,4)/[4,5)/[5,6.5)/[6.5,11] =
  192/180/160/96), 221 MB kept, rejects deleted. Split whole images:
  **600 train / 40 val** (stratified by G bin).
- Residual stats (MED, subtract-green, mean|r| per image, then averaged):

  | set | G mean | G median | R−G | B−G |
  |---|---:|---:|---:|---:|
  | train (600) | 5.16 | 4.71 | 1.07 | 1.24 |
  | val (40) | 5.02 | 4.53 | 1.02 | 1.06 |
  | Kodak 24 (diagnostic, post-eval) | 5.81 | 5.00 | 1.25 | 1.40 |
  | gate-1 training tiles | ≈1.0 | — | — | — |

  Corpus G is ~11% below Kodak mean (median within 6%), chroma ~13% below —
  Kodak-like, vs gate 1's ~8× smoother. Caveat: residual *magnitude* matches,
  residual *character* differs — 1024px recompressed JPEG detail vs Kodak
  film grain. Kodak is intrinsically less predictable at the same residual
  scale (classical: val 3.094 vs Kodak 3.471, +12%; learned: val 2.711 vs
  Kodak 3.186, +18%).
- Images are local only: `corpus-oi/` (212 MB) and the metadata CSV are in
  `.gitignore`; manifest + aggregates are the shareable record. Corpus is
  NOT redistributed in git. Checkpoints are derived from CC BY 2.0 images —
  local only. No DIV2K/Flickr2K/CLIC. Kodak test-only, never trained or
  selected on. No Joshua corpus-drive/procedural data this run (label:
  Open-Images-only) to isolate the distribution fix.

## Task B — model, training, selection

- Transform chosen on clean data only: classical activity-logistic val
  subtract-green 3.0985 vs **YCoCg-R 3.0942** → YCoCg-R (roundtrip exact).
- Joint per-pixel MLP: 53 causal features (gate-1 47 + WW/NN neighbor
  residuals per channel) → 88 → 88 → 15, ReLU, **13,937 params,
  13,740 MACs/px** (inside 5–15k decode budget). 2-component discretized
  logistic mixture per channel over MED residuals, freq floor 1/65536,
  same-pixel cross-channel correction (6 params), NEW linear
  neighbor-residual mu correction (3×4 params; learned NW/NE coefficients
  ≈0.08–0.12, W/N small — sane OLS-like shape). Gradcheck passed including
  new params; optimized feature extractor verified identical to reference.
- Training: 640 steps × batch 16,384 (10.49M pixel-samples; amended from
  1,280 after a VM restart killed run 1 ~step 40 and shared-CPU pace
  measured ~4.7 s/step), tile-192 random crops, flip/transpose, 10% mild
  sharpen, 25% gain/offset, noise σ ∈ {0,0,0,0.5,1,1.5}, no blur. Adam,
  LR 3e-3 cosine. Val-improvement criterion in the amendment was met
  (512→640: −0.017), so one pre-committed extension phase ran:
  +256 steps at LR 8e-4 cosine (14.68M total).
- Checkpoint selection by **clean val only** (12 held-out val images,
  center 256 crops, 786k px — representative grainy val, fixing gate 1's
  smooth-corner flaw):

  | samples | val bpsp |
  |---:|---:|
  | 2.10M | 2.913 |
  | 4.19M | 2.789 |
  | 6.29M | 2.723 |
  | 8.39M | 2.731 |
  | 10.49M | 2.714 |
  | **12.58M (selected)** | **2.711** |
  | 14.68M | 2.716 |

  Val plateaued after ~6M samples; more same-distribution training is not
  the lever (last doubling bought 0.012 bpsp).

## Int simulation vs float

Int8 weights/activations (activation steps calibrated on clean val only),
outputs mu 1/16 / log-scale 1/64 / logit 1/16, lin 1/512, extra 1/64.
Kodak int **3.185** vs float 3.186 (−0.04%, noise-level); val int 2.716 vs
float 2.711 (+0.21%). Integer decode remains a non-issue, as in gate 1.

## Adapter oracle (fit ON test image, adapter bytes counted — oracle, not a claim)

Low-rank trunk→head adapter, pre-committed kodim01/08/23, int8-quantized:

| image | base | r4 incl. bytes (441 B) | r8 incl. bytes (853 B) |
|---|---:|---:|---:|
| kodim01 | 3.374 | 3.302 | 3.293 |
| kodim08 | 3.670 | 3.603 | 3.616 |
| kodim23 | 2.860 | 2.795 | 3.021 (unstable) |
| avg | 3.302 | **3.233** | — |

Adapter gain is now −0.07 bpsp, in line with published adapter gains on a
well-calibrated base — vs gate 1's −0.42 recalibration artifact. There is
no adapter path from 3.185 to the ≤2.70 adapter target; the base itself is
0.39 short of the untuned gate.

## Diagnostics: what the rerun proved

1. **Data was gate 1's dominant failure, and fixing it was worth −0.44
   bpsp.** Residual scale matched, val representative, adapter headroom
   normalized, learned-vs-classical margin widened (5.7% → 8.2% Kodak,
   12.4% on clean val).
2. **The remaining 0.39 bpsp to the gate is architecture/host.** Val
   plateau + tiny adapter gain + matched residuals leave: MED base
   predictor (mu correction still small), no true recurrent state, no
   value-set renormalization, 88-wide trunk over hand features, and
   JPEG-detail training vs film-grain test character. Sample count and
   int quantization are exonerated.
3. Kodak remains harder than matched-residual JPEG val for both classical
   (+12%) and learned (+18%) — future gates should expect a val→Kodak
   offset of roughly +0.38–0.48 bpsp for this host family and set val
   targets accordingly, instead of reading val ≈ gate as success.

## What a credible next gate would need (new pre-commit, not a continuation)

1. Stronger host first, measured classical-vs-classical before any learned
   head: OLS/GAP-class predictor or direct-mu with larger scale, true
   recurrent state, value sets — the named PerLIC/FMT ingredients this
   prototype still lacks.
2. Training data closer to test character: native-resolution, minimally
   compressed natural photos (the 1024px JPEG mirror caps detail character
   even when residual magnitude matches), larger and more diverse, same
   CC BY/CC0 + manifest discipline — this lane's corpus pipeline is reusable.
3. Gate unchanged: ≤2.80 bpsp int-sim untuned Kodak + credible adapter
   path to ≤2.70. Until a host change plausibly worth ≥0.4 bpsp is on the
   table: **lane 1 not proven; this configuration killed; still-blocked
   on architecture/host, not on data.**
