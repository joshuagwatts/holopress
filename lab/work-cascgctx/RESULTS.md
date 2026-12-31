# HoloPress gctx contexts in cascade D host (work-cascgctx, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = `work-merge3/holopress6.c`
(md5 a92de0ce…, copied to `base.c`; `cascade.inc.c.orig` = merge3 cascade
inc, md5 b355d3e5…). Candidate = base + `patch_cascgctx.py` (asserts every
hunk, atomic write, byte-identical regeneration verified; generated
`holopress6.c` md5 a34bec72…, `cascade.inc.c` md5 69da6614…). Work only in
`work-cascgctx/`; no mainline install, no site/REPORT edit, no push. Ideas
only, clean-room integer (JXL MA properties max_error / previous-channel
via work-gctx; no libjxl/fm4/AGPL/GPL code). Every size is a real run,
SHA-256 exact RGBA PASS incl. hidden RGB under alpha=0, decode under
hostile env (header carries params): 52/52 tournament rows + 3/3 gate
re-verify + 275/275 isolation rows + 28/28 tuning rows. Times are wall
under 4-way parallel on a heavily contended VM (parallel lanes) — not
comparable across rows; sizes deterministic, trial counts are the CPU claim.
Build: `gcc -O3 -march=native -o hp6cascgctx holopress6.c -l:libzstd.so.1 -lm -lpthread`
(base `hp6merge3` builds from pristine copies in a temp dir — `base.c`
includes `cascade.inc.c` by name; see Reproduce).
Use: `HP_MERGE3=1 HP_CASCGCTX=1` adds the candidate to the merge3
tournament. Without `HP_CASCGCTX`, behavior/sizes = merge3 exactly
(verified below). Isolation: `HP_CASC_CFG=0,3,64,2,0,1,3,4,G --only-casc`.

## What was built

Cascade D host (host 0, channel-major A,G,R-G,B-G) residual ctx was
grad729 × W-err-bucket × alpha-pattern × N-err-bucket × tile-mode
(alpha cfg ctxmask 84). Two gctx properties, both decoder-computable in
channel-major order (errmap updated after every sample, hit or escape):

- **max_error**: bucket(0 / ≤2 / ≤8 / >8) of max |residual| over
  W/N/NW/NE, same channel (g62: 8-neighbor variant, prev row x−2..x+2).
- **prev-residual**: bucket of |residual| of previous channel, same
  pixel (`errmap[ch−1][i]`, fully coded; ch0 bucket 0).

Enum in cfg field 9 (63 values swept; full table in cascade.inc.c header):
residual-ctx slot replacements (eb_src = W-err slot, n_src = N-err slot,
fold = drop slot), extra ctx factors, and esc/tree prob splits (sets
shared). gctx=0 = merge3 cascade exactly (8B payload, hdr[3]=12);
gctx>0 = 9B payload, **hdr[3]=14**, byte 8 = enum. J host rejects gctx
(it already carries max_error × prev-channel).

**Winning design: max_error replaces BOTH err slots, one folded.**
g53 = eb=maxerr4, n=fold, esc/tree split by maxerr≥3 (escP 2);
g62 = eb=maxerr8-neighbor, n=fold, same esc split. Default tournament
trials = both, on D trial cfg `{0,3,64,2,0,1,3}` with **host_adapt 4**
(not merge3's 3 — interaction, see sweep). Scout gate: D-host hint only
(alpha frames); J-winning items measured losing and are gated out
(`HP_CASCGCTX_NOGATE` forces; `HP_CASCGCTX_CFGS="g,g"` / `HP_CASCGCTX_CFG=`
override). Never-worse by mode selection (appended after cascade).

## Tournament vs merge3 (never-worse, all PASS)

11 items (alpha-1..4, alpha-photo, cathedral six), fast + archive.
Merge3 rows reproduce work-merge3 RESULTS exactly on every item.

| item | merge3 fast | **cand fast** | merge3 archive | **cand archive** |
|---|---:|---:|---:|---:|
| alpha-1 | 233,772 | **229,849** (−1.68%) hdr14 | 233,772 | **229,849** |
| alpha-2 | 217,917 | **213,642** (−1.96%) hdr14 | 217,917 | **213,642** |
| alpha-3 | 299,894 | **293,252** (−2.21%) hdr14 | 299,894 | **293,252** |
| alpha-4 | 242,899 | **239,087** (−1.57%) hdr14 | 242,899 | **239,087** |
| **alpha-1..4** | **994,482** | **975,830 (−18,652, −1.88%)** | 994,482 | **975,830** |
| alpha-photo | 173,892 | 173,892 (=, J host) | 171,393 | 171,393 (=, VS2) |
| cathedral six | 411,218 | 411,218 (=) | 408,568 | 408,568 (=) |
| **11-item total** | **1,579,592** | **1,560,940 (−1.18%)** | **1,574,443** | **1,555,791 (−1.18%)** |

4 wins / 7 ties / 0 losses per tier. Alpha-1..4 vs public (merge3
RESULTS numbers): cjxl e9 974,409 — gap +2.1% → **+0.15%** (1,421 B);
fm4 archive routing 955,448 — still +2.13% behind. Cathedral/alpha-photo
unchanged: D+gctx isolation there is 79.6k–99.4k / 240.4k vs J-host
63.6k–79.4k / 173.9k — the D host is simply the wrong host for those,
gctx or not (same host split work-cascade found). Edit tier identical
(mirror 69,207, flat-shapes 329; cascade/cascgctx gated out as designed).
Candidate off (`HP_CASCGCTX=0`): mirror 63,613, flat-shapes 325 =
merge3. Plain (no HP_MERGE3): mirror 69,206, flat-shapes 325 = merge3 plain.

CPU: +2 D-host trial encodes where the scout opens (alpha frames),
0 elsewhere. Single-trial option (`HP_CASCGCTX_CFGS=62`) costs 576 B
alpha total (976,406 vs 975,830) for half the added trials. Decode:
same arithmetic stream shape, ctx recompute only — no ring, no extra
state beyond esc/tree prob split ×2.

## Sweep verdicts (D-host isolation, `--only-casc`, bytes)

Controls exact: g0 alpha-1 233,772 / mirror-D 83,068 / J 63,613 +
alpha-photo-J 173,892 — custom ctx replicates `d_ctx_index` at g0.

Alpha-1 (g0 = 233,772), host_adapt 3 unless noted:
- **max_error KEEP, as replacement**: n=maxerr (g1) 232,512;
  eb=maxerr (g12) 233,154; both slots (g25) 231,422; fold one slot
  (g50/g51) identical 231,422 (duplicate partition — folding cuts nctx
  4× free); +esc maxerr≥3 split (g53) 230,943; 8-neighbor maxerr
  (g62) 230,647; **host_adapt 4: g62 229,849 / g53 230,038** (g0 at
  host_adapt 4 loses: 234,878 — slower adaptation pays only once the
  ctx is maxerr-keyed; host_adapt 2/5 both lose big, 243,082/234,149).
- **prev-residual KILL in residual ctx**: eb=prevres (g2) 234,473,
  extra factor (g5) 237,181, coarse extra (g28) 235,233, signed-prevres7
  (g44) 234,241, prevres8 (g46/g47) 235,301 — every form loses on alpha
  frames. Reason: exact-prev cascade key (B-G|exact R-G) + asplit already
  carry previous-channel information; prev *residual magnitude* adds
  dilution only. (Host-relative again: prevres was the cathedral winner
  in plain G, work-gctx; redundant here, as in VS2 fusion, work-combine.)
  Prevres survives only inside esc coarse splits in losing-on-alpha
  combos (g11/g26, cathedral-D-shaped).
- **Extra ctx factors KILL** (dilution at 746k base contexts): maxerr4
  extra (g4) 234,967, both16 (g6) 238,403, coarse4 (g7) 235,862.
- **Esc/tree splits: coarse maxerr KEEP, fine KILL**: esc maxerr4 (g8)
  234,553, esc16 (g16/g23/g31) 235,780–237,693, esc coarse4 (g10)
  233,620, esc maxerr≥3 (g53/g62) the winner above; esc maxerr≥1 (g59)
  231,797 and ≥3-on-g50 (g60) 231,054 bracket it.
- **Finer maxerr bucket KILL**: maxerr8 slots (g40–g43, g48/g49)
  233,266–234,395 — dilution beats resolution, and nctx ×4 is slower.
- Cfg tuning at g62: casc_adapt 2 keep (1: 231,991, 3: 232,018 at
  host3; same order at host4), asplit1 keep (0: 234,064, 2: 231,845,
  3: 230,909), key3 keep (key2: 231,987), setmax 64 keep (32: 230,663,
  128: 230,634 at host3 — within noise of 230,647, not adopted).
- Alpha-2/3/4 confirm g62/g53 split (g62 wins 1/2, g53 wins 3/4 at
  host4) — hence the two-trial default. Alpha-photo D best g31 239,623
  (esc16 combo) and mirror D best g45 76,786 — both still ≫ J host;
  no D-host enum closes the host gap, scout gate reflects that.
- Cathedral D isolation (g26 esc-coarse combo): mandala 104,789→96,939,
  helix 89,343→80,343 etc. — gctx helps D there too (−7–10%), just not
  enough vs J. If a future lane merges D/J hosts, g26 is the
  cathedral-shaped enum, g62/g53 the alpha-shaped pair.

## Compat / robustness (compat.py)

- Merge3 files decode in candidate PASS (alpha-photo/mirror); candidate
  hdr12 files likewise. hdr14 files do **not** decode in merge3 decoder
  (rc0 garbage, hash mismatch — ship decoder with encoder, same class
  as cascade/VS2/J).
- hdr14 corruption spot checks (forced isolation files, both items):
  trunc-half rc1, bad gctx byte (99) rc1, gctx=0 in hdr14 rc1, bad host
  rc1, mid-stream bit-flip rc1, trunc-20B rc0 garbage (no stream
  length/checksum; hardening scope, same as D/J/cascade). No crashes.
  Decoder validates gctx enum/host/key/setmax/adapt/subcfg/asplit/warm
  ranges via `casc_cfg_valid`; J-host+gctx encode rejected rc2.
- Decode integer-only; header carries every parameter (hostile-env
  decode in every bench/isolation row).

## Integrator notes / open

- **KEEP**: fold into merge3 tournament as `HP_CASCGCTX` candidate
  (or always-on under HP_MERGE3 — measured never-worse, scout-gated;
  edit tier untouched). Alpha frames are the win; everything else ties.
- Next levers: (1) maxerr ctx in J host is already there — the remaining
  alpha gap to fm4 (+2.13%) / cjxl (+0.15%) is not contexts in D;
  (2) per-tile benefit gate to skip the second trial where g62/g53
  agree; (3) D/J host merge would let g26-class esc splits serve
  cathedral; (4) footage subcfg (ctx2 signed eb) untested with gctx —
  footage crops are merge3's biggest cjxl gap (+11–12%) but cascade
  gate rarely opens there; check before claiming.

## Reproduce

```sh
cd ~/workspace/holopress/work-cascgctx
python3 patch_cascgctx.py        # base.c+cascade.inc.c.orig -> candidate
gcc -O3 -march=native -o hp6cascgctx holopress6.c -l:libzstd.so.1 -lm -lpthread
mkdir -p /tmp/cascgctx-base && cp base.c /tmp/cascgctx-base/holopress6.c
cp cascade.inc.c.orig /tmp/cascgctx-base/cascade.inc.c
cp flat2.inc.c vs2.inc.c /tmp/cascgctx-base/
gcc -O3 -march=native -o hp6merge3 /tmp/cascgctx-base/holopress6.c -l:libzstd.so.1 -lm -lpthread
python3 bench.py "merge3-fast|cand-fast" alpha-1,alpha-2,alpha-3,alpha-4,alpha-photo,cathedral-nave-mirror,cathedral-deco-mandala,cathedral-nave-coffer,cathedral-nave-crypt,cathedral-nave-curved,cathedral-nave-helix 4 results.jsonl
python3 bench.py "merge3-archive|cand-archive" alpha-1,alpha-2,alpha-3,alpha-4,alpha-photo,cathedral-nave-mirror,cathedral-deco-mandala,cathedral-nave-coffer,cathedral-nave-crypt,cathedral-nave-curved,cathedral-nave-helix 4 results.jsonl
python3 run.py alpha-1,alpha-photo,cathedral-nave-mirror 0,1,2,3,25,50,53,62,J 3 0 4 iso.jsonl
python3 compat.py
```
Corpus: `../work-cjxl2/corpus/*.rgba` + `meta.json`.
Data: `results.jsonl`, `results-gate.jsonl`, `iso.jsonl`, `iso-tune.jsonl`.
