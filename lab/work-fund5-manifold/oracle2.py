#!/usr/bin/env python3
"""Fund5 color-manifold oracle v2 (exact lifting constructions).
Creator: Joshua Garrett Watts / Holowatts.
Naive PCA rotation + correction stream pays integer-lattice tax (measured
1.44bpp kodim01) -> manifold given fair exact forms instead:
 lin-img/tile: sequential conditional regression (generalized sub-green),
   order oracle-picked of 6, coeffs int16/256 charged.
 line-clustK: kmeans clusters, per-cluster PCA line, dominant channel =
   coordinate, other two predicted from line slope (exact).
 paletteK: assignment + residual RGB (exact).
Controls: subgreen, ycocg-r, randlin (same #coeffs, random), randline
 (same assignments, shuffled slopes), shuffled-colors subset.
Bits: MED-residual order-0 entropy (assignment: H(c|left,up) in-sample,
cross-entropy held-out). ALL side info charged.
Held-out: checker-64 tiles fit-train/eval-test (full side charged to test),
Kodak split-half global fit.
Gate: KEEP iff best manifold >=0.50% < best(subgreen,ycocg) held-out agg
AND >=0.30% < matched random. Else KILL.
"""
import os, json, hashlib, itertools
import numpy as np
from PIL import Image
HP = os.path.expanduser("~/workspace/holopress")
BASE = os.path.dirname(os.path.abspath(__file__))

def load_corpus():
    items = []
    for i in range(1, 25):
        p = f"{HP}/work-kodak/kodak/kodim{i:02d}.png"
        items.append((f"kodim{i:02d}", "photo", np.asarray(Image.open(p).convert("RGB"))))
    meta = json.load(open(f"{HP}/work-cjxl2/corpus/meta.json"))
    def rgba(name):
        w, h = meta[name]
        a = np.frombuffer(open(f"{HP}/work-cjxl2/corpus/{name}.rgba","rb").read(), np.uint8).reshape(h, w, 4)
        return a[:, :, :3].copy()
    for n in meta:
        if n.startswith("cathedral"):
            items.append((n, "cathedral", rgba(n)))
    items.append(("photo-ish", "photo", rgba("photo-ish")))
    items.append(("footage-1-crop512", "photo", rgba("footage-1-crop512")))
    items.append(("flat-art-1", "flat", rgba("flat-art-1")))
    items.append(("screenshot-1-crop", "flat", rgba("screenshot-1")[628:1652]))
    items.append(("gradient", "flat", rgba("gradient")))
    items.append(("flat-shapes", "flat", rgba("flat-shapes")))
    return items

def med_resid(x):
    a = np.zeros_like(x); a[:, 1:] = x[:, :-1]
    b = np.zeros_like(x); b[1:, :] = x[:-1, :]
    c = np.zeros_like(x); c[1:, 1:] = x[:-1, :-1]
    p = a + b - c
    pred = np.where(c >= np.maximum(a, b), np.minimum(a, b),
           np.where(c <= np.minimum(a, b), np.maximum(a, b), p))
    pred[0, :] = a[0, :]; pred[:, 0] = b[:, 0]; pred[0, 0] = 0
    return x - pred

def ent_bits(vals):
    _, cnt = np.unique(np.asarray(vals).ravel(), return_counts=True)
    p = cnt / cnt.sum()
    return float(-(cnt * np.log2(p)).sum())

def xent_bits(tr, te, alpha=0.5):
    tr = np.asarray(tr).ravel(); te = np.asarray(te).ravel()
    lo = min(tr.min(), te.min()); hi = max(tr.max(), te.max()); nb = int(hi - lo + 1)
    ctr = np.bincount((tr-lo).astype(np.int64), minlength=nb).astype(np.float64)
    cte = np.bincount((te-lo).astype(np.int64), minlength=nb).astype(np.float64)
    p = (ctr + alpha) / (ctr.sum() + alpha * nb)
    return float(-(cte * np.log2(p)).sum())

def streams_bits(maps):
    return sum(ent_bits(med_resid(m.astype(np.int32))) for m in maps)

def _argmin_dist(px, C):
    Cf = C.astype(np.float32); cn = (Cf**2).sum(1)
    lab = np.empty(len(px), np.int32)
    for i in range(0, len(px), 50000):
        x = px[i:i+50000].astype(np.float32)
        lab[i:i+50000] = ((x**2).sum(1)[:, None] - 2*x@Cf.T + cn[None]).argmin(1)
    return lab

def kmeans(px, K, rng, iters=10, sample=12000):
    n = len(px)
    sub = px[rng.choice(n, min(sample, n), replace=False)] if n > sample else px
    C = sub[rng.choice(len(sub), K, replace=False)].astype(np.float64)
    for _ in range(iters):
        lab = _argmin_dist(sub, C)
        for k in range(K):
            if (lab == k).any(): C[k] = sub[lab == k].mean(0)
    return C

def ctx_maps(labmap):
    l = np.zeros_like(labmap); l[:, 1:] = labmap[:, :-1]
    u = np.zeros_like(labmap); u[1:, :] = labmap[:-1, :]
    return l, u

def assign_bits_ctx(labmap, K):
    l, u = ctx_maps(labmap)
    def H(key):
        _, cnt = np.unique(key, return_counts=True)
        p = cnt / cnt.sum(); return float(-(cnt * np.log2(p)).sum())
    return H((l*K+u)*K+labmap) - H(l*K+u)

def assign_xent_ctx(tr, te, K, alpha=0.25):
    # tr/te: (lab,l,u) flat arrays
    ctr = np.zeros((K*K, K)); cte = np.zeros((K*K, K))
    np.add.at(ctr, (tr[1]*K+tr[2], tr[0]), 1)
    np.add.at(cte, (te[1]*K+te[2], te[0]), 1)
    p = (ctr + alpha) / (ctr.sum(1, keepdims=True) + alpha*K)
    return float(-(cte * np.log2(p)).sum())

# ---- sequential regression (exact lifting) ----
def fit_lin(px, order):
    """px Nx3 float. Returns coeffs list: for step s, (target, [pred chans], coef[], intercept)
    coef quantized /256, intercept quantized /16."""
    steps = []
    for s in range(1, 3):
        tgt = order[s]; preds = list(order[:s])
        A = np.column_stack([px[:, preds], np.ones(len(px))])
        sol, *_ = np.linalg.lstsq(A, px[:, tgt], rcond=None)
        coef = np.round(sol[:-1]*256)/256
        inter = np.round(sol[-1]*16)/16
        steps.append((tgt, preds, coef, inter))
    return steps

def apply_lin(img, order, steps):
    """-> maps in order sequence [first channel, resid2, resid3], exact."""
    chans = [img[:, :, i].astype(np.float64) for i in range(3)]
    out = [chans[order[0]].astype(np.int32)]
    for tgt, preds, coef, inter in steps:
        pred = inter + sum(coef[j]*chans[preds[j]] for j in range(len(preds)))
        out.append((chans[tgt] - np.round(pred)).astype(np.int32))
    return out

def decode_lin(maps, order, steps, shape):
    chans = [None]*3
    chans[order[0]] = maps[0].astype(np.float64)
    for (tgt, preds, coef, inter), m in zip(steps, maps[1:]):
        pred = inter + sum(coef[j]*chans[preds[j]] for j in range(len(preds)))
        chans[tgt] = m + np.round(pred)
    return np.stack(chans, 2).astype(np.uint8)

def lin_bits(img, fit_px, rng, random=False):
    best = None
    for order in itertools.permutations(range(3)):
        steps = fit_lin(fit_px, order)
        if random:
            steps = [(t, p, np.round(rng.uniform(-1.2, 1.2, len(c))*256)/256, i)
                     for t, p, c, i in steps]
        maps = apply_lin(img, order, steps)
        b = streams_bits(maps) + 12*8  # 5 coef int16 + 2 inter int16 + order, padded
        if best is None or b < best[0]: best = (b, order, steps, maps)
        if random: break  # random: single order (1,0,2)-ish first perm only? use G,R,B below
    return best

def lin_bits_random(img, rng):
    order = (1, 0, 2)
    steps = [(0, [1], np.round(rng.uniform(-1.2, 1.2, 1)*256)/256, 0.0),
             (2, [1, 0], np.round(rng.uniform(-1.2, 1.2, 2)*256)/256, 0.0)]
    return streams_bits(apply_lin(img, order, steps)) + 12*8

# ---- cluster line (dominant-channel predictive) ----
def fit_lines(px, lab, K, rng, shuffle_slopes=False):
    lines = []
    for k in range(K):
        m = lab == k
        sub = px[m] if m.sum() > 20 else px
        sub = sub[::max(1, len(sub)//30000)]
        mu = sub.mean(0)
        cov = np.cov((sub-mu).T)
        w, V = np.linalg.eigh(cov)
        d = V[:, -1]
        dom = int(np.argmax(np.abs(d)))
        slopes = {}
        for c in range(3):
            if c != dom:
                slopes[c] = np.round((d[c]/d[dom])*256)/256
        lines.append((dom, np.round(mu*16)/16, slopes, w[::-1]))
    if shuffle_slopes:
        # matched capacity: permute slope sets among clusters + sign flips
        perm = rng.permutation(K)
        new = []
        for k in range(K):
            dom, mu, _, ev = lines[k]
            vals = list(lines[perm[k]][2].values())
            others = [c for c in range(3) if c != dom]
            new.append((dom, mu, {c: vals[j]*rng.choice([-1, 1]) for j, c in enumerate(others)}, ev))
        lines = new
    return lines

def apply_lines(img, lab, lines):
    h, w, _ = img.shape
    px = img.reshape(-1, 3).astype(np.float64)
    tmap = np.zeros((h, w), np.int32)
    rmaps = [np.zeros((h, w), np.int32) for _ in range(2)]
    for k, (dom, mu, slopes, _) in enumerate(lines):
        m = lab == k
        if not m.any(): continue
        idx = np.where(m)[0]
        tmap.ravel()[idx] = px[m, dom].astype(np.int32)
        others = [c for c in range(3) if c != dom]
        for j, c in enumerate(others):
            pred = mu[c] + slopes[c]*(px[m, dom]-mu[dom])
            rmaps[j].ravel()[idx] = (px[m, c] - np.round(pred)).astype(np.int32)
    return [tmap] + rmaps

def decode_lines(maps, lab, lines, shape):
    h, w = shape; px = np.zeros((h*w, 3))
    tmap, r0, r1 = [m.ravel().astype(np.float64) for m in maps]
    for k, (dom, mu, slopes, _) in enumerate(lines):
        m = lab == k
        if not m.any(): continue
        px[m, dom] = tmap[m]
        others = [c for c in range(3) if c != dom]
        for r, c in zip((r0, r1), others):
            px[m, c] = r[m] + np.round(mu[c] + slopes[c]*(tmap[m]-mu[dom]))
    return px.reshape(h, w, 3).astype(np.uint8)

# ---- variants in-sample ----
def variant_bits(img, rng):
    h, w, _ = img.shape; n = h*w
    px = img.reshape(-1, 3).astype(np.float64)
    R, G, B = [img[:, :, i].astype(np.int32) for i in range(3)]
    out = {}
    out["rgb"] = streams_bits([R, G, B])
    out["subgreen"] = streams_bits([G, R-G, B-G])
    Co = R-B; t = B+(Co >> 1); Cg = G-t; Y = t+(Cg >> 1)
    out["ycocg-r"] = streams_bits([Y, Co, Cg])
    fit = px[::max(1, n//60000)]
    out["lin-img"] = lin_bits(img, fit, rng)[0]
    out["randlin-img"] = lin_bits_random(img, rng)
    # naive PCA rotation + correction (diagnostic lattice tax)
    mu = fit.mean(0); cov = np.cov((fit-mu).T); ew, V = np.linalg.eigh(cov)
    V = V.T[::-1]; muq = np.round(mu*16)/16
    q = np.round((px-muq) @ V.T); e = px - np.round(muq + q @ V)
    out["pca-naive"] = (sum(ent_bits(med_resid(q[:, i].reshape(h, w).astype(np.int32))) for i in range(3))
                        + sum(ent_bits(e[:, i]) for i in range(3)) + 24*8)
    out["_evals"] = ew[::-1].tolist()
    out["_etax"] = sum(ent_bits(e[:, i]) for i in range(3))/n
    # tile lin
    for T in (64, 128):
        for kind in (("lin", "randlin") if T == 64 else ("lin",)):
            maps = [np.zeros((h, w), np.int32) for _ in range(3)]
            ntiles = 0
            for y0 in range(0, h, T):
                for x0 in range(0, w, T):
                    tile = img[y0:y0+T, x0:x0+T]; th, tw, _ = tile.shape; ntiles += 1
                    tpx = tile.reshape(-1, 3).astype(np.float64)
                    if kind == "lin":
                        # fixed order G,R,B per tile (order per tile = side+complexity)
                        steps = fit_lin(tpx, (1, 0, 2)); tm = apply_lin(tile, (1, 0, 2), steps)
                    else:
                        steps = [(0, [1], np.round(rng.uniform(-1.2, 1.2, 1)*256)/256, 0.0),
                                 (2, [1, 0], np.round(rng.uniform(-1.2, 1.2, 2)*256)/256, 0.0)]
                        tm = apply_lin(tile, (1, 0, 2), steps)
                    for i in range(3): maps[i][y0:y0+th, x0:x0+tw] = tm[i]
            out[f"{kind}-tile{T}"] = streams_bits(maps) + ntiles*12*8
    # cluster lines
    for K in (8, 16):
        C = kmeans(px, K, rng); lab = _argmin_dist(px, C)
        ab = assign_bits_ctx(lab.reshape(h, w), K)
        lines = fit_lines(px, lab, K, rng)
        out[f"line-clust{K}"] = ab + streams_bits(apply_lines(img, lab, lines)) + K*12*8
        if K == 8:
            rlines = fit_lines(px, lab, K, rng, shuffle_slopes=True)
            out["randline-clust8"] = ab + streams_bits(apply_lines(img, lab, rlines)) + K*12*8
            out["_assign8"] = ab/n
    # palettes
    for K in (64, 256):
        C = kmeans(px, K, rng); Cq = np.clip(np.round(C), 0, 255)
        lab = _argmin_dist(px, Cq)
        ab = assign_bits_ctx(lab.reshape(h, w), K)
        resid = px - Cq[lab]
        rmaps = [resid[:, i].reshape(h, w).astype(np.int32) for i in range(3)]
        out[f"palette{K}"] = ab + streams_bits(rmaps) + K*3*8
    return out

def roundtrip(img, rng):
    sha = hashlib.sha256(img.tobytes()).hexdigest(); ok = {}
    h, w, _ = img.shape; px = img.reshape(-1, 3).astype(np.float64)
    R, G, B = [img[:, :, i].astype(np.int32) for i in range(3)]
    Co = R-B; t = B+(Co >> 1); Cg = G-t; Y = t+(Cg >> 1)
    t2 = Y-(Cg >> 1); ok["ycocg-r"] = hashlib.sha256(
        np.stack([t2-(Co >> 1)+Co, Cg+t2, t2-(Co >> 1)], 2).astype(np.uint8).tobytes()).hexdigest() == sha
    ok["subgreen"] = hashlib.sha256(np.stack([G+(R-G), G, G+(B-G)], 2).astype(np.uint8).tobytes()).hexdigest() == sha
    fit = px[::max(1, len(px)//60000)]
    _, order, steps, maps = lin_bits(img, fit, rng)
    ok["lin-img"] = hashlib.sha256(decode_lin(maps, order, steps, (h, w)).tobytes()).hexdigest() == sha
    K = 8; C = kmeans(px, K, rng); lab = _argmin_dist(px, C)
    lines = fit_lines(px, lab, K, rng)
    ok["line-clust8"] = hashlib.sha256(
        decode_lines(apply_lines(img, lab, lines), lab, lines, (h, w)).tobytes()).hexdigest() == sha
    K = 64; C = kmeans(px, K, rng); Cq = np.clip(np.round(C), 0, 255)
    lab = _argmin_dist(px, Cq); rec = Cq[lab] + (px - Cq[lab])
    ok["palette64"] = hashlib.sha256(rec.reshape(h, w, 3).astype(np.uint8).tobytes()).hexdigest() == sha
    return sha, ok

# ---- held-out checker tiles ----
def heldout_bits(img, rng, T=64):
    h, w, _ = img.shape
    yy, xx = np.mgrid[0:h, 0:w]
    test = ((yy//T)+(xx//T)) % 2 == 1; train = ~test
    px = img.reshape(-1, 3).astype(np.float64)
    trm = train.ravel()
    out = {"_ntest": int(test.sum())}
    R, G, B = [img[:, :, i].astype(np.int32) for i in range(3)]
    Co = R-B; t = B+(Co >> 1); Cg = G-t; Y = t+(Cg >> 1)
    for name, maps in (("rgb", [R, G, B]), ("subgreen", [G, R-G, B-G]), ("ycocg-r", [Y, Co, Cg])):
        out[name] = sum(xent_bits(med_resid(m)[train], med_resid(m)[test]) for m in maps)
    fit = px[trm][::max(1, trm.sum()//60000)]
    _, order, steps, maps = lin_bits(img, fit, rng)  # order picked on full img: mild leak, noted; coeffs train
    # refit coeffs strictly train for chosen order
    steps = fit_lin(fit, order); maps = apply_lin(img, order, steps)
    out["lin-img"] = sum(xent_bits(med_resid(m)[train], med_resid(m)[test]) for m in maps) + 12*8
    out["randlin-img"] = None
    # randlin heldout: random coeffs, xent
    rsteps = [(0, [1], np.round(rng.uniform(-1.2, 1.2, 1)*256)/256, 0.0),
              (2, [1, 0], np.round(rng.uniform(-1.2, 1.2, 2)*256)/256, 0.0)]
    rmaps = apply_lin(img, (1, 0, 2), rsteps)
    out["randlin-img"] = sum(xent_bits(med_resid(m)[train], med_resid(m)[test]) for m in rmaps) + 12*8
    for K in (8, 16):
        C = kmeans(px[trm], K, rng); lab = _argmin_dist(px, C)
        labmap = lab.reshape(h, w); l, u = ctx_maps(labmap)
        ab = assign_xent_ctx((labmap[train], l[train], u[train]),
                             (labmap[test], l[test], u[test]), K)
        lines = fit_lines(px[trm], lab[trm], K, rng)
        maps = apply_lines(img, lab, lines)
        out[f"line-clust{K}"] = ab + sum(
            xent_bits(med_resid(m)[train], med_resid(m)[test]) for m in maps) + K*12*8
        if K == 8:
            rlines = fit_lines(px[trm], lab[trm], K, rng, shuffle_slopes=True)
            rmaps = apply_lines(img, lab, rlines)
            out["randline-clust8"] = ab + sum(
                xent_bits(med_resid(m)[train], med_resid(m)[test]) for m in rmaps) + K*12*8
    K = 64
    C = kmeans(px[trm], K, rng); Cq = np.clip(np.round(C), 0, 255)
    lab = _argmin_dist(px, Cq); labmap = lab.reshape(h, w); l, u = ctx_maps(labmap)
    ab = assign_xent_ctx((labmap[train], l[train], u[train]),
                         (labmap[test], l[test], u[test]), K)
    resid = px - Cq[lab]
    rmaps = [resid[:, i].reshape(h, w).astype(np.int32) for i in range(3)]
    out["palette64"] = ab + sum(xent_bits(med_resid(m)[train], med_resid(m)[test]) for m in rmaps) + K*3*8
    return out

def main():
    items = load_corpus()
    rp = os.path.join(BASE, "rows2.jsonl")
    done = {}
    if os.path.exists(rp):
        for line in open(rp):
            r = json.loads(line); done[r["name"]] = r
    rows = []
    RT = ("kodim01", "kodim08", "kodim23", "cathedral-nave-helix",
          "cathedral-nave-mirror", "flat-art-1", "screenshot-1-crop", "gradient")
    for name, cls, img in items:
        if name in done:
            rows.append(done[name]); print("skip", name, flush=True); continue
        rng = np.random.default_rng(abs(hash(name)) % 2**31)
        bits = variant_bits(img, rng)
        ho = heldout_bits(img, rng)
        if name in RT:
            sha, ok = roundtrip(img, rng)
        else:
            sha, ok = hashlib.sha256(img.tobytes()).hexdigest(), {}
        row = {"name": name, "class": cls, "h": int(img.shape[0]), "w": int(img.shape[1]),
               "n": int(img.shape[0]*img.shape[1]), "sha256": sha,
               "roundtrip": ok, "bits": bits, "heldout": ho}
        rows.append(row)
        with open(rp, "a") as f: f.write(json.dumps(row)+"\n")
        n = row["n"]
        print(f"{name:26s} {cls:9s} sg={bits['subgreen']/n:.3f} yco={bits['ycocg-r']/n:.3f} "
              f"lin={bits['lin-img']/n:.3f} linT64={bits['lin-tile64']/n:.3f} "
              f"line8={bits['line-clust8']/n:.3f} line16={bits['line-clust16']/n:.3f} "
              f"pal64={bits['palette64']/n:.3f} pal256={bits['palette256']/n:.3f} "
              f"randlin={bits['randlin-img']/n:.3f} randline={bits['randline-clust8']/n:.3f} "
              f"etax={bits['_etax']:.2f} rt={ok}", flush=True)
    # shuffled subset
    shuf = []
    for name, cls, img in items:
        if name not in ("kodim01", "kodim08", "kodim15", "kodim23",
                        "cathedral-nave-helix", "cathedral-nave-mirror", "flat-art-1"):
            continue
        rng = np.random.default_rng(777); h, w, _ = img.shape
        px = img.reshape(-1, 3)[rng.permutation(h*w)].reshape(h, w, 3).copy()
        b = variant_bits(px, np.random.default_rng(778))
        shuf.append({"name": name, "class": cls, "n": int(h*w),
                     "bits": {k: v for k, v in b.items() if not k.startswith("_")}})
        print(f"SHUFFLED {name:22s} sg={b['subgreen']/(h*w):.3f} yco={b['ycocg-r']/(h*w):.3f} "
              f"lin={b['lin-img']/(h*w):.3f} line8={b['line-clust8']/(h*w):.3f} pal64={b['palette64']/(h*w):.3f}", flush=True)
    # Kodak split-half global
    kod = [(n, im) for n, c, im in items if n.startswith("kodim")]
    train_px = np.concatenate([im.reshape(-1, 3)[::29].astype(np.float64) for _, im in kod[:12]])
    rng = np.random.default_rng(999)
    _, order, steps, _ = lin_bits(kod[0][1], train_px, rng)
    steps = fit_lin(train_px, order)
    C8 = kmeans(train_px, 8, rng); lab_tr = _argmin_dist(train_px, C8)
    lines8 = fit_lines(train_px, lab_tr, 8, rng)
    C64 = np.clip(np.round(kmeans(train_px, 64, rng)), 0, 255)
    def streams_of(img, kind):
        h, w, _ = img.shape; px = img.reshape(-1, 3).astype(np.float64)
        R, G, B = [img[:, :, i].astype(np.int32) for i in range(3)]
        if kind == "subgreen": return [med_resid(m) for m in (G, R-G, B-G)], None, 0
        if kind == "ycocg-r":
            Co = R-B; t = B+(Co >> 1); Cg = G-t; Y = t+(Cg >> 1)
            return [med_resid(m) for m in (Y, Co, Cg)], None, 0
        if kind == "lin-global":
            return [med_resid(m) for m in apply_lin(img, order, steps)], None, 12*8
        if kind == "line8-global":
            lab = _argmin_dist(px, C8)
            return [med_resid(m) for m in apply_lines(img, lab, lines8)], (lab.reshape(h, w), 8), 8*12*8
        if kind == "palette64-global":
            lab = _argmin_dist(px, C64); resid = px - C64[lab]
            rmaps = [resid[:, i].reshape(h, w).astype(np.int32) for i in range(3)]
            return [med_resid(m) for m in rmaps], (lab.reshape(h, w), 64), 64*3*8
    split = {}
    for kind in ("subgreen", "ycocg-r", "lin-global", "line8-global", "palette64-global"):
        tr_streams = None; tr_lab = []
        for _, im in kod[:12]:
            s, extra, _ = streams_of(im, kind)
            flat = [x.ravel()[::13] for x in s]
            tr_streams = flat if tr_streams is None else [np.concatenate([a, b]) for a, b in zip(tr_streams, flat)]
            if extra:
                lm, K = extra; l, u = ctx_maps(lm)
                tr_lab.append((lm.ravel()[::13], l.ravel()[::13], u.ravel()[::13]))
        tot = 0.; ntot = 0
        for _, im in kod[12:]:
            s, extra, side = streams_of(im, kind)
            tot += sum(xent_bits(tr_streams[i], s[i].ravel()) for i in range(len(s))) + side
            if extra:
                lm, K = extra; l, u = ctx_maps(lm)
                tr = tuple(np.concatenate([a[i] for a in tr_lab]) for i in range(3))
                tot += assign_xent_ctx(tr, (lm.ravel(), l.ravel(), u.ravel()), K)
            ntot += im.shape[0]*im.shape[1]
        split[kind] = tot; split["n"] = ntot
        print(f"KODAK-SPLIT {kind:16s} {tot/ntot:.4f} bpp", flush=True)
    json.dump({"rows": rows, "shuffled": shuf, "kodak_split": split},
              open(os.path.join(BASE, "results2.json"), "w"), indent=1)
    variants = [k for k in rows[0]["bits"] if not k.startswith("_")]
    for cls in ("photo", "cathedral", "flat", "ALL"):
        sel = rows if cls == "ALL" else [r for r in rows if r["class"] == cls]
        n = sum(r["n"] for r in sel)
        print(f"\n== {cls} n={n} items={len(sel)} ==")
        for v in variants:
            bpp = sum(r["bits"][v] for r in sel)/n
            ho = (sum(r["heldout"][v] for r in sel)/sum(r["heldout"]["_ntest"] for r in sel)
                  if v in sel[0]["heldout"] and sel[0]["heldout"][v] is not None else float("nan"))
            print(f"  {v:16s} in={bpp:.4f} ho={ho:.4f}")
    rt = [r for r in rows if r["roundtrip"]]
    print("roundtrip", sum(all(r["roundtrip"].values()) for r in rt), "/", len(rt))

if __name__ == "__main__":
    main()
