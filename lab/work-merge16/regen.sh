#!/bin/sh
# Merge16: pristine merge15 copies -> patch_merge16.py
# (timeoutfix esc-fix always-on + HP_TIMEOUTFIX budget/scout,
# gradfix hdr39, photoalpha route renumbered hdr40;
# HP_MERGE16=1 implies gradfix+photoalpha+merge15)
# -> hp6merge16 + bmh. Ref hp6merge15-ref = merge15 binary.
# Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
for f in bitmix cascade cath escmix fitpred flat2 holes mixg pattern photo pixbit vs2; do
  cp $f.merge15.inc.c $f.inc.c
done
cp holopress6.merge15.c holopress6.c
cp harness.merge15.c harness.c
python3 patch_merge16.py
gcc -O3 -march=native -o hp6merge16 holopress6.c -l:libzstd.so.1 -lm -lpthread
gcc -O3 -march=native -o bmh harness.c -lm
echo regen-built
md5sum holopress6.c bitmix.inc.c escmix.inc.c mixg.inc.c photo.inc.c gradfix.inc.c harness.c hp6merge16 bmh
