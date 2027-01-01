#!/bin/sh
# work-fastdec: patch_fastdec.py regenerates bitmix.fastdec1.inc.c
# from bitmix.merge12.inc.c (round 1 exact decode trim), then
# patch_fastdec2.py regenerates bitmix.inc.c from it (round 2).
# Builds harness + host. Base binaries bmh12/hp6merge12/
# hp6merge11-ref/bmh11-ref are merge12/merge11 builds kept for
# A/B + compat; bmh-fastdec1/hp6-fastdec1 are round-1 builds.
# Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
python3 patch_fastdec.py
cp bitmix.inc.c bitmix.fastdec1.inc.c
python3 patch_fastdec2.py
gcc -O3 -march=native -o bmh-fastdec harness.c -lm
gcc -O3 -march=native -o hp6-fastdec holopress6.c -l:libzstd.so.1 -lm -lpthread
echo regen-built
md5sum bitmix.inc.c bitmix.fastdec1.inc.c bitmix.merge12.inc.c holopress6.c harness.c
