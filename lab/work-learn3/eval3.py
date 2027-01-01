#!/usr/bin/env python3
"""Evaluation for learned architecture v2. Kodak TEST ONLY, aggregate in
RESULTS; per-image rows stay in local results.json (not pushed).
Stages: classical | val <ckpt> | kodak <ckpt> | adapter <ckpt>
Order per PRECOMMIT: classical + val/ablations, then Kodak, then adapter."""
import os, json, sys, math, time
import numpy as np
from proto3 import (Net, Data, features, forward, classical, load_rgb,
                    Quant, adjust, loss_gout, EMA_IDX, ROOT, OUT, H)

def merge(key, val):
    p = os.path.join(OUT, "results.json")
    d = json.load(open(p)) if os.path.exists(p) else {}
    d[key] = val
    json.dump(d, open(p, "w"), indent=1)
    print(key, json.dumps(val)[:900], flush=True)

def kodak_rgb(i):
    return load_rgb(os.path.join(ROOT, "work-kodak", "kodak",
                                 f"kodim{i:02d}.png")).astype(np.int16)

def stage_classical():
    data = Data()
    out = {}
    for mode in ["med", "gap"]:
        _, _, ev_rgb, ev_val = classical(data, pred_mode=mode)
        out[mode] = dict(val_bpsp=ev_val())
        print("classical", mode, "val", out[mode]["val_bpsp"], flush=True)
        if mode == "med":
            kod = [ev_rgb(kodak_rgb(i)) for i in range(1, 25)]
            out[mode]["kodak_bpsp"] = float(np.mean(kod))
            out[mode]["kodak_per_image_local_only"] = kod
            print("classical med kodak", out[mode]["kodak_bpsp"], flush=True)
    merge("classical_v2_sg_activity_logistic", out)

def stage_val(ckpt):
    net = Net.load(ckpt); data = Data()
    Fv = features(data.val_rgb())
    res = {}
    t0 = time.time()
    res["val_float"] = forward(net, Fv)[0]
    print("val float", res["val_float"], f"{time.time()-t0:.0f}s", flush=True)
    res["abl_no_state"] = forward(net, Fv, no_state=True)[0]
    print("abl no_state", res["abl_no_state"], flush=True)
    res["abl_no_valueset"] = forward(net, Fv, no_vs=True)[0]
    print("abl no_valueset", res["abl_no_valueset"], flush=True)
    F2 = dict(Fv); X2 = Fv["X"].copy(); X2[..., EMA_IDX] = 0; F2["X"] = X2
    res["abl_no_ema"] = forward(net, F2)[0]
    print("abl no_ema", res["abl_no_ema"], flush=True)
    Fgap = features(data.val_rgb(), pred_mode="gap")
    res["abl_gap_host"] = forward(net, Fgap)[0]
    print("abl gap_host", res["abl_gap_host"], flush=True)
    # int-sim val (calibration on val, EMA fixed-point features)
    quant = Quant(net, Fv)
    Fv_int = features(data.val_rgb(), ema_fixed=True)
    res["val_int"] = forward(net, Fv_int, quant=quant)[0]
    print("val int", res["val_int"], flush=True)
    res["params"] = net.params(); res["macs_px"] = net.macs_px()
    res["decay"] = (1 / (1 + np.exp(-net.alpha))).tolist()
    res["lin"] = net.lin.tolist(); res["extra"] = net.extra.tolist()
    merge(f"val_{os.path.basename(ckpt)}", res)

def stage_kodak(ckpt):
    net = Net.load(ckpt); data = Data()
    Fv = features(data.val_rgb())
    quant = Quant(net, Fv)  # calibrated on clean val only
    per_f, per_i = {}, {}
    t0 = time.time()
    for i in range(1, 25):
        rgb = kodak_rgb(i)[None]
        per_f[f"kodim{i:02d}"] = forward(net, features(rgb))[0]
        per_i[f"kodim{i:02d}"] = forward(net, features(rgb, ema_fixed=True),
                                         quant=quant)[0]
        print(i, round(per_f[f"kodim{i:02d}"], 4),
              round(per_i[f"kodim{i:02d}"], 4), f"{time.time()-t0:.0f}s",
              flush=True)
    mf = float(np.mean(list(per_f.values())))
    mi = float(np.mean(list(per_i.values())))
    merge(f"kodak_{os.path.basename(ckpt)}",
          dict(float_bpsp=mf, int_bpsp=mi, gate_2p80_gap=mi - 2.80,
               vs_cjxl_2p885_pct=(mi / 2.885 - 1) * 100,
               per_image_float_local_only=per_f,
               per_image_int_local_only=per_i, eval_s=time.time() - t0))

MASK = np.tile(np.array([1,1,1,1,1,0,0,0,0,0,0,0], np.float32), 3)

def stage_adapter(ckpt):
    """Per-image low-rank adapter oracle (fit ON test image, bytes counted).
    Pre-committed kodim01/08/23, ranks 4/8."""
    net = Net.load(ckpt)
    rng = np.random.default_rng(3)
    results = {}
    for i in [1, 8, 23]:
        F = features(kodak_rgb(i)[None])
        base, _, (H2, OUT0) = forward(net, F, collect_h2=True)
        R = F["R"].reshape(-1, 3); NR = F["NR"].reshape(-1, 3, 4)
        cand = F["cand"].reshape(-1, 3, 6)
        H2 = (H2 / 16.0).astype(np.float16)  # fixed scale, decoder-known
        entry = dict(base_bpsp=base)
        print(i, "base", base, flush=True)
        for r in [4, 8]:
            A = (rng.standard_normal((H, r)) * 0.01).astype(np.float32)
            Bm = np.zeros((r, 36), np.float32); db = np.zeros(36, np.float32)
            params = [A, Bm, db]
            m = [np.zeros_like(p) for p in params]
            v = [np.zeros_like(p) for p in params]
            steps = 400
            for step in range(1, steps + 1):
                idx = rng.choice(len(R), 8192, replace=False)
                h = H2[idx].astype(np.float32)
                delta = ((h @ A) @ Bm + db) * MASK
                oadj, _ = adjust(OUT0[idx] + delta, R[idx], NR[idx],
                                 net.extra, net.lin)
                _, gout = loss_gout(oadj, R[idx], cand[idx], len(idx))
                gB = (h @ A).T @ gout + 1e-4 * Bm
                gA = h.T @ (gout @ Bm.T) + 1e-4 * A
                gdb = gout.sum(0)
                lr = 2e-3 * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * step / steps)))
                for k, g in enumerate([gA, gB, gdb]):
                    m[k] = 0.9 * m[k] + 0.1 * g
                    v[k] = 0.999 * v[k] + 0.001 * g * g
                    mh = m[k] / (1 - 0.9 ** step); vh = v[k] / (1 - 0.999 ** step)
                    params[k] -= lr * mh / (np.sqrt(vh) + 1e-8)
            def quantize(M):
                s = float(np.abs(M).max()) / 127.0 + 1e-12
                return np.round(M / s) * s
            Aq, Bq, dbq = quantize(A), quantize(Bm), quantize(db)
            tot = 0.0
            for j in range(0, len(R), 65536):
                h = H2[j:j + 65536].astype(np.float32)
                delta = ((h @ Aq) @ Bq + dbq) * MASK
                oadj, _ = adjust(OUT0[j:j + 65536] + delta, R[j:j + 65536],
                                 NR[j:j + 65536], net.extra, net.lin)
                bits, _ = loss_gout(oadj, R[j:j + 65536], cand[j:j + 65536],
                                    len(R), want_grad=False)
                tot += bits
            raw = tot / (3 * len(R))
            nparams = H * r + r * 36 + 36
            nbytes = nparams + 14
            entry[f"r{r}"] = dict(raw_bpsp=raw,
                                  incl_bytes_bpsp=raw + 8 * nbytes / (3 * len(R)),
                                  adapter_bytes=nbytes, params=nparams)
            print(i, f"r{r}", entry[f"r{r}"], flush=True)
        results[f"kodim{i:02d}"] = entry
    merge(f"adapter_oracle_{os.path.basename(ckpt)}", results)

def stage_kodak_int(ckpt):
    net = Net.load(ckpt); data = Data()
    Fv = features(data.val_rgb())
    quant = Quant(net, Fv)
    val_int = forward(net, features(data.val_rgb(), ema_fixed=True), quant=quant)[0]
    print("val int (per-channel scales)", val_int, flush=True)
    per = {}
    t0 = time.time()
    for i in range(1, 25):
        per[f"kodim{i:02d}"] = forward(net, features(kodak_rgb(i)[None], ema_fixed=True), quant=quant)[0]
        print(i, round(per[f"kodim{i:02d}"], 4), f"{time.time()-t0:.0f}s", flush=True)
    mi = float(np.mean(list(per.values())))
    merge(f"kodak_int_v2_{os.path.basename(ckpt)}",
          dict(int_bpsp=mi, val_int=val_int, gate_2p80_gap=mi - 2.80,
               vs_cjxl_2p885_pct=(mi / 2.885 - 1) * 100,
               per_image_int_local_only=per))

if __name__ == "__main__":
    stage = sys.argv[1]
    ckpt = sys.argv[2] if len(sys.argv) > 2 else None
    if stage == "classical": stage_classical()
    elif stage == "val": stage_val(ckpt)
    elif stage == "kodak": stage_kodak(ckpt)
    elif stage == "adapter": stage_adapter(ckpt)
    elif stage == "kodak_int": stage_kodak_int(ckpt)
