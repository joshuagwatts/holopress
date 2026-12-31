#!/bin/sh
# Regenerate merge8 candidate from pristine merge7 copies.
# Inputs: base.c + *.inc.c.orig = work-merge7 candidate (md5s in
# RESULTS.md); pixbit.inc.c = work-pixbit lane, holes.inc.c =
# work-holes lane (both verbatim).
# Chain: kodak3 (hdr27, after mixg) -> holes (hdr26, after escmix)
# -> pixbit (hdr25, after escmix) -> jlm (hdr24, after escmix)
# -> merge8 wiring (HP_MERGE8, jlm delta default off, pixbit
# tight gate). Each patch asserts every hunk, atomic writes.
set -e
cd "$(dirname "$0")"
cp base.c holopress6.c
for f in cascade cath escmix fitpred flat2 mixg photo vs2; do
  cp $f.inc.c.orig $f.inc.c
done
python3 patch_kodak3.py
python3 patch_holes.py
python3 patch_pixbit.py holopress6.c
python3 patch_jlm.py
python3 patch_merge8.py
gcc -O3 -march=native -o hp6merge8 holopress6.c -l:libzstd.so.1 -lm -lpthread
# merge7 reference binary from pristine copies (bench/compat baseline)
mkdir -p .refbuild
cp base.c .refbuild/holopress6.c
for f in cascade cath escmix fitpred flat2 mixg photo vs2; do
  cp $f.inc.c.orig .refbuild/$f.inc.c
done
gcc -O3 -march=native -o hp6merge7-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread
rm -rf .refbuild
echo regen-built
md5sum holopress6.c cascade.inc.c cath.inc.c escmix.inc.c fitpred.inc.c flat2.inc.c mixg.inc.c photo.inc.c vs2.inc.c pixbit.inc.c holes.inc.c
