# HoloPress cascade inside full Mode J (work-jcasc, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Codec only; site frozen, no
mainline install, no push, REPORT.md untouched. Base candidate =
`work-merge3/holopress6.c` (copied to `base.c`, md5 a92de0ce… =
merge3; binary `hp6merge3base` = merge3 `hp6merge3`). Candidate =
base + `patch_jcasc.py` (asserts every hunk, atomic .tmp+replace,
byte-identical regeneration verified md5 dde5dcdd…/e8eab1ad…)
applied to `base.c`→`holopress6.c` and
`cascade.inc.c.orig`→`cascade.inc.c`. Ideas only, clean-room
integer; no libjxl/fm4/AGPL/GPL code. Every size is a real run,
SHA-256 exact RGBA PASS incl. hidden RGB under alpha=0, decode
under hostile env: **50/50 tournament bench rows + 306/306
isolation rows**. CPU heavily contended (parallel lanes) — times
are upper bounds, sizes deterministic.
Build: `gcc -O3 -march=native -o hp6jcasc holopress6.c -l:libzstd.so.1 -lm -lpthread`
Use: `HP_MERGE3=1 HP_JCASC=1` adds the jcasc tournament candidate
after cascade; `--only-jcasc` isolation with
`HP_JCASC_CFG=key,setmax,casc_adapt,asplit,warm,xfsplit` +
existing `HP_CJXL*` knobs.

## What was built

**Mode JCASC, hdr[3]=14**: 8B cascade cfg prefix + full Mode J
payload. The work-cascade exact-first core (cheaper-of exact-hit /
coarse-hit / escape+host-residual, decoder-derived MTF sets, low
prob floor option) now wraps residual coding inside `cj_pass`
itself, so it composes with everything Mode J has: per-16×16-tile
predictors incl. weighted, grad729 × max_error × prev-channel
contexts, per-group RCT, leaf offset/multiplier (flag bit included
in the cheaper-of cost and warm adaptation), histogram-cluster
prob-init. `cur[]` semantics follow the group's RCT (ch1 = G under
subtract-green = exact-G cascade; Y/R/B otherwise); classes
optionally split by xf (×5 class space) so sets never mix channel
semantics. Key=0 control = full J + 8B exactly (mirror 95,608 vs
95,600; J controls reproduced: prev1 95,600/238,665, prev0
104,624/243,858 mirror/alpha-photo).

Also built: **escaped-only leaf/cluster stats**
(`HP_JCASC_ESCSTATS=1`, encoder-only): stats passes simulate the
cascade cheaper-of decision + prob adaptation exactly (shared
`casc_decide`) and collect leaf/cluster statistics only for
escaped residuals.

## Mechanism findings (isolation, mirror / alpha-photo / alpha-cathedral)

1. **Cluster prob-init is poison with cascade, escstats only
   partly cures it.** Full mask63 prev1: 74,039/183,363/96,944.
   Removing cluster (mask23): 63,528/173,641/84,490. Escaped-only
   stats: mask55 69,866→65,971 mirror — stream improves 1,557B
   but the 4,691B assign blob still kills it; K=16 still bad
   (64,649). KILL cluster in jcasc.
2. **RCT scout is cascade-blind and destructive.** All 12 mirror
   groups pick non-subtract-green (residual-optimal, exact-G-set
   fatal): mask63 74,039 vs no-RCT mask55 71,350 vs mask23 63,528
   (prev1). Huge hysteresis (100) = forced SG = no-RCT sizes.
   KILL RCT in jcasc trials (xf forced 1); cascade-aware RCT
   scoring is the untested fix.
3. **Leaf offset/mult ≈ wash** once cluster is off (mask23 vs
   mask7/mask6 within ±400B, sign flips per item; escstats leaf
   62,842 vs no-leaf 62,837 mirror). KILL leaf (saves a stats
   pass).
4. **Context stripping wins alpha-photo**: grad729-only contexts
   (mask0, warm2) = **169,346**, vs maxerr+prev mask6 prev1
   171,822, full J 238,665, merge3 archive 171,393. Escaped
   residuals are a selected hard tail — fewer contexts adapt
   faster. Cathedral wants the opposite (mask6 prev1 best).
5. **Warm/floor is content-split, opposite of alpha frames.**
   Cathedral: warm1 (warm-adapt + floor16) ≫ warm2 (low floor):
   mirror mask6prev1 62,837 vs 63,781, mandala 77,888 vs 79,998,
   alpha-cathedral 81,957 vs 84,286. Alpha-photo: warm2 wins
   (169,346 mask0). The low floor lets esc/tree probs collapse
   and the greedy cheaper-of stops preserving hit option value;
   on D-host alpha frames the floor-16 membership tax dominates
   instead (work-cascade finding stands there).
6. **Honest attribution**: most of the cathedral gain is the
   warm1 retune, not full-J hosting — J-core cascade with warm1
   alone gets mirror 62,710 / mandala 77,752 / alpha-cathedral
   81,962 / coffer 72,419 (vs jcasc 62,837/77,888/81,957/72,452).
   Full-J-specific wins: alpha-photo context-strip (169,346, no
   J-core equivalent) and small crypt/curved edges. Retuning
   cascade's J-host trial to warm1 is the cheaper partial
   alternative for the integrator.

Sweep kills: key3 exact-prev in J (mirror 77,668), casc_adapt
≠4 (2: 65,363, 3: 63,600, 5: 64,489 mirror at warm2), asplit
(neutral cathedral, worse alpha-photo), setmax 32 ≈ 64.

## Tournament candidate + gate

Trials (fast 2, archive 3): {prev1, mask6, xf1, key2, adapt4,
warm1} cathedral; {prev0, mask0, xf1, key2, adapt4, warm2}
alpha-photo; archive adds {prev1, mask6, warm2} middle.
Gate: merge3 host-scout hint = J **and** cascade trial within
2% of current best (`HP_JCASC_GATE`, `HP_JCASC_NOGATE`
overrides; archive/fast only, edit untouched). Verified skips:
alpha-1..4 (D hint), photo-ish (cascade +2.5%), footage-1
(+2.1%), helix (+5.5%) — jcasc lost every such isolation
(alpha-1 best jcasc 242,643 vs D-cascade 233,772; photo 126,339
vs 124,722; footage-3 162,719 vs 158,431). Never-worse by
construction vs merge3 (superset tournament) and measured below.

## Bench vs merge3 (subset, all PASS)

Fast, 15 items, 30/30 PASS: **2,233,747 vs 2,245,704 (−0.53%)**,
7 wins / 8 ties / 0 losses.
- alpha-photo 173,892→**169,346** (−2.6%; cjxl 156,445, gap
  +11.2%→**+8.2%**), alpha-cathedral 83,825→**81,957** (−2.2%;
  cjxl 122,069, −32.9%).
- Cathedral: mirror 63,613→**62,837**, mandala 79,423→**77,888**,
  coffer 72,748→**72,452**, crypt 67,490→**65,849**, curved
  63,136→**61,841**, helix tie 64,808 (VS2). Six fast
  411,218→**405,675**.
- Ties: alpha-1..4 total 994,482 (cjxl 974,409, +2.1%),
  photo-ish 124,722, footage-1 299,134, footage-3 158,431.

Archive, 8 items, 16/16 PASS: **655,503 vs 663,786 (−1.25%)**,
6 wins / 2 ties / 0 losses. alpha-photo 171,393→**169,346**,
alpha-cathedral 83,825→**81,957**; cathedral six
408,568→**404,200** (−1.1%; fm4 384,803 still bar, +5.0%
behind; WebP 478,920 −15.6%; cjxl e9 585,260 −30.9%). Coffer
72213/helix 63572 stay VS2-archive (jcasc trials lost, kept
base). Edit spot 4/4 PASS, sizes identical to merge3-edit
(mirror 69,207, alpha-photo 256,256).

## Compat / robustness

- Merge3 files decode in jcasc PASS; plain (HP_JCASC off) mirror
  size identical to merge3 (63,613 hdr12) — default behavior
  unchanged, candidate is env-gated only.
- hdr14 files do not decode in merge3 base (rc0 garbage, hash
  mismatch — ship decoder with encoder, same class as 11/12/13).
- Truncation half/20B, mid-stream bit-flip, bad key/reserved
  header bytes: reject rc1, no crash. Decoder validates cascade
  cfg ranges + chmajor conflict; Mode J blob validation inherited.
- Decode integer-only; float only in encoder tile/cluster/RCT
  scoring as in Mode J.

## Verdict + next levers

**KEEP jcasc as gated tournament candidate** (never-worse,
−1.25% archive subset, alpha-photo gap to cjxl 9.6%→8.2%,
cathedral six −1.1%). **KILL full-mask63 jcasc** (cluster+RCT+
leaf all lose inside cascade; the winning form is stripped J:
tile predictors + grad729×maxerr×prev or grad729-only, SG
forced). Integrator choice: jcasc candidate as-is, and/or the
cheaper cascade J-host warm1 retune (captures most cathedral
gain, none of alpha-photo).

Next levers, in order: (1) cascade-aware RCT group scoring
(sampled exact-G hit rate per xf) — only path to RCT paying
inside cascade, photo/footage class; (2) per-tile/per-class
cascade benefit gate + context-count scout (mask0 vs mask6 from
sampled hit rate) to cut trial CPU; (3) warm/floor as a
per-class prob-floor schedule instead of trial split;
(4) cluster assign-map coding cheaper than zstd blob or
context-count reduction before retrying cluster; (5) full-corpus
bench before headline claims beyond this subset (flat-art-13 /
photo-phone-1 J-hint items untested here).

## Reproduce

```sh
cd ~/workspace/holopress/work-jcasc
python3 patch_jcasc.py
gcc -O3 -march=native -o hp6jcasc holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 bench.py "jcasc-fast|merge3-fast" alpha-photo,alpha-cathedral,alpha-1,alpha-2,alpha-3,alpha-4,cathedral-nave-mirror,cathedral-deco-mandala,cathedral-nave-coffer,cathedral-nave-crypt,cathedral-nave-curved,cathedral-nave-helix,photo-ish,footage-1-crop512,footage-3-crop512 4 results.jsonl
python3 bench.py "jcasc-archive|merge3-archive" alpha-photo,alpha-cathedral,cathedral-nave-mirror,cathedral-deco-mandala,cathedral-nave-coffer,cathedral-nave-crypt,cathedral-nave-curved,cathedral-nave-helix 4 results.jsonl
# isolation: HP_JCASC_CFG=2,64,4,0,1,1 HP_CJXL=6 HP_CJXL_PREVMODE=1 HP_CJXL_XF=1 ./hp6jcasc e W H --only-jcasc
```
Data: `results.jsonl` (tournament), `iso.jsonl` (306 isolation
rows). Corpus: `../work-cjxl2/corpus/*.rgba` + merge3 bench items.
