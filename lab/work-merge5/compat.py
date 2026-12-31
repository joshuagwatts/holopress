#!/usr/bin/env python3
"""Merge5 compat: plain/HP_MERGE4 byte-identity vs merge4 ref, lane
isolation hdr18/19/20, merge4 files decode in merge5, new hdr files
in merge4 decoder (no crash), truncation/bit-flip/bad-byte rejects,
determinism, explicit lane-off wins over HP_MERGE5."""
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
    print(("PASS" if ok else "FAIL"), name, detail)

ITEMS = ["cathedral-nave-mirror", "alpha-photo", "flat-shapes", "photo-ish", "alpha-1"]
data = {i: load(i) for i in ITEMS}

# plain + HP_MERGE4-only byte-identical to merge4 ref (fast)
for item in ITEMS:
    w, h, rgba = data[item]
    for label, env5, envref in [
            ("plain", {"HP_TIER": "fast"}, {"HP_TIER": "fast"}),
            ("merge4only", {"HP_TIER": "fast", "HP_MERGE4": "1"},
             {"HP_TIER": "fast", "HP_MERGE4": "1"})]:
        rc1, out1, _ = run("hp6merge5", ["e", str(w), str(h)], rgba, env5)
        rc2, out2, _ = run("hp6merge4-ref", ["e", str(w), str(h)], rgba, envref)
        check(f"{label}-identical {item}", rc1 == 0 and out1 == out2,
              f"{len(out1)} vs {len(out2)}")

# merge5 headline smoke + hostile decode + determinism (mirror, alpha-photo)
HOSTILE = {"HP_MERGE5": "0", "HP_MERGE4": "0", "HP_SCOUT2": "3",
           "HP_FITPRED": "0", "HP_CATH": "0", "HP_ALPHA2": "0",
           "HP_CAND": "none", "HP_TIER": "edit"}
for item, tier in [("cathedral-nave-mirror", "archive"),
                   ("alpha-photo", "archive"), ("alpha-1", "fast")]:
    w, h, rgba = data[item]
    env = {"HP_TIER": tier, "HP_MERGE5": "1"}
    rc, out, _ = run("hp6merge5", ["e", str(w), str(h)], rgba, env)
    rc2, dec, _ = run("hp6merge5", ["d"], out, HOSTILE)
    check(f"merge5-{tier} {item} hdr{out[3] if out else -1}",
          rc == 0 and rc2 == 0 and hashlib.sha256(dec).digest() ==
          hashlib.sha256(rgba).digest(), f"size {len(out)}")
    rc3, out3, _ = run("hp6merge5", ["e", str(w), str(h)], rgba, env)
    check(f"deterministic {item}", out == out3)
    # new-format file in merge4 decoder: no crash (rc 0 garbage or 1)
    rc4, dec4, _ = run("hp6merge4-ref", ["d"], out, HOSTILE)
    check(f"merge4-dec no-crash {item} hdr{out[3]}", rc4 in (0, 1), f"rc={rc4}")
    # truncation / bit-flip no crash
    for label, blob in [("trunc-half", out[:len(out)//2]),
                        ("trunc-20B", out[:20])]:
        rct, _, _ = run("hp6merge5", ["d"], blob, HOSTILE)
        check(f"{label} {item}", rct in (0, 1), f"rc={rct}")
    bad = bytearray(out); bad[len(bad)//2] ^= 0xFF
    rcb, _, _ = run("hp6merge5", ["d"], bytes(bad), HOSTILE)
    check(f"bitflip {item}", rcb in (0, 1), f"rc={rcb}")

# merge4 files decode exact in merge5
for item in ITEMS:
    w, h, rgba = data[item]
    rc, out, _ = run("hp6merge4-ref", ["e", str(w), str(h)], rgba,
                     {"HP_TIER": "fast", "HP_MERGE4": "1"})
    rc2, dec, _ = run("hp6merge5", ["d"], out, HOSTILE)
    check(f"merge4-file decodes {item} hdr{out[3]}",
          rc2 == 0 and dec == rgba)

# isolation hdr emission
w, h, rgba = data["alpha-photo"]
rc, out, _ = run("hp6merge5", ["e", str(w), str(h), "--only-fitpred"], rgba,
                 {"HP_TIER": "archive"})
rc2, dec, _ = run("hp6merge5", ["d"], out, HOSTILE)
check("only-fitpred hdr18", rc == 0 and out[3] == 18 and dec == rgba,
      f"size {len(out)}")
w, h, rgba = data["cathedral-nave-mirror"]
rc, out, _ = run("hp6merge5", ["e", str(w), str(h), "--only-cath"], rgba,
                 {"HP_TIER": "archive"})
rc2, dec, _ = run("hp6merge5", ["d"], out, HOSTILE)
check("only-cath hdr19/8=32", rc == 0 and out[3] == 19 and out[8] == 32
      and dec == rgba, f"size {len(out)}")
w, h, rgba = data["alpha-1"]
rc, out, _ = run("hp6merge5", ["e", str(w), str(h), "--only-casc"], rgba,
                 {"HP_TIER": "fast", "HP_ALPHA2": "1",
                  "HP_CASC_CFG": "0,3,64,2,0,1,3,4,62"})
rc2, dec, _ = run("hp6merge5", ["d"], out, HOSTILE)
check("only-casc alpha2 hdr20/8=1", rc == 0 and out[3] == 20 and out[8] == 1
      and dec == rgba, f"size {len(out)}")

# explicit lane-off wins over HP_MERGE5 (mirror: cath off -> no hdr19;
# alpha-photo: fitpred off -> no hdr18)
w, h, rgba = data["cathedral-nave-mirror"]
rc, out, _ = run("hp6merge5", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE5": "1", "HP_CATH": "0"})
check("HP_CATH=0 wins", rc == 0 and out[3] != 19, f"hdr{out[3]} {len(out)}")
w, h, rgba = data["alpha-photo"]
rc, out, _ = run("hp6merge5", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE5": "1", "HP_FITPRED": "0"})
check("HP_FITPRED=0 wins", rc == 0 and out[3] != 18, f"hdr{out[3]} {len(out)}")

print(f"{sum(ok for _, ok in checks)}/{len(checks)} PASS")
sys.exit(0 if all(ok for _, ok in checks) else 1)
