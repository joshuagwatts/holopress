#!/usr/bin/env python3
"""HoloPress fund4: quotient-fiber exact alpha falsification.

Q = round(C*A/255) per channel (premultiplied/visible quotient),
F = rank of C within {c : round(c*A/255)=Q} at that A (fiber index).
Exact incl. hidden RGB under A=0 (Q=0, F=C).

Matched coder for every arm: A plane first (Paeth residual, gradient ctx),
then colour streams with Paeth prediction + context tables fit on TRAIN
frames only, evaluated as cross-entropy bits on HELD-OUT frames.
Colour contexts may use current-pixel A (decoded first) in ALL arms.
Table MDL charged once over held-out set: sum_ctx (M_ctx-1)/2*log2(n_ctx+1),
M_ctx = symbols seen in train in that context (BIC/prequential approx).
Estimator: p_ctx(s) = (count_ctx(s) + BETA*p_global(s)) / (n_ctx + BETA).

Arms:
 indep        R,G,B residuals, ctx=grad x alpha-bucket
 indep_noactx R,G,B residuals, ctx=grad only (diagnostic)
 subgreen     G, R-G, B-G (signed planes), ctx=grad x alpha-bucket
 qf_naive     Q residuals (grad x abucket) + F, ctx=abucket x fiber-size-bucket
 qf_ctxpred   Q residuals + (F - Fhat) where Fhat from Paeth-predicted C
              (causal decoded neighbours), ctx=abucket x size-bucket
 qf_shuffled  qf_ctxpred but Q/F computed with A' = seeded spatial permutation
              of A (decoder can permute decoded A identically; A cost same,
              marginals/fiber sizes preserved, alpha-colour coupling destroyed)
 qf_naive_shuffled  same shuffle for naive fiber

GATE (pre-committed): KEEP iff best QF arm beats best non-QF control by
>=1.0% of held-out total bits incl. tables, and beats its shuffled twin.
Otherwise KILL.
"""
import hashlib, json, os
import numpy as np
from PIL import Image

ROOT = os.path.expanduser('~/workspace/holopress')
TRAIN = ['real-frames/alpha-1.png','real-frames/alpha-2.png',
         'corpus/alpha-x1.png','corpus/alpha-x2.png',
         'corpus-drive/flat-logo-alpha-1.png']
TEST  = ['real-frames/alpha-3.png','real-frames/alpha-4.png',
         'corpus/alpha-x3.png','corpus/alpha-x4.png',
         'corpus-drive/flat-logo-alpha-2.png','corpus-drive/flat-logo-alpha-4.png']
BETA = 32.0
rng = np.random.default_rng(20270101)

# ---------- quotient/fiber LUTs ----------
a_vals = np.arange(256)[:,None]; c_vals = np.arange(256)[None,:]
Q_OF = ((2*c_vals*a_vals + 255)//510).astype(np.uint8)      # round(c*a/255)
F_OF = np.zeros((256,256), np.uint8); S_OF = np.zeros((256,256), np.int16)
INV  = np.full((256,256,256), -1, np.int16)                 # INV[a,q,f]=c
for av in range(256):
    for qv in range(256):
        members = np.where(Q_OF[av]==qv)[0]
        S_OF[av,qv] = len(members)
        for f,c in enumerate(members):
            F_OF[av,c] = f; INV[av,qv,f] = c
# FHAT[a,q,chat] = fiber index of class member nearest chat
FHAT = np.zeros((256,256,256), np.uint8)
for av in range(256):
    for qv in range(256):
        m = np.where(Q_OF[av]==qv)[0]
        if len(m)==0: continue
        idx = np.searchsorted(m, np.arange(256))
        idx = np.clip(idx, 0, len(m)-1)
        prev = np.clip(idx-1, 0, len(m)-1)
        choose_prev = (np.arange(256)-m[prev]) <= (m[idx]-np.arange(256))
        FHAT[av,qv] = np.where(choose_prev, prev, idx).astype(np.uint8)

AB_THRESH = [1,2,4,8,16,32,64,128,192,255]   # -> 11 buckets: 0,1,2-3,...,192-254,255
def abucket(A): return np.searchsorted(AB_THRESH, A, side='right').astype(np.int32)  # A=0->0 ... A=255->10
GR_THRESH = [1,2,4,8,16,32,64]
def gbucket(g): return np.searchsorted(GR_THRESH, g, side='right').astype(np.int32)  # 0..7
SB_THRESH = [2,3,4,6,9,14,22,36,60,100,170]
def sbucket(s): return np.searchsorted(SB_THRESH, s, side='right').astype(np.int32)  # s=1->0 ... 256->11
NAB, NGR, NSB = 11, 8, 12

def paeth_pred(plane, top=None):
    """plane int32 HxW; causal Paeth. top = previous row (tile halo) or None."""
    L = np.zeros_like(plane); L[:,1:] = plane[:,:-1]
    T = np.zeros_like(plane); T[1:,:] = plane[:-1,:]
    TL = np.zeros_like(plane); TL[1:,1:] = plane[:-1,:-1]
    if top is not None:
        T[0,:] = top; TL[0,1:] = top[:-1]
    p = L + T - TL
    pa, pb, pc = np.abs(p-L), np.abs(p-T), np.abs(p-TL)
    pred = np.where((pa<=pb)&(pa<=pc), L, np.where(pb<=pc, T, TL))
    if top is None:
        pred[0,:] = L[0,:]
    pred[:,0] = T[:,0]
    if top is None: pred[0,0] = 0
    grad = np.abs(L-T) + np.abs(T-TL)
    if top is None: grad[0,:] = np.abs(L[0,:])
    grad[:,0] = np.abs(T[:,0])
    return pred, grad

def zigzag(r): return np.where(r>=0, 2*r, -2*r-1).astype(np.int32)

def load_bands(path, select=None):
    """Yield uint8 bands of <=1024 rows via PIL crop (never full large frame).
    select: optional list of band indices to yield (train tile subsample)."""
    im = Image.open(os.path.join(ROOT,path)).convert('RGBA')
    W,H = im.size; bi=0
    for y0 in range(0,H,1024):
        if select is None or bi in select:
            yield np.asarray(im.crop((0,y0,W,min(H,y0+1024))))
        bi+=1
    im.close()
TRAIN_BANDS = {'corpus-drive/flat-logo-alpha-1.png':[1,4]}  # 2 of 6 bands, ~8.5Mpx

TILE_ROWS = 128
def tiles(rgba_u8):
    """Yield (tile_int32, prev_rgba_row_int32_or_None, flat_start, flat_end)."""
    H, W = rgba_u8.shape[:2]
    prev = None
    for y0 in range(0, H, TILE_ROWS):
        y1 = min(H, y0+TILE_ROWS)
        tile = rgba_u8[y0:y1].astype(np.int32)
        yield tile, prev, y0*W, y1*W
        prev = rgba_u8[y1-1].astype(np.int32)


def build_cache(rgba, prev=None, aeff_tile=None, aeff_prev_row=None):
    """Precompute shared planes for one tile. prev = previous RGBA row (int32)."""
    A = rgba[...,3]; ab = abucket(A)
    cache = dict(A=A, ab=ab, aclass=np.where(A==0,0,np.where(A==255,2,1)).astype(np.int32))
    topA = None if prev is None else prev[:,3]
    pred, grad = paeth_pred(A, topA)
    cache['A_stream'] = (gbucket(grad), zigzag(A-pred))
    C = [rgba[...,i] for i in range(3)]; cache['C']=C
    cache['C_pg'] = [paeth_pred(C[i], None if prev is None else prev[:,i]) for i in range(3)]
    planes = [C[1], C[0]-C[1], C[2]-C[1]]
    sg_tops = [None,None,None] if prev is None else [prev[:,1], prev[:,0]-prev[:,1], prev[:,2]-prev[:,1]]
    cache['SG'] = [(planes[i],)+paeth_pred(planes[i], sg_tops[i]) for i in range(3)]
    for tag, Aeff, aeff_top in [('qf', A, topA), ('qf_sh', aeff_tile, aeff_prev_row)]:
        abeff = abucket(Aeff); chans=[]
        for i in range(3):
            Q = Q_OF[Aeff, C[i]].astype(np.int32)
            F = F_OF[Aeff, C[i]].astype(np.int32)
            S = S_OF[Aeff, Q].astype(np.int32)
            qtop = None
            if prev is not None:
                qtop = Q_OF[aeff_top, prev[:,i]].astype(np.int32)
            qpred, qgrad = paeth_pred(Q, qtop)
            chat = np.clip(cache['C_pg'][i][0],0,255)
            fhat = FHAT[Aeff, Q, chat].astype(np.int32)
            chans.append(dict(Q=Q,F=F,S=S,qpred=qpred,qgrad=qgrad,fhat=fhat,qtop=qtop))
        cache[tag] = dict(Aeff=Aeff, abeff=abeff, chans=chans)
    return cache

def frame_caches(rgba_u8):
    """Yield tile caches; shuffled A' = seeded permutation within each tile
    (per-tile marginals/fiber sizes preserved, alpha-colour coupling destroyed)."""
    aeff_prev = None
    for tile, prev, s0, s1 in tiles(rgba_u8):
        At = tile[...,3]
        aeff_tile = At.ravel()[rng.permutation(At.size)].reshape(At.shape)
        yield build_cache(tile, prev, aeff_tile, aeff_prev)
        aeff_prev = aeff_tile[-1].copy()

def streams(cache, arm):
    """(key, ctx, sym, n_ctx, alphabet, aclass_of_sym) ; aclass None for A stream."""
    ab = cache['ab']; ac = cache['aclass'].ravel()
    ctx, sym = cache['A_stream']
    out = [('A', ctx, sym, NGR, 511, None)]
    if arm in ('indep','indep_noactx'):
        for i in range(3):
            pred, grad = cache['C_pg'][i]
            ctx = gbucket(grad) if arm=='indep_noactx' else gbucket(grad)*NAB+ab
            out.append((f'{arm}_{i}', ctx, zigzag(cache['C'][i]-pred),
                        NGR if arm=='indep_noactx' else NGR*NAB, 511, ac))
    elif arm == 'subgreen':
        for i,(pl,pred,grad) in enumerate(cache['SG']):
            out.append((f'subgreen_{i}', gbucket(grad)*NAB+ab,
                        zigzag(pl-pred), NGR*NAB, 1021, ac))
    elif arm in ('qf_apred','qf_sg_apred'):
        qd = cache['qf']; abeff = qd['abeff']; A = cache['A']
        chats = [np.clip(cache['C_pg'][i][0],0,255) for i in range(3)]
        Qhat = [Q_OF[A, chats[i]].astype(np.int32) for i in range(3)]
        Qs = [ch['Q'] for ch in qd['chans']]
        if arm == 'qf_apred':
            for i in range(3):
                out.append((f'{arm}_Q{i}', gbucket(qd['chans'][i]['qgrad'])*NAB+abeff,
                            zigzag(Qs[i]-Qhat[i]), NGR*NAB, 511, ac))
        else:
            planes = [Qs[1], Qs[0]-Qs[1], Qs[2]-Qs[1]]
            preds = [Qhat[1], Qhat[0]-Qhat[1], Qhat[2]-Qhat[1]]
            qt = [ch['qtop'] for ch in qd['chans']]
            tops = [None,None,None] if qt[0] is None else [qt[1], qt[0]-qt[1], qt[2]-qt[1]]
            for i,pl in enumerate(planes):
                _, grad = paeth_pred(pl, tops[i])
                out.append((f'{arm}_Qsg{i}', gbucket(grad)*NAB+abeff,
                            zigzag(pl-preds[i]), NGR*NAB, 1021, ac))
        for i,ch in enumerate(qd['chans']):
            mask = (ch['S']>1).ravel()
            sym = zigzag(ch['F']-ch['fhat']).ravel()[mask]
            ctx = (abeff*NSB + sbucket(ch['S'])).ravel()[mask]
            out.append((f'{arm}_F{i}', ctx, sym, NAB*NSB, 511, ac[mask]))
    elif arm == 'qf_sg_ctxpred':
        qd = cache['qf']; abeff = qd['abeff']
        Qs = [ch['Q'] for ch in qd['chans']]
        planes = [Qs[1], Qs[0]-Qs[1], Qs[2]-Qs[1]]
        qt = [ch['qtop'] for ch in qd['chans']]
        tops = [None,None,None] if qt[0] is None else [qt[1], qt[0]-qt[1], qt[2]-qt[1]]
        for i,pl in enumerate(planes):
            pred, grad = paeth_pred(pl, tops[i])
            out.append((f'{arm}_Qsg{i}', gbucket(grad)*NAB+abeff,
                        zigzag(pl-pred), NGR*NAB, 1021, ac))
        for i,ch in enumerate(qd['chans']):
            mask = (ch['S']>1).ravel()
            sym = zigzag(ch['F']-ch['fhat']).ravel()[mask]
            ctx = (abeff*NSB + sbucket(ch['S'])).ravel()[mask]
            out.append((f'{arm}_F{i}', ctx, sym, NAB*NSB, 511, ac[mask]))
    elif arm.startswith('qf'):
        shuffled = arm.endswith('shuffled'); ctxpred = 'ctxpred' in arm
        qd = cache['qf_sh' if shuffled else 'qf']; abeff = qd['abeff']
        for i,ch in enumerate(qd['chans']):
            out.append((f'{arm}_Q{i}', gbucket(ch['qgrad'])*NAB+abeff,
                        zigzag(ch['Q']-ch['qpred']), NGR*NAB, 511, ac))
            mask = (ch['S']>1).ravel()
            if ctxpred:
                sym = zigzag(ch['F']-ch['fhat']).ravel()[mask]; alpha_sz=511
            else:
                sym = ch['F'].ravel()[mask]; alpha_sz=256
            ctx = (abeff*NSB + sbucket(ch['S'])).ravel()[mask]
            out.append((f'{arm}_F{i}', ctx, sym, NAB*NSB, alpha_sz, ac[mask]))
    return out

def roundtrip_check(path):
    ok=True; sha=hashlib.sha256(); n=n0=n255=nmid=hid_nz=hid_sum=0; uniq=set()
    for band in load_bands(path):
        sha.update(band.tobytes()); A=band[...,3]
        n+=A.size; n0+=int((A==0).sum()); n255+=int((A==255).sum())
        nmid+=int(((A>0)&(A<255)).sum()); uniq.update(np.unique(A).tolist())
        hid_nz+=int(((band[...,:3].any(2))&(A==0)).sum())
        hid_sum+=sum(int(band[...,c][A==0].sum(dtype=np.int64)) for c in range(3))
        for tile, prev, s0, s1 in tiles(band):
            At=tile[...,3]
            Aeff=At.ravel()[rng.permutation(At.size)].reshape(At.shape)
            for i in range(3):
                C=tile[...,i]
                ok &= bool((INV[At,Q_OF[At,C],F_OF[At,C]]==C).all())
                ok &= bool((INV[Aeff,Q_OF[Aeff,C],F_OF[Aeff,C]]==C).all())
            ok &= bool(((tile[...,1]+(tile[...,0]-tile[...,1]))==tile[...,0]).all())
            ok &= bool(((tile[...,1]+(tile[...,2]-tile[...,1]))==tile[...,2]).all())
    return ok, sha.hexdigest(), dict(a0=n0/n, a255=n255/n, amid=nmid/n,
        hidden_nonzero=(hid_nz/n0 if n0 else 0.0),
        hidden_mean=(hid_sum/(3*n0) if n0 else 0.0),
        uniqA=len(uniq), pixels=n)

ARMS = ['indep','indep_noactx','subgreen','qf_naive','qf_ctxpred','qf_sg_ctxpred','qf_apred','qf_sg_apred',
        'qf_naive_shuffled','qf_ctxpred_shuffled']

def main():
    counts, stats = {}, {}
    for path in TRAIN+TEST:
        ok, sha, st = roundtrip_check(path)
        stats[path] = dict(sha256=sha, roundtrip_ok=bool(ok), **st)
        print(path, 'roundtrip', ok, {k:(round(v,4) if isinstance(v,float) else v) for k,v in st.items()}, flush=True)
        assert ok, f'ROUNDTRIP FAIL {path}'
    for path in TRAIN:
        print('train', path, flush=True)
        for band in load_bands(path, TRAIN_BANDS.get(path)):
         for cache in frame_caches(band):
            for arm in ARMS:
                for key, ctx, sym, nctx, alpha_sz, ac in streams(cache, arm):
                    if key=='A' and arm!=ARMS[0]: continue
                    if key not in counts:
                        counts[key] = np.zeros((nctx, alpha_sz), np.float64)
                    counts[key] += np.bincount(ctx.ravel()*alpha_sz+sym.ravel(),
                        minlength=nctx*alpha_sz).reshape(nctx, alpha_sz)
    logp, table_bits = {}, {}
    for key, cnt in counts.items():
        glob = cnt.sum(0); p_glob = (glob+0.5)/(glob.sum()+0.5*cnt.shape[1])
        n = cnt.sum(1, keepdims=True)
        logp[key] = np.log2((cnt + BETA*p_glob[None,:])/(n+BETA))
        M = (cnt>0).sum(1)
        table_bits[key] = float(np.sum(np.maximum(M-1,0)/2*np.log2(n.ravel()+1)))
    # Held-out eval: exact prequential (adaptive) bits per frame.
    # Prior per context: Dirichlet(kappa * p0_ctx), p0 from train tables.
    # log P(seq|ctx) = lgamma(k)-lgamma(k+N) + sum_s lgamma(k p0_s+n_s)-lgamma(k p0_s)
    from math import lgamma
    lg = np.vectorize(lgamma)
    KAPPAS = [16.0, 128.0, 1024.0]
    def arm_keys(arm):
        if arm in ('indep','indep_noactx','subgreen'):
            return ['A']+[f'{arm}_{i}' for i in range(3)]
        if arm in ('qf_sg_ctxpred','qf_sg_apred'):
            return ['A']+[f'{arm}_Qsg{i}' for i in range(3)]+[f'{arm}_F{i}' for i in range(3)]
        return ['A']+[f'{arm}_Q{i}' for i in range(3)]+[f'{arm}_F{i}' for i in range(3)]
    p0 = {k: np.exp2(v) for k,v in logp.items()}
    per_frame = {arm:{} for arm in ARMS}          # kappa=128 adaptive data bits
    per_frame_static = {arm:{} for arm in ARMS}
    kappa_totals = {arm:{k:0.0 for k in KAPPAS} for arm in ARMS}
    stream_bits = {}                              # key -> adaptive bits (k=128), summed test
    for path in TEST:
        print('test', path, flush=True)
        frame_counts = {}
        for band in load_bands(path):
         for cache in frame_caches(band):
            for arm in ARMS:
                for key, ctx, sym, nctx, alpha_sz, ac in streams(cache, arm):
                    if key=='A' and arm!=ARMS[0]: continue
                    if key not in frame_counts:
                        frame_counts[key] = np.zeros((nctx, alpha_sz), np.float64)
                    frame_counts[key] += np.bincount(ctx.ravel()*alpha_sz+sym.ravel(),
                        minlength=nctx*alpha_sz).reshape(nctx, alpha_sz)
        # bits per stream key
        key_bits = {k:{} for k in KAPPAS}; key_static = {}
        for key, cnt in frame_counts.items():
            key_static[key] = float(-(cnt*logp[key]).sum())
            N = cnt.sum(1)
            for kap in KAPPAS:
                alpha = kap*p0[key]
                ll = (lgamma(kap)-lg(kap+N) + (lg(alpha+cnt)-lg(alpha)).sum(1)).sum()
                key_bits[kap][key] = float(-ll/np.log(2))
            stream_bits[key] = stream_bits.get(key,0.0) + key_bits[128.0][key]
        for arm in ARMS:
            ks = arm_keys(arm)
            per_frame[arm][path] = sum(key_bits[128.0][k] for k in ks)
            per_frame_static[arm][path] = sum(key_static[k] for k in ks)
            for kap in KAPPAS:
                kappa_totals[arm][kap] += sum(key_bits[kap][k] for k in ks)
    results = {}; total_px = sum(stats[p]['pixels'] for p in TEST)
    for arm in ARMS:
        tb = sum(table_bits[k] for k in arm_keys(arm))
        data = sum(per_frame[arm].values())
        results[arm] = dict(data_bits=data, table_bits=tb, total_bits=data+tb,
            bpsp=(data+tb)/total_px, per_frame_bits=per_frame[arm],
            per_frame_static_bits=per_frame_static[arm],
            kappa_data_bits={str(k):v for k,v in kappa_totals[arm].items()})
    base = results['subgreen']['total_bits']
    print(f"\nHeld-out pixels {total_px} (train frames {sum(stats[p]['pixels'] for p in TRAIN)}, logo1 train bands {TRAIN_BANDS})")
    print("Adaptive kappa=128 data bits + table MDL:")
    for arm in ARMS:
        r = results[arm]
        print(f"{arm:22s} total={r['total_bits']:14.0f} bpsp={r['bpsp']:.4f} vs_subgreen={100*(r['total_bits']/base-1):+.2f}% table={r['table_bits']:.0f} static_data={sum(per_frame_static[arm].values()):.0f}")
    print("\nKappa sensitivity (data bits only):")
    for arm in ARMS:
        print(f"{arm:22s}", {k:int(v) for k,v in kappa_totals[arm].items()})
    print("\nPer-frame adaptive data bits:")
    for path in TEST:
        print(path, {arm:int(per_frame[arm][path]) for arm in ARMS})
    print("\nPer-stream adaptive bits (summed held-out):")
    for k in sorted(stream_bits): print(f"  {k:28s} {stream_bits[k]:14.0f}")
    json.dump(dict(stats=stats, results=results, train=TRAIN, test=TEST, beta=BETA,
                   stream_bits=stream_bits, train_bands=TRAIN_BANDS),
              open(os.path.join(os.path.dirname(__file__),'results.json'),'w'), indent=1)

if __name__ == '__main__':
    main()
