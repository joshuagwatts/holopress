#!/bin/sh
# Merge15: pristine merge14 copies -> patch_merge15.py
# (tempgen gated trials T8+c59/T7+c27/T6+c59, hdr36 existing
# signaling; HP_MERGE15=1 implies HP_TEMPGEN=1 + HP_MERGE14=1
# implies flatclose implies merge13) -> hp6merge15 + bmh.
# Refs: hp6merge14-ref/bmhmerge14-ref from pristine merge14,
# hp6flatclose-ref/bmhflatclose-ref from pristine flatclose,
# hp6merge13-ref/bmh13-ref from pristine merge13.
# Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
cp bitmix.merge14.inc.c bitmix.inc.c
cp holopress6.merge14.c holopress6.c
cp harness.merge14.c harness.c
python3 patch_merge15.py
gcc -O3 -march=native -o hp6merge15 holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
gcc -O3 -march=native -o bmh harness.c -lm
mkdir -p .refbuild
for f in cascade cath escmix fitpred flat2 mixg photo vs2 pixbit holes pattern; do cp $f.inc.c .refbuild/$f.inc.c; done
cp holopress6.merge14.c .refbuild/holopress6.c
cp bitmix.merge14.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6merge14-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
cp harness.merge14.c .refbuild/harness.c
gcc -O3 -march=native -o bmhmerge14-ref .refbuild/harness.c -lm
cp holopress6.flatclose.c .refbuild/holopress6.c
cp bitmix.flatclose.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6flatclose-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
cp harness.flatclose.c .refbuild/harness.c
gcc -O3 -march=native -o bmhflatclose-ref .refbuild/harness.c -lm
cp holopress6.merge13.c .refbuild/holopress6.c
cp bitmix.merge13.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6merge13-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
cp harness.merge13.c .refbuild/harness.c
gcc -O3 -march=native -o bmh13-ref .refbuild/harness.c -lm
rm -rf .refbuild
echo regen-built
md5sum holopress6.c bitmix.inc.c harness.c holopress6.merge14.c bitmix.merge14.inc.c holopress6.flatclose.c bitmix.flatclose.inc.c holopress6.merge13.c bitmix.merge13.inc.c
