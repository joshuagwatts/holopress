#!/usr/bin/env python3
"""Forced-cfg sweep: encode size + enc_cpu (rusage), optional hostile
decode SHA check. Usage: sweep.py label binary item cfg;cfg;...
Env NODEC=1 skips decode (size-only screening; winners re-verified).
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib, time, threading, select
from concurrent.futures import ThreadPoolExecutor, as_completed
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from load import load
HOSTILE = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
HOSTILE.update({"HP_BITMIX_CFG": "9,9", "HP_BITMIX_MASK": "0",
                "HP_BITMIX_TRIALS": "1", "HP_BITMIX3": "0"})

def run_rusage(argv, inp, env):
    rin, win = os.pipe(); rout, wout = os.pipe(); rerr, werr = os.pipe()
    pid = os.fork()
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
    return os.waitstatus_to_exitcode(status), out, err, ru.ru_utime + ru.ru_stime

def one(args):
    label, binary, name, cfg = args
    w, h, rgba = load(name)
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    if cfg:
        c, _, fh = cfg.partition("@")
        env["HP_BITMIX_CFG"] = c
        if fh:
            parts = fh.split(",")
            if parts[0]: env["HP_FH"] = parts[0]
            if len(parts) > 1 and parts[1]: env["HP_FH2"] = parts[1]
            if len(parts) > 2 and parts[2]: env["HP_FH3"] = parts[2]
    for k, v in os.environ.items():
        if k.startswith("HP_FH"): env[k] = v
    rc, out, err, cpu = run_rusage([os.path.join(BASE, binary), "e", str(w), str(h)], rgba, env)
    row = {"label": label, "item": name, "cfg": cfg, "size": len(out),
           "enc_cpu": round(cpu, 3), "rc": rc, "binary": binary}
    if os.environ.get("NODEC"):
        row["pass"] = None
    elif rc == 0 and out:
        rc2, dec, _, dcpu = run_rusage([os.path.join(BASE, binary), "d"], out, HOSTILE)
        row["dec_cpu"] = round(dcpu, 3)
        row["pass"] = rc2 == 0 and hashlib.sha256(dec).digest() == hashlib.sha256(rgba).digest()
    else:
        row["pass"] = False
    print(label, name, cfg, row["size"], "cpu", row["enc_cpu"], "pass", row["pass"], flush=True)
    return row

if __name__ == "__main__":
    label, binary, items = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
    cfgs = sys.argv[4].split(";") if len(sys.argv) > 4 else [None]
    tasks = [(label, binary, i, c) for c in cfgs for i in items]
    with ThreadPoolExecutor(max_workers=int(os.environ.get("JOBS", "4"))) as ex, open(os.path.join(BASE, "sweeps.jsonl"), "a") as f:
        for fut in as_completed([ex.submit(one, t) for t in tasks]):
            r = fut.result(); f.write(json.dumps(r) + "\n"); f.flush()
