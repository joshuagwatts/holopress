#!/bin/sh
# Holes3: pristine merge12 copies -> patch_holes3.py (hdr34 cfg11
# + hdr35 cfg12 + HP_HOLES3 added archive trials) -> hp6holes3 +
# bmh3; hp6merge12-ref + bmh-ref from pristine merge12 sources.
# Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
python3 patch_holes3.py
gcc -O3 -march=native -o hp6holes3 holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
gcc -O3 -march=native -o bmh3 harness.c -lm
mkdir -p .refbuild
cp holopress6.merge12.c .refbuild/holopress6.c
for f in cascade cath escmix fitpred flat2 mixg photo vs2 pixbit holes pattern; do cp $f.inc.c .refbuild/$f.inc.c; done
cp bitmix.merge12.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6merge12-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
cp harness.merge12.c .refbuild/harness.c
gcc -O3 -march=native -o bmh-ref .refbuild/harness.c -lm
rm -rf .refbuild
echo regen-built
md5sum holopress6.c bitmix.inc.c harness.c holopress6.merge12.c bitmix.merge12.inc.c
