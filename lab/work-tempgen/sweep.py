#!/usr/bin/env python3
"""Holes3 forced-trial screening via bmh harness (bitmix only).
Usage: sweep.py jobs out.jsonl label:item:cfg[+cfg...] ...
cfg = 10 comma ints (HP_BITMIX_CFG). NODEC=1 skips decode (screening
only, pass=null); finals must run decoded hostile-env SHA-256 exact.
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
HOSTILE = {"HP_BITMIX_CFG": "9,9,9,9,9,9,9,9,9,9", "HP_BITMIX_ONLY": "1",
           "HP_BITMIX_MASK": "0", "HP_BITMIX_TRIALS": "1", "HP_MERGE11": "0",
           "HP_MERGE12": "0", "HP_HOLES3": "0", "HP_TIER": "edit"}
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
    label, item, cfg = task
    if item not in CACHE: CACHE[item] = load(item)
    w, h, rgba = CACHE[item]
    env = clean_env({"HP_BITMIX3": "1", "HP_BITMIX_CFG": cfg})
    for k in os.environ:
        if k.startswith("HP_FC") or k in ("HP_H3EXP","HP_H3VAL","HP_BITMIX_MASK"):
            env[k]=os.environ[k]
    binary = os.environ.get("BMH", "bmh")
    rc, out, err, wall, cpu, rss = run([os.path.join(BASE, binary), "e", str(w), str(h)], rgba, env)
    row = {"label": label, "item": item, "cfg": cfg, "w": w, "h": h,
           "size": len(out), "hdr3": out[3] if len(out) > 3 else -1,
           "enc_wall": round(wall, 3), "enc_cpu": round(cpu, 3),
           "maxrss_kb": rss, "rc": rc}
    if rc != 0 or not out:
        row["pass"] = False; row["err"] = err.decode(errors="replace")[-300:]; return row
    if os.environ.get("NODEC"):
        row["pass"] = None; return row
    henv=clean_env(HOSTILE)
    for k in os.environ:
        if k.startswith("HP_FC") or k in ("HP_H3EXP","HP_H3VAL","HP_BITMIX_MASK"):
            henv[k]=os.environ[k]
    rc2, dec, derr, dwall, dcpu, _ = run([os.path.join(BASE, binary), "d"], out, henv)
    row["dec_wall"] = round(dwall, 3); row["dec_cpu"] = round(dcpu, 3)
    row["pass"] = rc2 == 0 and hashlib.sha256(dec).hexdigest() == hashlib.sha256(rgba).hexdigest()
    if not row["pass"]: row["err"] = derr.decode(errors="replace")[-300:]
    return row
if __name__ == "__main__":
    jobs = int(sys.argv[1]); outname = sys.argv[2]; tasks = []
    for spec in sys.argv[3:]:
        label, item, cfgs = spec.split(":", 2)
        for cfg in cfgs.split("+"): tasks.append((label, item, cfg))
    rows = []
    with open(os.path.join(BASE, outname), "a") as outf, ThreadPoolExecutor(max_workers=jobs) as ex:
        for fut in as_completed([ex.submit(one, t) for t in tasks]):
            row = fut.result(); rows.append(row)
            outf.write(json.dumps(row) + "\n"); outf.flush()
            print(row["label"], row["item"], row["cfg"], row["size"],
                  "PASS" if row["pass"] else ("NODEC" if row["pass"] is None else "FAIL"),
                  "enc_cpu", row["enc_cpu"], "dec_cpu", row.get("dec_cpu"), flush=True)
    print("rows", len(rows), "pass", sum(1 for r in rows if r["pass"]))
