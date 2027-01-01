# HoloPress learned v3 — true PerLIC-style decoder-collected value sets
2026-12-31. Creator: Joshua Garrett Watts / Holowatts.
Mechanism/escape/switch/cap pre-committed in `learn_v3_PRECOMMIT.md`
before any v3 eval; synthetic sanity + brute-force audit
(`learn_v3_audit.py`, exact agreement) passed; val checked first;
exactly one Kodak eval. Host v2 `ckpt_13.76M.npz` int-sim, no
retraining. Kodak aggregates only here; per-image rows stay in local
`learn_v3_results.json`. No install/site/git, no redistribution.

## Verdict: KILL CRITERION NOT TRIGGERED — gain 0.487 bpsp, gate passed.
## Read the caveat before quoting the number.

| measure (int-sim bpsp) | Kodak 24 (test) | Open Images val 12x256² |
|---|---:|---:|
| host v2, no sets (reproduces RESULTS.md) | 3.063 | 2.629 |
| normalized B base, sets off (+2-bit header) | 3.061 | 2.618 |
| forced coarse sets, key (R>>1,G>>1) | 2.798 | 2.579 |
| forced exact sets, key (R,G) | **2.575** | **2.439** |
| **switched (product config)** | **2.575** | **2.439** |
| gain vs host | **−0.487 (−15.9%)** | **−0.190 (−7.2%)** |
| set-only gain (vs normalized base) | −0.486 | −0.179 |
| alphabet-normalization delta | −0.001 | −0.011 |
| switch choice | exact 24/24 | exact 12/12 |
| exact applied / hit-rate when applied | 92.8% / 94.0% | 88.4% / 79.5% |
| mean distinct exact (R,G) keys / image | 13,678 (of 393k px) | 7,577 (of 65k px) |

- Kill rule (pre-committed): kill if Kodak gain < 0.27 bpsp.
  Gain is **0.487**, set-only 0.486 — not killed, not marginal.
- Gate ≤2.80 int-sim Kodak: **2.575, passed by 0.225**.
  Vs cjxl e9 reference 2.885: −10.7% on Kodak (see caveat).
- Val must-not-regress: **passed** — switched val 2.439 vs host
  2.629. The 1%-or-off per-image switch + counted 2-bit header
  bound the downside by construction; forced exact also gained on
  every val image aggregate-wise, so the switch never had to save us.

## Mechanism as implemented (frozen in pre-commit)
Blue only, raster order, sets reset per image. Decoder collects,
per exact (R,G) key (coarse variant: low bit dropped), the set V of
B values already decoded under that key; applied only for
1 ≤ |V| ≤ 16 (overflow keys never applied again, ≤17 values stored).
p_set(B) = (1−eps)·p_base(B)/P_V if B∈V, else
eps·p_base(B)/(1−P_V), P_V = Σ_{v∈V} p_base(v), p_base = host B pmf
restricted to the decoder-known B alphabet [0,255] (analytic Z,
additive f=1/65536 smoothing; exactly normalized — audited).
eps: 20 contexts (|V| bucket × P_V bucket), init = model-implied
escape at bucket midpoint (0.90/0.65/0.35/0.10), update
eps += (y−eps)/64 clamped [1/256, 255/256], reset per image/mode.
Switch: encoder tries none/exact/coarse, keeps a set mode only at
≥1% total-bits saving vs none, 2-bit header counted in all v3
totals. G and R|G bits unchanged host bits; v2 neighbor-candidate
sets remain inside the base pmf untouched.

## Caveat — why this is bigger than PerLIC's published numbers
PerLIC published sets at −12.2% Kodak / −0.79% over 250 general
images (LEVER.md). Ours: −15.9% Kodak and −7.2% on this val. Two
reasons, both about the host, not magic:
1. **Kodak lattice** (expected): only ~13.7k distinct (R,G) keys per
   393k-px Kodak image; exact sets apply to 92.8% of pixels and hit
   94.0%. This is Photo CD color-transform structure capture.
2. **Host blindness**: the v2 B head never sees the exact current
   (R,G) — trunk features carry neighbors/predictors, and same-pixel
   cross-channel info enters only as a tanh mu shift in `adjust`.
   The value set injects exact (R,G)→B conditional structure the
   base pmf cannot express, so it recovers more here than on
   PerLIC's adapted, sharper base. A future host feeding (R,G) into
   the B head would likely shrink the set gain (and the total).
Val is only 12 Open Images center crops (JPEG character, exact-color
repeats plentiful: 88.4% applied). **Do not quote −15.9% Kodak or
−10.7% vs cjxl as a general-photo result.** What is established:
the mechanism is real, causal/decoder-derived, switch-protected,
and worth −0.19 bpsp even on non-Kodak val for this host. Broad-
corpus value (DIV2K/CLIC-class, alpha, grain, screenshots) is
unmeasured.

## Costs / what is NOT yet proven
- Bits are float −log2 p on int-sim trunk outputs: no ANS/range
  bitstream, no integer-exact escape or P_V-from-freq-table spec,
  no roundtrip hash. Q12 eps + integer P_V must be specified and
  verified before any C claim (pre-commit).
- Decode cost adds, per applied B pixel (~93% Kodak): hash lookup
  on (R,G) + P_V sum over ≤16 set values (each a mixture-pmf eval
  in this prototype; a freq-table form should make it table adds).
  Not yet costed in C; the 18,828 MACs/px trunk price is unchanged
  but this is not free. Encoder evaluates exact+coarse passes.
- Model side info (~19.5 KB) uncounted, same convention as v2/cjxl
  reference. Alpha channel untested (absent in corpus/Kodak RGB).
- R|G sets keyed by G, and (R,G) as B-head inputs, are separate
  untested levers — not claimed here.

## Recommendation
Keep the lever; next pre-committed steps in order: (1) integer-exact
escape/P_V spec + bitstream roundtrip on val; (2) C decode costing
of the set layer; (3) broad-corpus eval (incl. alpha/grain negative
controls) before any mainline/site claim. No Kodak re-eval needed
or permitted for tuning this configuration.
