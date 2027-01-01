#!/usr/bin/env python3
"""ASan/UBSan subset: encode + hostile decode exact, zero reports.
Items: helix archive merge9 (hdr29 basis), flat-logo-3 fast
merge9 (hdr25 pixbit2), photo-ish basis isolation hdr29,
flat-shapes plain."""
import os, sys, json, hashlib, subprocess
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
def load(name):
    if name in META:
        w, h = META[name]
        return w, h, open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
    return flatcorpus.load(name)
def run(args, inp, env_extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(env_extra); env["ASAN_OPTIONS"] = "detect_leaks=0"
    r = subprocess.run([os.path.join(BASE, "hp6merge9-asan")] + args,
                       input=inp, capture_output=True, env=env)
    return r
HOSTILE = {"HP_MERGE9": "0", "HP_TIER": "edit", "HP_CAND": "jlm,holes",
           "HP_PATTERN_BASIS": "0", "HP_PB_FORCE": "1", "HP_JLM2": "0"}
cases = [
    ("cathedral-nave-helix", [], {"HP_TIER": "archive", "HP_MERGE9": "1"}, 29),
    ("flat-logo-3", [], {"HP_TIER": "fast", "HP_MERGE9": "1"}, 25),
    ("photo-ish", ["--only-mixg"],
     {"HP_TIER": "archive", "HP_MIXG_PASSES": "2",
      "HP_MIXG_CFG": "0,0,1,128,10,0,16,65535,1,0,1,96,290"}, 29),
    ("flat-shapes", [], {"HP_TIER": "fast"}, 13),
]
ok = 0
for item, extra, env, hdr in cases:
    w, h, rgba = load(item)
    r = run(["e", str(w), str(h)] + extra, rgba, env)
    r2 = run(["d"], r.stdout, HOSTILE)
    good = (r.returncode == 0 and r2.returncode == 0 and r2.stdout == rgba
            and r.stdout[3] == hdr
            and b"sanitizer" not in (r.stderr + r2.stderr).lower()
            and b"runtime error" not in (r.stderr + r2.stderr).lower())
    ok += good
    print("PASS" if good else "FAIL", item, len(r.stdout), "hdr",
          r.stdout[3] if len(r.stdout) > 3 else -1, r.returncode, r2.returncode,
          flush=True)
print(f"{ok}/{len(cases)} PASS")
sys.exit(0 if ok == len(cases) else 1)
