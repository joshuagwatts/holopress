#!/usr/bin/env python3
"""Integer eval: val28 c256/c512 + broad classes (work-learn6).
Creator: Joshua Garrett Watts / Holowatts. Protocol: PRECOMMIT.md.
Same pixels/crops as work-v3broad; OI restricted to val28.
Per-item checkpoint jsonl (local only), resume skips finished.
No Kodak, no tuning. Usage: eval_all.py [pool]"""
import os, sys, json, time, glob
import numpy as np
from PIL import Image
from multiprocessing import Pool
HP = os.path.expanduser("~/workspace/holopress")
HERE = os.path.dirname(os.path.abspath(__file__))
CKPT = os.path.join(HERE, "per_item.jsonl")

def center_crop(a, s):
    h, w = a.shape[:2]; ch, cw = min(s, h), min(s, w)
    y, x = (h - ch) // 2, (w - cw) // 2
    return a[y:y + ch, x:x + cw]

def build_items():
    items = []  # (cls,label,kind,path,crop,extra)
    rows = [json.loads(l) for l in open(os.path.join(
        HP, "work-leap-learn2/manifest.jsonl"))]
    val = [r for r in rows if r["split"] == "val"]
    assert len(val) == 40
    for i in range(12, 40):
        p = os.path.join(HP, "work-leap-learn2", val[i]["file"])
        items.append(("oi-val28-c256", f"oi{i:02d}", "img", p, 256, i))
        items.append(("oi-val28-c512", f"oi{i:02d}", "img", p, 512, i))
    for p in sorted(glob.glob(os.path.join(HP, "corpus-drive/photo-*.jpg"))):
        items.append(("photo-drive-c512", os.path.basename(p), "img", p, 512, None))
    for i in range(1, 5):
        items.append(("alpha-rgb-c512", f"alpha-{i}", "img",
                      os.path.join(HP, f"real-frames/alpha-{i}.png"), 512, None))
        items.append(("footage-grain-c512", f"footage-{i}", "img",
                      os.path.join(HP, f"real-frames/footage-{i}.png"), 512, None))
    rgba_dir = os.path.join(HP, "work-cjxl2/corpus")
    meta = json.load(open(os.path.join(rgba_dir, "meta.json")))
    def rgba(cls, name):
        w, h = meta[name]
        items.append((cls, name, "rgba",
                      os.path.join(rgba_dir, name + ".rgba"), None, (w, h)))
    rgba("footage-merge10crop", "footage-1-crop512")
    rgba("footage-merge10crop", "footage-3-crop512")
    rgba("screenshot-full", "screenshot-1")
    rgba("flat-full", "flat-art-1")
    rgba("flat-full", "flat-logo-3")
    for n in ["cathedral-deco-mandala", "cathedral-nave-coffer",
              "cathedral-nave-crypt", "cathedral-nave-curved",
              "cathedral-nave-helix", "cathedral-nave-mirror"]:
        rgba("cathedral6-full", n)
    return items

def run_item(it):
    cls, label, kind, path, crop, extra = it
    t0 = time.time()
    alpha_const = None; alpha0 = None
    if kind == "rgba":
        w, h = extra
        a = np.fromfile(path, np.uint8).reshape(h, w, 4)
        alpha_const = bool((a[..., 3] == a[0, 0, 3]).all())
        alpha0 = float((a[..., 3] == 0).mean())
        rgb = a[..., :3]
    else:
        a = np.asarray(Image.open(path))
        if a.ndim == 3 and a.shape[2] == 4:
            alpha_const = bool((a[..., 3] == a[0, 0, 3]).all())
            alpha0 = float((a[..., 3] == 0).mean())
            a = a[..., :3]
        elif a.ndim == 2:
            a = np.repeat(a[..., None], 3, 2)
        rgb = center_crop(a, crop) if crop else a
    sys.path.insert(0, HERE)
    from int_eval import eval_image_c
    d = eval_image_c(np.ascontiguousarray(rgb))
    d.update(cls=cls, label=label, shape=list(rgb.shape),
             alpha_const=alpha_const, alpha0_frac=alpha0,
             secs=round(time.time() - t0, 1))
    return d

def agg(per):
    tot = sum(d["N"] for d in per)
    a = dict(n_images=len(per), total_px=tot)
    for k in ("total_none", "total_exact", "total_coarse", "switched"):
        a[k.replace("total_", "") + "_bpsp"] = \
            sum(d[k] for d in per) / (3 * tot)
    a["bits_ch_bpsp"] = [sum(d["bits_ch"][ch] for d in per) / (3 * tot)
                         for ch in range(3)]
    a["exact_gain_bpsp"] = a["none_bpsp"] - a["exact_bpsp"]
    a["switched_gain_bpsp"] = a["none_bpsp"] - a["switched_bpsp"]
    a["exact_gain_pct"] = 100 * a["exact_gain_bpsp"] / a["none_bpsp"]
    a["mode_counts"] = {m: sum(1 for d in per if d["switched_mode"] == m)
                        for m in ("none", "exact", "coarse")}
    for mode in ("exact", "coarse"):
        app = sum(d[mode + "_applied"] for d in per)
        hits = sum(d[mode + "_hits"] for d in per)
        a[mode + "_applied_frac"] = app / tot
        a[mode + "_hit_rate"] = hits / app if app else None
        a[mode + "_keys_mean"] = float(np.mean(
            [d[mode + "_keys"] for d in per]))
    return a

if __name__ == "__main__":
    pool_n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    items = build_items()
    done = {}
    if os.path.exists(CKPT):
        for l in open(CKPT):
            d = json.loads(l); done[(d["cls"], d["label"])] = d
    todo = [it for it in items if (it[0], it[1]) not in done]
    print(f"items {len(items)} done {len(done)} todo {len(todo)}", flush=True)
    # primary class first, then largest
    todo.sort(key=lambda it: (it[0] != "oi-val28-c256", -(it[4] or 9999)))
    t0 = time.time()
    with Pool(min(pool_n, max(1, len(todo)))) as pool:
        for d in pool.imap_unordered(run_item, todo):
            done[(d["cls"], d["label"])] = d
            with open(CKPT, "a") as f:
                f.write(json.dumps(d) + "\n")
            print(d["cls"], d["label"], d["shape"],
                  "none", round(d["total_none"] / (3 * d["N"]), 4),
                  "exact", round(d["total_exact"] / (3 * d["N"]), 4),
                  "sw", round(d["switched"] / (3 * d["N"]), 4),
                  d["switched_mode"], d["secs"], "s",
                  f"[{len(done)}/{len(items)} {time.time()-t0:.0f}s]",
                  flush=True)
    per = [done[(it[0], it[1])] for it in items]
    classes = {}
    for cls in sorted(set(d["cls"] for d in per)):
        classes[cls] = agg([d for d in per if d["cls"] == cls])
    flat = [d for d in per if d["cls"] == "flat-full"]
    for d in flat:
        classes["flat-" + d["label"]] = agg([d])
    json.dump(dict(classes=classes, per_item_local_only=per),
              open(os.path.join(HERE, "results.json"), "w"), indent=1)
    for cls, a in classes.items():
        print(cls, "n", a["n_images"], "none", round(a["none_bpsp"], 4),
              "exact", round(a["exact_bpsp"], 4),
              "coarse", round(a["coarse_bpsp"], 4),
              "sw", round(a["switched_bpsp"], 4),
              "gain", round(a["exact_gain_bpsp"], 4),
              a["mode_counts"], flush=True)
    print("ALL DONE", round(time.time() - t0), "s", flush=True)
