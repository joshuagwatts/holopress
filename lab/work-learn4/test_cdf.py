#!/usr/bin/env python3
"""Lane C CDF evaluator correctness tests. Creator: Joshua Garrett Watts / Holowatts.
Scalar == vectorized (random incl extremes, all TOTs), monotonicity,
freq>=1, table hash, C test-vector hash match (run ./cdf_eval testvec)."""
import numpy as np
import cdf_int as ci

VEC = [
    [512, -6144, -3840, -6144, 7168, 17152, -136192, 298496, 303104, -82944,
     325632, 96256, 0, 40, 40, 52, 0, 63, -91, 32768],
    [0, 3277, 1024, 8192, 0, -9011, 2458, 1638, 0, -819, -2458, -4096,
     -2, 0, 1, 3, -5, 2, -128, 32768],
    [-200000, 20480, 200000, -6144, -49152, 49152, 524287, -524288, 0, 0, 0, 0,
     -300, 300, 0, 255, -255, 17, -510, 65536],
    [262144, -6144, -262144, 20480, 49152, -49152, 0, 0, 0, 0, 0, 0,
     0, 0, 0, 0, 0, 0, 255, 262144]]

if __name__ == "__main__":
    print("tables sha256", ci.tables_hash())
    assert ci.tables_hash() == \
        "2a2f405d87054d7e2d47de5719dec1b191d76ec91e7cb900c6319e6a7a65f34f"
    rng = np.random.default_rng(11)
    N = 3000
    mu = rng.integers(-300000, 300001, (2, N)); ls = rng.integers(-8000, 24001, (2, N))
    wl = rng.integers(-60000, 60001, N); al = rng.integers(-60000, 60001, N)
    wv = rng.integers(-600000, 600001, (N, 6))
    cand = rng.integers(-300, 301, (N, 6)); rmin = rng.integers(-510, 256, N)
    mu[:, :1500] = rng.integers(-24576, 24577, (2, 1500))
    ls[:, :1500] = rng.integers(-6144, 14336, (2, 1500))
    for tot in (32768, 65536, 262144):
        C = ci.cdf_all_vec(mu[0], ls[0], mu[1], ls[1], wl, al, wv, cand, rmin, tot=tot)
        assert (np.diff(C, axis=1) >= 1).all()
        assert (C[:, 0] == 0).all() and (C[:, 256] == tot).all()
        bad = 0
        for i in range(N):
            p = ci.ChanParams(int(mu[0][i]), int(ls[0][i]), int(mu[1][i]),
                              int(ls[1][i]), int(wl[i]), int(al[i]),
                              wv[i], cand[i], int(rmin[i]), tot=tot)
            if p.cdf_all() != C[i].tolist():
                bad += 1
        print(f"TOT {tot}: scalar==vec mismatches {bad}/{N}, monotone/freq ok")
        assert bad == 0
    h = 1469598103934665603
    for vi, v in enumerate(VEC):
        p = ci.ChanParams(v[0], v[1], v[2], v[3], v[4], v[5],
                          v[6:12], v[12:18], v[18], tot=v[19])
        cdf = p.cdf_all()
        for x in cdf:
            for b in range(4):
                h ^= (x >> (8 * b)) & 255
                h = (h * 1099511628211) & ((1 << 64) - 1)
        print(f"vec{vi} cdf[0,1,128,255,256]={cdf[0]},{cdf[1]},{cdf[128]},"
              f"{cdf[255]},{cdf[256]}")
    print(f"fnv1a64 {h:016x}  (must match ./cdf_eval testvec)")
    assert f"{h:016x}" == "db6894fece7d18d9"
    print("ALL PASS")
