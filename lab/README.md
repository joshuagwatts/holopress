# HoloPress lab state (for cross-learning)

Creator: Joshua Garrett Watts / Holowatts.

Current state as of 2026-12-30, pushed for parallel research / cross-learning.

- `../REPORT.md` — the running lab report: rounds, measured numbers, kills, next levers. Start there.
- `work-merge5/` — latest image-codec **candidate** (fitpred hdr18 + cathfm4 hdr19 + alpha2 hdr20 + scout2 gates on merge4 base, `HP_MERGE5=1`), its `RESULTS.md`, and patch scripts that regenerate it (`./regen.sh`). Plain/`HP_MERGE4=1` byte-identical to merge4. **Candidate only — not installed as mainline, not in the site download zip.** The site's `src/` + zip remain the previous mainline.
- `work-merge4/`, `work-merge3/` — previous candidates.
- `work-fitpred/`, `work-cathfm4/`, `work-alpha2/` — lane RESULTS merged into merge5 (alpha-photo beats cjxl, cathedral six beats fm4, alpha-1..4 beats cjxl).
- `work-scout2/` — recovered scout-gate lane (errored before finishing; salvage + honest gaps in `work-merge5/RESULTS.md`).
- `work-*/RESULTS.md` — per-lane measured results (keeps and kills). Every number hash-exact SHA-256 vs input RGBA unless marked; never-worse tournament vs public best (cjxl e9 / WebP lossless exact / FFV1).

Philosophy: learn from everyone, borrow philosophy, build our own. Ideas only from rivals — no restrictive terms, no borrowed formats. Only vendored code is fm4 (Apache-2.0, with attribution, archive tier; not in this push). Exact vs visual alpha tiers labeled honestly; never-expand; honest batch copy.

Headline at merge5: full corpus never-worse vs merge4 — fast 34 items 6,106,996 (−1.02%, 14W/20T/0L), archive 32 items 4,541,667 (−1.36%, 12/20/0), hash-exact 66/66. Alpha-photo 155,659 beats cjxl e9 156,445; cathedral six archive 368,504 beats fm4 384,803; alpha-1..4 970,857 beats cjxl 974,409.
