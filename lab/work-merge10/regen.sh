#!/bin/sh
# Merge10: base9.c (merge9 candidate) + bitmix.inc.c (bitmix2)
# -> patch_merge10.py (hdr30) -> holopress6.c; hp6merge10 +
# hp6merge9-ref (pristine merge9). Creator: Joshua Garrett Watts.
set -e
cd "$(dirname "$0")"
python3 patch_merge10.py
gcc -O3 -march=native -o hp6merge10 holopress6.c -l:libzstd.so.1 -lm -lpthread
mkdir -p .refbuild
cp base9.c .refbuild/holopress6.c
for f in cascade cath escmix fitpred flat2 mixg photo vs2 pixbit holes pattern; do cp $f.inc.c .refbuild/$f.inc.c; done
gcc -O3 -march=native -o hp6merge9-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread
rm -rf .refbuild
echo regen-built
md5sum holopress6.c base9.c bitmix.inc.c
