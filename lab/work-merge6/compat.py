#!/usr/bin/env python3
"""Merge6 compat: plain/HP_MERGE5 byte-identity vs merge5 ref,
HP_MERGE6 headline sizes (mixg flat-ui/helix/flat-art), explicit
HP_MIXG=0/HP_SEARCH=0 wins, hostile-env decode, merge5 files decode
in merge6, hdr21 file in merge5 decoder (no crash), truncation/
bit-flip rejects, determinism, lanes env-gated decode."""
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

HOSTILE = {"HP_MERGE6": "0", "HP_MERGE5": "0", "HP_MERGE4": "0",
           "HP_SCOUT2": "3", "HP_MIXG": "0", "HP_MIXG_CFG": "9,9,9",
           "HP_SEARCH": "0", "HP_LANES": "8", "HP_GMIX": "1",
           "HP_CAND": "none", "HP_TIER": "edit"}

for item in ["cathedral-nave-mirror", "alpha-photo", "flat-shapes", "photo-ish", "alpha-1"]:
    w, h, rgba = load(item)
    for label, env in [("plain", {"HP_TIER": "fast"}),
                       ("merge5only", {"HP_TIER": "fast", "HP_MERGE5": "1"})]:
        rc1, out1, _ = run("hp6merge6", ["e", str(w), str(h)], rgba, env)
        rc2, out2, _ = run("hp6merge5-ref", ["e", str(w), str(h)], rgba, env)
        check(f"{label}-identical {item}", rc1 == 0 and out1 == out2,
              f"{len(out1)} vs {len(out2)}")

for item, tier, want_size, want_hdr in [
        ("flat-ui-12", "archive", 88587, 21),
        ("flat-ui-12", "fast", 95810, 21),
        ("cathedral-nave-helix", "archive", 62542, 21),
        ("flat-art-13", "archive", 40920, 21)]:
    w, h, rgba = load(item)
    rc, out, err = run("hp6merge6", ["e", str(w), str(h)], rgba,
                       {"HP_TIER": tier, "HP_MERGE6": "1"})
    rc2, dec, _ = run("hp6merge6", ["d"], out, HOSTILE)
    ok = (rc == 0 and len(out) == want_size and out[3] == want_hdr
          and rc2 == 0 and hashlib.sha256(dec).digest() == hashlib.sha256(rgba).digest())
    check(f"merge6-{tier} {item} hdr{want_hdr} {want_size}", ok,
          f"got {len(out)} hdr{out[3] if len(out)>3 else -1} rc{rc}/{rc2}")
    if item == "flat-ui-12" and tier == "fast":
        rc3, out3, _ = run("hp6merge6", ["e", str(w), str(h)], rgba,
                           {"HP_TIER": tier, "HP_MERGE6": "1"})
        check("deterministic flat-ui-12 fast", out3 == out)
        rc4, _, _ = run("hp6merge5-ref", ["d"], out, {})
        check("hdr21 in merge5 decoder no crash", rc4 in (0, 1), f"rc={rc4}")
        for label, blob in [("trunc-half", out[:len(out)//2]),
                            ("trunc-20B", out[:20])]:
            rc5, _, _ = run("hp6merge6", ["d"], blob, {})
            check(f"{label} reject", rc5 == 1, f"rc={rc5}")
        bad = bytearray(out); bad[len(bad)//2] ^= 0xFF
        rc6, _, _ = run("hp6merge6", ["d"], bytes(bad), {})
        check("bitflip no crash", rc6 in (0, 1), f"rc={rc6}")

w, h, rgba = load("flat-ui-12")
rc, out, _ = run("hp6merge6", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE6": "1", "HP_MIXG": "0"})
check("HP_MIXG=0 -> search 101039", rc == 0 and len(out) == 101039, f"got {len(out)} hdr{out[3] if len(out)>3 else -1}")
rc, out, _ = run("hp6merge6", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE6": "1", "HP_MIXG": "0", "HP_SEARCH": "0"})
check("HP_MIXG=0+HP_SEARCH=0 -> merge5 106496", rc == 0 and len(out) == 106496, f"got {len(out)}")

w, h, rgba = load("cathedral-nave-mirror")
rc, out, _ = run("hp6merge5-ref", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE5": "1"})
rc2, dec, _ = run("hp6merge6", ["d"], out, HOSTILE)
check("merge5 hdr19 file in merge6 decoder",
      rc == 0 and rc2 == 0 and dec == rgba, f"size {len(out)} hdr{out[3] if len(out)>3 else -1}")

w, h, rgba = load("flat-shapes")
rc, out, _ = run("hp6merge6", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "fast", "HP_MERGE6": "1", "HP_LANES": "4"})
rc2, dec, _ = run("hp6merge6", ["d"], out, HOSTILE)
check("HP_LANES=4 roundtrip", rc == 0 and rc2 == 0 and dec == rgba, f"size {len(out)}")

print(f"\n{sum(ok for _, ok in checks)}/{len(checks)} PASS")
sys.exit(0 if all(ok for _, ok in checks) else 1)
