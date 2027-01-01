#!/usr/bin/env python3
"""Roundtrip + quantization-tax verification for SPEC.md (TOT=32768, eps Q14).
Synthetic direct-CDF cases + 2 val crops + 1 photo crop (train split,
center crop; not used for tuning). Host params via read-only import of
work-learn3 collect()/set_pass(). Writes results.json, prints summary.
Creator: Joshua Garrett Watts / Holowatts."""
import hashlib
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.expanduser("~/workspace/holopress/work-learn3"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import intset  # noqa: E402

TOT = 32768
RESULTS = {"tot": TOT, "eps_scale": intset.EPS_SCALE, "synthetic": [],
           "images": []}
PASS = [0]
FAIL = [0]


def sha(b):
    return hashlib.sha256(bytes(b)).hexdigest()


def check(name, ok, detail=""):
    if ok:
        PASS[0] += 1
        print(f"PASS {name} {detail}", flush=True)
    else:
        FAIL[0] += 1
        print(f"FAIL {name} {detail}", flush=True)
    return ok


def peaked_cdf(centers, scale=6.0, tot=TOT):
    centers = np.asarray(centers)
    b = np.arange(256)
    p = np.exp(-np.abs(b[None, :] - centers[:, None]) / scale) + 1e-5
    F = np.cumsum(p, axis=1)
    F /= F[:, -1:]
    return intset.quantize_cdf(F, tot)


def uniform_cdf(N, tot=TOT):
    F = np.tile((np.arange(256) + 1) / 256.0, (N, 1))
    return intset.quantize_cdf(F, tot)


def stream_case(name, rgb, CDF, mode):
    rgb = np.asarray(rgb, dtype=np.int64)
    data, bits, stats = intset.encode_stream(rgb, CDF, mode, TOT)
    Bout, m = intset.decode_stream(data, rgb[:, :2], CDF, TOT)
    ok = (m == mode and sha(Bout) == sha(rgb[:, 2].astype(np.uint8))
          and bool((Bout == rgb[:, 2]).all()))
    check(f"synthetic/{name}/{mode}", ok,
          f"N={len(rgb)} bytes={len(data)} sha={sha(Bout)[:12]}")
    RESULTS["synthetic"].append(
        dict(name=name, mode=mode, N=int(len(rgb)), bytes=len(data),
             ideal_bits=bits, sha256_B=sha(Bout), ok=bool(ok), stats=stats))
    return ok


def synthetic():
    rng = np.random.default_rng(7)
    # range coder random symbols incl. edge totals/freqs
    syms = []
    for _ in range(30000):
        total = int(rng.choice([2, 16, 256, 4096, 16384, 32768, 65536, 12345, 999]))
        freq = int(rng.integers(1, total))
        cum = int(rng.integers(0, total - freq + 1))
        syms.append((cum, freq, total))
    enc = intset.RangeEncoder()
    for s in syms:
        enc.encode(*s)
    dec = intset.RangeDecoder(enc.finish())
    ok = True
    for cum, freq, total in syms:
        c = dec.cum(total)
        ok &= cum <= c < cum + freq
        dec.update(cum, freq, total)
    check("range-coder/random-30k-symbols", ok)
    # cross-check vector (bench_set.c testvec must match)
    vec = [(0, 3000, 4096), (0, 17, 12345), (12344, 1, 12345),
           (0, 1, 32768), (32767, 1, 32768), (100, 200, 999),
           (0, 4080, 4096), (4080, 16, 4096), (5000, 5000, 32768),
           (0, 65535, 65536), (65535, 1, 65536), (3, 7, 16)]
    enc = intset.RangeEncoder()
    for s in vec:
        enc.encode(*s)
    RESULTS["range_testvec_hex"] = enc.finish().hex()
    print("range testvec:", RESULTS["range_testvec_hex"], flush=True)

    # unit: pv_bucket boundaries at TOT=32768
    exp = {0: 0, 6553: 0, 6554: 1, 16383: 1, 16384: 2, 26214: 2,
           26215: 3, 32768: 3}
    check("unit/pv-bucket-boundaries",
          all(intset.pv_bucket(k, TOT) == v for k, v in exp.items()))
    # unit: eps saturation + clamp, both directions, Q14
    e = intset.eps_init()[0]
    for _ in range(5000):
        e = intset.eps_update(e, 0)
    e_hit = e
    e = intset.eps_init()[0]
    for _ in range(5000):
        e = intset.eps_update(e, 1)
    check("unit/eps-clamp-saturation",
          e_hit == TOT // 512 and e == 255 * intset.EPS_SCALE // 256,
          f"hit->{e_hit} escape->{e}")
    # unit: switch rule incl. exact 1% boundary
    check("unit/switch",
          intset.choose_mode({"exact": 990.0, "coarse": 995.0}, 1000.0)[0] == "exact"
          and intset.choose_mode({"exact": 991.0, "coarse": 989.0}, 1000.0)[0] == "coarse"
          and intset.choose_mode({"exact": 991.0, "coarse": 999.0}, 1000.0)[0] == "none")
    # unit: bad header rejected
    try:
        intset.decode_stream(bytes([0xC0]) + b"\x00" * 8,
                             np.zeros((1, 2), int), uniform_cdf(1), TOT)
        check("unit/bad-header-rejected", False)
    except ValueError:
        check("unit/bad-header-rejected", True)

    # constant
    N = 4096
    rgb = np.tile([100, 150, 200], (N, 1))
    for mode in ("none", "exact", "coarse"):
        stream_case("constant", rgb, peaked_cdf(np.full(N, 200)), mode)
    # lattice: 64 keys, B deterministic in key
    yy, xx = np.mgrid[0:128, 0:128]
    R = ((xx // 8) % 8) * 30 + 10
    G = ((yy // 8) % 8) * 30 + 5
    B = (R * 3 + G * 7) % 256
    rgb = np.stack([R.ravel(), G.ravel(), B.ravel()], 1)
    for mode in ("exact", "coarse"):
        stream_case("lattice", rgb, peaked_cdf(rgb[:, 2]), mode)
    # random noise, uniform CDF
    rgb = rng.integers(0, 256, (16384, 3))
    for mode in ("none", "exact", "coarse"):
        stream_case("noise-uniform", rgb, uniform_cdf(len(rgb)), mode)
    # overflow: one key, B cycles all 256 values, then repeats
    Bseq = np.concatenate([np.tile(np.arange(256), 20), np.full(1000, 7)])
    rgb = np.stack([np.full(len(Bseq), 42), np.full(len(Bseq), 43), Bseq], 1)
    stream_case("overflow-cycle256", rgb, uniform_cdf(len(rgb)), "exact")
    # cap boundary: exactly 16 values, then 17th distinct, then repeats
    Bseq = np.concatenate([np.tile(np.arange(16), 200), [16],
                           np.tile(np.arange(17), 100)])
    rgb = np.stack([np.full(len(Bseq), 1), np.full(len(Bseq), 2), Bseq], 1)
    stream_case("cap-boundary-16-17", rgb, peaked_cdf(Bseq, 3.0), "exact")
    # escape-heavy: 4000 keys, second visit always escapes
    rows = []
    for k in range(4000):
        rows.append([k >> 8, k & 0xFF, 0])
        rows.append([k >> 8, k & 0xFF, 1])
    rgb = np.array(rows)
    stream_case("escape-pairs", rgb, peaked_cdf(rgb[:, 2], 2.0), "exact")
    # hit-heavy: 4000 keys, second visit always hits
    rows = []
    for k in range(4000):
        rows.append([k >> 8, k & 0xFF, 9])
        rows.append([k >> 8, k & 0xFF, 9])
    rgb = np.array(rows)
    stream_case("hit-pairs", rgb, peaked_cdf(rgb[:, 2], 2.0), "exact")
    # coarse collisions: low-bit variants share coarse key, not exact
    N = 8192
    R = 100 + (np.arange(N) & 1)
    G = 150 + ((np.arange(N) >> 1) & 1)
    B = np.where(np.arange(N) % 4 == 0, 33, 34)
    rgb = np.stack([R, G, B], 1)
    for mode in ("exact", "coarse"):
        stream_case("coarse-collision", rgb, peaked_cdf(B, 4.0), mode)
    # extremes B=0/255 alternating, tail CDF
    N = 4096
    B = np.where(np.arange(N) % 2, 255, 0)
    rgb = np.stack([np.full(N, 9), np.full(N, 9), B], 1)
    stream_case("extremes-0-255", rgb, peaked_cdf(B, 1.5), "exact")
    # tiny images
    for name, rgb in [("one-pixel", [[5, 6, 7]]),
                      ("two-pixel-same-key", [[5, 6, 7], [5, 6, 7]]),
                      ("two-pixel-escape", [[5, 6, 7], [5, 6, 8]])]:
        rgb = np.array(rgb)
        stream_case(name, rgb, peaked_cdf(rgb[:, 2]), "exact")


def image_case(name, rgb, net, quant, set_pass, collect):
    t0 = time.time()
    C = collect(net, rgb, quant)
    N = C["N"]
    CDF = intset.cdf_from_collect(C, TOT)
    assert (np.diff(CDF, axis=1) >= 1).all() and (CDF[:, -1] == TOT).all()
    rec = dict(name=name, shape=list(rgb.shape), N=N, gr_bits=C["gr_bits"],
               modes={})
    rgb_i = C["rgb"]
    for mode in ("none", "exact", "coarse"):
        float_total, fstats = set_pass(C, mode)
        float_B = float_total - C["gr_bits"] - 2.0
        _, int_bits, stats = intset.encode_symbols(rgb_i, CDF, mode, TOT)
        rec["modes"][mode] = dict(
            float_B_bits=float_B, int_ideal_B_bits=int_bits,
            tax_bits=int_bits - float_B,
            tax_bpsp=(int_bits - float_B) / (3 * N), stats=stats)
        print(f"{name} {mode}: float B {float_B:.1f} int ideal {int_bits:.1f} "
              f"tax {int_bits-float_B:+.1f} bits "
              f"({(int_bits-float_B)/(3*N):+.6f} bpsp)", flush=True)
    # eps-scale attribution, exact mode
    rec["eps_scale_exact_int_bits"] = {}
    for scale in (4096, 16384, 65536):
        _, b, _ = intset.encode_symbols(rgb_i, CDF, "exact", TOT,
                                        eps_scale=scale)
        rec["eps_scale_exact_int_bits"][str(scale)] = b
    _, b_fe, _ = intset.encode_symbols(rgb_i, CDF, "exact", TOT,
                                       eps_float=True)
    rec["exact_int_bits_float_eps"] = b_fe
    print(f"{name} eps scales exact int bits:",
          rec["eps_scale_exact_int_bits"], "float-eps", round(b_fe, 1),
          flush=True)
    # switch on integer totals (GR float bits as mode-independent proxy,
    # +8-bit header byte)
    totals = {m: C["gr_bits"] + rec["modes"][m]["int_ideal_B_bits"] + 8
              for m in ("none", "exact", "coarse")}
    chosen, chosen_bits = intset.choose_mode(totals, totals["none"])
    rec["switch"] = dict(totals=totals, chosen=chosen)
    print(f"{name} switch -> {chosen} "
          f"(none {totals['none']/(3*N):.4f} bpsp, chosen "
          f"{chosen_bits/(3*N):.4f} bpsp)", flush=True)
    # full stream roundtrip, exact + chosen (if different)
    for mode in dict.fromkeys(["exact", chosen]):
        data, bits, stats = intset.encode_stream(rgb_i, CDF, mode, TOT)
        Bout, m = intset.decode_stream(data, rgb_i[:, :2], CDF, TOT)
        rgb_out = rgb_i.copy()
        rgb_out[:, 2] = Bout
        ok = (m == mode and sha(Bout) == sha(rgb_i[:, 2].astype(np.uint8))
              and sha(rgb_out.astype(np.uint8)) == sha(rgb_i.astype(np.uint8)))
        overhead = len(data) * 8 - (bits + 8)
        check(f"image/{name}/{mode}-roundtrip", ok,
              f"bytes={len(data)} ideal+hdr={bits+8:.1f}b "
              f"coder-overhead={overhead:+.1f}b sha={sha(Bout)[:12]}")
        rec["modes"][mode].update(stream_bytes=len(data),
                                  coder_overhead_bits=overhead,
                                  sha256_B=sha(Bout), roundtrip_ok=bool(ok))
    rec["seconds"] = time.time() - t0
    RESULTS["images"].append(rec)
    return rec


def main():
    synthetic()
    from proto3 import Net, Data, features, Quant
    from learn_v3 import collect, set_pass, CKPT
    net = Net.load(CKPT)
    data = Data()
    val = data.val_rgb()
    quant = Quant(net, features(val))
    image_case("val0", val[0], net, quant, set_pass, collect)
    image_case("val1", val[1], net, quant, set_pass, collect)
    # photo crop: first train-split image, center crop (not val, no tuning)
    img = data.img(data.train[0])
    Hh, Ww = img.shape[:2]
    s = min(256, Hh, Ww)
    photo = img[(Hh - s) // 2:(Hh - s) // 2 + s,
                (Ww - s) // 2:(Ww - s) // 2 + s].astype(np.int16)
    print(f"photo crop: train[0] {img.shape} -> {photo.shape}", flush=True)
    image_case("photo-train0", photo, net, quant, set_pass, collect)
    # all-mode roundtrip on a 128x128 val0 subcrop
    sub = val[0][:128, :128]
    C = collect(net, sub, quant)
    CDF = intset.cdf_from_collect(C, TOT)
    for mode in ("none", "exact", "coarse"):
        stream_case("val0-sub128", C["rgb"], CDF, mode)
    RESULTS["pass"] = PASS[0]
    RESULTS["fail"] = FAIL[0]
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "results.json"), "w") as f:
        json.dump(RESULTS, f, indent=1)
    print(f"TOTAL PASS {PASS[0]} FAIL {FAIL[0]}", flush=True)
    sys.exit(1 if FAIL[0] else 0)


if __name__ == "__main__":
    main()
