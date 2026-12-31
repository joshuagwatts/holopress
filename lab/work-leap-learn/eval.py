#!/usr/bin/env python3
"""HoloPress leap gate 1 evaluation. Creator: Joshua Garrett Watts / Holowatts.
Kodak is TEST ONLY here. Stages: kodak|int|classical|adapter <ckpt.npz>"""
import os, json, sys, time, math
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
import proto
from proto import Net, features, to_transform, load_rgb, eval_bits, apply_extra, \
    nll_and_grad_out, ROOT, OUT

def merge_results(key, val):
    p = os.path.join(OUT, "results.json")
    d = json.load(open(p)) if os.path.exists(p) else {}
    d[key] = val
    json.dump(d, open(p, "w"), indent=1)
    print(key, json.dumps(val)[:500], flush=True)

def kodak_XR(i):
    rgb = load_rgb(os.path.join(ROOT, "work-kodak", "kodak", f"kodim{i:02d}.png"))
    return features(to_transform(rgb.astype(np.int16)))

def stage_kodak(ckpt):
    net = Net.load(ckpt)
    per = {}
    for i in range(1, 25):
        X, R = kodak_XR(i)
        per[f"kodim{i:02d}"] = eval_bits(net, X, R, chunk=65536)
        print(i, per[f"kodim{i:02d}"], flush=True)
    mean = float(np.mean(list(per.values())))
    merge_results(f"kodak_float_{os.path.basename(ckpt)}",
                  dict(mean_bpsp=mean, per_image=per,
                       vs_cjxl_pct=(mean / 2.885 - 1) * 100))

# ---- int simulation ----
class IntNet:
    """Int8 weights/activations; integer matmuls simulated exactly in float32
    (int8*int8 products, <=80 terms: sums exact in float32)."""
    def __init__(self, net, calib_X):
        self.net = net
        self.q = {}
        for n in ["W1", "W2", "W3"]:
            W = getattr(net, n)
            sw = float(np.abs(W).max()) / 127.0
            self.q[n] = (np.round(W / sw), sw)   # integer values in float array
        self.sx = 3.0 / 127.0
        # calibrate activation steps on clean validation only
        a1 = np.maximum(calib_X @ net.W1 + net.b1, 0)
        a2 = np.maximum(a1 @ net.W2 + net.b2, 0)
        self.sa1 = float(np.percentile(a1, 99.9)) / 127.0
        self.sa2 = float(np.percentile(a2, 99.9)) / 127.0
        self.extra_q = np.round(net.extra * 64) / 64.0
    def forward(self, X):
        net = self.net
        xq = np.round(np.clip(X, -3, 3) / self.sx)
        W1q, sw1 = self.q["W1"]; W2q, sw2 = self.q["W2"]; W3q, sw3 = self.q["W3"]
        a1 = np.maximum((xq @ W1q) * (self.sx * sw1) + net.b1, 0)
        a1q = np.minimum(np.round(a1 / self.sa1), 127)
        a2 = np.maximum((a1q @ W2q) * (self.sa1 * sw2) + net.b2, 0)
        a2q = np.minimum(np.round(a2 / self.sa2), 127)
        out = (a2q @ W3q) * (self.sa2 * sw3) + net.b3
        # quantize outputs: mu 1/16, logs 1/64, wlogit 1/16
        steps = np.tile(np.array([1/16, 1/64, 1/16, 1/64, 1/16], np.float32), 3)
        out = np.round(out / steps) * steps
        return out
    def eval_bits(self, X, R, chunk=65536):
        tot, n = 0.0, 0
        for i in range(0, len(X), chunk):
            out = self.forward(X[i:i+chunk])
            oadj, _ = apply_extra(out, R[i:i+chunk], self.extra_q)
            bits, _ = nll_and_grad_out(oadj, R[i:i+chunk], self.net.mixture)
            tot += bits * 3 * len(X[i:i+chunk]); n += 3 * len(X[i:i+chunk])
        return tot / n

def stage_int(ckpt):
    net = Net.load(ckpt)
    data = proto.Data()
    Xv, Rv = data.val_XR()
    inet = IntNet(net, Xv[::7])
    val_f = eval_bits(net, Xv, Rv); val_i = inet.eval_bits(Xv, Rv)
    print("val float", val_f, "int", val_i, flush=True)
    per = {}
    for i in range(1, 25):
        X, R = kodak_XR(i)
        per[f"kodim{i:02d}"] = inet.eval_bits(X, R)
        print(i, per[f"kodim{i:02d}"], flush=True)
    mean = float(np.mean(list(per.values())))
    merge_results(f"kodak_int_{os.path.basename(ckpt)}",
                  dict(mean_bpsp=mean, per_image=per, val_float=val_f,
                       val_int=val_i, sa1=inet.sa1, sa2=inet.sa2,
                       vs_cjxl_pct=(mean / 2.885 - 1) * 100))

def stage_classical():
    data = proto.Data()
    kod, val = proto.classical_baseline(data)
    merge_results("classical_med_activity_logistic",
                  dict(kodak_bpsp=kod, val_crop_bpsp=val))

# ---- per-image adapter oracle (fit ON test image, bytes counted) ----
def stage_adapter(ckpt):
    net = Net.load(ckpt)
    rng = np.random.default_rng(3)
    results = {}
    for i in [1, 8, 23]:     # pre-committed, not chosen by size
        X, R = kodak_XR(i)
        base = eval_bits(net, X, R, chunk=65536)
        # cache trunk h2 (float16 to save RAM) + base out
        h2s, outs = [], []
        for j in range(0, len(X), 65536):
            out, (_, _, h2) = net.forward(X[j:j+65536])
            h2s.append(h2.astype(np.float16)); outs.append(out)
        H2 = np.concatenate(h2s); OUT0 = np.concatenate(outs)
        del X
        entry = dict(base_bpsp=base)
        for r in [4, 8]:
            A = np.zeros((net.H, r), np.float32)
            Bm = np.zeros((r, 15), np.float32)
            db = np.zeros(15, np.float32)
            params = [A, Bm, db]
            m = [np.zeros_like(p) for p in params]
            v = [np.zeros_like(p) for p in params]
            # small random A so B gets gradient
            A[:] = rng.standard_normal(A.shape).astype(np.float32) * 0.01
            steps = 400
            for step in range(1, steps + 1):
                idx = rng.choice(len(R), 8192, replace=False)
                h = H2[idx].astype(np.float32)
                delta = (h @ A) @ Bm + db
                oadj, _ = apply_extra(OUT0[idx] + delta, R[idx], net.extra)
                bits, gout = nll_and_grad_out(oadj, R[idx], net.mixture)
                gB = (h @ A).T @ gout + 1e-4 * Bm
                gA = h.T @ (gout @ Bm.T) + 1e-4 * A
                gdb = gout.sum(0)
                lr = 5e-3 * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * step / steps)))
                for k, g in enumerate([gA, gB, gdb]):
                    m[k] = 0.9 * m[k] + 0.1 * g
                    v[k] = 0.999 * v[k] + 0.001 * g * g
                    mh = m[k] / (1 - 0.9 ** step); vh = v[k] / (1 - 0.999 ** step)
                    params[k] -= lr * mh / (np.sqrt(vh) + 1e-8)
            # quantize adapter int8 per matrix, re-eval full image
            def quant(M):
                s = float(np.abs(M).max()) / 127.0 + 1e-12
                return np.round(M / s) * s
            Aq, Bq, dbq = quant(A), quant(Bm), quant(db)
            tot, n = 0.0, 0
            for j in range(0, len(R), 65536):
                h = H2[j:j+65536].astype(np.float32)
                delta = (h @ Aq) @ Bq + dbq
                oadj, _ = apply_extra(OUT0[j:j+65536] + delta, R[j:j+65536], net.extra)
                bits, _ = nll_and_grad_out(oadj, R[j:j+65536], net.mixture)
                tot += bits * 3 * len(R[j:j+65536]); n += 3 * len(R[j:j+65536])
            raw = tot / n
            nparams = net.H * r + r * 15 + 15
            nbytes = nparams + 14   # int8 params + 3 scales + header
            incl = raw + 8 * nbytes / n
            entry[f"r{r}"] = dict(raw_bpsp=raw, incl_bytes_bpsp=incl,
                                  adapter_bytes=nbytes, params=nparams)
            print(i, entry, flush=True)
        results[f"kodim{i:02d}"] = entry
    merge_results(f"adapter_oracle_{os.path.basename(ckpt)}", results)

if __name__ == "__main__":
    stage, ckpt = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)
    if stage == "kodak": stage_kodak(ckpt)
    elif stage == "int": stage_int(ckpt)
    elif stage == "classical": stage_classical()
    elif stage == "adapter": stage_adapter(ckpt)
