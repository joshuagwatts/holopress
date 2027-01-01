# HoloPress v3 B value sets — broad-corpus verification: PRE-COMMIT
2026-12-31. Creator: Joshua Garrett Watts / Holowatts.
Written BEFORE any broad-corpus eval. Question: does the learn_v3
exact-(R,G) B value-set gain generalize OFF the Kodak Photo-CD
lattice, where does it die, is it worth C integration?
Kodak is NOT re-evaluated (aggregates known; no tuning on test sets).
No parameter of the mechanism changes: host v2 ckpt_13.76M int-sim,
cap16, eps 20 contexts, switch >=1% + 2-bit header, exactly as
learn_v3_PRECOMMIT.md, reusing learn_v3.py collect/set_pass/
eval_image/aggregate by import (work-learn3 unmodified).
Quant calibration: Quant(net, features(val_rgb())) — the same
12-crop val calibration as learn_v3, calibration only.
Aggregates only in RESULTS.md; generic class labels; no
redistribution. Checkpoint/corpus local read-only.

## Corpus and protocol (frozen)
All pixels full-res decoded values, NO resizing/downscaling anywhere
(resampling would invent/destroy exact-color repeats, the very
quantity under test). Crops are deterministic center crops.
Sets reset per evaluated image/crop, as in learn_v3.

1. oi-val40-c256: all 40 Open Images val images (work-leap-learn2
   manifest split=val, corpus-oi), center 256x256 crop each.
   (First 12 = the earlier val set; also report oi-val28-c256 =
   the 28 excluding those 12, since the 12 served Quant calibration.)
2. oi-val40-c512: same 40, center crop min(512,H)xmin(512,W).
   Tests set accumulation at larger area on identical content.
3. photo-drive-c512: corpus-drive/photo-*.jpg (5 files), JPEG-decoded
   RGB, center 512x512 crop each.
4. alpha-rgb-c512: real-frames/alpha-1..4.png, center 512x512 crop,
   RGB planes evaluated AS-IS (including RGB under alpha=0);
   alpha channel NOT coded (host is RGB-only). Negative control:
   bpsp here is RGB-only and not a full RGBA rate.
5. footage-grain-c512: real-frames/footage-1..4.png, center
   512x512 crop, RGB as-is. Negative control (sensor grain).
   Plus footage-merge10crop: the exact work-cjxl2/corpus
   footage-{1,3}-crop512.rgba RGB planes merge10 coded (512x512),
   for the merge10 comparison only.
6. screenshot-full: exact work-cjxl2/corpus/screenshot-1.rgba RGB
   planes, full 1080x2280 (same pixels merge10 coded).
7. flat-full: flat-art-1.rgba full 1350x1080 and flat-logo-3.rgba
   full 1080x1080 RGB planes (same pixels merge10 coded; alpha
   channel not coded by host).
8. cathedral6-full: the six bench cathedral stills
   (work-cjxl2/corpus/cathedral-*.rgba, 480x270 each), RGB planes
   full frame (same pixels merge10 coded).

## Metrics per class (frozen)
Pixel-weighted aggregate bpsp (total bits / 3*total px):
host, normalized-base (none), forced exact, forced coarse,
switched; gain vs host (bpsp and %), set-only gain (none-switched),
switch mode counts, exact applied % and hit % (pixel-weighted),
mean distinct exact keys per image and distinct keys/px.
Per-image rows stay in local results.json; RESULTS.md aggregates.

## merge10 comparison rule (frozen)
Where the evaluated pixels are exactly an item in
work-merge10/archive-copybit.jsonl: merge10 bpsp-equivalent =
size_bytes*8/(3*w*h) (RGB bpsp convention; exact conversion).
Compare ONLY if that item's alpha is absent/constant (host codes
RGB only, merge10 codes RGBA); otherwise label not-comparable.
Note switched bpsp is float -log2 p (no ANS overhead, no model
side-info ~19.5KB uncounted, same convention as learn_v3), while
merge10 size is a real file: comparison is indicative, not a
shipped-size claim. Cropped classes (oi/photo/alpha/footage-c512)
have no same-item merge10 entry: not compared.

## Verdict criteria (stated in advance)
- Generalizes: oi-val28-c256 switched gain >= 2% vs host AND
  photo-drive gain > 0 with switch mostly choosing exact.
- Dies where: any class with forced-exact gain <= 0 or switch
  rejecting sets (mode=none) on most images is named as such.
- Worth C integration: judged on broad-photo gain magnitude vs
  decode cost (hash+P_V per applied px) — recommendation only,
  no C work here. No tuning, no re-runs with changed parameters;
  a crash resumes from per-item checkpoint with identical protocol.
