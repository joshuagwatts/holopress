# HoloPress learned trunk — fixed-point CDF evaluator specification
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.

Closes the open dependency in `../work-v3int/SPEC.md` §10: how the
trunk delivers **bit-identical CDF integers** to encoder and decoder.
Everything downstream of the CDF (B value-set layer, eps Q14, range
coder) is already specified there and unchanged. This document
specifies the evaluator from integer mixture parameters to CDF
boundary values. Reference implementations: `cdf_int.py`
(scalar + vectorized, must agree exactly) and `cdf_eval.c`
(C, byte-identical CDFs on test vectors). Measured tax/cost:
`RESULTS.md`. Pre-commit: `PRECOMMIT.md` (+ amendments).

## 1. Interface (per pixel, per channel)
Channel order G, R|G, B|G (subtract-green). The coded symbol is the
channel **value** v ∈ [0,255] for every channel. Residual
r = T − pred (T = G / R−G / B−G); value v maps to residual
rmin + v where **rmin = r_actual − v_actual** (decoder-known:
rmin_G = −pred_G, rmin_R = −G − pred_RG, rmin_B = −G − pred_BG).

The trunk emits, per pixel/channel, integers only:
```
mu1, mu2   : int32 Q12, clipped [-262144, 262144]        (mu in [-64,64])
ls1, ls2   : int32 Q12, clipped [-6144, 20480]           (log-scale in [-1.5,5])
w_logit    : int32 Q12, clipped [-49152, 49152]          ([-12,12])
a_logit    : int32 Q12, clipped [-49152, 49152]
wv_logits[6]: int32 Q12, clipped [-524288, 524287]       ([-128,128))
cand[6]    : int32 neighbor candidate residuals (decoder-known)
rmin       : int32 (decoder-known, above)
```
Clips are part of the evaluator (applied identically both sides),
matching the float host's parameter clips for mu/log-scale. Softmax
logits are **not** clipped to [-12,12]: host logits reach ~80 and
clipping destroys softmax differences (found on calibration data,
PRECOMMIT amendment 1). Sigmoid logits saturate, so [-12,12] loses
≤6 Q20 ulp.

Output: CDF boundary values `CDF_at(k)`, k=0..256, integers,
CDF_at(0)=0, CDF_at(256)=TOT, strictly increasing (freq ≥ 1).
TOT is a format parameter: **32768** (work-v3int default) or
65536 / 262144 (measured options, §8). CDF values fit uint32 for
all three; uint16 only for TOT=32768 (514 B buffer if materialized).

**Pointwise evaluation is normative-equivalent to materialization.**
`CDF_at(k)` is a pure function of the interface integers; a decoder
may materialize CDF[257] or evaluate boundaries on demand (binary
search: 8 evaluations + 2 for freq; B set layer: freq at ≤16 set
values + escape search). Both give identical integers. Measured C
cost strongly favors pointwise (§9, RESULTS.md).

## 2. Probability model being evaluated (unchanged from host)
```
s_i = exp(ls_i);  w = sigmoid(w_logit);  a = 0.9*sigmoid(a_logit)
wv = softmax(wv_logits)
mixCDF(x) = w*sigmoid((x-mu1)/s1) + (1-w)*sigmoid((x-mu2)/s2)
nb(b) = sum_j wv_j * [0 <= cand_j - rmin <= b]     (in-alphabet only)
F(b)  = [ (1-a)*(mixCDF(rmin+b+0.5) - mixCDF(rmin-0.5))
          + a*nb(b) + (b+1)/65536 ] / denom
denom = numerator at b=255
CDF_at(k) = 0 (k=0); TOT (k=256);
            k + floor((TOT-256)*F(k-1))  otherwise
```
Out-of-alphabet candidates contribute no neighbor mass anywhere
(the float p_base definition; mass is renormalized by denom).
The CDF rule is work-v3int §3 (uniform-mixture floor): freq ≥ 1
and sum = TOT by construction for any nondecreasing F.

## 3. Fixed-point arithmetic (all integer, exact)
Internal probability scale Q20 (2^20). Per pixel/channel precompute:
```
inv_i  = exp(-ls_i) in Q24            (§4 table+interp)
sat_i  = ceil(2^40 / inv_i)           (saturation dx threshold, Q12 units)
w      = sigmoid_q20(w_logit << 2)    (Q12 logit -> Q14 argument)
a      = (9*sigmoid_q20(a_logit << 2) + 5) // 10
e_j    = exp_q20(wv_logits[j] - max(wv_logits))     (§4)
wv_j   = (e_j * floor(2^40 / sum(e))) >> 20         (Q20)
mix_lo = mix_cdf_q20(rmin*4096 - 2048)
denom_q = num_q20(255)                (>= 4096 by the floor term)
recip  = floor(2^40 / denom_q)
```
Boundary evaluation:
```
mix_cdf_q20(x_q12):
  s_i = Q20 if x_q12-mu_i >= sat_i; 0 if x_q12-mu_i <= -sat_i;
        else sigmoid_q20(round_shift((x_q12-mu_i)*inv_i, 22))
  return (w*s_1 + (Q20-w)*s_2 + Q20/2) >> 20
num_q20(b):
  dmix = max(mix_cdf_q20((rmin+b)*4096+2048) - mix_lo, 0)
  return ((Q20-a)*dmix + Q20/2)>>20 + (a*nb_q20(b) + Q20/2)>>20 + (b+1)*16
CDF_at(k) = k + ((TOT-256) * min((num_q20(k-1)*recip)>>20, Q20)) >> 20
```
`round_shift(v,sh)` = round(v/2^sh), half away from zero, exact.
`nb_q20(b)` = sum of wv_j over in-alphabet candidates with
cand_j-rmin <= b (≤6 terms; sorted cumulative points in C).
Saturation shortcut is **exact**: dx >= sat_i implies the Q14
sigmoid argument >= 16, where sigmoid_q20 returns Q20 anyway
(and 0 at the low end); it changes cost, never values.

Widths: dx Q12 |dx| ≤ ~2.6M; dx*inv ≤ ~2e14 (int64). Q20 products
≤ 2^40 (uint64). num*recip ≤ ~2.8e14. No float, no libm, no
platform-dependent rounding anywhere in the evaluator. Signed
right shift of negative values is floor division (arithmetic
shift); implementations must use floor semantics (C: gcc/clang
arithmetic shift; the one place it matters is inv_s interpolation
and round_shift, both written to be explicit).

## 4. Normative constant tables (shipped, hashed)
Decoders do **not** compute exp/sigmoid. Three uint32 tables,
generated once from these double formulas (round half away from
zero), shipped as constants (`cdf_tables.h`, 23 KB):
```
SIG_LUT[i]   = round(sigmoid(-16 + i/64) * 2^20),  i=0..2048
EXP_LUT[i]   = round(exp(-16 + i/128) * 2^20),     i=0..2048
INV_S_LUT[j] = round(exp(-(j-384)/256) * 2^24),    j=0..1665
tables sha256 (u32le SIG|EXP|INV_S) =
  2a2f405d87054d7e2d47de5719dec1b191d76ec91e7cb900c6319e6a7a65f34f
```
Evaluation with linear interpolation (exact integer rules in
`cdf_int.py`/`cdf_eval.c`):
- sigmoid_q20(t_q14): clamp t to [-16,16]; LUT step 1/64, interp
  on low 8 bits. Max error vs true sigmoid 3.2e-6 (measured).
- exp_q20(d_q12), d<=0: d<-16 -> 0; LUT step 1/128, interp on
  low 5 bits. Max abs error 7.6e-6.
- inv_s_q24(ls_q12): table on floor(ls*256) grid (step 1/256 in
  ls), interp on low 4 bits. Max rel error 9.2e-6 (at ls≈5,
  where t is small and CDF impact negligible).
Table regeneration (`gen_tables.py`) must reproduce the hash;
a different hash is a different format version.

## 5. Conversion from the current int-sim host (measurement only)
Current host oadj is float (int-sim trunk + float adjust). For tax
measurement it is converted: clip per §1, round to Q12 grid
(half away from zero). That requantization is included in the
measured tax. A production trunk must **emit the §1 integers
directly**; §7 lists what that still owes upstream.

## 6. Determinism audit
Operations: table reads, int32 compares/adds, int64 multiplies,
shifts, 3 uint64 divisions per pixel/channel in precompute
(sat_1, sat_2, recip_e) + 1 (recip) — all in chan_init, none per
boundary. No hash-order dependence (neighbor points sorted by
value index; duplicates accumulate). Same interface integers ->
same CDF integers on any platform with 32/64-bit integers.
Verified: scalar Python == vectorized Python (3000 random
parameter sets incl. extremes, all TOTs) == C (fixed vectors,
FNV-1a hash of all 257 CDF values × 4 vectors identical).

## 7. What remains owed upstream (not claimed here)
This spec starts at integer mixture parameters. A full integer
codec still owes the trunk-side spec that produces them
bit-identically: feature extraction scaling/clipping, int8
matmul accumulation + requantization scales (currently float
per-channel scales), recurrent state sigmoid/tanh, EMA states
(already fixed-point in int-sim), and the adjust stage
(tanh(R/6) cross-channel shifts, lin neighbor-residual shifts).
Design requirements for that spec, from this lane's measurements:
emit mu/ls/logits directly on the Q12 grid (adjust folded in
integer arithmetic; tanh(R/6) is a 511-entry table over integer
R), and quantize activation/weight scales to powers of two or
Q-format rationals so matmul requantization is shifts. Until
then, "integer codec" claims cover CDF evaluation + set layer +
range coder, with trunk parameters as the stated boundary.

## 8. TOT choice (measured, RESULTS.md)
work-v3int chose TOT=32768 from B exact-set-mode tax alone
(+0.00076 bpsp). All-channel accounting changes the picture:
the uniform-mixture freq floor (256/TOT mass) taxes every
channel coded without sets. Evaluator error itself is ~0;
the tax is freq quantization + alphabet normalization.
TOT=65536 halves the floor mass and stays inside the existing
range coder's total ≤ 65536 invariant; TOT=262144 needs a
range-coder invariant change (q >= 64) and its actual-stream
overhead must be measured before adoption. Recommendation in
RESULTS.md after val28 numbers; whichever TOT is chosen, the
B set layer spec parameterizes by it (P_V totals, bucket
comparisons) with no structural change.

## 9. Cost shape
Per pixel/channel: chan_init (~12 LUT evals + 4 divisions) +
per boundary 2 sigmoid evals (saturation shortcut often fires
far from mu). Materialize: 257 boundaries. Pointwise decode
search: ~10 boundaries. B set layer adds freq evaluations at
set values (2 boundaries each, cacheable) — the set layer's
own cost given CDF values was measured in work-v3int
(38-81 ns/px); CDF evaluation is now the larger integer-coding
cost and the pointwise path is the design point. C numbers on
this VM in RESULTS.md (shared VM, treat as pessimistic).
