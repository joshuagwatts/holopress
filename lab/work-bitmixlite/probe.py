#!/usr/bin/env python3
"""Bitmix-lite probe: isolation encode/decode via ./bmh harness.
Usage: probe.py items cfglabel=cfg[:mask] [...]
cfg = HP_BITMIX_CFG 10-tuple; mask = HP_BITMIX_MASK (int, base-32 models).
Per-child rusage CPU, SHA-256 exact decode. Creator: Joshua Garrett Watts.
"""
import os, sys, json, hashlib, time, threading, select
from concurrent.futures import ThreadPoolExecutor
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
FAST = {r["item"]: r for r in
        (json.loads(l) for l in open(os.path.join(HP, "work-merge11/fast.jsonl")))}

def load(name):
    if name in META:
        w, h = META[name]
        rgba = open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
        assert len(rgba) == w * h * 4, name
        return w, h, rgba
    return flatcorpus.load(name)

def run_rusage(argv, inp, env):
    rin, win = os.pipe(); rout, wout = os.pipe(); rerr, werr = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.dup2(rin, 0); os.dup2(wout, 1); os.dup2(werr, 2)
        for fd in (rin, win, rout, wout, rerr, werr): os.close(fd)
        os.execve(argv[0], argv, env)
    for fd in (rin, wout, werr): os.close(fd)
    out, err = [], []
    def feed():
        try:
            mv = memoryview(inp)
            while mv:
                k = os.write(win, mv[:1 << 20]); mv = mv[k:]
        except BrokenPipeError: pass
        os.close(win)
    t = threading.Thread(target=feed); t.start()
    fds = {rout: out, rerr: err}
    while fds:
        r, _, _ = select.select(list(fds), [], [], 600)
        if not r: break
        for fd in r:
            b = os.read(fd, 1 << 20)
            if b: fds[fd].append(b)
            else: del fds[fd]; os.close(fd)
    t.join()
    _, status, ru = os.wait4(pid, 0)
    return (os.waitstatus_to_exitcode(status), b"".join(out),
            b"".join(err).decode(errors="replace"),
            ru.ru_utime + ru.ru_stime, ru.ru_maxrss)

def clean_env(extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(extra); return env

def one(job):
    item, label, cfg, mask = job
    w, h, rgba = load(item)
    extra = {"HP_BITMIX_CFG": cfg}
    if label.endswith("!"): extra["HP_BITMIX_LITE"] = "1"
    if mask is not None: extra["HP_BITMIX_MASK"] = str(mask)
    rc, out, err, ecpu, rss = run_rusage(
        [os.path.join(BASE, "bmh"), "e", str(w), str(h)], rgba, clean_env(extra))
    if rc != 0 or not out:
        return dict(item=item, label=label, cfg=cfg, mask=mask, size=0,
                    enc_cpu=ecpu, dec_cpu=0, ok=False, err=err[-200:])
    rc2, dec, err2, dcpu, _ = run_rusage(
        [os.path.join(BASE, "bmh"), "d"], out, clean_env({}))
    ok = rc2 == 0 and hashlib.sha256(dec).digest() == hashlib.sha256(rgba).digest()
    return dict(item=item, label=label, cfg=cfg, mask=mask, w=w, h=h,
                size=len(out), enc_cpu=round(ecpu, 3), dec_cpu=round(dcpu, 3),
                maxrss_kb=rss, ok=ok, hdr3=out[3])

if __name__ == "__main__":
    items = sys.argv[1].split(",")
    jobs = []
    for spec in sys.argv[2:]:
        label, rest = spec.split("=", 1)
        if ":" in rest: cfg, mask = rest.rsplit(":", 1); mask = int(mask, 0)
        else: cfg, mask = rest, None
        for it in items: jobs.append((it, label, cfg, mask))
    with ThreadPoolExecutor(max_workers=3) as ex:
        rows = list(ex.map(one, jobs))
    for r in rows:
        f = FAST.get(r["item"], {})
        print(f"{r['label']:14} {r['item']:26} size={r['size']:8} "
              f"fast={f.get('size',0):8} d%={100*(r['size']-f.get('size',1))/f.get('size',1):+7.2f} "
              f"enc={r['enc_cpu']:7.2f} dec={r['dec_cpu']:6.2f} "
              f"dec_uspx={1e6*r['dec_cpu']/(r.get('w',1)*r.get('h',1)):6.2f} ok={r['ok']}")
        print(json.dumps(r), file=open(os.path.join(BASE, "probe.jsonl"), "a"))
