#!/usr/bin/env python3
"""work-bitmix compat: plain + HP_MERGE8-only byte-identical to
merge8 ref; deterministic bitmix re-encode; hdr28 truncation /
bit-flip no crash; hdr28 in merge8 decoder no crash; tiny/edge
images round-trip exact (1x1, 1xN, Nx1, const, alpha-varying,
hidden RGB under alpha=0). Creator: Joshua Garrett Watts."""
import os, sys, hashlib, subprocess, random
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
import json
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))

def load(name):
    if name in META:
        w, h = META[name]
        return w, h, open(os.path.join(
            HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
    return flatcorpus.load(name)

def run(binary, args, inp, env):
    e = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    e.update(env)
    p = subprocess.run([os.path.join(BASE, binary)] + args, input=inp,
                       capture_output=True, env=e)
    return p.returncode, p.stdout, p.stderr

fails = []
def check(name, ok, extra=""):
    print(("PASS" if ok else "FAIL"), name, extra, flush=True)
    if not ok: fails.append(name)

# plain + merge8-only byte-identical (archive + fast subset)
for item in ["flat-shapes", "cathedral-nave-helix", "photo-ish",
             "alpha-photo"]:
    w, h, rgba = load(item)
    for tier, env in [("archive", {"HP_TIER": "archive"}),
                      ("archive-m8", {"HP_TIER": "archive",
                                      "HP_MERGE8": "1"}),
                      ("fast", {"HP_TIER": "fast"})]:
        rc1, out1, _ = run("hp6bitmix", ["e", str(w), str(h)], rgba, env)
        rc2, out2, _ = run("hp6merge8-ref", ["e", str(w), str(h)],
                           rgba, env)
        if tier == "archive":
            # Plain archive search is nondeterministic in the merge8
            # base itself (verified: 2 runs of EACH binary on helix,
            # 4 different shas, all size 64182). Off-path claim is
            # therefore same size + both decode SHA-exact.
            ok = rc1 == 0 and rc2 == 0 and len(out1) == len(out2)
            for out in (out1, out2):
                rcd, dec, _ = run("hp6bitmix", ["d"], out, {})
                ok = ok and rcd == 0 and dec == rgba
            check(f"plain-archive size+exact {item}", ok,
                  f"size={len(out1)} ref={len(out2)}")
        else:
            check(f"byte-identical {item} {tier}",
                  rc1 == 0 and rc2 == 0 and out1 == out2,
                  f"size={len(out1)}")

# deterministic + hostile decode, bitmix-only
w, h, rgba = load("cathedral-nave-helix")
sha = hashlib.sha256(rgba).hexdigest()
outs = []
for _ in range(2):
    rc, out, _ = run("hp6bitmix", ["e", str(w), str(h)], rgba,
                     {"HP_TIER": "archive", "HP_BITMIX_ONLY": "1"})
    outs.append(out)
check("deterministic bitmix-only helix", outs[0] == outs[1],
      f"size={len(outs[0])} hdr3={outs[0][3]}")
hostile = {"HP_BITMIX": "0", "HP_BITMIX_CFG": "9,9,9,9,9,9",
           "HP_BITMIX_MASK": "0", "HP_TIER": "edit",
           "HP_MERGE8": "0", "HP_CAND": "none"}
rc, dec, _ = run("hp6bitmix", ["d"], outs[0], hostile)
check("hostile decode hdr28", rc == 0 and
      hashlib.sha256(dec).hexdigest() == sha)
# truncation / bitflip no crash (rc 0 or 1, never signal)
for name, blob in [("trunc-half", outs[0][:len(outs[0]) // 2]),
                   ("trunc-20", outs[0][:20]),
                   ("trunc-9", outs[0][:9])]:
    rc, _, _ = run("hp6bitmix", ["d"], blob, {})
    check(name + " no crash", rc >= 0, f"rc={rc}")
b = bytearray(outs[0]); b[len(b) // 2] ^= 0x40
rc, _, _ = run("hp6bitmix", ["d"], bytes(b), {})
check("bitflip no crash", rc >= 0, f"rc={rc}")
rc, _, _ = run("hp6merge8-ref", ["d"], outs[0], {})
check("hdr28 in merge8 decoder no crash", rc >= 0, f"rc={rc}")

# edge images round-trip via bitmix-only (all trials) + one cfg
random.seed(7)
cases = []
cases.append(("1x1", 1, 1, bytes([10, 20, 30, 255])))
cases.append(("1x64", 1, 64, bytes(random.randrange(256)
                                    for _ in range(256))))
cases.append(("64x1", 64, 1, bytes(random.randrange(256)
                                    for _ in range(256))))
cases.append(("const", 37, 23, bytes([9, 99, 199, 128]) * 37 * 23))
cases.append(("alpha0-hidden", 31, 17,
              b"".join(bytes([random.randrange(256),
                              random.randrange(256),
                              random.randrange(256), 0])
                       for _ in range(31 * 17))))
cases.append(("noise64", 64, 64, bytes(random.randrange(256)
                                        for _ in range(64 * 64 * 4))))
cases.append(("white", 40, 30, bytes([255, 255, 255, 255]) * 1200))
for name, w, h, rgba in cases:
    for env in [{"HP_BITMIX_ONLY": "1"},
                {"HP_BITMIX_ONLY": "1",
                 "HP_BITMIX_CFG": "76,13,255,0,73,1"},
                {"HP_BITMIX_ONLY": "1",
                 "HP_BITMIX_CFG": "80,13,255,128,41,2"},
                {"HP_BITMIX_ONLY": "1",
                 "HP_BITMIX_CFG": "1,15,255,32,9,96,42"},
                {"HP_BITMIX_ONLY": "1",
                 "HP_BITMIX_CFG": "13,15,255,32,201,66,42"}]:
        rc, out, err = run("hp6bitmix", ["e", str(w), str(h)], rgba, env)
        rc2, dec, _ = run("hp6bitmix", ["d"], out, hostile) \
            if rc == 0 else (-1, b"", b"")
        check(f"edge {name} {env.get('HP_BITMIX_CFG','trials')}",
              rc == 0 and rc2 == 0 and dec == rgba,
              f"size={len(out)}")
print("FAILURES", len(fails), fails)
sys.exit(1 if fails else 0)
