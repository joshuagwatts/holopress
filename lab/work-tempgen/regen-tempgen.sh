#!/bin/sh
# Tempgen: pristine flatclose copies -> patch_tempgen.py
# (HP_TEMPGEN archive trials T8+c59/T7+c27/T6+c27, hdr36
# existing signaling) -> hp6tempgen + bmh-tempgen.
# Refs: hp6flatclose-ref + bmh-flatclose-ref from pristine
# flatclose sources. Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
cp bitmix.flatclose.inc.c bitmix.inc.c
cp holopress6.flatclose.c holopress6.c
cp harness.flatclose.c harness.c
python3 patch_tempgen.py
gcc -O3 -march=native -o hp6tempgen holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
gcc -O3 -march=native -o bmh-tempgen harness.c -lm
mkdir -p .refbuild
for f in cascade cath escmix fitpred flat2 mixg photo vs2 pixbit holes pattern; do cp $f.inc.c .refbuild/$f.inc.c; done
cp holopress6.flatclose.c .refbuild/holopress6.c
cp bitmix.flatclose.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6flatclose-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
cp harness.flatclose.c .refbuild/harness.c
gcc -O3 -march=native -o bmh-flatclose-ref .refbuild/harness.c -lm
rm -rf .refbuild
echo regen-tempgen-built
md5sum holopress6.c bitmix.inc.c harness.c holopress6.flatclose.c bitmix.flatclose.inc.c
