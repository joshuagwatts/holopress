#!/usr/bin/env python3
"""Train causal host v3 (work-learn8): raw calibration fix.
Creator: Joshua Garrett Watts / Holowatts. Protocol/gates: PRECOMMIT.md.
Learn7 protocol unchanged except (pre-committed): calibrate
per-channel activation scales on val0-11 from phase-A-final RAW
weights (was EMA); EMA decay 0.99 reset to raw at step 32 (was
0.995 from init). Phase A 400 steps unchanged. Phase B QAT
fine-tune with fixed scales. Selection on val0-11 QAT-sim only.
No val28/broad/Kodak. Usage: train.py [--resume]"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import json, math, time, sys, copy
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from causal import Net, Data, features_causal
from qat import forward_q, backward_q, calibrate_scales

BATCH, TILE, HALO = 8, 96, 16
A_STEPS, B_STEPS = 400, 200
TOTAL = A_STEPS + B_STEPS
CKPT_EVERY = 50
WARMUP = 32
PEAK_A, END_A = 1.4e-3, 2.5e-4
PEAK_B, END_B = 3.5e-4, 2e-5
CLIP = 1.0
EMA_DECAY = 0.99
EMA_START = 32  # reset EMA to raw at end of warmup (pre-committed)
WD = 1e-5
MATRIX = ["W1", "Wrec", "W2", "W3", "Wz", "Wu"]

data = Data()
Fv = features_causal(data.val_rgb())  # val0-11 c256, selection/calibration
print("val12 px", int(np.prod(Fv["X"].shape[:3])), flush=True)

def val12_eval(net, scales=None, clips=False):
    tot, npx, c1, c2 = 0.0, 0, 0.0, 0.0
    for i0 in range(0, 12, 6):
        F = {k: v[i0:i0 + 6] for k, v in Fv.items() if isinstance(v, np.ndarray)}
        bits, cache = forward_q(net, F, scales=scales, train=clips)
        n = int(np.prod(F["X"].shape[:3])); tot += bits * 3 * n; npx += n
        if clips:
            c1 += cache["clip1"] * n; c2 += cache["clip2"] * n
    if clips:
        return tot / (3 * npx), c1 / npx, c2 / npx
    return tot / (3 * npx)

def net_from_params(params):
    net = Net(seed=0)
    for n in net.names:
        setattr(net, n, params[n].astype(np.float32).copy())
    return net

def params_of(net):
    return {n: getattr(net, n).astype(np.float32).copy() for n in net.names}

def lr_at(step):
    if step <= A_STEPS:
        if step <= WARMUP:
            return PEAK_A * step / WARMUP
        prog = (step - WARMUP) / (A_STEPS - WARMUP)
        return END_A + (PEAK_A - END_A) * 0.5 * (1 + math.cos(math.pi * prog))
    prog = (step - A_STEPS) / B_STEPS
    return END_B + (PEAK_B - END_B) * 0.5 * (1 + math.cos(math.pi * prog))

mask_halo = np.zeros((BATCH, TILE, TILE), np.float32)
mask_halo[:, HALO:, HALO:TILE - 1] = 1.0  # x=TILE-1 excluded (NE fallback)

net = Net(seed=0)
ema_params = params_of(net)
m = {n: np.zeros_like(getattr(net, n)) for n in net.names}
v = {n: np.zeros_like(getattr(net, n)) for n in net.names}
hist, candidates = [], []
scales = None
start = 0
t0 = time.time()

if "--resume" in sys.argv and os.path.exists(os.path.join(HERE, "resume.npz")):
    st = np.load(os.path.join(HERE, "resume.npz"))
    start = int(st["step"])
    for n in net.names:
        setattr(net, n, st["p_" + n].astype(np.float32))
        ema_params[n] = st["e_" + n].astype(np.float32)
        m[n] = st["m_" + n]; v[n] = st["v_" + n]
    hist = json.load(open(os.path.join(HERE, "train_hist.json")))
    candidates = json.load(open(os.path.join(HERE, "candidates.json")))
    if start >= A_STEPS:
        sc = np.load(os.path.join(HERE, "scales.npz"))
        scales = dict(sa1=sc["sa1"], sa2=sc["sa2"])
    print("resumed at", start, flush=True)
else:
    print("init val12 causal float", val12_eval(net),
          "params", net.params(), "macs/px", net.macs_px(), flush=True)

def save_resume(step):
    np.savez(os.path.join(HERE, "resume.npz"), step=step,
             **{f"p_{n}": getattr(net, n) for n in net.names},
             **{f"e_{n}": ema_params[n] for n in net.names},
             **{f"m_{n}": m[n] for n in net.names},
             **{f"v_{n}": v[n] for n in net.names})
    json.dump(hist, open(os.path.join(HERE, "train_hist.json"), "w"), indent=1)
    json.dump(candidates, open(os.path.join(HERE, "candidates.json"), "w"), indent=1)

def checkpoint(step, phase):
    ema_net = net_from_params(ema_params)
    rec = dict(step=step, phase=phase, elapsed_s=round(time.time() - t0, 1))
    if phase == "A":
        rec["val12_float_raw"] = val12_eval(net)
        rec["val12_float_ema"] = val12_eval(ema_net)
    else:
        rec["val12_qat_raw"], rec["clip1_raw"], rec["clip2_raw"] = \
            val12_eval(net, scales, clips=True)
        rec["val12_qat_ema"], rec["clip1_ema"], rec["clip2_ema"] = \
            val12_eval(ema_net, scales, clips=True)
        rec["val12_float_raw"] = val12_eval(net)
        rec["val12_float_ema"] = val12_eval(ema_net)
        for kind, cand_net, key in [("raw", net, "val12_qat_raw"),
                                    ("ema", ema_net, "val12_qat_ema")]:
            fname = f"ckpt_B{step}_{kind}.npz"
            cand_net.save(os.path.join(HERE, fname))
            candidates.append(dict(file=fname, step=step, kind=kind,
                                   val12_qat=rec[key]))
    print("CKPT", json.dumps(rec), flush=True)
    hist.append(rec)
    save_resume(step)
    return rec

train_ema = None
gn_hist = []
for step in range(start + 1, TOTAL + 1):
    phase = "A" if step <= A_STEPS else "B"
    rng = np.random.default_rng(720000 + step)
    F = features_causal(data.batch(rng, BATCH, TILE))
    mask = None if step % 4 == 0 else mask_halo  # 1/4 full-loss (cold border)
    bits, cache = forward_q(net, F, mask=mask,
                            scales=scales if phase == "B" else None,
                            train=True)
    grads = backward_q(net, cache)
    train_ema = bits if train_ema is None else 0.9 * train_ema + 0.1 * bits
    for n in MATRIX:
        grads[n] = grads[n] + WD * getattr(net, n)
    gn = math.sqrt(sum(float((g ** 2).sum()) for g in grads.values()))
    gn_hist.append(gn)
    scale = min(1.0, CLIP / (gn + 1e-9))
    lr = lr_at(step)
    for n in net.names:
        g = grads[n] * scale
        m[n] = 0.9 * m[n] + 0.1 * g
        v[n] = 0.999 * v[n] + 0.001 * g * g
        mh = m[n] / (1 - 0.9 ** step); vh = v[n] / (1 - 0.999 ** step)
        setattr(net, n, getattr(net, n) - lr * mh / (np.sqrt(vh) + 1e-8))
        if step == EMA_START:
            ema_params[n] = getattr(net, n).astype(np.float32).copy()
        elif step > EMA_START:
            ema_params[n] = (EMA_DECAY * ema_params[n]
                             + (1 - EMA_DECAY) * getattr(net, n)).astype(np.float32)
        # step < EMA_START: EMA tracks nothing yet (pre-warmup);
        # checkpoint val12 EMA before step 32 is not recorded
        # (first checkpoint is step 50, after reset).
    if step % 10 == 0 or step == start + 1:
        print(f"step {step}/{TOTAL} {phase} train_ema {train_ema:.4f} "
              f"gn {gn:.3f} lr {lr:.2e} clip1 {cache['clip1']:.4f} "
              f"clip2 {cache['clip2']:.4f} {time.time()-t0:.0f}s", flush=True)
    if step == A_STEPS:
        checkpoint(step, "A")
        net.save(os.path.join(HERE, "ckpt_Afinal_raw.npz"))
        ema_net = net_from_params(ema_params)
        ema_net.save(os.path.join(HERE, "ckpt_Afinal_ema.npz"))
        cal = calibrate_scales(net, Fv)  # RAW A-final (the fix)
        scales = dict(sa1=cal["sa1"], sa2=cal["sa2"])
        np.savez(os.path.join(HERE, "scales.npz"),
                 sa1=scales["sa1"], sa2=scales["sa2"],
                 sa1_p999=cal["sa1_p999"], sa2_p999=cal["sa2_p999"])
        print("scales sa1 scalar", float(scales["sa1"]),
              "sa2 min/med/max", float(scales["sa2"].min()),
              float(np.median(scales["sa2"])), float(scales["sa2"].max()),
              flush=True)
        for kind, cand_net in [("raw", net), ("ema", ema_net)]:
            fname = f"ckpt_Afinal_{kind}.npz"
            b, c1, c2 = val12_eval(cand_net, scales, clips=True)
            candidates.append(dict(file=fname, step=step, kind="A" + kind,
                                   val12_qat=b, clip1=c1, clip2=c2))
        print("A-final candidates", candidates[-2:], flush=True)
        save_resume(step)
    elif step % CKPT_EVERY == 0 or step == TOTAL:
        checkpoint(step, phase)

gn_arr = np.array(gn_hist)
summary = dict(total_steps=TOTAL, a_steps=A_STEPS, b_steps=B_STEPS,
               batch=BATCH, tile=TILE, halo=HALO,
               calibration="raw A-final", ema_decay=EMA_DECAY,
               ema_start=EMA_START,
               loss_px_per_halo_step=int(mask_halo[0].sum() * BATCH),
               gn_median=float(np.median(gn_arr)) if len(gn_arr) else None,
               gn_p95=float(np.percentile(gn_arr, 95)) if len(gn_arr) else None,
               gn_max=float(gn_arr.max()) if len(gn_arr) else None,
               clip_frac=float((gn_arr > CLIP).mean()) if len(gn_arr) else None,
               elapsed_s=round(time.time() - t0, 1), hist=hist,
               candidates=candidates)
best = min(candidates, key=lambda c: c["val12_qat"])
summary["best_candidate"] = best
json.dump(summary, open(os.path.join(HERE, "selection.json"), "w"), indent=1)
print("done", round(time.time() - t0), "best candidate", best, flush=True)
