#!/usr/bin/env python3
"""ASan+UBSan lite + merge12 added-trial encode/decode, hdr33/hdr32 mutations.
Build: gcc -O1 -g -fsanitize=address,undefined
  -fno-sanitize-recover=all -o bmh-fastdec-asan harness.c -lm
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, subprocess, hashlib, random
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as fc
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
def load(n):
    if n in META:
        w, h = META[n]
        return w, h, open(os.path.join(HP, "work-cjxl2/corpus", n + ".rgba"), "rb").read()
    return fc.load(n)
env0 = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
env0["ASAN_OPTIONS"] = "detect_leaks=0"
bad_total = 0
for name, cfg in [("cathedral-nave-helix", "13,15,255,64,73,66,42,233,241"),
                  ("flat-art-13", "1,15,255,0,9,0,36,233,96")]:
    w, h, rgba = load(name)
    env = dict(env0, HP_BITMIX_CFG=cfg, HP_BITMIX_MASK="0x800f70fd",
               HP_BITMIX_LITE="1")
    r = subprocess.run([os.path.join(BASE, "bmh-fastdec-asan"), "e", str(w), str(h)],
                       input=rgba, capture_output=True, env=env)
    print(name, "enc rc", r.returncode, "size", len(r.stdout),
          "hdr", r.stdout[3] if r.stdout else -1)
    r2 = subprocess.run([os.path.join(BASE, "bmh-fastdec-asan"), "d"],
                        input=r.stdout, capture_output=True, env=env0)
    print(name, "dec rc", r2.returncode, "exact",
          hashlib.sha256(r2.stdout).digest() == hashlib.sha256(rgba).digest())
    random.seed(3); bad = 0
    for trial in range(60):
        b = bytearray(r.stdout)
        for _ in range(random.randint(1, 4)):
            b[random.randint(9, 24)] = random.randint(0, 255)
        if trial % 3 == 0:
            b = b[:random.randint(9, len(b))]
        rr = subprocess.run([os.path.join(BASE, "bmh-fastdec-asan"), "d"],
                            input=bytes(b), capture_output=True,
                            env=env0, timeout=120)
        if rr.returncode not in (0, 1) or b"sanitizer" in rr.stderr.lower() \
           or b"runtime error" in rr.stderr.lower():
            bad += 1
            print("BAD", trial, rr.returncode, rr.stderr.decode()[-300:])
    print(name, "mutations bad", bad, "/60")
    bad_total += bad

# merge12 added archive trials forced (hdr32), encode+hostile decode
for name, cfg in [("flat-shapes", "1,15,255,0,9,224,42,239,40,18"),
                  ("cathedral-nave-helix", "13,15,255,64,73,194,42,255,241,27"),
                  ("flat-shapes", "1,15,255,0,9,224,42,239,40,19"),
                  ("flat-shapes", "13,15,255,0,201,66,42,239,241,27"),
                  ("flat-shapes", "2,11,253,0,9,64,36,255,104,255")]:
    w, h, rgba = load(name)
    env = dict(env0, HP_BITMIX_CFG=cfg)
    r = subprocess.run([os.path.join(BASE, "bmh-fastdec-asan"), "e", str(w), str(h)],
                       input=rgba, capture_output=True, env=env)
    r2 = subprocess.run([os.path.join(BASE, "bmh-fastdec-asan"), "d"],
                        input=r.stdout, capture_output=True, env=env0)
    exact = hashlib.sha256(r2.stdout).digest() == hashlib.sha256(rgba).digest()
    print(name, cfg, "enc rc", r.returncode, "size", len(r.stdout),
          "hdr", r.stdout[3] if r.stdout else -1, "dec rc", r2.returncode,
          "exact", exact)
    if r.returncode != 0 or r2.returncode != 0 or not exact: bad_total += 1
    if cfg.endswith(",27") and name == "cathedral-nave-helix":
        random.seed(4); bad = 0
        for trial in range(60):
            b = bytearray(r.stdout)
            for _ in range(random.randint(1, 4)):
                b[random.randint(9, 24)] = random.randint(0, 255)
            if trial % 3 == 0:
                b = b[:random.randint(9, len(b))]
            rr = subprocess.run([os.path.join(BASE, "bmh-fastdec-asan"), "d"],
                                input=bytes(b), capture_output=True,
                                env=env0, timeout=120)
            if rr.returncode not in (0, 1) or b"sanitizer" in rr.stderr.lower() \
               or b"runtime error" in rr.stderr.lower():
                bad += 1
                print("BAD hdr32", trial, rr.returncode,
                      rr.stderr.decode()[-300:])
        print(name, "hdr32 mutations bad", bad, "/60")
        bad_total += bad
sys.exit(1 if bad_total else 0)
