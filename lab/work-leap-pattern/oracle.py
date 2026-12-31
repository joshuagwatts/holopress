#!/usr/bin/env python3
"""HoloPress leap gate 2 -- pattern dictionary oracle coverage.
Creator: Joshua Garrett Watts / Holowatts.

ORACLE ANALYSIS ONLY (upper-bound estimate), not a codec.

Question (research/leap-2026-12-31.md lane 3): for screenshot-1,
flat-art-1, cathedral-nave-helix, what fraction of current merge8
(archive) bits sit in pixels coverable by exact/near 2D copies
(any offset, flip/rotate/mirror, color-delta copy, palette-remap
copy, near-match + sparse/dense residual correction), with
correction + copy-token cost honestly counted?  Build only if
oracle saving >= 5% of merge8 archive bits on those items.

Method (full assumptions in RESULTS.md):
 1. Per-pixel expense proxy e_i: -log2 P(MED residual | gradient
    context) summed over YCoCg-R channels, distribution oracle-
    trained on the image itself.
 2. Baseline already-credited repetition: exact 1D LZ matches over
    the raster pixel sequence (min 4 px, any earlier offset,
    nearest-predecessor candidate, greedy parse); matched pixels'
    expense capped at token/length.  Stops the 2D oracle
    double-counting repetition merge8's match machinery already buys.
 3. Scale s = merge8_archive_bits / sum(e_i capped): baseline
    bits b_i = s*e_i sum exactly to merge8 archive size.  Copy
    saving = sum(b_i over block) - token - s*correction.  Token
    bits real (unscaled); correction scaled by s (same engine
    codes it -- optimistic; unscaled sensitivity reported).
 4. Copies at block sizes 4/8/16/32, quadtree DP over aligned
    target grid; source at any offset, raster-causal (last source
    pixel decoded before first target pixel).  Candidate sources
    per hash group: first occurrences + nearest raster predecessors
    + last occurrences (cap ~12; cheapest-token verified/evaluated
    -- near-optimal token, slight understatement possible).
      delta/exact : hash of h+v diffs equal (d=0 priced exact),
                    8 dihedral transforms
      remap       : zero-diff edge-mask hash equal + verified
                    consistent color mapping, k<=min(32,bs^2/4)
                    colors, table priced 4+10k bits, 4 transforms
      near        : quantized-hash candidates (RGB>>3 all sizes,
                    RGB>>4 identity; dihedral near bs>=16 all 8,
                    bs=8 flips/rot180, bs=4 identity), correction
                    = min(sparse-mask-entropy, dense Laplace)
                    with optional median-delta removal
    Token = 5 + eg(dx) + eg(dy) bits.  Leaf flag 0.5 bit
    (sensitivity 0 / 2).  Hash equality trusted (2^-64 collision);
    remap/near verified on pixels.
 5. DP per quadtree node: min(literal, copy, split).
Upper-bound aspects: oracle distributions, exhaustive hash-group
candidate pool, optimistic token/flag/remap pricing, correction
scaled, no host token-stream interaction beyond flag, no encoder
search limits.  Understatement aspects: square aligned targets
only (no rectangles/shapes), no affine color gain, near candidate
generation hash-limited, candidate token not provably minimal,
1D-LZ baseline credit may exceed what merge8 actually realizes
on some spans (then oracle saving is understated there).
"""
import json, math, os, sys, time
import numpy as np
from PIL import Image

np.seterr(over='ignore', invalid='ignore', divide='ignore')

ITEMS = {
    'screenshot-1': dict(
        path='~/workspace/holopress/corpus-drive/screenshot-1.jpg',
        merge8_archive=273743, fm4_archive=242698),
    'flat-art-1': dict(
        path='~/workspace/holopress/corpus-drive/flat-art-1.png',
        merge8_archive=358053, fm4_archive=310913),
    'cathedral-nave-helix': dict(
        path='~/workspace/nye-shaders/cathedral-nave-helix-preview.png',
        merge8_archive=62542, fm4_archive=55135),
}
FLAG_BITS = 0.5
TOKEN_BASE = 5.0
SIZES = [4, 8, 16, 32]
TYPE_NAMES = {0: 'exact', 1: 'exact-dihedral', 2: 'delta',
              3: 'delta-dihedral', 4: 'remap', 5: 'near', 6: 'near-dihedral'}

# ---------------------------------------------------------------- hash --
M64 = (1 << 64) - 1
def splitmix64(x):
    x = (x + np.uint64(0x9E3779B97F4A7C15)) & np.uint64(M64)
    x = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return x ^ (x >> np.uint64(31))

P = 0x9E3779B97F4A7C15 | 1
Q = 0xC2B2AE3D27D4EB4F | 1
PINV = pow(P, -1, 1 << 64)
QINV = pow(Q, -1, 1 << 64)
_POW = {}
def _powers(base, n):
    key = (base, n)
    if key not in _POW:
        out = np.empty(n, dtype=np.uint64); out[0] = 1
        for i in range(1, n):
            out[i] = out[i-1] * np.uint64(base)
        _POW[key] = out
    return _POW[key]

def rect_hash(val, bh, bw):
    H, W = val.shape
    A = val * _powers(P, W)[None, :] * _powers(Q, H)[:, None]
    S = np.zeros((H+1, W+1), dtype=np.uint64)
    S[1:, 1:] = np.cumsum(np.cumsum(A, axis=0), axis=1)
    blk = S[bh:, bw:] - S[:-bh, bw:] - S[bh:, :-bw] + S[:-bh, :-bw]
    return blk * _powers(PINV, W-bw+1)[None, :] * _powers(QINV, H-bh+1)[:, None]

def pack_rgb(a):
    a = a.astype(np.uint64)
    return (a[..., 0] << np.uint64(16)) | (a[..., 1] << np.uint64(8)) | a[..., 2]

def block_hash_exact(img, bs):
    return rect_hash(splitmix64(pack_rgb(img) + np.uint64(1)), bs, bs)

def block_hash_delta(img, bs):
    d = img.astype(np.int32)
    hd = d[:, 1:] - d[:, :-1] + 255
    vd = d[1:] - d[:-1] + 255
    hp = (hd[..., 0].astype(np.uint64) << np.uint64(18)) | \
         (hd[..., 1].astype(np.uint64) << np.uint64(9)) | hd[..., 2].astype(np.uint64)
    vp = (vd[..., 0].astype(np.uint64) << np.uint64(18)) | \
         (vd[..., 1].astype(np.uint64) << np.uint64(9)) | vd[..., 2].astype(np.uint64)
    hh = rect_hash(splitmix64(hp + np.uint64(7)), bs, bs-1)
    hv = rect_hash(splitmix64(vp + np.uint64(13)), bs-1, bs)
    return hh ^ ((hv << np.uint64(27)) | (hv >> np.uint64(37))) ^ np.uint64(0xABCDEF)

def block_hash_quant(img, bs, shift):
    q = (img >> shift).astype(np.uint64)
    pk = (q[..., 0] << np.uint64(16)) | (q[..., 1] << np.uint64(8)) | q[..., 2]
    return rect_hash(splitmix64(pk + np.uint64(3 + shift)), bs, bs)

def block_hash_quantdelta(img, bs):
    d = img.astype(np.int32)
    hd = ((d[:, 1:] - d[:, :-1] + 256) >> 2)
    vd = ((d[1:] - d[:-1] + 256) >> 2)
    hp = (hd[..., 0].astype(np.uint64) << np.uint64(14)) | \
         (hd[..., 1].astype(np.uint64) << np.uint64(7)) | hd[..., 2].astype(np.uint64)
    vp = (vd[..., 0].astype(np.uint64) << np.uint64(14)) | \
         (vd[..., 1].astype(np.uint64) << np.uint64(7)) | vd[..., 2].astype(np.uint64)
    hh = rect_hash(splitmix64(hp + np.uint64(21)), bs, bs-1)
    hv = rect_hash(splitmix64(vp + np.uint64(29)), bs-1, bs)
    return hh ^ ((hv << np.uint64(27)) | (hv >> np.uint64(37)))

def block_hash_edgemask(img, bs):
    d = img.astype(np.int16)
    hm = np.all(d[:, 1:] == d[:, :-1], axis=2)
    vm = np.all(d[1:] == d[:-1], axis=2)
    hv = np.where(hm, np.uint64(0x123456789ABCDEF), np.uint64(0xFEDCBA987654321))
    vv = np.where(vm, np.uint64(0x0F0F0F0F0F0F0F0F), np.uint64(0x333333333333333))
    hh = rect_hash(splitmix64(hv), bs, bs-1)
    hvv = rect_hash(splitmix64(vv), bs-1, bs)
    return hh ^ ((hvv << np.uint64(31)) | (hvv >> np.uint64(33)))

class HashIndex:
    def __init__(self, harr):
        self.shape = harr.shape
        flat = harr.ravel()
        order = np.argsort(flat, kind='stable')
        self.sorted_h = flat[order]
        self.sorted_pos = order.astype(np.int64)

# ------------------------------------------------------------ dihedral --
DIHEDRAL = [(s, fy, fx) for s in (0, 1) for fy in (0, 1) for fx in (0, 1)]
def apply_dih(img, t):
    swap, fy, fx = t
    a = img.transpose(1, 0, 2) if swap else img
    if fy: a = a[::-1]
    if fx: a = a[:, ::-1]
    return np.ascontiguousarray(a)

def eg(v):
    return 1 + 2 * int(abs(int(v))).bit_length()

def egv(v):
    a = np.abs(v).astype(np.float64)
    bl = np.where(a > 0, np.floor(np.log2(np.maximum(a, 1))) + 1, 0)
    return 1 + 2 * bl

# -------------------------------------------------------------- expense --
def ycocg_r(img):
    r = img[..., 0].astype(np.int32); g = img[..., 1].astype(np.int32)
    b = img[..., 2].astype(np.int32)
    co = r - b; t = b + (co >> 1); cg = g - t; y = t + (cg >> 1)
    return np.stack([y, co, cg], -1)

def expense_map(img):
    v = ycocg_r(img)
    H, W, _ = v.shape
    e = np.zeros((H, W), dtype=np.float64)
    lap_scale = []
    ctx_thr = np.array([0, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512])
    for c in range(3):
        a = v[..., c]
        pad = np.pad(a, ((1, 0), (1, 1)), mode='edge')
        n_ = pad[:-1, 1:-1]; w_ = pad[1:, :-2]; nw = pad[:-1, :-2]; ne = pad[:-1, 2:]
        pred = np.clip(w_ + n_ - nw, np.minimum(w_, n_), np.maximum(w_, n_))
        res = a - pred
        grad = np.abs(w_ - nw) + np.abs(n_ - nw) + np.abs(ne - n_)
        ctx = np.searchsorted(ctx_thr, grad, 'right') - 1
        nctx = len(ctx_thr); off = 512; V = 1025
        counts = np.bincount((ctx * V + np.clip(res + off, 0, V-1)).ravel(),
                             minlength=nctx * V).reshape(nctx, V).astype(np.float64)
        alpha = 0.5
        prob = (counts + alpha) / (counts.sum(1, keepdims=True) + alpha * V)
        e += -np.log2(prob[ctx, np.clip(res + off, 0, V-1)])
        lap_scale.append(float(np.mean(np.abs(res))) + 0.5)
    return e, lap_scale

def lz1d_credit(img, e):
    """Greedy exact 1D LZ, nearest-predecessor 4-gram candidate.
    Vectorized match-length extension; Python greedy parse."""
    H, W, _ = img.shape
    packed = ((img[..., 0].astype(np.uint32) << 16) |
              (img[..., 1].astype(np.uint32) << 8) | img[..., 2]).ravel()
    ef = e.ravel().copy()
    N = len(packed); L0 = 4
    h = splitmix64(packed.astype(np.uint64) + np.uint64(1))
    rh = np.zeros(N - L0 + 1, dtype=np.uint64)
    for k in range(L0):
        rh ^= np.roll(h, -k)[:N - L0 + 1] * np.uint64((0x100000001B3 ** k) & M64)
    order = np.argsort(rh, kind='stable')
    sh = rh[order]
    prev = np.full(N, -1, dtype=np.int64)
    same = np.zeros(len(order), dtype=bool)
    same[1:] = sh[1:] == sh[:-1]
    prev[order[same]] = order[np.flatnonzero(same) - 1]
    # match lengths vs prev, vectorized extension (cap 512)
    length = np.zeros(N, dtype=np.int32)
    act = np.flatnonzero(prev[:N-L0] >= 0)
    # verify first L0 px (hash collision guard), in chunks
    ok = np.ones(len(act), dtype=bool)
    for k in range(L0):
        ok &= packed[act + k] == packed[prev[act] + k]
    act = act[ok]
    length[act] = L0
    cur = act
    while len(cur):
        ln = length[cur]
        nxt = cur[(ln < 512) & (cur + ln < N)]
        if not len(nxt):
            break
        ln = length[nxt]
        eq = packed[nxt + ln] == packed[prev[nxt] + ln]
        length[nxt[eq]] += 1
        cur = nxt[eq]
    covered = np.zeros(N, dtype=bool)
    nmatch = 0; match_px = 0; i = 0
    elist = ef.tolist(); llen = length.tolist()
    while i < N - L0:
        ln = llen[i]
        if ln >= L0:
            tok = 16 + eg(ln)
            if tok < sum(elist[i:i+ln]):
                cap = tok / ln
                seg = ef[i:i+ln]
                ef[i:i+ln] = np.minimum(seg, cap)
                covered[i:i+ln] = True
                nmatch += 1; match_px += ln
                i += ln
                continue
        i += 1
    return ef.reshape(H, W), dict(matches=nmatch, covered_px=int(match_px),
                                   covered_frac=float(covered.mean()))

# ----------------------------------------------------------- correction --
_LAP_LUT = {}
def lap_lut(scale):
    key = round(float(scale), 3)
    if key not in _LAP_LUT:
        q = math.exp(-1.0 / max(scale, 0.5))
        c0 = -math.log2((1 - q) / (1 + q))
        _LAP_LUT[key] = (c0 + np.arange(1025) /
                         (max(scale, 0.5) * math.log(2))).astype(np.float64)
    return _LAP_LUT[key]

def correction_bits_batch(tgt, src, lap):
    """tgt/src: (T,bs,bs,3) uint8. Returns (T,) proxy correction bits:
    min(dense Laplace, sparse mask-entropy+values), raw diff and
    median-delta-removed diff (delta priced)."""
    T, bs = tgt.shape[0], tgt.shape[1]
    B = bs * bs
    tv = ycocg_r(tgt); sv = ycocg_r(src)
    luts = [lap_lut(lap[c]) for c in range(3)]
    best = np.full(T, np.inf)
    for use_delta in (False, True):
        d = tv - sv
        extra = np.zeros(T)
        if use_delta:
            med = np.median(d.reshape(T, -1, 3), axis=1).astype(np.int32)
            if not np.any(med):
                continue
            d = d - med[:, None, None, :]
            extra = np.minimum(3 + 2 * egv(med) - 2, 12).sum(axis=1)  # ~delta_cost
            extra = np.where(np.any(med != 0, axis=1), extra, np.inf)
        ad = np.minimum(np.abs(d), 1024)
        dense = extra.copy()
        vals = np.zeros(T)
        for c in range(3):
            lc = luts[c][ad[..., c]]
            dense += lc.sum(axis=(1, 2))
            vals += np.where(d[..., c] != 0, lc, 0.0).sum(axis=(1, 2))
        nd = np.any(d != 0, axis=3).sum(axis=(1, 2)).astype(np.float64)
        frac = nd / B
        with np.errstate(divide='ignore', invalid='ignore'):
            h2 = np.where((frac > 0) & (frac < 1),
                          -(frac * np.log2(np.maximum(frac, 1e-12)) +
                            (1-frac) * np.log2(np.maximum(1-frac, 1e-12))), 0.0)
        sparse = extra + B * h2 + vals + 2.0 * nd
        best = np.minimum(best, np.minimum(dense, sparse))
    return best

# ------------------------------------------------------------- oracle --
def candidate_positions(idx, qhash, bound):
    """For each query hash, candidate source positions (raster idx in
    hash-array coords): first 2 + last 6 of group + nearest raster
    predecessors of bound (exact via per-query search when group
    large).  Returns (T,C) int64 with -1 invalid."""
    lo = np.searchsorted(idx.sorted_h, qhash, 'left')
    hi = np.searchsorted(idx.sorted_h, qhash, 'right')
    T = len(qhash)
    offs = [0, 1, -1, -2, -3, -4, -5, -6]
    cand = np.full((T, len(offs) + 4), -1, dtype=np.int64)
    for j, o in enumerate(offs):
        ii = lo + o if o >= 0 else hi + o
        valid = (ii >= lo) & (ii < hi)
        cand[valid, j] = idx.sorted_pos[ii[valid]]
    # nearest predecessors for large groups (identity-style bound)
    big = np.flatnonzero((hi - lo > 8) & (bound >= 0))
    for ti in big[:60000]:
        seg = idx.sorted_pos[lo[ti]:hi[ti]]
        k = int(np.searchsorted(seg, bound[ti]))
        for j in range(4):
            if k - 1 - j >= 0:
                cand[ti, len(offs) + j] = seg[k - 1 - j]
    return cand, lo, hi

def oracle_item(name, cfg, offset=(0, 0)):
    t0 = time.time()
    img = np.asarray(Image.open(os.path.expanduser(cfg['path'])).convert('RGB'))
    if offset != (0, 0):
        img = np.pad(img, ((offset[0], 0), (offset[1], 0), (0, 0)),
                     mode='edge')
    H, W, _ = img.shape
    merge8_bits = cfg['merge8_archive'] * 8
    e_raw, lap = expense_map(img)
    e_cap, lz = lz1d_credit(img, e_raw)
    s = merge8_bits / e_cap.sum()
    s_nolz = merge8_bits / e_raw.sum()
    b = s * e_cap
    b_nolz = s_nolz * e_raw
    print(f"[{name}] {W}x{H} proxy_bpp_raw={e_raw.mean():.3f} "
          f"lzcapped={e_cap.mean():.3f} merge8_bpp={merge8_bits/(H*W):.3f} "
          f"scale={s:.3f} lz_covered={lz['covered_frac']:.1%} "
          f"({time.time()-t0:.0f}s)", flush=True)

    Hp = ((H + 31) // 32) * 32; Wp = ((W + 31) // 32) * 32
    def pad(a):
        out = np.zeros((Hp, Wp)); out[:H, :W] = a; return out
    bpad, bpad_nolz = pad(b), pad(b_nolz)
    def block_sums(a, bs):
        S = np.zeros((Hp+1, Wp+1)); S[1:, 1:] = np.cumsum(np.cumsum(a, 0), 1)
        return (S[bs::bs, bs::bs] - S[:-bs:bs, bs::bs] -
                S[bs::bs, :-bs:bs] + S[:-bs:bs, :-bs:bs])
    packed_img = np.zeros((Hp, Wp), dtype=np.uint32)
    packed_img[:H, :W] = ((img[..., 0].astype(np.uint32) << 16) |
                          (img[..., 1].astype(np.uint32) << 8) | img[..., 2])

    nodes = {}
    for bs in SIZES:
        lit = block_sums(bpad, bs)
        nodes[bs] = dict(lit=lit, lit_nolz=block_sums(bpad_nolz, bs),
                         copy=np.full(lit.shape, np.inf),
                         token=np.zeros(lit.shape), corr=np.zeros(lit.shape),
                         typ=np.full(lit.shape, -1, dtype=np.int8))

    for bs in SIZES:
        nd = nodes[bs]
        gh, gw = nd['lit'].shape
        gy_all, gx_all = np.mgrid[0:gh, 0:gw]
        inside = ((gy_all + 1) * bs <= H) & ((gx_all + 1) * bs <= W)
        tgt_mask = inside & (nd['lit'] > 26)
        tys, txs = np.flatnonzero(tgt_mask.any(axis=1)), None
        tgy, tgx = np.nonzero(tgt_mask)
        ty = (tgy * bs).astype(np.int64); tx = (tgx * bs).astype(np.int64)
        lit_t = nd['lit'][tgy, tgx]
        # distinct colors per target block (remap prune), vectorized
        blk = packed_img[:gh*bs, :gw*bs].reshape(gh, bs, gw, bs) \
            .transpose(0, 2, 1, 3).reshape(gh * gw, bs * bs)
        bsrt = np.sort(blk, axis=1)
        uniq_grid = (1 + (bsrt[:, 1:] != bsrt[:, :-1]).sum(1)).reshape(gh, gw)
        uniq_t = uniq_grid[tgy, tgx]
        del blk, bsrt
        print(f"[{name}] bs={bs} targets={len(ty)}/{gh*gw} "
              f"({time.time()-t0:.0f}s)", flush=True)
        if not len(ty):
            continue
        passes = [('delta', t, None) for t in DIHEDRAL]
        passes += [('remap', t, None) for t in DIHEDRAL[:4]]
        if bs >= 16:
            passes += [('near', t, 3) for t in DIHEDRAL]
        elif bs == 8:
            passes += [('near', t, 3) for t in DIHEDRAL[:4]]
        else:
            passes += [('near', (0, 0, 0), 3)]
        passes.append(('near', (0, 0, 0), 4))
        if bs >= 8:
            passes += [('nearqd', t, None) for t in DIHEDRAL[:4]]

        for kind, t, shift in passes:
            cur_best = nd['copy'][tgy, tgx]
            active = cur_best > 17
            if kind in ('near', 'nearqd'):
                active &= lit_t > 40
            if kind == 'remap':
                active &= (uniq_t >= 2) & (uniq_t <= min(32, bs * bs // 4))
            ai = np.flatnonzero(active)
            if not len(ai):
                continue
            timg = apply_dih(img, t)
            if kind == 'delta':
                harr = block_hash_delta(timg, bs); tharr = block_hash_delta(img, bs)
            elif kind == 'remap':
                harr = block_hash_edgemask(timg, bs); tharr = block_hash_edgemask(img, bs)
            elif kind == 'nearqd':
                harr = block_hash_quantdelta(timg, bs)
                tharr = block_hash_quantdelta(img, bs)
            else:
                harr = block_hash_quant(timg, bs, shift)
                tharr = block_hash_quant(img, bs, shift)
            idx = HashIndex(harr)
            tw = harr.shape[1]
            qhash = tharr[ty[ai], tx[ai]]
            bound = ty[ai] * tw + tx[ai] if t == (0, 0, 0) else \
                np.full(len(ai), -1, dtype=np.int64)
            cand, lo, hi = candidate_positions(idx, qhash, bound)
            valid = cand >= 0
            if not valid.any():
                del idx, harr, tharr, timg
                continue
            pyt = np.where(valid, cand // tw, 0)
            pxt = np.where(valid, cand % tw, 0)
            swap, fy, fx = t
            Ht, Wt = (W, H) if swap else (H, W)
            def inv_pt(yy, xx):
                y, x = yy.copy(), xx.copy()
                if fx: x = Wt - 1 - x
                if fy: y = Ht - 1 - y
                if swap: y, x = x.copy(), y.copy()
                return y, x
            y1, x1 = inv_pt(pyt, pxt)
            y2, x2 = inv_pt(pyt + bs - 1, pxt + bs - 1)
            sy = np.minimum(y1, y2); sx = np.minimum(x1, x2)
            causal = valid & ((sy + bs - 1) * W + (sx + bs - 1) <
                              ty[ai][:, None] * W + tx[ai][:, None]) & \
                     ~((sy == ty[ai][:, None]) & (sx == tx[ai][:, None]))
            toks = TOKEN_BASE + egv(tx[ai][:, None] - sx) + \
                egv(ty[ai][:, None] - sy)
            toks = np.where(causal, toks, np.inf)
            # cheapest-token candidates first
            corder = np.argsort(toks, axis=1, kind='stable')

            def record(rows, cost, tok, corr, typ):
                """rows: indices into ai; update node copy if better."""
                gi = ai[rows]
                better = cost < nd['copy'][tgy[gi], tgx[gi]]
                if not better.any():
                    return
                gi = gi[better]
                nd['copy'][tgy[gi], tgx[gi]] = cost[better]
                nd['token'][tgy[gi], tgx[gi]] = tok[better]
                nd['corr'][tgy[gi], tgx[gi]] = corr[better]
                nd['typ'][tgy[gi], tgx[gi]] = typ

            if kind == 'delta':
                ci = corder[:, 0]
                tok = toks[np.arange(len(ai)), ci]
                ok = np.isfinite(tok)
                if ok.any():
                    rows = np.flatnonzero(ok)
                    src_corner = timg[pyt[rows, ci[rows]],
                                      pxt[rows, ci[rows]]].astype(np.int32)
                    tgt_corner = img[ty[ai[rows]], tx[ai[rows]]].astype(np.int32)
                    d = tgt_corner - src_corner
                    is_exact = ~np.any(d != 0, axis=1)
                    corr = np.where(is_exact, 0.0,
                                    np.minimum(3 + 2 * (egv(d) - 1) // 2 * 2, 12)
                                    .sum(axis=1))
                    # delta_cost per channel: min(3+2*bitlen|d|,12)
                    bl = np.where(np.abs(d) > 0,
                                  np.floor(np.log2(np.maximum(np.abs(d), 1))) + 1, 0)
                    corr = np.where(is_exact, 0.0,
                                    np.minimum(3 + 2 * bl, 12).sum(axis=1))
                    cost = tok[rows] + corr
                    for typ, sel in [(0 if t == (0, 0, 0) else 1, is_exact),
                                     (2 if t == (0, 0, 0) else 3, ~is_exact)]:
                        if sel.any():
                            record(rows[sel], cost[sel], tok[rows[sel]],
                                   corr[sel], typ)
            elif kind == 'near':
                # evaluate top-2 cheapest-token candidates, batched
                for rank in range(2):
                    ci = corder[:, rank]
                    tok = toks[np.arange(len(ai)), ci]
                    ok = np.isfinite(tok) & (tok + 8 < np.minimum(
                        lit_t[ai], nd['copy'][tgy[ai], tgx[ai]]))
                    rows = np.flatnonzero(ok)
                    if not len(rows):
                        continue
                    chunk = max(1, 1500000 // (bs * bs))
                    for st in range(0, len(rows), chunk):
                        r = rows[st:st + chunk]
                        tgt_blk = np.stack([img[ty[ai[i]]:ty[ai[i]]+bs,
                                                tx[ai[i]]:tx[ai[i]]+bs]
                                            for i in r])
                        src_blk = np.stack([timg[pyt[i, ci[i]]:pyt[i, ci[i]]+bs,
                                                 pxt[i, ci[i]]:pxt[i, ci[i]]+bs]
                                            for i in r])
                        corr = s * correction_bits_batch(tgt_blk, src_blk, lap)
                        record(r, tok[r] + corr, tok[r], corr,
                               5 if t == (0, 0, 0) else 6)
            else:  # remap: verify top-2 candidates per target
                for rank in range(2):
                    ci = corder[:, rank]
                    tok = toks[np.arange(len(ai)), ci]
                    ok = np.isfinite(tok) & (tok + 14 < np.minimum(
                        lit_t[ai], nd['copy'][tgy[ai], tgx[ai]]))
                    for i in np.flatnonzero(ok):
                        gi = ai[i]
                        src_blk = timg[pyt[i, ci[i]]:pyt[i, ci[i]]+bs,
                                       pxt[i, ci[i]]:pxt[i, ci[i]]+bs].reshape(-1, 3)
                        tgt_blk = img[ty[gi]:ty[gi]+bs,
                                      tx[gi]:tx[gi]+bs].reshape(-1, 3)
                        sp = (src_blk[:, 0].astype(np.int32) << 16) | \
                             (src_blk[:, 1].astype(np.int32) << 8) | src_blk[:, 2]
                        tp = (tgt_blk[:, 0].astype(np.int32) << 16) | \
                             (tgt_blk[:, 1].astype(np.int32) << 8) | tgt_blk[:, 2]
                        o = np.argsort(sp, kind='stable')
                        sps, tps = sp[o], tp[o]
                        starts = np.flatnonzero(np.concatenate(
                            [[True], sps[1:] != sps[:-1]]))
                        k = len(starts)
                        if k > 32 or k < 2:
                            continue
                        if not np.array_equal(np.maximum.reduceat(tps, starts),
                                              np.minimum.reduceat(tps, starts)):
                            continue
                        corr = 4 + 10 * k
                        record(np.array([i]), np.array([tok[i] + corr]),
                               np.array([tok[i]]), np.array([float(corr)]), 4)
            del idx, harr, tharr, timg
        print(f"[{name}] bs={bs} done ({time.time()-t0:.0f}s)", flush=True)

    # ------------------------------------------------------------ DP --
    def run_dp(flag=FLAG_BITS, token_extra=0.0, corr_scale=1.0,
               lit_key='lit', copy_cost_adj=None):
        vals = {}; choice = {}
        for bs in SIZES:
            nd = nodes[bs]
            lit = nd[lit_key]
            if copy_cost_adj is not None:
                copy = copy_cost_adj(nd)
            else:
                copy = nd['copy'].copy()
                fin = np.isfinite(copy)
                copy[fin] = (nd['token'][fin] + token_extra +
                             corr_scale * nd['corr'][fin])
            leaf = flag + np.minimum(lit, copy)
            ch = np.where(copy < lit, 1, 0).astype(np.int8)
            if bs > SIZES[0]:
                child = vals[bs // 2]
                gh, gw = lit.shape
                split = child.reshape(gh, 2, gw, 2).sum(axis=(1, 3))
                better = split < leaf
                leaf = np.where(better, split, leaf)
                ch = np.where(better, 2, ch).astype(np.int8)
            vals[bs] = leaf; choice[bs] = ch
        return float(vals[SIZES[-1]].sum()), choice

    def attribution(choice):
        by_type = {}; by_size = {}; copied_px = 0; copied_lit = 0.0
        stack = [(SIZES[-1], gy, gx)
                 for gy in range(nodes[SIZES[-1]]['lit'].shape[0])
                 for gx in range(nodes[SIZES[-1]]['lit'].shape[1])]
        while stack:
            bs, gy, gx = stack.pop()
            ch = choice[bs][gy, gx]
            if ch == 2:
                for dy in (0, 1):
                    for dx in (0, 1):
                        stack.append((bs // 2, 2*gy+dy, 2*gx+dx))
            elif ch == 1:
                nd = nodes[bs]
                typ = TYPE_NAMES[int(nd['typ'][gy, gx])]
                saving = float(nd['lit'][gy, gx] - nd['copy'][gy, gx])
                by_type[typ] = by_type.get(typ, 0.0) + saving
                by_size[bs] = by_size.get(bs, 0.0) + saving
                copied_px += bs * bs
                copied_lit += float(nd['lit'][gy, gx])
        return by_type, by_size, copied_px, copied_lit

    total, choice = run_dp()
    saving_bits = merge8_bits - total
    by_type, by_size, copied_px, copied_lit = attribution(choice)
    sens = {}
    for label, kw in [('flag0', dict(flag=0.0)),
                      ('flag2', dict(flag=2.0)),
                      ('token+12', dict(token_extra=12.0)),
                      ('corr_unscaled', dict(corr_scale=1.0 / s)),
                      ('no_lz_credit', dict(lit_key='lit_nolz'))]:
        t_, _ = run_dp(**kw)
        sens[label] = dict(saving_pct=100.0 * (merge8_bits - t_) / merge8_bits)
    def exact_only(nd):
        c = nd['copy'].copy(); c[~np.isin(nd['typ'], [0, 1])] = np.inf; return c
    def no_near(nd):
        c = nd['copy'].copy(); c[np.isin(nd['typ'], [5, 6])] = np.inf; return c
    sens['exact_only'] = dict(saving_pct=100.0 *
        (merge8_bits - run_dp(copy_cost_adj=exact_only)[0]) / merge8_bits)
    sens['no_near'] = dict(saving_pct=100.0 *
        (merge8_bits - run_dp(copy_cost_adj=no_near)[0]) / merge8_bits)

    bf = np.sort(b.ravel())[::-1]
    top10 = float(bf[:len(bf)//10].sum() / bf.sum())
    nd16 = nodes[16]
    has_copy = np.isfinite(nd16['copy']) & (nd16['copy'] < nd16['lit'])
    glyph = dict(blocks16_total=int(nd16['lit'].size),
                 blocks16_with_winning_copy=int(has_copy.sum()),
                 lit_bits_frac_in_winning16=float(
                     nd16['lit'][has_copy].sum() / merge8_bits)
                 if has_copy.any() else 0.0)
    res = dict(
        item=name, path=cfg['path'], w=W, h=H,
        merge8_archive_bytes=cfg['merge8_archive'],
        fm4_archive_bytes=cfg['fm4_archive'],
        merge8_bpp=merge8_bits / (H * W),
        proxy_bpp_raw=float(e_raw.mean()),
        proxy_bpp_lz_capped=float(e_cap.mean()),
        scale_s=float(s), lz1d=lz,
        oracle_saving_bits=float(saving_bits),
        oracle_saving_bytes=float(saving_bits / 8),
        oracle_saving_pct=float(100 * saving_bits / merge8_bits),
        oracle_result_bytes=float((merge8_bits - saving_bits) / 8),
        gate_5pct=bool(100 * saving_bits / merge8_bits >= 5.0),
        saving_needed_fm4_parity_pct=float(
            100 * (cfg['merge8_archive'] - cfg['fm4_archive'])
            / cfg['merge8_archive']),
        saving_needed_fm4_minus5_pct=float(
            100 * (cfg['merge8_archive'] - 0.95 * cfg['fm4_archive'])
            / cfg['merge8_archive']),
        by_type_bits={k: float(v) for k, v in sorted(by_type.items())},
        by_size_bits={str(k): float(v) for k, v in sorted(by_size.items())},
        copied_px=int(copied_px), copied_px_frac=float(copied_px / (H * W)),
        copied_lit_bits_frac=float(copied_lit / merge8_bits),
        sensitivity=sens, top10pct_px_bit_share=top10, glyph16=glyph,
        laplace_scales=lap, seconds=float(time.time() - t0))
    print(f"[{name}] ORACLE saving {res['oracle_saving_pct']:.2f}% "
          f"({res['oracle_saving_bytes']:.0f} B) "
          f"gate5={'PASS' if res['gate_5pct'] else 'FAIL'} "
          f"by_type_B={ {k: round(v/8) for k, v in by_type.items()} } "
          f"sens={ {k: round(v['saving_pct'], 2) for k, v in sens.items()} }",
          flush=True)
    return res

def selftest():
    rng = np.random.default_rng(0)
    img = rng.integers(0, 256, (37, 41, 3), dtype=np.uint8)
    img[2:10, 3:11] = img[2:10, 3:11] // 2
    img[10:18, 12:20] = img[2:10, 3:11]
    img[20:28, 25:33] = img[2:10, 3:11].astype(int) + 5
    assert block_hash_exact(img, 8)[10, 12] == block_hash_exact(img, 8)[2, 3]
    assert block_hash_delta(img, 8)[20, 25] == block_hash_delta(img, 8)[2, 3]
    # planted-copy end-to-end sanity via correction batch
    c = correction_bits_batch(img[10:18, 12:20][None], img[2:10, 3:11][None],
                              [2.0, 2.0, 2.0])
    assert c[0] < 1.0, c
    print('selftest ok')

if __name__ == '__main__':
    selftest()
    names = sys.argv[1:] or list(ITEMS)
    out = {}
    if os.path.exists('results.json'):
        out = json.load(open('results.json'))
    for n in names:
        if '@' in n:
            base, off = n.split('@')
            oy, ox = (int(x) for x in off.split(','))
            out[n] = oracle_item(n, ITEMS[base], offset=(oy, ox))
        else:
            out[n] = oracle_item(n, ITEMS[n])
        json.dump(out, open('results.json', 'w'), indent=1)
    print(json.dumps({k: round(v['oracle_saving_pct'], 2)
                      for k, v in out.items()}, indent=1))
