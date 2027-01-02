# HoloPress timeoutfix candidate — RESULTS

Candidate lane (`work-timeoutfix/`), base merge15; integrated
into work-merge16 2027-01-02. No install/site. Tuning on held-out **dev** split only; the one test item
touched was `gradient-test-024`, solely to reproduce/verify the hash bug.

## 1. Fast hash fail `gradient-test-024` — root cause + fix

Reproduced isolated with merge15 binary, fast tier: encode ok, 38,129 B,
hdr22 (escmix) host10 (cjxl) profile59, winner `escmix-cjxl`; decode
fails (`escmix decode failed`, rc1, 0 B out). Not a timeout (enc ~1.7 CPU-s).

Root cause (instrumented trace build in `dbg/`): `esc_register_base()`
registry entries outlive the trials that registered them. At escmix
reset on encode, 11 stale entries remained — freed heap bases and bases
pointing into dead stack frames. The cj tile-mode prob array `mp[9][4]`
(stack, unregistered) fell inside a stale cath `stree` kind-10 range,
so encode keyed those bits kind=10 idx=617…; a fresh decoder has an
empty registry and keys them kind=0. Mixer contexts diverge from bit 0;
file is undecodable by construction. Same hazard for any unregistered
prob array landing in a stale range / reused allocation.

Fix (always on, not gated by `HP_TIMEOUTFIX`, no format change):
- `esc_bases_clear()`; registry + lookup cache cleared before every
  escmix host trial encode (cath/cjxl/flat2/photo/fitpred/tilegate)
  and before hdr22 host decode.
- `esc_register_base()` evicts overlapping other-kind stale entries
  (reused allocation).
- Tile-mode/flag probs deliberately NOT registered as new kinds:
  kind-0 semantics preserved, old-decoder compatibility kept.

Verified: `gradient-test-024` fast now 38,127 B, decode exact with new
binary AND with merge15 decoder. Fixed files are backward-compatible;
the corrupt merge15-produced file stays corrupt.

## 2. Archive timeout pathology (dev profiles, merge15, HP_PROFILE=1)

No single loop — dozens of full candidate passes/trials:

- `photo-dev-000` archive: 53,532 B, 46.26 CPU-s. Bitmix 20.5 CPU-s
  (19 trials, winner trial 4; losers abort only at exact limit near
  end), mixg 8.1 (4 full trials, no abort), kodak3/pattern-ctx 6.2,
  pattern-basis 4.5, photo ~3.9, rest ~1.5.
- `alpha-dev-000` archive: 31,042 B, 27.74 CPU-s. Bitmix 12.3 (19
  near-duplicate trials all completing, sizes 31,042–31,710), mode-G
  full sweep 8.9 (fast scout beat hint by only 1.1%), mixg 2.7,
  longmatch 1.4, vs2 ~1.0.
- Alpha is spatially heterogeneous (rows 0–31 dense, 64–223 near-flat):
  early output rate ≫ whole-image average. Naive row-fraction
  projected abort false-aborts winners (measured: v2 alpha +6.2%).

Held-out archive timeouts (600 s wall, contended VM) follow directly:
tens of CPU-seconds × contention. CPU time is the honest metric here.

## 3. Candidate design (`HP_TIMEOUTFIX=1`; esc fix always on)

- **CPU budget** (process CPU, env `HP_BUDGET_CPU`, 0=off): archive
  `4.0 + n*1.4e-4` (13.18 CPU-s @256²), fast `1.5 + n*6e-5`
  (5.44 @256²), edit none by default. Gates before photo/mixg/kodak3/
  pattern/escmix/jlm/bitmix; pre-bitmix families reserve 45% for
  bitmix (runs last, often wins). Checks are between families/trials,
  so overshoot by one trial is possible (measured).
- **Projected-rate abort** in bitmix `bm_walk` + mixg event loop:
  abort when `out > limit * ef * margin`, `ef` = expected emitted
  fraction from a gradient-energy rate curve (64 row blocks, computed
  once per encode), margin `1 + 0.6*(1-f) + 0.02`, first checkpoint
  f=1/16. Exact abort unchanged. Aborted trial is discarded;
  incumbent already found is kept — never worse than incumbent.
- **Bitmix band scout**: 8 horizontal bands (h/16 rows total),
  every cfg scout-encoded with no limit (true sample sizes; limited
  scout degenerates to all-tie scores — measured), ranked, top-K=5
  full-encoded in scout order, continuing past K until K completions
  (misrank protection), budget checked between trials and in scout.
- **Pruning**: G full sweep skipped when fast scout doesn't beat hint
  by >3%; G refine top-2/8-iter/mt+tilepred only; photo xf prep ≤2,
  prep passes ≤2, no feat2=0/kodak2 extra prep; mixg passes ≤2;
  `HP_SEARCH_PRUNE=1` defaulted on under timeoutfix.
- Never-worse argument: every gate/abort/skip only declines to run or
  discards a trial; selection is still min over completed candidates
  including the plain tournament incumbent. Losses vs merge15 are
  missed wins, never corruption or worse-than-incumbent output.
  Decode path untouched (bench decodes under hostile env:
  `HP_TIMEOUTFIX=1 HP_BUDGET_CPU=0.001 HP_MERGE15=0`).

## 4. Measured (dev split)

Dev bench finished 2027-01-02 (merge16 integration round):
18 dev items (photo/alpha x4, gradient/flat/screenshot/texture/
palette x2) x archive/fast, final binary (`bench-v6.jsonl`,
36/36 hash PASS, hostile decode) vs merge15 rows from
`bench-dev18.jsonl` (same items; merge15 binary unchanged).

| tier | timeoutfix size | merge15 size | delta | W/T/L | enc_cpu tf vs m15 | dec_cpu |
|---|---:|---:|---:|---|---:|---:|
| archive 18 | 810,719 | 825,077 | -14,358 (-1.74%) | 2/9/7 | 183.4 vs 428.9 (-57%) | 13.16 vs 11.08 |
| fast 18 | 840,743 | 838,235 | +2,508 (+0.30%) | 0/13/5 | 47.6 vs 62.9 (-24%) | 3.62 vs 3.85 |

Archive wins are gradient-dev-000 33,999 -> 18,781 (hdr9 -> hdr36)
and gradient-dev-001 93,477 -> 89,758: pruning/esc-fix changed the
incumbent limit so bitmix trials complete instead of aborting
against a worse-but-blocking incumbent. Archive losses: alpha-dev-001
+2,363 (79,848 hdr0 -> 82,211, cpu 33.5 -> 14.4), photo-dev-001
+1,717 (bitmix budget-skipped, cpu 31.4 -> 13.2), texture-000 +486,
flat/palette +2..+5 (scout top-K misses hdr36 micro-wins). Fast
losses are photo x4 (+8..+439, pattern-ctx budget-skipped) and
gradient-dev-001 +1,739. Geomean vs merge15: archive 0.972,
fast 1.002. Budget caps held per item (archive deadline 13.18
CPU-s, overshoot <=1 trial; max archive enc 15.7 in v5 run).
Verdict unchanged: esc fix always-on; HP_TIMEOUTFIX opt-in
CPU/size tradeoff, integrated in work-merge16.


Key single-item checks (candidate -O2 vs merge15 -O3, CPU-s):
- photo-dev-000 archive: 53,532 = ref size, 13.5 vs 43.0–46.3 CPU-s.
- alpha-dev-000 archive: 31,042 = ref size (proj A=0.9 check),
  15.3 vs 27.7 CPU-s.
- gradient-dev-000 archive: 18,781, 7.7–10.3 CPU-s (ref pending in bench).
- gradient-test-024 fast: 38,127, exact both decoders (above).

## 5. Files / reproduce

- `patch_timeoutfix.py` — all changes vs pristine merge15 copies
  (`*.merge15.*`), asserted anchors.
- `regen.sh` — restore pristine, patch, build `hp6timeoutfix`
  (`OPT=-O2` iteration, default `-O3`).
- `bench.py` — resumable dev bench, per-child CPU via wait4, hostile
  decode env. Variants merge15/timeoutfix/plainfix × archive/fast.
- `prof_one.py`, `prof-*.log`, `bench-*.jsonl`, `dbg/` trace build.

Caveats: candidate only; dev-tuned; wall times on this VM are
contention-dominated, CPU-s reported; candidate measured -O2 vs
merge15 -O3 (conservative) unless noted.
