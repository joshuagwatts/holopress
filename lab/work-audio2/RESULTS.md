# HoloPress audio front, round 2 — RESULTS (2026-12-30)

Scope: only `work-audio2/` written. Prior context: `../work-audio/RESULTS.md`.
Lossless = decoded PCM SHA-256 identical to reference PCM, else FAIL.
**Every row below passed** (167 bench rows + 48 tournament rows + 4 extra-config
rows, all hash-verified; per-row hashes in results-bench.json /
results-tournament.json / results-extra-configs.json, combined
results-summary.json). Exact bytes only; percentages are vs ffmpeg FLAC
`-compression_level 12` on the same PCM unless stated.

## Bottom line (no overclaim)
1. **Still no true stereo music master and no 24-bit music master on this VM.**
   Searched all of `~/workspace` (159 audio files: wav/flac/aif/mp3/m4a/ogg/
   opus/wv/ape). The only long true-stereo real file is footage-aac
   (AAC-decoded quiet ambient, L/R corr 0.31). The only real 24-bit file is a
   2.45 s JUCE reverb impulse response. Everything else real is dual-mono,
   mono, lossy-decoded, or <=1 s. **A headline audio bar is NOT publishable
   yet** (exact publishable wording + numbers at the end).
2. **Biggest measured improvement: Hann-windowed LPC init** (`HP_WIN=1`).
   The old rectangular-autocorr LPC was the sweep/pad failure: syn-sweep
   312,178 -> **185,745 B (-40.5%)**, now **-35.8% vs FLAC-12** (was +8.0%
   lose); pad 161,797 -> 98,357 B (-39.2%); syn-stereo-mix -1.75%;
   syn-stereo-wide -0.62%; sketch -0.16%. It *hurts* footage-aac (+0.71%)
   and dirty-mp3 (+0.45%), so it must be tournament-selected per file
   (never-worse), not forced. Per-frame windowed candidates (`HP_WINCAND`)
   were *worse* than whole-file windowed on sweep (193,215 vs 185,745) —
   greedy per-frame trial picks poison later context state.
3. **New honest loss found: dirty-mp3** (MP3 192 kb/s decoded, also dual-mono,
   same 63.75 s as sketch.wav). hpa2 default 3,113,839 B = **+3.1% vs
   FLAC-12** (3,019,190); best config tried 3,105,211 (+2.9%). fm4-5
   2,789,417 (-7.6%). So on the two longest real-ish files hpa is -0.4%
   (footage) and +3.1% (dirty) vs FLAC-12 — the sketch -9.1% does not
   generalize even to its own MP3 twin.
4. **24-bit support added and verified** (hpa2, format HPA2): reverb-ir24
   365,560 B (-1.1% vs FLAC-12 369,715; TTA best at 362,763, -1.9%);
   syn-mix24 1,480,046 (-6.7% vs FLAC-12). fm4 has no 24-bit audio mode;
   fm4 bytes-mode on 24-bit PCM loses badly (+9.9% / +47.5% vs FLAC-12) and
   is not an audio-model comparison.
5. fm4 audio (best of levels 3/5) still beats hpa2 on **every** 16-bit file.
   Gap hpa2-best-config -> fm4-best: footage +6.4%, sketch +2.4%,
   dirty +11.3%, syn-stereo-wide +1.2%, syn-stereo-mix +17.0%, pad +10.9%
   (was +84.8% before windowed LPC), sweep +89.6%.

## Corpus (provenance; corpus.json has hashes/stats per file)
- prior (10, copied PCM from work-audio): footage-aac (AAC-LC decoded,
  exact-vs-decoded only), sketch (**dual-mono** WAV, ingredient provenance
  unknown), pad (mono synth), elephant/cantina (quantized synth test tones,
  not representative), meditation-aac (AAC decoded mono), syn-chord/sweep/
  noise/silence (generated).
- real-lossy-decoded (new): dirty-mp3 (`mashup-sketch/dirty-language-sketch.mp3`,
  MP3 192 kb/s stereo decoded; measured **dual-mono**, L/R corr 1.000),
  hum-aac (`reels/hum.m4a`, AAC ~69 kb/s mono decoded).
- real-24bit (new): reverb-ir24 (JUCE example asset `reverb_ir.wav`, 24-bit
  stereo 44.1 kHz, 2.45 s, L/R corr 0.569, low-byte nonzero 98.9% — a real
  recording but an impulse-response tail, not music).
- real-short (new): juce-cello/guitar/cassette (JUCE example assets, mono,
  0.43–1.04 s). FLAC-12 is an outlier-bad there (-28% to -73% for every
  other codec); treat as short-file curiosity, not a music result.
- synthetic (new, labeled, seed 11, make_corpus.py): syn-stereo-mix (20 s
  DAW-like loop: detuned pad+bass+kick/hat+arp+stereo feedback delay,
  L/R corr 0.640), syn-stereo-wide (10 s, different voicing per ear +
  independent pinkish noise, corr -0.027), syn-mix24 (24-bit render of mix
  + ~2^-18 FS noise floor). Synthetic stereo tests the decorrelation path;
  it is **not** evidence about real masters.

## Bench (bytes; % vs FLAC-12). WavPack = ffmpeg encoder, NOT reference -hx
Reference `wavpack`/`flac` binaries are not installed and apt is unusable on
this VM; ffmpeg WavPack has no -hx and a weak predictor (sketch +95% vs
FLAC) — do not quote it as "WavPack". TAK/Monkey's/OptimFROG not run
(closed-source / clone-and-build needs Joshua's go). fm4 column = min(fm4-3,
fm4-5) audio mode, 16-bit only.

| file | tier | format | PCM B | FLAC-12 B | wavpack-ffmpeg | ALAC | TTA | hpa2 default | fm4 best |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| footage-aac | prior | 48k/2ch/16b 18.048s | 3,465,216 | 1,205,250 | 1,467,521 (+21.8%) | 1,300,293 (+7.9%) | 1,288,000 (+6.9%) | 1,200,842 (-0.4%) | 1,126,760 (-6.5%) |
| sketch | prior | 44.1k/2ch/16b 63.75s | 11,245,500 | 3,253,356 | 6,354,915 (+95.3%) | 3,212,998 (-1.2%) | 3,553,985 (+9.2%) | 2,957,584 (-9.1%) | 2,883,865 (-11.4%) |
| pad | prior | 44.1k/1ch/16b 16.0s | 1,411,200 | 199,305 | 465,555 (+133.6%) | 258,531 (+29.7%) | 198,720 (-0.3%) | 161,797 (-18.8%) | 87,569 (-56.1%) |
| elephant | prior | 22.05k/1ch/16b 60.0s | 2,646,000 | 424,098 | 898,251 (+111.8%) | 1,010,198 (+138.2%) | 765,530 (+80.5%) | 281,249 (-33.7%) | 92,910 (-78.1%) |
| cantina | prior | 22.05k/1ch/16b 45.0s | 1,984,500 | 316,272 | 731,177 (+131.2%) | 816,084 (+158.0%) | 610,771 (+93.1%) | 189,174 (-40.2%) | 27,922 (-91.2%) |
| meditation-aac | prior | 44.1k/1ch/16b 8.0s | 705,600 | 109,660 | 165,833 (+51.2%) | 120,567 (+9.9%) | 91,357 (-16.7%) | 78,094 (-28.8%) | 69,658 (-36.5%) |
| syn-chord | prior | 44.1k/2ch/16b 10.0s | 1,764,000 | 450,083 | 570,267 (+26.7%) | 589,636 (+31.0%) | 512,497 (+13.9%) | 361,847 (-19.6%) | 234,632 (-47.9%) |
| syn-sweep | prior | 44.1k/2ch/16b 10.0s | 1,764,000 | 289,093 | 864,465 (+199.0%) | 731,451 (+153.0%) | 600,027 (+107.6%) | 312,178 (+8.0%) | 97,992 (-66.1%) |
| syn-noise | prior | 44.1k/2ch/16b 5.0s | 882,000 | 909,624 | 888,187 (-2.4%) | 883,171 (-2.9%) | 904,487 (-0.6%) | 882,163 (-3.0%) | 880,448 (-3.2%) |
| syn-silence | prior | 44.1k/2ch/16b 5.0s | 882,000 | 9,046 | 3,333 (-63.2%) | 2,683 (-70.3%) | 55,904 (+518.0%) | 734 (-91.9%) | 351 (-96.1%) |
| dirty-mp3 | real-lossy-decoded | 44.1k/2ch/16b 63.75s | 11,245,500 | 3,019,190 | 6,636,349 (+119.8%) | 3,215,809 (+6.5%) | 3,471,560 (+15.0%) | 3,113,839 (+3.1%) | 2,789,417 (-7.6%) |
| reverb-ir24 | real-24bit | 44.1k/2ch/24b 2.45s | 648,360 | 369,715 | 370,039 (+0.1%) | 367,258 (-0.7%) | 362,763 (-1.9%) | 365,560 (-1.1%) | — |
| juce-cello | real-short | 22.05k/1ch/16b 1.036s | 45,692 | 25,476 | 18,277 (-28.3%) | 18,306 (-28.1%) | 17,036 (-33.1%) | 17,345 (-31.9%) | 16,664 (-34.6%) |
| juce-guitar | real-short | 44.1k/1ch/16b 1.023s | 90,202 | 18,054 | 9,825 (-45.6%) | 8,846 (-51.0%) | 9,282 (-48.6%) | 6,734 (-62.7%) | 6,122 (-66.1%) |
| juce-cassette | real-short | 44.1k/1ch/16b 0.429s | 37,798 | 13,092 | 4,563 (-65.1%) | 4,521 (-65.5%) | 4,446 (-66.0%) | 3,518 (-73.1%) | 3,162 (-75.8%) |
| hum-aac | real-lossy-decoded | 44.1k/1ch/16b 8.0s | 705,600 | 109,224 | 165,915 (+51.9%) | 119,817 (+9.7%) | 90,463 (-17.2%) | 76,700 (-29.8%) | 68,558 (-37.2%) |
| syn-stereo-mix | synthetic | 44.1k/2ch/16b 20.0s | 3,528,000 | 1,432,998 | 1,622,641 (+13.2%) | 1,278,040 (-10.8%) | 1,445,571 (+0.9%) | 1,236,113 (-13.7%) | 1,038,114 (-27.6%) |
| syn-stereo-wide | synthetic | 44.1k/2ch/16b 10.0s | 1,764,000 | 1,019,620 | 1,089,119 (+6.8%) | 1,049,590 (+2.9%) | 1,026,126 (+0.6%) | 1,002,540 (-1.7%) | 982,648 (-3.6%) |
| syn-mix24 | synthetic | 44.1k/2ch/24b 10.0s | 2,646,000 | 1,586,155 | 1,726,315 (+8.8%) | 1,516,855 (-4.4%) | 1,613,173 (+1.7%) | 1,480,046 (-6.7%) | — |

Aggregates (byte totals, same files each codec):
- Real-ish long set (footage, sketch, dirty, pad, meditation, hum — includes
  dual-mono + lossy-decoded, so **not** a stereo-master claim): FLAC-12
  7,895,985; hpa2 7,588,856 (**-3.89%**); fm4-5 7,041,388 (-10.82%);
  ALAC +4.21%; TTA +10.11%.
- Only long true-stereo real file (footage-aac): hpa2 -0.37%, fm4-5 -6.51%.
- Synthetic stereo 16-bit (mix+wide): hpa2 -8.72%, fm4-5 -17.61%, ALAC -5.10%.
- 24-bit (reverb-ir24 + syn-mix24): hpa2 -5.64%, ALAC -3.67%, TTA +1.03%.

## Prototype changes (hpaudio2.c, from work-audio/hpaudio.c)
- 24-bit PCM in/out (HPA2 header carries bits; residual unary/context ranges
  extended — v1 silently capped residual bit-length at 18, fine for 16-bit
  corpus, would corrupt 24-bit). 16-bit sizes unchanged except +1 header byte
  (verified: pad 161,797 vs v1 161,796; sketch 2,957,584 vs 2,957,583).
- `HP_WIN=1`: Hann-windowed autocorrelation for LPC init coeffs.
- `HP_WINCAND=1`: windowed-LPC candidates added to per-frame trial set.
- `HP_EXTRA=1`: LPC48 static + LMS48 + res_k=8 candidates (measured: footage
  -0.19%, wide -0.06%, pad/mix ~0 — small, keep as tournament option only).
- Stereo modes: default trial is mid/side vs L/R; `HP_MODES=4` adds
  left/side + right/side (measured: sweep -2.5% vs default, footage +0.01%,
  mix -0.10%, wide/ir24/pad exactly default — mid/side already wins where
  decorrelation helps; modes4 costs ~2x encode). Mono+modes4 bug found by
  hash FAIL in tournament (1,546 B garbage) and fixed (modes capped for mono).
- Never-worse selection = whole-file config tournament, keep smallest file
  (header signals frame length; win/extra are encoder-only choices).

## Config tournament (bytes, all hash-PASS; best vs default)
Configs: default (flen8192), flen4096, flen16384, modes4, winlpc, extra48,
wincand, wincand16k (wincand+flen16384). Sketch/dirty excluded from full
tournament (dual-mono, encode cost); winlpc/wincand16k run separately:
sketch winlpc 2,952,966 (-0.16% vs default; -9.2% vs FLAC-12), wincand16k
2,974,978; dirty winlpc 3,127,785 (+0.45%), wincand16k 3,105,211 (-0.28%,
still +2.9% vs FLAC-12).

| file | default | flen4096 | flen16384 | modes4 | winlpc | extra48 | wincand | wincand16k | best |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| footage-aac | 1,200,842 | 1,211,319 | 1,198,077 | 1,200,971 | 1,209,310 | 1,198,548 | 1,200,750 | 1,198,077 | **flen16384 1,198,077 (-0.23%)** |
| pad | 161,797 | 162,467 | 156,500 | 161,797 | 98,357 | 161,797 | 98,437 | 97,129 | **wincand16k 97,129 (-39.97%)** |
| syn-sweep | 312,178 | 310,348 | 306,703 | 304,362 | 185,745 | 308,406 | 193,215 | 203,327 | **winlpc 185,745 (-40.50%)** |
| syn-stereo-mix | 1,236,113 | 1,227,611 | 1,235,022 | 1,234,925 | 1,214,485 | 1,235,941 | 1,214,629 | 1,235,022 | **winlpc 1,214,485 (-1.75%)** |
| syn-stereo-wide | 1,002,540 | 1,010,644 | 998,874 | 1,002,540 | 996,289 | 1,001,974 | 996,377 | 994,279 | **wincand16k 994,279 (-0.82%)** |
| reverb-ir24 | 365,560 | 366,550 | 365,122 | 365,560 | 365,368 | 365,531 | 365,467 | 365,100 | **wincand16k 365,100 (-0.13%)** |


Best-config hpa2 vs FLAC-12: footage -0.60% (1,198,077), pad -51.3%
(97,129), sweep -35.8% (185,745), syn-stereo-mix -15.3% (1,214,485),
syn-stereo-wide -2.5% (994,279), reverb-ir24 -1.25% (365,100),
sketch -9.2% (2,952,966), dirty-mp3 **+2.9% lose** (3,105,211).
Tournament cost: 8 whole-file encodes (archive tier only); a 3-config subset
{default, winlpc, wincand16k} captures the best or near-best on every file
above except footage (flen16384, -0.23% vs default).

## Speed (single sequential run, syn-stereo-mix 20.0 s stereo; shared-CPU VM,
indicative only — pool wall times in JSON are contended and not quoted)
- FLAC-12: enc 5.58 s (3.6x RT), dec 1.49 s (13.4x RT), 1,432,998 B.
- hpa2 default: enc 45.52 s (0.44x RT), dec 1.20 s (16.7x RT), 1,236,113 B.
- fm4-3: enc 16.09 s (1.24x RT), dec 8.19 s (2.4x RT), 1,073,104 B.
Encode is still the gap (trial-encode-everything); decode is fine.

## Publishable audio bar? NO headline bar. Exact wording that IS honest today
Do not publish "X% smaller than FLAC" or a gap-to-entropy bar: the corpus has
one long true-stereo real file (lossy-decoded) and zero stereo/24-bit music
masters, and hpa loses to FLAC-12 on dirty-mp3 (+2.9% best-config). The
following named-corpus statement is supported exactly as written:

> "Audio prototype (work in progress, hash-verified lossless): on our named
> test corpus it beats FLAC at maximum compression on 17 of 19 files
> (default config; 18 of 19 with per-file config selection, losing only on
> an MP3-decoded dual-mono sketch, +2.9%). On the only long true-stereo
> recording we have (AAC-decoded ambient, 18 s) it is 0.6% smaller than
> FLAC-12; a reference context-mixing codec (fm4) is 6.5% smaller there, so
> headroom remains. No claim yet on real stereo/24-bit masters — we don't
> have any in the corpus yet."

Conditions to upgrade to a real bar: (1) Joshua's WAV masters/stems, true
stereo + 24-bit, several tracks/genres; (2) reference WavPack -hx (and
TAK/Monkey's if binaries approved); (3) re-run this exact bench + tournament
on that corpus and publish per-file bytes with provenance labels.

## Next levers (ranked, measured gaps)
1. Repetition/match model (fm4 gap is largest exactly there: mix +17.0%,
   sweep +89.6%, pad +10.9% after windowed LPC).
2. Why dirty-mp3 loses: MP3-decoded dual-mono, FLAC Rice wins; needs
   residual-context depth (fm4 -7.6% proves headroom) — diagnose per-frame
   mode/predictor picks vs FLAC frame sizes before blind tuning.
3. Make winlpc the default candidate dimension but select whole-file
   (3-config tournament) — measured never-worse on all 8 files tried.
4. Encode speed: candidate pruning / threads per GOP (0.44x RT now).
5. Real corpus acquisition (above) — blocks every public number.
