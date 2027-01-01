#!/usr/bin/env python3
"""Holes2 compat: no-HOLES2 byte-identical merge11; holes2x
hostile decode; truncation/bitflip clean reject; edge sizes.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib, subprocess
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
def load(name):
    if name in META:
        w, h = META[name]
        return w, h, open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
    return flatcorpus.load(name)
def clean(extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(extra); return env
def run(binary, args, inp, env):
    p = subprocess.run([binary] + args, input=inp, capture_output=True, env=env)
    return p.returncode, p.stdout, p.stderr
NEW = os.path.join(BASE, "hp6holes2")
REF = os.path.join(HP, "work-merge11/hp6merge11")
HOSTILE = clean({"HP_MERGE11": "0", "HP_HOLES2": "0", "HP_BITMIX_CFG": "9,9,9",
                 "HP_TIER": "edit", "HP_BSH": "5", "HP_CAND": "none"})
ok = tot = 0
def check(name, cond):
    global ok, tot; tot += 1; ok += bool(cond)
    print(("PASS" if cond else "FAIL"), name, flush=True)
for item in ("flat-shapes", "cathedral-nave-helix", "flat-art-13"):
    w, h, rgba = load(item)
    for tier in ("archive", "fast"):
        env = clean({"HP_TIER": tier, "HP_MERGE11": "1"})
        rc1, out1, _ = run(REF, ["e", str(w), str(h)], rgba, env)
        rc2, out2, _ = run(NEW, ["e", str(w), str(h)], rgba, env)
        check(f"merge11-identical {item} {tier} size={len(out2)}",
              rc1 == rc2 == 0 and out1 == out2)
    # holes2x encode + hostile decode
    env = clean({"HP_TIER": "archive", "HP_MERGE11": "1", "HP_HOLES2": "2"})
    rc, out, err = run(NEW, ["e", str(w), str(h)], rgba, env)
    rc2, dec, _ = run(NEW, ["d"], out, HOSTILE)
    check(f"holes2x hostile {item} size={len(out)} hdr={out[3] if out else -1}",
          rc == rc2 == 0 and hashlib.sha256(dec).digest() == hashlib.sha256(rgba).digest())
    if item == "cathedral-nave-helix":
        for name, bad in (("trunc-half", out[:len(out)//2]),
                          ("trunc-20", out[:20]), ("trunc-9", out[:9]),
                          ("bitflip", out[:100] + bytes([out[100] ^ 0xFF]) + out[101:])):
            rc3, dec3, _ = run(NEW, ["d"], bad, HOSTILE)
            check(f"reject {name} rc={rc3}", rc3 != 0 or dec3 != rgba)
# edge sizes, forced cfg10 trials via bitmix-only
for (w, h) in ((1, 1), (64, 1), (1, 64), (16, 16), (37, 23)):
    rgba = bytes(((i * 37 + (i >> 3)) & 255) for i in range(w * h * 4))
    for cfg in ("1,15,255,0,9,224,42,239,40,18", "13,15,255,64,73,194,42,255,241,27",
                "1,15,255,0,9,224,42,239,40,19", "13,15,255,0,201,66,42,239,241,27"):
        env = clean({"HP_BITMIX_ONLY": "1", "HP_BITMIX3": "1", "HP_BITMIX_CFG": cfg})
        rc, out, _ = run(NEW, ["e", str(w), str(h)], rgba, env)
        rc2, dec, _ = run(NEW, ["d"], out, HOSTILE)
        check(f"edge {w}x{h} cfg10={cfg.rsplit(',',1)[1]} size={len(out)}",
              rc == rc2 == 0 and dec == rgba)
print(f"compat {ok}/{tot}")
sys.exit(0 if ok == tot else 1)
