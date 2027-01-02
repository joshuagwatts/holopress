#!/bin/sh
# Push merge16 synth+N4N10 lab files to github joshuagwatts/holopress
# lab/ only. No corpus images, no binaries. Creator: Joshua Garrett Watts.
set -e
cd "$(dirname "$0")"
STAGE=/tmp/merge16sn-push
rm -rf $STAGE
mkdir -p $STAGE/lab/work-merge16-synthn4n10
cp ../REPORT.md $STAGE/lab/REPORT.md
for f in RESULTS.md regen.sh patch_synthfeat.py patch_merge16sn.py \
  holopress6.c holopress6.merge15.c bitmix.inc.c bitmix.merge15.inc.c \
  cascade.inc.c cath.inc.c escmix.inc.c fitpred.inc.c flat2.inc.c \
  holes.inc.c mixg.inc.c pattern.inc.c photo.inc.c pixbit.inc.c \
  vs2.inc.c harness.c harness.merge15.c bench.py bench_trials.py \
  compat_merge16sn.py push_lab.sh merge15-RESULTS.md \
  synthfeat-RESULTS.md n4n10-RESULTS.md trials.jsonl \
  bench-trials.log compat.log host-smoke.jsonl bench-host-smoke.log \
  asan.log md5.txt; do
  if [ -f "$f" ]; then cp "$f" $STAGE/lab/work-merge16-synthn4n10/; fi
done
ADDS="--add lab/REPORT.md"
for f in $(ls $STAGE/lab/work-merge16-synthn4n10); do
  ADDS="$ADDS --add lab/work-merge16-synthn4n10/$f"
done
python3 ~/workspace/custom-connectors/custom.legacy-github/bin/gh_push.py \
  --repo joshuagwatts/holopress --branch main \
  --message "Merge16 synth+N4N10 combined candidate: synth hdr37 cfg13 + N4N10 renumbered hdr38 cfg14 + combined trials, never-worse hash-exact" \
  --root $STAGE $ADDS
