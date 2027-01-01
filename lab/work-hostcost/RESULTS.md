# HoloPress hostcost — (adapt,K) trials in cluster-init Mode J host (work-hostcost, 2026-12-31)

Creator: Joshua Garrett Watts / Holowatts. Codec only; candidate
only, no mainline install, no site push, no GitHub. Base =
merge8 candidate (`base.c` + `*.inc.c.orig` pristine merge8,
`HP_MERGE8=1`; REPORT 2026-12-31l). Candidate = asserted
`patch_hostcost.py` (atomic write) + `./regen.sh` (regenerates
+ builds `hp6hostcost` and `hp6merge8-ref`; regen.log
regen-built). Clean-room integer; no fm4/PAQ/libjxl/GPL/AGPL
code, no Grok code. Every size is a real run; bench decode is
SHA-256 exact RGBA under hostile env. Encode CPU is per-child
user+sys rusage. Scope note: lane wrapped to a measured
verdict on parent direction (photo first) — subset bench, not
full corpus; other classes never-worse by tournament
min-selection construction (below), not by full-corpus measure.

## Env (exact)

- **Candidate: `HP_MERGE8=1 HP_HOSTCOST=1 HP_TIER=fast|archive`**
  (or `HP_CAND=...hostcost...`). Edit tier excluded.
- **Plain and `HP_MERGE8=1`-only encode byte-identical to
  merge8** (compat below; trials inert without the env).
- Scout only: `HP_HOSTCOST_CFG="6:16,5:16,6:32"` trial pairs
  (adapt:K), `HP_HOSTCOST_FORCE=1` bypasses spend gates.
- No new hdr, no decoder change: adapt byte + cluster blob
  already ride the J payload (hdr10/hdr24); compat decodes the
  hostcost file exact in the merge8-ref decoder.

## Measured bit diagnosis (diag.log, hpdiag, HP_HC_DIAG=1)

Archive winners, ideal-bit class meters:

- **flat-art-1 (J/jlm host, plain-J stream 350,796 B of
  359,522):** literal residual dominates — ch0/1/2 nonzero
  75,656/60,112/59,122 B, exponent 34,980/36,952/39,917 B,
  mantissa 11,426/13,707/15,715 B (≈347k of 351k stream).
  Tile modes 2,172 B, alpha ≈1,033 B, cluster blob 8,697 B.
  Literal probs start from two-pass cluster init (clinit) but
  adapt at shift 4 (1/16 per sample), chasing noise; and the
  cluster-K pick (`est=bits/8+nctx*0.15`) ignores blob bytes
  and init dilution, always picking K=64 (est 346,806 vs
  K32 348,502 vs K16 353,288 — est order is backwards vs
  actual, below). That pair is the largest attackable cost.
- **screenshot-1 (flat2/holes host, 272,766 B blob):**
  idxres hybrid+extra 197,185 B dominates; token classes
  ≈49k B (oracle tokctx 49,002 B), extra 39,864 B. Not a
  J-host literal-adapt problem; untouched here, never-worse
  only.
- **cathedral-nave-helix (mixg host, 62,377 B metered):**
  cache events 13,004 B, token-type 10,456 B, dist 3,233 B,
  value classes 5,762+3,988+5,757+5,098 B, residual
  nz/exp/mant ≈12.5k B total. Token/cache coding dominates,
  not literal adaptation.

## Mechanism + probe evidence (probes*.log, merge8-ref binary)

Actual-encode (adapt,K) trials in the J host (plain hdr10
slot and jlm hdr24 slot, reusing the built jlm plan), gated
to J host within 103% of current best (jlm slot: jlm winning
or within 103%), min-selection into the tournament ⇒
never-worse vs merge8 by construction. Default pairs
6:16, 5:16, 6:32.

Env-knob probes, flat-art-1 archive jlm (plan rebuilt per
probe): adapt4/K64 **358,053** (merge8) / adapt3 369,989 /
adapt5/K64 353,458 / adapt6/K64 352,165 / adapt7/K64 353,033
/ adapt8/K64 357,305 / adapt6/K32 351,082 / adapt5/K32
352,325 / **adapt6/K16 350,338** / adapt6/K128 353,345.
Cath/mixg slow-adapt probes measured worse (probes2/3.log:
cath adapt5 55,058 / adapt6 55,812 vs 54,807 base; no
two-pass init there), so trials are J-host only.

## Bench subset (results.jsonl, 6/6 SHA-256 PASS hostile decode)

`HP_MERGE8=1 HP_HOSTCOST=1` vs published merge8 sizes:

| item | tier | hostcost | merge8 | diff | hdr | enc_cpu (merge8) |
|---|---|---:|---:|---:|---|---:|
| flat-art-1 | archive | **352,255** | 358,053 | **−5,798 (−1.62%)** | 24 | 79.5 (64.3) |
| flat-art-1 | fast | **352,247** | 358,052 | **−5,805 (−1.62%)** | 24 | 41.2 (29.7) |
| photo-ish | archive | 116,642 | 116,642 | 0 | 22 | 24.3 (21.1) |
| photo-ish | fast | 117,033 | 117,033 | 0 | 22 | 8.6 (7.4) |
| gradient | archive | 511 | 511 | 0 | 0 | 0.60 (0.55) |
| gradient | fast | 511 | 511 | 0 | 0 | 0.34 (0.33) |

Trial log (bench.log/results.jsonl): flat-art-1 jlm trials
adapt6/K16 352,255, adapt5/K16 353,469, adapt6/K32 352,255
(archive; fast 352,247/353,464/352,247) — plan reuse at
adapt4/K64 costs ≈1,917 B vs the 350,338 probe optimum
(plan-rebuild lever, not taken). Photo-ish archive: J gate
fired (host 125,836 vs cur 124,722), trials improved J to
122,436 (adapt6, −3,400 on the J candidate) but escmix
116,642 still wins by 5,794; fast gate skipped (jlm-cover
rule). Gradient: no J host, no trials. Encode CPU +24%/+39%
on flat-art-1 (3 trial encodes), +15%/+16% photo-ish archive
(trials spent, rejected) — gate tightening is the CPU lever
if merged. Decode CPU ≈ merge8 (0.78–0.86 flat-art-1).

fm4 hole after: flat-art-1 archive 352,255 vs fm4 310,913 =
**+13.30%** (was +15.16%); helix +13.43% and screenshot
+12.79% unchanged (never-worse only). Still double-digit;
5–10% over public best not achieved on these classes.

## Photo applicability (parent question, with numbers)

Diagnosis transfers only weakly to photo hosts. Kodak/photo
winners are mixg/kodak3 (hdr27) and escmix (hdr22), not the
J host; mixg cost is token/cache/dist (≈26.7k of 62.4k B on
helix) with residual ≈12.5k B, and slow-adapt measured worse
in cath/mixg (no clinit). On photo-ish the J candidate itself
does gain −3,400 B (−2.7%) from adapt6/K16, but it starts
9,194 B behind the escmix winner and ends 5,794 B behind —
not binding. Kodak not run (photo lanes own it; aggregates
only if used): expect gate spend only where J is within 3%
of best, wins unlikely where hdr27/22 win by >3%.

## Compat

compat.py **12/12 PASS**: plain + HP_MERGE8-only byte-identical to merge8-ref
(flat-shapes, alpha-photo, fast); hostcost flat-art-1 archive
352,255 hdr24, hostile-env decode SHA-256 exact, decodes
exact in merge8-ref decoder (no decoder change), trunc-half/
20B rc=1, mid bit-flip no crash; edit tier byte-identical
(flat-shapes, alpha-photo). See compat.log for the run.

## Verdict: KEEP (candidate), narrow

Keep as env-gated candidate: −5.8 KB (−1.62%) on the worst
fm4 hole both tiers, never-worse by construction, no format
change, plain/merge8 byte-identical. Not a photo lever and
not a hole closer (+13.30% remains). Before any merge:
full-corpus bench (spend/wins on plain-J items unknown),
gate CPU trim (photo-ish archive spent 3 trials for a
rejected candidate), plan-rebuild trial for the extra
≈1.9 KB probe gap. Install/site/merge remain Joshua's go.

## Reproduce

```sh
cd ~/workspace/holopress/work-hostcost
./regen.sh
python3 bench.py "hostcost-archive|hostcost-fast" flat-art-1,photo-ish,gradient 3 results.jsonl
python3 compat.py
```
Data: `diag.log`, `probes*.log`, `results.jsonl` (6 rows),
`bench.log`, `compat.log`, `regen.log`. Corpus:
`../work-cjxl2/corpus/*.rgba` + `../work-flat2/corpus.py`.
fm4 bytes from work-merge8 RESULTS (flat-art-1 310,913).
