#!/usr/bin/env python3
"""qat.py equivalence vs proto3 float forward/backward (synthetic),
mask gradient, QAT finite/clip behavior. No eval data."""
import os, sys
import numpy as np
HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HP, "work-learn3"))
from proto3 import Net, forward, backward, NF, UD, K, H
from qat import forward_q, backward_q, calibrate_scales

rng = np.random.default_rng(0)
B, Hh, Ww = 2, 9, 11
F = dict(X=rng.standard_normal((B, Hh, Ww, NF)).astype(np.float32),
         R=rng.integers(-20, 21, (B, Hh, Ww, 3)).astype(np.float32),
         NR=rng.integers(-20, 21, (B, Hh, Ww, 3, 4)).astype(np.float32),
         cand=rng.integers(-20, 21, (B, Hh, Ww, 3, K)).astype(np.float32),
         U=rng.standard_normal((B, Hh, Ww, UD)).astype(np.float32))
F["cand"][..., 0] = F["R"]
net = Net(seed=1)
net.lin[:] = rng.standard_normal((3, 4)) * 0.05
net.extra[:] = rng.standard_normal(6) * 0.1

b0, c0 = forward(net, F, train=True); g0 = backward(net, c0)
b1, c1 = forward_q(net, F, train=True); g1 = backward_q(net, c1)
print("bits proto3", b0, "qat.py", b1, "diff", abs(b0 - b1))
assert abs(b0 - b1) < 1e-5
for n in net.names:
    d = np.abs(g0[n] - g1[n]).max(); s = np.abs(g0[n]).max() + 1e-12
    print(n, "grad maxdiff", float(d), "rel", float(d / s))
    assert d / s < 1e-4, n

# mask: zero mask on first half rows -> bits finite, grads finite,
# and masked-out pixels contribute no direct gout (check via b3 grad
# change when R changed only in masked region: state path may still
# carry gradient through U? U unchanged; R only enters loss/adjust.
# adjust uses R for R/B channels even masked -> gout zero there, so
# extra/lin grads unchanged; trunk grads unchanged too.)
mask = np.ones((B, Hh, Ww), np.float32); mask[:, :4] = 0
bm, cm = forward_q(net, F, mask=mask, train=True); gm = backward_q(net, cm)
F2 = dict(F); F2["R"] = F["R"].copy(); F2["R"][:, :4] += 30
F2["cand"] = F["cand"].copy(); F2["cand"][:, :4] += 30
bm2, cm2 = forward_q(net, F2, mask=mask, train=True); gm2 = backward_q(net, cm2)
print("masked bits", bm, bm2)
assert abs(bm - bm2) < 1e-6
for n in net.names:
    assert np.abs(gm[n] - gm2[n]).max() < 1e-6, n
print("mask invariance PASS")

scales = calibrate_scales(net, F)
print("sa1 range", float(scales["sa1"].min()), float(scales["sa1"].max()),
      "sa2 range", float(scales["sa2"].min()), float(scales["sa2"].max()))
bq, cq = forward_q(net, F, scales=scales, train=True); gq = backward_q(net, cq)
print("qat bits", bq, "clip1", cq["clip1"], "clip2", cq["clip2"])
assert np.isfinite(bq)
for n in net.names:
    assert np.isfinite(gq[n]).all(), n
print("ALL PASS")
