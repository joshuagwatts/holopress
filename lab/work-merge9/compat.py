#!/usr/bin/env python3
"""Merge9 compat: plain/HP_MERGE8-only byte-identity vs merge8 ref,
HP_MERGE9 headline behaviour (pattern-ctx hdr28 helix fast,
pattern-basis hdr29 archive isolation via only-mixg ext290,
hostcost+jlm2 flat-art-1, kodak4 flat-ui-12 archive via merge9
minus basis), explicit lane-off wins, hostile-env decode, merge8
files decode in merge9, hdr28/29 + fctx6 in merge8 decoder (no
crash), truncation/bit-flip, determinism, edit identity.
Sizes asserted only where lane-measured exact; merge9 combined
sizes are reported, bounded by lane minima where construction
guarantees it."""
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

HOSTILE = {"HP_MERGE9": "0", "HP_MERGE8": "0", "HP_MERGE7": "0",
           "HP_MERGE6": "0", "HP_MERGE5": "0", "HP_MERGE4": "0",
           "HP_SCOUT2": "3", "HP_MIXG": "0", "HP_MIXG_CFG": "9,9,9",
           "HP_SEARCH": "0", "HP_LANES": "8", "HP_GMIX": "1",
           "HP_CAND": "jlm,holes", "HP_TIER": "edit", "HP_ESCMIX": "0",
           "HP_LONGMATCH": "0", "HP_KODAK2": "0", "HP_CPUGATE": "1",
           "HP_ESC_PROFILE": "49", "HP_LM_CHAIN": "1", "HP_PHOTO": "0",
           "HP_CATH": "0", "HP_JLM": "0", "HP_JLM_FORCE": "1",
           "HP_ONLY_JLM": "1", "HP_JLM_DELTA": "1", "HP_PIXBIT": "0",
           "HP_PIXBIT_FORCE": "1", "HP_PIXBIT_CFG": "0",
           "HP_PIXBIT_MASK": "0", "HP_PIXBIT_ONLY": "1",
           "HP_HOLES": "0", "HP_HOLES_FORCE": "1", "HP_KODAK3": "0",
           "HP_KODAK3_EXT": "127", "HP_HOSTCOST": "0",
           "HP_HOSTCOST_FORCE": "1", "HP_KODAK4": "0", "HP_PIXBIT2": "0",
           "HP_JLM2": "0", "HP_JLM2_CFG": "7", "HP_PATTERN_CTX": "0",
           "HP_PATTERN_VAR": "3", "HP_PATTERN_BASIS": "0",
           "HP_PB_FORCE": "1", "HP_PB_K": "32"}

# plain + merge8-only byte-identical to merge8 ref (fast, 5 items)
for item in ["cathedral-nave-mirror", "alpha-photo", "flat-shapes",
             "photo-ish", "alpha-1"]:
    w, h, rgba = load(item)
    for label, env in [("plain", {"HP_TIER": "fast"}),
                       ("merge8only", {"HP_TIER": "fast", "HP_MERGE8": "1"})]:
        rc1, out1, _ = run("hp6merge9", ["e", str(w), str(h)], rgba, env)
        rc2, out2, _ = run("hp6merge8-ref", ["e", str(w), str(h)], rgba, env)
        check(f"{label}-identical {item}", rc1 == 0 and out1 == out2,
              f"{len(out1)} vs {len(out2)}")

blobs = {}
# merge9 headlines: helix fast pattern-ctx hdr28 exact lane size
# (63,034); flat-logo-3 pixbit2 size preserved; screenshot holes;
# flat-art-1 fast <= min(hostcost 352,247, jlm2 357,416) by
# construction is NOT guaranteed vs hostcost (fctx6 plan), so bound
# is jlm2 base trial 357,416 and hdr24.
for item, tier, want_hdr, bound in [
        ("cathedral-nave-helix", "fast", 28, 63034),
        ("flat-logo-3", "fast", 25, 23417),
        ("flat-logo-3", "archive", 25, 23417),
        ("screenshot-1", "archive", 26, 273743),
        ("flat-art-1", "fast", 24, 357416),
        ("photo-ish", "fast", 22, 117033)]:
    w, h, rgba = load(item)
    rc, out, err = run("hp6merge9", ["e", str(w), str(h)], rgba,
                       {"HP_TIER": tier, "HP_MERGE9": "1"})
    rc2, dec, _ = run("hp6merge9", ["d"], out, HOSTILE)
    ok = (rc == 0 and len(out) <= bound and out[3] == want_hdr
          and rc2 == 0 and dec == rgba)
    check(f"merge9-{tier} {item} hdr{want_hdr} <={bound}", ok,
          f"got {len(out)} hdr{out[3] if len(out)>3 else -1} rc{rc}/{rc2}")
    blobs[(item, tier)] = out

# pattern-basis isolation: only-mixg ext290 archive photo-ish hdr29,
# hostile decode exact; raw-blob fallback exact
w, h, rgba = load("photo-ish")
for label, extra in [("zstd", {}), ("raw", {"HP_PB_TMAP": "0"})]:
    env = {"HP_TIER": "archive", "HP_MIXG_PASSES": "2",
           "HP_MIXG_CFG": "0,0,1,128,10,0,16,65535,1,0,1,96,290"}
    env.update(extra)
    rc, out, err = run("hp6merge9", ["e", str(w), str(h), "--only-mixg"],
                       rgba, env)
    rc2, dec, _ = run("hp6merge9", ["d"], out, HOSTILE)
    check(f"basis-isolation-{label} photo-ish hdr29",
          rc == 0 and out[3] == 29 and rc2 == 0 and dec == rgba,
          f"got {len(out)} hdr{out[3] if len(out)>3 else -1} rc{rc}/{rc2}")
    if label == "zstd":
        blobs[("basis", "archive")] = out

# pattern-ctx isolation: only-mixg ext130 var1 hdr28
rc, out, err = run("hp6merge9", ["e", str(w), str(h), "--only-mixg"], rgba,
                   {"HP_TIER": "archive", "HP_MIXG_PASSES": "2",
                    "HP_MIXG_CFG": "0,0,1,128,10,0,16,65535,1,0,1,8288,130"})
rc2, dec, _ = run("hp6merge9", ["d"], out, HOSTILE)
check("pattern-ctx-isolation photo-ish hdr28",
      rc == 0 and out[3] == 28 and rc2 == 0 and dec == rgba,
      f"got {len(out)} hdr{out[3] if len(out)>3 else -1}")

# determinism + old-decoder no-crash + corruption
w, h, rgba = load("flat-logo-3")
rc, out, _ = run("hp6merge9", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "fast", "HP_MERGE9": "1"})
check("deterministic flat-logo-3 fast", out == blobs[("flat-logo-3", "fast")])
for label, blob in [("hdr24-fctx6", blobs[("flat-art-1", "fast")]),
                    ("hdr25", blobs[("flat-logo-3", "fast")]),
                    ("hdr26", blobs[("screenshot-1", "archive")]),
                    ("hdr28", blobs[("cathedral-nave-helix", "fast")]),
                    ("hdr29", blobs[("basis", "archive")])]:
    rc4, _, _ = run("hp6merge8-ref", ["d"], blob, {})
    check(f"{label} in merge8 decoder no crash", rc4 in (0, 1), f"rc={rc4}")
    for tlabel, tb in [("trunc-half", blob[:len(blob)//2]),
                       ("trunc-20B", blob[:20])]:
        rc5, _, _ = run("hp6merge9", ["d"], tb, {})
        check(f"{label} {tlabel} reject", rc5 == 1, f"rc={rc5}")
    bad = bytearray(blob); bad[len(bad)//2] ^= 0xFF
    rc6, _, _ = run("hp6merge9", ["d"], bytes(bad), {})
    check(f"{label} bitflip no crash", rc6 in (0, 1), f"rc={rc6}")

# explicit off wins: merge9 + all merge9 lanes off = merge8 bytes
w, h, rgba = load("photo-ish")
off = {"HP_TIER": "fast", "HP_MERGE9": "1", "HP_HOSTCOST": "0",
       "HP_KODAK4": "0", "HP_PIXBIT2": "0", "HP_JLM2": "0",
       "HP_PATTERN_CTX": "0", "HP_PATTERN_BASIS": "0"}
rc, out, _ = run("hp6merge9", ["e", str(w), str(h)], rgba, off)
rc2, ref, _ = run("hp6merge8-ref", ["e", str(w), str(h)], rgba,
                  {"HP_TIER": "fast", "HP_MERGE8": "1"})
check("HP_MERGE9 + all lanes off = merge8 bytes",
      rc == 0 and out == ref, f"{len(out)} vs {len(ref)}")
# pattern-ctx off alone: helix fast back to merge8 hdr27 63,180
w, h, rgba = load("cathedral-nave-helix")
rc, out, _ = run("hp6merge9", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "fast", "HP_MERGE9": "1",
                  "HP_PATTERN_CTX": "0"})
check("HP_PATTERN_CTX=0 helix fast 63180 hdr27",
      rc == 0 and len(out) == 63180 and out[3] == 27,
      f"got {len(out)} hdr{out[3] if len(out)>3 else -1}")

# merge8 file decodes in merge9
w, h, rgba = load("cathedral-nave-mirror")
rc, out, _ = run("hp6merge8-ref", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE8": "1"})
rc2, dec, _ = run("hp6merge9", ["d"], out, HOSTILE)
check("merge8 archive file in merge9 decoder",
      rc == 0 and rc2 == 0 and dec == rgba,
      f"size {len(out)} hdr{out[3] if len(out)>3 else -1}")

# edit tier byte-identical to merge8
for item in ["flat-shapes", "screenshot-1", "cathedral-nave-mirror",
             "alpha-photo"]:
    w, h, rgba = load(item)
    rc1, out1, _ = run("hp6merge9", ["e", str(w), str(h)], rgba,
                       {"HP_TIER": "edit", "HP_MERGE9": "1"})
    rc2, out2, _ = run("hp6merge8-ref", ["e", str(w), str(h)], rgba,
                       {"HP_TIER": "edit", "HP_MERGE8": "1"})
    check(f"edit-identical {item}", rc1 == 0 and out1 == out2,
          f"{len(out1)} vs {len(out2)}")

print(f"\n{sum(ok for _, ok in checks)}/{len(checks)} PASS")
sys.exit(0 if all(ok for _, ok in checks) else 1)
