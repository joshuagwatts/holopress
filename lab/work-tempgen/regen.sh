#!/bin/sh
# Flatclose: pristine merge13 copies -> patch_flatclose.py
# (hdr36 cfg12 bits4-7 + HP_FLATCLOSE archive trials + APM-off
# update skip) -> hp6flatclose + bmh. Refs: hp6merge13-ref +
# bmh13-ref from pristine merge13 sources.
# Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
cp bitmix.merge13.inc.c bitmix.inc.c
cp holopress6.merge13.c holopress6.c
cp harness.merge13.c harness.c
python3 patch_flatclose.py
gcc -O3 -march=native -o hp6flatclose holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
gcc -O3 -march=native -o bmh harness.c -lm
mkdir -p .refbuild
for f in cascade cath escmix fitpred flat2 mixg photo vs2 pixbit holes pattern; do cp $f.inc.c .refbuild/$f.inc.c; done
cp holopress6.merge13.c .refbuild/holopress6.c
cp bitmix.merge13.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6merge13-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
cp harness.merge13.c .refbuild/harness.c
gcc -O3 -march=native -o bmh13-ref .refbuild/harness.c -lm
rm -rf .refbuild
echo regen-built
md5sum holopress6.c bitmix.inc.c harness.c holopress6.merge13.c bitmix.merge13.inc.c
