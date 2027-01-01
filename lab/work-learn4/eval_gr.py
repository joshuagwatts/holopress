#!/usr/bin/env python3
"""Per-channel integer CDF bits val28 c256 (true integer switched total)
+ worst CDF-diff diagnostic on val idx33. No Kodak.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json
import numpy as np
from multiprocessing import Pool
HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.join(HP, "work-learn4"))
sys.path.insert(0, os.path.join(HP, "work-learn3"))
NET = QUANT = None
def init_worker():
    global NET, QUANT
    from host_collect import load_net_quant
    NET, QUANT = load_net_quant()
def center256(a):
    h, w = a.shape[:2]
    return a[(h - 256) // 2:(h - 256) // 2 + 256,
             (w - 256) // 2:(w - 256) // 2 + 256]
def run(idx):
    import cdf_int as ci
    from host_collect import collect_all, Data, float_cdf_ref
    from PIL import Image
    rows = Data().val
    path = os.path.join(HP, "work-leap-learn2", rows[idx]["file"])
    rgb = center256(np.asarray(Image.open(path).convert("RGB"))).astype(np.int16)
    D = collect_all(NET, rgb, QUANT)
    out = dict(idx=idx, N=D["N"], host_bits_ch=D["host_bits_ch"])
    for ch in range(3):
        p = ci.oadj_to_int_params(D["oadj"][:, ch * 12:(ch + 1) * 12])
        rmin = (D["Rres"][:, ch] - D["rgb"][:, ch]).astype(np.int64)
        f = ci.f_q20_vec(p["mu1"], p["ls1"], p["mu2"], p["ls2"], p["w_logit"],
                         p["a_logit"], p["wv_logits"],
                         D["cand"][:, ch, :].astype(np.int64), rmin)
        v = D["rgb"][:, ch]; ar = np.arange(len(v))
        for tot in (32768, 65536):
            cdf = ci.cdf_from_f_q20(f, tot=tot)
            out[f"int_bits_ch{ch}_tot{tot}"] = float(
                -np.log2((cdf[ar, v + 1] - cdf[ar, v]) / tot).sum())
        if idx == 33:
            Fcdf, _ = float_cdf_ref(D["oadj"], D["cand"], D["rgb"], D["Rres"],
                                    ch, tot=32768, want_F=True)
            cdf = ci.cdf_from_f_q20(f, tot=32768)
            d = np.abs(cdf - Fcdf)
            i, k = np.unravel_index(np.argmax(d), d.shape)
            out[f"worst_ch{ch}"] = dict(
                diff=int(d[i, k]), px=int(i), k=int(k),
                rgb=D["rgb"][i].tolist(), rres=D["Rres"][i].tolist(),
                oadj_ch=D["oadj"][i, ch * 12:(ch + 1) * 12].tolist(),
                cand=D["cand"][i, ch].tolist())
    return out
if __name__ == "__main__":
    with Pool(4, initializer=init_worker) as pool:
        res = pool.map(run, list(range(12, 40)))
    N = sum(r["N"] for r in res)
    agg = dict(total_px=N)
    for ch in range(3):
        agg[f"host_bpsp_ch{ch}"] = sum(r["host_bits_ch"][ch] for r in res) / (3 * N)
        for tot in (32768, 65536):
            agg[f"int_bpsp_ch{ch}_tot{tot}"] = sum(
                r[f"int_bits_ch{ch}_tot{tot}"] for r in res) / (3 * N)
    agg["worst33"] = {k: r[k] for r in res if r["idx"] == 33
                      for k in r if k.startswith("worst")}
    print(json.dumps(agg, indent=1))
    json.dump(dict(agg=agg, per_image=res),
              open(os.path.join(HP, "work-learn4/results_gr.json"), "w"), indent=1)
