#!/usr/bin/env python3
"""Train causal host (work-learn9): longer phase-A, post-hoc raw cal.
Creator: Joshua Garrett Watts / Holowatts. Protocol/gates: PRECOMMIT.md.
Learn8 protocol except (pre-committed): phase A float 1000 steps
(warmup32 -> 1.4e-3 cosine -> 5e-5), phase-B QAT dropped, EMA
dropped. Candidates raw steps 500..1000 every 50; after training
each candidate is raw-calibrated on val0-11 (own scales) and
scored by val12 QAT-sim; selection = min, tie -> earlier.
No val28/broad/Kodak. Usage: train.py [--resume]"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import json, math, time, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from causal import Net, Data, features_causal
from qat import forward_q, backward_q, calibrate_scales

BATCH, TILE, HALO = 8, 96, 16
A_STEPS = 1000
TOTAL = A_STEPS
CKPT_EVERY = 50
CAND_FROM = 500
WARMUP = 32
PEAK_A, END_A = 1.4e-3, 5e-5
CLIP = 1.0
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

def lr_at(step):
    if step <= WARMUP:
        return PEAK_A * step / WARMUP
    prog = (step - WARMUP) / (A_STEPS - WARMUP)
    return END_A + (PEAK_A - END_A) * 0.5 * (1 + math.cos(math.pi * prog))

mask_halo = np.zeros((BATCH, TILE, TILE), np.float32)
mask_halo[:, HALO:, HALO:TILE - 1] = 1.0  # x=TILE-1 excluded (NE fallback)

net = Net(seed=0)
m = {n: np.zeros_like(getattr(net, n)) for n in net.names}
v = {n: np.zeros_like(getattr(net, n)) for n in net.names}
hist = []
start = 0
t0 = time.time()

if "--resume" in sys.argv and os.path.exists(os.path.join(HERE, "resume.npz")):
    st = np.load(os.path.join(HERE, "resume.npz"))
    start = int(st["step"])
    for n in net.names:
        setattr(net, n, st["p_" + n].astype(np.float32))
        m[n] = st["m_" + n]; v[n] = st["v_" + n]
    hist = json.load(open(os.path.join(HERE, "train_hist.json")))
    print("resumed at", start, flush=True)
else:
    print("init val12 causal float", val12_eval(net),
          "params", net.params(), "macs/px", net.macs_px(), flush=True)

def save_resume(step):
    np.savez(os.path.join(HERE, "resume.npz"), step=step,
             **{f"p_{n}": getattr(net, n) for n in net.names},
             **{f"m_{n}": m[n] for n in net.names},
             **{f"v_{n}": v[n] for n in net.names})
    json.dump(hist, open(os.path.join(HERE, "train_hist.json"), "w"), indent=1)

def checkpoint(step):
    rec = dict(step=step, phase="A", elapsed_s=round(time.time() - t0, 1),
               val12_float_raw=val12_eval(net), lr=lr_at(step))
    if step >= CAND_FROM:
        fname = f"ckpt_A{step}_raw.npz"
        net.save(os.path.join(HERE, fname))
        rec["candidate_file"] = fname
    print("CKPT", json.dumps(rec), flush=True)
    hist.append(rec)
    save_resume(step)
    return rec

train_ema = None
gn_hist = []
for step in range(start + 1, TOTAL + 1):
    rng = np.random.default_rng(720000 + step)
    F = features_causal(data.batch(rng, BATCH, TILE))
    mask = None if step % 4 == 0 else mask_halo  # 1/4 full-loss (cold border)
    bits, cache = forward_q(net, F, mask=mask, scales=None, train=True)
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
    if step % 10 == 0 or step == start + 1:
        print(f"step {step}/{TOTAL} A train_ema {train_ema:.4f} "
              f"gn {gn:.3f} lr {lr:.2e} {time.time()-t0:.0f}s", flush=True)
    if step % CKPT_EVERY == 0 or step == TOTAL:
        checkpoint(step)

# --- selection: per-candidate post-hoc raw calibration on val0-11 ---
candidates = []
for rec in hist:
    if rec["step"] < CAND_FROM:
        continue
    fname = rec["candidate_file"]
    cand_net = Net.load(os.path.join(HERE, fname))
    cal = calibrate_scales(cand_net, Fv)  # RAW weights of this candidate
    scales = dict(sa1=cal["sa1"], sa2=cal["sa2"])
    b, c1, c2 = val12_eval(cand_net, scales, clips=True)
    cand = dict(file=fname, step=rec["step"], kind="Araw",
                val12_float=rec["val12_float_raw"], val12_qat=b,
                clip1=c1, clip2=c2,
                sa1=float(scales["sa1"]),
                sa2_min=float(scales["sa2"].min()),
                sa2_med=float(np.median(scales["sa2"])),
                sa2_max=float(scales["sa2"].max()))
    candidates.append(cand)
    print("CAND", json.dumps(cand), flush=True)

best = min(candidates, key=lambda c: (c["val12_qat"], c["step"]))
# freeze selected candidate's scales as scales.npz (gen_constants/eval)
best_net = Net.load(os.path.join(HERE, best["file"]))
cal = calibrate_scales(best_net, Fv)
np.savez(os.path.join(HERE, "scales.npz"),
         sa1=cal["sa1"], sa2=cal["sa2"],
         sa1_p999=cal["sa1_p999"], sa2_p999=cal["sa2_p999"])
print("selected", best, flush=True)

gn_arr = np.array(gn_hist)
summary = dict(total_steps=TOTAL, a_steps=A_STEPS, b_steps=0,
               batch=BATCH, tile=TILE, halo=HALO,
               calibration="post-hoc raw per candidate, val0-11",
               ema="dropped", qat_phase="dropped",
               peak_lr=PEAK_A, end_lr=END_A, warmup=WARMUP,
               loss_px_per_halo_step=int(mask_halo[0].sum() * BATCH),
               loss_px_per_full_step=int(BATCH * TILE * TILE),
               gn_window=[start + 1, TOTAL],
               gn_median=float(np.median(gn_arr)) if len(gn_arr) else None,
               gn_p95=float(np.percentile(gn_arr, 95)) if len(gn_arr) else None,
               gn_max=float(gn_arr.max()) if len(gn_arr) else None,
               clip_frac=float((gn_arr > CLIP).mean()) if len(gn_arr) else None,
               elapsed_s=round(time.time() - t0, 1), hist=hist,
               candidates=candidates, best_candidate=best)
json.dump(summary, open(os.path.join(HERE, "selection.json"), "w"), indent=1)
json.dump(candidates, open(os.path.join(HERE, "candidates.json"), "w"), indent=1)
print("done", round(time.time() - t0), "best candidate", best, flush=True)
