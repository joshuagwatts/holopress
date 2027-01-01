#!/usr/bin/env python3
"""Merge11 compat: plain/HP_MERGE10 byte-identity vs merge10 ref,
merge11-fast byte-identity vs merge10-fast,
hdr31 isolation hostile decode, merge10 file decodes, hdr31 in
merge10 decoder clean reject, truncation/bitflip no-crash, edges.
Creator: Joshua Garrett Watts / Holowatts."""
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
    checks.append(ok); print(("PASS" if ok else "FAIL"), name, detail, flush=True)
HOSTILE = {"HP_MERGE11": "0", "HP_MERGE10": "0", "HP_BITMIX3": "0", "HP_BITMIX": "0",
           "HP_BITMIX_ONLY": "1", "HP_BITMIX_CFG": "9,9",
           "HP_TIER": "edit", "HP_CAND": "none", "HP_SCOUT2": "3"}
sha = lambda b: hashlib.sha256(b).hexdigest()

for name in ("flat-shapes", "cathedral-nave-helix", "photo-ish"):
    w, h, rgba = load(name)
    for tier, env, refenv in (("plain-fast", {"HP_TIER": "fast"}, {"HP_TIER": "fast"}),
                      ("merge10-fast", {"HP_TIER": "fast", "HP_MERGE10": "1"},
                       {"HP_TIER": "fast", "HP_MERGE10": "1"}),
                      ("merge11-fast", {"HP_TIER": "fast", "HP_MERGE11": "1"},
                       {"HP_TIER": "fast", "HP_MERGE10": "1"}),
                      ("plain-archive", {"HP_TIER": "archive"}, {"HP_TIER": "archive"})):
        rc1, o1, _ = run("hp6merge11", ["e", str(w), str(h)], rgba, env)
        rc2, o2, _ = run("hp6merge10-ref", ["e", str(w), str(h)], rgba, refenv)
        if tier == "plain-archive":
            # merge10 host plain-archive is nondeterministic in BOTH
            # binaries (helix mode6: same binary, same size, diff
            # bytes on repeat) -- size equality is the check here.
            check(f"size-ident {name} {tier} (host nondet)", rc1 == 0 and len(o1) == len(o2),
                  f"{len(o1)} vs {len(o2)}")
        else:
            check(f"byte-ident {name} {tier}", rc1 == 0 and o1 == o2,
                  f"{len(o1)} vs {len(o2)}")

# hdr31 isolation: forced cfg9 trial on helix
w, h, rgba = load("cathedral-nave-helix")
rc, out, _ = run("hp6merge11", ["e", str(w), str(h)], rgba,
                 {"HP_TIER": "archive", "HP_MERGE11": "1",
                  "HP_BITMIX_ONLY": "1",
                  "HP_BITMIX_CFG": "13,15,255,64,73,194,42,255,241"})
check("hdr31 isolation helix", rc == 0 and out[3] == 31 and len(out) == 55781,
      f"hdr{out[3] if len(out) > 3 else '?'} size {len(out)}")
rc2, dec, _ = run("hp6merge11", ["d"], out, HOSTILE)
check("hdr31 hostile decode exact", rc2 == 0 and sha(dec) == sha(rgba))
rc3, _, _ = run("hp6merge10-ref", ["d"], out, {})
check("hdr31 in merge10 decoder clean reject", rc3 == 1, f"rc={rc3}")
for cut in (len(out) // 2, 20, 9):
    rc4, _, _ = run("hp6merge11", ["d"], out[:cut], HOSTILE)
    check(f"hdr31 trunc {cut} no-crash", rc4 in (0, 1), f"rc={rc4}")
bad = bytearray(out); bad[len(bad) // 2] ^= 0xFF
rc4, _, _ = run("hp6merge11", ["d"], bytes(bad), HOSTILE)
check("hdr31 bitflip no-crash", rc4 in (0, 1), f"rc={rc4}")
bad = bytearray(out); bad[3] = 33
rc5, _, _ = run("hp6merge11", ["d"], bytes(bad), {})
check("unknown hdr33 clean reject", rc5 == 1, f"rc={rc5}")
bad = bytearray(out); bad[3] = 32
rc5, _, _ = run("hp6merge11", ["d"], bytes(bad), HOSTILE)
check("hdr32 tag on hdr31 payload no-crash", rc5 in (0, 1), f"rc={rc5}")

# hdr32 isolation: forced flathost cfg10=255 trial on flat-art-1
# (319,026 env-form in work-flathost + 1 cfg10 byte = 319,027)
wf, hf, rgbaf = load("flat-art-1")
rc, outf, _ = run("hp6merge11", ["e", str(wf), str(hf)], rgbaf,
                  {"HP_TIER": "archive", "HP_MERGE11": "1",
                   "HP_BITMIX_ONLY": "1",
                   "HP_BITMIX_CFG": "1,11,253,0,9,64,36,255,104,255"})
check("hdr32 isolation flat-art-1", rc == 0 and outf[3] == 32
      and len(outf) == 319027,
      f"hdr{outf[3] if len(outf) > 3 else '?'} size {len(outf)}")
rc2, dec, _ = run("hp6merge11", ["d"], outf, HOSTILE)
check("hdr32 hostile decode exact", rc2 == 0 and sha(dec) == sha(rgbaf))
rc3, _, _ = run("hp6merge10-ref", ["d"], outf, {})
check("hdr32 in merge10 decoder clean reject", rc3 == 1, f"rc={rc3}")
for cut in (len(outf) // 2, 20, 9):
    rc4, _, _ = run("hp6merge11", ["d"], outf[:cut], HOSTILE)
    check(f"hdr32 trunc {cut} no-crash", rc4 in (0, 1), f"rc={rc4}")
bad = bytearray(outf); bad[len(bad) // 2] ^= 0xFF
rc4, _, _ = run("hp6merge11", ["d"], bytes(bad), HOSTILE)
check("hdr32 bitflip no-crash", rc4 in (0, 1), f"rc={rc4}")

# merge10 archive file (helix hdr30) decodes in bitmix3
rc, out10, _ = run("hp6merge10-ref", ["e", str(w), str(h)], rgba,
                   {"HP_TIER": "archive", "HP_MERGE10": "1",
                    "HP_BITMIX_ONLY": "1",
                    "HP_BITMIX_CFG": "13,15,255,32,73,66,42,255"})
rc2, dec, _ = run("hp6merge11", ["d"], out10, HOSTILE)
check("merge10 hdr30 decodes merge11", rc2 == 0 and sha(dec) == sha(rgba),
      f"hdr{out10[3]} size {len(out10)}")

for (w, h, px) in [(1, 1, bytes([9, 8, 7, 0])),
                   (64, 1, bytes(range(256))),
                   (1, 64, bytes([255, 0, 0, 255] * 64)),
                   (16, 16, bytes([0, 0, 0, 0] * 256)),
                   (37, 23, bytes((i * 37) & 255 for i in range(37 * 23 * 4)))]:
    rc, out, _ = run("hp6merge11", ["e", str(w), str(h)], px,
                     {"HP_MERGE11": "1", "HP_BITMIX_ONLY": "1"})
    rc2, dec, _ = run("hp6merge11", ["d"], out, HOSTILE)
    check(f"edge {w}x{h} trials3", rc == 0 and rc2 == 0 and dec == px,
          f"hdr{out[3] if len(out) > 3 else '?'} size {len(out)}")

print("FAILURES", checks.count(False), "/", len(checks))
sys.exit(1 if False in checks else 0)
