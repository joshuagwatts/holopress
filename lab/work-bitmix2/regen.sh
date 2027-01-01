#!/bin/sh
# Regenerate bitmix2 candidate: bitmix.orig.inc.c (work-bitmix
# hdr28 engine, md5 29f97e64...) + patch_bitmix2.py + patch_ext.py
# -> bitmix.inc.c; base.c (merge8 holopress6.c, md5 fe2c1369...)
# + patch_bitmix.py -> holopress6.c; build hp6bitmix + bmh.
# Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
python3 patch_bitmix2.py
python3 patch_ext.py
python3 patch_bitmix.py
gcc -O3 -march=native -o hp6bitmix holopress6.c -l:libzstd.so.1 -lm -lpthread
gcc -O3 -march=native -o bmh harness.c -lm
echo regen-built
md5sum bitmix.inc.c holopress6.c base.c bitmix.orig.inc.c
