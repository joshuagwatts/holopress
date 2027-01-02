#!/usr/bin/env python3
"""Correctness (work-learn8 G4): causality audit, blockwise==trunk_image,
C eval==Python eval, serial-causal roundtrip SHA-256 exact.
Dev data: synthetic + val0/val1 calibration crops only.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, hashlib, bisect
import numpy as np
from PIL import Image
HP = os.path.expanduser("~/workspace/holopress")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HP, "work-learn4"))
sys.path.insert(0, os.path.join(HP, "work-v3int"))
import cdf_int as ci
import intset
from causal import features_causal, Data
from trunk_int import trunk_image
from int_eval import trunk_blocks, eval_image_c, eval_image_py, TOT

def val_crop(idx, s=256):
    rows = Data().val
    img = np.asarray(Image.open(os.path.join(
        HP, "work-leap-learn2", rows[idx]["file"])).convert("RGB"))
    h, w = img.shape[:2]
    return img[(h - s) // 2:(h - s) // 2 + s, (w - s) // 2:(w - s) // 2 + s]

def audit_features():
    rng = np.random.default_rng(3)
    for name, img in [("synthetic", rng.integers(0, 256, (40, 50, 3))),
                      ("val0", val_crop(0, 64).astype(np.int64))]:
        img = img.astype(np.int16)
        Hh, Ww = img.shape[:2]
        F = features_causal(img[None])
        for (y, x) in [(0, 0), (0, 1), (0, Ww - 1), (1, 0), (5, 0),
                       (5, 5), (Hh - 1, Ww - 1)]:
            img2 = img.copy(); flat = img2.reshape(-1, 3)
            i = y * Ww + x
            flat[i:] = rng.integers(0, 256, flat[i:].shape)
            F2 = features_causal(img2[None])
            assert np.array_equal(F["X"][0, y, x], F2["X"][0, y, x]), (name, y, x)
            assert np.array_equal(F["NR"][0, y, x], F2["NR"][0, y, x])
            assert np.array_equal(F["pred"][0, y, x], F2["pred"][0, y, x])
            assert np.array_equal(F["cand"][0, y, x, 0], F2["cand"][0, y, x, 0])
        # current G only: trunk features invariant, R/B candidates shift
        img3 = img.copy(); img3[5, 5, 1] = (int(img3[5, 5, 1]) + 37) % 256
        F3 = features_causal(img3[None])
        assert np.array_equal(F["X"][0, 5, 5], F3["X"][0, 5, 5])
        assert not np.array_equal(F["cand"][0, 5, 5, 1:], F3["cand"][0, 5, 5, 1:])
        print(f"causality audit {name}: PASS (7 positions + current-G)")

def check_blockwise():
    rng = np.random.default_rng(7)
    synths = {
        "flat": np.full((37, 53, 3), 128, np.uint8),
        "noise": rng.integers(0, 256, (64, 48, 3), dtype=np.uint8),
        "tiny1x1": np.array([[[10, 200, 30]]], np.uint8),
        "tiny1x7": rng.integers(0, 256, (1, 7, 3), dtype=np.uint8),
        "tiny7x1": rng.integers(0, 256, (7, 1, 3), dtype=np.uint8),
        "val0_c256": val_crop(0),
        "val1_c256": val_crop(1),
    }
    for name, img in synths.items():
        oadj, F = trunk_image(img)
        blocks = list(trunk_blocks(img, block=16))
        o2 = np.concatenate([b[0] for b in blocks])
        cand2 = np.concatenate([b[1] for b in blocks])
        R2 = np.concatenate([b[2] for b in blocks])
        assert np.array_equal(oadj, o2), name
        assert np.array_equal(F["cand"].reshape(-1, 3, 6), cand2), name
        assert np.array_equal(F["R"].reshape(-1, 3), R2), name
        print(f"blockwise==trunk_image {name}: PASS")

def check_eval():
    rng = np.random.default_rng(11)
    palette = np.array([[200, 30, 30], [30, 200, 30], [30, 30, 200],
                        [200, 200, 30]], np.uint8)
    cases = {
        "palette64": palette[(np.indices((64, 64)).sum(0) // 3) % 4],
        "noise48": rng.integers(0, 256, (48, 48, 3), dtype=np.uint8),
        "val0_64": val_crop(0, 64),
        "val1_64": val_crop(1, 64),
    }
    for name, img in cases.items():
        dc = eval_image_c(img); dp = eval_image_py(img)
        for k in ("total_none", "total_exact", "total_coarse", "switched"):
            assert abs(dc[k] - dp[k]) < 1e-6 * max(1, dp[k]), (name, k, dc[k], dp[k])
        for k in ("exact_applied", "exact_hits", "exact_keys",
                  "coarse_applied", "coarse_hits", "coarse_keys"):
            assert dc[k] == dp[k], (name, k)
        print(f"C eval==Python eval {name}: PASS "
              f"none {dc['total_none']/(3*dc['N']):.4f} "
              f"exact {dc['total_exact']/(3*dc['N']):.4f} bpsp")

def chan_params(oadj_ch, cand, rmin):
    return ci.ChanParams(int(oadj_ch[0]), int(oadj_ch[1]), int(oadj_ch[2]),
                         int(oadj_ch[3]), int(oadj_ch[4]), int(oadj_ch[5]),
                         [int(v) for v in oadj_ch[6:12]],
                         [int(v) for v in cand], int(rmin), tot=TOT)

def roundtrip_serial(rgb):
    """Adapted from work-learn5 test_trunk: encode from full-image
    integer trunk; decode pixel-serially recomputing trunk from
    decoded-so-far at each channel stage (proves causality staging)."""
    Hh, Ww = rgb.shape[:2]
    oadj, F = trunk_image(rgb)
    R = F["R"].reshape(-1, 3); cand = F["cand"].reshape(-1, 3, 6)
    flat = rgb.reshape(-1, 3).astype(np.int64)
    streams = {}; cdf_B = np.empty((len(flat), 257), np.int64)
    COL = [1, 0, 2]
    for ch in range(3):
        enc = intset.RangeEncoder()
        for i in range(len(flat)):
            cp = chan_params(oadj[i, ch * 12:(ch + 1) * 12], cand[i, ch],
                             R[i, ch] - flat[i, COL[ch]])
            if ch == 2:
                cdf_B[i] = cp.cdf_all()
            else:
                v = int(flat[i, COL[ch]])
                enc.encode(cp.cdf_at(v), cp.cdf_at(v + 1) - cp.cdf_at(v), TOT)
        if ch < 2:
            streams[ch] = enc.finish()
    b_stream, b_bits, b_stats = intset.encode_stream(flat, cdf_B, "exact", TOT)
    dec = {0: intset.RangeDecoder(streams[0]),
           1: intset.RangeDecoder(streams[1])}
    b_dec = intset.RangeDecoder(b_stream[1:])
    st = intset.SetState("exact")
    partial = np.zeros_like(rgb); out = np.zeros_like(rgb)
    for y in range(Hh):
        for x in range(Ww):
            i = y * Ww + x
            vals = [0, 0, 0]
            for ch in range(3):
                partial[y, x] = vals
                o2, F2 = trunk_image(partial)
                assert np.array_equal(o2[i, ch * 12:(ch + 1) * 12],
                                      oadj[i, ch * 12:(ch + 1) * 12]), (y, x, ch)
                cand2 = F2["cand"].reshape(-1, 3, 6)
                pred = F2["pred"].reshape(-1, 3)[i, ch]
                rmin = -int(pred) if ch == 0 else -vals[1] - int(pred)
                cp = chan_params(o2[i, ch * 12:(ch + 1) * 12],
                                 cand2[i, ch], rmin)
                if ch < 2:
                    c = dec[ch].cum(TOT); lo, hi = 0, 255
                    while lo < hi:
                        mid = (lo + hi) // 2
                        if cp.cdf_at(mid + 1) > c: hi = mid
                        else: lo = mid + 1
                    v = lo
                    dec[ch].update(cp.cdf_at(v),
                                   cp.cdf_at(v + 1) - cp.cdf_at(v), TOT)
                else:
                    cdf = np.array(cp.cdf_all())
                    V = st.lookup(vals[0], vals[1])
                    if V is None:
                        c = b_dec.cum(TOT)
                        v = int(np.searchsorted(cdf, c, side="right")) - 1
                        b_dec.update(int(cdf[v]),
                                     int(cdf[v + 1] - cdf[v]), TOT)
                    else:
                        freqs = [int(cdf[vv + 1] - cdf[vv]) for vv in V]
                        pv = sum(freqs)
                        ctx = intset.nv_bucket(len(V)) * 4 + \
                            intset.pv_bucket(pv, TOT)
                        e_q = st.eps[ctx]
                        c = b_dec.cum(intset.EPS_SCALE)
                        if c < intset.EPS_SCALE - e_q:
                            b_dec.update(0, intset.EPS_SCALE - e_q,
                                         intset.EPS_SCALE)
                            st.eps[ctx] = intset.eps_update(e_q, 0)
                            c2 = b_dec.cum(pv); acc = 0; v = V[-1]
                            for vv, f in zip(V, freqs):
                                if c2 < acc + f:
                                    v = vv; b_dec.update(acc, f, pv); break
                                acc += f
                        else:
                            b_dec.update(intset.EPS_SCALE - e_q, e_q,
                                         intset.EPS_SCALE)
                            st.eps[ctx] = intset.eps_update(e_q, 1)
                            total = TOT - pv
                            c2 = b_dec.cum(total)
                            prefix = [0]
                            for f in freqs: prefix.append(prefix[-1] + f)
                            lo, hi = 0, 255
                            while lo < hi:
                                mid = (lo + hi) // 2
                                sub = prefix[bisect.bisect_right(V, mid)]
                                if int(cdf[mid + 1]) - sub > c2: hi = mid
                                else: lo = mid + 1
                            v = lo
                            sub = prefix[bisect.bisect_left(V, v)]
                            b_dec.update(int(cdf[v]) - sub,
                                         int(cdf[v + 1] - cdf[v]), total)
                    st.insert(vals[0], vals[1], v)
                vals[COL[ch]] = v
            out[y, x] = vals; partial[y, x] = vals
    ok = hashlib.sha256(out.tobytes()).hexdigest() == \
        hashlib.sha256(np.asarray(rgb, np.uint8).tobytes()).hexdigest()
    print(f"roundtrip {Ww}x{Hh}: sha_exact={ok} G/R {len(streams[0])}+"
          f"{len(streams[1])}B B {len(b_stream)}B stats {b_stats}")
    assert ok
    return ok

if __name__ == "__main__":
    audit_features()
    check_blockwise()
    check_eval()
    palette = np.array([[200, 30, 30], [30, 200, 30], [30, 30, 200],
                        [200, 200, 30]], np.uint8)
    roundtrip_serial(palette[(np.indices((16, 16)).sum(0) // 3) % 4])
    roundtrip_serial(val_crop(0)[120:132, 120:132])
    rng = np.random.default_rng(5)
    roundtrip_serial(rng.integers(0, 256, (9, 11, 3), dtype=np.uint8))
    print("ALL TESTS PASS")
