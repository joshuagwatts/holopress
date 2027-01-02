#!/usr/bin/env python3
"""Merge13 compat: plain/merge11/merge12 byte-identity vs
merge12 ref (fastdec exact opts unconditional), merge13
archive byte-identity vs holes3 ref, hdr35 forced trials at
exact holes3 sizes + hostile decode + merge12 clean-reject,
hdr34, hdr33 isolation + merge11 clean-reject, hdr36 clean
reject, trunc/bitflip no-crash, lite + hdr35 edges, synthetic
byte-identity vs holes3 harness across cfg11/cfg12 combos
(APM-off, hash-rate-1, clamp x2, ext models, predmodes,
white/white sentinel). Creator: Joshua Garrett Watts /
Holowatts."""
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

# 1: byte-identity merge13 binary, merge13 off, vs merge12 ref
for item in ("flat-shapes", "cathedral-nave-helix"):
    w, h, rgba = bench.load(item)
    for label, env in (("plain-fast", {"HP_TIER": "fast"}),
                       ("merge11-fast", {"HP_TIER": "fast", "HP_MERGE11": "1"}),
                       ("merge12-fast", {"HP_TIER": "fast", "HP_MERGE12": "1"}),
                       ("merge12-archive", {"HP_TIER": "archive",
                                            "HP_MERGE12": "1"}),
                       ("merge13off-archive", {"HP_TIER": "archive",
                                               "HP_MERGE12": "1",
                                               "HP_MERGE13": "0",
                                               "HP_HOLES3": "0"})):
        rc1, o1, _, _ = run("hp6merge13", ["e", str(w), str(h)], rgba, env)
        rc2, o2, _, _ = run("hp6merge12-ref", ["e", str(w), str(h)], rgba, env)
        check(f"byte-ident {item} {label}",
              rc1 == 0 and rc2 == 0 and o1 == o2, f"{len(o1)} vs {len(o2)}")

# 2: HP_MERGE13 implication: archive == holes3 ref, fast == merge12
for item in ("flat-shapes", "flat-logo-5"):
    w, h, rgba = bench.load(item)
    rc1, o1, _, _ = run("hp6merge13", ["e", str(w), str(h)], rgba,
                        {"HP_TIER": "archive", "HP_MERGE13": "1"})
    rc2, o2, _, _ = run("hp6holes3-ref", ["e", str(w), str(h)], rgba,
                        {"HP_TIER": "archive", "HP_HOLES3": "1"})
    check(f"merge13 archive == holes3 {item}",
          rc1 == 0 and rc2 == 0 and o1 == o2, f"{len(o1)} vs {len(o2)}")
    rc1, o1, _, _ = run("hp6merge13", ["e", str(w), str(h)], rgba,
                        {"HP_TIER": "fast", "HP_MERGE13": "1"})
    rc2, o2, _, _ = run("hp6merge12-ref", ["e", str(w), str(h)], rgba,
                        {"HP_TIER": "fast", "HP_MERGE12": "1"})
    check(f"merge13 fast == merge12 {item}",
          rc1 == 0 and rc2 == 0 and o1 == o2, f"{len(o1)} vs {len(o2)}")
# explicit HP_HOLES3=0 wins over HP_MERGE13 (archive = merge12)
w, h, rgba = bench.load("flat-logo-5")
rc1, o1, _, _ = run("hp6merge13", ["e", str(w), str(h)], rgba,
                    {"HP_TIER": "archive", "HP_MERGE13": "1",
                     "HP_HOLES3": "0"})
rc2, o2, _, _ = run("hp6merge12-ref", ["e", str(w), str(h)], rgba,
                    {"HP_TIER": "archive", "HP_MERGE12": "1"})
check("merge13 + explicit holes3=0 == merge12 flat-logo-5",
      rc1 == 0 and rc2 == 0 and o1 == o2, f"{len(o1)} vs {len(o2)}")

# 3: hdr35 winning trials forced: exact size, hostile, merge12 reject,
#    byte-identity vs holes3 harness
TRIALS = (("screenshot-1", "0,207,255,0,9,160,42,143,40,18,1,10", 240918),
          ("cathedral-nave-helix",
           "13,15,191,64,73,226,42,155,241,31,61,11", 55054),
          ("flat-art-1", "2,15,253,0,9,64,36,159,248,191,29,7", 312700))
for item, cfg, expect in TRIALS:
    w, h, rgba = bench.load(item)
    rc, out, _, _ = run("bmh13", ["e", str(w), str(h)], rgba,
                        {"HP_BITMIX_CFG": cfg})
    check(f"hdr35 forced {item} size", rc == 0 and out[3] == 35
          and len(out) == expect, f"hdr{out[3] if out else '?'} {len(out)}")
    rc2, dec, _, _ = run("bmh13", ["d"], out, bench.HOSTILE)
    check(f"hdr35 hostile exact {item}",
          rc2 == 0 and sha(dec) == sha(rgba))
    rc3, dec3, _, _ = run("bmh12-ref", ["d"], out, bench.HOSTILE)
    check(f"merge12 clean-reject hdr35 {item}", rc3 != 0,
          f"rc={rc3} outlen={len(dec3)}")
    rc4, out4, _, _ = run("bmh-holes3-ref", ["e", str(w), str(h)], rgba,
                          {"HP_BITMIX_CFG": cfg})
    check(f"hdr35 byte-ident vs holes3 {item}",
          rc4 == 0 and out4 == out, f"{len(out4)} vs {len(out)}")

# hdr34 (cfg11 only, helix predmode stack 55,120)
w, h, rgba = bench.load("cathedral-nave-helix")
rc, out, _, _ = run("bmh13", ["e", str(w), str(h)], rgba,
                    {"HP_BITMIX_CFG":
                     "13,15,191,64,73,226,42,155,241,31,61"})
check("hdr34 forced helix 55120", rc == 0 and out[3] == 34
      and len(out) == 55120, f"{len(out)}")
rc2, dec, _, _ = run("bmh13", ["d"], out, bench.HOSTILE)
check("hdr34 hostile exact", rc2 == 0 and sha(dec) == sha(rgba))
rc3, _, _, _ = run("bmh12-ref", ["d"], out, bench.HOSTILE)
check("merge12 clean-reject hdr34", rc3 != 0, f"rc={rc3}")

# 4: hdr33 lite isolation + hostile + merge11 reject + damage
for name, cfg, expect in (("cathedral-nave-helix",
                           "13,15,255,64,73,66,42,233,241", 57639),
                          ("flat-art-13", "1,15,255,0,9,0,36,233,96", 34340)):
    w, h, rgba = bench.load(name)
    rc, out, _, _ = run("hp6merge13", ["e", str(w), str(h)], rgba,
                        {"HP_TIER": "fast", "HP_BITMIX_ONLY": "1",
                         "HP_BITMIX_LITE": "1", "HP_BITMIX_CFG": cfg,
                         "HP_BITMIX_MASK": "0x800f70fd"})
    check(f"hdr33 isolation {name} {expect}",
          rc == 0 and out[3] == 33 and len(out) == expect,
          f"hdr{out[3] if out else '?'} size {len(out)}")
    rc2, dec, _, _ = run("hp6merge13", ["d"], out, bench.HOSTILE)
    check(f"hdr33 hostile decode exact {name}",
          rc2 == 0 and sha(dec) == sha(rgba))
    rc3, _, _, _ = run("hp6merge11-ref", ["d"], out, {})
    check(f"hdr33 in merge11 decoder clean reject {name}", rc3 == 1,
          f"rc={rc3}")
    for cut in (len(out) // 2, 20, 9):
        rc4, _, _, _ = run("hp6merge13", ["d"], out[:cut], bench.HOSTILE)
        check(f"hdr33 trunc {name} {cut} no-crash", rc4 in (0, 1),
              f"rc={rc4}")
    bad = bytearray(out); bad[len(bad) // 2] ^= 0xFF
    rc4, _, _, _ = run("hp6merge13", ["d"], bytes(bad), bench.HOSTILE)
    check(f"hdr33 bitflip {name} no-crash", rc4 in (0, 1), f"rc={rc4}")
    bad = bytearray(out); bad[3] = 36
    rc5, _, _, _ = run("hp6merge13", ["d"], bytes(bad), {})
    check(f"unknown hdr36 clean reject {name}", rc5 == 1, f"rc={rc5}")

# 5: truncations / bitflips of hdr35 file: no crash (rc 0/1 only)
w, h, rgba = bench.load("cathedral-nave-helix")
rc, out, _, _ = run("bmh13", ["e", str(w), str(h)], rgba,
                    {"HP_BITMIX_CFG":
                     "13,15,191,64,73,226,42,155,241,31,61,11"})
random.seed(7); bad = 0
for trial in range(80):
    b = bytearray(out)
    if trial % 2 == 0:
        b = b[:random.randint(9, len(b))]
    else:
        for _ in range(random.randint(1, 4)):
            b[random.randint(9, min(40, len(b) - 1))] = random.randint(0, 255)
    rcx, _, _, _ = run("bmh13", ["d"], bytes(b), bench.HOSTILE)
    if rcx not in (0, 1):
        bad += 1; print("BAD", trial, rcx)
check("hdr35 trunc/bitflip no-crash 80", bad == 0, f"bad={bad}")

# 6: edge sizes: hdr35 winning cfg + lite both trials
random.seed(7)
for (w, h) in ((1, 1), (2, 2), (3, 1), (1, 7), (17, 13), (64, 64)):
    px = bytearray()
    for y in range(h):
        for x in range(w):
            px += bytes(((x * 37 + y * 11) & 255, (x * 3 + y * 53) & 255,
                         (x * 91 + y * 7) & 255, 255))
    rc, out, _, _ = run("bmh13", ["e", str(w), str(h)], bytes(px),
                        {"HP_BITMIX_CFG":
                         "2,15,253,0,9,64,36,159,248,191,29,7"})
    rc2, dec, _, _ = run("bmh13", ["d"], out, bench.HOSTILE)
    check(f"edge {w}x{h} hdr35 exact",
          rc == 0 and rc2 == 0 and sha(dec) == sha(bytes(px)),
          f"size={len(out)}")
for (w, h) in ((1, 1), (64, 1), (1, 64), (16, 16), (37, 23), (128, 96)):
    rgba = bytes(random.choice((0, 0, 0, 64, 128, 255))
                 for _ in range(w * h * 4))
    for cfg in ("13,15,255,64,73,66,42,233,241",
                "1,15,255,0,9,0,36,233,96"):
        rc, out, _, _ = run("hp6merge13", ["e", str(w), str(h)], rgba,
                            {"HP_TIER": "fast", "HP_BITMIX_ONLY": "1",
                             "HP_BITMIX_LITE": "1", "HP_BITMIX_CFG": cfg,
                             "HP_BITMIX_MASK": "0x800f70fd"})
        rc2, dec, _, _ = run("hp6merge13", ["d"], out, bench.HOSTILE) \
            if rc == 0 else (1, b"", b"", 0)
        check(f"lite edge {w}x{h} cfg{cfg[:2]}",
              rc == 0 and out[3] == 33 and rc2 == 0 and dec == rgba,
              f"size {len(out)}")

# 7: synthetic byte-identity vs holes3 harness, cfg11/cfg12 combos
random.seed(11)
pats = []
for (w, h, gen) in [(64, 64, lambda x, y: (255, 255, 255, 255)),
                    (64, 64, lambda x, y: (255, 255, 255, x * 4)),
                    (53, 41, lambda x, y: (x * 5 % 256, y * 6 % 256, 90,
                                           (x * y) % 256)),
                    (37, 23, lambda x, y: (random.randrange(256),
                                           random.randrange(256),
                                           random.randrange(256), 255)),
                    (128, 96, lambda x, y: ((x // 16) * 30, (y // 16) * 30,
                                            ((x // 16) ^ (y // 16)) * 20,
                                            255))]:
    pats.append((w, h, b"".join(bytes(gen(x, y))
                                for y in range(h) for x in range(w))))
CFGS = [  # cfg..cfg10,cfg11,cfg12 ; lite flag
    ("13,15,191,64,73,226,42,155,241,31,61,11", "0"),   # helix trial
    ("0,207,255,0,9,160,42,143,40,18,1,10", "0"),       # screenshot
    ("2,15,253,0,9,64,36,159,248,191,29,7", "0"),       # flat trial
    ("13,15,191,64,73,226,42,155,241,191,29,15", "0"),  # cfg10&128+cfg12 all
    ("13,15,191,64,73,226,42,155,241,63,29,4", "0"),    # hash-rate-1 only
    ("13,15,191,64,73,226,42,155,241,63,29,12", "0"),   # rate-1 + clamp
    ("1,15,255,0,9,224,42,239,248,191,255,3", "0"),     # cfg11 all+pred7, apm both off
    ("1,15,255,0,9,224,42,239,248,191,93,1", "0"),      # predmode2 + apm1 off
    ("13,15,255,64,73,66,42,233,241,0,0", "1"),         # lite id
    ("1,15,255,0,9,0,36,233,96,0,0", "1"),              # lite lit
]
for (w, h, rgba) in pats:
    for cfg, lite in CFGS:
        env = {"HP_BITMIX_CFG": cfg, "HP_BITMIX_LITE": lite,
               "HP_BITMIX_MASK": "0x800f70fd" if lite == "1" else "0xffffffff"}
        rc1, o1, _, _ = run("bmh-holes3-ref", ["e", str(w), str(h)], rgba, env)
        rc2, o2, _, _ = run("bmh13", ["e", str(w), str(h)], rgba, env)
        rc3, dec, _, _ = run("bmh13", ["d"], o1, bench.HOSTILE)
        check(f"synthetic byte-ident {w}x{h} cfg11/12={cfg.rsplit(',',2)[-2]}/"
              f"{cfg.rsplit(',',1)[-1]} lite{lite}",
              rc1 == 0 and rc2 == 0 and o1 == o2 and rc3 == 0 and dec == rgba,
              f"size {len(o1)} hdr{o1[3] if o1 else -1}")

print(f"compat13 {total - fails}/{total} pass")
sys.exit(1 if fails else 0)
