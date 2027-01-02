#!/usr/bin/env python3
"""Fund3 D4 orbit pooling falsify. See PRECOMMIT.md (frozen before numbers).
Online prequential bits computed in exact count-only Gamma form:
sum_i -log p(s_i|ctx_i) depends only on per-image (ctx,sym) counts, not
order: bits=[sum_c lnGamma(Nc+beta)-lnGamma(beta)
 - sum_{c,s} lnGamma(n_cs+alpha_s)-lnGamma(alpha_s)]/ln2. Asserted vs
brute-force sequential on a small case below."""
import hashlib, json, os
from collections import defaultdict
import numpy as np
from scipy.special import gammaln

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "..", "work-heldout", "corpus")
MANIFEST = os.path.join(HERE, "..", "work-heldout", "manifest.jsonl")
BETA = 16.0
THR = np.array([1, 2, 3, 5, 8, 13, 21, 34, 55, 89])
_g = np.arange(-255, 256)
def make_lut(edges):
    return (np.sign(_g) * np.searchsorted(np.array(edges), np.abs(_g),
            side="right")).astype(np.int32)
QLUT = make_lut(THR)
COARSE = {"unpooled81": [1, 3, 8, 21], "unpooled49": [1, 4, 13]}
CLUT = {m: make_lut(e) for m, e in COARSE.items()}

cells = [(x, y) for x in range(-10, 11) for y in range(-10, 11)]
def compact(keys):
    uniq = {k: i for i, k in enumerate(sorted(set(keys)))}
    return np.array([uniq[k] for k in keys], dtype=np.int32), len(uniq)
def octant(x, y):
    if x == 0 and y == 0: return 8
    return (0 if x >= 0 else 4) + (0 if y >= 0 else 2) + (0 if abs(x) >= abs(y) else 1)
MAPS = {}
MAPS["d4"], n_d4 = compact([(max(abs(x), abs(y)), min(abs(x), abs(y))) for x, y in cells])
MAPS["unpooled441"] = np.arange(441, dtype=np.int32)
MAPS["orientation81"], _ = compact([(max(abs(x), abs(y)), octant(x, y)) for x, y in cells])
MAPS["transpose231"], _ = compact([(min(x, y), max(x, y)) for x, y in cells])
MAPS["octant9"], _ = compact([octant(x, y) for x, y in cells])
MAPS["global1"] = np.zeros(441, dtype=np.int32)
orbit_sizes = sorted(np.bincount(MAPS["d4"]).tolist(), reverse=True)
assert sum(orbit_sizes) == 441 and len(orbit_sizes) == n_d4 == 66
for seed in range(8):
    rng = np.random.default_rng(20270102 + seed)
    perm = rng.permutation(441); m = np.empty(441, dtype=np.int32); pos = 0
    for gi, sz in enumerate(orbit_sizes):
        m[perm[pos:pos + sz]] = gi; pos += sz
    MAPS[f"random{seed}"] = m
MODELS = ["d4", "unpooled441", "unpooled81", "unpooled49", "orientation81",
          "transpose231", "octant9", "global1"] + [f"random{i}" for i in range(8)]
NCTX = {m: (int(MAPS[m].max()) + 1 if m in MAPS else (2 * len(COARSE[m]) + 1) ** 2)
        for m in MODELS}
# grouping helpers: sort base cells by group, reduceat boundaries
GROUP = {}
for m, mp in MAPS.items():
    order = np.argsort(mp, kind="stable")
    starts = np.searchsorted(mp[order], np.arange(NCTX[m]))
    GROUP[m] = (order, starts)
def group_counts(base_table, m):
    order, starts = GROUP[m]
    return np.add.reduceat(base_table[order], starts, axis=0)

author = {}
for line in open(MANIFEST):
    d = json.loads(line)
    if d["cls"] == "photo" and d["split"] == "dev":
        author[d["id"]] = d.get("author_profile", d["id"])
train_files, eval_files = [], []
for fn in sorted(os.listdir(CORPUS)):
    if "-dev-" not in fn or not fn.endswith(".rgba"): continue
    stem = fn[:-5]; cls = stem.rsplit("-dev-", 1)[0]; idx = int(stem.rsplit("-", 1)[1])
    if cls == "photo":
        is_eval = int(hashlib.md5(author[stem].encode()).hexdigest(), 16) % 3 == 0
    else:
        is_eval = idx % 3 == 2
    (eval_files if is_eval else train_files).append((cls, stem))
assert not ({author[s] for c, s in train_files if c == "photo"} &
            {author[s] for c, s in eval_files if c == "photo"})
print(f"train {len(train_files)} eval {len(eval_files)}", flush=True)

def extract(stem):
    img = np.fromfile(os.path.join(CORPUS, stem + ".rgba"), dtype=np.uint8)
    img = img.reshape(256, 256, 4)[:, :, :3].astype(np.int32)
    v = img[1:, 1:255]
    W, N, NW = img[1:, 0:254], img[0:255, 1:255], img[0:255, 0:254]
    pred = np.clip(W + N - NW, np.minimum(W, N), np.maximum(W, N))  # MED
    r = v - pred
    gx, gy = N - NW, W - NW
    qx, qy = QLUT[gx + 255], QLUT[gy + 255]
    dom = np.where(np.abs(qx) >= np.abs(qy), qx, qy)
    sgn = np.where(dom == 0, 1, np.sign(dom))
    s = sgn * r
    assert np.array_equal(sgn * s, r)
    base = ((qx + 10) * 21 + (qy + 10)).reshape(-1)
    coarse = {}
    for m, e in COARSE.items():
        mm = len(e)
        coarse[m] = ((CLUT[m][gx + 255] + mm) * (2 * mm + 1) +
                     (CLUT[m][gy + 255] + mm)).reshape(-1)
    return base, coarse, s.reshape(-1), v.astype(np.uint8), (pred + sgn * s).astype(np.uint8)

# train aggregates
base_train = np.zeros((441, 511), dtype=np.int64)
coarse_train = {m: np.zeros((NCTX[m], 511), dtype=np.int64) for m in COARSE}
n_train = 0
for cls, stem in train_files:
    base, coarse, s, _, _ = extract(stem); si = s + 255; n_train += len(s)
    base_train += np.bincount(base * 511 + si, minlength=441 * 511).reshape(441, 511)
    for m in COARSE:
        coarse_train[m] += np.bincount(coarse[m] * 511 + si,
                                        minlength=NCTX[m] * 511).reshape(NCTX[m], 511)
global_s = base_train.sum(axis=0)
Pg = (global_s + 0.5) / (global_s.sum() + 0.5 * 511)
alpha = BETA * Pg
train_table = {m: (group_counts(base_train, m) if m in MAPS else coarse_train[m])
               for m in MODELS}
# static log-prob tables (bits) per model
static_logp = {}
for m in MODELS:
    tc = train_table[m]
    static_logp[m] = -np.log2((tc + alpha[None, :]) /
                               (tc.sum(axis=1, keepdims=True) + BETA))

def online_bits_from_counts(tab):
    Nc = tab.sum(axis=1)
    den = (gammaln(Nc + BETA) - gammaln(BETA)).sum()
    num = (gammaln(tab + alpha[None, :]) - gammaln(alpha)[None, :]).sum()
    return float((den - num) / np.log(2))

# brute-force check of Gamma form on a small case
rng = np.random.default_rng(0)
c = rng.integers(0, 5, 500); si = rng.integers(0, 511, 500)
cnt = np.zeros((5, 511)); bits = 0.0
for ci, s_ in zip(c, si):
    bits += -np.log2((cnt[ci, s_] + alpha[s_]) / (cnt[ci].sum() + BETA)); cnt[ci, s_] += 1
tab = np.bincount(c * 511 + si, minlength=5 * 511).reshape(5, 511)
assert abs(bits - online_bits_from_counts(tab)) < 1e-6, (bits, online_bits_from_counts(tab))
print("gamma-form check ok", flush=True)

res = {m: {"online": 0.0, "online_by_class": defaultdict(float)} for m in MODELS}
eval_base_by_class = defaultdict(lambda: np.zeros((441, 511), dtype=np.int64))
eval_coarse_by_class = {m: defaultdict(lambda n=NCTX[m]: np.zeros((n, 511), dtype=np.int64))
                        for m in COARSE}
n_by_class = defaultdict(int); n_eval = 0
sha_o, sha_r, sha_s = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
for cls, stem in eval_files:
    base, coarse, s, v, recon = extract(stem); si = s + 255
    n_eval += len(s); n_by_class[cls] += len(s)
    sha_o.update(v.tobytes()); sha_r.update(recon.tobytes())
    sha_s.update(s.astype("<i2").tobytes())
    bt = np.bincount(base * 511 + si, minlength=441 * 511).reshape(441, 511)
    eval_base_by_class[cls] += bt
    ct = {}
    for m in COARSE:
        ct[m] = np.bincount(coarse[m] * 511 + si,
                            minlength=NCTX[m] * 511).reshape(NCTX[m], 511)
        eval_coarse_by_class[m][cls] += ct[m]
    for m in MODELS:
        tab = group_counts(bt, m) if m in MAPS else ct[m]
        ob = online_bits_from_counts(tab)
        res[m]["online"] += ob; res[m]["online_by_class"][cls] += ob

out = {"n_train_imgs": len(train_files), "n_eval_imgs": len(eval_files),
       "n_train_samples": int(n_train), "n_eval_samples": int(n_eval),
       "n_by_class": dict(n_by_class), "beta": BETA,
       "orbit_size_hist": {str(k): orbit_sizes.count(k) for k in sorted(set(orbit_sizes))},
       "sha256_eval_interior_rgb": sha_o.hexdigest(),
       "sha256_reconstructed_rgb": sha_r.hexdigest(),
       "sha256_eval_symbol_stream_i16": sha_s.hexdigest(), "models": {}}
for m in MODELS:
    static_by_class = {}
    for cls in sorted(n_by_class):
        if m in MAPS:
            tab = group_counts(eval_base_by_class[cls], m)
        else:
            tab = eval_coarse_by_class[m][cls]
        static_by_class[cls] = float((tab * static_logp[m]).sum() / n_by_class[cls])
    out["models"][m] = {
        "contexts": NCTX[m], "table_entries_ctx_x_511": NCTX[m] * 511,
        "online_bps": res[m]["online"] / n_eval,
        "static_bps": sum(static_by_class[c] * n_by_class[c] for c in n_by_class) / n_eval,
        "online_bps_by_class": {c: res[m]["online_by_class"][c] / n_by_class[c]
                                for c in sorted(n_by_class)},
        "static_bps_by_class": static_by_class}
rnd = [out["models"][f"random{i}"]["online_bps"] for i in range(8)]
out["random_online_mean"] = float(np.mean(rnd))
out["random_online_max"] = float(np.max(rnd))
out["random_online_min"] = float(np.min(rnd))
out["random_static_mean"] = float(np.mean(
    [out["models"][f"random{i}"]["static_bps"] for i in range(8)]))
json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1)
for m in MODELS:
    d = out["models"][m]
    print(f"{m:16s} ctx={d['contexts']:4d} online={d['online_bps']:.6f} "
          f"static={d['static_bps']:.6f} photo_online={d['online_bps_by_class']['photo']:.6f}")
print(f"random online mean={out['random_online_mean']:.6f} min={out['random_online_min']:.6f} "
      f"max={out['random_online_max']:.6f} static_mean={out['random_static_mean']:.6f}")
print("sha orig==recon:", sha_o.hexdigest() == sha_r.hexdigest(), sha_o.hexdigest())
print("eval by class:", dict(n_by_class))
