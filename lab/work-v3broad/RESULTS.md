# HoloPress v3 B value sets — broad-corpus verification: RESULTS
2026-12-31. Creator: Joshua Garrett Watts / Holowatts.
Protocol pre-committed in PRECOMMIT.md before eval; mechanism frozen
from learn_v3 (host v2 ckpt_13.76M int-sim, exact-(R,G) B sets cap16,
eps 20 contexts, switch >=1% + 2-bit header; collect/set_pass reused
by import, work-learn3 unmodified). Kodak NOT re-evaluated.
Full-res pixels only, deterministic center crops, no resizing.
Aggregates only; per-item rows in local results.json.
Bpsp = total bits/(3*px), pixel-weighted. Alpha channel never coded
(host RGB-only) — alpha/flat-logo rates are RGB-only, labeled so.

## Verdict: gain GENERALIZES off the Kodak lattice; dies only on grain.
Pre-committed bar (oi-val28-c256 gain >=2% and photo-drive >0):
passed by 3x. Exact sets chosen by the switch on every non-grain
image evaluated (98/98); rejected on every grain crop (6/6), where
forced exact is slightly worse than host and the switch bounds the
loss to the normalized-base delta (-0.09%).

| class | n | host | norm-base | exact | coarse | switched | gain vs host | applied | hit | keys/img | keys/px |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| oi-val40-c256 | 40 | 2.834 | 2.825 | 2.653 | 2.789 | 2.653 | -0.182 (-6.4%) | 85.0% | 76.4% | 8,847 | 0.135 |
| oi-val28-c256* | 28 | 2.922 | 2.913 | 2.744 | 2.879 | 2.744 | -0.178 (-6.1%) | 83.5% | 74.9% | 9,392 | 0.143 |
| oi-val40-c512 | 40 | 2.729 | 2.721 | 2.501 | 2.689 | 2.501 | -0.228 (-8.4%) | 91.3% | 82.0% | 15,321 | 0.059 |
| oi-val28-c512* | 28 | 2.764 | 2.756 | 2.540 | 2.726 | 2.540 | -0.223 (-8.1%) | 90.2% | 81.0% | 15,850 | 0.061 |
| photo-drive-c512 | 5 | 1.169 | 1.166 | 1.032 | 1.126 | 1.032 | -0.137 (-11.7%) | 96.2% | 96.2% | 6,177 | 0.024 |
| alpha-rgb-c512† | 4 | 0.744 | 0.734 | 0.694 | 0.707 | 0.694 | -0.050 (-6.7%) | 98.5% | 99.2% | 3,840 | 0.015 |
| footage-grain-c512 | 4 | 1.922 | 1.924 | 1.928 | 1.926 | 1.924 | +0.002 (+0.09%) | 54.4% | 78.3% | 3,248 | 0.012 |
| footage-merge10crop | 2 | 2.330 | 2.331 | 2.336 | 2.333 | 2.331 | +0.002 (+0.08%) | 48.1% | 67.9% | 4,144 | 0.016 |
| screenshot-full | 1 | 0.535 | 0.519 | 0.435 | 0.482 | 0.435 | -0.099 (-18.6%) | 100% | 100% | 367 | 0.0001 |
| flat-full† | 2 | 0.483 | 0.472 | 0.455 | 0.458 | 0.455 | -0.028 (-5.7%) | 96.3% | 97.7% | 5,388 | 0.004 |
| cathedral6-full | 6 | 2.552 | 2.497 | 1.920 | 1.954 | 1.920 | -0.632 (-24.8%) | 98.3% | 99.5% | 581 | 0.004 |

*val28 excludes the 12 crops used for Quant calibration.
†RGB planes as-is incl. under alpha=0; alpha not coded.
flat-full split: flat-art 0.749->0.733 (-2.0%), flat-logo
0.151->0.108 (-28.7%, RGB-only, alpha nonconstant).
Set-only gain (norm-base -> switched) is within 0.01 bpsp of the
total gain everywhere except cathedral (0.577 of 0.632; alphabet
normalization contributes 0.055 there) and screenshot (0.084/0.099).
Per-image switched gain: OI c256 min +1.2%/median +6.9%/max +14.8%
(every image gains); OI c512 min +3.4%; photo-drive +8.5..+19.8%.

## Reading
- General photos: -6.1% at 256 crops, -8.1% at 512 crops on held-out
  OI val28; -11.7% on real phone/cover JPEGs. Bigger area = more
  set accumulation = more gain (applied 83.5%->90.2%, hit
  74.9%->81.0% going 256->512). This is NOT a Kodak-lattice artifact:
  keys/px on OI c256 is 0.143, ~4x Kodak's ~0.035, and it still pays.
  It is also far above PerLIC's published -0.79% general figure,
  consistent with learn_v3's host-blindness explanation: the B head
  never sees exact (R,G), so the set injects real missing structure.
  Expect the gain to shrink if a future host feeds (R,G) to the B head.
- Synthetic/smooth content (cathedral stills, screenshot, flat logo,
  alpha RGB): -6.7% to -28.7%. Few distinct keys, ~100% hit. The set
  layer is close to a palette/context table here.
- Grain footage is where it dies: exact-color repeats are noise,
  forced exact +0.3% worse than host, switch correctly picks none
  6/6. Downside protection works as designed; cost there is only the
  encoder trying both passes.
- Coarse (R>>1,G>>1) never wins anywhere; exact dominates. Coarse
  pass could be dropped from a product encoder (saves an encode pass;
  decode unaffected) — but that is a config change needing its own
  pre-commit if claimed, not done here.

## vs merge10 archive (same pixels, alpha constant => comparable)
merge10 bpsp-equiv = bytes*8/(3*w*h). Switched is float -log2 p
(no ANS overhead, ~19.5KB model uncounted); merge10 is a real file.
Indicative only.
| item | merge10 B | merge10 bpsp-eq | host | switched | switched vs merge10 |
|---|---:|---:|---:|---:|---:|
| cathedral x6 (agg) | 53,469-65,507 ea | ~1.22 | 2.552 | 1.920 | +57% |
| screenshot-1 | 245,842 | 0.266 | 0.535 | 0.435 | +64% |
| flat-art-1 | 336,330 | 0.615 | 0.749 | 0.733 | +19% |
| footage-1-crop512 | 262,224 | 2.668 | 3.064 | 3.066 | +15% |
| footage-3-crop512 | 143,764 | 1.462 | 1.595 | 1.597 | +9% |
| flat-logo-3 | 22,767 | 0.052 | 0.151 | 0.108 | NOT COMPARABLE (alpha nonconstant, host RGB-only) |

Plainly: sets improve the learned host everywhere except grain, but
the host+sets still loses to merge10 archive on every comparable
item, badly on cathedral/screenshot. The set layer does not make
the learned host the archive codec; its value is inside a learned
codec if/when that host is competitive on rate or speed.

## Worth C integration?
Yes as a component, no as a standalone rescue. -6..-12% on general
photos and -19..-25% on synthetic/screenshot content, switch-
protected on grain, is a large, real lever for any learned-host
build. Decode cost is per applied px (85-100% outside grain):
hash lookup + P_V sum over <=16 values; needs the integer-exact
eps/P_V spec + freq-table form + roundtrip hash from learn_v3's
recommendation before any C claim, and costing against the trunk's
18,828 MACs/px. Do not integrate expecting to beat merge10 archive
sizes on current host weights. Next steps unchanged from learn_v3:
(1) integer-exact spec + bitstream roundtrip, (2) C decode costing.
No tuning was done on any of these sets; no Kodak re-eval.
