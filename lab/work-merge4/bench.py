#!/usr/bin/env python3
"""Full-corpus bench for merge4 candidate. Items: work-cjxl2 corpus
(24) + work-flat2 flat items not in it (11) = 35 (merge3 bench set).
Every row: encode -> decode (hostile env) -> SHA-256 exact RGBA PASS.
Usage: bench.py variants items [jobs] [out.jsonl]
  bench.py "merge4-fast|merge3-fast" all 4 results.jsonl
  bench.py "merge4-archive|merge3-archive" "$(cat ../work-merge3/archive-items.txt)" 4 results.jsonl
Variants: merge3-{fast,archive,edit} = hp6merge3-ref HP_MERGE3=1;
merge4-{fast,archive,edit} = hp6merge4 HP_MERGE4=1;
merge3only-{tier} = hp6merge4 HP_MERGE3=1 (must byte-match merge3);
plain-{tier} = hp6merge4 no lane env (must byte-match merge3 plain);
lane gates via suffix merge3-fast@HP_JCASC=1 etc.
Binaries: ./regen.sh builds hp6merge4 + hp6merge3-ref."""
import os, sys, json, hashlib, subprocess, time
from concurrent.futures import ThreadPoolExecutor
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus

META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
CJXL_ITEMS = list(META.keys())
FLAT_ITEMS = [n for n, _ in flatcorpus.ITEMS if n not in META]
ALL = CJXL_ITEMS + FLAT_ITEMS

def load(name):
    if name in META:
        w, h = META[name]
        rgba = open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
        assert len(rgba) == w * h * 4, name
        return w, h, rgba
    return flatcorpus.load(name)

VARIANTS = {}
for tier in ("fast", "archive", "edit"):
    VARIANTS[f"merge3-{tier}"] = ("hp6merge3-ref", {"HP_TIER": tier, "HP_MERGE3": "1"})
    VARIANTS[f"merge4-{tier}"] = ("hp6merge4", {"HP_TIER": tier, "HP_MERGE4": "1"})
    VARIANTS[f"merge3only-{tier}"] = ("hp6merge4", {"HP_TIER": tier, "HP_MERGE3": "1"})
    VARIANTS[f"plain-{tier}"] = ("hp6merge4", {"HP_TIER": tier})
    VARIANTS[f"plainref-{tier}"] = ("hp6merge3-ref", {"HP_TIER": tier})

HOSTILE = {"HP_MERGE3": "0", "HP_MERGE4": "0", "HP_COMBINE": "0",
           "HP_CASC_CFG": "9,9,9", "HP_VS2_CFG": "9,9,9", "HP_GCTX": "7",
           "HP_FLAT2_ONLY": "20", "HP_JCASC": "0", "HP_CASCGCTX": "0",
           "HP_TILEGATE": "0", "HP_PHOTO": "0", "HP_PHOTO_CFG": "9,9,9",
           "HP_FLATDP_OFF": "1", "HP_CAND": "none", "HP_TIER": "edit"}

def clean_env(extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(extra)
    return env

def one(task):
    name, varspec = task
    var, _, extra = varspec.partition("@")
    binary, venv = VARIANTS[var]
    env = clean_env(venv)
    for kv in extra.split(","):
        if "=" in kv:
            k, v = kv.split("=", 1); env[k] = v
    w, h, rgba = load(name)
    sha = hashlib.sha256(rgba).hexdigest()
    t0 = time.time()
    r = subprocess.run([os.path.join(BASE, binary), "e", str(w), str(h)],
                       input=rgba, capture_output=True, env=env)
    wall = time.time() - t0
    out, err = r.stdout, r.stderr.decode(errors="replace")
    row = {"item": name, "variant": varspec, "w": w, "h": h,
           "size": len(out), "hdr3": out[3] if len(out) > 3 else -1,
           "hdr8": out[8] if len(out) > 8 else -1,
           "file_sha": hashlib.sha256(out).hexdigest()[:16] if out else None,
           "enc_wall": round(wall, 3), "rc": r.returncode,
           "log": [l for l in err.splitlines()
                   if l.startswith("chosen cand") or "gate" in l
                   or l.startswith("cand ")]}
    if r.returncode != 0 or not out:
        row["pass"] = False; row["err"] = err[-500:]; return row
    t0 = time.time()
    d = subprocess.run([os.path.join(BASE, binary), "d"], input=out,
                       capture_output=True, env=clean_env(HOSTILE))
    row["dec_wall"] = round(time.time() - t0, 3)
    row["pass"] = d.returncode == 0 and hashlib.sha256(d.stdout).hexdigest() == sha
    if not row["pass"]:
        row["err"] = d.stderr.decode(errors="replace")[-500:]
    return row

if __name__ == "__main__":
    variants = sys.argv[1].split("|")
    items = ALL if sys.argv[2] == "all" else sys.argv[2].split(",")
    jobs = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    outname = sys.argv[4] if len(sys.argv) > 4 else "results.jsonl"
    tasks = [(i, v) for v in variants for i in items]
    rows = []
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for row in ex.map(one, tasks):
            rows.append(row)
            print(row["variant"], row["item"], row["size"],
                  "hdr3", row["hdr3"], "hdr8", row["hdr8"],
                  "PASS" if row["pass"] else "FAIL",
                  "enc_wall", row["enc_wall"], flush=True)
    with open(os.path.join(BASE, outname), "a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print("rows", len(rows), "pass", sum(r["pass"] for r in rows))
