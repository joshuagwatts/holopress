#!/usr/bin/env python3
"""Correctness: Python integer trunk == C trunk (hash), pointwise CDF
== materialized CDF, serial-causal full-RGB roundtrip SHA-256 exact.
Dev data: synthetic + val0/val1 calibration crops only (no val28).
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, subprocess, hashlib, bisect
import numpy as np
HP = os.path.expanduser("~/workspace/holopress")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HP, "work-learn4"))
sys.path.insert(0, os.path.join(HP, "work-v3int"))
import cdf_int as ci
import intset
from trunk_int import trunk_image
from cdf_point import cdf_at_vec

HERE = os.path.dirname(os.path.abspath(__file__))
TOT = 65536

def fnv_hash(oadj, hstate):
    h = 1469598103934665603
    for arr in (oadj, hstate):
        for v in np.asarray(arr, dtype=np.int64).reshape(-1):
            u = int(v) & 0xFFFFFFFF
            for i in range(4):
                h ^= (u >> (8 * i)) & 0xFF
                h = (h * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h

def c_hash(rgb):
    Hh, Ww = rgb.shape[:2]
    p = subprocess.run([os.path.join(HERE, "trunk"), "hash", str(Ww), str(Hh)],
                       input=np.asarray(rgb, dtype=np.uint8).tobytes(),
                       capture_output=True)
    assert p.returncode == 0, p.stderr
    return int(p.stdout.decode().strip(), 16)

def check_image(name, rgb):
    oadj, F, hstate = trunk_image(rgb, want_state=True)
    Hh, Ww = rgb.shape[:2]
    p = subprocess.run([os.path.join(HERE, "trunk"), "dump", str(Ww), str(Hh)],
                       input=np.asarray(rgb, dtype=np.uint8).tobytes(),
                       capture_output=True)
    assert p.returncode == 0, p.stderr
    mine = oadj.astype("<i4").tobytes() + hstate.astype("<i4").tobytes()
    ok = hashlib.sha256(mine).hexdigest() == hashlib.sha256(p.stdout).hexdigest()
    print(f"{name}: sha256 python==C {ok} ({len(mine)} bytes)")
    assert ok and mine == p.stdout
    return oadj, F

def chan_params(oadj_ch, cand, rmin):
    return ci.ChanParams(int(oadj_ch[0]), int(oadj_ch[1]), int(oadj_ch[2]),
                         int(oadj_ch[3]), int(oadj_ch[4]), int(oadj_ch[5]),
                         [int(v) for v in oadj_ch[6:12]],
                         [int(v) for v in cand], int(rmin), tot=TOT)

def roundtrip_serial(rgb):
    """Encode from full-image integer trunk; decode pixel-serially,
    recomputing trunk from decoded-so-far image at each channel stage
    (proves causality staging). 3 streams: G, R, B(exact sets)."""
    Hh, Ww = rgb.shape[:2]
    oadj, F = trunk_image(rgb)
    R = F["R"].reshape(-1, 3); cand = F["cand"].reshape(-1, 3, 6)
    flat = rgb.reshape(-1, 3).astype(np.int64)
    # encode G/R symbols + B CDF rows
    streams = {}
    cdf_B = np.empty((len(flat), 257), np.int64)
    COL = [1, 0, 2]  # trunk ch G,R|G,B|G codes values G,R,B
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
    # serial decode
    dec = {0: intset.RangeDecoder(streams[0]),
           1: intset.RangeDecoder(streams[1])}
    b_dec = intset.RangeDecoder(b_stream[1:])
    st = intset.SetState("exact")
    partial = np.zeros_like(rgb)
    out = np.zeros_like(rgb)
    for y in range(Hh):
        for x in range(Ww):
            i = y * Ww + x
            vals = [0, 0, 0]  # RGB
            for ch in range(3):  # stages G, R, B
                partial[y, x] = vals  # current pixel: decoded chans set
                o2, F2 = trunk_image(partial)
                # channel params must equal encoder's (causality)
                assert np.array_equal(o2[i, ch * 12:(ch + 1) * 12],
                                      oadj[i, ch * 12:(ch + 1) * 12]), (y, x, ch)
                R2 = F2["R"].reshape(-1, 3); cand2 = F2["cand"].reshape(-1, 3, 6)
                pred = F2["pred"].reshape(-1, 3)[i, ch]
                # rmin: ch0 -pred_G; ch1 -G-pred_RG; ch2 -G-pred_BG
                rmin = -int(pred) if ch == 0 else -vals[1] - int(pred)
                cp = chan_params(o2[i, ch * 12:(ch + 1) * 12], cand2[i, ch], rmin)
                if ch < 2:
                    c = dec[ch].cum(TOT)
                    lo, hi = 0, 255
                    while lo < hi:
                        mid = (lo + hi) // 2
                        if cp.cdf_at(mid + 1) > c: hi = mid
                        else: lo = mid + 1
                    v = lo
                    dec[ch].update(cp.cdf_at(v), cp.cdf_at(v + 1) - cp.cdf_at(v), TOT)
                else:
                    cdf = np.array(cp.cdf_all())
                    V = st.lookup(vals[0], vals[1])  # key (R,G), decoded
                    if V is None:
                        c = b_dec.cum(TOT)
                        v = int(np.searchsorted(cdf, c, side="right")) - 1
                        b_dec.update(int(cdf[v]), int(cdf[v + 1] - cdf[v]), TOT)
                    else:
                        freqs = [int(cdf[vv + 1] - cdf[vv]) for vv in V]
                        pv = sum(freqs)
                        ctx = intset.nv_bucket(len(V)) * 4 + intset.pv_bucket(pv, TOT)
                        e_q = st.eps[ctx]
                        c = b_dec.cum(intset.EPS_SCALE)
                        if c < intset.EPS_SCALE - e_q:
                            b_dec.update(0, intset.EPS_SCALE - e_q, intset.EPS_SCALE)
                            st.eps[ctx] = intset.eps_update(e_q, 0)
                            c2 = b_dec.cum(pv); acc = 0; v = V[-1]
                            for vv, f in zip(V, freqs):
                                if c2 < acc + f:
                                    v = vv; b_dec.update(acc, f, pv); break
                                acc += f
                        else:
                            b_dec.update(intset.EPS_SCALE - e_q, e_q, intset.EPS_SCALE)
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
            out[y, x] = vals
            partial[y, x] = vals
    ok = hashlib.sha256(out.tobytes()).hexdigest() == \
        hashlib.sha256(np.asarray(rgb, np.uint8).tobytes()).hexdigest()
    print(f"roundtrip {Ww}x{Hh}: sha_exact={ok} G/R stream "
          f"{len(streams[0])}+{len(streams[1])}B B stream {len(b_stream)}B "
          f"B stats {b_stats}")
    assert ok
    return ok

if __name__ == "__main__":
    rng = np.random.default_rng(7)
    synths = {
        "flat128": np.full((37, 53, 3), 128, np.uint8),
        "black": np.zeros((16, 16, 3), np.uint8),
        "white": np.full((16, 16, 3), 255, np.uint8),
        "noise": rng.integers(0, 256, (64, 48, 3), dtype=np.uint8),
        "checker": (((np.indices((32, 32)).sum(0) % 2) * 255)
                    .astype(np.uint8)[..., None] * np.ones((1, 1, 3), np.uint8)),
        "gradient": np.stack([np.tile(np.arange(256, dtype=np.uint8), (64, 1)),
                              np.tile(np.arange(64, dtype=np.uint8)[:, None] * 4, (1, 256)),
                              np.full((64, 256), 77, np.uint8)], -1),
        "tiny1x1": np.array([[[10, 200, 30]]], np.uint8),
        "tiny1x7": rng.integers(0, 256, (1, 7, 3), dtype=np.uint8),
        "tiny7x1": rng.integers(0, 256, (7, 1, 3), dtype=np.uint8),
    }
    for name, img in synths.items():
        check_image(name, img)
    # val0/val1 calibration crops (dev only)
    sys.path.insert(0, os.path.join(HP, "work-learn3"))
    from proto3 import Data
    from PIL import Image
    rows = Data().val
    crops = {}
    for idx in (0, 1):
        img = np.asarray(Image.open(os.path.join(
            HP, "work-leap-learn2", rows[idx]["file"])).convert("RGB"))
        h, w = img.shape[:2]
        crops[idx] = img[(h - 256) // 2:(h - 256) // 2 + 256,
                         (w - 256) // 2:(w - 256) // 2 + 256]
        check_image(f"val{idx}_c256", crops[idx])
    # pointwise vs materialized CDF on val0 subset, all channels
    oadj, F = trunk_image(crops[0])
    R = F["R"].reshape(-1, 3); cand = F["cand"].reshape(-1, 3, 6)
    flat = crops[0].reshape(-1, 3).astype(np.int64)
    sel = rng.choice(len(flat), 2000, replace=False)
    for ch in range(3):
        o = oadj[sel, ch * 12:(ch + 1) * 12]
        rmin = R[sel, ch] - flat[sel, ch]
        cdf_mat = ci.cdf_all_vec(o[:, 0], o[:, 1], o[:, 2], o[:, 3], o[:, 4],
                                 o[:, 5], o[:, 6:12], cand[sel, ch], rmin,
                                 tot=TOT)
        for k in (0, 1, 17, 128, 255, 256):
            pw = cdf_at_vec(o, cand[sel, ch], rmin,
                            np.full(len(sel), k), tot=TOT)
            assert np.array_equal(pw, cdf_mat[:, k]), (ch, k)
        v = flat[sel, ch]
        pw = cdf_at_vec(o, cand[sel, ch], rmin, v, tot=TOT)
        assert np.array_equal(pw, cdf_mat[np.arange(len(sel)), v])
    print("pointwise CDF == materialized CDF: OK (2000px x 3ch x 7 boundaries)")
    # serial roundtrips: synthetic + val0 center 32x32
    palette = np.array([[200, 30, 30], [30, 200, 30], [30, 30, 200],
                        [200, 200, 30]], np.uint8)
    pat = palette[(np.indices((16, 16)).sum(0) // 3) % 4]
    roundtrip_serial(pat)
    roundtrip_serial(crops[0][120:132, 120:132])
    print("ALL TESTS PASS")
