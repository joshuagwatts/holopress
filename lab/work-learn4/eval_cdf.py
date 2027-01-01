#!/usr/bin/env python3
"""Lane C CDF evaluator eval: val28 (val idx 12..39) center 256 crops.
Pre-commit PRECOMMIT.md. No Kodak. Aggregates -> results_cdf.json.
Per image: float host bits; integer-CDF ideal bits all channels at
TOT 32768/65536/262144; float-CDF bits at 32768 (evaluator-error
isolation); max/mean CDF diff vs float ref at 32768; B float
none/exact/switched (learn_v3 set_pass); B integer exact-set ideal
bits at TOT32768/65536 (intset, GR float proxy); diagnostics
(clamp-round materialized tax, bit-wise Q14 ideal tax) all-channel.
Roundtrip + range-coder actual overhead on first 2 val28 crops.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, time, hashlib
import numpy as np
from multiprocessing import Pool

HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.join(HP, "work-learn4"))
sys.path.insert(0, os.path.join(HP, "work-learn3"))
sys.path.insert(0, os.path.join(HP, "work-v3int"))

NET = QUANT = None
def init_worker():
    global NET, QUANT
    from host_collect import load_net_quant
    NET, QUANT = load_net_quant()

def center256(a):
    h, w = a.shape[:2]
    return a[(h - 256) // 2:(h - 256) // 2 + 256,
             (w - 256) // 2:(w - 256) // 2 + 256]

def bits_from_cdf(cdf, v, tot):
    ar = np.arange(len(v))
    return float(-np.log2((cdf[ar, v + 1] - cdf[ar, v]) / tot).sum())

def clamp_round_bits(f_q20, v, tot=32768):
    """Diagnostic: CDF[k]=clamp(round(TOT*F(k-1)), CDF[k-1]+1, TOT-256+k),
    materialized chain. Returns ideal bits."""
    r = (f_q20[:, :255] * tot + (1 << 19)) >> 20      # round(TOT*F), k=1..255
    cdf = np.empty((f_q20.shape[0], 257), dtype=np.int64)
    cdf[:, 0] = 0
    prev = np.zeros(f_q20.shape[0], dtype=np.int64)
    for k in range(1, 256):
        cur = np.minimum(np.maximum(r[:, k - 1], prev + 1), tot - 256 + k)
        cdf[:, k] = cur
        prev = cur
    cdf[:, 256] = tot
    return bits_from_cdf(cdf, v, tot)

def bitwise_bits(f_q20, v):
    """Diagnostic: 8 binary symbols/channel, p from F_q20 interval masses,
    Q14 clamped [1,16383]/16384. Ideal bits."""
    F = np.empty((f_q20.shape[0], 257), dtype=np.int64)
    F[:, 0] = 0; F[:, 1:256] = f_q20[:, :255]; F[:, 256] = 1 << 20
    lo = np.zeros(len(v), dtype=np.int64); hi = np.full(len(v), 256)
    bits = 0.0
    for _ in range(8):
        mid = (lo + hi) // 2
        ar = np.arange(len(v))
        m_lo = F[ar, mid] - F[ar, lo]
        m_hi = F[ar, hi] - F[ar, mid]
        tot_m = m_lo + m_hi
        bit = (v >= mid).astype(np.int64)
        mass = np.where(bit == 1, m_hi, m_lo)
        # p_q14 = clamp(round(16384*mass/tot_m),1,16383); tot_m=0 -> 8192
        p = np.where(tot_m > 0,
                     np.clip((16384 * mass + tot_m // 2) // np.maximum(tot_m, 1),
                             1, 16383), 8192)
        bits += float(-np.log2(p / 16384.0).sum())
        lo = np.where(bit == 1, mid, lo); hi = np.where(bit == 1, hi, mid)
    return bits

def run_image(idx):
    import cdf_int as ci
    from host_collect import collect_all, float_cdf_ref, channel_params_float, Data
    from learn_v3 import set_pass
    import intset
    rows = Data().val
    from PIL import Image
    path = os.path.join(HP, "work-leap-learn2", rows[idx]["file"])
    rgb = center256(np.asarray(Image.open(path).convert("RGB"))).astype(np.int16)
    D = collect_all(NET, rgb, QUANT)
    out = dict(idx=idx, N=D["N"], host_bits=D["host_bits"],
               host_bits_ch=D["host_bits_ch"])
    int_bits = {32768: 0.0, 65536: 0.0, 262144: 0.0}
    floatcdf_bits = 0.0; clamp_bits = 0.0; bitw_bits = 0.0
    maxdiff = 0; meanabs = []
    cdf_B = {}
    for ch in range(3):
        p = ci.oadj_to_int_params(D["oadj"][:, ch * 12:(ch + 1) * 12])
        rmin = (D["Rres"][:, ch] - D["rgb"][:, ch]).astype(np.int64)
        f_q20 = ci.f_q20_vec(p["mu1"], p["ls1"], p["mu2"], p["ls2"],
                             p["w_logit"], p["a_logit"], p["wv_logits"],
                             D["cand"][:, ch, :].astype(np.int64), rmin)
        v = D["rgb"][:, ch]
        for tot in int_bits:
            cdf = ci.cdf_from_f_q20(f_q20, tot=tot)
            int_bits[tot] += bits_from_cdf(cdf, v, tot)
            if ch == 2 and tot in (32768, 65536):
                cdf_B[tot] = cdf
        Fcdf, Ffloat = float_cdf_ref(D["oadj"], D["cand"], D["rgb"],
                                     D["Rres"], ch, tot=32768, want_F=True)
        floatcdf_bits += bits_from_cdf(Fcdf, v, 32768)
        cdf32 = ci.cdf_from_f_q20(f_q20, tot=32768)
        maxdiff = max(maxdiff, int(np.abs(cdf32 - Fcdf).max()))
        meanabs.append(float(np.abs(cdf32 - Fcdf).mean()))
        clamp_bits += clamp_round_bits(f_q20, v)
        bitw_bits += bitwise_bits(f_q20, v)
    out.update(int_bits={str(k): v for k, v in int_bits.items()},
               floatcdf_bits=floatcdf_bits, clamp_bits=clamp_bits,
               bitwise_bits=bitw_bits, max_cdf_diff=maxdiff,
               mean_abs_cdf_diff=meanabs)
    # B float sets via learn_v3 set_pass on constructed collect dict
    mu1, s1, mu2, s2, w, a, wv = channel_params_float(D["oadj"], 2)
    rB = D["Rres"][:, 2]; Bv = D["rgb"][:, 2].astype(np.float64)
    from host_collect import p_raw_at, FLOOR_F
    # denom / p_base exactly as learn_v3.collect
    def sig(x): return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))
    rmin_f = rB - Bv; rmax_f = rB + 255.0 - Bv
    mixZ = (w * (sig((rmax_f + 0.5 - mu1) / s1) - sig((rmin_f - 0.5 - mu1) / s1))
            + (1 - w) * (sig((rmax_f + 0.5 - mu2) / s2)
                         - sig((rmin_f - 0.5 - mu2) / s2)))
    candB = D["cand"][:, 2, :]
    nbZ = (wv * ((candB >= rmin_f[:, None]) & (candB <= rmax_f[:, None]))).sum(-1)
    denom = (1 - a) * mixZ + a * nbZ + 256.0 * FLOOR_F
    p_base = (p_raw_at(D["oadj"], D["cand"], 2, rB) + FLOOR_F) / denom
    C = dict(N=D["N"], rgb=D["rgb"], gr_bits=D["host_bits_ch"][0] + D["host_bits_ch"][1],
             b_norm_bits=float(-np.log2(p_base).sum()),
             mu1=mu1, s1=s1, mu2=mu2, s2=s2, w=w, a=a, wv=wv,
             candB=candB, rB=rB, denom=denom, p_base_B=p_base)
    none_b, _ = set_pass(C, "none")
    exact_b, stats = set_pass(C, "exact")
    switched = exact_b if exact_b <= 0.99 * none_b else none_b
    out.update(float_none_bits=none_b, float_exact_bits=exact_b,
               float_switched_bits=switched, exact_stats=stats)
    # B integer exact-set ideal bits (GR float proxy + header byte in stream acct)
    for tot in (32768, 65536):
        syms, bits_B, st = intset.encode_symbols(D["rgb"], cdf_B[tot], "exact", tot)
        out[f"int_exact_bits_tot{tot}"] = C["gr_bits"] + bits_B + 8.0
        out[f"int_exact_stats_tot{tot}"] = st
    if idx in (12, 13):
        # roundtrip SHA + range coder actual overhead, all channels, TOT sweep
        data, bits_B, st = intset.encode_stream(D["rgb"], cdf_B[32768], "exact", 32768)
        dec, mode = intset.decode_stream(data, D["rgb"][:, :2], cdf_B[32768], 32768)
        out["roundtrip_B_sha_ok"] = bool(
            hashlib.sha256(dec.tobytes()).hexdigest()
            == hashlib.sha256(D["rgb"][:, 2].astype(np.uint8).tobytes()).hexdigest())
        out["roundtrip_stream_bytes"] = len(data)
        out["roundtrip_ideal_bits_B"] = bits_B
    return out

if __name__ == "__main__":
    idxs = list(range(12, 40))
    t0 = time.time()
    with Pool(4, initializer=init_worker) as pool:
        res = pool.map(run_image, idxs)
    print(f"{len(res)} images in {time.time()-t0:.0f}s")
    N = sum(r["N"] for r in res)
    def bpsp(key):
        return sum(r[key] for r in res) / (3 * N)
    agg = dict(n_images=len(res), total_px=N,
               host_bpsp=bpsp("host_bits"),
               float_none_bpsp=bpsp("float_none_bits"),
               float_exact_bpsp=bpsp("float_exact_bits"),
               float_switched_bpsp=bpsp("float_switched_bits"),
               floatcdf_bpsp=bpsp("floatcdf_bits"),
               clamp_bpsp=bpsp("clamp_bits"),
               bitwise_bpsp=bpsp("bitwise_bits"),
               int_exact_bpsp_tot32768=bpsp("int_exact_bits_tot32768"),
               int_exact_bpsp_tot65536=bpsp("int_exact_bits_tot65536"),
               max_cdf_diff=max(r["max_cdf_diff"] for r in res),
               mean_abs_cdf_diff=[float(np.mean([r["mean_abs_cdf_diff"][ch]
                                                 for r in res])) for ch in range(3)],
               roundtrip=[{k: r[k] for k in r if k.startswith("roundtrip")}
                          for r in res if "roundtrip_B_sha_ok" in r])
    for tot in ("32768", "65536", "262144"):
        agg[f"int_bpsp_tot{tot}"] = sum(r["int_bits"][tot] for r in res) / (3 * N)
    print(json.dumps(agg, indent=1))
    json.dump(dict(agg=agg, per_image=res),
              open(os.path.join(HP, "work-learn4/results_cdf.json"), "w"), indent=1)
