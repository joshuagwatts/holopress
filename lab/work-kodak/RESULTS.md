# HoloPress lane C — Kodak held-out broadening + honest gap map (work-kodak, 2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Base = merge5 candidate
(`../work-merge5/hp6merge5`, `HP_MERGE5=1 HP_TIER=fast|archive`). No
install, no site change, no Grok code run. Every size below is a real
run, SHA-256 exact RGBA8 round-trip (incl. hidden RGB under alpha=0)
or it is not counted. **131/131 fresh rows PASS** (97 Kodak + 34
existing-corpus fm4).

## License check (done first)

Kodak Lossless True Color Image Suite (PhotoCD PCD0992, 24 images,
768×512 RGB), downloaded from http://r0k.us/graphics/kodak/ (`kodak/`
+ `kodak-sha256.txt` here). Terms as stated by the host (Rich Franzen):
*"It is my understanding they have been released by the Eastman Kodak
Company for unrestricted usage. Many sites use them as a standard
test suite for compression testing, etc."* Corroborated as
"unrestricted usage" / "public domain" by secondary sources (OptiPNG
corpora page, KTX-Software `LICENSES/LicenseRef-Kodak.txt`, JEI 2008),
but **no primary Kodak license document was found** — the grant is
the host's stated understanding, not a formal license text. Verdict:
fine for local benchmarking (the standard research use); do **not**
redistribute the images in a shipped zip/site without a legal check.
Numbers/aggregates are publishable. Held-out status: Kodak appears
nowhere in the tuning corpus (only a research-doc mention), so this
is a genuine unseen-content test.

## Method

- Kodak 24: fresh merge5-fast, cjxl e9 (`-d 0 -e 9`, tools/cjxl),
  WebP lossless (PIL, method 6, `exact=True`), fm4 L4 image mode
  (RGB24, `-t 1`). merge5-archive on kodim01 only (see caveat).
- Existing corpus (34 fast / 32 archive items, classes below):
  merge5 + cjxl + WebP sizes reused from `../work-merge5/results.jsonl`
  and `../work-merge3/rivals.jsonl` (deterministic, hash-verified
  there); **fm4 L4 fresh on all 34** — image mode (RGB24) where alpha
  is constant 255, bytes mode (RGBA8) where alpha varies, since fm4
  has no alpha model (labeled fm4-bytes; that handicaps fm4 on alpha
  classes, noted where it matters).
- Reproducibility cross-check: fresh fm4 reproduces prior fm4 bench
  exactly — cathedral6 384,803, alpha-1 bytes 261,607, photo-ish
  118,266, gradient 460.
- Wall times are contended (parallel lanes, load up to 8) — sizes are
  the result; times only as orders of magnitude.

## Kodak held-out (24 × 768×512, totals; bpp over 9,437,184 px)

| codec | total bytes | bpp | vs merge5-fast |
|---|---:|---:|---:|
| **cjxl e9** | **10,013,159** | 8.488 | −2.81% |
| merge5-fast | 10,302,976 | 8.734 | — |
| fm4 L4 image | 10,556,213 | 8.949 | +2.46% |
| WebP lossless | 11,338,752 | 9.612 | +10.05% |

- **merge5-fast is +2.89% behind cjxl e9 on unseen natural photos**
  (median per-image gap +3.28%, range −1.34%…+5.54%, wins 2/24;
  4 images >5%: kodim17/20/23/24). It beats fm4 by 2.40% and WebP
  by 9.13% — cjxl is the only rival ahead, and only here + grain.
- Winning modes (hdr[3]): cath 19 ×11, photo 17 ×9, cascade-family
  11 ×2, base 0 ×2. The photo/cath tournament generalizes; it just
  doesn't fully close cjxl's modular-mode edge on film-scan photos.
- Archive spot check kodim01: 470,123 (fast 475,389, −1.11%) still
  +3.35% vs cjxl 454,892, at 381s contended wall encode. Archive
  does not close the Kodak gap on this sample and is ~9× fast's
  encode wall — full-24 archive was not run (infeasible this lane;
  ~2.5h extrapolated). Fast is the honest Kodak number.

Per-item table: `analyze.txt` (regenerate: `python3 analyze.py`).

## Gap map by class (merge5 vs best passing rival per item)

Gap = merge5 total / sum of best-rival-per-item − 1. Negative = we lead.

| class | n | fast gap | archive gap | bar | read |
|---|---:|---:|---:|---|---|
| kodak-photo (held-out) | 24 | **+2.89%** | +3.35% (n=1) | cjxl | only photo class behind |
| cathedral/shader | 6 | −3.99% | −4.24% | fm4 | lead; helix hole below |
| alpha-vj (real) | 4 | −0.36% | −0.36% | cjxl | parity-plus |
| alpha-synth | 4 | −0.37% | −1.98% | fm4/cjxl | lead |
| grain-crop512 | 2 | −0.28% | −0.46% | cjxl | parity-plus |
| flat/logo | 13/12 | **+1.65%** | **+2.49%** | fm4/cjxl | behind — 2 items drive it |
| screenshot | 1 | **+17.18%** | **+15.81%** | fm4 | **worst class** |
| photo-phone (real) | 1 | +0.52% | — | fm4 | tie (beats cjxl −4.89%) |
| synth-controls | 3 | −0.05% | −0.21% | fm4/WebP | tie (gradient hole, 51 B) |

**Answer to "where does a 5–10% gap remain": no class aggregate is
5–10% behind.** The remaining gaps are (a) ~3% on natural photos vs
cjxl (Kodak; phone/grain are at parity, so it's film-scan texture
specifically), (b) flat/logo +1.7–2.5% aggregate hiding two
double-digit item holes, and (c) screenshot +16–17% vs fm4.

## Item-level holes >2% (merge5-fast vs best rival)

| item | class | merge5-fast | best rival | gap | archive gap |
|---|---|---:|---:|---:|---:|
| screenshot-1 | screenshot | 284,395 | fm4 242,698 | +17.18% | +15.81% |
| cathedral-nave-helix | cathedral | 64,355 | fm4 55,135 | +16.72% | +15.30% |
| flat-art-1 | flat/logo | 363,130 | fm4 310,913 | +16.79% | +15.63% |
| flat-ui-12 | flat/logo | 112,524 | fm4 100,848 | +11.58% | +5.60% |
| gradient | synth | 511 | fm4 460 | +11.09% | +11.09% |
| alpha-logo | alpha-synth | 538,361 | fm4-bytes 513,182 | +4.91% | +2.57% |
| cathedral-nave-crypt | cathedral | 60,516 | fm4 59,226 | +2.18% | +2.18% |
| kodim17/20/23/24 | kodak | — | cjxl | +5.0…+5.5% | unmeasured |

Pattern: **every double-digit hole is vs fm4**, on content with
long-range exact structure fm4's bit-level context mixing exploits
(screenshot text/UI, flat art, helix symmetry) — not vs cjxl/WebP,
whom merge5 beats on all those items (e.g. screenshot −2.86% vs
cjxl; flat-art-1 is the one exception, +3.91% fast / +2.88%
archive vs cjxl too). The fm4-archive-tier adoption already in the
tree (work-adopt) covers exactly this class if shipped; as a pure
merge5 codec, a context-mixing / longer-match mode is the lever,
not more photo tuning. Conversely the Kodak/cjxl gap is a
predictor/context-model gap on noisy natural texture — different
lever (MA-tree-style property contexts / weighted predictor).

## Caveats

- fm4 at L4 (prior bar); L5 is ~1% smaller per fm4's own bench
  (unmeasured here) — holes above would widen ~1pt at L5.
- fm4-bytes on varying-alpha items has no alpha model; its
  alpha-logo win despite that is real, its alpha-vj loss (−18.29%
  vs merge5) is partly the handicap. Split-routing hybrids
  (work-img2) are HoloPress+fm4, not counted as rival here.
- WebP via PIL `exact=True` passes hidden-RGB hash (ffmpeg path
  famously doesn't); WebP is never the bar in any class.
- Kodak archive n=1; existing archive excludes photo-phone-1 and
  flat-logo-alpha-1 (merge5 archive set definition).
- Encode cost honesty: Kodak merge5-fast wall sum 1,643s contended
  vs cjxl 636s / fm4 576s / WebP 111s (3 jobs, shared VM — ratios
  indicative only). Decode sums: WebP 3.9s, cjxl 34.3s, merge5
  59.8s, fm4 582.8s. Merge5 decode is ~1.7× cjxl, ~10× faster
  than fm4.

## Reproduce

```sh
cd ~/workspace/holopress/work-kodak
python3 bench.py kodak 3          # skip-done resume built in
python3 bench.py existing-fm4 3
python3 analyze.py
```
Data: `results-kodak.jsonl` (97), `results-existing-fm4.jsonl` (34),
`analyze.txt`, `kodak-sha256.txt`, `bench.py`, `analyze.py`.
