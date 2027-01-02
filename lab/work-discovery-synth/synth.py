#!/usr/bin/env python3
"""HoloPress discovery lane C: constrained program synthesis, integer causal.

Creator: Joshua Garrett Watts / Holowatts.

Question: can a SMALL integer causal program (bounded ops, deterministic,
causal taps only) beat the current predictor family by >=1% net of side
info on a corpus class? Kill otherwise.

Pre-committed gate (written before any run):
  KEEP a synthesized predictor program for a class iff, on the FULL class
  (all items, interior samples, pooled residual entropy under a fixed
  act8 x channel context, side-info bits charged per image), it is
  >=1.00% below the BEST baseline predictor, AND it is >0% below that
  baseline on the held-out items of the class (items never used in
  search). Otherwise KILL (no integration candidate).
  Context programs: same 1% bar vs the equal-budget current-style context
  (act8 x prevres4 = 32/channel), scored by split-half cross-entropy
  (row parity, add-0.1 smoothing) on MED residuals, budget <=32 and
  <=64 contexts/channel. The 256-context current-style reference
  (act8 x prevres4 x maxerr8, clustered in the real codec) is reported
  but is over budget and not the gate.

Grammar (predictor lane): per channel c, pred = clamp(MED + f_c(leaves),0,255)
(one small program per channel, like Mode P's per-channel weights).
  Leaves (all causal, decoder-known; residuals are w.r.t. MED, fixed):
    eW,eN,eNE,eNW   neighbor minus MED
    gW=W-NW, gN=N-NW, gNE=NE-N
    dWW=W-WW, dNN=N-NN          (second differences / extrapolation steps)
    prevres  previous channel same pixel, actual-MED (0 for ch0)
    westres, northres           same-channel MED residuals at W / N
    zero
  Ops: add sub min max avg((a+b)>>1) | shr1 shr2 neg | med3 sel(a>=0?b:c)
  Bounds: <=17 nodes, depth <=5. Integer only (int16, no overflow possible:
  |leaf|<=255, worst |sum| over 17 nodes << 32767).
  Borders (x<2 or y<2 or x=w-1) fall back to MED for every predictor;
  scoring is interior-only, identical sample set for all predictors.

Baselines ("current predictors", predictor level -- NOT the full merge15
bitmix tournament): W, N, avg, gradient W+N-NW, Paeth, GAP (CALIC),
MED (JPEG-LS, base of photo/fitpred modes), LS-lite (per item/channel
ridge least-squares correction on the same 12 leaves + intercept, Q8
weights charged 13*4*16=832 bit/image; a deliberately lean stand-in for
Mode P's fitted predictor, which additionally uses regimes/wide taps).

Search: genetic programming, deterministic seed, per class on train
items only (subsampled pixels), fitness = pooled H(residual|act8,ch)
+ 0.0002 bit/sample/node parsimony. Validation: full interior of every
item in class, histogram-pooled. Entropy is a proxy for coded size
(fixed context model for all); a KEEP means "worth an integration
trial", not a claimed codec-byte win.

Roundtrip: best program per class is run through a sequential
encoder/decoder (borders MED) on one item; SHA-256 of decoded RGBA
must equal the original. This also proves causality of the leaves.

No install/site/push. Reads corpus only.
"""
import os, sys, json, math, hashlib, random, time
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
HP = os.path.dirname(BASE)
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))

def load(name):
    if name in META:
        w, h = META[name]
        rgba = open(os.path.join(HP, "work-cjxl2/corpus", name + ".rgba"), "rb").read()
        assert len(rgba) == w * h * 4, name
        return w, h, rgba
    return flatcorpus.load(name)

CLASSES = {
    "photo":     (["photo-ish", "footage-1-crop512"], ["footage-3-crop512"]),
    "cathedral": (["cathedral-deco-mandala", "cathedral-nave-coffer",
                   "cathedral-nave-crypt", "cathedral-nave-curved"],
                  ["cathedral-nave-helix", "cathedral-nave-mirror"]),
    "flat":      (["flat-art-1", "flat-logo-3", "flat-ui-12"],
                  ["screenshot-1", "flat-shapes"]),
    "alpha":     (["alpha-photo", "alpha-cathedral"],
                  ["alpha-logo", "alpha-gradient"]),
    "control":   (["gradient", "noise"], []),
}
LEAF_NAMES = ["eW", "eN", "eNE", "eNW", "gW", "gN", "gNE", "dWW", "dNN",
              "prevres", "westres", "northres", "zero"]
ACT_TH = [1, 3, 7, 15, 31, 63, 127]

# ---------- dataset ----------
def med_field(img):
    """MED prediction for x in [1,w-2], y in [1,h-1]; returns int16 array
    shaped (h-1, w-2, 4) aligned to y=1.., x=1..w-2."""
    W = img[1:, :-2].astype(np.int16); N = img[:-1, 1:-1].astype(np.int16)
    NW = img[:-1, :-2].astype(np.int16)
    grad = W + N - NW
    lo = np.minimum(W, N); hi = np.maximum(W, N)
    return np.minimum(np.maximum(grad, lo), hi)

def iter_chunks(name, chunk_rows=192):
    """Yield interior sample dicts. Interior: x in [2,w-2], y in [2,h-1].
    Arrays are (n,) sample-major over (y,x,c) with c fastest? No: we build
    (ny,nx,4) then reshape(-1) so channel cycles fastest; ch/row arrays
    match. Leaves shape (n,13) int16."""
    w, h, rgba = load(name)
    img = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)
    medf = med_field(img)                      # y=1.., x=1..w-2
    medresf = img[1:, 1:-1].astype(np.int16) - medf   # same alignment
    for y0 in range(2, h, chunk_rows):
        y1 = min(h, y0 + chunk_rows)
        sl = slice(y0, y1)
        act_img = img[sl, 2:-1].astype(np.int16)          # actual
        W = img[sl, 1:-2].astype(np.int16); N = img[y0-1:y1-1, 2:-1].astype(np.int16)
        NW = img[y0-1:y1-1, 1:-2].astype(np.int16); NE = img[y0-1:y1-1, 3:].astype(np.int16)
        WW = img[sl, 0:-3].astype(np.int16); NN = img[y0-2:y1-2, 2:-1].astype(np.int16)
        NNE = img[y0-2:y1-2, 3:].astype(np.int16)
        MED = medf[y0-1:y1-1, 1:]                          # x=2.. alignment
        prevres = np.zeros_like(act_img)
        prevres[:, :, 1:] = medresf[y0-1:y1-1, 1:, :-1]
        westres = medresf[y0-1:y1-1, 0:-1]
        northres = medresf[y0-2:y1-2, 1:]
        leaves = np.stack([W-MED, N-MED, NE-MED, NW-MED, W-NW, N-NW, NE-N,
                           W-WW, N-NN, prevres, westres, northres,
                           np.zeros_like(MED)], axis=-1)   # ny,nx,4,13
        ny, nx = act_img.shape[:2]
        act = (np.abs(W-NW) + np.abs(N-NW) + np.abs(NE-N)).astype(np.int16)
        actb = np.digitize(act, ACT_TH).astype(np.int16)   # 0..7
        ch = np.broadcast_to(np.arange(4, dtype=np.int16), (ny, nx, 4))
        row = np.broadcast_to(np.arange(y0, y1, dtype=np.int32)[:, None, None], (ny, nx, 4))
        lf = leaves.reshape(-1, 13)
        yield {
            "leaves": lf,
            "leaves_t": [np.ascontiguousarray(lf[:, i]) for i in range(13)],
            "ctx511": ((ch * 8 + actb).reshape(-1).astype(np.int32) * 511 + 255), "med": MED.reshape(-1),
            "actual": act_img.reshape(-1), "W": W.reshape(-1), "N": N.reshape(-1),
            "NW": NW.reshape(-1), "NE": NE.reshape(-1), "WW": WW.reshape(-1),
            "NN": NN.reshape(-1), "NNE": NNE.reshape(-1),
            "ctx": (ch * 8 + actb).reshape(-1), "ch": ch.reshape(-1),
            "actb": actb.reshape(-1), "row": row.reshape(-1),
            "gW": (W-NW).reshape(-1), "gN": (N-NW).reshape(-1), "gNE": (NE-N).reshape(-1),
        }

def sample_item(name, cap_px=15000):
    """Subsampled interior samples for search/fit (deterministic stride,
    applied per chunk so big items are never fully materialized)."""
    w, h, _ = load(name)
    npx = max(1, (w - 3) * (h - 2))
    stride = max(1, int(math.ceil(npx / cap_px)))
    parts = []
    for p in iter_chunks(name):
        if stride > 1:
            m = len(p["actual"]) // 4
            idx = (np.arange(0, m, stride)[:, None] * 4 + np.arange(4)[None, :]).reshape(-1)
            p = {k: v[idx] for k, v in p.items() if k != "leaves_t"}
        parts.append(p)
    d = {k: np.concatenate([p[k] for p in parts]) for k in parts[0] if k != "leaves_t"}
    d["leaves_t"] = [np.ascontiguousarray(d["leaves"][:, i]) for i in range(13)]
    d["ctx511"] = (d["ctx"].astype(np.int32) * 511 + 255)
    return d

def pool(ds_list):
    d = {k: np.concatenate([x[k] for x in ds_list])
         for k in ds_list[0] if k != "leaves_t"}
    d["leaves_t"] = [np.concatenate([x["leaves_t"][i] for x in ds_list]) for i in range(13)]
    return d

# ---------- entropy ----------
def hist_add(hist, ctx, resid):
    idx = ctx.astype(np.int64) * 511 + (resid.astype(np.int64) + 255)
    hist += np.bincount(idx, minlength=hist.size).reshape(hist.shape)

def hist_entropy(hist):
    """Pooled H in bits/sample from (nctx,511) counts."""
    n = hist.sum()
    if n == 0: return 0.0, 0
    p = hist[hist > 0] / n
    # H = -sum p log p over joint, minus ctx marginal term:
    # H(r|ctx) = H(r,ctx) - H(ctx)
    pc = hist.sum(axis=1); pc = pc[pc > 0] / n
    return float(-(p * np.log2(p)).sum() + (pc * np.log2(pc)).sum()), int(n)

def entropy_of(ctx, resid, nctx=32):
    hist = np.zeros((nctx, 511), np.int64)
    hist_add(hist, ctx, resid)
    return hist_entropy(hist)[0]

def entropy_fast(d, resid):
    hist = np.bincount(d["ctx511"] + resid.astype(np.int32),
                        minlength=32 * 511).reshape(32, 511)
    return hist_entropy(hist)[0]

# ---------- baselines ----------
def baseline_preds(d):
    W, N, NW, NE, WW, NN, NNE = d["W"], d["N"], d["NW"], d["NE"], d["WW"], d["NN"], d["NNE"]
    out = {}
    out["W"] = W; out["N"] = N
    out["avg"] = ((W.astype(np.int32) + N) >> 1).astype(np.int16)
    out["grad"] = np.clip(W + N - NW, 0, 255)
    p = W + N - NW
    pa, pb, pc = np.abs(p - W), np.abs(p - N), np.abs(p - NW)
    out["paeth"] = np.where((pa <= pb) & (pa <= pc), W, np.where(pb <= pc, N, NW))
    dh = np.abs(W - WW) + np.abs(N - NW) + np.abs(NE - N)
    dv = np.abs(W - NW) + np.abs(N - NN) + np.abs(NE - NNE)
    base = ((W + N) >> 1) + ((NE - NW) >> 2)   # CALIC GAP base
    gap = np.where(dh - dv > 80, W,
          np.where(dh - dv < -80, N,
          np.where(dh - dv > 32, (base + W) >> 1,
          np.where(dh - dv < -32, (base + N) >> 1,
          np.where(dh - dv > 8, (3 * base + W) >> 2,
          np.where(dh - dv < -8, (3 * base + N) >> 2, base))))))
    out["gap"] = np.clip(gap, 0, 255).astype(np.int16)
    out["med"] = d["med"]
    return out

def ls_fit(d, ridge=10.0):
    """Per-channel ridge correction on leaves[:12]+intercept. Returns
    Q8 int weights (4,13)."""
    X = np.concatenate([d["leaves"][:, :12].astype(np.float64),
                        np.ones((len(d["actual"]), 1))], axis=1)
    y = (d["actual"] - d["med"]).astype(np.float64)
    Wq = np.zeros((4, 13), np.int64)
    for c in range(4):
        m = d["ch"] == c
        Xc, yc = X[m], y[m]
        A = Xc.T @ Xc + ridge * np.eye(13) * max(1, len(yc) // 1000)
        A[12, 12] -= ridge * max(1, len(yc) // 1000)  # don't ridge intercept
        try:
            w = np.linalg.solve(A, Xc.T @ yc)
        except np.linalg.LinAlgError:
            w = np.zeros(13)
        Wq[c] = np.round(w * 256).astype(np.int64)
    return Wq

def ls_pred(d, Wq):
    X = np.concatenate([d["leaves"][:, :12].astype(np.int64),
                        np.ones((len(d["actual"]), 1), np.int64)], axis=1)
    corr = np.empty(len(d["actual"]), np.int64)
    for c in range(4):
        m = d["ch"] == c
        corr[m] = (X[m] @ Wq[c] + 128) >> 8
    return np.clip(d["med"].astype(np.int64) + corr, 0, 255).astype(np.int16)

# ---------- program grammar ----------
UNARY = ["shr1", "shr2", "neg"]
BINARY = ["add", "sub", "min", "max", "avg"]
TERNARY = ["med3", "sel"]

def tsize(t):
    if t[0] == "leaf": return 1
    return 1 + sum(tsize(s) for s in t[1:])
def tdepth(t):
    if t[0] == "leaf": return 0
    return 1 + max(tdepth(s) for s in t[1:])
def tstr(t):
    if t[0] == "leaf": return LEAF_NAMES[t[1]]
    return f"{t[0]}(" + ",".join(tstr(s) for s in t[1:]) + ")"

def eval_tree(t, leaves):
    op = t[0]
    if op == "leaf": return leaves[t[1]]
    if op in UNARY:
        a = eval_tree(t[1], leaves)
        if op == "shr1": return a >> 1
        if op == "shr2": return a >> 2
        return -a
    if op in BINARY:
        a = eval_tree(t[1], leaves); b = eval_tree(t[2], leaves)
        if op == "add": return a + b
        if op == "sub": return a - b
        if op == "min": return np.minimum(a, b)
        if op == "max": return np.maximum(a, b)
        return (a + b) >> 1
    a = eval_tree(t[1], leaves); b = eval_tree(t[2], leaves); c = eval_tree(t[3], leaves)
    if op == "med3":
        return a + b + c - np.minimum(np.minimum(a, b), c) - np.maximum(np.maximum(a, b), c)
    return np.where(a >= 0, b, c)  # sel

def prog_pred(t, d):
    corr = eval_tree(t, d["leaves_t"])
    return np.clip(d["med"].astype(np.int32) + corr.astype(np.int32), 0, 255).astype(np.int16)

def prog_pred_multi(trees, d):
    corr = np.zeros(len(d["actual"]), np.int32)
    for c, t in enumerate(trees):
        m = d["ch"] == c
        if m.any():
            corr[m] = eval_tree(t, [a[m] for a in d["leaves_t"]]).astype(np.int32)
    return np.clip(d["med"].astype(np.int32) + corr, 0, 255).astype(np.int16)

def channel_subset(d, c):
    m = d["ch"] == c
    sub = {k: (v[m] if isinstance(v, np.ndarray) else v) for k, v in d.items()
           if k != "leaves_t"}
    sub["leaves_t"] = [a[m] for a in d["leaves_t"]]
    sub["ctx511"] = d["actb"][m].astype(np.int32) * 511 + 255
    return sub

def gp_search_multi(d, seed):
    trees, total_evals, fits, tops = [], 0, [], []
    for c in range(4):
        t, f, ev, top = gp_search(channel_subset(d, c), seed=seed + 101 * c)
        trees.append(t); total_evals += ev; fits.append(f); tops.append(top)
        print(f"    ch{c}: {tstr(t)} nodes={tsize(t)} fit={f:.5f} evals={ev}", flush=True)
    return trees, float(np.mean(fits)), total_evals, tops

def rand_tree(rng, depth):
    if depth == 0 or rng.random() < 0.30:
        return ("leaf", rng.randrange(13))
    r = rng.random()
    if r < 0.25:
        return (rng.choice(UNARY), rand_tree(rng, depth - 1))
    if r < 0.75:
        return (rng.choice(BINARY), rand_tree(rng, depth - 1), rand_tree(rng, depth - 1))
    return (rng.choice(TERNARY), rand_tree(rng, depth - 1),
            rand_tree(rng, depth - 1), rand_tree(rng, depth - 1))

def all_paths(t, prefix=()):
    yield prefix
    if t[0] != "leaf":
        for i, s in enumerate(t[1:], 1):
            yield from all_paths(s, prefix + (i,))
def get_sub(t, path):
    for i in path: t = t[i]
    return t
def set_sub(t, path, new):
    if not path: return new
    lst = list(t); lst[path[0]] = set_sub(lst[path[0]], path[1:], new)
    return tuple(lst)

L = lambda name: ("leaf", LEAF_NAMES.index(name))
SEEDS = [
    L("zero"), L("eW"), L("eN"),
    ("add", L("eW"), L("dWW")), ("add", L("eN"), L("dNN")),
    ("med3", ("add", L("eW"), L("dWW")), ("add", L("eN"), L("dNN")), L("zero")),
    ("med3", L("dWW"), L("dNN"), L("zero")),
    ("avg", L("eW"), L("eN")),
    ("sel", ("sub", L("gW"), L("gN")), L("eN"), L("eW")),
    ("shr1", L("prevres")), ("shr2", L("prevres")), L("prevres"),
    ("avg", L("prevres"), L("westres")),
    ("med3", L("eW"), L("eN"), L("eNE")),
    ("sel", L("dWW"), ("add", L("eW"), L("dWW")), L("eW")),
    ("sel", L("dNN"), ("add", L("eN"), L("dNN")), L("eN")),
]

def gp_search(d, seed, pop_n=160, gens=35, max_nodes=17):
    rng = random.Random(seed)
    cache = {}
    evals = [0]
    def fitness(t):
        if t in cache: return cache[t]
        evals[0] += 1
        resid = d["actual"] - prog_pred(t, d)
        f = entropy_fast(d, resid) + 0.0002 * tsize(t)
        cache[t] = f
        return f
    pop = list(SEEDS)
    while len(pop) < pop_n:
        pop.append(rand_tree(rng, rng.choice([2, 3, 3, 4])))
    pop = [t if tsize(t) <= max_nodes else L("zero") for t in pop]
    best = min(pop, key=fitness)
    for gen in range(gens):
        fits = [fitness(t) for t in pop]
        order = sorted(range(pop_n), key=lambda i: fits[i])
        scored = [pop[i] for i in order]
        if fits[order[0]] < fitness(best): best = scored[0]
        if gen % 10 == 0:
            print(f"    gen {gen} bestfit {fits[order[0]]:.5f} evals {evals[0]}", flush=True)
        newpop = scored[:8]
        while len(newpop) < pop_n:
            def tourney():
                cand = rng.sample(range(pop_n), 4)
                return pop[min(cand, key=lambda i: fits[i])]
            r = rng.random()
            if r < 0.55:
                a, b = tourney(), tourney()
                pa = rng.choice(list(all_paths(a))); pb = rng.choice(list(all_paths(b)))
                child = set_sub(a, pa, get_sub(b, pb))
            elif r < 0.90:
                a = tourney()
                pa = rng.choice(list(all_paths(a)))
                child = set_sub(a, pa, rand_tree(rng, rng.choice([1, 2, 2, 3])))
            else:
                child = tourney()
            if tsize(child) > max_nodes or tdepth(child) > 5:
                child = tourney()
            newpop.append(child)
        pop = newpop
    scored = sorted(pop, key=fitness)
    if fitness(scored[0]) < fitness(best): best = scored[0]
    return best, fitness(best), evals[0], scored[:10]

# ---------- full-class validation ----------
def validate(items, predictors):
    """predictors: dict name -> fn(chunk_dict, item_name) -> pred array.
    Returns {name: (H, N, per_item_H dict)} pooled over items."""
    hists = {k: np.zeros((32, 511), np.int64) for k in predictors}
    per_item = {k: {} for k in predictors}
    for name in items:
        ih = {k: np.zeros((32, 511), np.int64) for k in predictors}
        for d in iter_chunks(name):
            bp = baseline_preds(d)
            for k, fn in predictors.items():
                pred = bp[k] if k in bp else fn(d, name)
                resid = d["actual"] - pred
                hist_add(ih[k], d["ctx"], resid)
        for k in predictors:
            hists[k] += ih[k]
            per_item[k][name] = hist_entropy(ih[k])
    return {k: (hist_entropy(hists[k])[0], hist_entropy(hists[k])[1], per_item[k])
            for k in predictors}

SIDE_BITS = {"ls": 832}  # others 2-bit selection; program computed per tree
def side_bits(name, tree=None):
    if name == "ls": return 832
    if name == "synth":
        trees = tree if isinstance(tree, list) else [tree]
        return 8 + 6 * sum(tsize(t) for t in trees) + 3
    return 2

# ---------- context-program lane ----------
def bucket_mag(v, nb):
    th = {2: [1], 4: [1, 4, 16], 8: [1, 2, 4, 8, 16, 32, 64],
          16: [1, 2, 3, 5, 8, 12, 18, 27, 40, 60, 90, 135, 200]}[nb]
    # nb=16 needs 15 thresholds; pad handled below
    if nb == 16:
        th = [1, 2, 3, 4, 6, 8, 11, 15, 21, 29, 40, 55, 76, 105, 145]
    return np.digitize(np.abs(v), th).astype(np.int64)

def ctx_features(d):
    lv = d["leaves"]
    prev = lv[:, 9].astype(np.int64); west = lv[:, 10].astype(np.int64)
    north = lv[:, 11].astype(np.int64)
    act = np.abs(d["gW"].astype(np.int64)) + np.abs(d["gN"]) + np.abs(d["gNE"])
    maxerr = np.maximum(np.maximum(np.abs(d["gW"]), np.abs(d["gN"])), np.abs(d["gNE"]))
    curv = np.abs(lv[:, 7].astype(np.int64)) + np.abs(lv[:, 8])
    dirdiff = np.abs(d["gW"].astype(np.int64)) - np.abs(d["gN"])
    return {
        "act": act, "maxerr": maxerr, "curv": curv,
        "prevabs": np.abs(prev), "westabs": np.abs(west), "northabs": np.abs(north),
        "prevsign": (prev >= 0).astype(np.int64),
        "prev4": (prev >= 0).astype(np.int64) * 2 + (np.abs(prev) >= 4),
        "west4": (west >= 0).astype(np.int64) * 2 + (np.abs(west) >= 4),
        "dirsign": (dirdiff >= 0).astype(np.int64),
        "dirabs": np.abs(dirdiff),
        "actb8": d["actb"].astype(np.int64),
    }

def split_half_xent(ctx, resid, row, nctx, alpha=0.1):
    """ctx already includes channel factor. Train even rows/test odd + rev."""
    total_bits, total_n = 0.0, 0
    for train_par in (0, 1):
        tr = (row % 2) == train_par; te = ~tr
        hist = np.zeros((nctx, 511), np.float64)
        idx = ctx[tr] * 511 + (resid[tr].astype(np.int64) + 255)
        hist += np.bincount(idx, minlength=nctx * 511).reshape(nctx, 511)
        p = (hist + alpha) / (hist.sum(axis=1, keepdims=True) + alpha * 511)
        total_bits += float(-np.log2(p[ctx[te], resid[te].astype(np.int64) + 255]).sum())
        total_n += int(te.sum())
    return total_bits / total_n

def context_lane(d, resid):
    """Search structured context programs; returns dict budget->best etc."""
    F = ctx_features(d)
    ch = d["ch"].astype(np.int64)
    # feature options: (name, bucket array, nbuckets)
    opts = []
    for nm in ["act", "maxerr", "curv", "prevabs", "westabs", "northabs", "dirabs"]:
        for nb in (2, 4, 8, 16):
            opts.append((f"{nm}{nb}", bucket_mag(F[nm], nb), nb))
    for nm, nb in [("prevsign", 2), ("prev4", 4), ("west4", 4), ("dirsign", 2), ("actb8", 8)]:
        opts.append((nm, F[nm], nb))
    results = {}
    # baselines
    base32 = ch * 32 + F["actb8"] * 4 + F["prev4"]
    results["base_act8xprev4_32"] = split_half_xent(base32, resid, d["row"], 4 * 32)
    base256 = ch * 256 + (F["actb8"] * 4 + F["prev4"]) * 8 + bucket_mag(F["maxerr"], 8)
    results["ref_act8xprev4xmaxerr8_256"] = split_half_xent(base256, resid, d["row"], 4 * 256)
    results["act8_only"] = split_half_xent(ch * 8 + F["actb8"], resid, d["row"], 4 * 8)
    best = {32: (1e9, None), 64: (1e9, None)}
    # single + pairs + triples (distinct base feature names)
    scored_sets = []
    def consider(names, arrs, nbs, record=True):
        prod = int(np.prod(nbs))
        if prod > 64: return
        ctx = np.zeros(len(resid), np.int64)
        for a, nb in zip(arrs, nbs):
            ctx = ctx * nb + a
        x = split_half_xent(ch * prod + ctx, resid, d["row"], 4 * prod)
        if record: scored_sets.append((x, names, arrs, nbs))
        for budget in (32, 64):
            if prod <= budget and x < best[budget][0]:
                best[budget] = (x, "+".join(names) + f" ({prod}/ch)")
    for i in range(len(opts)):
        consider([opts[i][0]], [opts[i][1]], [opts[i][2]])
        for j in range(i + 1, len(opts)):
            if opts[i][0].rstrip("0123456789") == opts[j][0].rstrip("0123456789"): continue
            if opts[i][2] * opts[j][2] > 64: continue
            consider([opts[i][0], opts[j][0]], [opts[i][1], opts[j][1]],
                     [opts[i][2], opts[j][2]])
    # staged triples: expand the 30 best single/pair sets by one more feature
    scored_sets.sort(key=lambda z: z[0])
    seen = set()
    for _, names, arrs, nbs in scored_sets[:30]:
        bases = {n.rstrip("0123456789") for n in names}
        for k in range(len(opts)):
            if opts[k][0].rstrip("0123456789") in bases: continue
            if int(np.prod(nbs)) * opts[k][2] > 64: continue
            key = tuple(sorted(names + [opts[k][0]]))
            if key in seen: continue
            seen.add(key)
            consider(names + [opts[k][0]], arrs + [opts[k][1]],
                     list(nbs) + [opts[k][2]], record=False)
    results["best32"] = best[32]; results["best64"] = best[64]
    return results

# ---------- sequential roundtrip ----------
def tree_to_expr(t):
    if t[0] == "leaf": return LEAF_NAMES[t[1]]
    op = t[0]
    a = [tree_to_expr(s) for s in t[1:]]
    if op == "shr1": return f"({a[0]}>>1)"
    if op == "shr2": return f"({a[0]}>>2)"
    if op == "neg": return f"(-{a[0]})"
    if op == "add": return f"({a[0]}+{a[1]})"
    if op == "sub": return f"({a[0]}-{a[1]})"
    if op == "min": return f"min({a[0]},{a[1]})"
    if op == "max": return f"max({a[0]},{a[1]})"
    if op == "avg": return f"(({a[0]}+{a[1]})>>1)"
    if op == "med3": return f"sorted(({a[0]},{a[1]},{a[2]}))[1]"
    if op == "sel": return f"({a[1]} if {a[0]}>=0 else {a[2]})"
    raise ValueError(op)

def roundtrip(name, trees):
    w, h, rgba = load(name)
    orig = np.frombuffer(rgba, np.uint8).reshape(h, w, 4).astype(np.int64)
    if not isinstance(trees, list): trees = [trees] * 4
    exprs = [compile(tree_to_expr(t), "<prog>", "eval") for t in trees]
    # encode residuals sequentially from causal (original) data
    def run(src, residuals=None):
        dec = np.zeros((h, w, 4), np.int64)
        medres = np.zeros((h, w, 4), np.int64)
        res_out = np.zeros((h, w, 4), np.int64) if residuals is None else None
        for y in range(h):
            for x in range(w):
                for c in range(4):
                    Wv = dec[y, x-1, c] if x > 0 else (dec[y-1, x, c] if y > 0 else 0)
                    Nv = dec[y-1, x, c] if y > 0 else Wv
                    NWv = dec[y-1, x-1, c] if (x > 0 and y > 0) else Nv
                    NEv = dec[y-1, x+1, c] if (y > 0 and x + 1 < w) else Nv
                    WWv = dec[y, x-2, c] if x >= 2 else Wv
                    NNv = dec[y-2, x, c] if y >= 2 else Nv
                    grad = Wv + Nv - NWv
                    MED = min(max(grad, min(Wv, Nv)), max(Wv, Nv))
                    if x >= 2 and y >= 2 and x < w - 1:
                        env = {"eW": Wv-MED, "eN": Nv-MED, "eNE": NEv-MED, "eNW": NWv-MED,
                               "gW": Wv-NWv, "gN": Nv-NWv, "gNE": NEv-Nv,
                               "dWW": Wv-WWv, "dNN": Nv-NNv,
                               "prevres": int(medres[y, x, c-1]) if c > 0 else 0,
                               "westres": int(medres[y, x-1, c]),
                               "northres": int(medres[y-1, x, c]), "zero": 0}
                        pred = MED + eval(exprs[c], {"__builtins__": {}, "sorted": sorted, "min": min, "max": max}, env)
                        pred = max(0, min(255, pred))
                    else:
                        pred = MED
                    if residuals is None:
                        val = int(src[y, x, c])
                        res_out[y, x, c] = val - pred
                    else:
                        val = pred + int(residuals[y, x, c])
                    dec[y, x, c] = val
                    medres[y, x, c] = val - MED
        return dec, res_out
    dec_enc, residuals = run(orig, None)
    dec, _ = run(None, residuals)
    sha_orig = hashlib.sha256(rgba).hexdigest()
    sha_dec = hashlib.sha256(dec.astype(np.uint8).tobytes()).hexdigest()
    return {"item": name, "w": w, "h": h, "sha256_orig": sha_orig,
            "sha256_dec": sha_dec, "pass": sha_orig == sha_dec and bool((dec == orig).all())}

# ---------- main ----------
def main():
    t0 = time.time()
    out = {"classes": {}, "context": {}, "roundtrip": {}}
    trees = {}
    only = sys.argv[1].split(",") if len(sys.argv) > 1 else list(CLASSES)
    for ci, (cls, (train, held)) in enumerate(CLASSES.items()):
        if cls not in only: continue
        print(f"== {cls} train={train} held={held}", flush=True)
        train_ds = {n: sample_item(n) for n in train}
        pooled = pool([train_ds[n] for n in train])
        ls_w = {n: ls_fit(train_ds[n]) for n in train}
        for n in held:
            ls_w[n] = ls_fit(sample_item(n))
        sample_H = {bn: entropy_fast(pooled, pooled["actual"] - p)
                    for bn, p in baseline_preds(pooled).items()}
        sample_H["ls"] = float(np.mean([
            entropy_fast(train_ds[n], train_ds[n]["actual"] - ls_pred(train_ds[n], ls_w[n]))
            for n in train]))
        print(f"  train-sample H {sample_H}", flush=True)
        best_tree, fit, evals, top = gp_search_multi(pooled, seed=12345 + ci)
        print(f"  GP best nodes={sum(tsize(t) for t in best_tree)} "
              f"trainH~{fit:.5f} evals={evals}", flush=True)
        predictors = {}
        for bn in ["paeth", "gap", "med"]:
            predictors[bn] = (lambda bn: lambda d, name: baseline_preds(d)[bn])(bn)
        predictors["ls"] = lambda d, name: ls_pred(d, ls_w[name])
        predictors["synth"] = lambda d, name: prog_pred_multi(best_tree, d)
        all_items = train + held
        val_all = validate(all_items, predictors)
        val_held = validate(held, predictors) if held else None
        # best baseline by net bits on full class
        def net_bits(val, name, n_items):
            H, N, _ = val[name]
            return H * N + side_bits(name, best_tree) * n_items
        base_names = [k for k in predictors if k != "synth"]
        best_base = min(base_names, key=lambda k: net_bits(val_all, k, len(all_items)))
        synth_bits = net_bits(val_all, "synth", len(all_items))
        base_bits = net_bits(val_all, best_base, len(all_items))
        gain_all = 100.0 * (base_bits - synth_bits) / base_bits
        if held:
            gain_held = 100.0 * (net_bits(val_held, best_base, len(held))
                                 - net_bits(val_held, "synth", len(held))) \
                        / net_bits(val_held, best_base, len(held))
        else:
            gain_held = None
        keep = gain_all >= 1.0 and (gain_held is None or gain_held > 0)
        print(f"  best baseline {best_base} H={val_all[best_base][0]:.5f} "
              f"synth H={val_all['synth'][0]:.5f} gain_all={gain_all:+.3f}% "
              f"gain_held={gain_held} keep={keep}", flush=True)
        for k in predictors:
            print(f"    {k:6s} Hall={val_all[k][0]:.5f} "
                  + (f"Hheld={val_held[k][0]:.5f}" if held else ""), flush=True)
        out["classes"][cls] = {
            "train": train, "held": held, "program": " | ".join(tstr(t) for t in best_tree),
            "nodes": sum(tsize(t) for t in best_tree),
            "depth": max(tdepth(t) for t in best_tree),
            "gp_evals": evals, "train_fitness": fit,
            "top5_per_channel": [[tstr(t) for t in top[c][:3]] for c in range(4)],
            "H_all": {k: val_all[k][0] for k in predictors},
            "N_all": val_all["synth"][1],
            "H_held": ({k: val_held[k][0] for k in predictors} if held else None),
            "per_item_H": {k: {n: v[0] for n, v in val_all[k][2].items()}
                           for k in ("med", "gap", "ls", "synth")},
            "best_baseline": best_base, "gain_all_pct": gain_all,
            "gain_held_pct": gain_held, "keep": bool(keep),
            "side_bits_synth_per_image": side_bits("synth", best_tree),
            "train_sample_H": sample_H,
        }
        # context lane on pooled class sample (train+held, capped)
        ctx_ds = {n: sample_item(n, cap_px=6000) for n in all_items}
        cpool = pool([ctx_ds[n] for n in all_items])
        resid_med = cpool["actual"] - cpool["med"]
        ctx_res = context_lane(cpool, resid_med)
        resid_syn = cpool["actual"] - prog_pred_multi(best_tree, cpool)
        ctx_res_synth = context_lane(cpool, resid_syn)
        resid_ls = np.concatenate([
            ctx_ds[n]["actual"] - ls_pred(ctx_ds[n], ls_w[n]) for n in all_items])
        ctx_res_ls = context_lane(cpool, resid_ls)
        print(f"  ctx(MED resid): {ctx_res}", flush=True)
        print(f"  ctx(synth resid): {ctx_res_synth}", flush=True)
        print(f"  ctx(LS resid): {ctx_res_ls}", flush=True)
        out["context"][cls] = {"med_resid": ctx_res, "synth_resid": ctx_res_synth,
                               "ls_resid": ctx_res_ls,
                               "n_samples": int(len(resid_med))}
        trees[cls] = best_tree
        json.dump(out, open(os.path.join(BASE, "results.json"), "w"), indent=1, default=str)
    # roundtrip: every KEPT program; if none kept, the best-gain class
    # program as causality proof (not a keep).
    kept = [c for c in out["classes"] if out["classes"][c]["keep"]]
    rt_classes = kept if kept else [max(out["classes"],
                    key=lambda c: out["classes"][c]["gain_all_pct"])] if out["classes"] else []
    for cls in rt_classes:
        train, held = CLASSES[cls]
        rt_item = min(held + train, key=lambda n: load(n)[0] * load(n)[1])
        rt = roundtrip(rt_item, trees[cls])
        rt["kept"] = cls in kept
        print(f"roundtrip {cls} {rt}", flush=True)
        out["roundtrip"][cls] = rt
        json.dump(out, open(os.path.join(BASE, "results.json"), "w"), indent=1, default=str)
    # global program: pooled train samples of all classes (equal cap/item)
    if "global" in only or len(sys.argv) <= 1:
        print("== global", flush=True)
        items = [n for tr, _ in CLASSES.values() for n in tr]
        ds = {n: sample_item(n, cap_px=8000) for n in items}
        pooled = pool([ds[n] for n in items])
        best_tree, fit, evals, top = gp_search_multi(pooled, seed=999)
        print(f"  GP global nodes={sum(tsize(t) for t in best_tree)} fit={fit:.5f} evals={evals}",
              flush=True)
        out["global"] = {"program": " | ".join(tstr(t) for t in best_tree),
                         "nodes": sum(tsize(t) for t in best_tree),
                         "gp_evals": evals, "train_fitness": fit}
        json.dump(out, open(os.path.join(BASE, "results.json"), "w"), indent=1, default=str)
    print(f"elapsed {time.time()-t0:.1f}s")

if __name__ == "__main__":
    main()
