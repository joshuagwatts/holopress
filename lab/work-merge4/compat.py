#!/usr/bin/env python3
"""merge4 compat spot checks: new hdr14-17 files reject/garbage in
merge3 decoder (never crash), truncation/bit-flip/bad-header-byte
rejects in merge4, determinism, edit-tier spot, lane-gate-off
under HP_MERGE4. Small items only (mirror/flat-shapes)."""
import os, sys, hashlib, subprocess
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from bench import load, clean_env, HOSTILE

def enc(binary, item, env, args=()):
    w, h, rgba = load(item)
    r = subprocess.run([os.path.join(BASE, binary), "e", str(w), str(h)] + list(args),
                       input=rgba, capture_output=True, env=clean_env(env))
    assert r.returncode == 0 and r.stdout, (binary, item, r.stderr[-300:])
    return rgba, r.stdout

def dec(binary, data):
    r = subprocess.run([os.path.join(BASE, binary), "d"], input=data,
                       capture_output=True, env=clean_env(HOSTILE))
    return r.returncode, r.stdout

checks = []
def chk(name, cond):
    checks.append(cond)
    print(("OK  " if cond else "BAD ") + name)

# one file per new hdr via isolation on mirror/flat-shapes
files = {}
rgba, files[14] = enc("hp6merge4", "cathedral-nave-mirror",
                      {"HP_TIER": "fast"}, ["--only-jcasc"])
_, files[15] = enc("hp6merge4", "cathedral-nave-mirror",
                   {"HP_CASC_CFG": "0,3,64,2,0,1,3,4,62"}, ["--only-casc"])
_, files[16] = enc("hp6merge4", "cathedral-nave-mirror",
                   {"HP_TILEGATE": "1", "HP_CASC_CFG": "1,2,64,4,1,0,2,0"},
                   ["--only-casc"])
_, files[17] = enc("hp6merge4", "photo-ish",
                   {"HP_TIER": "fast"}, ["--only-photo"])
sha_mirror = hashlib.sha256(load("cathedral-nave-mirror")[2]).hexdigest()
sha_photo = hashlib.sha256(load("photo-ish")[2]).hexdigest()
for hdr, data in sorted(files.items()):
    chk(f"hdr{hdr} emitted", data[3] == hdr)
    rc, out = dec("hp6merge4", data)
    want = sha_photo if hdr == 17 else sha_mirror
    chk(f"hdr{hdr} decodes merge4 hash", rc == 0
        and hashlib.sha256(out).hexdigest() == want)
    rc, out = dec("hp6merge3-ref", data)
    chk(f"hdr{hdr} merge3 decoder no-crash + not exact",
        rc in (0, 1) and hashlib.sha256(out).hexdigest() != want)
    for tag, bad in [("trunc-half", data[:len(data) // 2]),
                     ("trunc-20B", data[:20])]:
        rc, out = dec("hp6merge4", bad)
        chk(f"hdr{hdr} {tag} no-crash", rc in (0, 1))
    bad = bytearray(data); bad[len(bad) // 2] ^= 0xFF
    rc, out = dec("hp6merge4", bytes(bad))
    chk(f"hdr{hdr} mid bit-flip no-crash", rc in (0, 1))
# bad payload header bytes reject rc1
bad = bytearray(files[15]); bad[9 + 8] = 99          # gctx enum
chk("hdr15 bad gctx byte rc1", dec("hp6merge4", bytes(bad))[0] == 1)
bad = bytearray(files[15]); bad[9 + 8] = 0           # gctx=0 in hdr15
chk("hdr15 gctx=0 rc1", dec("hp6merge4", bytes(bad))[0] == 1)
bad = bytearray(files[16]); bad[9 + 8] = 63          # tile size
chk("hdr16 bad tile byte rc1", dec("hp6merge4", bytes(bad))[0] == 1)
bad = bytearray(files[14]); bad[9 + 6] = 1           # reserved
chk("hdr14 reserved byte rc1", dec("hp6merge4", bytes(bad))[0] == 1)
# determinism: merge4-fast mirror twice byte-identical
_, a = enc("hp6merge4", "cathedral-nave-mirror",
           {"HP_TIER": "fast", "HP_MERGE4": "1"})
_, b = enc("hp6merge4", "cathedral-nave-mirror",
           {"HP_TIER": "fast", "HP_MERGE4": "1"})
chk("deterministic merge4-fast mirror", a == b and a[3] == 14)
# lane gates off under MERGE4: jcasc off -> mirror not hdr14
_, c = enc("hp6merge4", "cathedral-nave-mirror",
           {"HP_TIER": "fast", "HP_MERGE4": "1", "HP_JCASC": "0"})
chk("HP_JCASC=0 under MERGE4 disables jcasc", c[3] != 14 and len(c) >= len(a))
# edit tier spot: merge4-edit flat-shapes hash + <= merge3-edit
rgba, e4 = enc("hp6merge4", "flat-shapes", {"HP_TIER": "edit", "HP_MERGE4": "1"})
_, e3 = enc("hp6merge3-ref", "flat-shapes", {"HP_TIER": "edit", "HP_MERGE3": "1"})
rc, out = dec("hp6merge4", e4)
chk("edit flat-shapes hash + never-worse",
    rc == 0 and hashlib.sha256(out).hexdigest() == hashlib.sha256(rgba).hexdigest()
    and len(e4) <= len(e3))
print("checks", sum(checks), "/", len(checks))
sys.exit(0 if all(checks) else 1)
