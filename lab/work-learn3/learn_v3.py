#!/usr/bin/env python3
"""HoloPress learned v3: true PerLIC-style decoder-collected value sets.
Creator: Joshua Garrett Watts / Holowatts.
Mechanism/escape/switch/cap frozen in learn_v3_PRECOMMIT.md BEFORE any
v3 eval. Host v2 ckpt_13.76M.npz int-sim, read-only reuse of proto3.
Stages: synthetic | val | kodak  (kodak refuses unless val passed)."""
import os, json, sys, math, time
import numpy as np
from proto3 import Net, Data, features, forward, load_rgb, Quant, adjust, ROOT, OUT

CKPT = os.path.join(OUT, "ckpt_13.76M.npz")
RES = os.path.join(OUT, "learn_v3_results.json")
CAP = 16
FLOOR_F = 1.0 / 65536.0
HEADER_BITS = 2.0
EPS_INIT_PV = [0.90, 0.65, 0.35, 0.10]  # P_V buckets <0.2,<0.5,<0.8,>=0.8
EPS_LR = 1.0 / 64.0
EPS_MIN, EPS_MAX = 1.0 / 256.0, 255.0 / 256.0


def sigmoid_np(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def collect(net, rgb, quant=None):
    """One image (H,W,3) int. Replicates proto3.forward row loop
    (int-sim if quant given, ema_fixed features to match eval3
    kodak_int) and collects per-pixel adjusted outputs in raster order.
    Returns dict with host bits per channel and B-channel params."""
    rgb = np.asarray(rgb)
    Hh, Ww = rgb.shape[:2]
    F = features(rgb[None].astype(np.int16), ema_fixed=True)
    X, R, NR, cand, U = F["X"], F["R"], F["NR"], F["cand"], F["U"]
    decay = sigmoid_np(net.alpha)
    from proto3 import S, NF, UD, K
    h = np.zeros((Ww, S), np.float32)
    oadj_rows = []
    for y in range(Hh):
        x = X[0, y].reshape(Ww, NF)
        r = R[0, y].reshape(Ww, 3); nr = NR[0, y].reshape(Ww, 3, 4)
        u = U[0, y].reshape(Ww, UD)
        hp = h
        if quant is not None:
            _, _, _, out, hp_q = quant.trunk(x, hp)
            hp = hp_q
        else:
            h1 = np.maximum(x @ net.W1 + net.b1 + hp @ net.Wrec, 0)
            h2 = np.maximum(h1 @ net.W2 + net.b2, 0)
            out = h2 @ net.W3 + net.b3
        extra = quant.extra_q if quant is not None else net.extra
        lin = quant.lin_q if quant is not None else net.lin
        oadj, _ = adjust(out, r, nr, extra, lin)
        oadj_rows.append(oadj)
        if quant is not None:
            h, _, _, _ = quant.state_update(u, hp)
        else:
            z = sigmoid_np(u @ net.Wz + net.bz)
            cand_h = np.tanh(u @ net.Wu + hp * decay + net.bu)
            h = (1 - z) * hp + z * cand_h
    oadj = np.concatenate(oadj_rows).astype(np.float64)     # (N,36) raster
    Rres = R.reshape(-1, 3).astype(np.float64)
    cand_all = cand.reshape(-1, 3, 6).astype(np.float64)
    rgb_f = rgb.reshape(-1, 3).astype(np.int64)
    N = rgb_f.shape[0]

    def channel_params(ch):
        o = oadj[:, ch * 12:(ch + 1) * 12]
        mu1 = np.clip(o[:, 0], -64, 64); s1 = np.exp(np.clip(o[:, 1], -1.5, 5.0))
        mu2 = np.clip(o[:, 2], -64, 64); s2 = np.exp(np.clip(o[:, 3], -1.5, 5.0))
        w = sigmoid_np(o[:, 4]); a = 0.9 * sigmoid_np(o[:, 5])
        wl = o[:, 6:12]
        ew = np.exp(wl - wl.max(-1, keepdims=True)); wv = ew / ew.sum(-1, keepdims=True)
        return mu1, s1, mu2, s2, w, a, wv

    def p_raw_at(ch, rvals):
        mu1, s1, mu2, s2, w, a, wv = channel_params(ch)
        pm = (w * (sigmoid_np((rvals + 0.5 - mu1) / s1)
                   - sigmoid_np((rvals - 0.5 - mu1) / s1))
              + (1 - w) * (sigmoid_np((rvals + 0.5 - mu2) / s2)
                           - sigmoid_np((rvals - 0.5 - mu2) / s2)))
        mass = (wv * (cand_all[:, ch, :] == rvals[:, None])).sum(-1)
        return (1 - a) * pm + a * mass

    host_bits_ch = []
    for ch in range(3):
        p = np.maximum(p_raw_at(ch, Rres[:, ch]), FLOOR_F)
        host_bits_ch.append(float(-np.log2(p).sum()))

    # B channel alphabet-normalized base
    mu1, s1, mu2, s2, w, a, wv = channel_params(2)
    rB = Rres[:, 2]; Bv = rgb_f[:, 2].astype(np.float64)
    rmin = rB - Bv; rmax = rB + 255.0 - Bv
    mixZ = (w * (sigmoid_np((rmax + 0.5 - mu1) / s1)
                 - sigmoid_np((rmin - 0.5 - mu1) / s1))
            + (1 - w) * (sigmoid_np((rmax + 0.5 - mu2) / s2)
                         - sigmoid_np((rmin - 0.5 - mu2) / s2)))
    candB = cand_all[:, 2, :]
    nbZ = (wv * ((candB >= rmin[:, None]) & (candB <= rmax[:, None]))).sum(-1)
    Zraw = (1 - a) * mixZ + a * nbZ
    denom = Zraw + 256.0 * FLOOR_F
    p_raw_B = p_raw_at(2, rB)
    p_base_B = (p_raw_B + FLOOR_F) / denom
    return dict(N=N, rgb=rgb_f, host_bits_ch=host_bits_ch,
                host_bits=sum(host_bits_ch),
                gr_bits=host_bits_ch[0] + host_bits_ch[1],
                b_host_bits=host_bits_ch[2],
                b_norm_bits=float(-np.log2(p_base_B).sum()),
                mu1=mu1, s1=s1, mu2=mu2, s2=s2, w=w, a=a, wv=wv,
                candB=candB, rB=rB, denom=denom, p_base_B=p_base_B)


def set_pass(C, mode):
    """mode 'exact'|'coarse'. Returns (total_bits_incl_header, stats).
    Total = G+R host bits + B set bits + header."""
    if mode == "none":
        return C["gr_bits"] + C["b_norm_bits"] + HEADER_BITS, {}
    rgb = C["rgb"]
    rows = list(zip(C["mu1"].tolist(), C["s1"].tolist(), C["mu2"].tolist(),
                    C["s2"].tolist(), C["w"].tolist(), C["a"].tolist(),
                    C["denom"].tolist(), C["rB"].tolist(),
                    rgb[:, 2].tolist(), rgb[:, 0].tolist(), rgb[:, 1].tolist(),
                    C["p_base_B"].tolist(),
                    (-np.log2(C["p_base_B"])).tolist(),
                    [tuple(t) for t in C["candB"].astype(np.int64).tolist()],
                    [tuple(t) for t in C["wv"].tolist()]))
    exact = (mode == "exact")
    sets = {}  # key -> set of B values, or None = overflow (>CAP)
    eps = [EPS_INIT_PV[pv] for _vb in range(5) for pv in range(4)]
    bits_B = 0.0
    applied = hits = 0
    exp = math.exp; log2 = math.log2
    for (mu1, s1, mu2, s2, w, a, denom, r, B, R, G, p_base, nll_base,
         cand_t, wv_t) in rows:
        key = (R << 8) | G if exact else ((R >> 1) << 7) | (G >> 1)
        s = sets.get(key, False)
        if s:
            # P_V = sum_{v in V} p_base(v); residual for v is r + (v - B)
            pv_sum = 0.0
            oma = 1.0 - a; omw = 1.0 - w
            for v in s:
                x = r + (v - B)
                t = (x + 0.5 - mu1) / s1
                sa = 1.0 / (1.0 + exp(-t)) if t >= 0 else exp(t) / (1.0 + exp(t))
                t = (x - 0.5 - mu1) / s1
                sb = 1.0 / (1.0 + exp(-t)) if t >= 0 else exp(t) / (1.0 + exp(t))
                pm = w * (sa - sb)
                t = (x + 0.5 - mu2) / s2
                sa = 1.0 / (1.0 + exp(-t)) if t >= 0 else exp(t) / (1.0 + exp(t))
                t = (x - 0.5 - mu2) / s2
                sb = 1.0 / (1.0 + exp(-t)) if t >= 0 else exp(t) / (1.0 + exp(t))
                pm += omw * (sa - sb)
                mass = 0.0
                for j in range(6):
                    if cand_t[j] == x:
                        mass += wv_t[j]
                pv_sum += (oma * pm + a * mass + FLOOR_F) / denom
            P_V = pv_sum
            if P_V < 1e-12:
                P_V = 1e-12
            elif P_V > 1.0 - 1e-12:
                P_V = 1.0 - 1e-12
            nv = len(s)
            vb = 0 if nv == 1 else 1 if nv == 2 else 2 if nv <= 4 else 3 if nv <= 8 else 4
            pvb = 0 if P_V < 0.2 else 1 if P_V < 0.5 else 2 if P_V < 0.8 else 3
            ctx = vb * 4 + pvb
            e = eps[ctx]
            if B in s:
                bits_B += -log2((1.0 - e) * p_base / P_V)
                y = 0.0; hits += 1
            else:
                bits_B += -log2(e * p_base / (1.0 - P_V))
                y = 1.0
            applied += 1
            e += (y - e) * EPS_LR
            eps[ctx] = EPS_MIN if e < EPS_MIN else EPS_MAX if e > EPS_MAX else e
        else:
            bits_B += nll_base
        # insert current B into its key's set (after coding)
        if s is False:
            sets[key] = {B}
        elif s is not None and B not in s:
            s.add(B)
            if len(s) > CAP:
                sets[key] = None
    stats = dict(applied_frac=applied / C["N"],
                 hit_rate_applied=(hits / applied if applied else None),
                 distinct_keys=len(sets),
                 overflow_keys=sum(1 for v in sets.values() if v is None))
    return C["gr_bits"] + bits_B + HEADER_BITS, stats


def eval_image(net, rgb, quant):
    """All modes for one image. Returns dict of total bits + stats."""
    C = collect(net, rgb, quant)
    out = dict(N=C["N"], host_bits=C["host_bits"])
    none_bits, _ = set_pass(C, "none")
    out["none_bits"] = none_bits
    for mode in ("exact", "coarse"):
        bits, stats = set_pass(C, mode)
        out[mode + "_bits"] = bits
        out[mode + "_stats"] = stats
    # switch: exact/coarse only if >=1% saving vs none, else none
    best_mode, best_bits = "none", none_bits
    for mode in ("exact", "coarse"):
        if out[mode + "_bits"] <= 0.99 * none_bits and out[mode + "_bits"] < best_bits:
            best_mode, best_bits = mode, out[mode + "_bits"]
    out["switched_bits"] = best_bits
    out["switched_mode"] = best_mode
    return out


def aggregate(per_image):
    """per_image: list of eval_image dicts (equal or unequal N).
    bpsp = total bits / (3 * total px); also mean of per-image bpsp."""
    tot_px = sum(d["N"] for d in per_image)
    agg = {}
    for k in ("host", "none", "exact", "coarse", "switched"):
        bits = sum(d[k + "_bits"] for d in per_image)
        agg[k + "_bpsp"] = bits / (3.0 * tot_px)
        agg[k + "_bpsp_mean_per_image"] = float(
            np.mean([d[k + "_bits"] / (3.0 * d["N"]) for d in per_image]))
    agg["gain_vs_host_bpsp"] = agg["host_bpsp"] - agg["switched_bpsp"]
    agg["set_only_gain_bpsp"] = agg["none_bpsp"] - agg["switched_bpsp"]
    agg["norm_base_delta_bpsp"] = agg["host_bpsp"] - agg["none_bpsp"]
    agg["exact_gain_vs_host_bpsp"] = agg["host_bpsp"] - agg["exact_bpsp"]
    agg["coarse_gain_vs_host_bpsp"] = agg["host_bpsp"] - agg["coarse_bpsp"]
    agg["switched_mode_counts"] = {
        m: sum(1 for d in per_image if d["switched_mode"] == m)
        for m in ("none", "exact", "coarse")}
    for mode in ("exact", "coarse"):
        agg[mode + "_applied_frac_mean"] = float(np.mean(
            [d[mode + "_stats"]["applied_frac"] for d in per_image]))
        hr = [d[mode + "_stats"]["hit_rate_applied"] for d in per_image
              if d[mode + "_stats"]["hit_rate_applied"] is not None]
        agg[mode + "_hit_rate_applied_mean"] = float(np.mean(hr)) if hr else None
    agg["n_images"] = len(per_image)
    agg["total_px"] = tot_px
    return agg


def save_res(d):
    json.dump(d, open(RES, "w"), indent=1)


def load_res():
    return json.load(open(RES)) if os.path.exists(RES) else {}


def stage_synthetic():
    net = Net.load(CKPT)
    rng = np.random.default_rng(0)
    # 1) collect() host bits == proto3.forward, float and int-sim
    img = rng.integers(0, 256, (48, 64, 3)).astype(np.int16)
    F = features(img[None], ema_fixed=True)
    fwd_float = forward(net, F)[0]
    C = collect(net, img, quant=None)
    coll_float = C["host_bits"] / (3 * C["N"])
    print("synthetic float forward", fwd_float, "collect", coll_float,
          "diff", abs(fwd_float - coll_float), flush=True)
    assert abs(fwd_float - coll_float) < 2e-5  # float64 collect vs float32 loss_gout
    quant = Quant(net, F)
    fwd_int = forward(net, F, quant=quant)[0]
    Cq = collect(net, img, quant=quant)
    coll_int = Cq["host_bits"] / (3 * Cq["N"])
    print("synthetic int forward", fwd_int, "collect", coll_int,
          "diff", abs(fwd_int - coll_int), flush=True)
    assert abs(fwd_int - coll_int) < 2e-5
    # 2) p_base normalization over B alphabet, numeric, sampled pixels
    for i in (0, 100, 1000, C["N"] - 1):
        tot = 0.0
        for b in range(256):
            x = C["rB"][i] + (b - int(C["rgb"][i, 2]))
            def sig(t):
                return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, t))))
            pm = (C["w"][i] * (sig((x + .5 - C["mu1"][i]) / C["s1"][i])
                               - sig((x - .5 - C["mu1"][i]) / C["s1"][i]))
                  + (1 - C["w"][i]) * (sig((x + .5 - C["mu2"][i]) / C["s2"][i])
                                       - sig((x - .5 - C["mu2"][i]) / C["s2"][i])))
            mass = sum(C["wv"][i, j] for j in range(6) if C["candB"][i, j] == x)
            tot += ((1 - C["a"][i]) * pm + C["a"][i] * mass + FLOOR_F) / C["denom"][i]
        print("synthetic p_base sum px", i, tot, flush=True)
        assert abs(tot - 1.0) < 1e-9
    # 3) constant image: sets must crush B bits after first pixel
    const = np.tile(np.array([100, 150, 200], np.int16), (64, 64, 1))
    d = eval_image(net, const, quant=None)
    print("synthetic constant bpsp host/none/exact/switched",
          [round(d[k + "_bits"] / (3 * d["N"]), 4)
           for k in ("host", "none", "exact", "switched")],
          d["switched_mode"], d["exact_stats"], flush=True)
    assert d["exact_bits"] < d["none_bits"] and d["switched_mode"] in ("exact", "coarse")
    # 4) lattice image: few (R,G) keys, B a deterministic function of key
    Hh, Ww = 128, 128
    yy, xx = np.mgrid[0:Hh, 0:Ww]
    R = ((xx // 8) % 8) * 30 + 10
    G = ((yy // 8) % 8) * 30 + 5
    B = (R * 3 + G * 7) % 256
    lat = np.stack([R, G, B], -1).astype(np.int16)
    d = eval_image(net, lat, quant=None)
    print("synthetic lattice bpsp host/none/exact/coarse/switched",
          [round(d[k + "_bits"] / (3 * d["N"]), 4)
           for k in ("host", "none", "exact", "coarse", "switched")],
          d["switched_mode"], d["exact_stats"], flush=True)
    assert d["exact_bits"] < 0.99 * d["none_bits"]
    # 5) random noise: finite, switch never worse than none
    d = eval_image(net, img, quant=None)
    print("synthetic noise bpsp host/none/exact/coarse/switched",
          [round(d[k + "_bits"] / (3 * d["N"]), 4)
           for k in ("host", "none", "exact", "coarse", "switched")],
          d["switched_mode"], d["exact_stats"], flush=True)
    assert all(math.isfinite(d[k + "_bits"]) for k in
               ("host", "none", "exact", "coarse", "switched"))
    assert d["switched_bits"] <= d["none_bits"]
    print("synthetic ALL PASS", flush=True)


def stage_val():
    net = Net.load(CKPT); data = Data()
    val = data.val_rgb()  # 12 center 256 crops, same as RESULTS.md
    quant = Quant(net, features(val))  # calibrated on clean val only
    per = []
    t0 = time.time()
    for i in range(len(val)):
        d = eval_image(net, val[i], quant)
        per.append(d)
        print("val", i, "host", round(d["host_bits"] / (3 * d["N"]), 4),
              "none", round(d["none_bits"] / (3 * d["N"]), 4),
              "exact", round(d["exact_bits"] / (3 * d["N"]), 4),
              "coarse", round(d["coarse_bits"] / (3 * d["N"]), 4),
              "switched", round(d["switched_bits"] / (3 * d["N"]), 4),
              d["switched_mode"], f"{time.time()-t0:.0f}s", flush=True)
    agg = aggregate(per)
    print("VAL AGG", json.dumps(agg, indent=1), flush=True)
    passed = agg["switched_bpsp"] <= agg["host_bpsp"] + 0.001
    print("VAL MUST-NOT-REGRESS:", "PASS" if passed else "FAIL - STOP, no Kodak",
          flush=True)
    res = load_res()
    res["val"] = dict(agg=agg, must_not_regress_pass=bool(passed),
                      per_image_local_only=per)
    save_res(res)


def stage_kodak():
    res = load_res()
    if not res.get("val", {}).get("must_not_regress_pass"):
        print("REFUSING Kodak: val check missing or failed (pre-commit).",
              flush=True)
        sys.exit(2)
    net = Net.load(CKPT); data = Data()
    quant = Quant(net, features(data.val_rgb()))  # val-calibrated only
    per_local = res.get("kodak_per_image_local_only", {})
    t0 = time.time()
    for i in range(1, 25):
        name = f"kodim{i:02d}"
        if name in per_local:
            print("kodak", name, "already done (resume same eval)", flush=True)
            continue
        rgb = load_rgb(os.path.join(ROOT, "work-kodak", "kodak",
                                    name + ".png")).astype(np.int16)
        d = eval_image(net, rgb, quant)
        per_local[name] = d
        res["kodak_per_image_local_only"] = per_local
        save_res(res)  # incremental: crash resumes this single eval
        print("kodak", name, "host", round(d["host_bits"] / (3 * d["N"]), 4),
              "switched", round(d["switched_bits"] / (3 * d["N"]), 4),
              d["switched_mode"], f"{time.time()-t0:.0f}s", flush=True)
    per = [per_local[f"kodim{i:02d}"] for i in range(1, 25)]
    agg = aggregate(per)
    agg["gate_2p80_pass"] = bool(agg["switched_bpsp"] <= 2.80)
    agg["kill_gain_lt_0p27"] = bool(agg["gain_vs_host_bpsp"] < 0.27)
    agg["vs_cjxl_2p885_pct"] = (agg["switched_bpsp"] / 2.885 - 1) * 100
    print("KODAK AGG", json.dumps(agg, indent=1), flush=True)
    res["kodak"] = dict(agg=agg)
    res["kodak_per_image_local_only"] = per_local
    save_res(res)


if __name__ == "__main__":
    stage = sys.argv[1]
    if stage == "synthetic":
        stage_synthetic()
    elif stage == "val":
        stage_val()
    elif stage == "kodak":
        stage_kodak()
    else:
        sys.exit("stage: synthetic|val|kodak")
