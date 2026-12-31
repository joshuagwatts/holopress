# HoloPress exact-G cascade in D+/Mode-J host (work-cascade, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = `work-vs2/holopress6.c`
(copied to `base.c`; D+ + Mode J + VS2-in-G already in tournament).
Candidate = base + `patch_cascade.py` (asserts every hunk, re-runnable
from pristine base, byte-identical regeneration verified) +
`cascade.inc.c` (Mode CASCADE, hdr[3]=12). Ideas only, clean-room.
No mainline/site/REPORT edit, no install, no push; work only in
`work-cascade/`. Every size below is a real run, SHA-256 exact RGBA
PASS (incl. hidden RGB under alpha=0), decode under hostile
`HP_CASC_CFG`/`HP_VS2_CFG` env (header params carry everything):
217/217 rows, 215/215 unique in `results.jsonl`. Times are child
user+sys CPU on a contended VM — upper bounds.
Build: `gcc -O3 -march=native -o hp6casc holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `HP_CASC=1` (or `HP_CAND` containing `casc`) enables tournament
candidate; `--only-casc` isolation;
`HP_CASC_CFG=host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt`.

## What was built

The VS2 next lever: exact-first-channel cascade value sets, but hosted
where real alpha already wins instead of in G (alpha-1 VS2 isolation
283,169 vs base 240,313). Two hosts share one cascade core, both
subtract-green A,G,R-G,B-G, alpha coded first:

- **host 0 = Mode D+** channel-major (per-16x16-tile predictors, D+
  alpha/footage cfg contexts, gradient+alpha-pattern+N-err+tile-mode).
- **host 1 = Mode-J core** pixel-major (per-tile predictors, grad729
  q6 × max_error × prev-channel properties; no RCT/leaf/cluster/
  weighted — those stay measured separately in work-cjxl2, key=0 is
  the exact host control).

Per sample the encoder picks the cheaper (Q8 bits from the live
adaptive probs) of {exact-layer hit} vs {coarse-layer hit} vs {escape
bits + host residual}; a hit is never forced. Sets are decoder-derived
MTF lists (zero transmitted set), updated after every sample in both
layers. Key modes swept: off / coarse-prev / exact-first cascade
(G|exact-A, R-G|exact-G, B-G|exact-G, each → coarse >>4) / exact-prev
cascade (B-G|exact R-G) / exact-G-only / exact-G single / coarse-G /
no-alpha / B-G coarse=exact-R-G / coarse >>3 / >>5. Alpha-split
classes (none / alpha_bucket / alpha==0-vs->0 / 0-mid-255; alpha is
already coded, hidden-RGB classes separate), set size 16–128, cascade
adapt shift 2–6, residual-prob warming on hits, host adapt override,
J prevmode value/residual/both/none, D+ alpha/footage cfg.

**The round's mechanism finding: esc/tree prob floor.** With the
shared coder's 16..4080 prob clamp, cascade *lost* on alpha-1 in
every key mode (best 244,956 vs D+ control 242,066): an always-escape
class still pays ≥0.0056 bit/sample/layer of membership tax
(~1.5kB per 2MP channel-layer). Low floor 1..4095 for esc/tree probs
only (flag bit, bound math checked: `(range>>12)*4095 < 2^32`) drops
that tax to 0.00035 bit/sample and the cheaper-of decision simply
stops choosing hits in collapsed classes. Same cfg alpha-1:
247,792 → **239,378**. In G-host VS2 this tax was invisible (savings
huge); in D/J host on real alpha it was the whole loss.

Default tournament trial pair (content-dependent, like J dual-config
and VS2 dual-config precedents; both trial-encoded, smallest wins):
D `{0,3,64,2,0,1,3,3}` (exact-prev, adapt2, alpha_bucket split, warm+
low-floor, host adapt3) and J `{1,2,64,4,1,0,2,0}` (exact-first,
adapt4, prev-residual, low-floor). Gate: trial only if img3-vs **or**
VS2 candidate within 25% of tournament best (`HP_CASC_GATE`,
`HP_CASC_NOGATE` overrides; archive/fast only, edit untouched). The
vs-only first gate missed the cathedral win below (vs=103,943 vs best
69,672, VS2=65,321) — exact-G strength shows up in whichever of
vs/VS2 is close, so the gate is an OR. Never-worse by mode selection
against the full existing tournament (VS2 included).

## Tournament vs base (never-worse, all PASS)

Base = VS2 candidate with `HP_VS2=1`; cand = base + `HP_CASC=1`.

| item | base-fast | **cand-fast** | base-archive | **cand-archive** | public best (REPORT) |
|---|---:|---:|---:|---:|---|
| alpha-1 | 240,313 | **233,772** (−2.7%) | 240,313 | **233,772** | fm4 225,852; cjxl 230,995 |
| alpha-2 | 223,280 | **217,917** (−2.4%) | — | — | fm4 212,337; cjxl 215,648 |
| alpha-3 | 304,254 | **299,894** (−1.4%) | — | — | fm4 286,915; cjxl 289,370 |
| alpha-4 | 249,194 | **242,899** (−2.5%) | — | — | fm4 230,344; cjxl 238,396 |
| alpha-photo | 179,996 | **173,892** (−3.4%) | 177,581 | **173,892** (−2.1%) | cjxl 156,445 |
| cathedral-nave-mirror | 65,321 | **63,613** (−2.6%) | 64,397 | **63,613** (−1.2%) | WebP 71,692; cjxl 91,341 |
| cathedral-nave-coffer | 73,160 | **72,748** (−0.6%) | 72,571 | 72,571 (=base) | WebP 82,374; cjxl 113,588 |
| photo-ish | 124,722 | 124,722 (trial lost) | — | — | QLIC 118,070; WebP 118,816 |
| screenshot-1 | 294,028 | 294,028 (trial lost) | — | — | cjxl 292,922 |
| gradient | 511 | 511 (gated) | — | — | fm4 460 |
| flat-shapes | 423 | 423 (gated) | — | — | cjxl 401 |
| noise | 589,834 | 589,834 (trial lost) | — | — | WebP 589,904 |

Headline: **real alpha frames finally move** — alpha-1..4 total
1,017,041 → **994,482** (−2.2% vs base/img3-VS; still +2.1% vs cjxl
974,409, +4.1% vs fm4 archive routing 955,448), all four won by the
D-host config untuned on alpha-2/3/4. Alpha-photo 173,892 beats
VS2-G archive 177,581 (cjxl gap +13.5% → +11.2%). Cathedral mirror
63,613 beats VS2 archive 64,397 at fast-tier cost; coffer archive
stays VS2 (72,571 < cascade 72,748), tournament keeps base.
Hit rates at the winning cfgs: alpha-1 D ch1/2/3 exact-hit ~83%
each; alpha-photo J ch2 98.7%, ch3 99.7%; mirror J ch2 70%, ch3 83%
(alpha channel itself ~never hits anywhere — its set is pure tax
kept near-zero only by the low floor; key7 alpha-off measured
237,012 vs 237,098 on alpha-1 at adapt3/asplit2, a wash).

enc_cpu (contended): cand-fast alpha-1..4 +1.6…+2.0s over base-fast
(two cascade trials), alpha-photo +0.31, mirror +0.27, coffer +0.18;
losing trials photo +0.45, screenshot +1.73, noise +1.09; gated
gradient/flat ≈0. cand-archive alpha-1 +1.50, mirror +0.80, coffer
+0.33, alpha-photo ≈0 (noise). Decode ≈ base (alpha ~0.62–0.70s,
alpha-photo 0.13–0.15, cathedral ~0.07). Cascade-off (`plain-fast`)
sizes identical to base-fast on alpha-photo/mirror/gradient; edit
tier identical on alpha-1/alpha-photo (cascade archive/fast only).

## Sweep verdicts (alpha-1 / alpha-photo isolation, bytes)

Host controls (key0): D+ alpha cfg 242,066 / 260,121 (= D+ 242,074 /
260,120 + header delta); J-core prev-value 247,320 / 249,313,
prev-residual 250,324 / 242,805, prev-both 248,054 / 248,266
(real Mode J: 247,055 / 238,665 prev-residual — J-core is ~host-
parity on alpha-1, worse on alpha-photo without leaf/cluster).
**D host KEEP for alpha frames** (best 233,772; J best 240,213
key3/adapt2/asplit2). **J host KEEP for alpha-photo/cathedral**
(173,892 / mirror 63,613; D best alpha-photo 177,128 footage-cfg,
mirror D 83,068). Neither host alone covers both classes — dual
trial is the design, not a compromise.

Key (D host, floor16 → low-floor): coarse-prev 246,193→241,240 /
257,479→258,244; exact-first 247,792→239,378 / 189,171→190,477;
exact-prev 246,329 / 233,696; exact-G-only 247,291→242,281 /
188,754→190,358; exact-G single 245,292→242,648 / 189,207→191,751;
coarse-G 244,956→242,255 / 243,236→247,166. **KEEP exact cascade;
KILL coarse-only and single-layer** (cascade layer is worth
~3k alpha-1, ~57k alpha-photo vs coarse-G). Exact-G-only loses to
full exact-first by ~2.9k alpha-1 — G|exact-A sets carry real weight,
not just R-G/B-G|exact-G. **Exact-prev (B-G|exact R-G) is
content-split**: best on alpha frames (233,772 tuned) but destroys
alpha-photo (233,696 vs exact-first 189,171 at same cfg) — B-G|exact-G
is the photo/cathedral key. Coarse >>3/>>5 ≈ >>4 (±100B alpha-1).
**KEEP >>4.**

Alpha-split: alpha-1 exact-first/adapt3 239,378 → asplit1 237,458,
asplit2 237,098, asplit3 237,320. **KEEP split** (hidden-RGB classes
separate); alpha-photo split neutral-to-worse (189,422 asplit2 vs
186,699 warm-off no-split) — split lives in the D trial cfg only.
Adapt shift is content-split the other way: alpha-1 adapt2 238,367 /
adapt3 239,378 / adapt4 241,064 / adapt5 246,323; alpha-photo adapt2
199,011 / adapt3 190,477 / adapt4 186,174 / adapt5 185,821 (D host;
J alpha-photo best adapt4 prev-residual 173,892). Fast adaptation
wins where classes are stable (alpha frames), slow where hit
structure is near-deterministic (alpha-photo) — another reason for
the dual trial pair. Set size 16/32/64/128 within ~50B on both
items: **KEEP 64, size is not the lever** (MTF index cost caps it).
Warm residual probs: alpha-1 +321B if off, alpha-photo −3,778B if
off — content-split, set per trial cfg. D+ footage cfg: alpha-1
250,711 (kill there), alpha-photo 183,742 at adapt3 (second-best D
photo cfg). Host adapt3 (vs D+ alpha cfg adapt4): alpha-1
234,712 vs 235,205 at adapt3-cascade — small keep in D trial cfg.

## Compat / robustness

- Cascade off: byte-size identical to base on checked items; base
  files (incl. VS2 hdr[3]=11) decode unchanged in candidate.
- Cascade files (hdr[3]=12) do **not** decode in base decoder
  (rc0 garbage, hash mismatch — ship decoder with encoder, same as
  VS2/J). Truncation-half, mid-stream bit-flip, bad host/key/setmax
  header bytes: reject rc1, no crash (both hosts, spot checks).
  Truncation to 20B returns rc0 garbage (no stream length/checksum
  in format; arithmetic decoder zero-fills) — hardening scope,
  same class as D/J. Decoder validates host/key/setmax/adapt/subcfg/
  asplit/flags ranges and hit index < set size, exp index capped.
- Decode is integer-only; float only in encoder tile-mode scoring
  and Q8 cost table init.

## Integrator notes / open

- Env-gated only; default behavior unchanged. Enabling `HP_CASC=1`
  in fast/archive is measured never-worse on this bench (12/12 fast,
  4/4 archive rows); edit tier untouched.
- Losing-trial CPU is the cost to gate better: photo/screenshot/noise
  trials lose (+0.45…+1.73s contended). Next levers, in order:
  (1) per-tile or per-class benefit gate inside cascade (img3/VS2
  pattern) — also fixes gradient/flat isolation catastrophe
  (1,917/3,942 vs host controls 1,274/1,867; tournament already
  protects); (2) scout from sampled exact-G hit rate instead of
  vs/VS2-size gate; (3) cascade inside full Mode J (leaf/cluster/
  RCT interactions untested — J-core only here); (4) cathedral
  remaining six + flat-art/logo corpus before headline claims beyond
  mirror/coffer; (5) combine with work-gctx prevres/maxerr contexts
  in the D host.
- Cross-learning note for other lanes: any membership/escape model
  on this arithmetic coder needs the low prob floor, or the
  membership tax eats the win on exactly the content where residuals
  are already cheap. img3-VS avoided it via benefit-gated activation;
  cheaper-of + low floor is the alternative that keeps sets always
  available.

## Reproduce

```sh
cd ~/workspace/holopress/work-cascade
python3 patch_cascade.py   # base.c -> holopress6.c (asserts hunks)
gcc -O3 -march=native -o hp6base base.c -l:libzstd.so.1 -lm -lpthread
gcc -O3 -march=native -o hp6casc holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 run.py alpha-1,alpha-2,alpha-3,alpha-4,alpha-photo,cathedral-nave-mirror,cathedral-nave-coffer,photo-ish \
  "base-fast|cand-fast"
python3 run.py screenshot-1,gradient,flat-shapes,noise "base-fast|cand-fast"
python3 run.py alpha-photo,cathedral-nave-mirror,cathedral-nave-coffer,alpha-1 \
  "base-archive|cand-archive"
# isolation: HP_CASC_CFG=0,3,64,2,0,1,3,3 ./hp6casc e W H --only-casc
#            HP_CASC_CFG=1,2,64,4,1,0,2,0 ./hp6casc e W H --only-casc
```
Corpus: `../work-cjxl2/corpus/*.rgba` + `meta.json`. Data: `results.jsonl`.
