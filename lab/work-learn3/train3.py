#!/usr/bin/env python3
"""Train learned architecture v2. Config pre-committed in PRECOMMIT.md
(+ CPU-pace amendment). Checkpoint selection on clean val only.
Kodak never touched here.
Usage: train3.py [total_steps] [resume_ckpt.npz resume_step lr]"""
import os, json, math, time, sys
import numpy as np
from proto3 import Net, Data, features, forward, backward, OUT

TOTAL = int(sys.argv[1]) if len(sys.argv) > 1 else 96
BATCH = int(os.environ.get("HP_BATCH", "6"))
TILE = int(os.environ.get("HP_TILE", "64"))
CKPT_EVERY = int(os.environ.get("HP_CKPT", "56"))
data = Data()
Fv = features(data.val_rgb())
print("val px", int(np.prod(Fv["X"].shape[:3])), flush=True)

net = Net(seed=0)
m = {n: np.zeros_like(getattr(net, n)) for n in net.names}
v = {n: np.zeros_like(getattr(net, n)) for n in net.names}
start, base_lr, hist = 0, 4e-3, []
if len(sys.argv) > 3:
    net = Net.load(sys.argv[2]); start = int(sys.argv[3])
    base_lr = float(sys.argv[4]) if len(sys.argv) > 4 else 1e-3
    st = np.load(os.path.join(OUT, f"state_{start}.npz"))
    for n in net.names:
        m[n] = st["m_" + n]; v[n] = st["v_" + n]
    hist = json.load(open(os.path.join(OUT, "train_hist.json")))
    print("resumed at step", start, "lr", base_lr, flush=True)
else:
    print("init val", forward(net, Fv)[0], "params", net.params(),
          "macs/px", net.macs_px(), flush=True)

t0 = time.time(); ema = None
for step in range(start + 1, TOTAL + 1):
    rng = np.random.default_rng(910000 + step)
    F = features(data.batch(rng, BATCH, TILE))
    bits, cache = forward(net, F, train=True)
    grads = backward(net, cache)
    ema = bits if ema is None else 0.9 * ema + 0.1 * bits
    for n in ["W1", "Wrec", "W2", "W3", "Wz", "Wu"]:
        grads[n] = grads[n] + 1e-5 * getattr(net, n)
    gn = math.sqrt(sum(float((g ** 2).sum()) for g in grads.values()))
    scale = min(1.0, 5.0 / (gn + 1e-9))
    prog = (step - start) / max(1, TOTAL - start)
    lr = base_lr * (0.08 + 0.92 * 0.5 * (1 + math.cos(math.pi * prog)))
    for n in net.names:
        g = grads[n] * scale
        m[n] = 0.9 * m[n] + 0.1 * g
        v[n] = 0.999 * v[n] + 0.001 * g * g
        mh = m[n] / (1 - 0.9 ** step); vh = v[n] / (1 - 0.999 ** step)
        setattr(net, n, getattr(net, n) - lr * mh / (np.sqrt(vh) + 1e-8))
    if step % 4 == 0 or step == start + 1:
        print(f"step {step}/{TOTAL} train_ema {ema:.4f} gn {gn:.3f} "
              f"lr {lr:.2e} {time.time()-t0:.0f}s", flush=True)
    if step % CKPT_EVERY == 0 or step == TOTAL:
        vb = forward(net, Fv)[0]
        label = f"{step * BATCH * TILE * TILE / 1e6:.2f}M"
        net.save(os.path.join(OUT, f"ckpt_{label}.npz"))
        np.savez(os.path.join(OUT, f"state_{step}.npz"),
                 **{f"m_{n}": m[n] for n in net.names},
                 **{f"v_{n}": v[n] for n in net.names})
        hist.append(dict(step=step, samples=step * BATCH * TILE * TILE,
                         label=label, train_ema=ema, val_bpsp=vb,
                         elapsed_s=time.time() - t0))
        print("CKPT", hist[-1], flush=True)
        json.dump(hist, open(os.path.join(OUT, "train_hist.json"), "w"), indent=1)
print("done", time.time() - t0, "lin", net.lin.tolist(),
      "extra", net.extra.tolist(), "decay", (1/(1+np.exp(-net.alpha))).tolist())
