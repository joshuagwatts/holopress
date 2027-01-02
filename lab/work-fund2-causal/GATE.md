# Pre-committed gate (written before running experiment.py)

Question: does clustering causal histories by future-residual distribution
(epsilon-machine causal states) beat standard hand context quantization at
matched #contexts, on held-out images, after assignment-table MDL?

Primary candidates (predefined, no held-out selection among variants):
- GRAD: greedy agglomerative state-merging (min train cross-entropy increase)
  of fine gradient histories, snapshots K=125/343/729/1331.
- RICH: Lloyd distribution-VQ (assign history to state maximising train
  likelihood, refit) of gradient+prev-residual histories, init from the
  matched standard partition, K=1125.

Controls: standard quantization matched nominal K; random history->state
assignment matched K/H (3 seeds); shuffled-history train (residuals permuted
vs histories, same clustering); marginal K=1; unclustered fine histories.

KEEP iff a primary candidate, at K<=729 (GRAD) or K=1125 (RICH):
 1. beats matched standard by >=0.50% relative held-out bits, gross AND
    net of entropy-coded assignment table charged once over held-out corpus;
 2. wins on >=4/6 held-out images vs that standard;
 3. beats random and shuffled controls clearly (sanity, >0.5% vs each).
Otherwise KILL (incl. small positive gross gains <0.5%: context quantization
already captures the predictive structure; not a fundamentals leap).
Per-image table charge and break-even corpus size reported either way;
a gain that only amortises over >50Mpx is offline-model-only, noted as such.

Coder proof: integer range coder, quantized state CDFs, encode+decode one
held-out tile causally, SHA-256 of reconstructed G tile == original, actual
bytes vs ideal -log2 p sum reported.

Amendment before any causal-model numbers were seen (only marginal/standard
printed, first run killed for speed): fine histories 13^3 (was 17^3),
19 residual bins for clustering, float32 greedy with approximate best-partner
maintenance, GRAD Lloyd K=343 added as secondary, and exact sequential-
adaptive (Dirichlet-multinomial, prior=train counts, reset per image) bits
reported alongside static bits for every model. Gate applied to static bits
as written; adaptive reported as codec-realism check, not a second gate to
shop. Standard/marginal/fine assignments are formulas/identity: no table
charge. Causal/random/shuffled assignments charged.
Post-first-numbers note (causal K=125/343 seen, run still in shuffled/rich):
standard K=729 spec fixed (threshold 21 was unrepresentable inside fine top
bin; realised partition was 343 contexts mislabelled 512) -> thresholds
[1,3,8,20], rerun all. Exploratory additions, not gate-shopping: causal
K=27/64 snapshots, Lloyd K=125. Gate verdict rests on predefined K=125/343.
