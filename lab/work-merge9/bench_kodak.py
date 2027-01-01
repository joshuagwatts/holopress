#!/usr/bin/env python3
"""Merge9 Kodak bench (enc/dec CPU = per-child rusage). Kodak images read in place from ../work-kodak/kodak
(NOT copied/redistributed). Split: tune=odd kodim, held=even kodim.
Usage: bench.py <out.jsonl> <jobs> <variant>... -- <item>...
Variant: name=binary:args:env,env  e.g.
  m6fast=hp6merge6-ref::HP_MERGE6=1,HP_TIER=fast
  photo1=hp6kodak2:--only-photo:HP_TIER=fast,HP_PHOTO_CFG=1+8+1+3
('+' in env values becomes ','; args separated by '+')
Items: tune|held|kodak|guard|comma-list
Every row: encode, hostile-env decode, SHA-256 exact RGBA check.
Skip-done by (item,variant) in out file."""
import os, sys, json, hashlib, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
TUNE = [f"kodim{i:02d}" for i in range(1, 25, 2)]
HELD = [f"kodim{i:02d}" for i in range(2, 25, 2)]
GUARD = ["footage-1-crop512", "footage-3-crop512", "alpha-photo",
         "photo-ish", "cathedral-nave-mirror", "cathedral-nave-helix",
         "alpha-1", "flat-shapes", "gradient", "screenshot-1",
         "flat-art-1", "noise"]
HOSTILE = {"HP_MERGE3": "0", "HP_MERGE4": "0", "HP_MERGE5": "0",
           "HP_MERGE6": "0", "HP_MERGE7": "0", "HP_ESCMIX": "0",
           "HP_LONGMATCH": "0", "HP_CPUGATE": "1", "HP_ESC_PROFILE": "49",
           "HP_KODAK2": "0", "HP_PHOTO": "0",
           "HP_PHOTO_CFG": "9,9,9", "HP_FITPRED": "0",
           "HP_FITPRED_CFG": "9,9,9", "HP_CATH": "0", "HP_CATH_CFG": "9,9,9",
           "HP_MIXG": "0", "HP_SEARCH": "0", "HP_CAND": "none",
           "HP_TIER": "edit", "HP_SCOUT2": "3", "HP_LANES": "8",
           "HP_GMIX": "1", "HP_PHOTO_PASSES": "1", "HP_PHOTO_SPLIT": "0",
           "HP_MERGE8": "0", "HP_JLM": "0", "HP_JLM_FORCE": "1",
           "HP_ONLY_JLM": "1", "HP_PIXBIT": "0", "HP_PIXBIT_FORCE": "1",
           "HP_PIXBIT_CFG": "0", "HP_HOLES": "0", "HP_HOLES_FORCE": "1",
           "HP_KODAK3": "0", "HP_KODAK3_EXT": "127",
           "HP_CAND": "jlm,holes", "HP_MERGE9": "0",
           "HP_HOSTCOST": "0", "HP_HOSTCOST_FORCE": "1",
           "HP_KODAK4": "0", "HP_PIXBIT2": "0", "HP_JLM2": "0",
           "HP_PATTERN_CTX": "0", "HP_PATTERN_VAR": "3",
           "HP_PATTERN_BASIS": "0", "HP_PB_FORCE": "1"}

def load(name):
    if name.startswith("kodim"):
        im = Image.open(os.path.join(HP, "work-kodak/kodak", name + ".png")).convert("RGBA")
        return im.size[0], im.size[1], im.tobytes()
    if name in META:
        w, h = META[name]
        rgba = open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
        assert len(rgba) == w * h * 4, name
        return w, h, rgba
    return flatcorpus.load(name)

def clean(extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(extra); return env

import threading, select
class R: pass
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
        rdy, _, _ = select.select(list(fds), [], [])
        for fd in rdy:
            chunk = os.read(fd, 1 << 20)
            if not chunk: os.close(fd); del fds[fd]
            elif fds[fd] == "out": out += chunk
            else: err += chunk
    th.join(); _, status, ru = os.wait4(pid, 0)
    r = R(); r.stdout = out; r.stderr = err
    r.returncode = os.waitstatus_to_exitcode(status)
    r.cpu = round(ru.ru_utime + ru.ru_stime, 3); r.maxrss_kb = ru.ru_maxrss
    return r, round(time.time() - t0, 3)

def parse_variant(spec):
    name, rest = spec.split("=", 1)
    binary, args, envs = rest.split(":", 2)
    env = {}
    for kv in envs.split(","):
        if "=" in kv:
            k, v = kv.split("=", 1); env[k] = v.replace("+", ",")
    return name, binary, [a for a in args.split("+") if a], env

def one(task):
    item, spec = task
    name, binary, args, env = parse_variant(spec)
    w, h, rgba = load(item)
    sha = hashlib.sha256(rgba).hexdigest()
    r, te = run([os.path.join(BASE, binary), "e", str(w), str(h)] + args,
                rgba, clean(env))
    row = {"item": item, "variant": name, "spec": spec, "w": w, "h": h,
           "bytes": len(r.stdout), "hdr3": r.stdout[3] if len(r.stdout) > 3 else -1,
           "enc_wall": te, "enc_cpu": r.cpu, "maxrss_kb": r.maxrss_kb,
           "file_sha": hashlib.sha256(r.stdout).hexdigest()[:16] if r.stdout else None,
           "rc": r.returncode,
           "log": [l for l in r.stderr.decode(errors="replace").splitlines()
                   if l.startswith(("cand", "chosen", "only-", "scout2", "search"))][-60:]}
    if r.returncode == 0 and r.stdout:
        r2, td = run([os.path.join(BASE, binary), "d"], r.stdout, clean(HOSTILE))
        row["dec_wall"] = td; row["dec_cpu"] = r2.cpu
        row["pass"] = r2.returncode == 0 and hashlib.sha256(r2.stdout).hexdigest() == sha
        if not row["pass"]:
            row["err"] = r2.stderr.decode(errors="replace")[-300:]
    else:
        row["pass"] = False
        row["err"] = r.stderr.decode(errors="replace")[-300:]
    print(item, name, row["bytes"], "hdr", row["hdr3"],
          "PASS" if row["pass"] else "FAIL", te, flush=True)
    return row

if __name__ == "__main__":
    out, jobs = sys.argv[1], int(sys.argv[2])
    sep = sys.argv.index("--")
    variants, itemspec = sys.argv[3:sep], sys.argv[sep + 1:]
    items = []
    for s in itemspec:
        if s == "tune": items += TUNE
        elif s == "held": items += HELD
        elif s == "kodak": items += TUNE + HELD
        elif s == "guard": items += GUARD
        else: items += s.split(",")
    done = set()
    p = os.path.join(BASE, out)
    if os.path.exists(p):
        for l in open(p):
            r = json.loads(l); done.add((r["item"], r["variant"]))
    tasks = [(i, v) for v in variants for i in items
             if (i, v.split("=")[0]) not in done]
    print("tasks", len(tasks), "skipped", len(done), flush=True)
    with open(p, "a") as f, ThreadPoolExecutor(max_workers=jobs) as ex:
        for row in ex.map(one, tasks):
            f.write(json.dumps(row) + "\n"); f.flush()
    print("DONE", out)
