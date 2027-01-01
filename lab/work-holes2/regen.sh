#!/bin/sh
# Holes2: merge11 sources (holopress6.c md5 f2d2fa53...,
# bitmix.merge11.inc.c md5 bcfd6ebb...) + patch_holes2.py
# (2 added archive trials behind HP_HOLES2=1) -> hp6holes2 + bmh2.
# Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
cp bitmix.merge11.inc.c bitmix.inc.c
python3 patch_holes2.py
gcc -O3 -march=native -o hp6holes2 holopress6.c -l:libzstd.so.1 -lm -lpthread
gcc -O3 -march=native -o bmh2 harness.c -lm
echo regen-built
md5sum holopress6.c bitmix.inc.c bitmix.merge11.inc.c
