#!/bin/sh
# Regenerate merge9 candidate from pristine merge8 copies.
# Inputs: base.c + *.inc.c.orig = work-merge8 candidate
# (holopress6.c md5 fe2c1369..., mixg 0ea6f05b..., pixbit
# f40baaa0..., holes c835422d...); pattern.inc.c = work-pattern-basis
# lane verbatim as pattern.inc.c.orig (header comment
# renumbered by patch_merge9.py).
# Chain: pixbit2 -> jlm2 -> hostcost (in place) -> kodak4 ->
# pattern-ctx (mixer+hdr28 decode; extra trial dropped, replacement
# in merge9) -> pattern-basis (renumbered hdr29/ext256, archive-only)
# -> merge9 wiring (HP_MERGE9). Each patch asserts every hunk,
# atomic writes. Builds hp6merge9 + hp6merge8-ref (pristine merge8).
set -e
cd "$(dirname "$0")"
cp base.c holopress6.c
for f in cascade cath escmix fitpred flat2 mixg photo vs2 pixbit holes; do
  cp $f.inc.c.orig $f.inc.c
done
cp pattern.inc.c.orig pattern.inc.c
python3 patch_pixbit2.py
python3 patch_jlm2.py
python3 patch_hostcost.py
python3 patch_kodak4.py
python3 patch_pattern_ctx.py
python3 patch_pattern_basis.py
python3 patch_merge9.py
gcc -O3 -march=native -o hp6merge9 holopress6.c -l:libzstd.so.1 -lm -lpthread
mkdir -p .refbuild
cp base.c .refbuild/holopress6.c
for f in cascade cath escmix fitpred flat2 mixg photo vs2 pixbit holes; do
  cp $f.inc.c.orig .refbuild/$f.inc.c
done
gcc -O3 -march=native -o hp6merge8-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread
rm -rf .refbuild
echo regen-built
md5sum holopress6.c cascade.inc.c cath.inc.c escmix.inc.c fitpred.inc.c flat2.inc.c mixg.inc.c photo.inc.c vs2.inc.c pixbit.inc.c holes.inc.c pattern.inc.c
