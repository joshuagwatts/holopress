#!/usr/bin/env python3
"""Scout2 bench: per-child user+sys CPU via wait4 rusage (contention-
robust vs wall), hash-exact decode under hostile env.
Usage: bench_scout.py variants items [jobs] [out.jsonl]
Variants: name=binary:ENV=VAL,ENV=VAL  separated by |
  e.g. "base-fast=hp6base:HP_MERGE4=1,HP_TIER=fast|scout-fast=hp6scout:HP_MERGE4=1,HP_TIER=fast,HP_SCOUT2=1"
Items: all | archive | comma list. Corpus = merge4 bench set (34 fast / 32 archive)."""
import os, sys, json, hashlib, time
from concurrent.futures import ThreadPoolExecutor
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
ALL = list(META.keys()) + [n for n, _ in flatcorpus.ITEMS if n not in META]
ARCHIVE = open(os.path.join(HP, "work-merge3/archive-items.txt")).read().strip().split(",")

def load(name):
    if name in META:
        w, h = META[name]
        rgba = open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
        assert len(rgba) == w * h * 4, name
        return w, h, rgba
    return flatcorpus.load(name)

HOSTILE = {"HP_MERGE3": "0", "HP_MERGE4": "0", "HP_COMBINE": "0",
           "HP_CASC_CFG": "9,9,9", "HP_VS2_CFG": "9,9,9", "HP_GCTX": "7",
           "HP_FLAT2_ONLY": "20", "HP_JCASC": "0", "HP_CASCGCTX": "0",
           "HP_TILEGATE": "0", "HP_PHOTO": "0", "HP_PHOTO_CFG": "9,9,9",
           "HP_FLATDP_OFF": "1", "HP_CAND": "none", "HP_TIER": "edit",
           "HP_SCOUT2": "0", "HP_PROFILE": "0"}

def clean_env(extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(extra); return env

def run_rusage(argv, inp, env):
    """fork/exec with pipes; return rc,out,err,wall,user,sys,maxrss_kb"""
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
    # write input in thread to avoid pipe deadlock on big stdout
    import threading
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
    # drain both
    import select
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
    wall = time.time() - t0
    rc = os.waitstatus_to_exitcode(status)
    return rc, out, err, wall, ru.ru_utime, ru.ru_stime, ru.ru_maxrss

def parse_variant(spec):
    name, _, rest = spec.partition("=")
    binary, _, envs = rest.partition(":")
    env = {}
    for kv in envs.split(","):
        if "=" in kv:
            k, v = kv.split("=", 1); env[k] = v
    return name, binary, env

def one(task):
    name, spec = task
    vname, binary, venv = parse_variant(spec)
    w, h, rgba = load(name)
    sha = hashlib.sha256(rgba).hexdigest()
    rc, out, err, wall, user, sysc, rss = run_rusage(
        [os.path.join(BASE, binary), "e", str(w), str(h)], rgba, clean_env(venv))
    row = {"item": name, "variant": vname, "w": w, "h": h, "size": len(out),
           "hdr3": out[3] if len(out) > 3 else -1,
           "file_sha": hashlib.sha256(out).hexdigest()[:16] if out else None,
           "enc_wall": round(wall, 3), "enc_user": round(user, 3),
           "enc_sys": round(sysc, 3), "enc_cpu": round(user + sysc, 3),
           "maxrss_kb": rss, "rc": rc,
           "log": [l for l in err.decode(errors="replace").splitlines()
                   if l.startswith(("cand", "chosen", "prof", "modes",
                                    "d-candidates", "img3", " flat2",
                                    "tilegate scout", "scout2"))]}
    if rc != 0 or not out:
        row["pass"] = False; row["err"] = err.decode(errors="replace")[-500:]
        return row
    rc2, dec, derr, dwall, duser, dsys, _ = run_rusage(
        [os.path.join(BASE, binary), "d"], out, clean_env(HOSTILE))
    row["dec_wall"] = round(dwall, 3); row["dec_cpu"] = round(duser + dsys, 3)
    row["pass"] = rc2 == 0 and hashlib.sha256(dec).hexdigest() == sha
    if not row["pass"]:
        row["err"] = derr.decode(errors="replace")[-500:]
    return row

if __name__ == "__main__":
    variants = sys.argv[1].split("|")
    items = ALL if sys.argv[2] == "all" else ARCHIVE if sys.argv[2] == "archive" else sys.argv[2].split(",")
    jobs = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    outname = sys.argv[4] if len(sys.argv) > 4 else "results-scout.jsonl"
    tasks = [(i, v) for v in variants for i in items]
    rows = []
    outf = open(os.path.join(BASE, outname), "a")
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for row in ex.map(one, tasks):
            rows.append(row)
            outf.write(json.dumps(row) + "\n"); outf.flush()
            print(row["variant"], row["item"], row["size"], "hdr", row["hdr3"],
                  "PASS" if row["pass"] else "FAIL",
                  "cpu", row["enc_cpu"], "wall", row["enc_wall"], flush=True)
    outf.close()
    print("rows", len(rows), "pass", sum(r["pass"] for r in rows))
    for v in variants:
        vn = parse_variant(v)[0]
        rs = [r for r in rows if r["variant"] == vn]
        print(vn, "items", len(rs), "size", sum(r["size"] for r in rs),
              "enc_cpu", round(sum(r["enc_cpu"] for r in rs), 2),
              "enc_wall_sum", round(sum(r["enc_wall"] for r in rs), 2),
              "pass", sum(r["pass"] for r in rs))
