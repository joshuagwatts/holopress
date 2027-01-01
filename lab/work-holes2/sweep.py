#!/usr/bin/env python3
"""Holes2 forced-trial screening via bmh harness (bitmix only).
Usage: sweep.py jobs out.jsonl item:cfg10list:trial ...  (see CONFIGS)
Each row: exact size, enc/dec cpu (rusage), SHA-256 hostile decode.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib, time, threading, select
from concurrent.futures import ThreadPoolExecutor, as_completed
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
def load(name):
    if name in META:
        w, h = META[name]
        rgba = open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
        assert len(rgba) == w * h * 4, name
        return w, h, rgba
    return flatcorpus.load(name)
TRIALS = {
 "T0": "1,15,255,0,9,64,36,255,104",
 "T1": "1,15,255,0,9,224,42,239,40",      # screenshot winner
 "T2": "13,15,255,64,73,194,42,255,241",  # helix winner
 "T3": "13,15,255,0,201,66,42,239,241",
 "FH": "1,11,253,0,9,64,36,255,104",
 "T1a": "1,11,255,0,9,224,42,239,40", "T1b": "1,15,253,0,9,224,42,239,40",
 "T1c": "1,11,253,0,9,224,42,239,40",
 "T2a": "13,11,255,64,73,194,42,255,241", "T2b": "13,15,253,64,73,194,42,255,241",
 "T2c": "13,11,253,64,73,194,42,255,241",
}
HOSTILE = {"HP_BITMIX_CFG": "9,9,9,9,9,9,9,9,9,9", "HP_BITMIX_ONLY": "1",
           "HP_BITMIX_MASK": "0", "HP_BITMIX_TRIALS": "1", "HP_MERGE11": "0",
           "HP_TIER": "edit"}
def clean_env(extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(extra); return env
def run(argv, inp, env):
    rin, win = os.pipe(); rout, wout = os.pipe(); rerr, werr = os.pipe()
    t0 = time.time(); pid = os.fork()
    if pid == 0:
        os.dup2(rin, 0); os.dup2(wout, 1); os.dup2(werr, 2)
        for fd in (rin, win, rout, wout, rerr, werr):
            try: os.close(fd)
            except OSError: pass
        os.execve(argv[0], argv, env); os._exit(127)
    os.close(rin); os.close(wout); os.close(werr)
    def feed():
        try:
            mv = memoryview(inp)
            while mv:
                k = os.write(win, mv[:1 << 20]); mv = mv[k:]
        except BrokenPipeError: pass
        os.close(win)
    th = threading.Thread(target=feed); th.start()
    out = b""; err = b""; fds = {rout: "out", rerr: "err"}
    while fds:
        r, _, _ = select.select(list(fds), [], [])
        for fd in r:
            chunk = os.read(fd, 1 << 20)
            if not chunk: os.close(fd); del fds[fd]
            elif fds[fd] == "out": out += chunk
            else: err += chunk
    th.join(); _, status, ru = os.wait4(pid, 0)
    return (os.waitstatus_to_exitcode(status), out, err, time.time() - t0,
            ru.ru_utime + ru.ru_stime, ru.ru_maxrss)
CACHE = {}
def one(task):
    item, trial, cfg10, bsh = task
    if item not in CACHE: CACHE[item] = load(item)
    w, h, rgba = CACHE[item]
    cfg = TRIALS[trial] + f",{cfg10}"
    env = clean_env({"HP_BITMIX3": "1", "HP_BITMIX_CFG": cfg})
    binary = "bmh"
    if bsh is not None: env["HP_BSH"] = str(bsh); binary = "bmh_bsh"
    rc, out, err, wall, cpu, rss = run([os.path.join(BASE, binary), "e", str(w), str(h)], rgba, env)
    row = {"item": item, "trial": trial, "cfg": cfg, "cfg10": cfg10, "w": w, "h": h,
           "size": len(out), "bsh": bsh, "hdr3": out[3] if len(out) > 3 else -1,
           "enc_wall": round(wall, 3), "enc_cpu": round(cpu, 3),
           "maxrss_kb": rss, "rc": rc}
    if rc != 0 or not out:
        row["pass"] = False; row["err"] = err.decode(errors="replace")[-300:]; return row
    henv = clean_env(HOSTILE)
    if bsh is not None: henv["HP_BSH"] = str(bsh)  # env-only screening lever
    rc2, dec, derr, dwall, dcpu, _ = run([os.path.join(BASE, binary), "d"], out, henv)
    row["dec_wall"] = round(dwall, 3); row["dec_cpu"] = round(dcpu, 3)
    row["pass"] = rc2 == 0 and hashlib.sha256(dec).hexdigest() == hashlib.sha256(rgba).hexdigest()
    if not row["pass"]: row["err"] = derr.decode(errors="replace")[-300:]
    return row
if __name__ == "__main__":
    jobs = int(sys.argv[1]); outname = sys.argv[2]; tasks = []
    for spec in sys.argv[3:]:
        parts = spec.split(":"); item, trial, cfg10s = parts[:3]
        bshs = [int(x[3:]) for x in parts[3].split("+")] if len(parts) > 3 else [None]
        for c in cfg10s.split("+"):
            for b in bshs: tasks.append((item, trial, int(c), b))
    rows = []
    with open(os.path.join(BASE, outname), "a") as outf, ThreadPoolExecutor(max_workers=jobs) as ex:
        for fut in as_completed([ex.submit(one,t) for t in tasks]):
            row=fut.result()
            rows.append(row); outf.write(json.dumps(row) + "\n"); outf.flush()
            print(row["item"], row["trial"], "cfg10", row["cfg10"], "bsh", row["bsh"], row["size"],
                  "PASS" if row["pass"] else "FAIL", "enc_cpu", row["enc_cpu"],
                  "dec_cpu", row.get("dec_cpu"), flush=True)
    print("rows", len(rows), "pass", sum(r["pass"] for r in rows))
