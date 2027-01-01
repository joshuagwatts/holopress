#!/usr/bin/env python3
"""Bias729 added-trial sweep (work-flatart2). Forced single bitmix
trials via harness binary, hostile-env SHA-256 exact decode.
Usage: sweep.py <out.jsonl> <jobs> <item,item,...> <label=cfg;label=cfg>
cfg = HP_BITMIX_CFG 10-tuple (cfg..cfg10). Binary env HP_BIN
(default ./bmh11). Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import bench  # load(), run_rusage(), clean_env(), HOSTILE

BIN = os.environ.get("HP_BIN", os.path.join(BASE, "bmh11"))

def one(task):
    item, label, cfg = task
    w, h, rgba = bench.load(item)
    sha = hashlib.sha256(rgba).hexdigest()
    env = bench.clean_env({"HP_BITMIX3": "1"} if cfg == "TOURN"
                          else {"HP_BITMIX_CFG": cfg})
    # pass through experiment env if set by caller
    for k, v in os.environ.items():
        if k.startswith("HP_FA2"):
            env[k] = v
    rc, out, err, wall, cpu, rss = bench.run_rusage(
        [BIN, "e", str(w), str(h)], rgba, env)
    row = {"item": item, "label": label, "cfg": cfg, "w": w, "h": h,
           "size": len(out), "hdr3": out[3] if len(out) > 3 else -1,
           "enc_wall": round(wall, 3), "enc_cpu": round(cpu, 3),
           "maxrss_kb": rss, "rc": rc,
           "file_sha": hashlib.sha256(out).hexdigest()[:16] if out else None,
           "log": [l for l in err.decode(errors="replace").splitlines()
                   if l.startswith("cand bitmix")]}
    if rc != 0 or not out:
        row["pass"] = False
        row["err"] = err.decode(errors="replace")[-400:]
        return row
    if os.environ.get("HP_NODEC"):
        row["pass"] = None; return row
    rc2, dec, derr, dwall, dcpu, _ = bench.run_rusage(
        [BIN, "d"], out, bench.clean_env(bench.HOSTILE))
    row["dec_wall"] = round(dwall, 3); row["dec_cpu"] = round(dcpu, 3)
    row["dec_rc"] = rc2
    row["pass"] = rc2 == 0 and hashlib.sha256(dec).hexdigest() == sha
    if not row["pass"]:
        row["err"] = derr.decode(errors="replace")[-400:]
    return row

if __name__ == "__main__":
    outname, jobs = sys.argv[1], int(sys.argv[2])
    items = sys.argv[3].split(",")
    configs = []
    for part in sys.argv[4].split(";"):
        label, cfg = part.split("=", 1)
        configs.append((label, cfg))
    tasks = [(i, l, c) for (l, c) in configs for i in items]
    done=set()
    p=os.path.join(BASE,outname)
    if os.path.exists(p):
        for l in open(p):
            try:
                r=json.loads(l); done.add((r["item"],r["label"],r["cfg"]))
            except Exception: pass
    tasks=[t for t in tasks if t not in done]
    print("tasks",len(tasks),"skipped-done",len(done),flush=True)
    rows = []
    with open(os.path.join(BASE, outname), "a") as outf:
        with ThreadPoolExecutor(max_workers=jobs) as ex:
            for fut in as_completed([ex.submit(one,t) for t in tasks]):
                row=fut.result()
                rows.append(row)
                outf.write(json.dumps(row) + "\n"); outf.flush()
                print(row["label"], row["item"], row["size"], "hdr",
                      row["hdr3"], "PASS" if row["pass"] else "FAIL",
                      "enc_cpu", row["enc_cpu"], "dec_cpu",
                      row.get("dec_cpu"), flush=True)
    print("rows", len(rows), "pass", sum(1 for r in rows if r["pass"]))
