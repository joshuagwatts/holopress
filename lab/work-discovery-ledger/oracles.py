#!/usr/bin/env python3
"""Discovery lane A oracle suite v2 (memory-lean, same formulas as v1):
12 incremental oracles, matched baselines, side-info charged, UB =
baseline_proxy - oracle_proxy as % of merge14. Entropy accounting,
NOT codec sizes. See PRECOMMIT.md + amendments.
Creator: Joshua Garrett Watts / Holowatts."""
import os, sys, json, math, gc
import numpy as np
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
ARCH = [json.loads(l) for l in open(os.path.join(HP, "work-merge14/archive.jsonl"))]
SIZE = {r["item"]: r["size"] for r in ARCH}
CLASSES = {}
for r in ARCH:
    n = r["item"]
    if n.startswith("cathedral"): c = "cathedral"
    elif n.startswith("flat") or n == "screenshot-1": c = "flat"
    elif n in ("photo-ish", "footage-1-crop512", "footage-3-crop512"): c = "photo"
    elif n.startswith("alpha-") and n not in ("alpha-gradient", "alpha-logo"): c = "alpha"
    else: c = "trivial"
    CLASSES[n] = c

def load(name):
    if name in META:
        w, h = META[name]
        rgba = open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
        return w, h, np.frombuffer(rgba, np.uint8).reshape(h, w, 4).copy()
    w, h, rgba = flatcorpus.load(name)
    return w, h, np.frombuffer(rgba, np.uint8).reshape(h, w, 4).copy()

def ent_bits(c):
    c = c[c > 0].astype(np.float64)
    if c.size == 0: return 0.0, 0
    return float(-(c * np.log2(c / c.sum())).sum()), len(c)

def hist_cost(vals, lo=-1024, hi=1024):
    v = np.asarray(vals).ravel()
    if v.size == 0: return 0.0
    c = np.bincount((v.astype(np.int64) - lo).clip(0, hi - lo - 1), minlength=hi - lo)
    bits, k = ent_bits(c)
    return bits + ((k - 1) / 2 * math.log2(max(v.size, 2)) if k > 1 else 0.0)

def planes(img, kind):
    r, g, b, a = [img[:, :, i].astype(np.int16) for i in range(4)]
    if kind == "grb": return np.stack([g, r - g, b - g, a], -1)
    if kind == "rgba": return np.stack([r, g, b, a], -1)
    if kind == "gdiff2": return np.stack([g, r - g, g - b, a], -1)
    co = r - b; t = b + (co >> 1); cg = g - t; y = t + (cg >> 1)
    return np.stack([y, co, cg, a], -1)

def neigh2d(a):
    p = np.pad(a, ((1, 1), (1, 1)), mode="edge")
    return p[1:-1, :-2], p[:-2, 1:-1], p[:-2, :-2], p[:-2, 2:]

def med2d(a):
    W, N, NW, NE = neigh2d(a)
    return np.clip(W + N - NW, np.minimum(W, N), np.maximum(W, N))

def preds2d(a):
    W, N, NW, NE = neigh2d(a)
    return [W, N, NW, NE,
            np.clip(W + N - NW, np.minimum(W, N), np.maximum(W, N)),
            ((W.astype(np.int32) + N) // 2).astype(np.int16),
            np.clip(W + N - NW, -512, 511).astype(np.int16)]

def resid_cost_pl(pl, mask=None, chans=range(4)):
    tot = 0.0
    for ch in chans:
        r = pl[:, :, ch].astype(np.int32) - med2d(pl[:, :, ch]).astype(np.int32)
        tot += hist_cost(r if mask is None else r[mask])
    return tot

def bucket_cost(z):
    z = np.asarray(z).ravel().astype(np.int64)
    if z.size == 0: return 0.0
    b = np.zeros(z.shape, np.int64); zz = z.copy()
    while zz.max() > 0:
        b += (zz > 0); zz >>= 1
    bits, k = ent_bits(np.bincount(b, minlength=12))
    return bits + np.maximum(b - 1, 0).sum() + \
        ((k - 1) / 2 * math.log2(max(z.size, 2)) if k > 1 else 0)

def tile_sums(cost2d, ty_n, tx_n, ts=64):
    h, w = cost2d.shape
    pad = np.zeros((ty_n * ts, tx_n * ts), np.float64)
    pad[:h, :w] = cost2d
    return pad.reshape(ty_n, ts, tx_n, ts).sum(axis=(1, 3))

def analyze(name):
    w, h, img = load(name); n = w * h
    pl = planes(img, "grb")
    # MED residual per channel, int16
    res = np.empty_like(pl)
    for ch in range(4):
        res[:, :, ch] = (pl[:, :, ch].astype(np.int32) -
                         med2d(pl[:, :, ch]).astype(np.int32)).astype(np.int16)
    out = {"item": name, "class": CLASSES[name], "w": w, "h": h, "merge14": SIZE[name]}
    out["base_grb_med"] = sum(hist_cost(res[:, :, ch]) for ch in range(4)) / 8
    ty_n, tx_n = (h + 63) // 64, (w + 63) // 64
    # O1 global pred + O2 tile64 pred (tile sums accumulated)
    LO, HI = -1024, 1024
    tsums = np.zeros((7, ty_n, tx_n)); mdl_used = {}
    litcost = np.zeros((h, w), np.float32)
    tot_o1 = 16.0
    for ch in range(4):
        a = pl[:, :, ch]
        best = None
        for pi, p in enumerate(preds2d(a)):
            r = a.astype(np.int32) - p.astype(np.int32)
            cst = hist_cost(r)
            best = cst if best is None else min(best, cst)
            c = np.bincount((r.ravel().astype(np.int64) - LO).clip(0, HI - LO - 1),
                            minlength=HI - LO).astype(np.float64)
            prob = (c + 0.5) / (c.sum() + 0.5 * len(c))
            cmap = (-np.log2(prob))[(r.astype(np.int64) - LO).clip(0, HI - LO - 1)]
            tsums[pi] += tile_sums(cmap, ty_n, tx_n)
            if pi == 4: litcost += cmap.astype(np.float32)
            k = int((c > 0).sum())
            mdl_used[(ch, pi)] = (k - 1) / 2 * math.log2(max(n, 2)) if k > 1 else 0
            del r, cmap
        tot_o1 += best
    out["O1_pred_global"] = tot_o1 / 8
    chosen = np.argmin(tsums, axis=0)
    tot = float(np.min(tsums, axis=0).sum())
    used = {(ch, int(pi)) for pi in np.unique(chosen) for ch in range(4)}
    tot += sum(mdl_used[u] for u in used) + ty_n * tx_n * 3
    out["O2_pred_tile64"] = tot / 8
    del tsums; gc.collect()
    # O3 held-out context
    even = (np.arange(h) % 2 == 0)
    def heldout_ctx(make_ctx):
        tot = 0.0
        for ch in range(4):
            ctx = make_ctx(ch).astype(np.int64)
            r = np.clip(res[:, :, ch], -255, 255).astype(np.int64) + 255
            nctx = int(ctx.max()) + 1
            c = np.bincount((ctx[even] * 511 + r[even]).ravel(),
                            minlength=nctx * 511).reshape(nctx, 511).astype(np.float64)
            prob = (c + 0.1) / (c.sum(1, keepdims=True) + 0.1 * 511)
            nll = -np.log2(prob[ctx[~even], r[~even]]).sum()
            tot += nll * (h / max((~even).sum(), 1)) if h > 1 else nll * 2
            del ctx, r, c, prob
        return tot
    def actb_of(ch):
        W, N, NW, NE = neigh2d(pl[:, :, ch])
        act = np.abs(W.astype(np.int32) - N) + np.abs(N.astype(np.int32) - NW)
        return np.clip(np.floor(np.log2(act + 1)), 0, 7).astype(np.int16)
    def resbk(r):
        return np.where(r == 0, 0, np.where(r > 0, np.where(r <= 2, 1, 2),
                                            np.where(r >= -2, 3, 4))).astype(np.int16)
    def ctx_fine(ch):
        rW = np.pad(res[:, :, ch], ((0, 0), (1, 0)), mode="edge")[:, :-1]
        rN = np.pad(res[:, :, ch], ((1, 0), (0, 0)), mode="edge")[:-1]
        return (actb_of(ch) * 5 + resbk(rW)) * 5 + resbk(rN)
    out["O3_context_coarse_ref"] = heldout_ctx(actb_of) / 8
    out["O3_context_fine"] = heldout_ctx(ctx_fine) / 8
    gc.collect()
    # O4 transform
    best = None
    for kind in ("grb", "rgba", "gdiff2", "ycocg"):
        p2 = planes(img, kind)
        c = resid_cost_pl(p2) + 8
        best = c if best is None else min(best, c)
        del p2
    out["O4_transform"] = best / 8
    # colors
    col = img.reshape(-1, 4).view(np.uint32).ravel()
    uniq, inv, counts = np.unique(col, return_inverse=True, return_counts=True)
    inv = inv.astype(np.int32)
    out["uniq_colors"] = int(len(uniq))
    bits, k = ent_bits(counts)
    out["O9_joint_colorid"] = (bits + len(uniq) * 32 + 8) / 8
    # O9 joint pair held-out
    def heldout_hist(spec, joint):
        tot = 0.0
        if joint:
            (a, alo, aw), (b, blo, bw) = spec[0], spec[1]
            ka = (np.clip(a, alo, alo + aw - 1) - alo).astype(np.int64)
            kb = (np.clip(b, blo, blo + bw - 1) - blo).astype(np.int64)
            key = ka * bw + kb; del ka, kb
            c = np.bincount(key[even].ravel(), minlength=aw * bw).astype(np.float64)
            prob = (c + 0.1) / (c.sum() + 0.1 * aw * bw)
            tot += -np.log2(prob[key[~even]]).sum(); del key, c, prob
            spec = spec[2:]
        for a, alo, aw in spec:
            ka = (np.clip(a, alo, alo + aw - 1) - alo).astype(np.int64)
            c = np.bincount(ka[even].ravel(), minlength=aw).astype(np.float64)
            prob = (c + 0.1) / (c.sum() + 0.1 * aw)
            tot += -np.log2(prob[ka[~even]]).sum(); del ka, c, prob
        return tot * (h / max((~even).sum(), 1)) if h > 1 else tot * 2
    spec = [(res[:, :, i], -255, 511) for i in range(4)]
    out["O9_indep_heldout"] = heldout_hist(spec, False) / 8
    out["O9_joint_pair"] = heldout_hist(spec, True) / 8
    gc.collect()
    # O6 copy4 / copy8
    cimg = col.reshape(h, w)
    def copy_scheme(cands):
        tok = np.zeros((h, w), np.int16)
        for code, (dy, dx) in reversed(list(enumerate(cands, 1))):
            cand = np.pad(cimg, ((2, 2), (2, 2)), mode="edge")[2+dy:2+dy+h, 2+dx:2+dx+w]
            m = cimg == cand
            if dy < 0: m[:-dy, :] = False
            if dx < 0: m[:, :-dx] = False
            if dx > 0: m[:, w-dx:] = False
            tok[m] = code; del cand, m
        lit = tok == 0
        tc = np.bincount(tok.ravel(), minlength=len(cands) + 1)
        tb, tk = ent_bits(tc)
        tot = tb + (tk - 1) / 2 * math.log2(max(n, 2)) + 8
        for ch in range(4):
            tot += hist_cost(res[:, :, ch][lit])
        return tot / 8, tok, tc
    out["O6_copy_token"], tok, tc = copy_scheme([(0,-1),(-1,0),(-1,-1),(-1,1)])
    out["copy_frac"] = float((tok != 0).mean())
    out["O6_copy8"], tok8, _ = copy_scheme(
        [(0,-1),(-1,0),(-1,-1),(-1,1),(0,-2),(-2,0),(-1,-2),(-1,2)])
    out["copy8_frac"] = float((tok8 != 0).mean()); del tok8; gc.collect()
    # O7 tile mode
    tprob = (tc + 0.5) / (tc.sum() + 2.5)
    copycost = (-np.log2(tprob))[tok].astype(np.float32) + \
        np.where(tok == 0, litcost, np.float32(0))
    lit_t = tile_sums(litcost, ty_n, tx_n)
    copy_t = tile_sums(copycost, ty_n, tx_n); del copycost
    tot = float(np.minimum(lit_t, copy_t).sum())
    # constant tiles
    for ty in range(ty_n):
        for tx in range(tx_n):
            blk = cimg[ty*64:(ty+1)*64, tx*64:(tx+1)*64]
            if (blk == blk.flat[0]).all():
                tot += min(0.0, 32.0 - min(lit_t[ty, tx], copy_t[ty, tx]))
    tot += ty_n * tx_n * 2 + sum(mdl_used[(ch, 4)] for ch in range(4)) + 8
    tk = int((tc > 0).sum())
    tot += (tk - 1) / 2 * math.log2(max(n, 2))
    out["O7_tile_mode"] = tot / 8
    del lit_t, copy_t, litcost; gc.collect()
    # O5 palette 4096 / 16384
    order = np.argsort(-counts)
    for K, key in ((min(4096, len(uniq)), "O5_palette4096"),
                   (min(16384, len(uniq)), "O5_palette16384")):
        rank = np.full(len(uniq), -1, np.int32); rank[order[:K]] = np.arange(K)
        idx = rank[inv].reshape(h, w); covered = idx >= 0; esc = ~covered
        if key == "O5_palette4096":
            out["pal4096_cover"] = float(covered.mean())
        eb, _ = ent_bits(np.bincount(esc.ravel().astype(int), minlength=2))
        tot = eb + K * 32 + 8
        if covered.any():
            ic = np.where(covered, idx, 0)
            Wi = np.pad(ic, ((0, 0), (1, 0)), mode="edge")[:, :-1]
            ib, _ = ent_bits(np.bincount(idx[covered], minlength=K))
            tot += min(hist_cost((ic - Wi)[covered], lo=-32768, hi=32768), ib + 128)
            del ic, Wi
        if esc.any():
            for ch in range(4):
                tot += hist_cost(res[:, :, ch][esc])
        out[key] = tot / 8
        del rank, idx, covered, esc; gc.collect()
    # O8 alpha
    alpha = img[:, :, 3]
    acost = hist_cost(res[:, :, 3])
    atok = np.zeros((h, w), np.int16)
    Wa = np.pad(alpha, ((0, 0), (1, 0)), mode="edge")[:, :-1]
    Na = np.pad(alpha, ((1, 0), (0, 0)), mode="edge")[:-1]
    atok[alpha == Na] = 2; atok[alpha == Wa] = 1
    atok[:, 0] = np.where(atok[:, 0] == 1, 0, atok[:, 0])
    atok[0, :] = np.where(atok[0, :] == 2, 0, atok[0, :])
    ab, _ = ent_bits(np.bincount(atok.ravel(), minlength=3))
    acost = min(acost, ab + hist_cost(res[:, :, 3][atok == 0]))
    if len(np.unique(alpha)) == 1: acost = min(acost, 8.0)
    del atok, Wa, Na
    tot = acost + 16
    for grp in (alpha == 0, alpha > 0):
        if grp.any():
            for ch in range(3):
                tot += hist_cost(res[:, :, ch][grp])
    out["O8_alpha_special"] = tot / 8
    out["O8_unsplit"] = (acost + 16 + sum(hist_cost(res[:, :, ch]) for ch in range(3))) / 8
    # O10 OLS global (blockwise normal equations) + tile128
    def ols_cost(a, sl=None):
        # a: 2d plane; returns hist cost of OLS residual on a (fit on a subsample)
        hh, ww = a.shape
        W, N, NW, NE = neigh2d(a)
        X = np.stack([W, N, NW, NE, np.ones_like(a)], -1).astype(np.float64)
        y = a.astype(np.float64)
        stride = max(1, (hh * ww) // 400000)
        coef, *_ = np.linalg.lstsq(X.reshape(-1, 5)[::stride], y.ravel()[::stride],
                                   rcond=None)
        r = (y - np.rint(X @ coef)).astype(np.int64)
        del X, y
        return hist_cost(r)
    tot = 4 * 5 * 16 + 8
    for ch in range(4):
        tot += ols_cost(pl[:, :, ch])
    out["O10_ols_global"] = tot / 8
    tot = 8.0
    for ty in range((h + 127) // 128):
        for tx in range((w + 127) // 128):
            tot += 4 * 5 * 16
            for ch in range(4):
                tot += ols_cost(pl[ty*128:(ty+1)*128, tx*128:(tx+1)*128, ch])
    out["O10_ols_tile128"] = tot / 8
    gc.collect()
    # O11 scan
    best = None
    for variant in (img, np.transpose(img, (1, 0, 2)), img[::-1], img[:, ::-1]):
        p2 = planes(np.ascontiguousarray(variant), "grb")
        c = resid_cost_pl(p2) + 8
        best = c if best is None else min(best, c)
        del p2
    out["O11_scan"] = best / 8
    # O12 RLE + match-run
    starts = np.ones(n, bool); starts[1:] = col[1:] != col[:-1]
    runlen = np.diff(np.append(np.flatnonzero(starts), n))
    out["runs"] = int(len(runlen))
    tot = bucket_cost(runlen - 1) + 8
    headmask = starts.reshape(h, w)
    for ch in range(4):
        tot += hist_cost(res[:, :, ch][headmask])
    out["O12_rle"] = tot / 8
    Nc = np.pad(cimg, ((1, 0), (0, 0)), mode="edge")[:-1]
    eq = (cimg == Nc); eq[0, :] = False; del Nc
    xs = np.arange(w, dtype=np.int32)[None, :].repeat(h, 0)
    last_false = np.maximum.accumulate(np.where(eq, -1, xs), axis=1)
    run_end = np.where(eq, xs - last_false, 0).astype(np.int32)
    del xs, last_false
    # maximal run ends with len>=4 -> difference array marking
    is_end = (run_end >= 4)
    is_end[:, :-1] &= ~eq[:, 1:]
    diff = np.zeros((h, w + 1), np.int32)
    ey, ex = np.nonzero(is_end)
    starts_x = ex - run_end[ey, ex] + 1
    np.add.at(diff, (ey, starts_x), 1)
    np.add.at(diff, (ey, ex + 1), -1)
    covered12 = np.cumsum(diff, axis=1)[:, :w] > 0
    out["matchrun_cover"] = float(covered12.mean())
    tot = len(ey) * 12 + 8
    for ch in range(4):
        tot += hist_cost(res[:, :, ch][~covered12])
    out["O12_matchrun"] = tot / 8
    return out

if __name__ == "__main__":
    names = sys.argv[1].split(",") if len(sys.argv) > 1 else [r["item"] for r in ARCH]
    mode = "a" if os.environ.get("APPEND") else "w"
    with open(os.path.join(BASE, "oracles.jsonl"), mode) as f:
        for name in names:
            r = analyze(name)
            f.write(json.dumps(r) + "\n"); f.flush()
            print(name, r["class"], "m14", r["merge14"],
                  {k: round(v) for k, v in r.items() if k.startswith("O")}, flush=True)
            gc.collect()
