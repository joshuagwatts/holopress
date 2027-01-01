#!/usr/bin/env python3
"""Bitmixlite compat: lite-off byte-identity vs merge11 ref
(fast+archive), hdr33 hostile decode, hdr33 clean-reject in
merge11 decoder, trunc/bitflip no-crash, lite edges, archive
isolation sizes unchanged. Creator: Joshua Garrett Watts."""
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
def run(binary, args, inp, env_extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(env_extra)
    r = subprocess.run([os.path.join(BASE, binary)] + args, input=inp,
                       capture_output=True, env=env)
    return r.returncode, r.stdout, r.stderr
checks = []
def check(name, ok, detail=""):
    checks.append(ok); print(("PASS" if ok else "FAIL"), name, detail, flush=True)
HOSTILE = {"HP_MERGE11": "0", "HP_MERGE10": "0", "HP_BITMIX3": "0",
           "HP_BITMIX": "0", "HP_BITMIXLITE": "0", "HP_BITMIX_LITE": "0",
           "HP_BITMIX_ONLY": "1", "HP_BITMIX_CFG": "9,9",
           "HP_TIER": "edit", "HP_CAND": "none", "HP_SCOUT2": "3"}
sha = lambda b: hashlib.sha256(b).hexdigest()

# lite-off byte identity vs merge11 ref, fast + archive isolation
for name in ("flat-shapes", "cathedral-nave-helix", "photo-ish"):
    w, h, rgba = load(name)
    for tier, env in (("plain-fast", {"HP_TIER": "fast"}),
                      ("merge11-fast", {"HP_TIER": "fast", "HP_MERGE11": "1"}),
                      ("lite-fast-off", {"HP_TIER": "fast", "HP_MERGE11": "1",
                                         "HP_BITMIXLITE": "0"})):
        rc1, o1, _ = run("hp6lite", ["e", str(w), str(h)], rgba, env)
        rc2, o2, _ = run("hp6merge11-ref", ["e", str(w), str(h)], rgba, env)
        check(f"byte-ident {name} {tier}", rc1 == 0 and o1 == o2,
              f"{len(o1)} vs {len(o2)}")
# archive bitmix isolation sizes unchanged (hdr31 helix, hdr32 flat-art-1)
w, h, rgba = load("cathedral-nave-helix")
rc, out, _ = run("hp6lite", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE11": "1",
                  "HP_BITMIX_ONLY": "1",
                  "HP_BITMIX_CFG": "13,15,255,64,73,194,42,255,241"})
check("hdr31 isolation helix unchanged", rc == 0 and out[3] == 31
      and len(out) == 55781, f"hdr{out[3] if len(out)>3 else '?'} {len(out)}")
rc2, dec, _ = run("hp6lite", ["d"], out, HOSTILE)
check("hdr31 hostile decode exact", rc2 == 0 and sha(dec) == sha(rgba))
wf, hf, rgbaf = load("flat-art-1")
rc, outf, _ = run("hp6lite", ["e", str(wf), str(hf)], rgbaf,
                  {"HP_TIER": "archive", "HP_MERGE11": "1",
                   "HP_BITMIX_ONLY": "1",
                   "HP_BITMIX_CFG": "1,11,253,0,9,64,36,255,104,255"})
check("hdr32 isolation flat-art-1 unchanged", rc == 0 and outf[3] == 32
      and len(outf) == 319027, f"hdr{outf[3] if len(outf)>3 else '?'} {len(outf)}")

# hdr33 lite isolation: id trial helix, lit trial flat-art-13
for name, cfg in (("cathedral-nave-helix", "13,15,255,64,73,66,42,233,241"),
                  ("flat-art-13", "1,15,255,0,9,0,36,233,96")):
    w, h, rgba = load(name)
    rc, out, _ = run("hp6lite", ["e", str(w), str(h)], rgba,
                     {"HP_TIER": "fast", "HP_BITMIX_ONLY": "1",
                      "HP_BITMIX_LITE": "1", "HP_BITMIX_CFG": cfg,
                      "HP_BITMIX_MASK": "0x800f70fd"})
    check(f"hdr33 isolation {name}", rc == 0 and out[3] == 33,
          f"hdr{out[3] if len(out)>3 else '?'} size {len(out)}")
    rc2, dec, _ = run("hp6lite", ["d"], out, HOSTILE)
    check(f"hdr33 hostile decode exact {name}",
          rc2 == 0 and sha(dec) == sha(rgba))
    rc3, _, _ = run("hp6merge11-ref", ["d"], out, {})
    check(f"hdr33 in merge11 decoder clean reject {name}", rc3 == 1,
          f"rc={rc3}")
    for cut in (len(out) // 2, 20, 9):
        rc4, _, _ = run("hp6lite", ["d"], out[:cut], HOSTILE)
        check(f"hdr33 trunc {name} {cut} no-crash", rc4 in (0, 1),
              f"rc={rc4}")
    bad = bytearray(out); bad[len(bad) // 2] ^= 0xFF
    rc4, _, _ = run("hp6lite", ["d"], bytes(bad), HOSTILE)
    check(f"hdr33 bitflip {name} no-crash", rc4 in (0, 1), f"rc={rc4}")
    bad = bytearray(out); bad[3] = 34
    rc5, _, _ = run("hp6lite", ["d"], bytes(bad), {})
    check(f"unknown hdr34 clean reject {name}", rc5 == 1, f"rc={rc5}")

# lite edges: synthetic patterns, both trials forced
import random
random.seed(7)
for (w, h) in ((1, 1), (64, 1), (1, 64), (16, 16), (37, 23), (128, 96)):
    rgba = bytes(random.choice((0, 0, 0, 64, 128, 255))
                 for _ in range(w * h * 4))
    for cfg in ("13,15,255,64,73,66,42,233,241",
                "1,15,255,0,9,0,36,233,96"):
        rc, out, _ = run("hp6lite", ["e", str(w), str(h)], rgba,
                         {"HP_TIER": "fast", "HP_BITMIX_ONLY": "1",
                          "HP_BITMIX_LITE": "1", "HP_BITMIX_CFG": cfg,
                          "HP_BITMIX_MASK": "0x800f70fd"})
        rc2, dec, _ = run("hp6lite", ["d"], out, HOSTILE) if rc == 0 else (1, b"", b"")
        check(f"lite edge {w}x{h} cfg{cfg[:2]}",
              rc == 0 and out[3] == 33 and rc2 == 0 and dec == rgba,
              f"size {len(out)}")
print("checks", len(checks), "pass", sum(checks))
sys.exit(0 if all(checks) else 1)
