#!/usr/bin/env python3
"""Merge16sn compat: hdr37 synth / hdr38 N4N10 renumber /
combined forced-cfg SHA-exact + merge15 clean-reject, cfg14=0
byte-identity vs merge15 harness, invalid cfg rejects,
mutations no crash, host merge15 byte-identity.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, hashlib, random
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import bench as B

def clean(extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(extra); return env

fails = []; total = 0
def check(name, cond):
    global total; total += 1
    print(("PASS " if cond else "FAIL ") + name, flush=True)
    if not cond: fails.append(name)

def run(bin_, args, inp, env):
    return B.run_rusage([os.path.join(BASE, bin_)] + args, inp, clean(env))

w, h, rgba = B.load("cathedral-nave-helix")
sha = hashlib.sha256(rgba).hexdigest()
A = [13,15,255,0,201,66,42,239,241,27,0,59]
C = [13,15,191,64,73,226,42,155,241,31,61,27]
for label, cfg, hdr in [
        ("synth-A9", A + [9, 0], 37), ("synth-C9", C + [9, 0], 37),
        ("synth-A7", A + [7, 0], 37),
        ("n4", A + [0, 1], 38), ("n10", A + [0, 2], 38),
        ("n4n10", A + [0, 3], 38),
        ("combined-A9n4n10", A + [9, 3], 38),
        ("combined-C9n4n10", C + [9, 3], 38),
        ("combined-A7n4n10", A + [7, 3], 38)]:
    rc, out, err, *_ = run("bmh", ["e", str(w), str(h)], rgba,
                           {"HP_BITMIX_CFG": ",".join(map(str, cfg))})
    check(label + " encode hdr", rc == 0 and out and out[3] == hdr)
    rc2, dec, *_ = run("bmh", ["d"], out, B.HOSTILE)
    check(label + " hostile SHA", rc2 == 0 and
          hashlib.sha256(dec).hexdigest() == sha)
    rc3, _, *_ = run("bmhmerge15-ref", ["d"], out, B.HOSTILE)
    check(label + " merge15 clean-reject", rc3 == 1)
    print(" ", label, len(out), flush=True)

# cfg13=cfg14=0 byte-identical vs merge15 harness
rc, out, *_ = run("bmh", ["e", str(w), str(h)], rgba,
                  {"HP_BITMIX_CFG": ",".join(map(str, A + [0, 0]))})
rcr, outr, *_ = run("bmhmerge15-ref", ["e", str(w), str(h)], rgba,
                    {"HP_BITMIX_CFG": ",".join(map(str, A))})
check("cfg13/14=0 byte-identical merge15", rc == rcr == 0 and out == outr)

# invalid cfg13/cfg14 in hdr38 payload reject on decode
for label, cfg in [("cfg14=4", A + [0, 4]), ("cfg13=12+cfg14=3", A + [12, 3])]:
    rc, out, *_ = run("bmh", ["e", str(w), str(h)], rgba,
                      {"HP_BITMIX_CFG": ",".join(map(str, cfg))})
    rc2, dec, *_ = run("bmh", ["d"], out, B.HOSTILE)
    check(label + " decode reject", rc2 == 1)

# mutations/truncations of combined file: no crash (rc 0/1 only)
rc, out, *_ = run("bmh", ["e", str(w), str(h)], rgba,
                  {"HP_BITMIX_CFG": ",".join(map(str, A + [9, 3]))})
rng = random.Random(16)
bad = 0
for i in range(60):
    m = bytearray(out)
    if i % 2:
        m = m[:rng.randrange(9, len(m))]
    else:
        for _ in range(rng.randrange(1, 5)):
            m[rng.randrange(9, len(m))] ^= 1 << rng.randrange(8)
    rc2, dec, *_ = run("bmh", ["d"], bytes(m), B.HOSTILE)
    if rc2 not in (0, 1): bad += 1
check("60 mutations no crash", bad == 0)

# synthetic small sizes combined exact
for (sw, sh, kind) in [(1,1,"flat"),(17,9,"rand"),(64,64,"grad"),(33,65,"alpha")]:
    px = bytearray()
    for y in range(sh):
        for x in range(sw):
            if kind == "flat": px += bytes((10,20,30,255))
            elif kind == "rand": px += bytes((rng.randrange(256),)*3 + (255,))
            elif kind == "grad": px += bytes((x*4 & 255, y*4 & 255, (x+y)*2 & 255, 255))
            else: px += bytes((x*8 & 255, 0, 0, y*4 & 255))
    rc, out, *_ = run("bmh", ["e", str(sw), str(sh)], bytes(px),
                      {"HP_BITMIX_CFG": ",".join(map(str, A + [9, 3]))})
    rc2, dec, *_ = run("bmh", ["d"], out, B.HOSTILE)
    check(f"synth {kind} {sw}x{sh} exact",
          rc == 0 and rc2 == 0 and dec == bytes(px))

# host merge15 byte-identity on flat-shapes archive
w2, h2, rgba2 = B.load("flat-shapes")
rc, out, *_ = run("hp6merge16sn", ["e", str(w2), str(h2)], rgba2,
                  {"HP_TIER": "archive", "HP_MERGE15": "1"})
rcr, outr, *_ = run("hp6merge15-ref", ["e", str(w2), str(h2)], rgba2,
                    {"HP_TIER": "archive", "HP_MERGE15": "1"})
check("host merge15 byte-identical flat-shapes",
      rc == rcr == 0 and out == outr)

print(f"compat {total - len(fails)}/{total} PASS", "fails", fails)
sys.exit(1 if fails else 0)
