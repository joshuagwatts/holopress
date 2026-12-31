# HoloPress flat-logo swarm (2026-12-30)

Creator: Joshua Garrett Watts / Holowatts. Agent errored late (restart
drain); results below recovered from result-*.json + bench2.log on disk,
cjxl column completed by coordinator (tools/cjxl -d 0 -e 9, djxl decode,
SHA-256 exact RGBA PASS every row). Compare vs public best measured
(cjxl e9 exact / archive fm4 routing / QLIC), no market claims.

Flat mode (hp6flat.c + flat_mode.c.inc, variant tournament vs G):
13 real flat/logo/screenshot items (Drive corpus, aggregate only).

| item | hp6flat | cjxl e9 | winner |
|---|---:|---:|---|
| flat-art-1 1350x1080 | 396,668 (archive 310,929) | 349,458 | archive |
| flat-art-13 | 45,183 | 41,692 | cjxl |
| flat-logo-10 | 89,849 | 77,504 | cjxl |
| flat-logo-11 | 12,201 | 16,466 | hp (QLIC 9,304) |
| flat-logo-3 | 28,352 | 38,432 | hp |
| flat-logo-5 | 6,998 | 7,112 | hp |
| flat-logo-7 | 10,394 | 13,236 | hp |
| flat-logo-8 | 4,432 | 3,878 | cjxl |
| flat-logo-alpha-1 4134x5847 24MP | **42,774 PASS** | 57,633 | **hp -25.8%** |
| flat-logo-alpha-2 | 16,139 | 15,895 | cjxl +1.5% |
| flat-logo-alpha-4 | 422,409 (archive 414,278) | 407,534 | cjxl |
| flat-ui-12 | 106,496 | 150,674 | hp |
| screenshot-1 | 296,713 | 292,922 | cjxl |

Totals: hp6flat 1,478,608 vs cjxl 1,472,436 (+0.42%, wins 6/13);
best-known HoloPress per item (flat/archive tournament) 1,384,738
(-5.96% vs cjxl, wins 7/13) — integration of flat+archive into one
tournament pending. 24MP timeout/OOM FIXED: encodes hash-exact,
RSS ~457MB in flat mode (was timeout/OOM in hp6-fast tournament;
work-speed edit tier also encodes it, 110,301 B).
Remaining cjxl wins: flat-art-13, logo-10, logo-8, alpha-2, alpha-4,
screenshot — palette/delta/value-set tuning target. WebP exact FAILs
on transparent logos (hidden RGB rewrite) where measured.
