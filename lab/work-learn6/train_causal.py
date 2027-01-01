#!/usr/bin/env python3
"""Train causal host (work-learn6). Protocol replicated from host v2
(work-learn3/train3.py) except causal features + fixed EMA; see
PRECOMMIT.md. Checkpoint selection on val0-11 only. No Kodak/val28.
Usage: train_causal.py [--resume STEP]"""
import os
os.environ["OMP_NUM_THREADS"] = "2"
os.environ["OPENBLAS_NUM_THREADS"] = "2"
import json, math, time, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from causal import Net, Data, forward, backward, features_causal

BATCH, TILE, CKPT_EVERY = 6, 64, 56
PHASES = [(448, 4e-3), (560, 1e-3)]  # (end_step, base_lr)
data = Data()
Fv = features_causal(data.val_rgb())  # val0-11 center256, selection only
print("val12 px", int(np.prod(Fv["X"].shape[:3])), flush=True)

start = 0
net = Net(seed=0)
m = {n: np.zeros_like(getattr(net, n)) for n in net.names}
v = {n: np.zeros_like(getattr(net, n)) for n in net.names}
hist = []
if "--resume" in sys.argv:
    start = int(sys.argv[sys.argv.index("--resume") + 1])
    net = Net.load(os.path.join(HERE, f"ckpt_{start}.npz"))
    st = np.load(os.path.join(HERE, f"state_{start}.npz"))
    for n in net.names:
        m[n] = st["m_" + n]; v[n] = st["v_" + n]
    hist = json.load(open(os.path.join(HERE, "train_hist.json")))
    hist = [h for h in hist if h["step"] <= start]
    print("resumed at", start, flush=True)
else:
    print("init val12 causal float", forward(net, Fv)[0],
          "params", net.params(), "macs/px", net.macs_px(), flush=True)

def phase_of(step):
    prev = 0
    for end, lr in PHASES:
        if step <= end:
            return prev, end, lr
        prev = end
    raise ValueError(step)

t0 = time.time(); ema = None
for step in range(start + 1, 561):
    rng = np.random.default_rng(910000 + step)
    F = features_causal(data.batch(rng, BATCH, TILE))
    bits, cache = forward(net, F, train=True)
    grads = backward(net, cache)
    ema = bits if ema is None else 0.9 * ema + 0.1 * bits
    for n in ["W1", "Wrec", "W2", "W3", "Wz", "Wu"]:
        grads[n] = grads[n] + 1e-5 * getattr(net, n)
    gn = math.sqrt(sum(float((g ** 2).sum()) for g in grads.values()))
    scale = min(1.0, 5.0 / (gn + 1e-9))
    pstart, pend, base_lr = phase_of(step)
    prog = (step - pstart) / (pend - pstart)
    lr = base_lr * (0.08 + 0.92 * 0.5 * (1 + math.cos(math.pi * prog)))
    for n in net.names:
        g = grads[n] * scale
        m[n] = 0.9 * m[n] + 0.1 * g
        v[n] = 0.999 * v[n] + 0.001 * g * g
        mh = m[n] / (1 - 0.9 ** step); vh = v[n] / (1 - 0.999 ** step)
        setattr(net, n, getattr(net, n) - lr * mh / (np.sqrt(vh) + 1e-8))
    if step % 8 == 0 or step == start + 1:
        print(f"step {step}/560 train_ema {ema:.4f} gn {gn:.3f} "
              f"lr {lr:.2e} {time.time()-t0:.0f}s", flush=True)
    if step % CKPT_EVERY == 0:
        vb = forward(net, Fv)[0]
        net.save(os.path.join(HERE, f"ckpt_{step}.npz"))
        np.savez(os.path.join(HERE, f"state_{step}.npz"),
                 **{f"m_{n}": m[n] for n in net.names},
                 **{f"v_{n}": v[n] for n in net.names})
        hist.append(dict(step=step, samples=step * BATCH * TILE * TILE,
                         train_ema=float(ema), val12_bpsp=float(vb),
                         elapsed_s=time.time() - t0))
        print("CKPT", hist[-1], flush=True)
        json.dump(hist, open(os.path.join(HERE, "train_hist.json"), "w"),
                  indent=1)
best = min(hist, key=lambda h: (h["val12_bpsp"], h["step"]))
print("done", round(time.time() - t0), "best val12 ckpt", best, flush=True)
json.dump(dict(best=best, hist=hist),
          open(os.path.join(HERE, "selection.json"), "w"), indent=1)
