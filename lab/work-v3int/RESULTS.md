# HoloPress v3 B value-set layer — integer spec verification + C costing
2026-12-31. Creator: Joshua Garrett Watts / Holowatts.
Spec: `SPEC.md`. Code: `intset.py` (integer prototype + range coder),
`test_roundtrip.py` (verification, writes `results.json`),
`bench_set.c` (C decode costing), `run_tax.py` (TOT sweep, `tax.log`).
Host params via read-only import of `../work-learn3` `collect()` /
`set_pass()`; nothing in work-learn3 modified. No Kodak touched.

## Verdict
Integer-exact formulation works and is cheap in bits: exact-mode
quantization tax **+0.00076 bpsp** on val crops 0+1 (ideal bits;
+0.0011 bpsp including range-coder overhead and the header byte),
against a float set gain of −0.19 bpsp on val — i.e. the integer
representation keeps >99.5% of the float gain. Roundtrip is
SHA-256 exact on all 29 checks. C decode of the set layer measures
**~38–81 ns/px** depending on |V|/hit-rate on this shared VM
(details and caveats below), vs the naive 256-entry CDF rebuild at
~950 ns/px. One open dependency remains, outside the set layer:
the trunk must deliver bit-identical CDF integers, which still
needs a fixed-point CDF evaluator spec (SPEC §10).

## Spec choices (SPEC.md)
- Interface: per-pixel `CDF[257]` uint16 from trunk, TOT=32768,
  freq = CDF differences ≥ 1. No params/float cross into the layer.
- Freq quantization: `CDF[b+1] = (b+1) + floor((TOT-256)·F(b))`
  (uniform-mixture floor-CDF; freq≥1 and sum=TOT by construction).
- Coding: escape flag (total 16384) + B conditional on branch
  (in-set total P_V over ≤16 sorted values; escape total TOT−P_V
  over complement via base CDF with holes subtracted). Same
  distribution as float p_set; no 256-entry rescaled CDF built.
- eps Q14 (scale 16384, init 14746/10650/5734/1638 by P_V bucket,
  update step round-to-nearest `( |delta|+32 )>>6`, clamp
  [64, 16320]). P_V = freq sum; buckets by integer comparison.
- Sets sorted ascending, cap 16, 17th distinct → overflow freeze
  + discard. Direct-address store (exact key space is 65536).
- Byte range coder (32-bit range, carry cache), 1 header byte
  (mode in top 2 bits). Switch ≥1% on integer totals, unchanged.

## Roundtrip: 29 PASS, 0 FAIL (`test_roundtrip.py`, `test.log`)
- Range coder: 30,000 random symbols (totals incl. 999, 12345,
  65536; freq=1 edges) encode→decode exact. Cross-language vector:
  Python and C produce identical bytes
  `00004217e252bcfc2914bdd55ac000` for the fixed symbol list.
- Unit: P_V bucket boundaries at TOT=32768, eps clamp saturation
  (hit run → 64, escape run → 16320), switch incl. exact 1%
  boundary, bad header rejected. (4 checks)
- Synthetic streams (18): constant ×3 modes, lattice ×2,
  noise-uniform ×3, overflow cycle-256, cap boundary 16→17,
  escape-pairs, hit-pairs, coarse-collision ×2, B∈{0,255}
  extremes, 1-pixel / 2-pixel hit / 2-pixel escape. All SHA-256
  of decoded B equals original.
- Images (exact mode full stream + SHA-256 of B and of RGB):
  val0 256² (10,108 B stream), val1 256² (4,441 B), photo crop
  (train-split image 0, center 256²; 12,479 B). Plus val0 128²
  subcrop ×3 modes. Switch chose exact on all three images.

## Quantization tax, measured (not assumed)
B-channel bits; bpsp = bits/(3N) to match work-learn3 accounting.
Float reference = `set_pass` B bits; integer = Σ −log2(freq/total)
for the §7 symbols. GR bits are the float host bits in both
(mode-independent proxy; GR integer coding is out of scope).

TOT sweep, exact mode, val0+val1 combined (eps Q12 in sweep;
Q14 row from final runs / float-eps attribution):

| TOT | tax bits (Q12 eps) | tax bpsp (Q12) | tax bpsp (Q14) |
|---:|---:|---:|---:|
| 16384 (2^14) | +843.8 | +0.00215 | +0.00156 |
| **32768 (2^15)** | +529.0 | +0.00135 | **+0.00076** |
| 65536 (2^16) | +373.7 | +0.00095 | +0.00037 |

eps scale, exact mode, TOT=32768, integer ideal B bits:

| image | Q12 (4096) | **Q14 (16384)** | Q16 (65536) | float eps |
|---|---:|---:|---:|---:|
| val0 | 80853.5 | **80803.3** | 80803.7 | 80803.7 |
| val1 | 35646.5 | **35465.6** | 35465.7 | 35465.8 |
| photo | 99783.6 | **99771.5** | 99771.8 | 99771.8 |

Q12 granularity was the majority of the tax; Q14 is within
1 bit/image of float eps, Q16 no better. Q14 chosen.

Final tax at TOT=32768, eps Q14:

| image | mode | float B bits | int ideal B bits | tax | tax bpsp |
|---|---|---:|---:|---:|---:|
| val0 | none | 109986.8 | 110629.8 | +643.0 | +0.00327 |
| val0 | exact | 80595.9 | 80803.3 | +207.4 | +0.00106 |
| val0 | coarse | 102007.0 | 102195.4 | +188.4 | +0.00096 |
| val1 | none | 64991.9 | 65646.8 | +654.9 | +0.00333 |
| val1 | exact | 35375.0 | 35465.6 | +90.5 | +0.00046 |
| val1 | coarse | 54888.2 | 54940.9 | +52.8 | +0.00027 |
| photo | none | 130569.8 | 131229.7 | +659.9 | +0.00336 |
| photo | exact | 99434.4 | 99771.5 | +337.1 | +0.00171 |
| photo | coarse | 122481.1 | 122783.0 | +302.0 | +0.00154 |

Note none-mode tax (+0.0033 bpsp) is larger than exact-mode tax:
with sets on, most B mass moves to the escape flag + ≤16-entry
conditional, where freq quantization matters less. The set layer
partially pays for its own integer representation.

Range-coder overhead (actual stream bytes×8 − ideal bits − 8-bit
header): val0 +52.7 bits, val1 +54.4, photo +52.5 per 65,536 px
(flush + q-floor loss; ≈0.00027 bpsp). Header byte vs float
2-bit accounting: +6 bits/image. End-to-end exact-mode bpsp
(GR float proxy + B): val0 float 2.18134 → integer actual
2.18270 (+0.00135); val1 1.25391 → 1.25468 (+0.00077); photo
2.80330 → 2.80531 (+0.00201). Applied/hit/mean|V| match float
exactly (val0 87.0%/82.5%/2.56, val1 94.0%/94.6%/2.53,
photo 82.9%/73.3%/2.97) — integer bucketing changed no
applied/hit decisions on these crops.

## C costing (`bench_set.c`, gcc -O3 -march=native)
Set-layer decode only, fed synthetic CDF tables (pool of 64 peaked
CDFs, TOT=32768, uint32 in bench vs uint16 in spec), synthetic
key/B streams, matching encoder builds the stream, decode verified
by memcmp every rep. Timing = thread CPU time (wall clock on this
VM is dominated by other tenants: load up to ~9 on 4 vCPUs during
runs; AMD EPYC 9D25, reported 1.5 GHz, shared — treat ns/px as
this-VM figures, likely pessimistic vs an uncontended desktop
core; best-of-reps and median over 7 reps, two runs):

| scenario | applied/hit/mean\|V\| | dec best | dec median | Mpx/s | MB/s RGB |
|---|---|---:|---:|---:|---:|
| direct, 14k keys, locality | .886/.900/6.27 | 73–77 ns/px | 81–96 | ~12.5 | ~37 |
| direct, 1.5k keys | .371/.936/10.0 | 72–74 | 74–76 | ~13.5 | ~41 |
| direct, 14k keys, low-\|V\| | .994/.985/3.12 | 38–40 | 40–49 | ~25 | ~76 |
| hash 32k slots, 14k keys | .886/.900/6.27 | 79–85 | 81–92 | ~11.5 | ~35 |
| hash 2M slots, 1M keys ×2 | .500/.813/1.00 | 92–98 | 94–101 | ~10 | ~30 |
| naive CDF-256 rebuild, direct | .886/.900/6.27 | 950–973 | 951–1003 | ~1.0 | ~3 |
| naive CDF-256, hash 1M keys | .500/.813/1.00 | 598–615 | 605–671 | ~1.6 | ~5 |

Encode (single run each, same conditions): direct escape+cond
37–98 ns/px by scenario; naive 585–1061 ns/px. Reciprocal-table q
variant: no clear win (within noise of exact division), not
adopted. Escape+conditional is ~12× faster than rebuilding the
rescaled 256-entry CDF per applied pixel — the factorization in
SPEC §7 is the whole ballgame for decode cost.

Real val pixels (applied .87–.94, hit .82–.95, mean|V| 2.53) sit
between the low-|V| and 14k-key synthetic scenarios; expect
roughly 40–80 ns/px on this VM class, not directly measured
(C was fed synthetic tables per task scope).

Memory: direct exact store 1.062 MB (64 KB state + 1 MB vals),
coarse 0.266 MB, reset = 64 KB memset ≈ 0.9 µs/image. Hash store
(entry 24 B: key32 + count + vals[16] + pad) sized for 1M keys:
cap 2^20 (load .95) 24 MB + 4 MB touched-list, cap 2^21 (load
.48, benched) 48+8 MB, cap 2^22 (load .24) 96+16 MB; reset via
touched-slot list O(distinct), never a full-table memset. For
(R,G) keys the direct table is smaller and faster than any hash —
hash sizing only matters if the key generalizes beyond 16 bits.
Per-pixel CDF buffer 514 B (uint16 spec); eps state 40 B.

Vs trunk context: 18,828 MACs/px. Set-layer decode is ~50–100
simple ops + 1 division + 2 table accesses per applied pixel,
serially dependent through the range-coder state. In cycles on
this VM ≈ 60–120 cy/px at the reported 1.5 GHz. If the trunk
runs int8 SIMD at ~32 MAC/cy (≈590 cy/px) the set layer adds
roughly 10–20% decode time; if scalar at ~2 MAC/cy (≈9,400
cy/px) it adds ~1%. No trunk C exists yet, so this is a scenario
range, not a measurement. CDF materialization (~5k simple ops +
514 B stores/px, SPEC §10) is baseline B-coder cost, not
set-layer marginal cost, but it is real and currently unmeasured
in C — it, not the set layer, is the larger integer-coding cost
to engineer next, together with the fixed-point CDF evaluator.

## Reproduce
```
python3 test_roundtrip.py        # 29 checks, writes results.json
python3 run_tax.py               # TOT sweep (slow, ~3 min)
gcc -O3 -march=native -o bench_set bench_set.c -lm
./bench_set testvec              # 00004217e252bcfc2914bdd55ac000
./bench_set 32768                # costing table
```
Logs: `test.log`, `tax.log`, `bench.log`, `bench2.log`.
