#!/usr/bin/env python3
"""Merge16 synth+N4N10 combined measurement, exact decomposition:
gate = completed bitmix best (hdr35/36 in banked merge15 archive
logs, 20/32); other items never run added trials (best=NULL or
bitmix gate go=0 in merge15 logs), size/CPU merge15-exact.
On gated items, tournament order = synth trials (hdr37 cfg13,
band gate 0.30-0.60 B/px) -> N4N10 trials (hdr38 cfg14=3) ->
combined synth+N4 trials (hdr38 cfg13+cfg14=3, band gate),
exact abort vs tightening incumbent payload, min-selection.
Measured via bmh forced cfg (cfg..cfg12,cfg13,cfg14) +
HP_BITMIX_LIMIT, same abort rule/order. Winner files hostile-
decoded SHA-256 exact; merge15 harness must clean-reject
hdr37/38. Enc CPU = banked merge15 + measured trial CPU;
dec CPU = banked with win items replaced (cross-session).
Usage: bench_trials.py [jobs] [items-csv]
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, hashlib
from concurrent.futures import ThreadPoolExecutor
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, BASE)
import bench as B

SYNTH = [("A9", [13,15,255,0,201,66,42,239,241,27,0,59], 9),
         ("C9", [13,15,191,64,73,226,42,155,241,31,61,27], 9),
         ("A7", [13,15,255,0,201,66,42,239,241,27,0,59], 7)]
N4 = [("A-tempgenT8", [13,15,255,0,201,66,42,239,241,27,0,59]),
      ("D-fc-scr",    [0,207,255,0,9,160,42,143,40,18,1,26]),
      ("E-fc-helix",  [13,15,191,64,73,226,42,155,241,31,61,27]),
      ("F-fc-flat",   [2,15,253,0,9,64,36,159,248,191,29,255])]
REF15 = {r["item"]: r for r in
         (json.loads(l) for l in open(os.path.join(BASE, "ref-merge15-archive.jsonl")))}
ARCHIVE = B.ARCHIVE
GATED = [n for n in ARCHIVE if REF15[n]["hdr3"] in (35, 36)]
HOSTILE = dict(B.HOSTILE)

def clean(extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update(extra); return env

def one(name):
    w, h, rgba = B.load(name)
    sha = hashlib.sha256(rgba).hexdigest()
    inc = REF15[name]["size"]
    band = REF15[name]["hdr3"] >= 35 and \
        0.30 <= (inc - 9) / (w * h) <= 0.60
    limit = inc - 9
    best = None; trials = []
    seq = []
    if band:
        seq += [("synth-" + c, cfg, m, 0, 37) for c, cfg, m in SYNTH]
    seq += [("n4n10-" + c, cfg, 0, 3, 38) for c, cfg in N4]
    if band:
        seq += [("synthn4-" + c, cfg, m, 3, 38) for c, cfg, m in SYNTH]
    stage_best = {}
    for cname, cfg, cfg13, cfg14, hdr in seq:
        env = clean({"HP_BITMIX_CFG": ",".join(map(str, cfg + [cfg13, cfg14])),
                     "HP_BITMIX_LIMIT": str(limit)})
        rc, out, err, wall, cpu, rss = B.run_rusage(
            [os.path.join(BASE, "bmh"), "e", str(w), str(h)], rgba, env)
        size = len(out) if rc == 0 and out else 0
        trials.append({"cfg": cname, "size": size,
                       "enc_cpu": round(cpu, 3), "rc": rc})
        if size and size < (best[0] if best else inc):
            best = (size, out, cname, hdr)
            limit = size - 9
        stage = cname.split("-")[0]
        stage_best[stage] = best[0] if best else inc
    row = {"item": name, "incumbent": inc, "band": band,
           "trials": trials,
           "trial_cpu": round(sum(t["enc_cpu"] for t in trials), 3),
           "size": best[0] if best else inc,
           "win_cfg": best[2] if best else None,
           "hdr3": best[3] if best else REF15[name]["hdr3"],
           "stage_best": stage_best}
    if best:
        rc2, dec, derr, dwall, dcpu, _ = B.run_rusage(
            [os.path.join(BASE, "bmh"), "d"], best[1], clean(HOSTILE))
        row["dec_cpu"] = round(dcpu, 3)
        row["pass"] = rc2 == 0 and hashlib.sha256(dec).hexdigest() == sha
        rc3, _, _, _, _, _ = B.run_rusage(
            [os.path.join(BASE, "bmhmerge15-ref"), "d"], best[1], clean(HOSTILE))
        row["old_reject_rc"] = rc3
        fn = os.path.join(BASE, f"win-{name}.hp")
        open(fn, "wb").write(best[1])
        row["file_sha"] = hashlib.sha256(best[1]).hexdigest()[:16]
    else:
        row["dec_cpu"] = REF15[name]["dec_cpu"]
        row["pass"] = True
    print(name, "inc", inc, "->", row["size"], row["win_cfg"],
          "hdr", row["hdr3"], "trial_cpu", row["trial_cpu"],
          "PASS" if row["pass"] else "FAIL", flush=True)
    return row

if __name__ == "__main__":
    jobs = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    items = sys.argv[2].split(",") if len(sys.argv) > 2 else GATED
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        rows = list(ex.map(one, items))
    with open(os.path.join(BASE, "trials.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    rs = {r["item"]: r for r in rows}
    def tot(get):
        return sum(get(rs[n]) if n in rs else REF15[n]["size"] for n in ARCHIVE)
    base_enc = sum(REF15[n]["enc_cpu"] for n in ARCHIVE)
    base_dec = sum(REF15[n]["dec_cpu"] for n in ARCHIVE)
    size = tot(lambda r: r["size"])
    w_ = sum(1 for n in ARCHIVE if (rs[n]["size"] if n in rs else REF15[n]["size"]) < REF15[n]["size"])
    t_ = sum(1 for n in ARCHIVE if (rs[n]["size"] if n in rs else REF15[n]["size"]) == REF15[n]["size"])
    enc = base_enc + sum(r["trial_cpu"] for r in rows)
    dec = base_dec - sum(REF15[n]["dec_cpu"] for n in rs if rs[n]["win_cfg"]) \
        + sum(r["dec_cpu"] for r in rows if r["win_cfg"])
    print("gated", len(GATED), "measured", len(rows), "archive", len(ARCHIVE))
    print("merge15", sum(REF15[n]["size"] for n in ARCHIVE),
          "merge16sn", size, "delta", size - 4344545,
          "W/T/L", w_, t_, 32 - w_ - t_,
          "enc_cpu", round(enc, 2), "trial_cpu",
          round(sum(r["trial_cpu"] for r in rows), 2),
          "dec_cpu", round(dec, 2),
          "pass", sum(r["pass"] for r in rows), "/", len(rows))
    for stage in ("synth", "n4n10", "synthn4"):
        print(stage, "cumulative", tot(lambda r, s=stage: r["stage_best"].get(s, r["incumbent"] if s=="synth" else r["size"])))
    for n in ARCHIVE:
        if n in rs and rs[n]["win_cfg"]:
            print("  win", n, REF15[n]["size"], "->", rs[n]["size"],
                  rs[n]["win_cfg"], "hdr", rs[n]["hdr3"],
                  "dec", rs[n]["dec_cpu"],
                  "old_reject", rs[n].get("old_reject_rc"))
