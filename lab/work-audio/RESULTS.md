# HoloPress audio front — RESULTS (2026-12-30)

Joshua: "Learn from everyone even any new vibe coded flac updates people have
developed. I want lossless audio visuals for the world."
Research: RESEARCH.md. Data: results-bench.json, corpus.json, bench3.log,
analyze.log. Prototype: hpaudio.c (v1 snapshot hpaudio-v1.c). Nothing outside
work-audio/ was edited.

## Headline (measured, hash-verified)
A same-day prototype (**hpa**: LPC-init adaptive LMS + residual-feedback taps +
cross-channel taps + pitch/loop-lag taps, trial-selected per 8192-sample frame,
adaptive binary arithmetic with activity/prev-residual context mixing, GOP=8
frames seek points, never-expand stored frames) **beats ffmpeg FLAC
-compression_level 12 on 8 of 10 corpus files**, loses on syn-sweep (+8.0%),
ties-ish on footage AAC (-0.4%). It does **not** beat fm4's audio mode anywhere
fm4 was run: fm4 is the empirical entropy proxy and the bar to chase.
All rows below: decoded s16le PCM SHA-256 == reference PCM (PASS), except
fm4-3 elephant/cantina (size only, decode not re-verified).

| file | PCM B | FLAC-12 B (bps/ch) | ALAC vs FLAC | TTA vs FLAC | **hpa vs FLAC** | fm4-5 vs FLAC |
|---|---:|---:|---:|---:|---:|---:|
| footage-aac 48k st 18.0s | 3,465,216 | 1,205,250 (5.57) | +7.9% | +6.9% | **-0.4%** 1,200,841 | -6.5% 1,126,760 |
| sketch 44.1k st 63.8s | 11,245,500 | 3,253,356 (4.63) | -1.2% | +9.2% | **-9.1%** 2,957,583 | -10.9% (fm4-3 -11.4%) |
| pad 44.1k mono 16s | 1,411,200 | 199,305 (2.26) | +29.7% | -0.3% | **-18.8%** 161,796 | -56.1% 87,569 |
| elephant 22.05k mono 60s | 2,646,000 | 424,098 (2.56) | +138% | +80% | **-33.7%** 281,248 | -78.1% 92,910 |
| cantina 22.05k mono 45s | 1,984,500 | 316,272 (2.55) | +158% | +93% | **-40.2%** 189,173 | -91.2% 27,922 |
| meditation-aac 44.1k mono 8s | 705,600 | 109,660 (2.49) | +9.9% | -16.7% | **-28.8%** 78,093 | not run |
| syn-chord 44.1k st 10s | 1,764,000 | 450,083 (4.08) | +31.0% | +13.9% | **-19.6%** 361,846 | not run |
| syn-sweep 44.1k st 10s | 1,764,000 | 289,093 (2.62) | +153% | +107% | **+8.0% LOSE** 312,177 | not run |
| syn-noise 44.1k st 5s | 882,000 | 909,624 (16.50, expands) | -2.9% | -0.6% | **-3.0%** 882,162 stored | not run |
| syn-silence 44.1k st 5s | 882,000 | 9,046 (0.16) | -70% | +518% | **-91.9%** 733 | not run |

Full table incl. FLAC cl5/cl8, ffmpeg-WavPack, bps/ch, hashes: results-bench.json
(bench3.py). FLAC cl5->cl12 gains: footage -4.7%, sketch -1.0%, elephant -20.3%,
cantina -19.4% (ffmpeg encoder search quirks: pad cl8 > cl5 by 6 B).

## Corpus honesty (read before quoting)
- **footage-aac**: audio from holopress/footage-test/src.mp4, AAC-LC 256 kb/s
  stereo 48 kHz, decoded to s16le. Exactness is vs the *decoded PCM only*;
  the AAC source is lossy. Quiet ambient (RMS 173/32768), noise-like: hardest file.
- **sketch**: mashup-sketch/sketch.wav, his WAV, but **dual-mono** (L==R exactly,
  side channel identically zero) and ingredient provenance unknown. FLAC 4.63
  bps/ch = 9.26 bits/frame. Not a stereo master.
- **pad**: reels hooktest synth pad WAV mono. **meditation-aac**: AAC decoded mono.
- **elephant/cantina**: limbo-test WAVs, quantized synth test tones (439 / 2,163
  unique sample values, max 11,999, autocorr 0.999 at short lags). fm4's
  -78/-91% there is exact-repetition exploitation, NOT representative of music.
- **syn-***: deterministic generated (chord/sweep/noise/silence), seed 7.
- **No true lossless music master and no 24-bit material exists in the workspace**
  (searched wav/flac/mp3/ogg/m4a). A credible public bar needs Joshua's WAV
  masters/stems. 16-bit only tested.
- ffmpeg's WavPack encoder is unrepresentative (no -hx, weak; sketch 56.5% PCM,
  sweep 49.0%): do not quote as "WavPack". Reference wavpack/flac binaries not
  installed (apt unusable on this VM). TAK/Monkey's/OptimFROG/FLQ/Junco/hz/8Z
  not run: closed-source or clone-and-build (needs Joshua's go, QLIC precedent).

## Gap-to-entropy estimate
Order-N context estimates (analyze.py: per-4096-frame float LPC residuals,
plug-in conditional entropy; model-specific, NOT a floor — FLAC/hpa/fm4 all
beat some of these):
- footage mid/side LPC32: H0 5.45/6.28, H(e|prev-bucket,sign) 5.36/6.17,
  H(e|activity16) 5.22/6.02 bps. FLAC-12 achieved 5.57 avg, hpa 5.54, fm4-5 5.20.
- sketch mid LPC32: H0 10.53, H(e|prev) 9.19 bits/frame. FLAC 9.26, hpa 8.42, fm4-3 8.20.
- pad LPC32: H0 5.23, H(e|prev) 2.71. FLAC 2.26, hpa 1.83, fm4-5 0.99.
- elephant/cantina LPC32 H(e|prev) 2.05/2.26; FLAC 2.56/2.55, hpa 1.70/1.53, fm4-5 0.56/0.23.
Empirical gap FLAC-12 -> best-known (fm4): **6.5% footage, 11.4% sketch** on
real-ish material; 56-91% on repetitive synth. FLAC's architecture (Rice,
LPC<=32, no adaptation, no long memory) leaves that on the table; every
2025-26 indie codec that claims a win (FLQ, Junco, hz, 8Z) attacks exactly
adaptation + repetition + arithmetic contexts (RESEARCH.md).

## Prototype detail + speed (user time, wall was contended by parallel agents)
hpaudio.c, single file, deterministic integer arithmetic (decoder bit-exact).
Candidates per frame/channel, trial-encoded with exact context simulation:
fixed 1-3; LPC 8/16/32 static; LMS 16/32 (mu 16/256, 48/256, LPC-init);
LMS32 mu 64/256; LMS+residual-taps(4); cross-channel taps (ch1); pitch-LTP
(autocorr lag 20-2048); exact-loop-lag LTP (64-sample block match in GOP
history); carry-weights from previous frame. Stereo LR vs mid/side trial.
Residual coder: magnitude-bit unary + sign + low bits, contexts mixed from
activity bucket / prev-residual bucket / prev2 bucket.
- Encode: sketch 44.7s user / 63.8s audio = 1.4x realtime (FLAC-12: 1.3s, 48x).
  Footage 13.6s/18.0s. Pad 2.1s/16s. Trial-encode-everything is the cost;
  pruning + SIMD + threads are the product work, same shape as hp image tiers.
- Decode: sketch 0.86s user (74x RT), footage 0.50s (36x), pad 0.09s. Edit-tier
  decode is already fine; encode is the gap.
- Variants measured: frame 4096 pad 160,243 (-1.0% vs default) but footage
  1,205,107 (worse); adapt-shift 4 pad 160,877 / footage worse; adapt 6 footage
  1,198,104 (-0.2%) / pad untested; stereo modes=4 no gain at 2x cost.
  => max-ratio tier = trial a few whole-file configs, pick smallest (header
  already signals frame/adapt). Not yet wired as one command.
- Known losses: syn-sweep +8.0% (chirp: FLAC's windowed LPC search wins;
  our rectangular-autocorr LPC + LMS lag). Footage only -0.4%: noise-like
  AAC ambient needs RLS/context-mixing depth (fm4 -6.5% proves headroom).

## Third site bar (AUDIO gap-to-entropy): YES, with a defined denominator
Justified: measured FLAC->best-known gap is 6.5-11.4% on the real-ish files we
have, and hpa already closes most of it on sketch (-9.1% of -11.4%) while
footage shows the remaining frontier (-0.4% of -6.5%). But label it
**gap-to-best-known (fm4 audio mode), named corpus**, not abstract entropy:
plug-in conditional-entropy estimates were beaten by real codecs, so an
"entropy" denominator would be fake precision. Conditions before publishing:
(1) add Joshua's real WAV masters/stems incl. true stereo + 24-bit;
(2) bench reference WavPack -hx (and TAK/Monkey if binaries approved);
(3) state AAC-decoded and dual-mono caveats next to the numbers, exact-vs-decoded
labeling like exact-vs-visual. Audio+visuals in one container (shared GOP/clock,
OLAC-style frame alignment) is the differentiator no FLAC successor offers.

## Next levers (ranked by expected gain on real material)
1. Match/repetition model proper (Junco/fm4 lesson): segment copy with residual
   coding, whole-file history tier. Biggest on loop/DAW content = Joshua's world.
2. RLS adaptation (MPEG-4 ALS) + windowed LPC search: sweep/footage gaps.
3. Context-mixing depth (fm4-style APM/SSE, more residual contexts) for footage.
4. Encode speed: candidate pruning by cheap pre-score, threads per GOP, SIMD LMS.
5. 24-bit/float, multichannel/stems (FLQ lesson), hybrid lossy+correction tier
   (WavPack lesson) for streaming previews with exact archive.
