#!/bin/sh
# Regenerate merge5 candidate from pristine merge4 copies + lane inputs.
# Inputs: base.c + *.orig = merge4 (md5s in RESULTS.md);
# lane-fitpred.inc.c + lane-fitpred-photo.inc.c (work-fitpred),
# lane-cath.inc.c (work-cathfm4); alpha2 via patch_alpha2.py.
# Chain: alpha2 -> fitpred -> cath -> profile -> scout -> scout2 ->
# scout3 -> merge5 wiring. Each patch asserts every hunk, atomic.
set -e
cd "$(dirname "$0")"
cp flat2.inc.c.orig flat2.inc.c
cp vs2.inc.c.orig vs2.inc.c
cp lane-fitpred-photo.inc.c photo.inc.c
cp lane-fitpred.inc.c fitpred.inc.c
cp lane-cath.inc.c cath.inc.c
python3 patch_alpha2.py
python3 patch_fitpred.py
python3 patch_cath.py
python3 patch_profile.py
python3 patch_scout.py
python3 patch_scout2.py
python3 patch_scout3.py
python3 patch_merge5.py
gcc -O3 -march=native -o hp6merge5 holopress6.c -l:libzstd.so.1 -lm -lpthread
# merge4 reference binary from pristine copies (bench/compat baseline)
mkdir -p .refbuild
cp base.c .refbuild/holopress6.c
cp cascade.inc.c.orig .refbuild/cascade.inc.c
cp flat2.inc.c.orig .refbuild/flat2.inc.c
cp vs2.inc.c.orig .refbuild/vs2.inc.c
cp photo.inc.c.orig .refbuild/photo.inc.c
gcc -O3 -march=native -o hp6merge4-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread
rm -rf .refbuild
echo regen-built
md5sum holopress6.c cascade.inc.c flat2.inc.c vs2.inc.c photo.inc.c fitpred.inc.c cath.inc.c
