# HoloPress merge15 wiring (candidate only)

Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code. Candidate only: REPORT.md,
mainline, site untouched, no install/push (coordinator merges).
Base = merge14 (`work-merge14/`, `HP_MERGE14=1` implies
flatclose implies merge13, hdr36, archive 4,345,848, fastdec
round-2 exact trim engine) copied pristine to `work-merge15/`
(`holopress6.merge14.c` md5 d8b9a5ed…,
`bitmix.merge14.inc.c` 33c23d35…, `harness.merge14.c`
80c69540…; flatclose + merge13 pristine copies kept for refs).
`patch_merge15.py` = tempgen gated trials
(`work-tempgen/patch_tempgen.py`, trial set unchanged) adapted
to the merge14 engine + host wiring; `./regen.sh` (md5-stable
on rerun, `md5-1.txt` = `md5-2.txt` incl. binaries) →
`hp6merge15` + `bmh`, refs `hp6merge14-ref`/`bmhmerge14-ref`
+ `hp6flatclose-ref`/`bmhflatclose-ref` +
`hp6merge13-ref`/`bmh13-ref`. Patched md5: holopress6.c
8bd46b69…, bitmix.inc.c 5175609f…, harness.c 80c69540…
(unchanged).

`HP_MERGE15=1` (host, opt-in) implies `HP_TEMPGEN=1` +
`HP_MERGE14=1`; `HP_TEMPGEN=1` implies `HP_MERGE14=1` +
`HP_FLATCLOSE=1`, which implies `HP_MERGE13=1` → holes3 +
merge12 chain: archive = merge12 trials + holes3 hdr35 +
flatclose hdr36 trials + tempgen gated trials, fast =
bitmixlite hdr33. Explicit lane env wins at every step
(compat-verified: merge15=1 + tempgen=0 = merge14 ref;
merge15=0 + merge14 = merge14 ref; merge15=1 + tempgen=0 +
merge14=0 + flatclose=0 + merge13=1 = merge13 ref).
Tempgen trials (archive only, after flatclose trials, exact
abort vs min(best, host_limit), min-selection never-worse;
gate: completed bitmix best with best_hdr≠36): T8+cfg12=59,
T7+cfg12=27, T6+cfg12=59 (temperature + APM-both-off +
clamp×2, +OLS bit on T8/T6). No format change (hdr36 exactly
as flatclose/merge14; merge14 + flatclose decoders decode the
new files, merge13 decoder still clean-rejects hdr36,
compat-verified). Plain / merge13 / flatclose / merge14
encoded bytes unchanged (compat byte-identity vs refs).

## Headline: archive −1,303 vs merge14, fast identical

Full bench, SHA-256 hostile-env decode (`bench.py`, HOSTILE
incl. `HP_MERGE15=0` + `HP_TEMPGEN=0`), per-child rusage CPU.
VM heavily contended by parallel lanes + restarts mid-bench
(archive 30/32 rows pre-restart, flat-logo-alpha-4 +
flat-ui-12 resumed after; sizes/file_sha exact, CPU
cross-session indicative):

| tier | merge15 size | ref size | Δ | file_sha | enc_cpu | dec_cpu |
|---|---|---|---|---|---|---|
| archive 32 (`HP_MERGE15=1`) | **4,344,545** | merge14 4,345,848 | **−1,303 (−0.030%)** | identical 25/32 (7 wins differ) | **2,450.03** (merge14 2,406.21, +43.81, +1.82%; flatclose 2,713.86, −9.7%; merge13 2,422.88, +1.12%) | **67.33** (merge14 67.23, +0.16%; flatclose 84.47, −20.3%; merge13 83.29, −19.2%) |
| fast 34 (`HP_MERGE15=1`) | **5,967,301** | merge14 5,967,301 | 0 | identical 34/34 | 624.58 (merge14 626.08, −0.24%; merge13 622.60, +0.32%) | **38.63** (merge14 39.11, −1.21%; merge13 46.06, −16.1%) |

Hostile decode PASS 32/32 archive + 34/34 fast.
Never-worse per item: archive vs merge14/flatclose 7W/25T/0L,
vs merge13 (4,352,335) 18W/14T/0L, −7,790 (−0.179%). Fast vs
merge14/merge13 0W/34T/0L byte-identical. Archive total
matches the tempgen gated estimate exactly (4,344,545);
gated-8 sizes match `ref-tempgen-gated8.jsonl` item-for-item.
Holes unchanged: flat-art-1 310,625 hdr36 (−288 vs fm4
310,913), screenshot-1 240,403 hdr36, cathedral-nave-helix
54,978 hdr36; cathedral six 344,380 → **343,681** (−699).
Max RSS archive 836,704 KB, fast 1,307,500 KB.

Archive wins vs merge14 (all hdr36, exactly as tempgen
screened; curved ties 59,151 hdr35, gate ran, no win):

| item | merge14 | merge15 | Δ | enc_cpu merge14 → merge15 |
|---|---|---|---|---|
| flat-art-13 | 32,726 | 32,284 | −442 | 77.72 → 81.62 |
| cathedral-nave-mirror | 51,855 | 51,642 | −213 | 53.28 → 55.58 |
| cathedral-nave-coffer | 57,583 | 57,397 | −186 | 50.99 → 51.80 |
| cathedral-deco-mandala | 63,336 | 63,170 | −166 | 53.65 → 56.28 |
| flat-ui-12 | 74,976 | 74,834 | −142 | 356.91 → 360.66 |
| cathedral-nave-crypt | 57,477 | 57,343 | −134 | 49.78 → 53.47 |
| flat-logo-11 | 7,925 | 7,905 | −20 | 42.84 → 47.15 |

Gated-8 (7 wins + curved): size 405,029 → 403,726 (−1,303),
enc_cpu 735.28 → 760.37 (+25.09 on the gated items,
cross-session; +1.04% of merge14 archive enc_cpu — the rest
of the +43.81 archive-total delta is cross-session noise on
gate-skipped items, whose work is unchanged), dec_cpu
16.51 → 16.57 (flat). Fast tier unchanged by construction
(archive-only gate), byte-identical 34/34. Joshua's
5–10%-better-on-all-fronts bar still NOT achieved on size
(flat −0.09% vs fm4, as flatclose/merge14); this lane is
wiring of the tempgen candidate onto merge14 only.

## Compat / ASan

`compat_merge15.py` **155/155 PASS** (`compat.log`, checks
4-way parallel): host byte-identity vs merge14/flatclose/
merge13 refs on flat-shapes + helix for merge15/tempgen/
merge14/flatclose/merge13 archive+fast and plain archive
(plain helix size-eq + decode-exact 64,182 — nondeterministic
in the ref itself, flatclose-lane verified); off-switches
above; merge15 gated mirror 51,642 / logo-11 7,905 hdr36
hostile-exact + merge14-decoder exact + flatclose-decoder
exact; forced T8+c59/T7+c27/T6+c59 exact screen sizes
(mirror/deco/ui/art-13/logo-11) byte-identical vs merge14
harness + merge14-harness decode exact; hdr36 forced trials
exact sizes 310,625 / 240,403 / 54,978, byte-identical vs
flatclose harness, hostile-env SHA-exact, merge13 harness +
host clean-reject, trunc/bitflip no-crash, hdr35+fcbits /
hdr37 / hdr36-no-fcbits rejects; forced cfg sweep 13 cfgs ×
2 items + lite byte-identical vs flatclose harness + hostile
exact; synthetic 60 cases (white/white sentinel, alpha,
random, blocks, grad × 5 sizes × 2 cfgs) byte-identical +
exact. ASan+UBSan (`asan_merge15.py`, detect_leaks=0,
`asan.log`): 7 forced cfgs (hdr36 ×3, cfg11/12-all hdr35,
hs/pred hdr34, tempgen cfg12=59/27) encode + hostile decode
exact, 420 mutations, 0 sanitizer reports, bad_total 0.
Sequential ASan run was interrupted by VM restarts twice;
cases 1–4 printed PASS in `asan.log`, case 4 mutations +
case 5 encode/decode in `asan-partial-pre-restart.log`,
cases 5–7 completed via `asan_resume.py` (identical cfgs,
per-case seed, mutations; parallel) — `asan-case5/6/7.log`,
bad 0 each.

## Files / reproduce

- `patch_merge15.py`, `regen.sh`, `bench.py` (merge15/
  tempgen/merge14/flatclose/merge13/plain variants),
  `compare.py`, `compat_merge15.py`, `asan_merge15.py`,
  `asan_resume.py`.
- `./regen.sh` then
  `timeout 7200 python3 bench.py merge15-archive archive 4 archive.jsonl`,
  `timeout 7200 python3 bench.py merge15-fast all 4 fast.jsonl`,
  `python3 compare.py`, `python3 compat_merge15.py`,
  `gcc -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -o bmh-asan harness.c -lm && python3 asan_merge15.py`.
- Evidence: `archive.jsonl` (32), `fast.jsonl` (34),
  `ref-merge14-archive.jsonl`, `ref-merge14-fast.jsonl`,
  `ref-flatclose-archive.jsonl`, `ref-merge13-archive.jsonl`,
  `ref-merge13-fast.jsonl`, `ref-tempgen-gated8.jsonl`,
  `bench-archive.log`, `bench-fast.log`, `compare.log`,
  `compat.log`, `asan.log`, `asan-partial-pre-restart.log`,
  `asan-case5/6/7.log`, `regen1/2.log`, `md5-1/2.txt`,
  `merge14-RESULTS.md` + `tempgen-RESULTS.md` (base lane
  copies).

Verdict: **keep as candidate** — merge15 = merge14 engine +
tempgen gated trials: archive 4,344,545 (−1,303, −0.030%,
7W/25T/0L vs merge14, hostile SHA 32/32), fast 5,967,301
byte-identical 34/34, cathedral six 343,681, holes
unchanged, enc +1.82% / dec +0.16% archive cross-session
(gated-8 enc +25.09), compat 155/155, ASan/UBSan clean,
regen md5-stable, plain/merge14 byte-identical.
Install/site/push = coordinator/Joshua go.
