#!/usr/bin/env python3
"""Synthfeat corpus bench: per-child user+sys CPU via wait4 rusage
(contention-robust vs wall), SHA-256 exact RGBA decode under hostile
env. Usage: bench.py variants items [jobs] [out.jsonl]
Variants: merge11-{tier} = hp6merge11 HP_MERGE11=1; merge10-{tier}
= hp6merge10-ref HP_MERGE10=1; merge10only-{tier} = hp6merge11
HP_MERGE10=1 (must byte-match merge10); plain/plainref likewise.
Items: all (34 fast set) | archive (32) | comma list.
Corpus: ../work-cjxl2/corpus/*.rgba + ../work-flat2/corpus.py.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib, time, threading, select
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

VARIANTS = {}
for tier in ("fast", "archive", "edit"):
    VARIANTS[f"merge10-{tier}"] = ("hp6merge10-ref", {"HP_TIER": tier, "HP_MERGE10": "1"})
    VARIANTS[f"merge11-{tier}"] = ("hp6merge13", {"HP_TIER": tier, "HP_MERGE11": "1"})
    VARIANTS[f"bitmix3-{tier}"] = ("hp6merge13", {"HP_TIER": tier, "HP_MERGE10": "1", "HP_BITMIX3": "1"})
    VARIANTS[f"merge10only-{tier}"] = ("hp6merge13", {"HP_TIER": tier, "HP_MERGE10": "1"})
    VARIANTS[f"plain-{tier}"] = ("hp6merge13", {"HP_TIER": tier})
    VARIANTS[f"plainref-{tier}"] = ("hp6merge10-ref", {"HP_TIER": tier})
    VARIANTS[f"lite-{tier}"] = ("hp6merge13", {"HP_TIER": tier, "HP_MERGE11": "1", "HP_BITMIXLITE": "1"})
    VARIANTS[f"merge12-{tier}"] = ("hp6merge13", {"HP_TIER": tier, "HP_MERGE12": "1"})
    VARIANTS[f"merge11ref-{tier}"] = ("hp6merge11-ref", {"HP_TIER": tier, "HP_MERGE11": "1"})
    VARIANTS[f"merge15-{tier}"] = ("hp6merge15", {"HP_TIER": tier, "HP_MERGE15": "1"})
    VARIANTS[f"synthfeat-{tier}"] = ("hp6merge16sn", {"HP_TIER": tier, "HP_SYNTHFEAT": "1"})
    VARIANTS[f"n4n10-{tier}"] = ("hp6merge16sn", {"HP_TIER": tier, "HP_N4N10": "3"})
    VARIANTS[f"merge16sn-{tier}"] = ("hp6merge16sn", {"HP_TIER": tier, "HP_MERGE16SN": "1"})
    VARIANTS[f"merge15new-{tier}"] = ("hp6merge16sn", {"HP_TIER": tier, "HP_MERGE15": "1"})
    VARIANTS[f"merge15ref-{tier}"] = ("hp6merge15-ref", {"HP_TIER": tier, "HP_MERGE15": "1"})
    VARIANTS[f"tempgen-{tier}"] = ("hp6merge15", {"HP_TIER": tier, "HP_TEMPGEN": "1"})
    VARIANTS[f"merge14-{tier}"] = ("hp6merge15", {"HP_TIER": tier, "HP_MERGE14": "1"})
    VARIANTS[f"merge14ref-{tier}"] = ("hp6merge14-ref", {"HP_TIER": tier, "HP_MERGE14": "1"})
    VARIANTS[f"merge13-{tier}"] = ("hp6merge15", {"HP_TIER": tier, "HP_MERGE13": "1"})
    VARIANTS[f"flatclose-{tier}"] = ("hp6merge15", {"HP_TIER": tier, "HP_FLATCLOSE": "1"})
    VARIANTS[f"flatcloseref-{tier}"] = ("hp6flatclose-ref", {"HP_TIER": tier, "HP_FLATCLOSE": "1"})
    VARIANTS[f"plain15-{tier}"] = ("hp6merge15", {"HP_TIER": tier})
    VARIANTS[f"plain14-{tier}"] = ("hp6merge15", {"HP_TIER": tier})
    VARIANTS[f"plainref-{tier}"] = ("hp6flatclose-ref", {"HP_TIER": tier})
    VARIANTS[f"merge13ref-{tier}"] = ("hp6merge13-ref", {"HP_TIER": tier, "HP_MERGE13": "1"})
    VARIANTS[f"holes3-{tier}"] = ("hp6merge13", {"HP_TIER": tier, "HP_HOLES3": "1"})
    VARIANTS[f"holes3ref-{tier}"] = ("hp6holes3-ref", {"HP_TIER": tier, "HP_HOLES3": "1"})
    VARIANTS[f"merge12ref-{tier}"] = ("hp6merge12-ref", {"HP_TIER": tier, "HP_MERGE12": "1"})
    VARIANTS[f"merge12new-{tier}"] = ("hp6merge13", {"HP_TIER": tier, "HP_MERGE12": "1"})
    VARIANTS[f"plainnew-{tier}"] = ("hp6merge13", {"HP_TIER": tier})

HOSTILE = {"HP_MERGE3": "0", "HP_MERGE4": "0", "HP_MERGE5": "0",
           "HP_COMBINE": "0", "HP_CASC_CFG": "9,9,9", "HP_VS2_CFG": "9,9,9",
           "HP_GCTX": "7", "HP_FLAT2_ONLY": "20", "HP_JCASC": "0",
           "HP_CASCGCTX": "0", "HP_TILEGATE": "0", "HP_PHOTO": "0",
           "HP_PHOTO_CFG": "9,9,9", "HP_FLATDP_OFF": "1", "HP_CAND": "none",
           "HP_TIER": "edit", "HP_SCOUT2": "3", "HP_PROFILE": "0",
           "HP_FITPRED": "0", "HP_CATH": "0", "HP_ALPHA2": "0",
           "HP_CATH_CFG": "9,9,9", "HP_FITPRED_CFG": "9,9,9",
           "HP_MERGE6": "0", "HP_MIXG": "0", "HP_MIXG_CFG": "9,9,9",
           "HP_SEARCH": "0", "HP_SEARCH_FORCE_PRED": "19",
           "HP_LANES": "8", "HP_GMIX": "1", "HP_MERGE7": "0",
           "HP_ESCMIX": "0", "HP_LONGMATCH": "0", "HP_KODAK2": "0",
           "HP_CPUGATE": "1", "HP_ESC_PROFILE": "49",
           "HP_LM_CHAIN": "1", "HP_LM_FCHAIN": "1", "HP_LM_GATE": "0",
           "HP_ESCMIX_HOSTS": "cath", "HP_KODAK2_DUMP": "/nonexistent/x",
           "HP_MERGE8": "0", "HP_JLM": "0", "HP_JLM_FORCE": "1",
           "HP_ONLY_JLM": "1", "HP_JLM_DELTA": "1", "HP_PIXBIT": "0",
           "HP_PIXBIT_FORCE": "1", "HP_PIXBIT_CFG": "0",
           "HP_PIXBIT_MASK": "0", "HP_PIXBIT_ONLY": "1",
           "HP_HOLES": "0", "HP_HOLES_FORCE": "1", "HP_KODAK3": "0",
           "HP_KODAK3_EXT": "127", "HP_CAND": "jlm,holes",
           "HP_MERGE9": "0", "HP_MERGE10": "0", "HP_MERGE11": "0", "HP_MERGE12": "0", "HP_MERGE13": "0", "HP_HOLES3": "0", "HP_FLATCLOSE": "0", "HP_MERGE14": "0", "HP_MERGE15": "0", "HP_TEMPGEN": "0", "HP_SYNTHFEAT": "0", "HP_N4N10": "0", "HP_MERGE16SN": "0", "HP_HOLES2": "0", "HP_BITMIXLITE": "0", "HP_BITMIX_LITE": "1", "HP_BITMIX": "0", "HP_BITMIX3": "0", "HP_BITMIX_CFG": "9,9", "HP_BITMIX_ONLY": "1", "HP_BITMIX_FORCE": "1", "HP_HOSTCOST": "0", "HP_HOSTCOST_FORCE": "1",
           "HP_HOSTCOST_CFG": "1:2", "HP_KODAK4": "0",
           "HP_KODAK4_MODE": "3", "HP_PIXBIT2": "0", "HP_JLM2": "0",
           "HP_JLM2_CFG": "7", "HP_PATTERN_CTX": "0",
           "HP_PATTERN_VAR": "3", "HP_PATTERN_BASIS": "0",
           "HP_PB_FORCE": "1", "HP_PB_K": "32", "HP_PB_EXT": "290",
           "HP_BITMIXLITE": "0", "HP_BITMIX_LITE": "1"}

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
           "hdr8": out[8] if len(out) > 8 else -1,
           "file_sha": hashlib.sha256(out).hexdigest()[:16] if out else None,
           "enc_wall": round(wall, 3), "enc_cpu": round(cpu, 3),
           "maxrss_kb": rss, "rc": rc,
           "log": [l for l in err.decode(errors="replace").splitlines()
                   if l.startswith(("cand", "chosen", "prof", "modes", "search trial",
                                    "d-candidates", "img3", " flat2", "cand pattern",
                   "cand hostcost", "cand kodak4",
                                    "tilegate scout", "scout2", "cpugate"))]}
    if rc != 0 or not out:
        row["pass"] = False; row["err"] = err.decode(errors="replace")[-500:]
        return row
    rc2, dec, derr, dwall, dcpu, _ = run_rusage(
        [os.path.join(BASE, binary), "d"], out, clean_env(HOSTILE))
    row["dec_wall"] = round(dwall, 3); row["dec_cpu"] = round(dcpu, 3)
    row["pass"] = rc2 == 0 and hashlib.sha256(dec).hexdigest() == sha
    if not row["pass"]:
        row["err"] = derr.decode(errors="replace")[-500:]
    return row

if __name__ == "__main__":
    variants = sys.argv[1].split("|")
    items = ALL if sys.argv[2] == "all" else ARCHIVE if sys.argv[2] == "archive" else sys.argv[2].split(",")
    jobs = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    outname = sys.argv[4] if len(sys.argv) > 4 else "results.jsonl"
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
        rs = [r for r in rows if r["variant"] == v]
        print(v, "items", len(rs), "size", sum(r["size"] for r in rs),
              "enc_cpu", round(sum(r["enc_cpu"] for r in rs), 2),
              "dec_cpu", round(sum(r.get("dec_cpu", 0) for r in rs), 2),
              "pass", sum(r["pass"] for r in rs))
