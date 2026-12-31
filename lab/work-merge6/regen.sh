#!/bin/sh
# Regenerate merge6 candidate from pristine merge5 copies.
# Inputs: base.c + *.inc.c.orig + flat2.inc.c = merge5 (md5s in
# RESULTS.md); mixg.inc.c = work-mixg lane file (pristine copy is
# restored from lane-mixg.inc.c if present). Chain: decode2 (size-
# neutral opts + env-gated lanes/GMIX) -> mixg (hdr21) -> search
# (WP pred18/19 + deep trials) -> merge6 wiring (HP_MERGE6).
# Tournament order fitpred -> mixg -> search: mixg flat-ui-12 win
# gates search off there. Each patch asserts every hunk, atomic.
set -e
cd "$(dirname "$0")"
if [ -f lane-mixg.inc.c ]; then cp lane-mixg.inc.c mixg.inc.c; fi
python3 patch_decode2.py
python3 patch_mixg.py
python3 patch_search.py
python3 patch_merge6.py
gcc -O3 -march=native -o hp6merge6 holopress6.c -l:libzstd.so.1 -lm -lpthread
# merge5 reference binary from pristine copies (bench/compat baseline)
mkdir -p .refbuild
cp base.c .refbuild/holopress6.c
for f in cascade cath fitpred photo vs2; do cp $f.inc.c.orig .refbuild/$f.inc.c; done
cp flat2.inc.c .refbuild/flat2.inc.c
gcc -O3 -march=native -o hp6merge5-ref .refbuild/holopress6.c -l:libzstd.so.1 -lm -lpthread
rm -rf .refbuild
echo regen-built
md5sum holopress6.c cascade.inc.c cath.inc.c fitpred.inc.c photo.inc.c vs2.inc.c flat2.inc.c mixg.inc.c
