#!/usr/bin/env python3
"""Proxy residual-entropy decomposition + oracle bounds (leap gate 3).
PROXY, not codec bits: subtract-green planes [A,G,R-G,B-G], predictors
MED/W/N/grad/avg, empirical residual histograms.
- per-channel order-0 residual entropy (MED)
- context oracle: held-out NLL (fit even rows, score odd rows) for
  coarse ctx (ch x act8) vs fine ctx (ch x act8 x prevres5 x gradsign3)
  vs finer (ch x act16 x prevres5 x Wres5) with add-alpha smoothing.
- per-tile64 predictor oracle: tile NLL under global (ch x act8)
  residual model per predictor; oracle = sum over tiles of min
  predictor; baseline = best single predictor whole-image. Also
  per-tile256. Selection bias: 5 options/tile, noted.
- palette oracle proxy: per-tile64 min(literal-MED NLL, palette NLL)
  where palette NLL uses global color freq (add-1) + 0 token overhead
  (optimistic bound, labeled).
Kodak: 4 held-out images, aggregates only in output json (no rows).
"""
import os, sys, json, math
import numpy as np
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))

def load(name):
    if name.startswith("kodim"):
        from PIL import Image
        im = Image.open(os.path.join(HP, "work-kodak/kodak", name + ".png")).convert("RGBA")
        return im.size[0], im.size[1], np.frombuffer(im.tobytes(), np.uint8).reshape(im.size[1], im.size[0], 4).copy()
    if name in META:
        w, h = META[name]
        rgba = open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
        return w, h, np.frombuffer(rgba, np.uint8).reshape(h, w, 4).copy()
    w, h, rgba = flatcorpus.load(name)
    return w, h, np.frombuffer(rgba, np.uint8).reshape(h, w, 4).copy()

def planes(img):
    a = img[:, :, 3].astype(np.int16); g = img[:, :, 1].astype(np.int16)
    r = img[:, :, 0].astype(np.int16) - g; b = img[:, :, 2].astype(np.int16) - g
    return np.stack([a, g, r, b], axis=2)  # h,w,4  ch0=A 1=G 2=R-G 3=B-G

def preds(pl):
    h, w, _ = pl.shape
    W = np.zeros_like(pl); W[:, 1:] = pl[:, :-1]
    N = np.zeros_like(pl); N[1:] = pl[:-1]
    NW = np.zeros_like(pl); NW[1:, 1:] = pl[:-1, :-1]
    grad = W + N - NW
    med = np.median(np.stack([W, N, grad]), axis=0).astype(np.int16)
    avg = ((W.astype(np.int32) + N) // 2).astype(np.int16)
    return {"MED": med, "W": W, "N": N, "grad": grad, "avg": avg}, W, N, NW

def act_bucket(pl):
    # activity from G plane gradients, 16 buckets log-ish
    g = pl[:, :, 1].astype(np.int32)
    W = np.zeros_like(g); W[:, 1:] = g[:, :-1]
    N = np.zeros_like(g); N[1:] = g[:-1]
    NW = np.zeros_like(g); NW[1:, 1:] = g[:-1, :-1]
    act = np.abs(W - NW) + np.abs(N - NW) + np.abs(W - N)
    bk = np.zeros_like(act)
    for i, t in enumerate([1, 2, 4, 7, 11, 16, 24, 36, 54, 80, 120, 180, 270, 400]):
        bk += (act > t)
    return bk  # 0..14

def res_bucket(r):
    a = np.abs(r.astype(np.int32))
    return (a > 0) + (a > 1) + (a > 3) + (a > 8) + (a > 24)  # 0..5 -> clip 4
def sgn_bucket(x):
    return (x > 0).astype(np.int32) + (x > 8) + (x < -8)  # crude 0..2ish

def entropy_bits(res):
    # res h,w,4 int; per channel order-0 entropy bytes
    out = []
    for ch in range(4):
        v, c = np.unique(res[:, :, ch], return_counts=True)
        p = c / c.sum()
        out.append(float(-(c * np.log2(p)).sum() / 8))
    return out

def heldout_nll(res, ctx, nctx, alpha=0.02):
    """fit hist per ctx on even rows, score odd rows. res h,w,4; ctx h,w (shared) or h,w,4.
    Returns bytes scored (odd rows only) per channel list + total."""
    h, w, _ = res.shape
    tot = [0.0] * 4
    R = 1024  # residual offset range clip
    for ch in range(4):
        r = np.clip(res[:, :, ch].astype(np.int32) + 512, 0, R - 1)
        c = ctx[:, :, ch] if ctx.ndim == 3 else ctx
        fit_r, fit_c = r[0::2].ravel(), c[0::2].ravel()
        tst_r, tst_c = r[1::2].ravel(), c[1::2].ravel()
        cnt = np.zeros((nctx, R), np.float64)
        np.add.at(cnt, (fit_c, fit_r), 1)
        cnt += alpha
        p = cnt / cnt.sum(axis=1, keepdims=True)
        tot[ch] = float(-np.log2(p[tst_c, tst_r]).sum() / 8)
    return tot

def analyze(name):
    w, h, img = load(name)
    pl = planes(img)
    P, W, N, NW = preds(pl)
    act16 = act_bucket(pl); act8 = act16 // 2
    res_med = (pl - P["MED"]).astype(np.int16)
    # context features (from MED residuals / gradients)
    prevres = np.zeros((h, w, 4), np.int32); prevres[:, 1:] = res_med[:, :-1]
    wres = np.zeros((h, w, 4), np.int32); wres[1:] = res_med[:-1]
    prb = np.minimum(res_bucket(prevres), 4)
    wrb = np.minimum(res_bucket(wres), 4)
    gsign = np.zeros((h, w, 4), np.int32)
    gsign[:, :, :] = ((W - N) > 4) + 2 * ((N - W) > 4)
    ctx_coarse = act8  # per ch handled in loop (same ctx all ch)
    ctx_fine = act8[:, :, None] * 15 + prb * 3 + gsign          # 8*15=120
    ctx_finer = act16[:, :, None] * 25 + prb * 5 + wrb          # 15*25=375
    nll_c = heldout_nll(res_med, ctx_coarse, 8)
    nll_f = heldout_nll(res_med, ctx_fine, 120)
    nll_ff = heldout_nll(res_med, ctx_finer, 375)
    # per-tile predictor oracle, global ch x act8 model per predictor
    tile_oracle = {}
    for T in (64, 256):
        tw, th = (w + T - 1) // T, (h + T - 1) // T
        tile_id = (np.arange(h)[:, None] // T) * tw + (np.arange(w)[None, :] // T)
        per_pred_tile = {}
        for pname, pr in P.items():
            res = (pl - pr).astype(np.int32)
            nll_map = np.zeros((h, w))
            for ch in range(4):
                r = np.clip(res[:, :, ch] + 512, 0, 1023)
                cnt = np.zeros((8, 1024)); np.add.at(cnt, (act8.ravel(), r.ravel()), 1)
                cnt += 0.5; p = cnt / cnt.sum(axis=1, keepdims=True)
                nll_map += -np.log2(p[act8, r]) / 8
            per_pred_tile[pname] = np.bincount(tile_id.ravel(), weights=nll_map.ravel(), minlength=tw * th)
        stack = np.stack(list(per_pred_tile.values()))
        oracle = float(stack.min(axis=0).sum())
        best_single = float(stack.sum(axis=1).min())
        med = float(per_pred_tile["MED"].sum())
        tile_oracle[str(T)] = {"oracle_B": oracle, "best_single_B": best_single,
                               "med_B": med, "gain_vs_best_single_pct": 100 * (1 - oracle / best_single),
                               "ntiles": int(tw * th)}
    # palette proxy per tile64: global color freq NLL vs MED tile NLL (from above recompute MED map)
    cols = img.reshape(-1, 4)
    keys = (cols[:, 0].astype(np.int64) << 24) | (cols[:, 1].astype(np.int64) << 16) | (cols[:, 2].astype(np.int64) << 8) | cols[:, 3]
    uk, inv, uc = np.unique(keys, return_inverse=True, return_counts=True)
    n = w * h
    pal_nll = -np.log2((uc[inv] + 1) / (n + len(uk))) / 8 if n <= 3000000 else None
    pal = None
    if pal_nll is not None:
        T = 64; tw, th = (w + T - 1) // T, (h + T - 1) // T
        tile_id = ((np.arange(h)[:, None] // T) * tw + (np.arange(w)[None, :] // T)).ravel()
        pal_tile = np.bincount(tile_id, weights=pal_nll, minlength=tw * th)
        pal = {"palette_global_B": float(pal_nll.sum()), "uniq": int(len(uk))}
    return {"item": name, "w": w, "h": h, "n": n,
            "med_resid_entropy_B_per_ch_AG_RG_BG": entropy_bits(res_med),
            "heldout_nll_oddrows_B": {"coarse_ch_act8": nll_c, "fine_act8_prevres_gsign": nll_f,
                                      "finer_act16_prevres_wres": nll_ff},
            "tile_predictor_oracle": tile_oracle, "palette": pal}

if __name__ == "__main__":
    items = sys.argv[1].split(",")
    out = []
    for it in items:
        r = analyze(it); out.append(r)
        print(it, "done", flush=True)
    json.dump(out, open(os.path.join(BASE, os.environ.get("PROXY_OUT","proxy_raw.json")), "w"), indent=1)
    print("wrote proxy_raw.json")
