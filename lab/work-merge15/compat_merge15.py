#!/usr/bin/env python3
"""Merge15 compat: plain/merge13/flatclose/merge14/merge15/tempgen
byte-identity vs merge14 + flatclose + merge13 refs (tempgen
gated trials on merge14 engine; merge15=merge14 where gate
skips), merge15 gated wins exact (mirror/logo-11) + merge14/
flatclose decoder exact (no format change), forced tempgen
cfgs exact + merge14-harness decode,
hdr36 forced trials exact + hostile decode + merge13 clean
reject, malformed hdr rejects, trunc/bitflip no-crash, forced
cfg sweep (cfg11/cfg12/fc bits, lite) byte-identical vs
flatclose harness, synthetic byte-identity incl white/white
sentinel. Checks run 4-way parallel (CPU-bound subprocesses).
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, hashlib, subprocess, random
from concurrent.futures import ThreadPoolExecutor
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
import json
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
HOSTILE = {"HP_MERGE15": "0", "HP_TEMPGEN": "0", "HP_MERGE14": "0", "HP_FLATCLOSE": "0", "HP_MERGE13": "0",
           "HP_HOLES3": "0", "HP_MERGE12": "0", "HP_BITMIXLITE": "0",
           "HP_BITMIX_LITE": "1", "HP_TIER": "edit",
           "HP_BITMIX_CFG": "9,9,9", "HP_BITMIX_ONLY": "1"}
ok = fail = 0
def check(label, cond):
    global ok, fail
    print(("PASS " if cond else "FAIL ") + label, flush=True)
    if cond: ok += 1
    else: fail += 1
TASKS = []
def run_tasks():
    with ThreadPoolExecutor(max_workers=4) as ex:
        for results in ex.map(lambda f: f(), TASKS):
            for label, cond in results:
                check(label, cond)
    TASKS.clear()

def host_case(item, label, env, ref, renv):
    def f():
        w, h, rgba = load(item)
        rc1, o1 = run("hp6merge15", ["e", str(w), str(h)], rgba, env)
        rc2, o2 = run(ref, ["e", str(w), str(h)], rgba, renv)
        if label == "plain-archive" and item != "flat-shapes":
            # plain helix nondeterministic in merge13/flatclose ref
            # itself (same size, sha varies; verified flatclose lane)
            sha = hashlib.sha256(rgba).hexdigest()
            rcd1, d1 = run("hp6merge15", ["d"], o1, HOSTILE)
            rcd2, d2 = run(ref, ["d"], o2, HOSTILE)
            return [(f"byte-ident {item} {label} size-eq+decode-exact {len(o1)}/{len(o2)}",
                     len(o1) == len(o2)
                     and hashlib.sha256(d1).hexdigest() == sha
                     and hashlib.sha256(d2).hexdigest() == sha)]
        return [(f"byte-ident {item} {label} size={len(o1)} hdr={o1[3] if o1 else -1}",
                 rc1 == 0 and rc2 == 0 and o1 == o2)]
    return f
for item in ("flat-shapes", "cathedral-nave-helix"):
    for label, env, ref, renv in [
        ("merge14-archive", {"HP_TIER": "archive", "HP_MERGE14": "1"},
         "hp6flatclose-ref", {"HP_TIER": "archive", "HP_FLATCLOSE": "1"}),
        ("merge14-fast", {"HP_TIER": "fast", "HP_MERGE14": "1"},
         "hp6flatclose-ref", {"HP_TIER": "fast", "HP_FLATCLOSE": "1"}),
        ("flatclose-archive", {"HP_TIER": "archive", "HP_FLATCLOSE": "1"},
         "hp6flatclose-ref", {"HP_TIER": "archive", "HP_FLATCLOSE": "1"}),
        ("merge13-archive", {"HP_TIER": "archive", "HP_MERGE13": "1"},
         "hp6merge13-ref", {"HP_TIER": "archive", "HP_MERGE13": "1"}),
        ("merge13-fast", {"HP_TIER": "fast", "HP_MERGE13": "1"},
         "hp6merge13-ref", {"HP_TIER": "fast", "HP_MERGE13": "1"}),
        ("plain-archive", {"HP_TIER": "archive"},
         "hp6flatclose-ref", {"HP_TIER": "archive"}),
        ("merge15-archive", {"HP_TIER": "archive", "HP_MERGE15": "1"},
         "hp6merge14-ref", {"HP_TIER": "archive", "HP_MERGE14": "1"}),
        ("tempgen-archive", {"HP_TIER": "archive", "HP_TEMPGEN": "1"},
         "hp6merge14-ref", {"HP_TIER": "archive", "HP_MERGE14": "1"}),
        ("merge15-fast", {"HP_TIER": "fast", "HP_MERGE15": "1"},
         "hp6merge14-ref", {"HP_TIER": "fast", "HP_MERGE14": "1"}),
    ]:
        TASKS.append(host_case(item, label, env, ref, renv))
run_tasks()

def off_switch(env, label):
    def f():
        w, h, rgba = load("flat-shapes")
        rc1, o1 = run("hp6merge15", ["e", str(w), str(h)], rgba, env)
        rc2, o2 = run("hp6merge13-ref", ["e", str(w), str(h)], rgba,
                      {"HP_TIER": "archive", "HP_MERGE13": "1"})
        return [(label, o1 == o2)]
    return f
TASKS.append(off_switch({"HP_TIER": "archive", "HP_MERGE14": "0",
                         "HP_MERGE13": "1"},
                        "merge14=0+merge13 = merge13 ref"))
TASKS.append(off_switch({"HP_TIER": "archive", "HP_MERGE14": "1",
                         "HP_FLATCLOSE": "0", "HP_MERGE13": "1"},
                        "merge14=1 explicit flatclose=0 = merge13 ref"))
def off_switch14(env, label):
    def f():
        w, h, rgba = load("flat-shapes")
        rc1, o1 = run("hp6merge15", ["e", str(w), str(h)], rgba, env)
        rc2, o2 = run("hp6merge14-ref", ["e", str(w), str(h)], rgba,
                      {"HP_TIER": "archive", "HP_MERGE14": "1"})
        return [(label, rc1 == 0 and o1 == o2)]
    return f
TASKS.append(off_switch14({"HP_TIER": "archive", "HP_MERGE15": "0",
                           "HP_MERGE14": "1"},
                          "merge15=0+merge14 = merge14 ref"))
TASKS.append(off_switch14({"HP_TIER": "archive", "HP_MERGE15": "1",
                           "HP_TEMPGEN": "0"},
                          "merge15=1 explicit tempgen=0 = merge14 ref"))
TASKS.append(off_switch({"HP_TIER": "archive", "HP_MERGE15": "1",
                         "HP_TEMPGEN": "0", "HP_MERGE14": "0",
                         "HP_FLATCLOSE": "0", "HP_MERGE13": "1"},
                        "merge15=1 tempgen=0 merge14=0 flatclose=0 = merge13 ref"))
run_tasks()

# merge15 gated wins: exact tempgen sizes, hostile exact,
# merge14 + flatclose decoders exact (no format change)
def gated_case(item, size):
    def f():
        w, h, rgba = load(item); sha = hashlib.sha256(rgba).hexdigest()
        rc, out = run("hp6merge15", ["e", str(w), str(h)], rgba,
                      {"HP_TIER": "archive", "HP_MERGE15": "1"})
        rc2, dec = run("hp6merge15", ["d"], out, HOSTILE)
        rc3, dec3 = run("hp6merge14-ref", ["d"], out, HOSTILE)
        rc4, dec4 = run("hp6flatclose-ref", ["d"], out, HOSTILE)
        return [
            (f"merge15 gated {item} size={len(out)} hdr={out[3] if out else -1}",
             rc == 0 and len(out) == size and out[3] == 36),
            (f"merge15 gated {item} hostile exact",
             rc2 == 0 and hashlib.sha256(dec).hexdigest() == sha),
            (f"merge15 gated {item} merge14-decoder exact",
             rc3 == 0 and hashlib.sha256(dec3).hexdigest() == sha),
            (f"merge15 gated {item} flatclose-decoder exact",
             rc4 == 0 and hashlib.sha256(dec4).hexdigest() == sha),
        ]
    return f
for item, size in [("cathedral-nave-mirror", 51642),
                   ("flat-logo-11", 7905)]:
    TASKS.append(gated_case(item, size))
# forced tempgen winning cfgs: exact screen sizes, merge14
# harness byte-identical encode + decode exact
def forced_tg(item, cfg, size):
    def f():
        w, h, rgba = load(item); sha = hashlib.sha256(rgba).hexdigest()
        env = {"HP_BITMIX3": "1", "HP_BITMIX_CFG": cfg}
        rc, out = run("bmh", ["e", str(w), str(h)], rgba, env)
        rcr, outr = run("bmhmerge14-ref", ["e", str(w), str(h)], rgba, env)
        rc2, dec = run("bmhmerge14-ref", ["d"], out, HOSTILE)
        return [
            (f"forced-tg {item} cfg12={cfg.rsplit(',',1)[-1]} size={len(out)}",
             rc == 0 and len(out) == size and out[3] == 36),
            (f"forced-tg {item} byte-ident merge14 harness", out == outr),
            (f"forced-tg {item} merge14-harness exact",
             rc2 == 0 and hashlib.sha256(dec).hexdigest() == sha),
        ]
    return f
for item, cfg, size in [
  ("cathedral-nave-mirror", "13,15,255,0,201,66,42,239,241,27,0,59", 51642),
  ("cathedral-deco-mandala", "13,15,255,0,201,66,42,239,241,27,0,59", 63170),
  ("flat-ui-12", "13,15,255,0,201,66,42,239,241,27,0,59", 74834),
  ("flat-art-13", "1,15,255,0,9,224,42,239,40,19,0,27", 32284),
  ("flat-logo-11", "13,15,255,64,73,194,42,255,241,27,0,59", 7905)]:
    TASKS.append(forced_tg(item, cfg, size))
run_tasks()

def hdr36_case(item, cfg, size):
    def f():
        w, h, rgba = load(item); sha = hashlib.sha256(rgba).hexdigest()
        env = {"HP_BITMIX3": "1", "HP_BITMIX_CFG": cfg}
        rc, out = run("bmh", ["e", str(w), str(h)], rgba, env)
        rcr, outr = run("bmhflatclose-ref", ["e", str(w), str(h)], rgba, env)
        rc2, dec = run("bmh", ["d"], out, HOSTILE)
        rc3, dec3 = run("bmh13-ref", ["d"], out, HOSTILE)
        rc4, dec4 = run("hp6merge13-ref", ["d"], out, HOSTILE)
        bad = 0
        for cut in (len(out) // 2, 20, 9):
            rcx, _ = run("bmh", ["d"], out[:cut], HOSTILE)
            if rcx < 0: bad += 1
        for pos in (12, 20, len(out) // 2):
            m = bytearray(out); m[pos] ^= 0xFF
            rcx, _ = run("bmh", ["d"], bytes(m), HOSTILE)
            if rcx < 0: bad += 1
        res = [
            (f"hdr36 {item} size={len(out)} hdr={out[3] if out else -1}",
             rc == 0 and len(out) == size and out[3] == 36),
            (f"hdr36 {item} byte-ident flatclose harness", out == outr),
            (f"hdr36 {item} hostile exact",
             rc2 == 0 and hashlib.sha256(dec).hexdigest() == sha),
            (f"hdr36 {item} merge13 clean-reject rc={rc3}",
             rc3 != 0 and not dec3),
            (f"hdr36 {item} merge13 host clean-reject rc={rc4}", rc4 != 0),
            (f"hdr36 {item} trunc/bitflip no-crash", bad == 0),
        ]
        if item == "cathedral-nave-helix":
            m = bytearray(out); m[3] = 35
            rcx, _ = run("bmh", ["d"], bytes(m), HOSTILE)
            res.append(("hdr35+fcbits reject", rcx != 0))
            m = bytearray(out); m[3] = 37
            rcx, _ = run("bmh", ["d"], bytes(m), HOSTILE)
            res.append(("hdr37 reject", rcx != 0))
            m = bytearray(out); m[9 + 11] = 11
            rcx, _ = run("bmh", ["d"], bytes(m), HOSTILE)
            res.append(("hdr36 no-fcbits reject", rcx != 0))
        return res
    return f
for item, cfg, size in [
  ("flat-art-1", "2,15,253,0,9,64,36,159,248,191,29,255", 310625),
  ("screenshot-1", "0,207,255,0,9,160,42,143,40,18,1,26", 240403),
  ("cathedral-nave-helix", "13,15,191,64,73,226,42,155,241,31,61,27", 54978)]:
    TASKS.append(hdr36_case(item, cfg, size))
run_tasks()

CFGS = [
 "0,207,255,0,9,160,42,143,40,18,1,10",
 "13,15,191,64,73,226,42,155,241,31,61,11",
 "2,15,253,0,9,64,36,159,248,191,29,7",
 "0,207,255,0,9,160,42,143,40,18,1,26",
 "2,15,253,0,9,64,36,159,248,191,29,255",
 "2,15,253,0,9,64,36,159,248,191,29,23",
 "2,15,253,0,9,64,36,159,248,191,29,39",
 "2,15,253,0,9,64,36,159,248,191,29,71",
 "2,15,253,0,9,64,36,159,248,191,29,135",
 "0,15,255,0,9,64,36,159,248,191,28,15",
 "0,15,255,0,9,64,36,159,248,130,31,0",
 "0,15,255,0,9,64,36,159,248,255,31,15",
 "13,15,191,64,73,226,42,155,241,31,61,27",
]
def cfg_case(item, cfg, lite=False):
    def f():
        w, h, rgba = load(item); sha = hashlib.sha256(rgba).hexdigest()
        env = {"HP_BITMIX3": "1", "HP_BITMIX_CFG": cfg}
        if lite: env["HP_BITMIX_LITE"] = "1"
        rc1, o1 = run("bmh", ["e", str(w), str(h)], rgba, env)
        rc2, o2 = run("bmhflatclose-ref", ["e", str(w), str(h)], rgba, env)
        rc3, dec = run("bmh", ["d"], o1, HOSTILE)
        lab = (f"lite {item} size={len(o1)} hdr={o1[3] if o1 else -1}"
               if lite else f"cfg-sweep {item} {cfg} size={len(o1)}")
        return [(lab, rc1 == 0 and o1 == o2 and rc3 == 0
                 and hashlib.sha256(dec).hexdigest() == sha)]
    return f
for item in ("flat-shapes", "cathedral-nave-helix"):
    for cfg in CFGS:
        TASKS.append(cfg_case(item, cfg))
    TASKS.append(cfg_case(item,
                          "0,15,255,0,9,64,36,159,248,191,29,255",
                          lite=True))
run_tasks()

rng = random.Random(42)
def synth(w, h, kind):
    px = bytearray()
    for y in range(h):
        for x in range(w):
            if kind == "white": px += b"\xff\xff\xff\xff"
            elif kind == "whiteblack": px += b"\xff\xff\xff\xff" if (x + y) % 2 else b"\x00\x00\x00\xff"
            elif kind == "alpha": px += bytes([x * 255 // max(w - 1, 1), y * 255 // max(h - 1, 1), 128, (x * 7 + y * 13) % 256])
            elif kind == "random": px += bytes(rng.randrange(256) for _ in range(4))
            elif kind == "blocks": px += bytes([(x // 8) * 37 % 256, (y // 8) * 91 % 256, ((x // 8) + (y // 8)) * 53 % 256, 255])
            else: px += bytes([x % 256, y % 256, (x + y) % 256, 255])
    return bytes(px)
def synth_case(w, h, kind, rgba, cfg):
    def f():
        env = {"HP_BITMIX3": "1", "HP_BITMIX_CFG": cfg}
        rc1, o1 = run("bmh", ["e", str(w), str(h)], rgba, env)
        rc2, o2 = run("bmhflatclose-ref", ["e", str(w), str(h)], rgba, env)
        rc3, dec = run("bmh", ["d"], o1, HOSTILE)
        return [(f"synth {kind} {w}x{h} cfg12={cfg.rsplit(',',1)[1]} size={len(o1)}",
                 rc1 == 0 and o1 == o2 and rc3 == 0 and dec == rgba)]
    return f
for (w, h) in [(1, 1), (64, 1), (1, 64), (37, 23), (128, 96)]:
    for kind in ("white", "whiteblack", "alpha", "random", "blocks", "grad"):
        rgba = synth(w, h, kind)
        for cfg in ("2,15,253,0,9,64,36,159,248,191,29,255",
                    "0,15,255,0,9,64,36,159,248,255,31,15"):
            TASKS.append(synth_case(w, h, kind, rgba, cfg))
run_tasks()
print(f"compat {ok}/{ok+fail}")
sys.exit(1 if fail else 0)
