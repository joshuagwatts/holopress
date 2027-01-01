#!/usr/bin/env python3
"""Holes3 compat: holes3-off byte-identity vs merge12 ref
(plain/merge11/merge12, fast+archive spot), hdr35 forced trials
hostile-exact in holes3 decoder, merge12 decoder clean-rejects
hdr34/hdr35, trunc/bitflip no-crash, edge sizes under winning
cfgs. Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, hashlib, random
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import bench

def run(binary, args, inp, env):
    rc, out, err, wall, cpu, rss = bench.run_rusage(
        [os.path.join(BASE, binary)] + args, inp, bench.clean_env(env))
    return rc, out, err, cpu

fails = 0; total = 0
def check(name, ok, extra=""):
    global fails, total
    total += 1
    print(("PASS " if ok else "FAIL ") + name, extra, flush=True)
    if not ok: fails += 1

sha = lambda b: hashlib.sha256(b).hexdigest()

# 1: byte-identity holes3 binary (holes3 off) vs merge12 ref
for item in ("flat-shapes", "cathedral-nave-helix"):
    w, h, rgba = bench.load(item)
    for label, env in (("plain-fast", {"HP_TIER": "fast"}),
                       ("merge11-fast", {"HP_TIER": "fast", "HP_MERGE11": "1"}),
                       ("merge12-fast", {"HP_TIER": "fast", "HP_MERGE12": "1"}),
                       ("merge12-archive", {"HP_TIER": "archive",
                                            "HP_MERGE12": "1"}),
                       ("holes3off-archive", {"HP_TIER": "archive",
                                              "HP_MERGE12": "1",
                                              "HP_HOLES3": "0"})):
        rc1, o1, _, _ = run("hp6holes3", ["e", str(w), str(h)], rgba, env)
        rc2, o2, _, _ = run("hp6merge12-ref", ["e", str(w), str(h)], rgba, env)
        check(f"byte-ident {item} {label}",
              rc1 == 0 and rc2 == 0 and o1 == o2, f"{len(o1)} vs {len(o2)}")

# 2: hdr35 winning trials forced: hostile exact + merge12 reject
TRIALS = (("screenshot-1", "0,207,255,0,9,160,42,143,40,18,1,10", 240918),
          ("cathedral-nave-helix",
           "13,15,191,64,73,226,42,155,241,31,61,11", 55054),
          ("flat-art-1", "2,15,253,0,9,64,36,159,248,191,29,7", 312700))
for item, cfg, expect in TRIALS:
    w, h, rgba = bench.load(item)
    rc, out, _, _ = run("bmh3", ["e", str(w), str(h)], rgba,
                        {"HP_BITMIX_CFG": cfg})
    check(f"hdr35 forced {item} size", rc == 0 and out[3] == 35
          and len(out) == expect, f"hdr{out[3] if out else '?'} {len(out)}")
    rc2, dec, _, _ = run("bmh3", ["d"], out, bench.HOSTILE)
    check(f"hdr35 hostile exact {item}",
          rc2 == 0 and sha(dec) == sha(rgba))
    rc3, dec3, _, _ = run("bmh-ref", ["d"], out, bench.HOSTILE)
    check(f"merge12 clean-reject hdr35 {item}", rc3 != 0,
          f"rc={rc3} outlen={len(dec3)}")

# hdr34 (cfg11 only) merge12 clean-reject
w, h, rgba = bench.load("cathedral-nave-helix")
rc, out, _, _ = run("bmh3", ["e", str(w), str(h)], rgba,
                    {"HP_BITMIX_CFG":
                     "13,15,191,64,73,226,42,155,241,31,61"})
check("hdr34 forced helix", rc == 0 and out[3] == 34, f"{len(out)}")
rc2, dec, _, _ = run("bmh3", ["d"], out, bench.HOSTILE)
check("hdr34 hostile exact", rc2 == 0 and sha(dec) == sha(rgba))
rc3, _, _, _ = run("bmh-ref", ["d"], out, bench.HOSTILE)
check("merge12 clean-reject hdr34", rc3 != 0, f"rc={rc3}")

# 3: truncations / bitflips of hdr35 file: no crash (rc 0/1 only)
random.seed(7); bad = 0
for trial in range(80):
    b = bytearray(out)
    if trial % 2 == 0:
        b = b[:random.randint(9, len(b))]
    else:
        for _ in range(random.randint(1, 4)):
            b[random.randint(9, min(40, len(b) - 1))] = random.randint(0, 255)
    rcx, _, _, _ = run("bmh3", ["d"], bytes(b), bench.HOSTILE)
    if rcx not in (0, 1):
        bad += 1; print("BAD", trial, rcx)
check("hdr35 trunc/bitflip no-crash 80", bad == 0, f"bad={bad}")

# 4: edge sizes under winning cfg (synthetic)
import struct
for (w, h) in ((1, 1), (2, 2), (3, 1), (1, 7), (17, 13), (64, 64)):
    px = bytearray()
    for y in range(h):
        for x in range(w):
            px += bytes(((x * 37 + y * 11) & 255, (x * 3 + y * 53) & 255,
                         (x * 91 + y * 7) & 255, 255))
    rc, out, _, _ = run("bmh3", ["e", str(w), str(h)], bytes(px),
                        {"HP_BITMIX_CFG":
                         "2,15,253,0,9,64,36,159,248,191,29,7"})
    rc2, dec, _, _ = run("bmh3", ["d"], out, bench.HOSTILE)
    check(f"edge {w}x{h} hdr35 exact",
          rc == 0 and rc2 == 0 and sha(dec) == sha(bytes(px)),
          f"size={len(out)}")

print(f"compat3 {total - fails}/{total} pass")
sys.exit(1 if fails else 0)
