#!/usr/bin/env python3
"""Lane B residual conditional-MI mining. Creator: Joshua Garrett Watts / Holowatts.
Method/gates pre-committed in GATES.md. Usage: mine.py [item,item,...] -> results.json
Planes [G,R-G,B-G,A], MED residual, strong baseline C0, prequential gain via ./preq.
"""
import os, sys, json, subprocess, hashlib
import numpy as np
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
ARCHIVE = open(os.path.join(HP, "work-merge3/archive-items.txt")).read().strip().split(",")
M14 = {r["item"]: r for r in (json.loads(l) for l in open(os.path.join(HP, "work-merge14/archive.jsonl")))}
CAP_PX = 262144

def load(name):
    if name in META:
        w, h = META[name]
        rgba = open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
        assert len(rgba) == w * h * 4
        return w, h, rgba
    return flatcorpus.load(name)

def klass(name):
    if name.startswith("cathedral"): return "cathedral"
    if name.startswith("alpha"): return "alpha"
    if name.startswith("flat") or name.startswith("screenshot"): return "flat"
    if name in ("photo-ish",) or name.startswith("footage"): return "photo"
    return "synth"

FEATURES = [  # name, levels, kind
 ("K1_qgradpair",81,"known"),("K2_WWres",9,"known"),("K3_NNres",9,"known"),
 ("K4_NEres",9,"known"),("K5_copyhit",2,"event"),("K6_hrun",6,"event"),
 ("K7_Nres",9,"known"),("K8_Wres",9,"known"),
 ("N1_xmod4",4,"known"),("N2_ymod4",4,"known"),("N3_phase64",64,"known"),
 ("N4_normpos",16,"novel"),("N5_border",6,"novel"),
 ("N6_res_x-3",9,"partial"),("N7_res_y-3",9,"partial"),
 ("N8_res_x-2y-1",9,"novel"),("N9_res_x-1y-2",9,"novel"),("N10_res_x+2y-1",9,"novel"),
 ("N11_curv",9,"partial"),("N12_lap",9,"partial"),("N13_orient",10,"novel"),
 ("N14_locvar",5,"novel"),("N15_winratio",5,"known"),("N16_signrun",6,"known"),
 ("N17_sincezero",6,"partial"),("N18_vrun",6,"event"),("N19_recency",7,"event"),
 ("N20_alphaclass",3,"novel"),("N21_crossgrad",4,"novel"),("N22_lsb",16,"novel"),
 ("N23_medmod4",4,"novel"),("N24_prevallzero",2,"known"),("N25_tile64edge",4,"novel"),
 ("SHUF_K1",81,"control"),("SHUF_N13",10,"control"),("SHUF_N22",16,"control"),
 ("NONCAUSAL_res_x+1",9,"control"),
 ("C_N4xN13",160,"combo"),("C_N11xN13",90,"combo"),("C_N8xN9",81,"combo"),
 ("C_N14xN13",50,"combo"),("C_N20xN21",12,"combo"),("C_N22xN23",64,"combo"),
 ("C_N6xN7",81,"combo"),("C_N4xN14",80,"combo"),("C_N13xN12",90,"combo"),
]
FIDX = {n: i for i, (n, _, _) in enumerate(FEATURES)}

def shift(A, dy, dx):
    """A[y-dy, x-dx] with edge replication. A 2D."""
    H, W = A.shape
    P = np.pad(A, ((3, 3), (3, 3)), mode="edge")
    return P[3 - dy:3 - dy + H, 3 - dx:3 - dx + W]

def sb9(v):
    a = np.abs(v.astype(np.int32))
    mc = np.digitize(a, [1, 2, 4, 16])  # 0..4
    return np.where(v == 0, 0, np.where(v > 0, mc, 4 + mc)).astype(np.uint8)

def bucket_run(run):
    return np.digitize(run, [1, 2, 3, 4, 8]).astype(np.uint8)  # 0..5

def preq(S, C0, PAR, F, levels, nsym, plugin=True, crossfit=True, adj=None):
    N = len(S); nfeat = F.shape[1]
    assert all(int(F[:, j].max(initial=0)) < levels[j] for j in range(nfeat)), "level overflow"
    if adj is None: adj = PAR
    hdr = np.array([N, nsym, int(C0.max()) + 1, int(PAR.max()) + 1, nfeat,
                    (1 if plugin else 0) | (2 if crossfit else 0),
                    int(adj.max()) + 1], dtype=np.int32)
    inp = b"".join([hdr.tobytes(), np.array(levels, dtype=np.int32).tobytes(),
                    S.astype(np.uint8).tobytes(), C0.astype(np.int32).tobytes(),
                    PAR.astype(np.int32).tobytes(), adj.astype(np.int32).tobytes(),
                    F.astype(np.uint8).tobytes()])
    out = subprocess.run([os.path.join(BASE, "preq")], input=inp,
                         capture_output=True, check=True).stdout.decode().splitlines()
    nll0, nll0cf = map(float, out[0].split())
    gains = [tuple(map(float, l.split())) for l in out[1:]]  # a16,a2,plugin,crossfit
    assert len(gains) == nfeat and all(len(g) == 5 for g in gains)
    return nll0, nll0cf, gains

def mine_item(name):
    w, h, rgba = load(name)
    img = np.frombuffer(rgba, dtype=np.uint8).reshape(h, w, 4).astype(np.int16)
    Rr, Gg, Bb, Aa = img[:, :, 0], img[:, :, 1], img[:, :, 2], img[:, :, 3]
    planes = [Gg, (Rr - Gg), (Bb - Gg), Aa]
    # sampled rows: contiguous bands of 16
    if w * h <= CAP_PX:
        rows = np.arange(h)
    else:
        nb = max(1, CAP_PX // (w * 16)); bh = 16
        starts = np.linspace(0, h - bh, nb).round().astype(int)
        rows = np.unique(np.concatenate([np.arange(s, s + bh) for s in starts]))
    npix = len(rows) * w; N = npix * 4
    F = np.zeros((N, len(FEATURES)), dtype=np.uint8)
    S = np.zeros(N, dtype=np.uint8); C0 = np.zeros(N, dtype=np.int32)
    PAR = np.zeros(N, dtype=np.int32); C0B = np.zeros(N, dtype=np.int32); MAG = np.zeros(N, dtype=np.uint8)
    PARITY = np.zeros(N, dtype=np.uint8); MOD4 = np.zeros(N, dtype=np.uint8)
    yy = np.arange(h)[:, None]; xx = np.arange(w)[None, :]
    # pixel-level features (broadcast to channels)
    col32 = np.frombuffer(rgba, dtype=np.uint32).reshape(h, w)
    eqW = np.zeros((h, w), bool); eqW[:, 1:] = col32[:, 1:] == col32[:, :-1]
    idxw = np.arange(w, dtype=np.int32)[None, :]
    lb = np.maximum.accumulate(np.where(eqW, 0, idxw), axis=1)
    hrun = bucket_run(idxw - lb)
    eqN = np.zeros((h, w), bool); eqN[1:, :] = col32[1:, :] == col32[:-1, :]
    idh = np.arange(h, dtype=np.int32)[:, None]
    lbv = np.maximum.accumulate(np.where(eqN, 0, idh), axis=0)
    vrun = bucket_run(idh - lbv)
    # recency of exact color (raster, strictly before)
    flat = col32.ravel(); order = np.argsort(flat, kind="stable")
    sf = flat[order]; prevpos = np.full(len(flat), -1, dtype=np.int32)
    same = np.zeros(len(flat), bool); same[1:] = sf[1:] == sf[:-1]
    prevpos[order[1:][same[1:]]] = order[:-1][same[1:]]
    dist = np.where(prevpos < 0, -1, np.arange(len(flat), dtype=np.int32) - prevpos).reshape(h, w)
    recency = np.where(dist < 0, 0, 1 + np.digitize(dist, [2, 5, 17, 65, 1025])).astype(np.uint8)
    Aw = shift(Aa, 0, 1)
    alphaclass = np.where(Aw == 0, 0, np.where(Aw == 255, 1, 2)).astype(np.uint8)
    border_d = np.minimum(np.minimum(xx, yy), np.minimum(w - 1 - xx, h - 1 - yy))
    pixfeat = {
        "K6_hrun": hrun, "N18_vrun": vrun, "N19_recency": recency,
        "N20_alphaclass": alphaclass,
        "N1_xmod4": np.broadcast_to((xx % 4).astype(np.uint8), (h, w)).copy(),
        "N2_ymod4": np.broadcast_to((yy % 4).astype(np.uint8), (h, w)).copy(),
        "N3_phase64": ((yy % 8) * 8 + (xx % 8)).astype(np.uint8),
        "N4_normpos": ((np.minimum(yy * 4 // max(h, 1), 3)) * 4 +
                       np.minimum(xx * 4 // max(w, 1), 3)).astype(np.uint8),
        "N5_border": np.digitize(border_d, [1, 2, 3, 4, 8]).astype(np.uint8),
        "N25_tile64edge": (((xx // 64 + yy // 64) % 2) * 2 +
                           ((xx % 64 < 4) | (yy % 64 < 4))).astype(np.uint8),
    }
    for nm, A in pixfeat.items():
        F[:, FIDX[nm]] = np.repeat(A[rows].ravel(), 4)
    del yy, xx, col32, eqW, eqN, flat, order, sf, prevpos, dist, pixfeat, hrun, vrun, recency, alphaclass, border_d, lb, lbv, Aw
    # per-plane
    residuals = []
    act_by_plane = []
    for ch in range(4):
        P = planes[ch]
        Wv, Nv, NWv, NEv = shift(P, 0, 1), shift(P, 1, 0), shift(P, 1, 1), shift(P, 1, -1)
        med = np.where(NWv >= np.maximum(Wv, Nv), np.minimum(Wv, Nv),
              np.where(NWv <= np.minimum(Wv, Nv), np.maximum(Wv, Nv), Wv + Nv - NWv))
        r = (P - med).astype(np.int16)
        residuals.append(r)
        act = (np.abs(Wv - NWv) + np.abs(Nv - NWv) + np.abs(NEv - Nv)).astype(np.int32)
        act_by_plane.append(act.astype(np.int16))
    prevallzero = np.zeros((h, w), np.uint8)
    allzero = np.ones((h, w), bool)
    for r in residuals: allzero &= (r == 0)
    prevallzero[:, 1:] = allzero[:, :-1]
    F[:, FIDX["N24_prevallzero"]] = np.repeat(prevallzero[rows].ravel(), 4)
    for ch in range(4):
        P = planes[ch]; r = residuals[ch]; act = act_by_plane[ch].astype(np.int32)
        Wv, Nv, NWv, NEv = shift(P, 0, 1), shift(P, 1, 0), shift(P, 1, 1), shift(P, 1, -1)
        sl = slice(ch, None, 4)
        magc = np.digitize(np.abs(r.astype(np.int32)),
                           [1, 2, 3, 4, 6, 9, 14, 22, 34, 52, 80, 124, 192, 296]).astype(np.uint8)
        S[sl] = np.where(r == 0, 0, np.where(r > 0, magc, 14 + magc))[rows].ravel()
        MAG[sl] = magc[rows].ravel()
        PARITY[sl] = (r & 1)[rows].ravel().astype(np.uint8)
        MOD4[sl] = (r & 3)[rows].ravel().astype(np.uint8)
        act8 = np.digitize(act, [1, 2, 4, 8, 16, 32, 64])
        gsign = (np.sign(Wv - NWv) + 1) * 3 + (np.sign(Nv - NWv) + 1)
        if ch == 0: prevr = shift(residuals[3], 0, 1)
        else: prevr = residuals[ch - 1]
        pa = np.abs(prevr.astype(np.int32))
        prev5 = np.where(prevr == 0, 0, np.where(prevr > 0,
                         np.where(pa <= 3, 1, 2), np.where(pa <= 3, 3, 4)))
        C0[sl] = (((ch * 8 + act8) * 9 + gsign) * 5 + prev5)[rows].ravel()
        PAR[sl] = (ch * 8 + act8)[rows].ravel()
        wr = shift(r, 0, 1); wa = np.abs(wr.astype(np.int32))
        wres5 = np.where(wr == 0, 0, np.where(wr > 0,
                         np.where(wa <= 3, 1, 2), np.where(wa <= 3, 3, 4)))
        C0B[sl] = ((((ch * 8 + act8) * 9 + gsign) * 5 + prev5) * 5 + wres5)[rows].ravel()
        def qgrad(d):
            a = np.abs(d.astype(np.int32))
            q = np.digitize(a, [1, 3, 7, 15, 31, 63, 127, 255])  # 0..8
            return np.where(d < 0, 8 - q, q)
        feats = {
            "K1_qgradpair": (qgrad(Wv - NWv) * 9 + qgrad(Nv - NWv)).astype(np.uint8),
            "K2_WWres": sb9(shift(r, 0, 2)), "K3_NNres": sb9(shift(r, 2, 0)),
            "K4_NEres": sb9(shift(r, 1, -1)),
            "K5_copyhit": ((P == Wv) | (P == Nv) | (P == NWv) | (P == NEv)).astype(np.uint8),
            "N6_res_x-3": sb9(shift(r, 0, 3)), "N7_res_y-3": sb9(shift(r, 3, 0)),
            "N8_res_x-2y-1": sb9(shift(r, 1, 2)), "N9_res_x-1y-2": sb9(shift(r, 2, 1)),
            "N10_res_x+2y-1": sb9(shift(r, 1, -2)),
            "N11_curv": sb9((Wv - 2 * NWv + Nv).astype(np.int16)),
            "N12_lap": sb9((Wv + Nv - NWv - NEv).astype(np.int16)),
            "N23_medmod4": ((P - r) & 3).astype(np.uint8),
            "N22_lsb": (((Wv & 1) << 3) | ((Nv & 1) << 2) | ((NWv & 1) << 1) | (NEv & 1)).astype(np.uint8),
            "NONCAUSAL_res_x+1": sb9(shift(r, 0, -1)),
            "K7_Nres": sb9(shift(r, 1, 0)), "K8_Wres": sb9(shift(r, 0, 1)),
        }
        gx = np.abs(Wv - NWv).astype(np.int32); gy = np.abs(Nv - NWv).astype(np.int32)
        ratio = ((gx * 2 >= gy).astype(np.int32) + (gx >= gy) + (gx >= gy * 2))
        # ratio buckets 0..3 by gx/gy (<0.5,0.5-1,1-2,>2) approx; +coherence
        coh = ((Wv - NWv) * (Nv - NWv) > 0).astype(np.int32)
        feats["N13_orient"] = np.where(gx + gy == 0, 8, np.clip(ratio, 0, 3) * 2 + coh).astype(np.uint8)
        # local variance ratio: mean act rows y-2..y-1, cols x-2..x+2 vs act
        ap = np.pad(act, ((0, 0), (2, 2)))  # cols x-2..x+2
        csx = np.zeros((h, w + 5), dtype=np.int32)
        csx[:, 1:] = np.cumsum(ap, axis=1)
        hsum = csx[:, 5:] - csx[:, :-5]  # window-5 row sums, shape (h,w)
        del ap, csx
        loc = np.zeros((h, w), dtype=np.float32)
        loc[1:] += hsum[:-1]; loc[2:] += hsum[:-2]
        loc /= 10.0
        feats["N14_locvar"] = np.digitize(loc / (act + 1.0), [0.25, 0.5, 1.0, 2.0]).astype(np.uint8)
        del hsum, loc
        # window ratio: mean |r| prev 64 vs prev 4096 raster samples (same plane)
        cs = np.concatenate([[0.0], np.cumsum(np.abs(r.ravel().astype(np.float64)))])
        def winmean(k):
            m = np.empty(len(cs) - 1, dtype=np.float64)
            m[:k] = cs[:k] / np.maximum(np.arange(k), 1)
            m[k:] = (cs[k:-1] - cs[:-k-1]) / k
            m[0] = 0.0
            return m
        ratio_w = (winmean(64) + 0.25) / (winmean(4096) + 0.25)
        feats["N15_winratio"] = np.digitize(ratio_w, [0.5, 0.8, 1.25, 2.0]).reshape(h, w).astype(np.uint8)
        del cs, ratio_w
        # sign run + since zero (raster, same plane, strictly before for sincezero)
        sgn = np.sign(r).ravel().astype(np.int8)
        brk = np.ones(len(sgn), bool); brk[1:] = (sgn[1:] != sgn[:-1]) | (sgn[1:] == 0)
        pos = np.arange(len(sgn), dtype=np.int32)
        lbk = np.maximum.accumulate(np.where(brk, pos, 0))
        signrun = np.where(sgn == 0, 0, pos - lbk)
        prev_streak = np.concatenate([[0], signrun[:-1]])  # strictly before current
        feats["N16_signrun"] = bucket_run(prev_streak.reshape(h, w))
        zpos = np.where(sgn == 0, pos, -1)
        lastz = np.maximum.accumulate(zpos)
        # strictly before: shift lastz by 1
        lastz_b = np.concatenate([[-1], lastz[:-1]])
        dzero = pos - lastz_b
        feats["N17_sincezero"] = np.digitize(dzero, [2, 3, 4, 8, 32]).reshape(h, w).astype(np.uint8)
        del sgn, brk, lbk, signrun, zpos, lastz, lastz_b, dzero, pos
        cross = act_by_plane[0] if ch != 0 else act_by_plane[3]
        feats["N21_crossgrad"] = np.digitize(cross, [2, 16, 64]).astype(np.uint8)
        for nm, A in feats.items():
            F[sl, FIDX[nm]] = A[rows].ravel()
    for nm, a, b in [("C_N4xN13","N4_normpos","N13_orient"),
                     ("C_N11xN13","N11_curv","N13_orient"),
                     ("C_N8xN9","N8_res_x-2y-1","N9_res_x-1y-2"),
                     ("C_N14xN13","N14_locvar","N13_orient"),
                     ("C_N20xN21","N20_alphaclass","N21_crossgrad"),
                     ("C_N22xN23","N22_lsb","N23_medmod4"),
                     ("C_N6xN7","N6_res_x-3","N7_res_y-3"),
                     ("C_N4xN14","N4_normpos","N14_locvar"),
                     ("C_N13xN12","N13_orient","N12_lap")]:
        lb = dict((n, l) for n, l, _ in FEATURES)[b]
        F[:, FIDX[nm]] = (F[:, FIDX[a]].astype(np.int32) * lb + F[:, FIDX[b]]).astype(np.uint8)
    rng = np.random.default_rng(20270102)
    for src, dst in [("K1_qgradpair", "SHUF_K1"), ("N13_orient", "SHUF_N13"), ("N22_lsb", "SHUF_N22")]:
        F[:, FIDX[dst]] = F[rng.permutation(N), FIDX[src]]
    levels = [l for _, l, _ in FEATURES]
    nll0, nll0cf, gains = preq(S, C0B, C0, F, levels, 29, plugin=False, adj=PAR // 2)
    nll0_v1 = 0.0; gains_v1 = [(0.0,) * 5] * len(FEATURES)  # dropped, amend.6
    m_nc = F[:, FIDX["K5_copyhit"]] == 0
    nc_cols = [i for i, (_, _, k) in enumerate(FEATURES) if k in ("novel", "partial", "combo")]
    nll_nc, _, g_nc_sub = preq(S[m_nc], C0B[m_nc], C0[m_nc], F[m_nc][:, nc_cols],
                               [levels[i] for i in nc_cols], 29, plugin=False,
                               adj=PAR[m_nc] // 2)
    gains_nc = [(0.0,) * 5] * len(FEATURES)
    for j, i in enumerate(nc_cols): gains_nc[i] = g_nc_sub[j]
    nllw, _, _ = preq(S, PAR, (PAR // 8).astype(np.int32),
                   np.zeros((N, 1), np.uint8), [1], 29, plugin=False, crossfit=False)
    # parity / mod4 probes: ctx = C0 x magclass, parent = C0
    probe_cols = [FIDX["N22_lsb"], FIDX["N23_medmod4"], FIDX["K1_qgradpair"]]
    C0p = (C0 * 15 + MAG).astype(np.int32)
    nll_par, nll_par_cf, g_par = preq(PARITY, C0p, C0, F[:, probe_cols],
                          [levels[c] for c in probe_cols], 2, plugin=False, adj=MAG.astype(np.int32))
    nll_m4, nll_m4_cf, g_m4 = preq(MOD4, C0p, C0, F[:, probe_cols],
                        [levels[c] for c in probe_cols], 4, plugin=False, adj=MAG.astype(np.int32))
    row = {"item": name, "class": klass(name), "w": w, "h": h,
           "merge14_size": M14[name]["size"], "hdr": M14[name]["hdr3"],
           "sampled_px": int(npix), "samples": int(N),
           "nll0_bits": nll0, "nll0_cf_bits": nll0cf, "nll_weak_bits": nllw,
           "nll0_v1_bits": nll0_v1, "nll_nocopy_bits": nll_nc,
           "nocopy_samples": int(m_nc.sum()),
           "gains": {FEATURES[i][0]: {"gain_bits": gains[i][0], "gain_a2_bits": gains[i][1],
                                      "plugin_mi_bits": gains[i][2], "gain_cf_bits": gains[i][3], "gain_ipf_bits": gains[i][4],
                                      "gain_v1_bits": gains_v1[i][0], "gain_v1_cf_bits": gains_v1[i][3],
                                      "gain_nocopy_bits": gains_nc[i][0],
                                      "gain_nocopy_cf_bits": gains_nc[i][3], "gain_nocopy_ipf_bits": gains_nc[i][4]}
                     for i in range(len(FEATURES))},
           "parity": {"nll_bits": nll_par, "nll_cf_bits": nll_par_cf,
                      "gains": {FEATURES[c][0]: g_par[j][0] for j, c in enumerate(probe_cols)},
                      "gains_cf": {FEATURES[c][0]: g_par[j][3] for j, c in enumerate(probe_cols)},
                      "gains_ipf": {FEATURES[c][0]: g_par[j][4] for j, c in enumerate(probe_cols)}},
           "mod4": {"nll_bits": nll_m4, "nll_cf_bits": nll_m4_cf,
                    "gains": {FEATURES[c][0]: g_m4[j][0] for j, c in enumerate(probe_cols)},
                    "gains_cf": {FEATURES[c][0]: g_m4[j][3] for j, c in enumerate(probe_cols)},
                    "gains_ipf": {FEATURES[c][0]: g_m4[j][4] for j, c in enumerate(probe_cols)}}}
    print(name, "N", N, "nll0/sample", round(nll0 / N, 4),
          "top", sorted(((gains[i][0] / N, FEATURES[i][0]) for i in range(len(FEATURES))),
                        reverse=True)[:4], flush=True)
    return row

if __name__ == "__main__":
    items = sys.argv[1].split(",") if len(sys.argv) > 1 else ARCHIVE
    outname = sys.argv[2] if len(sys.argv) > 2 else "results.json"
    rows = [mine_item(n) for n in items]
    json.dump({"features": FEATURES, "rows": rows},
              open(os.path.join(BASE, outname), "w"), indent=1)
    print("wrote", outname, len(rows))
