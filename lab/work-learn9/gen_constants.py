#!/usr/bin/env python3
"""Generate integer trunk v2 constants from selected checkpoint.
Creator: Joshua Garrett Watts / Holowatts. Format amendment vs
work-learn5/6: scalar a1 grid + per-channel int8 a2 grids sa2[j]
(post-hoc raw-calibrated val0-11 per candidate, scales.npz = selected), folded
into W3 weight quantization. All other arithmetic identical:
int8 weights per output channel, Q31-multiplier requant to Q12,
state /127, EMA 154/256, adjust lin/512 extra/64. Float offline only.
Selection from selection.json (val12 QAT-sim, own raw-cal scales). No val28/broad/Kodak."""
import os, sys, hashlib, json
import numpy as np
HP = os.path.expanduser("~/workspace/holopress")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HP, "work-learn4"))
import cdf_int as ci
from causal import Net, Data, features_causal
from qat import forward_q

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

def quant_col(W):
    sw = np.abs(W).max(axis=0) / 127.0 + 1e-12
    return np.round(W / sw), sw

def main():
    sel = json.load(open(os.path.join(HERE, "selection.json")))
    best = sel["best_candidate"]
    net = Net.load(os.path.join(HERE, best["file"]))
    sc = np.load(os.path.join(HERE, "scales.npz"))
    scales = dict(sa1=sc["sa1"].astype(np.float32),
                  sa2=sc["sa2"].astype(np.float32))
    if scales["sa1"].ndim == 0:
        scales["sa1"] = np.float32(scales["sa1"])
    data = Data()
    Fv = features_causal(data.val_rgb())
    def val12(scales_arg):
        tot, npx = 0.0, 0
        for i0 in range(0, 12, 6):
            F = {k: v[i0:i0 + 6] for k, v in Fv.items()
                 if isinstance(v, np.ndarray)}
            n = int(np.prod(F["X"].shape[:3]))
            tot += forward_q(net, F, scales=scales_arg)[0] * 3 * n; npx += n
        return tot / (3 * npx)
    print("selected", best, "val12 float", val12(None),
          "val12 qat-sim", val12(scales), flush=True)
    C = {}; relmax = {}
    # (name, weight matrix to quantize, input scale folded in multiplier)
    specs = []
    W1q, sw1 = quant_col(net.W1); specs.append(("W1", W1q, (3.0 / 127.0) * sw1))
    Wrq, swr = quant_col(net.Wrec); specs.append(("Wrec", Wrq, swr / 127.0))
    if np.ndim(scales["sa1"]) == 0:
        W2q, sw2 = quant_col(net.W2)
        specs.append(("W2", W2q, float(scales["sa1"]) * sw2))
    else:
        W2p = net.W2 * scales["sa1"][:, None]
        W2q, sw2 = quant_col(W2p); specs.append(("W2", W2q, sw2))
    W3p = net.W3 * scales["sa2"][:, None]
    W3q, sw3 = quant_col(W3p); specs.append(("W3", W3q, sw3))
    Wzq, swz = quant_col(net.Wz); specs.append(("Wz", Wzq, swz / 64.0))
    Wuq, swu = quant_col(net.Wu); specs.append(("Wu", Wuq, swu / 64.0))
    for n, wq, iscale in specs:
        assert np.all(wq == np.round(wq)) and np.abs(wq).max() <= 127
        C[n + "_q"] = wq.astype(np.int64)
        M, sh, rel = mult_shift(np.asarray(iscale, np.float64) * 4096.0)
        C[n + "_M"] = M; C[n + "_sh"] = sh; relmax[n] = rel
    for n in ["b1", "b2", "b3", "bz", "bu"]:
        C[n + "_q12"] = q12(getattr(net, n))
    for n, sa in [("a1", scales["sa1"]), ("a2", scales["sa2"])]:
        M, sh, rel = mult_shift(1.0 / (np.asarray(sa, np.float64) * 4096.0))
        C[n + "_M"] = M; C[n + "_sh"] = sh; relmax[n] = rel
    from proto3 import sigmoid
    C["decay_int"] = np.round(sigmoid(net.alpha) * 256).astype(np.int64)
    C["extra_int"] = np.round(net.extra.astype(np.float64) * 64).astype(np.int64)
    C["lin_int"] = np.round(net.lin.astype(np.float64) * 512).astype(np.int64)
    C["sig_lut"] = ci.SIG_LUT.astype(np.int64)
    np.savez(os.path.join(HERE, "constants.npz"), **C)
    side = dict(
        weights_int8=int(sum(C[n + "_q"].size for n, _, _ in specs)),
        biases_q12_int32=int(sum(C[n + "_q12"].size for n in
                                 ["b1", "b2", "b3", "bz", "bu"]) * 4),
        multipliers=int(sum(C[n + "_M"].size for n in
                            [s[0] for s in specs] + ["a1", "a2"]) * 5),
        decay_extra_lin=int(C["decay_int"].size + C["extra_int"].size
                            + C["lin_int"].size),
        sig_lut_uint32=int(C["sig_lut"].size * 4))
    side["trunk_total_excl_sig"] = sum(v for k, v in side.items()
                                       if k != "sig_lut_uint32")
    side["trunk_total_incl_sig"] = side["trunk_total_excl_sig"] + \
        side["sig_lut_uint32"]
    meta = dict(selected=best,
                sa1_scalar=float(scales["sa1"]) if np.ndim(scales["sa1"]) == 0 else None,
                sa1_min_med_max=[float(np.min(scales["sa1"])),
                                 float(np.median(scales["sa1"])),
                                 float(np.max(scales["sa1"]))],
                sa2_min_med_max=[float(scales["sa2"].min()),
                                 float(np.median(scales["sa2"])),
                                 float(scales["sa2"].max())],
                mult_rel_err_max=relmax, side_info_bytes=side,
                sig_lut_sha256_u32le=hashlib.sha256(
                    C["sig_lut"].astype('<u4').tobytes()).hexdigest(),
                cdf_tables_sha256=ci.tables_hash())
    json.dump(meta, open(os.path.join(HERE, "constants_meta.json"), "w"),
              indent=1)
    print(json.dumps(meta, indent=1))

if __name__ == "__main__":
    main()
