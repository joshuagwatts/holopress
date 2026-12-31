#!/usr/bin/env python3
"""Merge7 compat: plain/HP_MERGE6-only byte-identity vs merge6 ref,
HP_MERGE7 headline sizes (lm hdr23 screenshot/helix, flat-art-1 tie,
escmix hdr22 photo-ish/flat-logo-3), explicit lane-off wins,
hostile-env decode, merge6 files decode in merge7, hdr22/hdr23 in
merge6 decoder (no crash), truncation/bit-flip, determinism,
edit-tier identity vs merge6."""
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
    checks.append((name, ok))
    print(("PASS" if ok else "FAIL"), name, detail, flush=True)

HOSTILE = {"HP_MERGE7": "0", "HP_MERGE6": "0", "HP_MERGE5": "0",
           "HP_MERGE4": "0", "HP_SCOUT2": "3", "HP_MIXG": "0",
           "HP_MIXG_CFG": "9,9,9", "HP_SEARCH": "0", "HP_LANES": "8",
           "HP_GMIX": "1", "HP_CAND": "none", "HP_TIER": "edit",
           "HP_ESCMIX": "0", "HP_LONGMATCH": "0", "HP_KODAK2": "0",
           "HP_CPUGATE": "1", "HP_ESC_PROFILE": "49",
           "HP_LM_CHAIN": "1", "HP_PHOTO": "0", "HP_CATH": "0"}

for item in ["cathedral-nave-mirror", "alpha-photo", "flat-shapes", "photo-ish", "alpha-1"]:
    w, h, rgba = load(item)
    for label, env in [("plain", {"HP_TIER": "fast"}),
                       ("merge6only", {"HP_TIER": "fast", "HP_MERGE6": "1"})]:
        rc1, out1, _ = run("hp6merge7", ["e", str(w), str(h)], rgba, env)
        rc2, out2, _ = run("hp6merge6-ref", ["e", str(w), str(h)], rgba, env)
        check(f"{label}-identical {item}", rc1 == 0 and out1 == out2,
              f"{len(out1)} vs {len(out2)}")

blobs = {}
for item, tier, want_size, want_hdr in [
        ("screenshot-1", "fast", 279516, 23),
        ("flat-art-1", "fast", 363130, 16),
        ("cathedral-nave-helix", "fast", 63255, 23),
        ("photo-ish", "fast", 117033, 22),
        ("flat-logo-3", "fast", 26132, 22),
        ("cathedral-nave-helix", "archive", 62542, 21),
        ("flat-art-13", "archive", 40920, 21)]:
    w, h, rgba = load(item)
    rc, out, err = run("hp6merge7", ["e", str(w), str(h)], rgba,
                       {"HP_TIER": tier, "HP_MERGE7": "1"})
    rc2, dec, _ = run("hp6merge7", ["d"], out, HOSTILE)
    ok = (rc == 0 and len(out) == want_size and out[3] == want_hdr
          and rc2 == 0 and hashlib.sha256(dec).digest() == hashlib.sha256(rgba).digest())
    check(f"merge7-{tier} {item} hdr{want_hdr} {want_size}", ok,
          f"got {len(out)} hdr{out[3] if len(out)>3 else -1} rc{rc}/{rc2}")
    blobs[(item, tier)] = out

# determinism + old-decoder behaviour + corruption, on hdr23/hdr22
w, h, rgba = load("photo-ish")
rc, out, _ = run("hp6merge7", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "fast", "HP_MERGE7": "1"})
check("deterministic photo-ish fast", out == blobs[("photo-ish", "fast")])
for label, blob in [("hdr22", blobs[("photo-ish", "fast")]),
                    ("hdr23", blobs[("flat-art-1", "fast")])]:
    rc4, _, _ = run("hp6merge6-ref", ["d"], blob, {})
    check(f"{label} in merge6 decoder no crash", rc4 in (0, 1), f"rc={rc4}")
    for tlabel, tb in [("trunc-half", blob[:len(blob)//2]),
                       ("trunc-20B", blob[:20])]:
        rc5, _, _ = run("hp6merge7", ["d"], tb, {})
        check(f"{label} {tlabel} reject", rc5 == 1, f"rc={rc5}")
    bad = bytearray(blob); bad[len(bad)//2] ^= 0xFF
    rc6, _, _ = run("hp6merge7", ["d"], bytes(bad), {})
    check(f"{label} bitflip no crash", rc6 in (0, 1), f"rc={rc6}")

# explicit off wins over HP_MERGE7: all lanes off = merge6 bytes
rc, out, _ = run("hp6merge7", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "fast", "HP_MERGE7": "1", "HP_ESCMIX": "0",
                  "HP_LONGMATCH": "0", "HP_KODAK2": "0", "HP_CPUGATE": "0"})
rc2, ref, _ = run("hp6merge6-ref", ["e", str(w), str(h)], rgba,
                  {"HP_TIER": "fast", "HP_MERGE6": "1"})
check("HP_MERGE7 + all lanes off = merge6 bytes",
      rc == 0 and out == ref, f"{len(out)} vs {len(ref)}")
# cpugate off alone: lm win on flat-art-1 still lands (real ansG gate)
w, h, rgba = load("flat-art-1")
rc, out, _ = run("hp6merge7", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "fast", "HP_MERGE7": "1", "HP_CPUGATE": "0"})
check("HP_CPUGATE=0 flat-art-1 fast 362634", rc == 0 and len(out) == 362634,
      f"got {len(out)} hdr{out[3] if len(out)>3 else -1}")

# merge6 file decodes in merge7
w, h, rgba = load("cathedral-nave-mirror")
rc, out, _ = run("hp6merge6-ref", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE6": "1"})
rc2, dec, _ = run("hp6merge7", ["d"], out, HOSTILE)
check("merge6 archive file in merge7 decoder",
      rc == 0 and rc2 == 0 and dec == rgba, f"size {len(out)} hdr{out[3] if len(out)>3 else -1}")

# edit tier byte-identical to merge6 (lanes tier-excluded)
for item in ["flat-shapes", "screenshot-1", "cathedral-nave-mirror", "alpha-photo"]:
    w, h, rgba = load(item)
    rc1, out1, _ = run("hp6merge7", ["e", str(w), str(h)], rgba,
                       {"HP_TIER": "edit", "HP_MERGE7": "1"})
    rc2, out2, _ = run("hp6merge6-ref", ["e", str(w), str(h)], rgba,
                       {"HP_TIER": "edit", "HP_MERGE6": "1"})
    check(f"edit-identical {item}", rc1 == 0 and out1 == out2,
          f"{len(out1)} vs {len(out2)}")

print(f"\n{sum(ok for _, ok in checks)}/{len(checks)} PASS")
sys.exit(0 if all(ok for _, ok in checks) else 1)
