#!/usr/bin/env python3
"""Measured bit-allocation: only-host encodes with hp6diag (HP_DIAG),
size verified vs merge8 published archive sizes, decode SHA exact.
Kodak: 4 held-out hdr27 winners replicated via mixg cfg; aggregates
only written (per-item rows stay in stdout log, not results.json)."""
import os, sys, json, hashlib, subprocess, re, time
from concurrent.futures import ThreadPoolExecutor
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))

def load(name):
    if name.startswith("kodim"):
        from PIL import Image
        im = Image.open(os.path.join(HP, "work-kodak/kodak", name + ".png")).convert("RGBA")
        return im.size[0], im.size[1], im.tobytes()
    if name in META:
        w, h = META[name]
        return w, h, open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
    return flatcorpus.load(name)

def run(task):
    name, binary, args, env_extra, expect = task
    w, h, rgba = load(name)
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update({"HP_DIAG": "1", "HP_MERGE8": "1", "HP_TIER": "archive"})
    env.update(env_extra)
    t0 = time.time()
    r = subprocess.run([os.path.join(BASE, binary), "e", str(w), str(h)] + args,
                       input=rgba, capture_output=True, env=env, timeout=3600)
    wall = round(time.time() - t0, 1)
    err = r.stderr.decode(errors="replace")
    keep = [l for l in err.splitlines() if l.startswith(
        ("DIAG", "STATS", "  tok", "  len", "  dist", "  cache", "  residual",
         "jlm meter", "jlm plan", "cjxl mask", "cand holes patches", "  fam",
         "only-", "chosen", "cand "))]
    ok = r.returncode == 0 and len(r.stdout) == expect
    dec_ok = False
    if r.returncode == 0 and r.stdout:
        env2 = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
        r2 = subprocess.run([os.path.join(BASE, binary), "d"], input=r.stdout,
                            capture_output=True, env=env2, timeout=3600)
        dec_ok = r2.returncode == 0 and hashlib.sha256(r2.stdout).digest() == hashlib.sha256(rgba).digest()
    print(f"{name} {args} size={len(r.stdout)} expect={expect} ok={ok} dec={dec_ok} wall={wall}", flush=True)
    for l in keep: print("   ", l, flush=True)
    return {"item": name, "args": args, "env": env_extra, "size": len(r.stdout),
            "expect": expect, "size_ok": ok, "decode_ok": dec_ok, "wall": wall, "log": keep}

TASKS = [
    ("cathedral-nave-mirror", "hp6diag", ["--only-cath"], {"HP_CATH_CFG": "14,32,0,16,3,1,4,1,1,4,4,0"}, 54807),
    ("cathedral-nave-mirror", "hp6diag", ["--only-cath"], {"HP_CATH_CFG": "71,32,0,16,3,1,4,1,1,4,4,0"}, 54807),
    ("cathedral-nave-mirror", "hp6diag", ["--only-cath"], {"HP_CATH_CFG": "135,32,0,16,3,1,4,1,1,4,4,0"}, 54807),
    ("cathedral-nave-helix", "hp6diag", ["--only-mixg"], {}, 62542),
    ("alpha-photo", "hp6diag", ["--only-fitpred"], {}, 155659),
    ("alpha-1", "hp6diag1", ["--only-casc"], {"HP_ALPHA2": "1", "HP_CASC_CFG": "0,3,64,2,0,1,3,4,62"}, 228675),
    ("alpha-1", "hp6diag1", ["--only-casc"], {"HP_ALPHA2": "1", "HP_CASC_CFG": "0,3,64,2,0,1,3,4,53"}, 228675),
    ("flat-art-1", "hp6diag", [], {"HP_ONLY_JLM": "1", "HP_JLM_METER": "1"}, 358053),
    ("flat-logo-3", "hp6diag", ["--only-pixbit"], {"HP_PIXBIT_CFG": "51"}, 23417),
    ("screenshot-1", "hp6diag", ["--only-holes"], {}, 273743),
    ("photo-ish", "hp6diag", [], {}, 116642),
]

def kodak_tasks():
    rows = [json.loads(l) for l in open(os.path.join(HP, "work-merge8/kodak-archive-held.jsonl"))]
    winners = []
    for r in rows:
        xf = None
        for l in r["log"]:
            m = re.match(r"cand kodak3 trial xf(\d) ext2 size=(\d+)", l)
            if m: xf = int(m.group(1))
        if r["hdr3"] == 27 and xf is not None:
            winners.append((r["item"], xf, r["bytes"]))
    # evenly spaced 4 of the hdr27 winners
    idx = [round(i * (len(winners) - 1) / 3) for i in range(4)]
    sel = [winners[i] for i in sorted(set(idx))]
    print("kodak hdr27 winners", len(winners), "selected", len(sel), flush=True)
    return [(name, "hp6diag", ["--only-mixg"],
             {"HP_MIXG_CFG": f"{xf},0,1,128,10,0,16,65535,1,0,1,96,2",
              "HP_MIXG_PASSES": "4"}, size) for name, xf, size in sel]

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    RERUN = [TASKS[3], TASKS[4], TASKS[5], TASKS[9], TASKS[10]]
    tasks = TASKS if which == "corpus" else kodak_tasks() if which == "kodak" else RERUN if which == "rerun" else TASKS + kodak_tasks()
    with ThreadPoolExecutor(max_workers=2) as ex:
        rows = list(ex.map(run, tasks))
    json.dump(rows, open(os.path.join(BASE, f"diag_{which}.json"), "w"), indent=1)
    print("DONE", which, "size_ok", sum(r["size_ok"] for r in rows), "/", len(rows),
          "decode_ok", sum(r["decode_ok"] for r in rows))
