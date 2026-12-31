#!/usr/bin/env python3
"""Merge8 compat: plain/HP_MERGE7-only byte-identity vs merge7 ref,
HP_MERGE8 headline sizes (jlm hdr24 flat-art-1 exact-only, pixbit
hdr25 flat-logo-3, holes hdr26 screenshot-1, kodak3 hdr27 helix),
explicit lane-off wins, hostile-env decode, merge7 files decode in
merge8, hdr24-27 in merge7 decoder (no crash), truncation/bit-flip,
determinism, edit-tier identity vs merge7."""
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

HOSTILE = {"HP_MERGE8": "0", "HP_MERGE7": "0", "HP_MERGE6": "0",
           "HP_MERGE5": "0", "HP_MERGE4": "0", "HP_SCOUT2": "3",
           "HP_MIXG": "0", "HP_MIXG_CFG": "9,9,9", "HP_SEARCH": "0",
           "HP_LANES": "8", "HP_GMIX": "1", "HP_CAND": "jlm,holes",
           "HP_TIER": "edit", "HP_ESCMIX": "0", "HP_LONGMATCH": "0",
           "HP_KODAK2": "0", "HP_CPUGATE": "1", "HP_ESC_PROFILE": "49",
           "HP_LM_CHAIN": "1", "HP_PHOTO": "0", "HP_CATH": "0",
           "HP_JLM": "0", "HP_JLM_FORCE": "1", "HP_ONLY_JLM": "1",
           "HP_JLM_DELTA": "1", "HP_PIXBIT": "0", "HP_PIXBIT_FORCE": "1",
           "HP_PIXBIT_CFG": "0", "HP_PIXBIT_MASK": "0",
           "HP_PIXBIT_ONLY": "1", "HP_HOLES": "0", "HP_HOLES_FORCE": "1",
           "HP_KODAK3": "0", "HP_KODAK3_EXT": "127"}

for item in ["cathedral-nave-mirror", "alpha-photo", "flat-shapes", "photo-ish", "alpha-1"]:
    w, h, rgba = load(item)
    for label, env in [("plain", {"HP_TIER": "fast"}),
                       ("merge7only", {"HP_TIER": "fast", "HP_MERGE7": "1"})]:
        rc1, out1, _ = run("hp6merge8", ["e", str(w), str(h)], rgba, env)
        rc2, out2, _ = run("hp6merge7-ref", ["e", str(w), str(h)], rgba, env)
        check(f"{label}-identical {item}", rc1 == 0 and out1 == out2,
              f"{len(out1)} vs {len(out2)}")

blobs = {}
for item, tier, want_size, want_hdr in [
        ("flat-art-1", "fast", 358052, 24),
        ("flat-art-1", "archive", 358053, 24),
        ("screenshot-1", "fast", 278644, 26),
        ("screenshot-1", "archive", 273743, 26),
        ("flat-logo-3", "fast", 23417, 25),
        ("flat-logo-3", "archive", 23417, 25),
        ("cathedral-nave-helix", "fast", 63180, 27),
        ("photo-ish", "fast", 117033, 22)]:
    w, h, rgba = load(item)
    rc, out, err = run("hp6merge8", ["e", str(w), str(h)], rgba,
                       {"HP_TIER": tier, "HP_MERGE8": "1"})
    rc2, dec, _ = run("hp6merge8", ["d"], out, HOSTILE)
    ok = (rc == 0 and len(out) == want_size and out[3] == want_hdr
          and rc2 == 0 and hashlib.sha256(dec).digest() == hashlib.sha256(rgba).digest())
    check(f"merge8-{tier} {item} hdr{want_hdr} {want_size}", ok,
          f"got {len(out)} hdr{out[3] if len(out)>3 else -1} rc{rc}/{rc2}")
    blobs[(item, tier)] = out

# jlm delta env still works and costs +67 B archive (lane measure)
w, h, rgba = load("flat-art-1")
rc, out, _ = run("hp6merge8", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE8": "1", "HP_JLM_DELTA": "1"})
rc2, dec, _ = run("hp6merge8", ["d"], out, HOSTILE)
check("HP_JLM_DELTA=1 flat-art-1 archive 358120 hdr24",
      rc == 0 and len(out) == 358120 and out[3] == 24 and dec == rgba,
      f"got {len(out)} hdr{out[3] if len(out)>3 else -1}")

# determinism + old-decoder behaviour + corruption, hdr24-27
w, h, rgba = load("flat-logo-3")
rc, out, _ = run("hp6merge8", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "fast", "HP_MERGE8": "1"})
check("deterministic flat-logo-3 fast", out == blobs[("flat-logo-3", "fast")])
for label, blob in [("hdr24", blobs[("flat-art-1", "fast")]),
                    ("hdr25", blobs[("flat-logo-3", "fast")]),
                    ("hdr26", blobs[("screenshot-1", "fast")]),
                    ("hdr27", blobs[("cathedral-nave-helix", "fast")])]:
    rc4, _, _ = run("hp6merge7-ref", ["d"], blob, {})
    check(f"{label} in merge7 decoder no crash", rc4 in (0, 1), f"rc={rc4}")
    for tlabel, tb in [("trunc-half", blob[:len(blob)//2]),
                       ("trunc-20B", blob[:20])]:
        rc5, _, _ = run("hp6merge8", ["d"], tb, {})
        check(f"{label} {tlabel} reject", rc5 == 1, f"rc={rc5}")
    bad = bytearray(blob); bad[len(bad)//2] ^= 0xFF
    rc6, _, _ = run("hp6merge8", ["d"], bytes(bad), {})
    check(f"{label} bitflip no crash", rc6 in (0, 1), f"rc={rc6}")

# explicit off wins over HP_MERGE8: all lanes off = merge7 bytes
w, h, rgba = load("photo-ish")
rc, out, _ = run("hp6merge8", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "fast", "HP_MERGE8": "1", "HP_JLM": "0",
                  "HP_PIXBIT": "0", "HP_HOLES": "0", "HP_KODAK3": "0"})
rc2, ref, _ = run("hp6merge7-ref", ["e", str(w), str(h)], rgba,
                  {"HP_TIER": "fast", "HP_MERGE7": "1"})
check("HP_MERGE8 + all lanes off = merge7 bytes",
      rc == 0 and out == ref, f"{len(out)} vs {len(ref)}")
# pixbit off alone: flat-logo-3 back to merge7 winner
w, h, rgba = load("flat-logo-3")
rc, out, _ = run("hp6merge8", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "fast", "HP_MERGE8": "1", "HP_PIXBIT": "0"})
check("HP_PIXBIT=0 flat-logo-3 fast 26132 hdr22",
      rc == 0 and len(out) == 26132 and out[3] == 22,
      f"got {len(out)} hdr{out[3] if len(out)>3 else -1}")

# merge7 file decodes in merge8
w, h, rgba = load("cathedral-nave-mirror")
rc, out, _ = run("hp6merge7-ref", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE7": "1"})
rc2, dec, _ = run("hp6merge8", ["d"], out, HOSTILE)
check("merge7 archive file in merge8 decoder",
      rc == 0 and rc2 == 0 and dec == rgba, f"size {len(out)} hdr{out[3] if len(out)>3 else -1}")

# edit tier byte-identical to merge7 (lanes tier-excluded)
for item in ["flat-shapes", "screenshot-1", "cathedral-nave-mirror", "alpha-photo"]:
    w, h, rgba = load(item)
    rc1, out1, _ = run("hp6merge8", ["e", str(w), str(h)], rgba,
                       {"HP_TIER": "edit", "HP_MERGE8": "1"})
    rc2, out2, _ = run("hp6merge7-ref", ["e", str(w), str(h)], rgba,
                       {"HP_TIER": "edit", "HP_MERGE7": "1"})
    check(f"edit-identical {item}", rc1 == 0 and out1 == out2,
          f"{len(out1)} vs {len(out2)}")

print(f"\n{sum(ok for _, ok in checks)}/{len(checks)} PASS")
sys.exit(0 if all(ok for _, ok in checks) else 1)
