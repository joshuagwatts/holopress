#!/usr/bin/env python3
"""merge4 smoke: hash-exact (SHA-256 RGBA, hostile-env decode)
encode/decode per lane-triggering class, hdr emission, lane-alone
gates, plain/HP_MERGE3-only byte-identity vs merge3, hdr12
byte-identity, merge3 files decode in merge4.
Usage: python3 smoke.py [jobs]   (writes smoke.jsonl)"""
import os, sys, json, hashlib, subprocess, time
from concurrent.futures import ThreadPoolExecutor
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, BASE)
from bench import load, clean_env, HOSTILE

# (label, item, binary, env, args, expect_hdr3 or None)
ROWS = []
ITEMS = ["alpha-1", "alpha-photo", "alpha-cathedral",
         "cathedral-nave-mirror", "flat-shapes", "screenshot-1",
         "flat-art-13", "footage-1-crop512", "photo-ish"]
for it in ITEMS:
    ROWS.append((f"merge4-fast", it, "hp6merge4",
                 {"HP_TIER": "fast", "HP_MERGE4": "1"}, [], None))
    ROWS.append((f"merge3-fast", it, "hp6merge3-ref",
                 {"HP_TIER": "fast", "HP_MERGE3": "1"}, [], None))
LANES = [
    ("jcasc-fast", ["cathedral-nave-mirror", "alpha-photo"], {"HP_JCASC": "1"}, 14),
    ("cascgctx-fast", ["alpha-1"], {"HP_CASCGCTX": "1"}, 15),
    ("tilegate-fast", ["alpha-cathedral", "flat-art-13"], {"HP_TILEGATE": "1"}, 16),
    ("photo-fast", ["footage-1-crop512", "photo-ish", "alpha-photo"], {"HP_PHOTO": "1"}, 17),
    ("flatdp-fast", ["screenshot-1", "flat-shapes"], {"HP_FLATDP": "1"}, 13),
]
for label, items, gate, hdr in LANES:
    for it in items:
        env = {"HP_TIER": "fast", "HP_MERGE3": "1"}; env.update(gate)
        ROWS.append((label, it, "hp6merge4", env, [], hdr))
for it in ["cathedral-nave-mirror", "flat-shapes", "alpha-photo",
           "photo-ish", "screenshot-1"]:
    ROWS.append(("plain-fast", it, "hp6merge4", {"HP_TIER": "fast"}, [], None))
    ROWS.append(("plainref-fast", it, "hp6merge3-ref", {"HP_TIER": "fast"}, [], None))
for it in ["cathedral-nave-mirror", "flat-shapes", "alpha-photo", "screenshot-1"]:
    ROWS.append(("merge3only-fast", it, "hp6merge4",
                 {"HP_TIER": "fast", "HP_MERGE3": "1"}, [], None))
# isolation hdr emission
ROWS += [
    ("only-jcasc", "cathedral-nave-mirror", "hp6merge4",
     {"HP_TIER": "fast"}, ["--only-jcasc"], 14),
    ("only-casc-gctx", "alpha-1", "hp6merge4",
     {"HP_CASC_CFG": "0,3,64,2,0,1,3,4,62"}, ["--only-casc"], 15),
    ("only-casc-tilegate", "alpha-cathedral", "hp6merge4",
     {"HP_TILEGATE": "1", "HP_CASC_CFG": "1,2,64,4,1,0,2,0"},
     ["--only-casc"], 16),
    ("only-photo", "footage-1-crop512", "hp6merge4",
     {"HP_TIER": "archive"}, ["--only-photo"], 17),
    ("only-flat2-dp", "screenshot-1", "hp6merge4",
     {"HP_TIER": "fast", "HP_MERGE4": "1"}, ["--only-flat2"], 13),
    ("only-flat2-ref", "screenshot-1", "hp6merge3-ref",
     {"HP_TIER": "fast"}, ["--only-flat2"], 13),
    # hdr12 plain cascade byte-identity pairs
    ("only-casc-d", "alpha-1", "hp6merge4",
     {"HP_CASC_CFG": "0,3,64,2,0,1,3,3"}, ["--only-casc"], 12),
    ("only-casc-d-ref", "alpha-1", "hp6merge3-ref",
     {"HP_CASC_CFG": "0,3,64,2,0,1,3,3"}, ["--only-casc"], 12),
    ("only-casc-j", "cathedral-nave-mirror", "hp6merge4",
     {"HP_CASC_CFG": "1,2,64,4,1,0,2,0"}, ["--only-casc"], 12),
    ("only-casc-j-ref", "cathedral-nave-mirror", "hp6merge3-ref",
     {"HP_CASC_CFG": "1,2,64,4,1,0,2,0"}, ["--only-casc"], 12),
    # archive spot
    ("merge4-archive", "alpha-photo", "hp6merge4",
     {"HP_TIER": "archive", "HP_MERGE4": "1"}, [], 17),
    ("merge3-archive", "alpha-photo", "hp6merge3-ref",
     {"HP_TIER": "archive", "HP_MERGE3": "1"}, [], None),
    ("merge4-archive", "cathedral-nave-mirror", "hp6merge4",
     {"HP_TIER": "archive", "HP_MERGE4": "1"}, [], 14),
    ("merge3-archive", "cathedral-nave-mirror", "hp6merge3-ref",
     {"HP_TIER": "archive", "HP_MERGE3": "1"}, [], None),
]

def one(row):
    label, name, binary, venv, args, expect_hdr = row
    w, h, rgba = load(name)
    sha = hashlib.sha256(rgba).hexdigest()
    t0 = time.time()
    r = subprocess.run([os.path.join(BASE, binary), "e", str(w), str(h)] + args,
                       input=rgba, capture_output=True, env=clean_env(venv))
    out, err = r.stdout, r.stderr.decode(errors="replace")
    rec = {"label": label, "item": name, "size": len(out),
           "hdr3": out[3] if len(out) > 3 else -1,
           "hdr8": out[8] if len(out) > 8 else -1,
           "file_sha": hashlib.sha256(out).hexdigest() if out else None,
           "enc_wall": round(time.time() - t0, 2), "rc": r.returncode,
           "expect_hdr3": expect_hdr,
           "log": [l for l in err.splitlines() if l.startswith("chosen cand")]}
    if r.returncode != 0 or not out:
        rec["pass"] = False; rec["err"] = err[-400:]; return rec
    d = subprocess.run([os.path.join(BASE, binary), "d"], input=out,
                       capture_output=True, env=clean_env(HOSTILE))
    rec["pass"] = d.returncode == 0 and hashlib.sha256(d.stdout).hexdigest() == sha
    # merge3 files must decode in merge4 (and vice versa for hdr<=13)
    if binary == "hp6merge3-ref":
        d2 = subprocess.run([os.path.join(BASE, "hp6merge4"), "d"], input=out,
                            capture_output=True, env=clean_env(HOSTILE))
        rec["pass_in_merge4"] = (d2.returncode == 0
                                 and hashlib.sha256(d2.stdout).hexdigest() == sha)
    if expect_hdr is not None and rec["hdr3"] != expect_hdr:
        rec["pass"] = False; rec["err"] = f"hdr3 {rec['hdr3']} != {expect_hdr}"
    return rec

if __name__ == "__main__":
    jobs = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        rows = list(ex.map(one, ROWS))
    for r in rows:
        print(f"{r['label']:20s} {r['item']:24s} {r['size']:>9d} "
              f"hdr3={r['hdr3']:<3d} hdr8={r['hdr8']:<3d} "
              f"{'PASS' if r['pass'] else 'FAIL'} wall={r['enc_wall']}",
              r.get("log", [""])[0] if r.get("log") else "")
    with open(os.path.join(BASE, "smoke.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    by = {(r["label"], r["item"]): r for r in rows}
    checks = []
    def chk(name, cond):
        checks.append((name, bool(cond)))
        print(("OK  " if cond else "BAD ") + name)
    chk("all hash PASS", all(r["pass"] for r in rows))
    chk("merge3 files decode in merge4",
        all(r.get("pass_in_merge4", True) for r in rows))
    for it in ITEMS:
        chk(f"merge4-fast <= merge3-fast {it}",
            by[("merge4-fast", it)]["size"] <= by[("merge3-fast", it)]["size"])
    for label, items, gate, hdr in LANES:
        for it in items:
            chk(f"{label} <= merge3-fast {it}",
                by[(label, it)]["size"] <= by[("merge3-fast", it)]["size"])
    for it in ["cathedral-nave-mirror", "flat-shapes", "alpha-photo",
               "photo-ish", "screenshot-1"]:
        chk(f"plain byte-identical {it}",
            by[("plain-fast", it)]["file_sha"] == by[("plainref-fast", it)]["file_sha"])
    for it in ["cathedral-nave-mirror", "flat-shapes", "alpha-photo", "screenshot-1"]:
        chk(f"merge3only byte-identical {it}",
            by[("merge3only-fast", it)]["file_sha"] == by[("merge3-fast", it)]["file_sha"])
    chk("hdr12 D byte-identical alpha-1",
        by[("only-casc-d", "alpha-1")]["file_sha"]
        == by[("only-casc-d-ref", "alpha-1")]["file_sha"])
    chk("hdr12 J byte-identical mirror",
        by[("only-casc-j", "cathedral-nave-mirror")]["file_sha"]
        == by[("only-casc-j-ref", "cathedral-nave-mirror")]["file_sha"])
    chk("tilegate hdr8=32",
        by[("only-casc-tilegate", "alpha-cathedral")]["hdr8"] == 32
        and by[("tilegate-fast", "alpha-cathedral")]["hdr8"] == 32)
    chk("merge4 hdr15 alpha-1", by[("merge4-fast", "alpha-1")]["hdr3"] == 15)
    chk("merge4 hdr14 mirror", by[("merge4-fast", "cathedral-nave-mirror")]["hdr3"] == 14)
    chk("merge4 hdr17 alpha-photo/footage/photo-ish",
        all(by[("merge4-fast", it)]["hdr3"] == 17
            for it in ["alpha-photo", "footage-1-crop512", "photo-ish"]))
    chk("merge4 hdr13 screenshot/flat-shapes (flatdp format-free)",
        all(by[("merge4-fast", it)]["hdr3"] == 13
            for it in ["screenshot-1", "flat-shapes"]))
    chk("merge4 archive <= merge3 archive alpha-photo+mirror",
        all(by[("merge4-archive", it)]["size"] <= by[("merge3-archive", it)]["size"]
            for it in ["alpha-photo", "cathedral-nave-mirror"]))
    print("checks", sum(c for _, c in checks), "/", len(checks))
    sys.exit(0 if all(c for _, c in checks) else 1)
