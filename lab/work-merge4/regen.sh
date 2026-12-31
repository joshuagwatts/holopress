#!/bin/sh
# Regenerate merge4 candidate from pristine merge3 copies.
# Chain: flatdp -> jcasc -> cascgctx -> oracle -> tilegate ->
# photo -> merge4 (HP_MERGE4 wiring). Each patch script asserts
# every hunk against the current files and writes atomically.
set -e
cd "$(dirname "$0")"
cp base.c holopress6.c
cp cascade.inc.c.orig cascade.inc.c
cp flat2.inc.c.orig flat2.inc.c
cp vs2.inc.c.orig vs2.inc.c
python3 patch_flatdp.py
python3 patch_jcasc.py
python3 patch_cascgctx.py
python3 patch_oracle.py
python3 patch_tilegate.py
python3 patch_photo.py
python3 patch_merge4.py
gcc -O3 -march=native -o hp6merge4 holopress6.c -l:libzstd.so.1 -lm -lpthread
# merge3 reference binary from pristine copies (bench/smoke baseline)
mkdir -p .refbuild
cp base.c .refbuild/holopress6.c
cp cascade.inc.c.orig .refbuild/cascade.inc.c
cp vs2.inc.c.orig .refbuild/vs2.inc.c
gcc -O3 -march=native -o hp6merge3-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread
rm -rf .refbuild
echo regen-built
md5sum holopress6.c cascade.inc.c flat2.inc.c vs2.inc.c photo.inc.c
