#!/bin/sh
# Merge11: base9.c -> patch_merge10.py -> hp6merge10-ref (pristine
# merge10, bitmix.merge10.inc.c); then patch_bitmix3.py (hdr31 cfg9
# engine -> bitmix.inc.c) + patch_flathost.py (cfg10/hdr32)
# + patch_merge11.py (HP_MERGE11 host wiring)
# -> hp6merge11 + bmh11. Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
python3 patch_merge10.py
mkdir -p .refbuild
cp holopress6.c .refbuild/holopress6.c
for f in cascade cath escmix fitpred flat2 mixg photo vs2 pixbit holes pattern; do cp $f.inc.c .refbuild/$f.inc.c; done
cp bitmix.merge10.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6merge10-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread
rm -rf .refbuild
python3 patch_bitmix3.py
python3 patch_flathost.py
python3 patch_merge11.py
gcc -O3 -march=native -o hp6merge11 holopress6.c -l:libzstd.so.1 -lm -lpthread
gcc -O3 -march=native -o bmh11 harness.c -lm
echo regen-built
md5sum holopress6.c bitmix.inc.c bitmix.merge10.inc.c base9.c
