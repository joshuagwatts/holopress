#!/usr/bin/env python3
"""Interleaved hdr36 decode A/B: flatclose harness vs merge14
harness on forced flatclose trials (flat/screenshot/helix),
2 reps, per-child rusage CPU, SHA-exact every run.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, hashlib, subprocess, resource, statistics, json
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as fc
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
def load(n):
    if n in META:
        w, h = META[n]
        return w, h, open(os.path.join(HP, "work-cjxl2/corpus", n + ".rgba"), "rb").read()
    return fc.load(n)
def clean(e):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(e); return env
CASES = [("flat-art-1", "2,15,253,0,9,64,36,159,248,191,29,255"),
         ("screenshot-1", "0,207,255,0,9,160,42,143,40,18,1,26"),
         ("cathedral-nave-helix", "13,15,191,64,73,226,42,155,241,31,61,27")]
os.chdir(BASE); os.makedirs("prof36", exist_ok=True)
files = {}
for item, cfg in CASES:
    w, h, rgba = load(item)
    p = subprocess.run(["./bmh", "e", str(w), str(h)], input=rgba,
                       capture_output=True,
                       env=clean({"HP_BITMIX3": "1", "HP_BITMIX_CFG": cfg}),
                       timeout=1200)
    assert p.returncode == 0 and p.stdout[3] == 36, (item, p.returncode)
    open(f"prof36/{item}.hp", "wb").write(p.stdout)
    files[item] = (p.stdout, hashlib.sha256(rgba).hexdigest(), len(p.stdout))
    print("encoded", item, len(p.stdout), flush=True)
res = {"flatclose": {}, "merge14": {}}
for rep in range(2):
    for item, _ in CASES:
        data, sha, size = files[item]
        for lab, b in [("flatclose", "./bmhflatclose-ref"),
                       ("merge14", "./bmh")]:
            a = resource.getrusage(resource.RUSAGE_CHILDREN)
            p = subprocess.run([b, "d"], input=data, capture_output=True,
                               env=clean({"HP_MERGE14": "0"}), timeout=1200)
            bb = resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu = (bb.ru_utime - a.ru_utime) + (bb.ru_stime - a.ru_stime)
            assert p.returncode == 0 and hashlib.sha256(p.stdout).hexdigest() == sha, (lab, item)
            res[lab].setdefault(item, []).append(cpu)
            print(rep, item, lab, round(cpu, 3), flush=True)
tot = {lab: sum(statistics.median(v) for v in res[lab].values())
       for lab in res}
for item, _ in CASES:
    mf = statistics.median(res["flatclose"][item])
    mm = statistics.median(res["merge14"][item])
    print(item, files[item][2], round(mf, 3), round(mm, 3),
          "ratio", round(mm / mf, 3))
print("TOTAL median-sum", round(tot["flatclose"], 3),
      round(tot["merge14"], 3),
      "ratio", round(tot["merge14"] / tot["flatclose"], 3))
json.dump(res, open("dectime-hdr36.json", "w"), indent=1)
