#!/usr/bin/env python3
"""Val28 eval: pure-integer trunk + integer CDF (TOT=65536) + B exact
sets. Pre-commit PRECOMMIT.md (+amendment 1). No Kodak.
Channel mapping (decodable): trunk ch G,R|G,B|G codes values G,R,B.
Prior work-learn4 accounting coded rgb[:,ch] (R,G,B) against SG
channels; symbol-shift invariance makes bits differ ~1e-5 bpsp
(measured val0), noted in RESULTS. Aggregates -> results.json.
Usage: eval_trunk.py [crop]  (256 default; 512 secondary baseline)
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, time
import numpy as np
from multiprocessing import Pool
HP = os.path.expanduser("~/workspace/holopress")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HP, "work-learn4"))
sys.path.insert(0, os.path.join(HP, "work-v3int"))
TOT = 65536
COL = [1, 0, 2]
CROP = int(sys.argv[1]) if len(sys.argv) > 1 else 256

def run_image(idx):
    import cdf_int as ci
    import intset
    from trunk_int import trunk_image
    from cdf_point import freq_bits
    from PIL import Image
    import json as js
    rows = [js.loads(l) for l in open(os.path.join(
        HP, "work-leap-learn2/manifest.jsonl"))]
    val = [r for r in rows if r["split"] == "val"]
    img = np.asarray(Image.open(os.path.join(
        HP, "work-leap-learn2", val[idx]["file"])).convert("RGB"))
    h, w = img.shape[:2]
    s = min(CROP, h, w)
    rgb = img[(h - s) // 2:(h - s) // 2 + s, (w - s) // 2:(w - s) // 2 + s]
    oadj, F = trunk_image(rgb)
    R = F["R"].reshape(-1, 3); cand = F["cand"].reshape(-1, 3, 6)
    flat = rgb.reshape(-1, 3).astype(np.int64)
    N = len(flat)
    bits_ch = []
    for ch in range(2):  # G, R pointwise
        v = flat[:, COL[ch]]
        bits, _ = freq_bits(oadj[:, ch * 12:(ch + 1) * 12], cand[:, ch],
                            R[:, ch] - v, v, tot=TOT)
        bits_ch.append(bits)
    # B: chunked CDF + set layer (persistent SetState; identical
    # arithmetic to intset.encode_symbols, bounded memory)
    o = oadj[:, 24:36]
    rminB = R[:, 2] - flat[:, 2]
    b_none = 0.0; b_exact = 0.0
    st = intset.SetState("exact")
    applied = hits = 0
    import bisect, math
    for i0 in range(0, N, 32768):
        i1 = min(N, i0 + 32768); sl = slice(i0, i1)
        cdf_B = ci.cdf_all_vec(o[sl, 0], o[sl, 1], o[sl, 2], o[sl, 3],
                               o[sl, 4], o[sl, 5], o[sl, 6:12],
                               cand[sl, 2], rminB[sl], tot=TOT)
        ar = np.arange(i1 - i0)
        freqB = cdf_B[ar, flat[sl, 2] + 1] - cdf_B[ar, flat[sl, 2]]
        assert (freqB >= 1).all()
        b_none += float(-np.log2(freqB / TOT).sum())
        for ii in range(i1 - i0):
            Rv, Gv, Bv = (int(flat[i0 + ii, 0]), int(flat[i0 + ii, 1]),
                          int(flat[i0 + ii, 2]))
            cdf = cdf_B[ii]
            V = st.lookup(Rv, Gv)
            if V is None:
                b_exact -= math.log2(int(cdf[Bv + 1] - cdf[Bv]) / TOT)
            else:
                freqs = [int(cdf[v + 1] - cdf[v]) for v in V]
                pv = sum(freqs)
                ctx = intset.nv_bucket(len(V)) * 4 + intset.pv_bucket(pv, TOT)
                applied += 1
                iB = bisect.bisect_left(V, Bv)
                hit = iB < len(V) and V[iB] == Bv
                e_q = st.eps[ctx]
                if hit:
                    hits += 1
                    b_exact -= math.log2((intset.EPS_SCALE - e_q)
                                         / intset.EPS_SCALE)
                    b_exact -= math.log2(freqs[iB] / pv)
                else:
                    b_exact -= math.log2(e_q / intset.EPS_SCALE)
                    sub = sum(freqs[:iB])
                    b_exact -= math.log2(int(cdf[Bv + 1] - cdf[Bv])
                                         / (TOT - pv))
                st.eps[ctx] = intset.eps_update(e_q, 0 if hit else 1)
            st.insert(Rv, Gv, Bv)
    bits_ch.append(b_none)
    stats = dict(applied=applied, hits=hits,
                 distinct_keys=len(st.sets))
    gr = bits_ch[0] + bits_ch[1]
    total_none = gr + b_none
    total_exact = gr + b_exact + 8.0  # header byte, as work-learn4
    switched = total_exact if total_exact <= 0.99 * total_none else total_none
    return dict(idx=idx, N=N, crop=s, bits_ch=bits_ch, b_none=b_none,
                b_exact=b_exact, total_none=total_none,
                total_exact=total_exact, switched=switched,
                exact_chosen=bool(switched == total_exact), stats=stats)

if __name__ == "__main__":
    t0 = time.time()
    with Pool(2) as pool:
        res = pool.map(run_image, list(range(12, 40)))
    N = sum(r["N"] for r in res)
    agg = dict(crop=CROP, n_images=len(res), total_px=N,
               sets_off_bpsp=sum(r["total_none"] for r in res) / (3 * N),
               exact_bpsp=sum(r["total_exact"] for r in res) / (3 * N),
               switched_bpsp=sum(r["switched"] for r in res) / (3 * N),
               bits_ch_bpsp=[sum(r["bits_ch"][ch] for r in res) / (3 * N)
                             for ch in range(3)],
               exact_chosen_images=sum(r["exact_chosen"] for r in res),
               set_gain_bpsp=(sum(r["total_none"] - r["total_exact"]
                                  for r in res) / (3 * N)),
               elapsed_s=time.time() - t0)
    print(json.dumps(agg, indent=1))
    json.dump(dict(agg=agg, per_image=res),
              open(os.path.join(HERE, f"results_c{CROP}.json"), "w"), indent=1)
