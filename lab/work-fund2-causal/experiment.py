#!/usr/bin/env python3
"""HoloPress fund2: causal states (epsilon-machine clustering) falsify lane.
G channel, MED predictor, residual coding. Train/held-out split by image.
See GATE.md (pre-committed)."""
import os, json, hashlib, time, math
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import numpy as np
from PIL import Image
from scipy.special import gammaln

ROOT = os.path.expanduser("~/workspace/holopress")
OUT = os.path.join(ROOT, "work-fund2-causal")
TILE = 768
ALPHA = 32.0          # Dirichlet prior pseudo-count, centred on train marginal
SEED = 20270101
rng = np.random.default_rng(SEED)

TRAIN = [("photo-phone-1", "corpus-drive/photo-phone-1.jpg"),
         ("photo-phone-2", "corpus-drive/photo-phone-2.jpg"),
         ("photo-cover-1", "corpus-drive/photo-cover-1.jpg"),
         ("flat-art-1",    "corpus-drive/flat-art-1.png"),
         ("flat-logo-3",   "corpus-drive/flat-logo-3.png"),
         ("alpha-x2",      "corpus/alpha-x2.png")]
HELD = [("photo-phone-3", "corpus-drive/photo-phone-3.jpg"),
        ("photo-phone-4", "corpus-drive/photo-phone-4.jpg"),
        ("photo-png-1",   "corpus-drive/photo-png-1.png"),
        ("screenshot-1",  "corpus-drive/screenshot-1.jpg"),
        ("flat-logo-alpha-2", "corpus-drive/flat-logo-alpha-2.png"),
        ("alpha-x1",      "corpus/alpha-x1.png")]

def load_tile(path):
    im = Image.open(os.path.join(ROOT, path)).convert("RGB")
    w, h = im.size
    x0, y0 = (w - TILE) // 2, (h - TILE) // 2
    return np.asarray(im.crop((x0, y0, x0 + TILE, y0 + TILE)))[:, :, 1].copy()  # G

def features(g):
    """Valid y>=2, 2<=x<=w-2. Returns dict of flat arrays + residual."""
    gi = g.astype(np.int16)
    x  = gi[2:, 2:-1]
    W  = gi[2:, 1:-2]; N = gi[1:-1, 2:-1]; NW = gi[1:-1, 1:-2]; NE = gi[1:-1, 3:]
    lo = np.minimum(W, N); hi = np.maximum(W, N)
    pred = np.where(NW >= hi, lo, np.where(NW <= lo, hi, W + N - NW))
    r = (x - pred).astype(np.int16)
    # residual field aligned to full tile for rW/rN (only valid region used)
    rf = np.zeros_like(gi); rf[2:, 2:-1] = r
    return dict(r=r.ravel(), d1=(W - NW).ravel(), d2=(N - NW).ravel(),
                d3=(NE - N).ravel(), rW=rf[2:, 1:-2].ravel(), rN=rf[1:-1, 2:-1].ravel())

def quant(v, T):
    """Symmetric log quantizer: level in [-len(T), len(T)], 0-bin = {0} if T[0]==1."""
    k = np.searchsorted(np.asarray(T), np.abs(v.astype(np.int32)), side="right")
    return (np.sign(v) * k).astype(np.int32)

def hist_id(levels, sizes):
    hid = np.zeros(len(levels[0]), dtype=np.int64)
    for lv, s in zip(levels, sizes):
        hid = hid * s + (lv + s // 2)
    return hid

# residual -> coarse bin for clustering (35 bins)
BIN_EDGES = [1,2,3,5,8,13,21,34,55]  # |r| thresholds, 19 bins
def res_bin(r):
    k = np.searchsorted(np.asarray(BIN_EDGES), np.abs(r.astype(np.int32)), side="right")
    return (np.sign(r) * k + 9).astype(np.int64)   # 0..18, 9 == r=0
NB = 19

def load_set(spec):
    per = []
    for name, path in spec:
        g = load_tile(path)
        f = features(g); f["name"] = name; f["g"] = g
        per.append(f)
    return per

def cat(per, key):
    return np.concatenate([p[key] for p in per])

# ---------- model evaluation ----------
class Coder:
    """State-conditional exact-residual distributions from train counts."""
    def __init__(self, state_counts, marginal_p):
        # state_counts: (K,511) train counts; extra last row = marginal fallback
        self.K = state_counts.shape[0]
        n = state_counts.sum(1, keepdims=True)
        self.p = (state_counts + ALPHA * marginal_p[None, :]) / (n + ALPHA)
        self.logp = np.log2(self.p)
        self.n = n.ravel()
    def bits(self, state, sym):
        return -self.logp[state, sym]

def eval_model(name, assign, H_nom, train_hid, train_sym, held_per, held_hids, marginal_p, table_charge=True):
    """assign: (H_nom,) state id or -1 unseen -> marginal row. Returns dict."""
    K = int(assign.max()) + 1
    # train state counts
    st_train = assign[train_hid]
    assert (st_train >= 0).all()
    sc = np.zeros((K + 1, 511), dtype=np.float64)
    np.add.at(sc, (st_train, train_sym), 1.0)
    coder = Coder(sc, marginal_p)
    per_img, tot_bits, tot_n, unseen, tot_adapt = [], 0.0, 0, 0, 0.0
    prior = sc + ALPHA * marginal_p[None, :]          # (K+1,511) Dirichlet prior
    prior_A = prior.sum(1)
    for p, hid in zip(held_per, held_hids):
        st = assign[hid]
        unseen += int((st < 0).sum())
        st = np.where(st < 0, K, st)
        sym = p["r"].astype(np.int64) + 255
        b = float(coder.bits(st, sym).sum())
        # exact sequential-adaptive (Polya/Dirichlet-multinomial) bits, prior reset per image
        c = np.bincount(st * 511 + sym, minlength=(K + 1) * 511).reshape(K + 1, 511)
        Ns = c.sum(1)
        logP = float((gammaln(prior_A) - gammaln(prior_A + Ns)).sum())
        nz = c > 0
        logP += float((gammaln(prior[nz] + c[nz]) - gammaln(prior[nz])).sum())
        b_adapt = -logP / math.log(2)
        per_img.append(dict(name=p["name"], bits=b, bits_adapt=b_adapt, n=int(len(hid)),
                            bpp=b / len(hid), bpp_adapt=b_adapt / len(hid)))
        tot_bits += b; tot_n += len(hid); tot_adapt += b_adapt
    occ_states = int((coder.n[:K] > 0).sum())
    # assignment MDL: raw + entropy-coded (over nominal histories)
    a = assign.copy(); a[a < 0] = K  # unseen marker is part of table
    _, cnts = np.unique(a, return_counts=True)
    pa = cnts / cnts.sum()
    assign_entropy_bits = float(-(pa * np.log2(pa)).sum() * H_nom)
    charge = assign_entropy_bits if table_charge else 0.0
    return dict(name=name, K_nominal=K, K_occupied=occ_states, bits=tot_bits, n=tot_n,
                bpp=tot_bits / tot_n, bpp_adapt=tot_adapt / tot_n, bits_adapt=tot_adapt,
                per_image=per_img, unseen_frac=unseen / tot_n,
                assign_raw_bits=float(H_nom * math.log2(K + 1)),
                assign_entropy_bits=assign_entropy_bits, table_charged=table_charge,
                net_bpp_table_once=(tot_bits + charge) / tot_n,
                net_adapt_bpp_table_once=(tot_adapt + charge) / tot_n,
                net_bpp_table_per_image=(tot_bits + charge * len(held_per)) / tot_n)

def std_assign(H_nom, fine_levels_list, fine_sizes, std_of_level):
    """Assignment for every nominal fine history = its standard context.
    std_of_level[i]: array mapping fine level index -> standard level index."""
    grids = np.indices(fine_sizes).reshape(len(fine_sizes), -1)  # (F,H)
    sid = np.zeros(H_nom, dtype=np.int64)
    for i, m in enumerate(std_of_level):
        sid = sid * (int(m.max()) + 1) + m[grids[i]]
    return sid

# ---------- greedy state merging (epsilon-machine style) ----------
def greedy_merge(bin_counts, targets):
    """bin_counts: (H_occ,NB) float. Merge min cross-entropy increase.
    Returns {K: assignment over occupied histories}."""
    H = bin_counts.shape[0]
    counts = bin_counts.astype(np.float32).copy()
    n = counts.sum(1)
    active = np.ones(H, bool)
    members = [[i] for i in range(H)]
    def f(c, nn):  # n*H(p) for rows
        with np.errstate(divide="ignore", invalid="ignore"):
            clc = np.where(c > 0, c * np.log(np.where(c > 0, c, 1)), 0.0).sum(1)
        return nn * np.log(np.maximum(nn, 1)) - clc
    fself = f(counts, n)
    def delta_vs(i):
        c = counts + counts[i][None, :]; nn = n + n[i]
        d = f(c, nn) - fself - fself[i]
        d[~active] = np.inf; d[i] = np.inf
        return d
    best = np.full(H, -1, dtype=np.int64); bestd = np.full(H, np.inf)
    for i in range(H):                      # initial best partners
        d = delta_vs(i); j = int(np.argmin(d)); best[i], bestd[i] = j, d[j]
    snaps = {}
    nact = H
    def snapshot(K):
        a = np.empty(H, dtype=np.int64); sid = 0
        for i in range(H):
            if active[i]:
                for m in members[i]: a[m] = sid
                sid += 1
        snaps[K] = a
    if nact in targets: snapshot(nact)
    t0 = time.time()
    while nact > min(targets):
        cand = np.where(active, bestd, np.inf)
        i = int(np.argmin(cand)); j = int(best[i])
        assert active[j] and j != i
        # merge j into i
        counts[i] += counts[j]; n[i] += n[j]; fself[i] = f(counts[i:i+1], n[i:i+1])[0]
        members[i].extend(members[j]); members[j] = []
        active[j] = False; nact -= 1
        # update: deltas to merged cluster for all; recompute orphans
        d = delta_vs(i)
        better = active & (d < bestd); better[i] = False
        best[better] = i; bestd[better] = d[better]
        jj = int(np.argmin(d)); best[i], bestd[i] = jj, d[jj]
        upd = np.where(active & (best == i))[0]
        upd = upd[upd != i]
        bestd[upd] = d[upd]           # exact new delta to merged cluster (approx: may miss a now-better partner)
        orphans = np.where(active & (best == j))[0]
        for o in orphans:
            do = delta_vs(int(o)); jo = int(np.argmin(do))
            best[o], bestd[o] = jo, do[jo]
        if nact in targets:
            snapshot(nact)
            print(f"  greedy snapshot K={nact} ({time.time()-t0:.1f}s)", flush=True)
    return snaps

# ---------- Lloyd distribution VQ ----------
def lloyd(bin_counts, init_assign, K, marginal_bin_p, iters=30):
    """Assign histories to state maximising train likelihood (bin alphabet)."""
    assign = init_assign.copy()
    prev = None
    for it in range(iters):
        sc = np.zeros((K, NB))
        np.add.at(sc, assign, bin_counts)
        n = sc.sum(1, keepdims=True)
        p = (sc + ALPHA * marginal_bin_p[None, :]) / (n + ALPHA)
        score = bin_counts.astype(np.float32) @ np.log(p).astype(np.float32).T  # (H,K)
        new = np.argmax(score, axis=1)
        # train bin-coding cost under new assignment (refit next iter approx)
        cost = -float(score[np.arange(len(assign)), new].sum()) / math.log(2)
        changed = int((new != assign).sum())
        assign = new
        print(f"  lloyd it{it} changed={changed} train_bin_bits={cost:.0f}", flush=True)
        if changed == 0: break
        prev = cost
    return assign

def main():
    t_start = time.time()
    train_per, held_per = load_set(TRAIN), load_set(HELD)
    tr_r, he_r = cat(train_per, "r"), cat(held_per, "r")
    tr_sym = tr_r.astype(np.int64) + 255
    marg_counts = np.bincount(tr_sym, minlength=511).astype(np.float64)
    marginal_p = (marg_counts + 0.5) / (marg_counts.sum() + 0.5 * 511)
    marginal_bin_p = np.bincount(res_bin(tr_r), minlength=NB).astype(np.float64)
    marginal_bin_p = (marginal_bin_p + 0.5) / (marginal_bin_p.sum() + 0.5 * NB)
    results = dict(meta=dict(tile=TILE, alpha=ALPHA, seed=SEED,
                             train=[p["name"] for p in train_per],
                             held=[p["name"] for p in held_per],
                             n_train=int(len(tr_r)), n_held=int(len(he_r))),
                   models=[])
    def record(m):
        results["models"].append(m)
        print(f"{m['name']:34s} K={m['K_nominal']:5d} occ={m['K_occupied']:5d} "
              f"bpp={m['bpp']:.5f} adapt={m['bpp_adapt']:.5f} net1={m['net_bpp_table_once']:.5f} "
              f"netImg={m['net_bpp_table_per_image']:.5f} unseen={m['unseen_frac']*100:.3f}% "
              f"assignEnt={m['assign_entropy_bits']/8:.0f}B", flush=True)
        return m

    # marginal
    record(eval_model("marginal K=1", np.zeros(1, dtype=np.int64), 1,
                      np.zeros(len(tr_r), dtype=np.int64), tr_sym, held_per,
                      [np.zeros(len(p["r"]), dtype=np.int64) for p in held_per], marginal_p, table_charge=False))

    # ===== GRAD family: fine 17^3 histories, standard 5/7/9/11^3 =====
    FINE_T = [1,2,4,7,12,20]; L = 2*len(FINE_T)+1  # 13
    def grad_hids(per):
        return [hist_id([quant(p[k], FINE_T) for k in ("d1","d2","d3")], [L]*3) for p in per]
    tr_hid = np.concatenate(grad_hids(train_per)); he_hids = grad_hids(held_per)
    H_nom = L**3
    occ = np.zeros(H_nom, bool); occ[np.unique(tr_hid)] = True
    occ_idx = np.where(occ)[0]
    print(f"GRAD H_nom={H_nom} H_occ={len(occ_idx)} train={len(tr_r)} held={len(he_r)}", flush=True)
    # bin counts per occupied history
    pos = -np.ones(H_nom, dtype=np.int64); pos[occ_idx] = np.arange(len(occ_idx))
    bin_counts = np.zeros((len(occ_idx), NB))
    np.add.at(bin_counts, (pos[tr_hid], res_bin(tr_r)), 1.0)

    std_specs = {27:[3], 125:[1,6], 343:[1,4,12], 729:[1,3,8,20], 1331:[1,2,4,8,16]}  # 729 thresholds adjusted: 21 unrepresentable in fine top bin
    # fine level representative |v| lower bound, for mapping to standard level
    rep = np.array([0]+FINE_T, dtype=np.int64)  # k=0..6 -> min |v|
    grad_std = {}
    for K, T in std_specs.items():
        kstd = np.searchsorted(np.asarray(T), rep, side="right")  # per |k|
        # fine level index 0..16 -> signed k -> standard index
        m = np.array([ (len(T) - kstd[abs(i-6)]) if i < 6 else (len(T) + kstd[i-6])
                       for i in range(L)], dtype=np.int64)
        a_std = std_assign(H_nom, None, [L]*3, [m]*3)
        if K == 343: grad_std_assign343 = a_std
        if K == 125: grad_std_assign125 = a_std
        grad_std[K] = record(eval_model(f"GRAD standard K={K}", a_std, H_nom,
                                        tr_hid, tr_sym, held_per, he_hids, marginal_p, table_charge=False))

    print("GRAD greedy merging...", flush=True)
    snaps = greedy_merge(bin_counts, targets=set(std_specs) | {64})  # 64 exploratory
    grad_causal = {}
    for K in sorted(snaps):
        a = -np.ones(H_nom, dtype=np.int64); a[occ_idx] = snaps[K]
        grad_causal[K] = record(eval_model(f"GRAD causal-greedy K={K}", a, H_nom,
                                           tr_hid, tr_sym, held_per, he_hids, marginal_p))
    # GRAD lloyd secondary (init standard K=343)
    print("GRAD lloyd K=343...", flush=True)
    a_ll = lloyd(bin_counts, grad_std_assign343[occ_idx], 343, marginal_bin_p)
    a = -np.ones(H_nom, dtype=np.int64); a[occ_idx] = a_ll
    record(eval_model("GRAD causal-lloyd K=343", a, H_nom,
                      tr_hid, tr_sym, held_per, he_hids, marginal_p))
    print("GRAD lloyd K=125 (exploratory)...", flush=True)
    a_ll125 = lloyd(bin_counts, grad_std_assign125[occ_idx], 125, marginal_bin_p)
    a = -np.ones(H_nom, dtype=np.int64); a[occ_idx] = a_ll125
    record(eval_model("GRAD causal-lloyd K=125 expl", a, H_nom,
                      tr_hid, tr_sym, held_per, he_hids, marginal_p))
    np.savez(os.path.join(OUT, "assignments.npz"),
             occ_idx=occ_idx, grad_lloyd343=a_ll, grad_lloyd125=a_ll125,
             **{f"grad_greedy{K}": v for K, v in snaps.items()})
    # unclustered fine
    a = -np.ones(H_nom, dtype=np.int64); a[occ_idx] = np.arange(len(occ_idx))
    record(eval_model(f"GRAD fine unclustered H={len(occ_idx)}", a, H_nom,
                      tr_hid, tr_sym, held_per, he_hids, marginal_p, table_charge=False))
    # random assignment K=343, 3 seeds
    for s in range(3):
        r2 = np.random.default_rng(SEED + s)
        a = -np.ones(H_nom, dtype=np.int64); a[occ_idx] = r2.integers(0, 343, len(occ_idx))
        record(eval_model(f"GRAD random K=343 seed{s}", a, H_nom,
                          tr_hid, tr_sym, held_per, he_hids, marginal_p))
    # shuffled-history train: permute residuals vs histories, same greedy to K=343
    print("GRAD shuffled greedy...", flush=True)
    perm = rng.permutation(len(tr_r))
    sh_counts = np.zeros_like(bin_counts)
    np.add.at(sh_counts, (pos[tr_hid], res_bin(tr_r[perm])), 1.0)
    sh_snaps = greedy_merge(sh_counts, targets={343})
    a = -np.ones(H_nom, dtype=np.int64); a[occ_idx] = sh_snaps[343]
    # state distributions must come from shuffled train too:
    record(eval_model("GRAD shuffled-history K=343", a, H_nom,
                      tr_hid, tr_sym[perm], held_per, he_hids, marginal_p))

    # ===== RICH family: grad 7^3 x prev-res 5x5 fine; standard 5^3x3x3=1125 =====
    GT, RT = [1,4,12], [1,4]           # fine: 7,7,7,5,5
    sizes = [7,7,7,5,5]; H_nom_r = int(np.prod(sizes))
    def rich_hids(per):
        return [hist_id([quant(p["d1"],GT), quant(p["d2"],GT), quant(p["d3"],GT),
                         quant(p["rW"],RT), quant(p["rN"],RT)], sizes) for p in per]
    tr_hid_r = np.concatenate(rich_hids(train_per)); he_hids_r = rich_hids(held_per)
    occ_r = np.zeros(H_nom_r, bool); occ_r[np.unique(tr_hid_r)] = True
    occ_r_idx = np.where(occ_r)[0]
    print(f"RICH H_nom={H_nom_r} H_occ={len(occ_r_idx)}", flush=True)
    pos_r = -np.ones(H_nom_r, dtype=np.int64); pos_r[occ_r_idx] = np.arange(len(occ_r_idx))
    bin_counts_r = np.zeros((len(occ_r_idx), NB))
    np.add.at(bin_counts_r, (pos_r[tr_hid_r], res_bin(tr_r)), 1.0)
    # standard mapping: grad fine k(0..3,rep 0,1,4,12) -> std T=[1,12] k:0,1,1,2 ; res fine k(rep0,1,4)->std T=[4]:0,0,1
    def level_map(rep_abs, Tstd, Lfine):
        ks = np.searchsorted(np.asarray(Tstd), np.asarray(rep_abs), side="right")
        half = Lfine // 2
        return np.array([(len(Tstd)-ks[abs(i-half)]) if i < half else (len(Tstd)+ks[i-half])
                         for i in range(Lfine)], dtype=np.int64)
    mg = level_map([0,1,4,12], [1,12], 7)
    mr = level_map([0,1,4], [4], 5)
    a_std_r = std_assign(H_nom_r, None, sizes, [mg,mg,mg,mr,mr])
    rich_std = record(eval_model("RICH standard K=1125", a_std_r, H_nom_r,
                                 tr_hid_r, tr_sym, held_per, he_hids_r, marginal_p, table_charge=False))
    print("RICH lloyd from standard init...", flush=True)
    init = a_std_r[occ_r_idx]
    a_lloyd_occ = lloyd(bin_counts_r, init, 1125, marginal_bin_p)
    a = -np.ones(H_nom_r, dtype=np.int64); a[occ_r_idx] = a_lloyd_occ
    rich_causal = record(eval_model("RICH causal-lloyd K=1125", a, H_nom_r,
                                    tr_hid_r, tr_sym, held_per, he_hids_r, marginal_p))
    # rich random + shuffled (lloyd on shuffled counts, init standard)
    r2 = np.random.default_rng(SEED)
    a = -np.ones(H_nom_r, dtype=np.int64); a[occ_r_idx] = r2.integers(0, 1125, len(occ_r_idx))
    record(eval_model("RICH random K=1125", a, H_nom_r, tr_hid_r, tr_sym,
                      held_per, he_hids_r, marginal_p))
    sh_counts_r = np.zeros_like(bin_counts_r)
    np.add.at(sh_counts_r, (pos_r[tr_hid_r], res_bin(tr_r[perm])), 1.0)
    print("RICH shuffled lloyd...", flush=True)
    a_sh_occ = lloyd(sh_counts_r, init, 1125, marginal_bin_p, iters=15)
    a = -np.ones(H_nom_r, dtype=np.int64); a[occ_r_idx] = a_sh_occ
    record(eval_model("RICH shuffled-history K=1125", a, H_nom_r,
                      tr_hid_r, tr_sym[perm], held_per, he_hids_r, marginal_p))
    a = -np.ones(H_nom_r, dtype=np.int64); a[occ_r_idx] = np.arange(len(occ_r_idx))
    record(eval_model(f"RICH fine unclustered H={len(occ_r_idx)}", a, H_nom_r,
                      tr_hid_r, tr_sym, held_per, he_hids_r, marginal_p, table_charge=False))

    # ===== range-coder roundtrip: GRAD causal-greedy K=343 on held tile 0 =====
    print("range coder roundtrip...", flush=True)
    a343 = -np.ones(H_nom, dtype=np.int64); a343[occ_idx] = snaps[343]
    st_train = a343[tr_hid]
    sc = np.zeros((344, 511)); np.add.at(sc, (st_train, tr_sym), 1.0)
    coder = Coder(sc, marginal_p)
    rt = range_roundtrip(held_per[0], a343, L, FINE_T, coder)
    results["roundtrip"] = rt
    print(rt, flush=True)

    # break-even for primary comparisons
    def breakeven(causal, std):
        save_bpp = std["bpp"] - causal["bpp"]
        return dict(save_bpp=save_bpp,
                    rel_pct=100*save_bpp/std["bpp"],
                    breakeven_px=(causal["assign_entropy_bits"]/save_bpp if save_bpp > 0 else None),
                    wins=sum(1 for c, s in zip(causal["per_image"], std["per_image"])
                             if c["bpp"] < s["bpp"]))
    results["comparisons"] = {f"GRAD K={K}": breakeven(grad_causal[K], grad_std[K])
                              for K in sorted(grad_causal) if K in grad_std}
    results["comparisons"]["RICH K=1125"] = breakeven(rich_causal, rich_std)
    for k, v in results["comparisons"].items(): print(k, v, flush=True)
    results["meta"]["runtime_s"] = time.time() - t_start
    with open(os.path.join(OUT, "results.json"), "w") as fh:
        json.dump(results, fh, indent=1)
    print(f"done {results['meta']['runtime_s']:.1f}s -> results.json")

# ---------- integer range coder (Subbotin), quantized CDFs ----------
def quantize_cdf(p, TOT=1 << 15):
    freq = np.maximum(1, np.round(p * TOT)).astype(np.int64)
    while freq.sum() > TOT:
        i = int(np.argmax(freq)); freq[i] -= int(freq.sum() - TOT)
    while freq.sum() < TOT:
        i = int(np.argmax(p)); freq[i] += int(TOT - freq.sum())
    cdf = np.zeros(len(p) + 1, dtype=np.int64); np.cumsum(freq, out=cdf[1:])
    return cdf  # cdf[-1]==TOT

def range_roundtrip(per, assign, L, FINE_T, coder):
    g = per["g"]; h, w = g.shape
    # symbols/states in raster order over valid region
    hid = hist_id([quant(per[k], FINE_T) for k in ("d1","d2","d3")], [L]*3)
    st = assign[hid]; st = np.where(st < 0, coder.K - 1, st)
    sym = per["r"].astype(np.int64) + 255
    ideal_bits = float(coder.bits(st, sym).sum())
    cdfs = [quantize_cdf(coder.p[s]) for s in range(coder.K)]
    TOT = 1 << 15
    # encode
    low, rng_, cache, cache_len = 0, 0xFFFFFFFF, 0, 1
    out = bytearray()
    def shift_low():
        nonlocal low, cache, cache_len
        if low < 0xFF000000 or low >> 32:
            carry = low >> 32
            out.append((cache + carry) & 0xFF)
            for _ in range(cache_len - 1):
                out.append((0xFF + carry) & 0xFF)
            cache = (low >> 24) & 0xFF; cache_len = 0
        cache_len += 1
        low = (low << 8) & 0xFFFFFFFF
    for s_, y_ in zip(st.tolist(), sym.tolist()):
        cdf = cdfs[s_]
        rng_ //= TOT
        low += rng_ * int(cdf[y_])
        rng_ *= int(cdf[y_+1] - cdf[y_])
        while rng_ < 0x01000000:
            rng_ = (rng_ << 8) & 0xFFFFFFFF; shift_low()
    for _ in range(5): shift_low()
    coded = bytes(out)
    # decode causally: reconstruct G tile, predictor from reconstructed neighbours
    rec = np.zeros_like(g)
    rec[:2, :] = g[:2, :]; rec[:, :2] = g[:, :2]; rec[:, -1] = g[:, -1]  # border stored raw (not counted; same for any coder)
    code = int.from_bytes(coded[:4].ljust(4, b"\0"), "big"); rng_ = 0xFFFFFFFF; pos = 4
    idx = 0
    for yy in range(2, h):
        for xx in range(2, w - 1):
            W = int(rec[yy, xx-1]); N = int(rec[yy-1, xx]); NW = int(rec[yy-1, xx-1]); NE = int(rec[yy-1, xx+1])
            d1, d2, d3 = W - NW, N - NW, NE - N
            lv = [int(np.sign(v) * np.searchsorted(FINE_T, abs(v), side="right")) for v in (d1, d2, d3)]
            hid_ = ((lv[0] + L//2) * L + (lv[1] + L//2)) * L + (lv[2] + L//2)
            s_ = int(assign[hid_]); s_ = coder.K - 1 if s_ < 0 else s_
            cdf = cdfs[s_]
            rng_ //= TOT
            val = min(code // rng_, TOT - 1)
            y_ = int(np.searchsorted(cdf, val, side="right") - 1)
            code -= rng_ * int(cdf[y_]); rng_ *= int(cdf[y_+1] - cdf[y_])
            while rng_ < 0x01000000:
                rng_ = (rng_ << 8) & 0xFFFFFFFF
                code = ((code << 8) | (coded[pos] if pos < len(coded) else 0)) & 0xFFFFFFFF; pos += 1
            lo_, hi_ = min(W, N), max(W, N)
            pred = lo_ if NW >= hi_ else (hi_ if NW <= lo_ else W + N - NW)
            rec[yy, xx] = pred + (y_ - 255)
            idx += 1
    sha_orig = hashlib.sha256(g.tobytes()).hexdigest()
    sha_rec = hashlib.sha256(rec.tobytes()).hexdigest()
    return dict(image=per["name"], model="GRAD causal-greedy K=343", n_symbols=int(idx),
                coded_bytes=len(coded), ideal_bits=ideal_bits,
                ideal_bytes=ideal_bits/8, sha256_orig=sha_orig, sha256_rec=sha_rec,
                exact=bool(sha_orig == sha_rec),
                note="border rows/cols copied raw, excluded from both coded and ideal counts")

if __name__ == "__main__":
    main()
