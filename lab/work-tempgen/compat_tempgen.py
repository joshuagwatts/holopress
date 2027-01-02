#!/usr/bin/env python3
"""Tempgen compat: byte-identity vs flatclose ref when tempgen
off, tempgen-on archive sizes + hostile decode exact, forced
cfg12=59/27 hdr36 files decode exact under flatclose decoder
(no format change), trunc/bitflip no-crash.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, hashlib, subprocess, json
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
    p = subprocess.run([os.path.join(BASE, binary)] + args, input=inp,
                       capture_output=True, env=clean(env), timeout=1200)
    return p.returncode, p.stdout
HOSTILE = {"HP_TEMPGEN": "0", "HP_FLATCLOSE": "0", "HP_MERGE13": "0",
           "HP_HOLES3": "0", "HP_MERGE12": "0", "HP_BITMIXLITE": "0",
           "HP_BITMIX_LITE": "1", "HP_TIER": "edit",
           "HP_BITMIX_CFG": "9,9,9", "HP_BITMIX_ONLY": "1"}
ok = fail = 0
def check(label, cond):
    global ok, fail
    print(("PASS " if cond else "FAIL ") + label, flush=True)
    if cond: ok += 1
    else: fail += 1

# byte-identity tempgen-off vs flatclose ref (host, archive)
for item in ("flat-shapes", "cathedral-nave-mirror"):
    w, h, rgba = load(item)
    env = {"HP_TIER": "archive", "HP_FLATCLOSE": "1"}
    rc1, o1 = run("hp6tempgen", ["e", str(w), str(h)], rgba, env)
    rc2, o2 = run("hp6flatclose-ref", ["e", str(w), str(h)], rgba, env)
    check(f"byte-ident {item} archive size={len(o1)}", rc1 == 0 and o1 == o2)
    if item == "cathedral-nave-mirror":
        env0 = {"HP_TIER": "archive", "HP_FLATCLOSE": "1", "HP_TEMPGEN": "0"}
        rc3, o3 = run("hp6tempgen", ["e", str(w), str(h)], rgba, env0)
        check("tempgen0=flatclose mirror", o3 == o2)

# fast tier byte-identical (tempgen trials archive-gated)
w, h, rgba = load("flat-shapes")
rc1, o1 = run("hp6tempgen", ["e", str(w), str(h)], rgba,
              {"HP_TIER": "fast", "HP_TEMPGEN": "1"})
rc2, o2 = run("hp6flatclose-ref", ["e", str(w), str(h)], rgba,
              {"HP_TIER": "fast", "HP_FLATCLOSE": "1"})
check(f"fast byte-ident flat-shapes size={len(o1)}", rc1 == 0 and o1 == o2)

# tempgen-on archive: exact sizes, hostile decode, flatclose decodes
for item, size in [("cathedral-nave-mirror", 51642),
                   ("flat-logo-11", 7905)]:
    w, h, rgba = load(item); sha = hashlib.sha256(rgba).hexdigest()
    rc, out = run("hp6tempgen", ["e", str(w), str(h)], rgba,
                  {"HP_TIER": "archive", "HP_TEMPGEN": "1"})
    check(f"tempgen {item} size={len(out)} hdr={out[3] if out else -1}",
          rc == 0 and len(out) == size and out[3] == 36)
    rc2, dec = run("hp6tempgen", ["d"], out, HOSTILE)
    check(f"tempgen {item} hostile exact",
          rc2 == 0 and hashlib.sha256(dec).hexdigest() == sha)
    rc3, dec3 = run("hp6flatclose-ref", ["d"], out, HOSTILE)
    check(f"tempgen {item} flatclose-decoder exact",
          rc3 == 0 and hashlib.sha256(dec3).hexdigest() == sha)

# forced winning cfgs: exact screen sizes, flatclose harness decodes
for item, cfg, size in [
  ("cathedral-nave-mirror", "13,15,255,0,201,66,42,239,241,27,0,59", 51642),
  ("cathedral-deco-mandala", "13,15,255,0,201,66,42,239,241,27,0,59", 63170),
  ("flat-ui-12", "13,15,255,0,201,66,42,239,241,27,0,59", 74834),
  ("flat-art-13", "1,15,255,0,9,224,42,239,40,19,0,27", 32284),
  ("flat-logo-11", "13,15,255,64,73,194,42,255,241,27,0,59", 7905)]:
    w, h, rgba = load(item); sha = hashlib.sha256(rgba).hexdigest()
    rc, out = run("bmh-tempgen", ["e", str(w), str(h)], rgba,
                  {"HP_BITMIX3": "1", "HP_BITMIX_CFG": cfg})
    check(f"forced {item} {cfg.rsplit(',',1)[-1]} size={len(out)}",
          rc == 0 and len(out) == size and out[3] == 36)
    rc2, dec = run("bmh-flatclose-ref", ["d"], out, HOSTILE)
    check(f"forced {item} flatclose-harness exact",
          rc2 == 0 and hashlib.sha256(dec).hexdigest() == sha)
    if item == "cathedral-nave-mirror":
        bad = 0
        for cut in (len(out) // 2, 20, 9):
            rcx, _ = run("bmh-tempgen", ["d"], out[:cut], HOSTILE)
            if rcx < 0: bad += 1
        for pos in (12, 20, len(out) // 2):
            m = bytearray(out); m[pos] ^= 0xFF
            rcx, _ = run("bmh-tempgen", ["d"], bytes(m), HOSTILE)
            if rcx < 0: bad += 1
        check("hdr36 trunc/bitflip no-crash", bad == 0)

print(f"compat {ok}/{ok+fail}")
sys.exit(1 if fail else 0)
