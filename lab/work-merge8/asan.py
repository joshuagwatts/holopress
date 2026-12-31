#!/usr/bin/env python3
"""ASan/UBSan spot: encode+decode exact, hdr24/25/26/27 winners."""
import os, sys, json, hashlib, subprocess
from concurrent.futures import ThreadPoolExecutor
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))

def load(name):
    if name in META:
        w, h = META[name]
        return w, h, open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
    return flatcorpus.load(name)

def one(spec):
    item, want_size, want_hdr = spec
    w, h, rgba = load(item)
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update({"HP_TIER": "fast", "HP_MERGE8": "1",
                "ASAN_OPTIONS": "detect_leaks=0"})
    r = subprocess.run([os.path.join(BASE, "hp6merge8-asan"), "e", str(w), str(h)],
                       input=rgba, capture_output=True, env=env)
    env2 = dict(env); env2.update({"HP_MERGE8": "0", "HP_JLM_FORCE": "1",
                                   "HP_PIXBIT_FORCE": "1", "HP_HOLES_FORCE": "1",
                                   "HP_KODAK3_EXT": "127", "HP_TIER": "edit"})
    r2 = subprocess.run([os.path.join(BASE, "hp6merge8-asan"), "d"],
                        input=r.stdout, capture_output=True, env=env2)
    san = [l for l in (r.stderr + r2.stderr).decode(errors="replace").splitlines()
           if "Sanitizer" in l or "runtime error" in l]
    ok = (r.returncode == 0 and r2.returncode == 0 and len(r.stdout) == want_size
          and r.stdout[3] == want_hdr and r2.stdout == rgba and not san)
    return (f"{'PASS' if ok else 'FAIL'} asan {item} hdr{want_hdr} {len(r.stdout)}"
            f" rc{r.returncode}/{r2.returncode} san={san[:2]}")

SPECS = [("flat-art-1", 358052, 24), ("flat-logo-3", 23417, 25),
         ("screenshot-1", 278644, 26), ("cathedral-nave-helix", 63180, 27)]
with ThreadPoolExecutor(max_workers=4) as ex:
    lines = list(ex.map(one, SPECS))
for l in lines:
    print(l, flush=True)
print(f"{sum(l.startswith('PASS') for l in lines)}/{len(lines)} PASS")
sys.exit(0 if all(l.startswith("PASS") for l in lines) else 1)
