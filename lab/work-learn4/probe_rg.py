#!/usr/bin/env python3
"""Lane C shrinkage probe (PRECOMMIT.md + amendment 3).
Frozen host v2 trunk (int-sim). Train ONLY zero-init correction MLP
[h2, exact-(R,G) feats] -> delta to 12 B params, plus identical
h2-only control (RG feats zeroed). Train split only: 96 train images
(seed 20270101 shuffle), center256, 8192 px/image subsample.
Fixed budget: batch 8192, 1500 Adam steps, lr 2e-3 cosine to 2e-4,
grad clip 5. No val-based selection. Eval once val28 c256:
base/control/RG x none/exact float set_pass accounting.
No Kodak. Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, time, math
import numpy as np
from multiprocessing import Pool

HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.join(HP, "work-learn4"))
sys.path.insert(0, os.path.join(HP, "work-learn3"))
sys.path.insert(0, os.path.join(HP, "work-v3int"))

NET = QUANT = None
def init_worker():
    global NET, QUANT
    from host_collect import load_net_quant
    NET, QUANT = load_net_quant()

def center256(a):
    h, w = a.shape[:2]
    return a[(h - 256) // 2:(h - 256) // 2 + 256,
             (w - 256) // 2:(w - 256) // 2 + 256]

def load_img(split, idx):
    from host_collect import Data
    from PIL import Image
    rows = Data().train if split == "train" else Data().val
    path = os.path.join(HP, "work-leap-learn2", rows[idx]["file"])
    return center256(np.asarray(Image.open(path).convert("RGB"))).astype(np.int16)

def collect_train(idx):
    from host_collect import collect_all
    D = collect_all(NET, load_img("train", idx), QUANT, want_h2=True)
    rng = np.random.default_rng(777000 + idx)
    sel = rng.choice(D["N"], 8192, replace=False)
    return dict(h2=np.rint(D["h2"][sel]).astype(np.uint8), oadjB=D["oadj"][sel, 24:36].astype(np.float32),
                rgb=D["rgb"][sel].astype(np.uint8), rB=D["Rres"][sel, 2].astype(np.float32),
                candB=D["cand"][sel, 2, :].astype(np.float32))

def clip_base(oadjB):
    o = oadjB.copy()
    o[:, 0] = np.clip(o[:, 0], -64, 64); o[:, 1] = np.clip(o[:, 1], -1.5, 5.0)
    o[:, 2] = np.clip(o[:, 2], -64, 64); o[:, 3] = np.clip(o[:, 3], -1.5, 5.0)
    return o

def rg_feats(rgb):
    r = rgb[:, 0].astype(np.float32) / 127.5 - 1.0
    g = rgb[:, 1].astype(np.float32) / 127.5 - 1.0
    return np.stack([r, g, (rgb[:, 0].astype(np.float32)
                             - rgb[:, 1].astype(np.float32)) / 127.5, r * g], -1)

def gout_B(oadjB, rB, candB):
    """bits sum + d bits/d oadjB. Mirrors proto3.loss_gout, B channel only."""
    def sig(x): return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))
    o = oadjB.astype(np.float64); R = rB.astype(np.float64)
    mu1 = np.clip(o[:, 0], -64, 64); ls1 = np.clip(o[:, 1], -1.5, 5.0); s1 = np.exp(ls1)
    a1 = (R + 0.5 - mu1) / s1; b1 = (R - 0.5 - mu1) / s1
    sa1, sb1 = sig(a1), sig(b1); p1 = np.maximum(sa1 - sb1, 1e-12)
    mu2 = np.clip(o[:, 2], -64, 64); ls2 = np.clip(o[:, 3], -1.5, 5.0); s2 = np.exp(ls2)
    a2 = (R + 0.5 - mu2) / s2; b2 = (R - 0.5 - mu2) / s2
    sa2, sb2 = sig(a2), sig(b2); p2 = np.maximum(sa2 - sb2, 1e-12)
    w = sig(o[:, 4]); pm = w * p1 + (1 - w) * p2
    sig_a = sig(o[:, 5]); a_vs = 0.9 * sig_a
    wl = o[:, 6:12]
    ew = np.exp(wl - wl.max(-1, keepdims=True)); wv = ew / ew.sum(-1, keepdims=True)
    hit = (candB == R[:, None]).astype(np.float64)
    mass = (wv * hit).sum(-1)
    p_raw = (1 - a_vs) * pm + a_vs * mass
    p = np.maximum(p_raw, 1.0 / 65536.0)
    bits = float(-np.log2(p).sum())
    active = (p_raw > 1.0 / 65536.0).astype(np.float64)
    dLdp = -active / (p * math.log(2))          # per-sample bits gradient
    dpm = dLdp * (1 - a_vs)
    gout = np.zeros_like(o)
    dsa1 = sa1 * (1 - sa1); dsb1 = sb1 * (1 - sb1)
    # clip masks: derivative wrt pre-clip oadj is 0 where clip binds
    # (ls floor -1.5 binds often; gradcheck caught this, amendment 4)
    gout[:, 0] = dpm * w * (-(dsa1 - dsb1) / s1) * ((o[:, 0] >= -64) & (o[:, 0] <= 64))
    gout[:, 1] = dpm * w * (-(a1 * dsa1 - b1 * dsb1)) * ((o[:, 1] >= -1.5) & (o[:, 1] <= 5.0))
    dsa2 = sa2 * (1 - sa2); dsb2 = sb2 * (1 - sb2)
    gout[:, 2] = dpm * (1 - w) * (-(dsa2 - dsb2) / s2) * ((o[:, 2] >= -64) & (o[:, 2] <= 64))
    gout[:, 3] = dpm * (1 - w) * (-(a2 * dsa2 - b2 * dsb2)) * ((o[:, 3] >= -1.5) & (o[:, 3] <= 5.0))
    gout[:, 4] = dpm * (p1 - p2) * w * (1 - w)
    gout[:, 5] = dLdp * (mass - pm) * 0.9 * sig_a * (1 - sig_a)
    gout[:, 6:12] = (dLdp * a_vs)[:, None] * wv * (hit - mass[:, None])
    return bits, gout.astype(np.float32)

class Correction:
    def __init__(self, seed=4242):
        rng = np.random.default_rng(seed)
        self.W1 = (rng.standard_normal((84, 64)) * math.sqrt(2 / 84)).astype(np.float32)
        self.b1 = np.zeros(64, np.float32)
        self.W2 = np.zeros((64, 12), np.float32)   # zero-init: starts at base host
        self.b2 = np.zeros(12, np.float32)
    def params(self):
        return [self.W1, self.b1, self.W2, self.b2]
    def forward(self, X):
        h = np.maximum(X @ self.W1 + self.b1, 0)
        return h @ self.W2 + self.b2, h
    def delta(self, h2, rgb, use_rg):
        X = np.concatenate([h2.astype(np.float32) / 127.0,
                            rg_feats(rgb) if use_rg
                            else np.zeros((len(rgb), 4), np.float32)], -1)
        return self.forward(X)[0]

def train_arm(data, use_rg, steps=1500, bs=8192):
    net = Correction()
    m = [np.zeros_like(p) for p in net.params()]
    v = [np.zeros_like(p) for p in net.params()]
    rng = np.random.default_rng(999)               # same data order both arms
    Xall = np.concatenate([data["h2"].astype(np.float32) / 127.0,
                           rg_feats(data["rgb"]) if use_rg
                           else np.zeros((len(data["rgb"]), 4), np.float32)], -1)
    hist = []
    for step in range(1, steps + 1):
        sel = rng.choice(len(Xall), bs, replace=False)
        X = Xall[sel]
        delta, h = net.forward(X)
        bits, gout = gout_B(clip_base(data["oadjB"][sel]) + delta, data["rB"][sel],
                            data["candB"][sel])
        gout = gout / bs                            # bits/px gradient
        gW2 = h.T @ gout; gb2 = gout.sum(0)
        gh = (gout @ net.W2.T) * (h > 0)
        gW1 = X.T @ gh; gb1 = gh.sum(0)
        grads = [gW1, gb1, gW2, gb2]
        gn = math.sqrt(sum(float((g ** 2).sum()) for g in grads))
        if gn > 5.0:
            grads = [g * (5.0 / gn) for g in grads]
        lr = 2e-4 + 0.5 * (2e-3 - 2e-4) * (1 + math.cos(math.pi * step / steps))
        for i, p in enumerate(net.params()):
            m[i] = 0.9 * m[i] + 0.1 * grads[i]
            v[i] = 0.999 * v[i] + 0.001 * grads[i] ** 2
            mh = m[i] / (1 - 0.9 ** step); vh = v[i] / (1 - 0.999 ** step)
            p -= lr * mh / (np.sqrt(vh) + 1e-8)
        if step % 250 == 0 or step == 1:
            hist.append((step, bits / bs))
            print(f"  {'RG' if use_rg else 'CTL'} step {step} train B bits/px {bits/bs:.4f}",
                  flush=True)
    return net, hist

MODELS = {}
def eval_val(idx):
    from host_collect import collect_all, make_C
    from learn_v3 import set_pass
    D = collect_all(NET, load_img("val", idx), QUANT, want_h2=True)
    out = dict(idx=idx, N=D["N"], host_bits=D["host_bits"])
    for name, use_rg in (("base", None), ("ctl", False), ("rg", True)):
        if name == "base":
            oadj = D["oadj"]
        else:
            oadj = D["oadj"].copy()
            oadj[:, 24:36] = clip_base(oadj[:, 24:36]) + MODELS[name].delta(
                np.rint(D["h2"]).astype(np.uint8), D["rgb"], use_rg)
        C = make_C(D, oadj)
        none_b, _ = set_pass(C, "none")
        exact_b, stats = set_pass(C, "exact")
        out[name + "_none_bits"] = none_b
        out[name + "_exact_bits"] = exact_b
        out[name + "_switched_bits"] = exact_b if exact_b <= 0.99 * none_b else none_b
        out[name + "_exact_stats"] = stats
    return out

if __name__ == "__main__":
    t0 = time.time()
    rng = np.random.default_rng(20270101)
    train_idx = rng.permutation(600)[:96].tolist()
    print("train idx (first 8)", train_idx[:8], flush=True)
    cache = os.path.join(HP, "work-learn4/probe_train_cache.npz")
    if os.path.exists(cache):
        z = np.load(cache)
        data = {k: z[k] for k in z.files}
        print("train cache loaded", flush=True)
    else:
        with Pool(4, initializer=init_worker) as pool:
            parts = pool.map(collect_train, train_idx)
        data = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
        np.savez(cache, **data)
    print(f"train pixels {len(data['rgb'])} collect {time.time()-t0:.0f}s", flush=True)
    # gradcheck
    sel = np.arange(64)
    b0, g = gout_B(clip_base(data["oadjB"][sel]), data["rB"][sel], data["candB"][sel])
    eps = 1e-3; num = []
    for j in (0, 1, 4, 5, 7):
        pp = clip_base(data["oadjB"][sel]); pp[:, j] += eps
        pm = clip_base(data["oadjB"][sel]); pm[:, j] -= eps
        num.append((gout_B(pp, data["rB"][sel], data["candB"][sel])[0]
                    - gout_B(pm, data["rB"][sel], data["candB"][sel])[0]) / (2 * eps))
    print("gradcheck analytic", [round(float(g[:, j].sum()), 3) for j in (0, 1, 4, 5, 7)],
          "numeric", [round(x, 3) for x in num], flush=True)
    base_bits, _ = gout_B(data["oadjB"], data["rB"], data["candB"])
    print(f"base train B bits/px {base_bits/len(data['rgb']):.4f}", flush=True)
    for name, use_rg in (("ctl", False), ("rg", True)):
        MODELS[name], hist = train_arm(data, use_rg)
        d = MODELS[name].delta(data["h2"], data["rgb"], use_rg)
        bb, _ = gout_B(clip_base(data["oadjB"]) + d, data["rB"], data["candB"])
        print(f"{name} final train B bits/px {bb/len(data['rgb']):.4f} hist {hist}",
              flush=True)
        np.savez(os.path.join(HP, f"work-learn4/probe_{name}.npz"),
                 W1=MODELS[name].W1, b1=MODELS[name].b1,
                 W2=MODELS[name].W2, b2=MODELS[name].b2)
    # eval val28; MODELS must reach workers -> fork inherits globals
    with Pool(4, initializer=init_worker) as pool:
        res = pool.map(eval_val, list(range(12, 40)))
    N = sum(r["N"] for r in res)
    agg = dict(n_images=len(res), total_px=N,
               host_bpsp=sum(r["host_bits"] for r in res) / (3 * N))
    for name in ("base", "ctl", "rg"):
        for mode in ("none", "exact", "switched"):
            agg[f"{name}_{mode}_bpsp"] = sum(
                r[f"{name}_{mode}_bits"] for r in res) / (3 * N)
        agg[f"{name}_set_gain_bpsp"] = agg[f"{name}_none_bpsp"] - agg[f"{name}_exact_bpsp"]
    agg["shrinkage_rg_vs_base"] = 1 - agg["rg_set_gain_bpsp"] / agg["base_set_gain_bpsp"]
    agg["shrinkage_rg_vs_ctl"] = 1 - agg["rg_set_gain_bpsp"] / agg["ctl_set_gain_bpsp"]
    print(json.dumps(agg, indent=1), flush=True)
    json.dump(dict(agg=agg, per_image=res, train_idx=train_idx),
              open(os.path.join(HP, "work-learn4/results_probe.json"), "w"), indent=1)
    print(f"done {time.time()-t0:.0f}s")
