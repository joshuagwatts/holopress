# HoloPress learned v3 — PerLIC-style decoder-collected value sets: PRE-COMMIT
2026-12-31. Creator: Joshua Garrett Watts / Holowatts.
Written BEFORE any v3 evaluation (val or Kodak). Source lever:
`LEVER.md` (true PerLIC value sets, arXiv:2611.37389 Sec. 3.3, as
summarized there; v2's neighbor-candidate sets are a different
mechanism and stay untouched inside the base pmf).
No training, no retraining, no checkpoint change. Host = v2
`ckpt_13.76M.npz`, int-simulated trunk (per-channel int8 scales,
calibrated on clean val only, exactly as `eval3.py kodak_int`),
subtract-green order G, R|G, B|G. Kodak test-only; Open Images val
(12 center 256 crops, same as RESULTS.md) for the val check.
No redistribution of data/checkpoints; no install/site/git.

## Mechanism (exact, frozen)
Blue channel only. Pixels in raster order, sets reset per image.
For the current pixel, R and G are already decoded (order G, R|G,
B|G), so the decoder knows the key and the B alphabet [0,255].

Base B pmf (alphabet-normalized form of the host B pmf):
- Host raw mass at residual r: p_raw(r) = (1-a)*p_mix(r) + a*mass_nb(r),
  with p_mix / a / neighbor mass exactly as `proto3.loss_gout`
  channel 2 (mu/ls clipping, 2-component logistic mixture,
  a = 0.9*sigmoid(.), neighbor weights softmax, candidates cand).
  Residual for candidate B value b: r_b = r_actual + (b - B_actual).
- Z = sum_{b=0..255} p_raw(r_b), computed analytically: mixture part
  telescopes via logistic CDFs between r_min-0.5 and r_max+0.5
  (r_min = r_actual - B_actual, r_max = r_actual + 255 - B_actual);
  neighbor part = sum of weights of candidates inside [r_min, r_max]
  (neighbor candidates correspond to neighbor B values, in range).
- p_base(b) = (p_raw(r_b) + f) / (Z + 256 f), f = 1/65536.
  This is the host pmf restricted to the decoder-known B alphabet
  with additive smoothing replacing the host max-floor; it is
  exactly normalized over b in [0,255]. G and R|G bits are the
  unchanged host bits. The host-vs-normalized-base delta is
  reported separately so the set gain is attributable (decomposition:
  host base -> normalized B base -> +sets).

Value set: decoder maintains, per key, the set V of B values already
decoded under that key earlier in this image (strictly causal).
Two key modes, evaluated as separate complete passes:
- exact: key = (R, G)
- coarse: key = (R>>1, G>>1)  (one low bit dropped per channel)

Set coding, applied only when 1 <= |V| <= CAP (CAP = 16, below):
- P_V = sum_{v in V} p_base(v)
- if B in V:  p_set(B) = (1-eps) * p_base(B) / P_V
- if B not in V: p_set(B) = eps * p_base(B) / (1 - P_V)
  (exactly normalized over the B alphabet for any eps in (0,1))
- if V empty or |V| > CAP: p_set(B) = p_base(B) (no escape coded)
After coding each pixel, B is inserted into V for its key.
Storage cap: at most CAP+1 = 17 values stored per key; once a set
exceeds CAP it is marked overflow, never applied again for that key
(sets only grow), and no further values are stored. Decoder memory:
<= 65536 exact keys (16384 coarse) x <=17 bytes + overhead.

## Escape probability eps (frozen)
Adaptive per context, reset per image and per mode.
Context = (|V| bucket) x (P_V bucket), 5 x 4 = 20 contexts:
- |V| buckets: [1], [2], [3-4], [5-8], [9-16]
- P_V buckets: [<0.2], [0.2,0.5), [0.5,0.8), [>=0.8]
- eps init per P_V bucket = model-implied escape at bucket midpoint:
  0.90, 0.65, 0.35, 0.10 respectively (same for all |V| buckets).
- Update after each applied pixel, outcome y=1 if escape (B not in
  V) else 0: eps += (y - eps)/64, then clamp eps to [1/256, 255/256].
  (Float prototype form; a Q12 integer form with the same rate/clamp
  must be specified and verified before any C claim, per LEVER.md.)
No eps parameter is tuned on val or Kodak; the values above are
fixed by this note.

## Per-image switch (frozen)
Encoder evaluates three complete modes per image: none (normalized
B base, no sets), exact, coarse. It selects exact/coarse only if
that mode's total image bits (all channels) save >= 1% versus none;
if both qualify it takes the smaller; otherwise none.
A 2-bit header signalling the mode is counted in every v3 total
(none/exact/coarse/switched). The host baseline (no v3 layer, no
header) is reported alongside for the gain calculation.
"Switched" = the product configuration. Forced exact/coarse totals
are also reported (they show the unprotected general-photo effect).

## Protocol and kill criteria (frozen)
1. Synthetic sanity only (constant / random / two-value-lattice
   images): normalization, causal-set logic, base-bits agreement
   with `proto3.forward`. No val/Kodak numbers before this passes.
2. Val check FIRST (int-sim, 12 val crops): host base, normalized
   base, forced exact, forced coarse, switched.
   MUST NOT REGRESS: switched val bpsp <= host val bpsp + 0.001
   (header allowance). If it regresses beyond that, STOP: no Kodak
   eval, report the val failure. Forced-mode val deltas are
   reported honestly either way (expected small: LEVER.md predicts
   roughly -0.01..-0.03 bpsp general-photo, possibly ~0 after the
   1% switch; val has no Photo CD lattice).
3. Exactly ONE Kodak eval (24 images, int-sim, same Quant
   calibration on val): host base (without sets), normalized base,
   forced exact, forced coarse, switched; aggregate bpsp only in
   the report (per-image rows local JSON only, not redistributed).
   No parameter change, re-run, or mode addition after seeing Kodak.
   (Incremental per-image saving exists only so a crash/restart
   resumes the same single eval without re-scoring finished images.)
4. KILL if Kodak gain < 0.27 bpsp, gain = host base bpsp - switched
   bpsp. Also report set-only gain (normalized base - switched) and
   the <=2.80 gate verdict; if total gain >= 0.27 but set-only
   gain < 0.27, label the lever claim marginal/not proven at 0.27
   even if the gate passes.
5. Honest labeling regardless of outcome: a Kodak pass here is
   Photo-CD-lattice/structure capture (published general saving
   ~0.79% over 250 images), not evidence of a general-photo leap;
   val delta is reported next to the Kodak delta. No C integration
   claim from this prototype.
