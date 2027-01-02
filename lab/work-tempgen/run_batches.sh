#!/bin/sh
# Creator: Joshua Garrett Watts / Holowatts. Resume-safe screening batches.
cd ~/workspace/holopress/work-flatclose
python3 - <<'EOF'
import json,os
for spec,out in [("specs-stack.txt","screen-stack.jsonl"),("specs-neigh2.txt","screen-neigh2.jsonl")]:
    done=set()
    if os.path.exists(out):
        done={json.loads(l)["label"] for l in open(out)}
    miss=[l.strip() for l in open(spec) if l.split(":")[0] not in done]
    open("miss-"+spec,"w").write("\n".join(miss)+("\n" if miss else ""))
    print(spec,"missing",len(miss))
EOF
if [ -s miss-specs-stack.txt ]; then NODEC=1 timeout 1200 python3 sweep.py 4 screen-stack.jsonl $(cat miss-specs-stack.txt) >> sweep-stack.log 2>&1; fi
echo stack-done
timeout 2400 python3 exp_run.py e2-apm screen-exp-apm.jsonl > exp-apm.log 2>&1; echo exp-apm-done
timeout 2400 python3 exp_run.py e1 screen-exp1.jsonl > exp1.log 2>&1; echo exp1-done
if [ -s miss-specs-neigh2.txt ]; then NODEC=1 timeout 2400 python3 sweep.py 4 screen-neigh2.jsonl $(cat miss-specs-neigh2.txt) > sweep-neigh2.log 2>&1; fi
echo neigh2-done
wc -l screen-stack.jsonl screen-exp-apm.jsonl screen-exp1.jsonl screen-neigh2.jsonl
