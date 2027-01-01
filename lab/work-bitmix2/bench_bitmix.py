#!/usr/bin/env python3
"""work-bitmix bench: SHA-256 exact RGBA, hostile-env decode,
per-child CPU rusage. Usage: bench_bitmix.py variants items [jobs] [out]
Variants: merge8-archive (ref), bitmix-only, bitmix-archive
(HP_MERGE8+HP_BITMIX), merge8only-archive (new bin, must byte-match
ref), plain-archive, plainref-archive. Suffix @K=V,... extra env.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib, time, threading, select
from concurrent.futures import ThreadPoolExecutor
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

VARIANTS = {
    "merge8-archive": ("hp6merge8-ref", {"HP_TIER": "archive", "HP_MERGE8": "1"}),
    "merge8only-archive": ("hp6bitmix", {"HP_TIER": "archive", "HP_MERGE8": "1"}),
    "bitmix-archive": ("hp6bitmix", {"HP_TIER": "archive", "HP_MERGE8": "1", "HP_BITMIX": "1"}),
    "bitmix-only": ("hp6bitmix", {"HP_TIER": "archive", "HP_BITMIX_ONLY": "1"}),
    "plain-archive": ("hp6bitmix", {"HP_TIER": "archive"}),
    "plainref-archive": ("hp6merge8-ref", {"HP_TIER": "archive"}),
    "merge8-fast": ("hp6merge8-ref", {"HP_TIER": "fast", "HP_MERGE8": "1"}),
    "plain-fast": ("hp6bitmix", {"HP_TIER": "fast"}),
    "plainref-fast": ("hp6merge8-ref", {"HP_TIER": "fast"}),
}
HOSTILE = {"HP_MERGE8": "0", "HP_BITMIX": "0", "HP_BITMIX_ONLY": "0",
           "HP_BITMIX_CFG": "9,9", "HP_BITMIX_MASK": "0",
           "HP_BITMIX_FORCE": "1", "HP_BITMIX_TRIALS": "1",
           "HP_BITMIX_STATS": "1", "HP_TIER": "edit", "HP_CAND": "none",
           "HP_PIXBIT": "0", "HP_MIXG": "0", "HP_JLM": "0"}

def clean_env(extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(extra); return env

def run_rusage(argv, inp, env):
    rin, win = os.pipe(); rout, wout = os.pipe(); rerr, werr = os.pipe()
    t0 = time.time()
    pid = os.fork()
    if pid == 0:
        os.dup2(rin, 0); os.dup2(wout, 1); os.dup2(werr, 2)
        for fd in (rin, win, rout, wout, rerr, werr):
            try: os.close(fd)
            except OSError: pass
        os.execve(argv[0], argv, env)
        os._exit(127)
    os.close(rin); os.close(wout); os.close(werr)
    def feed():
        try:
            mv = memoryview(inp)
            while mv:
                k = os.write(win, mv[:1 << 20]); mv = mv[k:]
        except BrokenPipeError:
            pass
        os.close(win)
    th = threading.Thread(target=feed); th.start()
    out = b""; err = b""
    fds = {rout: "out", rerr: "err"}
    while fds:
        r, _, _ = select.select(list(fds), [], [])
        for fd in r:
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                os.close(fd); del fds[fd]
            elif fds[fd] == "out": out += chunk
            else: err += chunk
    th.join()
    _, status, ru = os.wait4(pid, 0)
    return (os.waitstatus_to_exitcode(status), out, err, time.time() - t0,
            ru.ru_utime + ru.ru_stime, ru.ru_maxrss)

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
    rc, out, err, wall, cpu, rss = run_rusage(
        [os.path.join(BASE, binary), "e", str(w), str(h)], rgba, env)
    row = {"item": name, "variant": varspec, "w": w, "h": h,
           "size": len(out), "hdr3": out[3] if len(out) > 3 else -1,
           "file_sha": hashlib.sha256(out).hexdigest()[:16] if out else None,
           "enc_wall": round(wall, 3), "enc_cpu": round(cpu, 3),
           "maxrss_kb": rss, "rc": rc,
           "log": [l for l in err.decode(errors="replace").splitlines()
                   if "bitmix" in l or "chosen" in l]}
    if rc == 0 and out:
        rc2, dec, err2, dwall, dcpu, drss = run_rusage(
            [os.path.join(BASE, binary), "d"], out, clean_env(HOSTILE))
        row.update(dec_wall=round(dwall, 3), dec_cpu=round(dcpu, 3),
                   dec_maxrss_kb=drss, dec_rc=rc2,
                   dec_mbs=round(len(rgba) / max(dcpu, 1e-9) / 1e6, 2),
                   pass_=rc2 == 0 and hashlib.sha256(dec).hexdigest() == sha)
        row["pass"] = row.pop("pass_")
    else:
        row["pass"] = False
    print(json.dumps(row), flush=True)
    return row

if __name__ == "__main__":
    variants = sys.argv[1].split(",")
    items = sys.argv[2].split(",")
    jobs = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    out = sys.argv[4] if len(sys.argv) > 4 else None
    tasks = [(i, v) for v in variants for i in items]
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        rows = list(ex.map(one, tasks))
    if out:
        with open(os.path.join(BASE, out), "a") as f:
            for r in rows: f.write(json.dumps(r) + "\n")
    print("PASS", sum(r["pass"] for r in rows), "/", len(rows))
