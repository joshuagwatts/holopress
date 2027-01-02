# HoloPress discovery lane A — PRECOMMIT (written before any measurement in this lane)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no fm4/PAQ/libjxl/
AGPL/GPL/Grok code. Candidate/discovery only: no install, no site, no push.

Base: merge14 candidate, archive 32 items = 4,345,848 B
(`work-merge14/archive.jsonl`, all SHA-exact there). Portfolio disabled
(per task). Joshua's 5–10%-better-on-all-fronts bar NOT achieved (~1%
avg ahead of best rival, per task); nothing here may claim it.

## Questions
1. Bit ledger: where does every bit go, per content class —
   literal / token(copy+palette-id+run) / side / header?
2. 12 oracles: how much headroom does each mechanism have, NET of the
   side-info needed to signal the oracle's choices?

## Classes (fixed now, from archive item names/hosts)
- cathedral: 6 cathedral-* items
- flat: flat-* + screenshot-1 (13 items incl. flat-shapes)
- photo: photo-ish, footage-1/3-crop512 (3)
- alpha: alpha-1..4, alpha-photo, alpha-cathedral (6)
- trivial/stored: flat-shapes is in flat; gradient, alpha-gradient,
  alpha-logo, noise (4) — near-incompressible or near-empty.
  (flat-shapes counted in flat; totals must sum to 32 / 4,345,848.)

## Ledger method (fixed)
- Exact for all 32: file size, 9 B outer header, winning host (hdr3),
  class totals, bpp. Header share computed exactly.
- Instrumented representatives: winning bitmix cfg forced via
  HP_BITMIX_CFG on a copied harness whose HP_BITMIX_STATS meter is
  widened from stages<128 to all stages (128+ = palette-id bits,
  144+ = extra copy candidates — the stock meter silently drops
  those, so stock shares would understate token bits). Meter =
  sum of -log2(p_bit) by stage class; must reconcile with payload
  bytes within coder flush (~5 B) or the row is flagged, not fudged.
  Encode size must equal merge14 archive size byte-exact and decode
  SHA-256-exact, else row discarded and reported.
- Non-bitmix winners: reuse work-leap-diag measured allocation ONLY
  where host+size are identical to merge14; label as reused, never
  silently re-attribute. Where no identical measurement exists, say
  "not instrumented" — do not estimate shares.
- Stage classes: copy = stages 0–15 + 144–159; palette/id =
  16–39 + 128–143; run = 40–41; literal = 48–127 (split by channel
  ch=(stage-48)/20); side = payload cfg/mask/const bytes; header = 9 B.

## Oracle method (fixed)
Each oracle is a complete alternative coding scheme sized as
ideal-entropy (empirical histograms = arithmetic coding at the
empirical distribution) + explicit side-info bytes. Headroom =
(merge14_size − oracle_net_size) / merge14_size, signed, reported
per item, per class, and aggregate over (a) applicable items and
(b) full 32-item archive. An oracle scheme that cannot beat the
actual file proves remaining headroom under that mechanism is ≤ its
signed value — that is the point: kills are results.
Side-info rules: histogram params charged MDL (K−1)/2·log2(N) bits
per histogram; choice maps charged raw bits per choice (not entropy
of the map — conservative); palettes charged 4 B/color; fitted
weights charged 2 B/weight; mode/transform ids charged ≥1 B.
In-sample fitting (oracle) is allowed ONLY where side-info pays for
the fitted object; selection bias across the 12 oracles and within
tile choices is named, and oracle sizes are upper bounds on
achievable gain, never codec claims. No oracle result is a shipped
size; hash-exactness applies to codec rows (ledger reps), oracle
schemes are entropy accounting and labeled as such.

The 12 (fixed list):
 O1 global predictor (best of 7 per image×channel)
 O2 tile64 predictor (per tile×channel, raw choice map)
 O3 context refinement (activity×prev-res×above-res conditional
    bucket entropy, MDL-charged)
 O4 transform/channel-order (best global transform of 4)
 O5 palette4096+escape (top-4096 colors, index residual + escapes)
 O6 exact-copy token (W/N/NW/NE copy vs literal, token entropy)
 O7 tile64 mode (per-tile min of literal/copy/constant, mode map)
 O8 alpha-special (alpha scheme + RGB split by alpha class)
 O9 joint color-id (order-0 exact-color entropy + palette side)
 O10 global OLS predictor (oracle-fitted taps, weights charged)
 O11 scan-order (raster/transpose/reverse best)
 O12 run-length (exact-color runs, head residual + length entropy)

## Gates (pre-committed)
- GRADUATE: aggregate net headroom ≥2.0% of applicable-item bytes
  (and ≥0.5% of full archive) → mechanism deserves a codec lane.
- WATCH: 0.5% ≤ headroom <2.0% applicable → only as a rider on a
  graduating lane, never its own lane.
- KILL: headroom <0.5% applicable (incl. negative) → mechanism is
  closed as a standalone direction at merge14 level; reopening
  needs new evidence, not re-argument.
- Per-class exception, fixed now: ≥5% headroom within one class
  that is ≥10% of archive bytes graduates for that class even if
  aggregate <2%.
- Ledger gate: any class where token+side+header ≥25% of bits is a
  named pool; literal ≥75% means only probability/predictor work
  moves that class. No pool, no lane.
- Sum rule: oracle headrooms overlap; they must never be summed
  into a projected total. The 5–10% bar needs ONE mechanism (or a
  proven-disjoint stack) at that scale — anything less is reported
  as not reaching it.

## Amendment 1 (before full oracle run; 2-item smoke disclosed)
Smoke on mirror+photo-ish showed every standalone proxy scheme loses
to merge14 by 1–170% (bitmix context mixing >> order-0 residual
entropy), so signed scheme-vs-file headroom cannot discriminate
mechanisms — it would kill everything trivially, including mechanisms
already banked inside bitmix (copy/palette). Oracles are therefore
INCREMENTAL: each oracle is compared to a matched current-equivalent
baseline in the same proxy family (e.g. tile predictor vs global
predictor; palette-16384 vs palette-4096; 8-candidate copy vs
4-candidate copy; fine context vs coarse context, held-out).
Headroom upper bound UB_bytes = baseline_proxy − oracle_proxy
(side-info included in both), reported as % of merge14 bytes.
This is generous to the oracle (proxy streams are larger than the
actual file on structured content, and in-codec realization usually
captures only part of a proxy delta), so KILLs under this bound are
trustworthy and GRADUATEs mean "worth an in-codec probe", not proven
gain. Gates unchanged, applied to UB. Standalone scheme-vs-merge14
signed values still reported for context. O9 becomes joint-pair
(G,R-G) held-out vs independent; O10 becomes tile128-OLS vs
global-OLS (weights charged per tile); O12 becomes above-row
match-run (len>=4) vs 4-candidate copy. O3 held-out (even-row fit,
odd-row NLL, scaled) for both coarse and fine to avoid MDL
distortion; side-info for context = 0 by held-out construction,
named as such (a real codec pays adaptation, so UB stays generous).
Amendment 2 (before full run; smoke+OOM disclosed): O10 baseline =
min(global-OLS, MED base) since current engine already has MED +
adaptive OLS; tile-OLS must beat both. Memory: float32 cost stacks,
chunked per-process runs; no method change.
Amendment 3 (before full run): palette index cost = min(order-0 index
entropy, W-residual index hist); palette identity already charged
4 B/color, so no extra histogram MDL on index order-0 (adaptive
index coding in a real codec pays ~that). Smoke palette rows were
inflated by freq-order index residuals; method fix, gates unchanged.
