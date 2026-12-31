# HoloPress lab state (for cross-learning)

Creator: Joshua Garrett Watts / Holowatts.

Current state as of 2026-12-30, pushed for parallel research / cross-learning.

- `../REPORT.md` — the running lab report: rounds, measured numbers, kills, next levers. Start there.
- `work-merge3/` — latest image-codec **candidate** (combine + cascade + flat2 merged, `HP_MERGE3=1`), its `RESULTS.md`, and the patch script that regenerates it. **Candidate only — not installed as mainline, not in the site download zip.** The site's `src/` + zip remain the previous mainline.
- `work-*/RESULTS.md` — per-lane measured results (keeps and kills). Every number hash-exact SHA-256 vs input RGBA unless marked; never-worse tournament vs public best (cjxl e9 / WebP lossless exact / FFV1).

Philosophy: learn from everyone, borrow philosophy, build our own. Ideas only from rivals — no restrictive terms, no borrowed formats. Only vendored code is fm4 (Apache-2.0, with attribution, archive tier; not in this push). Exact vs visual alpha tiers labeled honestly; never-expand; honest batch copy.

Headline at merge3: best-of-tiers −2.35% vs public-best-per-item across the 34-item corpus (win 22 / lose 12). Remaining losses: footage crops, alpha-photo, alpha frames, photo-ish. Site bars honest: images 98.0% aggregate, close, not already best.
