#!/bin/sh
# Merge13: pristine merge12 copies -> patch_holes3.py (hdr34
# cfg11 + hdr35 cfg12 + HP_HOLES3 archive trials; intermediates
# saved as *.holes3.* for the holes3 reference build) ->
# patch_fastdec13.py (exact decode trim adapted to cfg11/cfg12)
# -> patch_merge13.py (HP_MERGE13 wiring) -> hp6merge13 + bmh13.
# Refs: hp6merge12-ref + bmh12-ref and hp6merge11-ref +
# bmh11-ref from pristine sources, hp6holes3-ref +
# bmh-holes3-ref from the holes3 intermediates.
# Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
python3 patch_holes3.py
cp bitmix.inc.c bitmix.holes3.inc.c
cp holopress6.c holopress6.holes3.c
cp harness.c harness.holes3.c
python3 patch_fastdec13.py
python3 patch_merge13.py
gcc -O3 -march=native -o hp6merge13 holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
gcc -O3 -march=native -o bmh13 harness.c -lm
mkdir -p .refbuild
for f in cascade cath escmix fitpred flat2 mixg photo vs2 pixbit holes pattern; do cp $f.inc.c .refbuild/$f.inc.c; done
# merge12 ref
cp holopress6.merge12.c .refbuild/holopress6.c
cp bitmix.merge12.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6merge12-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
cp harness.merge12.c .refbuild/harness.c
gcc -O3 -march=native -o bmh12-ref .refbuild/harness.c -lm
# holes3 ref (pre-fastdec intermediates)
cp holopress6.holes3.c .refbuild/holopress6.c
cp bitmix.holes3.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6holes3-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
cp harness.holes3.c .refbuild/harness.c
gcc -O3 -march=native -o bmh-holes3-ref .refbuild/harness.c -lm
# merge11 ref
cp holopress6.merge11.c .refbuild/holopress6.c
cp bitmix.merge11.inc.c .refbuild/bitmix.inc.c
gcc -O3 -march=native -o hp6merge11-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread 2>/dev/null
cp harness.merge11.c .refbuild/harness.c
gcc -O3 -march=native -o bmh11-ref .refbuild/harness.c -lm
rm -rf .refbuild
echo regen-built
md5sum holopress6.c bitmix.inc.c harness.c bitmix.holes3.inc.c holopress6.merge12.c bitmix.merge12.inc.c
