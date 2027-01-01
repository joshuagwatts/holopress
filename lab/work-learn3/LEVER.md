# HoloPress learned v3 — lever check (read-only analysis)
2026-12-31. Creator: Joshua Garrett Watts / Holowatts.
Inputs: work-learn3/RESULTS.md (int-sim Kodak 3.063, gate <=2.80,
val 2.615), work-leap-learn2/RESULTS.md, research/leap-2026-12-31.md,
research/batch3-neural.md, research/batch4-fmt-training-classical.md,
and the PerLIC paper itself (arXiv:2611.37389, Sec. 3.3/4.2/4.4).
No training, no eval, no code run for this note.

## Verdict: YES — one concrete lever plausibly >= 0.27 bpsp on Kodak.
## It is NOT any of the four named in RESULTS.md diagnostics. It is the
## true PerLIC value set, which v2 did not implement.

### The lever: decoder-collected value sets for B, keyed by exact (R,G)
What v2 built and ablated (+0.029 val) was a *neighbor-candidate* set:
K=6 causal neighbors, trunk-weighted membership inside p(r). That is a
different mechanism from PerLIC's (arXiv:2611.37389 Sec. 3.3): blue
channel only; decoder maintains, per exact (R,G) key (or coarse key,
low bits dropped), the set V of B values already decoded under that
key; B is coded under P renormalized over V with an adaptive escape
epsilon (contexts by |V| and 1-P(V)); encoder tries exact/coarse/off
and keeps sets only if they save >=1%, choice in header. No side info
beyond the switch; sets are decoder-derived.

Published effect (actual bitstreams, 3 seeds):
- PerLIC-S: sets make **Kodak 12.2% smaller**, Histo 6.3%, all-250
  images 0.79%. Encoder keeps sets on **all Kodak** images.
- Same sets bolted onto CALLIC (5-component logistic mixture head):
  **Kodak 12.9% smaller**. So a richer mixture head does not already
  capture this; our 2-component mixture + neighbor sets should not
  either (neighbor ablation was only 0.029 val / ~1%).
- Reason given: on Kodak, colors take few combinations because of the
  Photo CD color transform — RGB triples lie on a restricted lattice,
  and a smooth head spreads mass over the gaps. The set renormalizes
  that mass onto values actually seen under the same (R,G).

Expected delta on our host: 12.2% of 3.063 = **-0.37 bpsp -> ~2.69**.
Discounting for our 2-comp mixture, existing neighbor sets, and
unadapted (vs their 1600-step adapted) base: **-0.27 to -0.37,
central ~-0.32 -> ~2.74**, i.e. plausibly past the <=2.80 gate and
near the <=2.70 adapter target with no adapter at all. This is the
only lever found with published magnitude >= the 0.27 requirement.

Fit to v2 host is exact: order G, R|G, B|G means R and G are both
known before B|G is coded, so key (R,G) and set of B (equivalently
B-G) values are decoder-available. It is a post-hoc pmf
renormalization on the existing checkpoint — **no retraining**.
Cost: hash map 65536 keys -> small value lists (few MB decoder
memory; cap set size as PerLIC does — apply only for small non-empty
V), per-B-pixel P(V) sum over V, adaptive escape state, 1-2 header
bits counted, encoder evaluates exact/coarse/off (prototype: hours
to a day in numpy on top of eval3.py; C decode adds a hash lookup +
short sum per pixel, no extra MACs). Integer-exact form must be
specified (epsilon update, P(V) from the same freq table) before any
C claim, same discipline as the rest of the host.

### The catch — read before celebrating
This gain is **Kodak-character-specific, not a general photo leap**.
Published general saving is 0.79% over 250 images (~0.02 bpsp);
on DIV2K/CLIC/Doc the encoder does not keep sets. On our Open Images
val, expect roughly **-0.01 to -0.03 bpsp (val ~2.59), NOT <=2.36**.
The val<=2.36 pre-commit in RESULTS.md would reject this lever while
it passes Kodak, because val has no Photo CD lattice. Passing the
Kodak gate this way proves the gate, not 5-10% on photos; cjxl and
merge8 comparisons on general photos are unchanged. It is still a
legitimate, general mechanism (decoder-derived, per-image switch,
helps Histo/RS19/LoveDA-class content, exact-alpha/palette content
plausibly more) — but label it honestly: lattice/structure capture,
not learned-model quality.

Protocol if pursued: pre-commit mechanism + escape/switch rules +
set-size cap before touching Kodak; verify on val first (expect
small, must not regress beyond switch cost); one Kodak eval,
report with-sets, without-sets, and val delta side by side so the
Kodak-specificity is on the record. Kill if Kodak gain <0.27.

## Other levers: bounded well below 0.27 each
- **Horizontal / per-pixel recurrence**: PerLIC state ablation is
  +1.01% adapted (~0.03 bpsp) for removing the whole per-pixel
  recurrent state; head-refit-only state+residual ~1-1.6%. Our
  vertical state + horizontal EMA (+0.072 eval-time) already capture
  part. Expected **0.03-0.06**, at real BPTT/decode complexity.
- **Training scale/stability**: PerLIC trained 220k steps x 16,384
  = 3.6B px-samples, ~260x our 13.76M / 560 steps, on 798 images
  from 102k public photos. Our val slope (8.26M->13.76M: -0.039,
  anneal-confounded) extrapolates to -0.05/doubling; learn2 plateau
  was -0.012/doubling. 10-30x more training plausibly **0.08-0.18**,
  not credibly >=0.27 alone, and impossible in numpy on this VM —
  needs GPU training (Joshua's RTX) + stable recurrent optimization.
  This is the real general-photo lever, stacked with the below.
- **Model scale**: PerLIC S->L (11.3k->143.7k MACs/px, 12.7x) buys
  Kodak 2.386->2.301 = -0.085 adapted+sets. FMT 64x2->512x4 untuned
  -0.186 at GPU decode price. We are already at 18.8k MACs/px,
  above PerLIC-S. Expected **0.03-0.09** for a large decode-price
  increase already over budget.
- **Data character (native-res / grain-matched)**: bounded by our
  own adapter oracle ~0 and bias-only recalibration -0.010 — if
  character mismatch were worth 0.27, per-image recalibration would
  show some of it. Learn2 distribution fix already took the -0.44.
  Expected **<=0.05** from character alone (diversity/scale is the
  training lever above, not character).
- **Proper per-image adapter + head refit**: PerLIC adaptation
  saves 2.5-3.1% (~0.07-0.09 bpsp); FMT tuning 0.11-0.19. Our r4/r8
  oracle ~0 says our adapter protocol is weak, not that adaptation
  is worthless — but the gate is untuned, so this cannot pass it.
  Relevant only to the <=2.70 stretch, which value sets may reach
  untuned anyway.
- **4-5 component mixture**: PerLIC mixture-of-4 saves 0.67%
  overall, ~as much as sets generally — but CALLIC's 5-mixture
  still gains 12.9% Kodak from sets, so mixture does not substitute
  on Kodak. Expected **~0.02** general.
- **GAP / predictor**: dead, measured both lanes. **EMA/value-set
  (neighbor) extensions**: ablations 0.072/0.029 are ceilings for
  perfecting them, not headroom.

Stacked general-photo path (per-pixel state + 30-100x GPU training
+ wider trunk + proper adapter) plausibly sums to 0.25-0.40 — that
is essentially rebuilding PerLIC at their training scale, weeks of
work and a decode-price decision, not a tweak. It is the honest
route to a general -5% vs cjxl; value sets are the cheap route past
this specific Kodak gate.

## Bottom line
- Lever >=0.27 identified: **YES — true decoder-collected B value
  sets keyed by (R,G)**, expected **-0.27 to -0.37 Kodak bpsp**
  (central -0.32, -> ~2.74), published -12.2%/-12.9% Kodak on two
  different hosts. Cost: post-hoc, no retraining, hours-day
  prototype, small decoder memory, header switch counted.
- Caveat: Kodak Photo-CD-lattice-specific; val gain ~0.01-0.03,
  general photo gain ~0.8%. Do not read a gate pass as the photo
  leap. No other single lever (scale/stability/data/horizontal
  recurrence) credibly reaches 0.27; each bounds at <=~0.18.
