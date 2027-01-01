#!/bin/sh
# Merge12: pristine merge11 copies -> patch_lite.py (bitmixlite
# hdr33 engine) -> patch_merge12.py (HP_MERGE12 archive trials +
# wiring) -> hp6merge12 + bmh12; hp6merge11-ref + bmh11-ref from
# pristine sources. Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
python3 patch_lite.py
python3 patch_merge12.py
gcc -O3 -march=native -o hp6merge12 holopress6.c -l:libzstd.so.1 -lm -lpthread
gcc -O3 -march=native -o bmh12 harness.c -lm
mkdir -p .refbuild
cp holopress6.merge11.c .refbuild/holopress6.c
for f in cascade cath escmix fitpred flat2 mixg photo vs2 pixbit holes pattern; do cp $f.inc.c .refbuild/$f.inc.c; done
cp bitmix.merge11.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6merge11-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread
cp harness.merge11.c .refbuild/harness.c
gcc -O3 -march=native -o bmh11-ref .refbuild/harness.c -lm
rm -rf .refbuild
echo regen-built
md5sum holopress6.c bitmix.inc.c harness.c holopress6.merge11.c bitmix.merge11.inc.c
