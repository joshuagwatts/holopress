#!/usr/bin/env python3
"""Integer eval val28 c256 (primary) + c512 secondary + bridge (work-learn9).
Creator: Joshua Garrett Watts / Holowatts. Protocol: PRECOMMIT.md.
Val28 evaluated once with frozen selected checkpoint/constants:
c256 primary, then c512 descriptive (no gate, no tuning).
Per-item rows local only (per_item.jsonl / per_item_c512.jsonl).
No broad, no Kodak. Usage: eval_val28.py [pool]"""
import os, sys, json, time
import numpy as np
from PIL import Image
from multiprocessing import Pool
HP = os.path.expanduser("~/workspace/holopress")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

def center_crop(a, s):
    h, w = a.shape[:2]; ch, cw = min(s, h), min(s, w)
    y, x = (h - ch) // 2, (w - cw) // 2
    return a[y:y + ch, x:x + cw]

def items():
    rows = [json.loads(l) for l in open(os.path.join(
        HP, "work-leap-learn2/manifest.jsonl"))]
    val = [r for r in rows if r["split"] == "val"]
    assert len(val) == 40
    return [(i, os.path.join(HP, "work-leap-learn2", val[i]["file"]))
            for i in range(12, 40)]

def run_item(args):
    i, p, s = args
    t0 = time.time()
    a = np.asarray(Image.open(p).convert("RGB"))
    rgb = np.ascontiguousarray(center_crop(a, s))
    from int_eval import eval_image_c
    d = eval_image_c(rgb)
    d.update(idx=i, shape=list(rgb.shape), secs=round(time.time() - t0, 1))
    return d

def agg(per):
    tot = sum(d["N"] for d in per)
    a = dict(n_images=len(per), total_px=tot)
    for k in ("total_none", "total_exact", "total_coarse", "switched"):
        a[k.replace("total_", "") + "_bpsp"] = sum(d[k] for d in per) / (3 * tot)
    a["bits_ch_bpsp"] = [sum(d["bits_ch"][ch] for d in per) / (3 * tot)
                         for ch in range(3)]
    a["exact_gain_bpsp"] = a["none_bpsp"] - a["exact_bpsp"]
    a["mode_counts"] = {m: sum(1 for d in per if d["switched_mode"] == m)
                        for m in ("none", "exact", "coarse")}
    for mode in ("exact", "coarse"):
        app = sum(d[mode + "_applied"] for d in per)
        hits = sum(d[mode + "_hits"] for d in per)
        a[mode + "_applied_frac"] = app / tot
        a[mode + "_hit_rate"] = hits / app if app else None
        a[mode + "_keys_mean"] = float(np.mean([d[mode + "_keys"] for d in per]))
    return a

def eval_size(its, s, pool_n):
    ckpt = os.path.join(HERE, "per_item.jsonl" if s == 256
                        else f"per_item_c{s}.jsonl")
    done = {}
    if os.path.exists(ckpt):
        for l in open(ckpt):
            d = json.loads(l); done[d["idx"]] = d
    todo = [(i, p, s) for i, p in its if i not in done]
    print(f"val28 c{s} items {len(its)} done {len(done)} todo {len(todo)}",
          flush=True)
    t0 = time.time()
    if todo:
        with Pool(min(pool_n, len(todo))) as pool:
            for d in pool.imap_unordered(run_item, todo):
                done[d["idx"]] = d
                with open(ckpt, "a") as f:
                    f.write(json.dumps(d) + "\n")
                print(f"c{s}", d["idx"], "none",
                      round(d["total_none"] / (3 * d["N"]), 4),
                      "exact", round(d["total_exact"] / (3 * d["N"]), 4),
                      d["switched_mode"], d["secs"], "s", flush=True)
    per = [done[i] for i, _ in its]
    return agg(per), round(time.time() - t0, 1)

if __name__ == "__main__":
    pool_n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    its = items()
    t0 = time.time()
    a256, e256 = eval_size(its, 256, pool_n)
    out = dict(val28_c256=a256, elapsed_s=e256)
    # bridge: float + QAT-sim host sets-off on c256 crops (labeled tiers)
    from causal import Net, features_causal
    from qat import forward_q
    sel = json.load(open(os.path.join(HERE, "selection.json")))
    net = Net.load(os.path.join(HERE, sel["best_candidate"]["file"]))
    sc = np.load(os.path.join(HERE, "scales.npz"))
    scales = dict(sa1=sc["sa1"], sa2=sc["sa2"])
    tot_f = tot_q = 0.0; tot_px = 0
    for i, p in its:
        a = np.asarray(Image.open(p).convert("RGB"))
        crop = center_crop(a, 256).astype(np.int16)
        F = features_causal(crop[None])
        n = crop.shape[0] * crop.shape[1]
        tot_f += forward_q(net, F)[0] * 3 * n
        tot_q += forward_q(net, F, scales=scales)[0] * 3 * n
        tot_px += n
        print("bridge", i, flush=True)
    out["bridge"] = dict(val28_c256_float_host_bpsp=tot_f / (3 * tot_px),
                         val28_c256_qatsim_host_bpsp=tot_q / (3 * tot_px),
                         val28_px=tot_px,
                         integer_tax_vs_float=a256["none_bpsp"]
                         - tot_f / (3 * tot_px),
                         integer_vs_qatsim=a256["none_bpsp"]
                         - tot_q / (3 * tot_px))
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1)
    print(json.dumps(out, indent=1), flush=True)
    # secondary descriptive c512, same frozen constants, no gate
    a512, e512 = eval_size(its, 512, pool_n)
    out["val28_c512"] = a512
    out["elapsed_c512_s"] = e512
    out["elapsed_total_s"] = round(time.time() - t0, 1)
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))
    print("ALL DONE", round(time.time() - t0), "s", flush=True)
