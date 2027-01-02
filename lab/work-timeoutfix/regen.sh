#!/bin/sh
# Timeoutfix: pristine merge15 copies -> patch_timeoutfix.py
# (esc registry clear always-on; HP_TIMEOUTFIX=1 projected abort
# + CPU budget + G/photo/mixg prune + bitmix band scout)
# -> hp6timeoutfix. Ref = ../work-merge15/hp6merge15.
# OPT=-O2 for iteration; default -O3 matches merge15 regen.
# Creator: Joshua Garrett Watts / Holowatts.
set -e
cd "$(dirname "$0")"
cp holopress6.merge15.c holopress6.c
cp bitmix.merge15.inc.c bitmix.inc.c
cp escmix.merge15.inc.c escmix.inc.c
cp mixg.merge15.inc.c mixg.inc.c
cp photo.merge15.inc.c photo.inc.c
python3 patch_timeoutfix.py
gcc ${OPT:--O3} -march=native -o hp6timeoutfix holopress6.c -l:libzstd.so.1 -lm -lpthread
echo regen-built
md5sum holopress6.c bitmix.inc.c escmix.inc.c mixg.inc.c photo.inc.c holopress6.merge15.c bitmix.merge15.inc.c escmix.merge15.inc.c mixg.merge15.inc.c photo.merge15.inc.c
