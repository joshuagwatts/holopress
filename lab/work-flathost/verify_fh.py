#!/usr/bin/env python3
"""FH best-config verification: forced extra trial (bitmix3 trial0 cfg
+ HP_FH/HP_FH2[/HP_FH3]) vs bitmix3 archive size, same-env decode
SHA-256 exact. Tournament min(archive, fh) is never-worse by
construction if integrated as an added trial. Hostile decode is
expected to fail until hdr32/cfg10 signaling lands (env not in file).
Usage: verify_fh.py fh fh2 fh3 item,item,... [cfg]
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib, subprocess, time
from concurrent.futures import ThreadPoolExecutor
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, BASE)
from load import load
ARCH = {r["item"]: r["size"] for r in
        (json.loads(l) for l in open(os.path.join(
            HP, "work-bitmix3/archive-bitmix3.jsonl")))}
FH, FH2, FH3 = sys.argv[1], sys.argv[2], sys.argv[3]
ITEMS = sys.argv[4].split(",")
CFG = sys.argv[5] if len(sys.argv) > 5 else "1,15,255,0,9,64,36,255,104"

def one(name):
    w, h, rgba = load(name)
    sha = hashlib.sha256(rgba).hexdigest()
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(HP_BITMIX_CFG=CFG, HP_FH=FH, HP_FH2=FH2, HP_FH3=FH3)
    t0 = time.time()
    e = subprocess.run([os.path.join(BASE, "bmh2"), "e", str(w), str(h)],
                       input=rgba, capture_output=True, env=env)
    enc_cpu = time.time() - t0
    row = {"item": name, "cfg": CFG, "fh": FH, "fh2": FH2, "fh3": FH3,
           "size": len(e.stdout), "archive_bitmix3": ARCH.get(name),
           "enc_wall": round(enc_cpu, 2), "rc": e.returncode}
    if e.returncode == 0 and e.stdout:
        t0 = time.time()
        d = subprocess.run([os.path.join(BASE, "bmh2"), "d"],
                           input=e.stdout, capture_output=True, env=env)
        row["dec_wall"] = round(time.time() - t0, 2)
        row["pass_same_env"] = (d.returncode == 0 and
                                hashlib.sha256(d.stdout).hexdigest() == sha)
        hostile = {k: v for k, v in env.items() if not k.startswith("HP_")}
        d2 = subprocess.run([os.path.join(BASE, "bmh2"), "d"],
                            input=e.stdout, capture_output=True, env=hostile)
        row["hostile_rc"] = d2.returncode
        row["hostile_pass"] = (d2.returncode == 0 and
                               hashlib.sha256(d2.stdout).hexdigest() == sha)
    else:
        row["pass_same_env"] = False
        row["err"] = e.stderr.decode(errors="replace")[-300:]
    if row["archive_bitmix3"]:
        row["delta_vs_archive"] = row["size"] - row["archive_bitmix3"]
        row["tournament_min"] = min(row["size"], row["archive_bitmix3"])
    print(json.dumps(row), flush=True)
    return row

if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=int(os.environ.get("JOBS", "4"))) as ex:
        rows = list(ex.map(one, ITEMS))
    with open(os.path.join(BASE, "verify-fh.jsonl"), "a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print("pass", sum(r["pass_same_env"] for r in rows), "/", len(rows),
          "tournament_wins", sum(1 for r in rows
                                 if r.get("delta_vs_archive", 0) < 0))
