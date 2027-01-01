# HoloPress learned v3 B value-set layer — integer-exact specification
2026-12-31. Creator: Joshua Garrett Watts / Holowatts.

Scope: the decoder-collected B value-set layer from
`../work-learn3/learn_v3_PRECOMMIT.md` / `learn_v3_RESULTS.md`
(exact `(R,G)` keys, cap 16, renormalized escape, 20 eps contexts,
none/exact/coarse switch), reformulated so that **every quantity in
the set layer and its entropy coder is an integer**, with a real
bitstream and exact roundtrip. The mechanism, cap, contexts, switch
rule and host are unchanged from the float prototype; only the
representation changes. Deviations forced by integer representation
are listed in §11. Measured tax and C costing: `RESULTS.md`.
Reference implementation: `intset.py` (Python) and the decode step in
`bench_set.c` (C); both implement this document.

## 1. Order and state

Per image, pixels in raster order. For each pixel, R and G are
already decoded (host order G, R|G, B|G); the set layer codes B.
All set-layer state (value sets, eps contexts) resets at image
start. The mode (none/exact/coarse) is fixed for the image by the
header (§8).

## 2. Interface: what crosses from trunk to set layer

Per pixel, the trunk delivers exactly one object:

```
CDF[257] : uint16,  CDF[0] = 0, CDF[256] = TOT = 32768,
           CDF strictly increasing (freq[b] = CDF[b+1]-CDF[b] >= 1)
```

plus the already-decoded R, G (uint8 each). No float, no mixture
parameters cross this boundary. The trunk must deliver
**bit-identical CDF integers** to encoder and decoder; how it
computes them internally is the trunk's obligation (see §10 for the
reference generation rule and the open dependency). A 257-entry
uint16 buffer is 514 bytes, reused per pixel (L1-resident); freq
values are obtained as CDF differences, never stored separately.

Why a materialized CDF and not the mixture parameters: any real
entropy coder for the B channel needs the base CDF (or equivalent)
even with sets off, so materialization is baseline cost, not
set-layer cost (§9). Given the CDF, every set-layer quantity
(P_V, in-set freqs, escape complement) is table reads and integer
adds. The alternative — parameters crossing, CDF evaluated
pointwise — needs 2·|V| CDF evaluations per applied pixel for the
in-set freqs (mean |V| ≈ 2.5 on val, up to 16) plus ~8 for an
escape/base binary search, each evaluation being two sigmoid LUTs
plus neighbor-mass prefix; that is more work than reading a table
the baseline coder already built, and it pushes a fixed-point
sigmoid/exp specification into this layer. Rejected.

## 3. Freq-table quantization of p_base

`TOT = 32768 = 2^15`. Given the alphabet-normalized base pmf
`p_base` over B ∈ [0,255] (pre-commit definition: host B pmf
restricted to [0,255], additive floor `f = 1/65536`, exactly
normalized) and its CDF `F(b) = Σ_{b'≤b} p_base(b')`, `F(255)=1`:

```
CDF[0]   = 0
CDF[b+1] = (b+1) + floor((TOT-256) * F(b))      b = 0..255
freq[b]  = CDF[b+1] - CDF[b]
```

Guarantees, for any nondecreasing F with F(255)=1:
- `freq[b] = 1 + floor((TOT-256)F(b)) - floor((TOT-256)F(b-1)) ≥ 1`
  (with F(-1):=0), since the floor term is nondecreasing.
- `CDF[256] = 256 + (TOT-256) = TOT` exactly; freqs sum to TOT.
- `1 ≤ freq[b] ≤ TOT-255 = 32513`; CDF fits uint16 (max 32768).

Interpretation: `freq[b]/TOT ≈ (1 - 256/TOT)·p_base(b) + 1/TOT`,
i.e. p_base mixed with 256/TOT = 0.78% uniform mass, plus floor
jitter of at most 1/TOT per CDF point. The rule is pointwise in F
(no sort, no largest-remainder pass), O(256) to materialize, and
the uniform component is what guarantees freq ≥ 1 in the tails
where p_base can be as low as ~1/65536.

TOT choice, measured on val crops 0+1, exact mode, integer ideal
bits minus float bits, eps Q14 (full table in RESULTS.md): 2^14
costs +0.00156 bpsp, 2^15 costs +0.00076 bpsp, 2^16 costs
+0.00037 bpsp. 2^15 captures most of the gain over 2^14 while
keeping CDF/freq in uint16 (514 B buffer vs 1028 B at 2^16, half
the materialization store traffic); the remaining 2^16 advantage
is 0.0004 bpsp.
Min symbol probability is 1/32768 (15 bits) vs the float floor
~1/65536; the tail boost is part of the measured tax, not hidden.

## 4. Decoder set collection

Key: exact mode `key = (R<<8)|G` (16 bit); coarse mode
`key = ((R>>1)<<7)|(G>>1)` (14 bit). Per key the decoder stores
the set V of B values already decoded under that key, **sorted
ascending**, at most CAP = 16 values, plus an overflow flag.

Insert B after coding the pixel (strictly causal; V never contains
the current pixel before it is coded):
- key unseen → V = [B].
- key overflowed → nothing (frozen forever; sets only grow).
- B already in V → nothing.
- |V| = 16 and B new (17th distinct) → mark overflow, discard
  stored values, never apply this key again.
- otherwise insert B keeping sorted order.

The set layer applies to a pixel iff V exists with 1 ≤ |V| ≤ 16.
Otherwise B is coded with the base CDF alone (no escape symbol).

Storage: exact key space is only 65536, so the reference store is
direct-addressed: `state[65536]` uint8 (0 unseen, 1..16 count,
17 overflow) + `vals[65536][16]` uint8 = 1.0625 MB, reset by
memsetting the 64 KB state array. Coarse: 16384 keys, 0.266 MB.
A hash store for generalized keys (up to ~1M distinct) is costed
in RESULTS.md; it is not needed for (R,G) keys.

## 5. P_V and contexts (integer)

```
P_V = Σ_{v∈V} freq[v]              (uint32; |V| ≤ P_V ≤ TOT-(256-|V|))
```
Both branch totals are therefore ≥ 240: in-set total P_V ≥ |V| ≥ 1
and escape total TOT-P_V ≥ 256-|V| ≥ 240. No division by zero, no
clamping of P_V (the float prototype's 1e-12 clamp is unnecessary).

Context = (|V| bucket) × (P_V bucket), 20 contexts, index
`vb*4 + pvb`:
- vb: |V|=1→0, 2→1, 3–4→2, 5–8→3, 9–16→4.
- pvb by exact integer comparison (no float):
  `5·P_V < TOT` → 0; else `2·P_V < TOT` → 1;
  else `5·P_V < 4·TOT` → 2; else 3.
  (i.e. P_V/TOT < 0.2 / < 0.5 / < 0.8 / ≥ 0.8, boundary values
  fall in the upper bucket, matching the float `<` tests.)

## 6. Escape probability eps: Q14 fixed point

`EPS_SCALE = 16384`. eps is stored per context as uint16
`eps_q`, escape probability = eps_q / 16384.

Init by P_V bucket (all |V| buckets), round(16384·[0.90, 0.65,
0.35, 0.10]):

```
pvb:     0      1      2     3
eps_q: 14746  10650   5734  1638
```

Update after each applied pixel, outcome y=1 escape / y=0 hit,
rate 1/64, round-to-nearest step, then clamp:

```
delta = (y ? 16384 : 0) - eps_q
step  = (|delta| + 32) >> 6,  negated if delta < 0
eps_q = clamp(eps_q + step, 64, 16320)     // [1/256, 255/256]
```

Dead zone: |delta| ≤ 31 gives step 0, so eps_q stops within
31/16384 ≈ 0.0019 of 0/16384 before clamping; the clamp bounds
are the binding limits in saturation (verified in tests: long hit
run → 64, long escape run → 16320). Reset per image (and the mode
is per-image, so per mode). Q14 vs Q12/Q16 is measured in
RESULTS.md: Q12 adaptation granularity cost 231 bits over val
crops 0+1 (over half the total tax at TOT=2^15); Q14 removes
essentially all of it (within 1 bit/image of float eps; Q16 no
better) at no cost — escape total stays a power of two, eps stays
uint16.

## 7. Coding symbols per pixel

The float distribution
`p_set(B) = (1-eps)·p_base(B)/P_V` if B∈V, else
`eps·p_base(B)/(1-P_V)`
is coded as **two symbols**: an escape flag, then B conditional on
the branch. This is the same distribution (branch probability ×
conditional), with integer freqs:

| case | symbol 1 (cum, freq, total) | symbol 2 (cum, freq, total) |
|---|---|---|
| not applied | — | (CDF[B], freq[B], TOT) |
| applied, B∈V (hit) | (0, 16384-eps_q, 16384) | (Σ_{v∈V, v<B} freq[v], freq[B], P_V) |
| applied, B∉V (escape) | (16384-eps_q, eps_q, 16384) | (CDF[B] - Σ_{v∈V, v<B} freq[v], freq[B], TOT-P_V) |

In-set symbol order is B ascending (V sorted). The escape-branch
cumulative `cum_adj(b) = CDF[b] - Σ_{v∈V, v<b} freq[v]` is the
complement CDF: nondecreasing in b, flat exactly at b∈V, with
`cum_adj(256) = TOT-P_V`. Decoder escape search: smallest b with
`CDF[b+1] - Σ_{v∈V, v≤b} freq[v] > c` where c is the decoded
cumulative in [0, TOT-P_V); that b is guaranteed ∉V. Binary
search over b∈[0,255] (8 steps) or segment scan; both are exact.

This factorization is why no 256-entry rescaled CDF is ever built:
the in-set CDF has ≤16 entries (prefix sums of freq[v], v∈V), and
the escape CDF is the base CDF with ≤16 holes subtracted. The
naive single-symbol alternative (build rescaled CDF[257] per
applied pixel) is implemented in the C bench for comparison and
costs several× more per pixel (RESULTS.md).

Integer-vs-float distribution: hit probability mass for B∈V is
`((16384-eps_q)/16384)·(freq[B]/P_V)` vs float
`(1-eps)·p_base(B)/P_V_float`; all differences are the measured
quantization tax (freq quantization + eps Q14 + integer P_V
bucketing). Nothing else changes.

## 8. Bitstream: header + range coder

Stream = 1 header byte + range-coded bytes. Header byte:
bits [7:6] = mode (0 none, 1 exact, 2 coarse, 3 reserved —
decoder must reject), bits [5:0] = 0 (decoder must reject
nonzero). The header is counted as 8 bits in integer totals (the
float prototype counted 2; a container may pack the 2 bits with
other channel headers, recovering 6 bits/image — negligible, not
assumed). Image dimensions and stream length come from the
container; the decoder knows the pixel count N and ignores
trailing pad bytes.

Range coder: byte-oriented, 32-bit range, carry-cache (Subbotin /
LZMA-style). All arithmetic integer; widths: `range`, `code`
uint32, `low` uint64 (only bit 32 is carry), cum/freq/total
uint32, totals ≤ 32768 here (coder accepts ≤ 65536).

Encoder state: `low=0, range=0xFFFFFFFF, cache=0, cache_size=1`.
```
encode(cum, freq, total):
    q = range / total              // integer division; q >= 512 here
    low += q * cum                 // uint64
    range = q * freq
    while range < 2^24: range <<= 8; shift_low()
shift_low():
    if low < 0xFF000000 or low >> 32:
        carry = low >> 32
        emit(cache + carry); emit(0xFF + carry) × (cache_size-1)
        cache = (low >> 24) & 0xFF; cache_size = 0
    cache_size += 1
    low = (low << 8) & 0xFFFFFFFF
finish(): shift_low() × 5
```
Decoder state: `range=0xFFFFFFFF`, `code` = first 5 stream bytes
big-endian (zero-padded past end).
```
cum(total):  q = range / total; c = code / q; return min(c, total-1)
update(cum, freq, total):
    q = range / total; code -= q * cum; range = q * freq
    while range < 2^24: code = (code<<8)|next_byte; range <<= 8
```
Invariant: `range ≥ 2^24` before every symbol, so with
total ≤ 32768, `q ≥ 512` and every freq ≥ 1 keeps `range ≥ 512`
before renormalization — no symbol can underflow the coder.
Optimizations that preserve the exact stream (used in C):
escape flag by bound comparison (`q = range>>14`,
`bound = q·(16384-eps_q)`, hit iff `code < bound`) instead of
division; in-set/escape symbol search by cumulative comparisons.
The one unavoidable division per applied pixel is
`q = range / P_V` or `range / (TOT-P_V)`, needed by both sides;
with bound scans the decoder needs no second division. A
reciprocal-table q (128 KB table, q defined as
`(range * floor(2^32/total)) >> 32`) was measured in the C bench
and showed no clear win on the test VM, so exact division is
normative.

## 9. Switch

Encoder evaluates all three modes' integer total bits for the
image (G+R coded bits, mode-independent, plus B integer bits plus
8-bit header), and selects exact/coarse only if that mode saves
≥ 1% versus none (`bits ≤ 0.99 · none_bits`, integer comparison
`100·bits ≤ 99·none_bits`); if both qualify, the smaller wins
(exact wins ties); otherwise none. Encoder cost: three B passes
(the float prototype already paid this). The decision uses ideal
integer bits `Σ -log2(freq/total)` or actual coded lengths; the
difference is the range-coder overhead (measured ≈ tens of bits
per image, RESULTS.md) and cannot flip a ≥1% decision except
within that margin of the threshold, where either choice is
within overhead of the other.

## 10. Trunk-side CDF generation (reference + open dependency)

Reference generation (what `intset.cdf_from_collect` does, float64,
trunk side only): from the host B parameters per pixel
(mu1, s1, mu2, s2, w, a, neighbor weights wv[6], candidates
cand[6], residual-at-B=0 rmin, denom — exactly the quantities
`work-learn3/collect()` returns),

```
F(b) = [ (1-a)·(mixCDF(rmin+b+0.5) - mixCDF(rmin-0.5))
         + a·Σ_j wv_j·[cand_j ≤ rmin+b]
         + (b+1)/65536 ] / denom
mixCDF(x) = w·σ((x-mu1)/s1) + (1-w)·σ((x-mu2)/s2)
```
then §3 quantization. Cost if materialized scalar per pixel:
257 boundary evaluations × (2 sigmoid LUT+interp + mixture
combine) + neighbor spikes O(6) total when scanning b ascending
+ quantize (mul/shift/add per entry) ≈ 257×~20 ≈ 5k simple ops
and 514 B of stores per pixel. That is ~27% of the trunk's
18,828 MACs/px in raw op count — but it is **baseline** cost: the
B channel needs this CDF with sets off too, as do G and R|G for
their channels. The set layer's marginal cost given the CDF is
the C-measured figure in RESULTS.md (hash/direct lookup + ≤16
freq reads/adds + ≤16-entry prefix + range decode + insert).

Open dependency, stated plainly: a production trunk must compute
the CDF integers bit-identically on encoder and decoder, which
needs a fixed-point specification for σ/exp/softmax and the
mixture parameters (the int-sim trunk outputs are not yet that
spec). This document specifies everything downstream of the CDF;
the roundtrip proof is exact given identical CDFs, which is the
correct boundary — but a full integer codec still owes the
trunk-side CDF evaluator spec. Its cost is bounded above by the
materialization estimate; a pointwise evaluator (§2) is the
alternative if materialization proves too dear, at the price of
specifying σ in fixed point inside the coding loop.

## 11. Deviations from the float prototype (complete list)

1. Escape+conditional two-symbol coding instead of one renormalized
   symbol — same distribution, integer rounding differs (§7).
2. freq/CDF quantization TOT=2^15 with uniform mixture (§3);
   P_V is a freq sum, bucketed by integer comparison (§5).
3. eps Q14 fixed point, round-to-nearest update step (§6), vs
   float eps. Init values are the same fractions, rounded.
4. V stored sorted ascending; overflow discards values and freezes
   (float stored ≤17 then dropped the set; behavior identical —
   overflow keys are never applied again either way).
5. Header counted 8 bits (one byte) vs 2 bits float accounting.
6. Switch evaluated on integer bits (§9); rule unchanged.
No other change: cap 16, keys, contexts, init fractions, rate
1/64, clamps [1/256, 255/256], ≥1% switch, B-only, raster order,
per-image reset all as pre-committed.

## 12. Determinism audit

Set-layer decode path operations: table lookup, uint8 compares,
uint16 CDF reads, uint32 adds/multiplies, one uint32 division (or
bound scans), shifts, memmove ≤15 bytes. No float, no
platform-dependent rounding, no hash-order dependence (direct
store; hash variant probe order does not affect values). Types:
CDF/freq/eps_q uint16, cum/P_V/total/range/code uint32, low
uint64, key uint16, count uint8. Overflow: `q·cum ≤ range ≤
2^32-1` (uint64 intermediate specified), `5·P_V ≤ 163840`,
`q·(16384-eps_q) ≤ 2^32` fits uint32 with the §8 invariant
(q ≤ 2^18 when range < 2^32 and total=16384... q = range>>14 ≤
262143, product ≤ 262143·16320 < 2^32). Same stream decodes
identically on any platform with 32/64-bit integers.
