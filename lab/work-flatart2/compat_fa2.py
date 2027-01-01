#!/usr/bin/env python3
"""Flatart2 compat: (1) merge11 harness decoder reads fa2 hdr32
forced-trial files hostile-env SHA-exact; (2) hp6fa2 plain /
merge10 / merge11-fast byte-identical to hp6merge11 on small items;
(3) hp6fa2 host archive flat-shapes = merge11 206 hostile-exact.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, hashlib
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import bench

def run(binary, args, inp, env):
    rc, out, err, wall, cpu, rss = bench.run_rusage(
        [os.path.join(BASE, binary)] + args, inp, bench.clean_env(env))
    return rc, out, err, cpu

fails = 0
def check(name, ok, extra=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name, extra, flush=True)
    if not ok: fails += 1

# 1: fa2 forced trials -> merge11 decoder
for item, cfg in [("flat-shapes", "2,11,253,0,9,64,36,255,104,255"),
                  ("cathedral-nave-helix", "13,15,255,64,73,194,42,255,241,3"),
                  ("flat-shapes", "15,15,255,0,201,66,42,239,241,3")]:
    w, h, rgba = bench.load(item)
    rc, out, err, cpu = run("bmhfa2", ["e", str(w), str(h)], rgba,
                            {"HP_BITMIX_CFG": cfg})
    rc2, dec, derr, dcpu = run("bmh11", ["d"], out, bench.HOSTILE)
    check(f"merge11-dec {item} cfg{cfg}", rc == 0 and rc2 == 0 and
          hashlib.sha256(dec).hexdigest() == hashlib.sha256(rgba).hexdigest(),
          f"size={len(out)} hdr3={out[3] if out else -1}")

# 2: byte-identical non-archive paths
for item in ["flat-shapes", "cathedral-nave-helix"]:
    w, h, rgba = bench.load(item)
    for label, env in [("plain-fast", {"HP_TIER": "fast"}),
                       ("merge10-fast", {"HP_TIER": "fast", "HP_MERGE10": "1"}),
                       ("merge11-fast", {"HP_TIER": "fast", "HP_MERGE11": "1"}),
                       ("merge10-archive-gated", {"HP_TIER": "archive", "HP_MERGE10": "1"})]:
        if label == "merge10-archive-gated" and item != "flat-shapes":
            continue
        rc1, o1, _, _ = run("hp6merge11", ["e", str(w), str(h)], rgba, env)
        rc2, o2, _, _ = run("hp6fa2", ["e", str(w), str(h)], rgba, env)
        check(f"byte-ident {item} {label}", rc1 == 0 and rc2 == 0 and o1 == o2,
              f"size={len(o1)}/{len(o2)}")

# 3: host archive spot check
w, h, rgba = bench.load("flat-shapes")
rc, out, err, cpu = run("hp6fa2", ["e", str(w), str(h)], rgba,
                        {"HP_TIER": "archive", "HP_MERGE11": "1"})
rc2, dec, derr, dcpu = run("hp6fa2", ["d"], out, bench.HOSTILE)
check("host-archive flat-shapes", rc == 0 and rc2 == 0 and len(out) == 206
      and hashlib.sha256(dec).hexdigest() == hashlib.sha256(rgba).hexdigest(),
      f"size={len(out)} hdr3={out[3] if out else -1} enc_cpu={cpu:.1f} dec_cpu={dcpu:.2f}")
print("fails", fails)
sys.exit(1 if fails else 0)
