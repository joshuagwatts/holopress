#!/bin/sh
# Regenerate merge7 candidate from pristine merge6 copies.
# Inputs: base.c + *.inc.c.orig = work-merge6 candidate (md5s in
# RESULTS.md); escmix.inc.c + escmix.patch = work-esc-mix lane.
# Chain: escmix (hdr22) -> kodak2 (photo ctx25/29/42, feat2=7)
# -> longmatch (hdr22 in lane, renumbered hdr23 by merge7 wiring)
# -> cpugate (encoder spend gates, stacking-adapted anchor)
# -> merge7 wiring (HP_MERGE7, renumber, esc/lm guard).
# Each patch asserts every hunk, atomic writes.
set -e
cd "$(dirname "$0")"
cp base.c holopress6.c
for f in cascade cath fitpred photo vs2 flat2 mixg; do
  cp $f.inc.c.orig $f.inc.c
done
patch -p1 < escmix.patch
python3 patch_kodak2.py
python3 patch_dump.py
python3 patch_ctx2.py
python3 patch_scout.py
python3 patch_prune.py
python3 patch_lm.py
python3 patch_cpugate.py
python3 patch_merge7.py
gcc -O3 -march=native -o hp6merge7 holopress6.c -l:libzstd.so.1 -lm -lpthread
# merge6 reference binary from pristine copies (bench/compat baseline)
mkdir -p .refbuild
cp base.c .refbuild/holopress6.c
for f in cascade cath fitpred photo vs2 flat2 mixg; do
  cp $f.inc.c.orig .refbuild/$f.inc.c
done
gcc -O3 -march=native -o hp6merge6-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread
rm -rf .refbuild
echo regen-built
md5sum holopress6.c escmix.inc.c cascade.inc.c cath.inc.c fitpred.inc.c photo.inc.c vs2.inc.c flat2.inc.c mixg.inc.c
