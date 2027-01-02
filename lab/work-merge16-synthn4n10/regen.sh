#!/bin/sh
# Merge16 synth+N4N10: pristine merge15 -> patch_synthfeat.py
# (hdr37 cfg13) -> patch_merge16sn.py (N4N10 renumbered
# hdr38 cfg14 + combined trials; HP_MERGE16SN=1) ->
# hp6merge16sn + bmh. Refs pristine merge15.
# Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
cp bitmix.merge15.inc.c bitmix.inc.c
cp holopress6.merge15.c holopress6.c
cp harness.merge15.c harness.c
python3 patch_synthfeat.py
python3 patch_merge16sn.py
gcc -O3 -march=native -o hp6merge16sn holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
gcc -O3 -march=native -o bmh harness.c -lm
echo regen-built
md5sum holopress6.c bitmix.inc.c harness.c holopress6.merge15.c bitmix.merge15.inc.c
