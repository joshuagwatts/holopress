#!/bin/sh
# Push merge16 lab files to github joshuagwatts/holopress lab/ only.
# No corpus images, no binaries. Creator: Joshua Garrett Watts.
set -e
cd "$(dirname "$0")"
STAGE=/tmp/merge16-push
rm -rf $STAGE
mkdir -p $STAGE/lab/work-merge16 $STAGE/lab/work-timeoutfix
cp ../REPORT.md $STAGE/lab/REPORT.md
cp ../work-timeoutfix/RESULTS.md $STAGE/lab/work-timeoutfix/RESULTS.md
cp ../work-timeoutfix/bench-v6.jsonl $STAGE/lab/work-timeoutfix/bench-v6.jsonl
cp ../work-timeoutfix/patch_timeoutfix.py $STAGE/lab/work-timeoutfix/
cp ../work-timeoutfix/bench.py $STAGE/lab/work-timeoutfix/
cp ../work-timeoutfix/regen.sh $STAGE/lab/work-timeoutfix/
FILES=""
for f in RESULTS.md regen.sh patch_merge16.py patch_timeoutfix.py \
  patch_gradfix.py patch_photoalpha.py gradfix.inc.c holopress6.c \
  holopress6.merge15.c bitmix.inc.c bitmix.merge15.inc.c cascade.inc.c \
  cath.inc.c escmix.inc.c escmix.merge15.inc.c fitpred.inc.c \
  flat2.inc.c holes.inc.c mixg.inc.c mixg.merge15.inc.c pattern.inc.c \
  photo.inc.c photo.merge15.inc.c pixbit.inc.c vs2.inc.c harness.c \
  harness.merge15.c bench.py compare.py compat_merge16.py push_lab.sh \
  merge15-RESULTS.md gradfix-RESULTS.md photoalpha-RESULTS.md \
  timeoutfix-RESULTS.md heldout-RESULTS.md timeoutfix-bench-v6.jsonl \
  dev.jsonl dev-prebudget.jsonl bench-dev.log compat.log curated.jsonl bench-curated.log \
  test.jsonl bench-test.log regen1.log regen2.log regen3.log md5.txt; do
  if [ -f "$f" ]; then cp "$f" $STAGE/lab/work-merge16/; fi
done
ADDS="--add lab/REPORT.md --add lab/work-timeoutfix/RESULTS.md --add lab/work-timeoutfix/bench-v6.jsonl --add lab/work-timeoutfix/patch_timeoutfix.py --add lab/work-timeoutfix/bench.py --add lab/work-timeoutfix/regen.sh"
for f in $(ls $STAGE/lab/work-merge16); do
  ADDS="$ADDS --add lab/work-merge16/$f"
done
python3 ~/workspace/custom-connectors/custom.legacy-github/bin/gh_push.py \
  --repo joshuagwatts/holopress --branch main \
  --message "Merge16 candidate: gradfix hdr39 + photoalpha hdr40 + timeoutfix esc fix/budget, held-out test run" \
  --root $STAGE $ADDS
