#!/usr/bin/env python3
"""Fastdec compat: plain/merge11 byte-identity vs merge11 ref
(fast+archive), merge12-off identity, hdr31/32 isolation
unchanged, added-trial hdr32 files read by merge11 decoder,
hdr33 hostile decode + clean-reject in merge11, trunc/bitflip
no-crash, lite edges, merge12 archive flat-shapes spot check.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, hashlib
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

# 1: byte-identity, merge12 binary with merge12 off vs merge11 ref
for item in ("flat-shapes", "cathedral-nave-helix", "photo-ish"):
    w, h, rgba = bench.load(item)
    for label, env in (("plain-fast", {"HP_TIER": "fast"}),
                       ("merge11-fast", {"HP_TIER": "fast", "HP_MERGE11": "1"}),
                       ("merge12off-fast", {"HP_TIER": "fast", "HP_MERGE11": "1",
                                            "HP_MERGE12": "0"}),
                       ("merge11-archive", {"HP_TIER": "archive",
                                            "HP_MERGE11": "1"})):
        if label == "merge11-archive" and item == "photo-ish":
            continue  # CPU; archive identity proven per-item in bench
        rc1, o1, _, _ = run("hp6-fastdec", ["e", str(w), str(h)], rgba, env)
        rc2, o2, _, _ = run("hp6merge11-ref", ["e", str(w), str(h)], rgba, env)
        check(f"byte-ident {item} {label}",
              rc1 == 0 and rc2 == 0 and o1 == o2, f"{len(o1)} vs {len(o2)}")

# 2: hdr31/hdr32 isolation unchanged (merge11 sizes)
w, h, rgba = bench.load("cathedral-nave-helix")
rc, out, _, _ = run("hp6-fastdec", ["e", str(w), str(h)], rgba,
                    {"HP_TIER": "archive", "HP_MERGE11": "1",
                     "HP_BITMIX_ONLY": "1",
                     "HP_BITMIX_CFG": "13,15,255,64,73,194,42,255,241"})
check("hdr31 isolation helix unchanged",
      rc == 0 and out[3] == 31 and len(out) == 55781,
      f"hdr{out[3] if out else '?'} {len(out)}")
rc2, dec, _, _ = run("hp6-fastdec", ["d"], out, bench.HOSTILE)
check("hdr31 hostile decode exact", rc2 == 0 and sha(dec) == sha(rgba))
wf, hf, rgbaf = bench.load("flat-art-1")
rc, outf, _, _ = run("hp6-fastdec", ["e", str(wf), str(hf)], rgbaf,
                     {"HP_TIER": "archive", "HP_MERGE11": "1",
                      "HP_BITMIX_ONLY": "1",
                      "HP_BITMIX_CFG": "1,11,253,0,9,64,36,255,104,255"})
check("hdr32 FH isolation flat-art-1 unchanged",
      rc == 0 and outf[3] == 32 and len(outf) == 319027,
      f"hdr{outf[3] if outf else '?'} {len(outf)}")

# 3: merge12 added trials forced -> merge11 decoder hostile-exact
for item, cfg in (("flat-shapes", "1,15,255,0,9,224,42,239,40,18"),
                  ("cathedral-nave-helix", "13,15,255,64,73,194,42,255,241,27"),
                  ("flat-shapes", "1,15,255,0,9,224,42,239,40,19"),
                  ("flat-shapes", "13,15,255,0,201,66,42,239,241,27"),
                  ("flat-shapes", "2,11,253,0,9,64,36,255,104,255")):
    w, h, rgba = bench.load(item)
    rc, out, _, _ = run("bmh-fastdec", ["e", str(w), str(h)], rgba,
                        {"HP_BITMIX_CFG": cfg})
    rc2, dec, _, _ = run("bmh11-ref", ["d"], out, bench.HOSTILE)
    check(f"merge11-dec added-trial {item} cfg{cfg}",
          rc == 0 and rc2 == 0 and sha(dec) == sha(rgba),
          f"size={len(out)} hdr3={out[3] if out else -1}")

# 4: hdr33 lite isolation + hostile + merge11 clean-reject + damage
for name, cfg in (("cathedral-nave-helix", "13,15,255,64,73,66,42,233,241"),
                  ("flat-art-13", "1,15,255,0,9,0,36,233,96")):
    w, h, rgba = bench.load(name)
    rc, out, _, _ = run("hp6-fastdec", ["e", str(w), str(h)], rgba,
                        {"HP_TIER": "fast", "HP_BITMIX_ONLY": "1",
                         "HP_BITMIX_LITE": "1", "HP_BITMIX_CFG": cfg,
                         "HP_BITMIX_MASK": "0x800f70fd"})
    check(f"hdr33 isolation {name}", rc == 0 and out[3] == 33,
          f"hdr{out[3] if out else '?'} size {len(out)}")
    rc2, dec, _, _ = run("hp6-fastdec", ["d"], out, bench.HOSTILE)
    check(f"hdr33 hostile decode exact {name}",
          rc2 == 0 and sha(dec) == sha(rgba))
    rc3, _, _, _ = run("hp6merge11-ref", ["d"], out, {})
    check(f"hdr33 in merge11 decoder clean reject {name}", rc3 == 1,
          f"rc={rc3}")
    for cut in (len(out) // 2, 20, 9):
        rc4, _, _, _ = run("hp6-fastdec", ["d"], out[:cut], bench.HOSTILE)
        check(f"hdr33 trunc {name} {cut} no-crash", rc4 in (0, 1),
              f"rc={rc4}")
    bad = bytearray(out); bad[len(bad) // 2] ^= 0xFF
    rc4, _, _, _ = run("hp6-fastdec", ["d"], bytes(bad), bench.HOSTILE)
    check(f"hdr33 bitflip {name} no-crash", rc4 in (0, 1), f"rc={rc4}")
    bad = bytearray(out); bad[3] = 34
    rc5, _, _, _ = run("hp6-fastdec", ["d"], bytes(bad), {})
    check(f"unknown hdr34 clean reject {name}", rc5 == 1, f"rc={rc5}")

# 5: lite edges, both trials forced
import random
random.seed(7)
for (w, h) in ((1, 1), (64, 1), (1, 64), (16, 16), (37, 23), (128, 96)):
    rgba = bytes(random.choice((0, 0, 0, 64, 128, 255))
                 for _ in range(w * h * 4))
    for cfg in ("13,15,255,64,73,66,42,233,241",
                "1,15,255,0,9,0,36,233,96"):
        rc, out, _, _ = run("hp6-fastdec", ["e", str(w), str(h)], rgba,
                            {"HP_TIER": "fast", "HP_BITMIX_ONLY": "1",
                             "HP_BITMIX_LITE": "1", "HP_BITMIX_CFG": cfg,
                             "HP_BITMIX_MASK": "0x800f70fd"})
        rc2, dec, _, _ = run("hp6-fastdec", ["d"], out, bench.HOSTILE) \
            if rc == 0 else (1, b"", b"", 0)
        check(f"lite edge {w}x{h} cfg{cfg[:2]}",
              rc == 0 and out[3] == 33 and rc2 == 0 and dec == rgba,
              f"size {len(out)}")

# 6: merge12 host archive + fast spot checks (flat-shapes)
w, h, rgba = bench.load("flat-shapes")
rc, out, _, cpu = run("hp6-fastdec", ["e", str(w), str(h)], rgba,
                      {"HP_TIER": "archive", "HP_MERGE12": "1"})
rc2, dec, _, dcpu = run("hp6-fastdec", ["d"], out, bench.HOSTILE)
check("merge12 host-archive flat-shapes",
      rc == 0 and rc2 == 0 and sha(dec) == sha(rgba),
      f"size={len(out)} hdr3={out[3] if out else -1} enc_cpu={cpu:.1f}")
rc, out, _, cpu = run("hp6-fastdec", ["e", str(w), str(h)], rgba,
                      {"HP_TIER": "fast", "HP_MERGE12": "1"})
rc2, dec, _, dcpu = run("hp6-fastdec", ["d"], out, bench.HOSTILE)
check("merge12 host-fast flat-shapes",
      rc == 0 and rc2 == 0 and sha(dec) == sha(rgba),
      f"size={len(out)} hdr3={out[3] if out else -1} enc_cpu={cpu:.1f}")

# 7: byte-identity vs merge12 harness on synthetic patterns incl
# white/white sentinel pair (key ~0), alpha, random; id/lit/archive cfgs
import random as _r
_r.seed(11)
pats=[]
for (w,h,gen) in [(64,64,lambda x,y:(255,255,255,255)),
                  (64,64,lambda x,y:(255,255,255,x*4)),
                  (53,41,lambda x,y:(x*5%256,y*6%256,90,(x*y)%256)),
                  (37,23,lambda x,y:(_r.randrange(256),_r.randrange(256),_r.randrange(256),255)),
                  (128,96,lambda x,y:((x//16)*30,(y//16)*30,((x//16)^(y//16))*20,255))]:
    pats.append((w,h,b"".join(bytes(gen(x,y)) for y in range(h) for x in range(w))))
for (w,h,rgba) in pats:
    for cfg,lite in [("13,15,255,64,73,66,42,233,241,0","1"),
                     ("1,15,255,0,9,0,36,233,96,0","1"),
                     ("13,15,255,64,73,194,42,255,241,27","0"),
                     ("1,11,253,0,9,64,36,255,104,255","0")]:
        env={"HP_BITMIX_CFG":cfg,"HP_BITMIX_LITE":lite,
             "HP_BITMIX_MASK":"0x800f70fd" if lite=="1" else "0xffffffff"}
        rc1,o1,_,_=run("bmh12",["e",str(w),str(h)],rgba,env)
        rc2,o2,_,_=run("bmh-fastdec",["e",str(w),str(h)],rgba,env)
        rc3,dec,_,_=run("bmh-fastdec",["d"],o1,bench.HOSTILE)
        check(f"synthetic byte-ident {w}x{h} cfg{cfg[:2]} lite{lite}",
              rc1==0 and rc2==0 and o1==o2 and rc3==0 and dec==rgba,
              f"size {len(o1)}")

print("checks", total, "pass", total - fails, "fails", fails)
sys.exit(1 if fails else 0)
