#!/usr/bin/env python3
"""Bit ledger reps: force winning bitmix cfg via copied harness
(HP_BITMIX_STATS widened to all stages), verify size == merge14 archive
size and SHA-256 exact decode. Stage classes per PRECOMMIT.md.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib, subprocess, re
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
ARCH = {json.loads(l)["item"]: json.loads(l)
        for l in open(os.path.join(HP, "work-merge14/archive.jsonl"))}

# winning cfg per rep, from work-merge14/archive.jsonl trial logs +
# trials_h3/trials_fc tables in bitmix.inc.c (holes3/flatclose)
REPS = {
 # hdr32 trial8
 "cathedral-nave-mirror": "13,15,255,0,201,66,42,239,241,27",
 "flat-ui-12": "13,15,255,0,201,66,42,239,241,27",
 # hdr36 flatclose trial1 / trial0 / trial2
 "cathedral-nave-helix": "13,15,191,64,73,226,42,155,241,31,61,27",
 "flat-logo-3": "13,15,191,64,73,226,42,155,241,31,61,27",
 "flat-logo-alpha-4": "13,15,191,64,73,226,42,155,241,31,61,27",
 "screenshot-1": "0,207,255,0,9,160,42,143,40,18,1,26",
 "flat-art-1": "2,15,253,0,9,64,36,159,248,191,29,255",
 # hdr35 holes3 trial1
 "cathedral-nave-curved": "13,15,191,64,73,226,42,155,241,31,61,11",
 "flat-art-13": None,  # filled below if log shows holes3 t1
}
REPS["flat-art-13"] = "0,207,255,0,9,160,42,143,40,18,1,10"  # holes3 trial0

def load(name):
    if name in META:
        w, h = META[name]
        return w, h, open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
    return flatcorpus.load(name)

def run_rep(name, cfg):
    w, h, rgba = load(name)
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update({"HP_BITMIX_CFG": cfg, "HP_BITMIX_STATS": "1"})
    p = subprocess.run([os.path.join(BASE, "bmh"), "e", str(w), str(h)],
                       input=rgba, capture_output=True, env=env)
    if p.returncode != 0:
        return {"item": name, "error": p.stderr.decode(errors="replace")[-400:]}
    enc = p.stdout
    d = subprocess.run([os.path.join(BASE, "bmh"), "d"], input=enc,
                       capture_output=True,
                       env={k: v for k, v in env.items() if not k.startswith("HP_")})
    sha_ok = d.returncode == 0 and hashlib.sha256(d.stdout).hexdigest() == \
        hashlib.sha256(rgba).hexdigest()
    stages = {}
    for m in re.finditer(r"stat stage(\d+) cnt(\d+) one(\d+) bits(\d+)",
                         p.stderr.decode(errors="replace")):
        stages[int(m.group(1))] = {"cnt": int(m.group(2)), "bits": int(m.group(4))}
    def cls_bits(pred):
        return sum(v["bits"] for s, v in stages.items() if pred(s))
    copy_b = cls_bits(lambda s: s < 16 or 144 <= s < 160)
    pal_b = cls_bits(lambda s: 16 <= s < 40 or 128 <= s < 144)
    run_b = cls_bits(lambda s: 40 <= s < 42)
    lit_b = cls_bits(lambda s: 48 <= s < 128)
    other_b = cls_bits(lambda s: not (s < 42 or 48 <= s < 160))
    lit_ch = [cls_bits(lambda s, c=c: 48 + c * 20 <= s < 48 + (c + 1) * 20)
              for c in range(4)]
    meter_bytes = (copy_b + pal_b + run_b + lit_b + other_b) / 8
    # payload side: total - 9 outer header - stream; stream ~= meter+flush.
    # cfg bytes etc are in payload before stream: side = size-9-meter-flush,
    # flush unknown ~<=5B; report side as size-9-meter (upper bound).
    return {"item": name, "cfg": cfg, "w": w, "h": h, "size": len(enc),
            "merge14_size": ARCH[name]["size"], "hdr3": enc[3],
            "sha_exact": sha_ok,
            "copy_bytes": copy_b / 8, "palette_id_bytes": pal_b / 8,
            "run_bytes": run_b / 8, "literal_bytes": lit_b / 8,
            "literal_ch_bytes": [x / 8 for x in lit_ch],
            "other_bytes": other_b / 8, "meter_bytes": meter_bytes,
            "side_plus_flush_bytes": len(enc) - 9 - meter_bytes,
            "header_bytes": 9}

if __name__ == "__main__":
    names = sys.argv[1].split(",") if len(sys.argv) > 1 else \
        [k for k, v in REPS.items() if v]
    mode = "a" if os.environ.get("APPEND") else "w"
    with open(os.path.join(BASE, "ledger.jsonl"), mode) as f:
        for name in names:
            r = run_rep(name, REPS[name])
            f.write(json.dumps(r) + "\n"); f.flush()
            print(json.dumps(r), flush=True)
