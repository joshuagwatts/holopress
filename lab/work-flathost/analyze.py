#!/usr/bin/env python3
"""Offline flat-art analysis: predictor residual stats, channel-copy
rates, extra candidate hit rates. Creator: Joshua Garrett Watts."""
import sys, numpy as np
sys.path.insert(0, '.')
from load import load

def vals(px):
    r = px[..., 0].astype(int); g = px[..., 1].astype(int)
    b = px[..., 2].astype(int); a = px[..., 3].astype(int)
    co = r - b; t = b + np.floor_divide(co, 2); cg = g - t
    y = t + np.floor_divide(cg, 2)
    return np.stack([y, co, cg, a], -1)

for name in ['flat-art-1', 'screenshot-1', 'cathedral-nave-helix']:
    w, h, rgba = load(name)
    px = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)
    v = vals(px)
    W = np.zeros_like(v); W[:, 1:] = v[:, :-1]
    N = np.zeros_like(v); N[1:] = v[:-1]
    NW = np.zeros_like(v); NW[1:, 1:] = v[:-1, :-1]
    NE = N.copy(); NE[1:, :-1] = v[:-1, 1:]
    med = np.median(np.stack([W, N, NW]), 0).astype(int)
    # MED exact: median of W,N,W+N-NW
    med = np.median(np.stack([W, N, W + N - NW]), 0).astype(int)
    grad = W + N - NW
    print(name, w, h)
    for ch in range(3):
        for nm, p in [('W', W), ('N', N), ('MED', med), ('grad', grad),
                      ('avgWN', (W + N) // 2)]:
            res = v[..., ch] - p[..., ch]
            print(f"  ch{ch} {nm:6s} zero {np.mean(res==0):.3f} "
                  f"MAE {np.mean(np.abs(res)):.2f} "
                  f"H(res) {-(lambda c: np.sum((c/len(res.ravel()))*np.log2(c/len(res.ravel()))))(np.bincount(res.ravel()+512, minlength=1024)):.2f}")
    # channel equality to neighbors (literal-relevant)
    for nm, p in [('W', W), ('N', N), ('NW', NW), ('NE', NE)]:
        eq = [np.mean(v[..., c] == p[..., c]) for c in range(3)]
        print(f"  ch-eq {nm}: " + " ".join(f"{e:.3f}" for e in eq))
    # extra copy candidates hit rate (raw, not conditional)
    P = px.astype(np.int32)
    cands = {}
    def shift(dy, dx):
        out = np.zeros_like(P)
        ys = slice(max(dy,0), h+min(dy,0)); yt = slice(max(-dy,0), h+min(-dy,0))
        xs = slice(max(dx,0), w+min(dx,0)); xt = slice(max(-dx,0), w+min(-dx,0))
        out[yt, xt] = P[ys, xs]; return out
    for nm, (dy, dx) in [('W2',(0,-2)),('W3',(0,-3)),('N2',(-2,0)),
                         ('N3',(-3,0)),('NW2',(-1,-2)),('NE2',(-1,2)),
                         ('NNW',(-2,-1)),('NNE',(-2,1)),('W4',(0,-4))]:
        c = shift(dy, dx)
        print(f"  cand {nm}: eq {np.mean(np.all(P==c,axis=-1)):.3f}")
