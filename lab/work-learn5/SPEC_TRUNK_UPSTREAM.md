# HoloPress learned trunk — upstream integer specification
2027-01-01. Creator: Joshua Garrett Watts / Holowatts.

Closes SPEC_TRUNK_CDF.md §7 (work-learn4): how the trunk produces
the Q12 mixture parameters bit-identically on encoder and decoder.
Downstream (CDF evaluator, B exact-set layer, range coder) is
specified in work-learn4/SPEC_TRUNK_CDF.md + work-v3int/SPEC.md and
unchanged, TOT=65536. Reference: `trunk_int.py` (row-vectorized,
eval) and `trunk.c` (per-pixel serial skeleton); identical outputs
(hash-tested). Constants: `gen_constants.py` -> `constants.npz` /
`trunk_const.h` from host v2 weights (work-learn3 ckpt_13.76M) +
int-sim Quant scales calibrated on val12 only. Float appears only
in that offline generation; the codec path is integer-only, no
libm. Measured tax/cost: RESULTS.md. Pre-commit: PRECOMMIT.md.

## 1. Order and causality (load-bearing)
Pixels raster order. Per pixel: trunk once, then channels in
order **G, R|G, B|G** coding values **G, R, B** (each 0..255).
Adjust is staged: G params need only neighbor residuals; R params
add tanh(R_G/6) terms after G is decoded; B params add R_RG terms
after R is decoded. CDF candidates for R/B use true current G
(known by then); rmin_G=-pred_G, rmin_R=-G-pred_RG,
rmin_B=-G-pred_BG.
Two causality defects in the trained host's feature extraction
are fixed by definition here (PRECOMMIT amendment 1):
- **Causal fetch** for every neighbor value/residual: clamp
  coordinates to the image; if the clamped pixel lies in the
  current row at xx>=x (not yet decoded), use (y,x-1); if x=0
  use (y-1,0); at (0,0) use constant SG (128,0,0) for values,
  0 for residuals. (Trained host edge-padded, which reads the
  current pixel on the left column/top row and future pixels
  NE/NNE on the top row.) Interior pixels are unaffected.
- **Feature candidates** (setsize/mincand features) renormalize
  R/B candidates by Gfeat=pred_G, not current G (unknown when
  the trunk runs). Set size is invariant to the shift; mincand
  R/B shifts by |R_G|. CDF candidates keep true G.

## 2. Features (integer, normative)
SG transform T=(G, R-G, B-G). Predictor MED(W,N,NW) per channel
on causal-fetch neighbors; residual R=T-pred. Neighbor set
W,N,NW,NE,WW,NN,NNE,NWW; residual neighbors rW,rN,rNW,rNE
(causal fetch on residual map, edge residuals are the residuals
of the fetched pixels). GAP predictor for features 52-54 uses
the proto3 integer formula with floor division.
EMA states: scale-16 integers, decay 154/256, update
`s=(154*s+102*r16)>>8` with floor shift, r16=16*R; horizontal
reset each row, vertical per column; feature reads state
*before* the current pixel.
Feature vector Xq[76], each `clamp(round_div(a*127,den),-127,127)`
(round half away from zero) unless noted — this is exactly
round(clip(x)*127/3) for the trained host's float feature x:
- per channel (15): 8 neighbor diffs (nb-pred) den72; rW/rN/rNW/
  rNE den36; |W-NW|,|N-NW|,|NE-N| den72.
- 45: (2*pred_G-255) den765 clamp ±51; 46/47: pred_RG/pred_BG
  den384 clamp ±85; 48: act_sum=sum_ch(|rW|+|rN|) den108;
  49: max_ch max(|rW|,|rN|) den36; 50/51: dh_G/dv_G den192;
  52-54: (gap-pred) den36; 55-57: G equality W=N / W=NW / N=NE
  -> 42 or 0; 58-69: EMA h/ha/v/va per channel, state den576;
  70-72: setsize*127/18 rounded (feature candidates, §1);
  73-75: mincand den36.
State-input vector Uq[14] = round(clip(u,-3,3)*64):
R*4 clamp ±192; |R|*4 clamp 192; act_sum*16/9 round clamp 192;
dh_G, dv_G clamp 192; (W_G=N_G)*64; setsize_G*32/3 round;
mincand_G*16/3 round clamp 192; (x=0)*64; sum|R|*16/9 round
clamp 192.

## 3. Matmuls and requantization
Weights int8 per-output-channel (existing Quant q values).
Every matmul: int32 accumulator `acc=sum in[i]*Wq[i][j]`
(|acc| <= ~1.3e6), then per-output requantization to Q12
pre-activation `requant(acc,M_j,sh_j)=round_shift(acc*M_j,sh_j)`
(half away from zero, int64 product |acc*M|<2.8e15), where
(M_j,sh_j) are shipped constants with M_j in [2^30,2^31) and
M_j/2^sh_j = input_scale*weight_scale_j*4096 to <5e-10 relative.
Input scales: Xq 3/127, h 1/127, a1q sa1, a2q sa2, Uq 1/64
(sa1/sa2 calibrated val12, values in constants_meta.json).
Biases shipped as Q12 int32. Layers:
```
pre1 = requant(Xq@W1) + requant(h@Wrec) + b1_q12     (Q12)
a1q  = clamp(requant(relu(pre1), Ma1, sha1), 0, 127)
pre2 = requant(a1q@W2) + b2_q12
a2q  = clamp(requant(relu(pre2), Ma2, sha2), 0, 127)
out  = requant(a2q@W3) + b3_q12                      (36 x Q12)
```
Ma1/sha1 = 1/(sa1*4096), Ma2/sha2 = 1/(sa2*4096) as multiplier
constants. No out_steps rounding: out is Q12 directly (finer
than int-sim; ls positions can reach ~-1100, int32-safe, clipped
by the CDF evaluator per its §1).

## 4. Recurrent state (per column, /127 grid)
After the row's pixel at column x is decoded (all channels):
```
prez = requant(Uq@Wz) + bz_q12
z    = clamp(round_div(sigmoid_q20(prez<<2), 4096), 0, 256)   (/256)
preu = requant(Uq@Wu) + bu_q12 + round_div(h*decay_int*16, 127)
cand = round_div((2*sigmoid_q20(preu*8)-2^20)*127, 2^20)      (/127)
h'   = clamp(round_div((256-z)*h + z*cand, 256), -127, 127)
```
sigmoid_q20 is the work-learn4 SIG_LUT evaluator (shared table);
tanh(t)=2*sigmoid(2t)-1 throughout. decay_int[32]=round(decay*256)
shipped. h starts 0 for every column.

## 5. Adjust (integer, staged per §1)
NR = clip([rW,rN,rNW,rNE],-64,64) per channel; lin_int[3][4]
on /512 grid, extra_int[6] on /64 grid (shipped):
```
shift_ch = 8 * sum_k NR[ch][k]*lin_int[ch][k]          (Q12, exact)
mu1,mu2 += shift_ch                                    (all channels)
t0=tanh_q12(R_G/6), t1=tanh_q12(R_RG/6)  via SIG_LUT:
  arg_q14=round_div(R*16384,3); t=round_div(2*sig_q20(arg)-2^20,256)
m0=min(|R_G|,32), m1=min(|R_RG|,32)
R|G: mu += round_div(extra_int[0]*t0,64);  ls += extra_int[1]*m0*2
B|G: mu += round_div(extra_int[2]*t0+extra_int[3]*t1,64)
     ls += extra_int[4]*m0*2 + extra_int[5]*m1*2
```
Result oadj_q12[36] is exactly the SPEC_TRUNK_CDF.md §1 input
(mu/ls/w/a/wv logits per channel, Q12; clips live in evaluator).

## 6. Decode shape and cost accounting
**Per-pixel serial.** EMA_h features at x+1 depend on residual
at x; W/rW features likewise. A row therefore cannot batch its
trunk matmuls in decode (correcting HOST_SCALE_PLAN §2.4's
row-batched assumption for this host; a scaled host that wants
row batching must drop/replace horizontal EMA + left-residual
features, or accept serial). MACs/px: 76*80+32*80+80*80+80*36
+2*14*32 = 18,816 matmul + 12 adjust = 18,828, inside the
archive tier cap (~25k) as a count, but serial matvec (not
matmul) is the real shape; C ns/px in RESULTS.md. Decoder
state: h[W][32], EMA_v/va[W][3], 3 SG rows + 2 residual rows
ring (skeleton keeps full arrays; ring is equivalent by the
fetch offsets), B set store (work-v3int). Side info: weights
18,816 B int8 + biases 1,040 B + multipliers 1,710 B +
decay/extra/lin 50 B = 21,616 B trunk, + SIG_LUT 8,196 B
(shared with CDF tables) = 29,812 B. Model bytes are not
counted in bpsp (prior convention; amortization stated in
RESULTS).

## 7. Determinism audit
Operations: int32 adds/multiplies (accumulators bounded §3),
int64 requant products, table reads, floor/round divisions by
small constants, comparisons. No float, no libm, no hash-order
dependence (set size by pairwise equality). Signed shifts are
floor semantics where used (EMA, requant on non-negative or
explicit sign handling). Same pixels -> same Q12 params on any
32/64-bit platform. Verified Python==C hash on synthetic
extremes + val0/val1 crops; serial-causal roundtrip SHA-256
exact (test_trunk.py).
