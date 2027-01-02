# Lane B pre-commitment — residual conditional-MI mining (written BEFORE any gain was computed)

Creator: Joshua Garrett Watts / Holowatts. Context: merge14
(`work-merge14/RESULTS.md`, archive 32 items, 4,345,848 B).
No install/site/push. This file fixes method + gates; RESULTS.md
reports against them, including failures.

## Question
What causal structure remains in residuals *beyond* a strong
baseline approximating what merge14's hosts already condition on
(bitmix: grad729 bias/context, activity, neighbor-residual hashes,
prev-channel, copy/successor/match, OLS taps W/N/NW/NE/WW/NN;
photo/alpha hosts similar)? Rank candidate features by net bits.

## Residual stream (canonical proxy, stated as such)
Planes [G, R-G, B-G, A], channel order as listed, MED predictor
per plane from causal W/N/NW, residual r = v - MED.
Target symbol S = signed magnitude bin of r:
|r| bins [0,1,2,3,4-5,6-8,9-13,14-21,22-33,34-51,52-79,
80-123,124-191,192-295,296+] x sign => 27 symbols.
Within-bin offset bits are feature-independent in this target
(except the separate parity/mod-4 probe below), so gains are
gains on the bin/sign/zero structure only — a lower bound on
exact-residual MI for magnitude features, exact for zero/sign.

## Baseline conditioning C0 (strong)
C0 = channel(4) x activity8 (|W-NW|+|N-NW|+|NE-N|, thresholds
0,1,2,4,8,16,32,64) x grad-sign-pattern9 (sign(W-NW),sign(N-NW))
x prev-channel-residual5 (signed-mag bucket; G's prev = A of
previous pixel) = 1440 contexts. Parent backoff = channel x
activity8. Weak baseline Cw = channel x activity8 reported for
calibration only.

## Estimator: prequential (online) conditional MI, net of dilution
Per image, samples in raster x channel order.
P0(s|C0) = (n_{C0,s} + a*Pparent(s)) / (n_{C0} + a), a=16,
counts strictly before the sample (codec-realistic adaptation).
P1(s|C0,F) = (n_{C0,F,s} + a*P0(s|C0)) / (n_{C0,F} + a).
Gain(F) = sum log2(P1/P0) bits. This is an estimate of
I(S;F|C0) *minus* the context-dilution/adaptation cost of
splitting by F — i.e. already net of the main "signaling" a
fixed-in-codec feature pays. Remaining signaling charged
explicitly: if F ships as a gated trial chosen per image among
the K tested features, charge log2(K+1) bits/image; if F is
always-on, 0. Both reported; gate uses the gated charge.
Plug-in (in-sample) MI also reported to expose estimator bias.

## Corpus / sampling
Archive-32 items (merge14 bench corpus loaders). Deterministic
contiguous row bands, <=262,144 px/image sampled (all px if
smaller); features computed on the full image (causal history
intact), adaptation counts carry across bands in raster order.
Primary pool: archive32 minus `noise` (incompressible control,
589,834 B of the 4,345,848). `alpha-logo` kept in primary,
also reported excluded. Projection to archive bytes: per-image
gain/sample x full sample count, summed — labelled projection,
not a codec encode. Class pools: photo/footage, cathedral,
alpha, flat/logo/screenshot (by item name, fixed in code).

## Features fixed in advance (all causal; <=16 levels unless noted)
KNOWN controls (merge14 already uses an equivalent — gain here
calibrates baseline weakness, NOT discovery):
 K1 qgrad-pair (JPEG-LS quant of W-NW, N-NW; 81 lvl)
 K2 WW residual signed-mag5; K3 NN residual5; K4 NE residual5
 K5 exact-copy candidate hit (v in {W,N,NW,NE} same plane)
 K6 horizontal exact-color run length bucket (RGBA == W run)
NOVEL candidates:
 N1 x mod 4; N2 y mod 4; N3 (x mod 8, y mod 8) phase64 (64 lvl)
 N4 normalized position (x-decile x y-decile coarse 4x4=16)
 N5 border distance bucket (min(x,y,W-1-x,H-1-y): 0,1,2,3,4-7,8+)
 N6 residual lag2 same plane signed-mag5 (x-2 residual is K2;
    lag2 in raster = previous-row same-x is K3; so N6 = residual
    at (x-3,y) signed-mag5); N7 residual at (x,y-3)5
 N8 residual at (x-2,y-1)5; N9 residual at (x-1,y-2)5
 N10 residual at (x+2,y-1)5 (causal: row above)
 N11 curvature sign/mag: (W-2*NW+N) signed-mag5
 N12 Laplacian-ish: (W+N-NW-NE) signed-mag5
 N13 gradient orientation ratio bucket (|W-NW| vs |N-NW|, 5 lvl)
    x coherence (sign agreement of the two grads, 2) = 10
 N14 causal local variance ratio: mean |grad| in rows y-2..y-1,
    cols x-2..x+2 vs current activity, bucket5
 N15 long/short activity EMA ratio bucket5 (per plane, raster EMA
    halflife ~64 vs ~4096 samples, causal)
 N16 residual sign-run length bucket (same plane, raster, cap)
 N17 samples since last zero residual (same plane) bucket
 N18 vertical exact-match run: RGBA == N run length bucket
 N19 recency of exact RGBA color (samples since last occurrence
    in raster, bucket; hash map) — palette/MTF-adjacent
 N20 alpha class of current pixel (0 / 255 / partial) x channel
    interaction is via C0 channel; feature = alpha class3
 N21 cross-channel gradient: activity of G plane bucket4 when
    coding other planes (for G: activity of A) 
 N22 neighbor LSB pattern (W&1,N&1,NW&1,NE&1 -> 16) same plane
 N23 predicted-value mod 4 (MED & 3)
 N24 previous pixel all-zero-residual flag (all 4 planes r=0)
 N25 tile64 phase: ((x//64)+(y//64)) mod 2 x (x mod 64<4 or
    y mod 64<4 edge flag) = 4
Secondary probe (separate target): residual parity (r&1) and
r mod 4 given C0 + |r|-bin, features N22/N23/K1 only.

## Controls
- Shuffled-feature null: each feature permuted within image
  (seed fixed) for 3 representative features; gain must be <=~0.
- Noncausal ceiling (INVALID, labelled): residual at (x+1,y).
- `noise` item: every feature gain ~0 expected.
- Multiple comparisons: K=31 features; a discovery claim needs
  the gate below, not just rank-1.

## Gates (primary pool, gated-trial signaling charged)
- DISCOVERY: projected saving >= 0.10% of primary-pool merge14
  bytes (3,756,014 B => >= 3,756 B) AND cluster-bootstrap over
  images 95% CI of pooled gain/sample > 0 AND positive on
  >= 50% of primary-pool bytes (per-image sign, byte-weighted).
- PROMISING: >= 0.03% (>= 1,127 B projected) and CI > 0.
- KILL / no structure: < 0.01% (< 376 B) or CI includes 0.
Between kill and promising = "marginal, do not build alone".
Known-control gains never count as discovery regardless of size;
they bound how much of a novel gain might already be banked by
merge14 hosts richer than C0.

## Addendum (before gains; from reading bitmix.inc.c model indices)
Relabel as KNOWN/partially-banked, not discovery: N1/N2/N3
position (models 20: x&127, 39: x&63/y&63, 49: x&7/y&7 copy),
N15 EMA (model 18 ema[ch]), N16/N18 run/vrun (models 19/45
runbk/vrunbk), N19 recency (~cand_age/freq models 46),
N24 prev-zero (~eqbits/runbk), K5/K6 as stated. OLS taps
(W,N,NW,NE,WW,NN + olsx) already use far-axial/curvature
information for the predictor MEAN; N6-N12 therefore test only
distribution-context value beyond C0, and any gain is an upper
bound on unbanked value. Truly novelest: N4 normalized position,
N5 border, N13 orientation/coherence, N14 local-variance ratio,
N20 alpha class, N21 cross-channel gradient, N22 LSB pattern,
N23 MED mod 4, N25 tile64 edge phase, N8/N9/N10 diagonal-far
residuals. Signed-mag buckets implemented as 9 levels
(0, +-1, +-2-3, +-4-15, +-16+).

## Amendment 2 (after 4-item smoke test, before full corpus; disclosed)
Smoke test (gradient/noise/helix/photo-ish) showed sign-run gain
0.20 bits/sample on noise: C0 omitted the W-residual, which
bitmix conditions on (models 8/14/15 wres/nres hashes) — a
baseline omission, not discovery. Primary baseline becomes
C0b = C0 x W-residual-bucket5 (7200 ctx); C0 v1 kept as
sensitivity. Added known controls K7_Nres9, K8_Wres9.
Sensitivity: gains on copyhit=0 subset (literal stream); a novel
feature retaining <50% of its primary gain there is downgraded
to copy-proxy. N13 level overflow bug fixed (flat=8).

## Amendment 3 (leak audit, before full corpus)
N16 sign-run as first coded included the current residual's sign
(leak; noise gain inflated). Fixed: streak length of previous
residuals ending at i-1 only. N20 alpha class redefined as W
neighbor's alpha class (current alpha leaks for the A channel /
order-dependent). K5 copyhit, K6 hrun, N18 vrun, N19 recency
encode current-value equality to a past color: they are
copy/palette EVENT features (already signaled in merge14), not
literal-stream contexts; excluded from discovery ranking,
reported as event-value calibration. Primary ranking = novel/
partial features vs C0b, with copyhit=0 retention check.
Combos (joint, overlap check, exploratory): N4xN13, N11xN13,
N8xN9, N14xN13, N20xN21, N22xN23, N6xN7, N4xN14, N13xN12.

## Amendment 4 (retry lane, after 3-item smoke test.json, before full corpus; disclosed)
Smoke (noise/helix/photo-ish) calibration failure: shuffled nulls
gain -0.024..-0.037 bits/sample under prequential a=16 splitting
7200 contexts — dilution, not MI, dominates ranking at capped N.
A valid MI estimator must give shuffled ~0. Primary metric becomes
2-fold block-crossfit gain (8192-sample blocks alternate; P0 and
P1 trained on opposite fold, shrinkage a=16 / a1=4): stationary
I(S;F|C0b) minus estimation noise, matching merge14-style adaptive
mixer/APM integration (no static table shipped; a static-table
feature would owe its table and is not gated here). Prequential
a=16 (pre-committed) and a1=2 kept as conservative floors.
Gates (discovery/promising/kill thresholds unchanged) apply to
crossfit projection; a feature passing crossfit but with
prequential-a2 <= 0 is downgraded to "needs long adaptation".
N14 bug fix: was absolute local activity (redundant with C0),
now ratio local-mean-activity / (current activity+1), 5 buckets,
as originally specified. Symbol count is 29 (14 mag bins x sign
+ zero), not 27 as first written. Run sequential (VM contended).

## Amendment 5 (before full corpus; smoke noise item only)
On iid `noise`, predictor-geometry features (N12/N13) gain >0:
MED residual law given neighbor geometry is genuinely not
captured by act8+sign — baseline coarseness, likely banked by
merge14 grad729/OLS. Noise is therefore NOT a zero control for
geometry features; shuffled features are the zero control.
Geometry/combo discovery additionally requires primary cf/sample
to exceed its noise-item cf/sample. Estimator cost cut: plug-in
MI primary pass only, crossfit omitted on v1/weak sensitivity
passes (values 0 there, not reported).

## Amendment 6 (compute, before any full-corpus gain seen)
VM load ~14 on 4 cores; plug-in MI scan (nctx*L*nsym per feature)
dominates. Dropped: plug-in MI (crossfit vs prequential already
brackets estimator bias; plugin column = 0, not reported) and the
C0-v1 sensitivity pass (gain_v1 = 0, not reported; baseline
sensitivity is via known controls, shuffled nulls, noise item,
nocopy retention). Nocopy pass restricted to novel/partial/combo
features (retention only gates those; other nocopy values = 0).
preq rebuilt -ffast-math, log2f. Estimand/gates unchanged.

## Amendment 7 (estimator redesign, 1 item run then discarded)
Full-split crossfit also dilution-dominated: shuffled cf
-0.081..-0.096 bits/sample on mandala (7200 ctx x L cells vs
259k train). Neither split estimator ranks small features.
Primary metric = parent-stratified adjustment crossfit:
P1(s|C0b,F) prop. P0cf(s|C0b) * q(s|PAR,F)/q(s|PAR),
PAR = channel x activity8 (32), q from opposite fold with
shrinkage a=16 toward q(s|PAR). This is mixer/APM-style
integration (feature shifts the distribution within parent
strata), params 32*L*29, shuffled null must be ~0. It is a
LOWER bound on I(S;F|C0b) (misses finer-context interactions)
and an upper bound on unbanked merge14 value only insofar as
C0b is weaker than merge14 hosts. Prequential split a=16 kept
as floor (null ~-0.03). Gates unchanged, applied to adj-cf.

## Amendment 8 (estimator params, mandala+cathedral smoke discarded)
Adj with 32 strata x 29 symbols: shuffled -0.030 bits/sample
(params 32*L*29 vs 259k train). Coarsened model class:
strata = channel (4; probes likewise), ratio per symbol CLASS
(7 classes for the 29-symbol target: zero, +-small |r|<=3,
+-med, +-large; identity for parity/mod4), shrinkage a=64.
Params 4*L*7. Shuffled must be >-0.002/sample on smoke or
estimator is rejected again. Still a lower bound on
I(S;F|C0b); known-control gains calibrate proxy-vs-merge14
overstatement (K1 etc. gain large in proxy yet already banked).
Amendment 8b: channel-only strata too coarse (mandala N4 adj
0.057->~0; effect lives within activity strata). Strata =
channel x activity4 (16), shrinkage a=256. Probe strata =
magnitude class (15) instead of channel. Smoke must show
shuffled >-0.004 and known K1 >0 on mandala.

## Amendment 9 (IPF conditional adjustment; adj column retained)
Adj ratio q(s|strata,F)/q(s|strata) double-counts feature
effects mediated through C0b components: alpha-class gains
-0.008..-0.028/sample for far-residual features despite
positive nocopy gains. Primary metric becomes IPF gain:
P1(s|C0b,F) prop P0cf(s|C0b)*exp(theta[strata,F,class(s)]),
theta fit on opposite fold by iterative proportional fitting
(8 iters, smoothing a=64 toward qadj, theta capped +-3) —
conditional MLE in the mixer/APM model class, a lower bound
on I(S;F|C0b) that does not double-count. Gates apply to IPF
projection; adj/a16 reported as diagnostics. Oracle-gated
(per-item trial selection) projection also reported.
Amendment 9b: IPF theta[strata,F,class] also recalibrates P0cf
per strata/class (shuffled +0.0017/sample on alpha-1). IPF gain
reported net of strata-only IPF (L=1 constant feature).
