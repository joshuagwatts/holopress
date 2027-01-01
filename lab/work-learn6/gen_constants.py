#!/usr/bin/env python3
"""Generate integer trunk constants from selected causal checkpoint.
Creator: Joshua Garrett Watts / Holowatts. Adapted from work-learn5
gen_constants.py: Quant scales calibrated on val0-11 causal features
only; float appears only here, offline. No val28/broad/Kodak."""
import os, sys, hashlib, json
import numpy as np
HP = os.path.expanduser("~/workspace/holopress")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HP, "work-learn4"))
import cdf_int as ci
from causal import Net, Data, features_causal, Quant, forward

def mult_shift(f):
    f = np.asarray(f, dtype=np.float64)
    shift = 30 - np.floor(np.log2(f)).astype(np.int64)
    M = np.round(f * (2.0 ** shift)).astype(np.int64)
    over = M >= (1 << 31)
    M = np.where(over, M >> 1, M); shift = np.where(over, shift - 1, shift)
    assert ((M >= (1 << 30)) & (M < (1 << 31))).all()
    rel = np.abs(M / (2.0 ** shift) / f - 1).max()
    return M.astype(np.int64), shift.astype(np.int64), float(rel)

def q12(x):
    v = np.asarray(x, dtype=np.float64) * 4096.0
    return np.where(v >= 0, np.floor(v + 0.5),
                    -np.floor(-v + 0.5)).astype(np.int64)

def main():
    sel = json.load(open(os.path.join(HERE, "selection.json")))
    step = sel["best"]["step"]
    net = Net.load(os.path.join(HERE, f"ckpt_{step}.npz"))
    data = Data()
    Fv = features_causal(data.val_rgb())  # val0-11 calibration only
    quant = Quant(net, Fv)
    print("selected step", step, "val12 float", forward(net, Fv)[0],
          "val12 int-sim", forward(net, Fv, quant=quant)[0], flush=True)
    qc = dict(sx=quant.sx, sa1=quant.sa1, sa2=quant.sa2,
              decay_q=quant.decay_q, extra_q=quant.extra_q,
              lin_q=quant.lin_q)
    for n, (wq, sw) in quant.q.items():
        qc[n + "_q"] = wq; qc[n + "_s"] = sw
    np.savez(os.path.join(HERE, "quant_cache.npz"), **qc)
    C = {}; relmax = {}
    specs = {"W1": quant.sx, "Wrec": 1.0 / 127.0, "W2": quant.sa1,
             "W3": quant.sa2, "Wz": 1.0 / 64.0, "Wu": 1.0 / 64.0}
    for n, iscale in specs.items():
        wq, sw = quant.q[n]
        assert np.all(wq == np.round(wq)) and np.abs(wq).max() <= 127
        C[n + "_q"] = wq.astype(np.int64)
        M, sh, rel = mult_shift(iscale * sw.astype(np.float64) * 4096.0)
        C[n + "_M"] = M; C[n + "_sh"] = sh; relmax[n] = rel
    for n in ["b1", "b2", "b3", "bz", "bu"]:
        C[n + "_q12"] = q12(getattr(net, n))
    for n, sa in [("a1", quant.sa1), ("a2", quant.sa2)]:
        M, sh, rel = mult_shift(np.array([1.0 / (sa * 4096.0)]))
        C[n + "_M"] = M; C[n + "_sh"] = sh; relmax[n] = rel
    C["decay_int"] = np.round(quant.decay_q.astype(np.float64) * 256).astype(np.int64)
    C["extra_int"] = np.round(quant.extra_q.astype(np.float64) * 64).astype(np.int64)
    C["lin_int"] = np.round(quant.lin_q.astype(np.float64) * 512).astype(np.int64)
    C["sig_lut"] = ci.SIG_LUT.astype(np.int64)
    np.savez(os.path.join(HERE, "constants.npz"), **C)
    side = dict(
        weights_int8=int(sum(C[n + "_q"].size for n in specs)),
        biases_q12_int32=int(sum(C[n + "_q12"].size for n in
                                 ["b1", "b2", "b3", "bz", "bu"]) * 4),
        multipliers=int(sum(C[n + "_M"].size for n in
                            list(specs) + ["a1", "a2"]) * 5),
        decay_extra_lin=int(C["decay_int"].size + C["extra_int"].size
                            + C["lin_int"].size),
        sig_lut_uint32=int(C["sig_lut"].size * 4))
    side["trunk_total_excl_sig"] = sum(v for k, v in side.items()
                                       if k != "sig_lut_uint32")
    side["trunk_total_incl_sig"] = side["trunk_total_excl_sig"] + \
        side["sig_lut_uint32"]
    meta = dict(selected_step=step, sx=float(quant.sx),
                sa1=float(quant.sa1), sa2=float(quant.sa2),
                mult_rel_err_max=relmax, side_info_bytes=side,
                sig_lut_sha256_u32le=hashlib.sha256(
                    C["sig_lut"].astype('<u4').tobytes()).hexdigest(),
                cdf_tables_sha256=ci.tables_hash())
    json.dump(meta, open(os.path.join(HERE, "constants_meta.json"), "w"),
              indent=1)
    print(json.dumps(meta, indent=1))

if __name__ == "__main__":
    main()
