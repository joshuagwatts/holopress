#!/usr/bin/env python3
"""Held-out evaluation with frozen hyperparameters (argv: T q).
Creator: Joshua Garrett Watts / Holowatts."""
import sys, json, math, hashlib, lzma, struct
import numpy as np
from grammar import (load, TRAIN, HELD, MERGE15, Grammar, PCA, paeth_pred,
                     resid_cost, resid_bytes, total_bytes)

T=int(sys.argv[1]); q=float(sys.argv[2])
train_imgs=[load(n) for n in ("cathedral-nave-mirror","flat-art-13","screenshot-top","photo-ish")]
g=Grammar(T,q,score="both")
# matched-capacity PCA: K minimizing |train param ent bits - grammar train ent bits|
gtrain_ent=0; gtrain_tiles=0
for a in train_imgs:
    r=g.encode_image(a); gtrain_ent+=r["ent_bits"]; gtrain_tiles+=r["ntiles"]
print(f"grammar train ent param bits {gtrain_ent:.0f} tiles {gtrain_tiles} bits/tile {gtrain_ent/gtrain_tiles:.1f}",flush=True)
pca_full=PCA(T,16).fit(train_imgs)
best=None
for K in (2,4,5,6,8):
    p=PCA(T,K); p.mean=pca_full.mean; p.basis=pca_full.basis[:K]
    ent=sum(p.encode_image(a)["ent_bits"] for a in train_imgs)
    print(f"pca K{K} train ent param bits {ent:.0f}",flush=True)
    if best is None or abs(ent-gtrain_ent)<abs(best[1]-gtrain_ent): best=(K,ent,p)
K,_,pca=best
print(f"chosen PCA K={K} (matched capacity)",flush=True)

def ctx_bound_bytes(resid):
    """Optimistic residual-coding lower bound: empirical H(r|ctx) on the
    same image, ctx = magnitude buckets of left/up residual (per channel).
    Context table cost NOT counted (generous)."""
    z=np.where(resid>=0,2*resid,-2*resid-1)  # 0..509
    def bucket(v):
        a=np.abs(v); return np.minimum(7,np.floor(np.log2(a+1)).astype(int))
    tot=0.0
    for c in range(4):
        r=resid[:,:,c]; zz=z[:,:,c]
        bl=np.zeros_like(zz); bu=np.zeros_like(zz)
        bl[:,1:]=bucket(r[:,:-1]); bu[1:,:]=bucket(r[:-1,:])
        ctx=(bl*8+bu).ravel(); vals=zz.ravel()
        joint=np.bincount(ctx*511+vals,minlength=64*511).reshape(64,511).astype(np.float64)
        pc=joint.sum(1,keepdims=True); p=joint/np.maximum(pc,1)
        tot+= -np.sum(joint[p>0]*np.log2(p[p>0]))
    return tot/8.0
rows=[]
for name in HELD:
    a=load(name); h,w,_=a.shape; npx=h*w
    r=g.encode_image(a)
    gram_ent=total_bytes(r["resid"],r["ent_bits"],"min")
    gram_uni=total_bytes(r["resid"],r["uni_bits"],"min")
    paeth=min(resid_cost(a.astype(np.int32)-paeth_pred(a),l) for l in ("planar","interleaved"))
    rp=pca.encode_image(a)
    pca_ent=total_bytes(rp["resid"],rp["ent_bits"],"min")
    pca_uni=total_bytes(rp["resid"],rp["uni_bits"],"min")
    # permuted-program control: permute grammar pred tiles
    rng=np.random.default_rng(7)
    Hp,Wp=int(math.ceil(h/T)*T),int(math.ceil(w/T)*T)
    padp=np.pad(r["pred"],((0,Hp-h),(0,Wp-w),(0,0)),mode="edge")
    tiles=[padp[ty:ty+T,tx:tx+T] for ty in range(0,Hp,T) for tx in range(0,Wp,T)]
    perm=rng.permutation(len(tiles))
    pp=np.zeros_like(padp); i=0
    for ty in range(0,Hp,T):
        for tx in range(0,Wp,T):
            pp[ty:ty+T,tx:tx+T]=tiles[perm[i]]; i+=1
    perm_total=total_bytes(a.astype(np.int32)-pp[:h,:w],r["ent_bits"],"min")
    # shuffled-pixel grammar (subset only, CPU bound)
    if name in ("cathedral-nave-helix","flat-art-1","screenshot-bottom","photo-phone-crop"):
        rs=g.encode_image(a,shuffle_pixels=True,seed=3)
        shuf_total=total_bytes(rs["resid"],rs["ent_bits"],"min")
    else:
        shuf_total=None
    bound=ctx_bound_bytes(r["resid"])+r["ent_bits"]/8.0
    paeth_bound=ctx_bound_bytes(a.astype(np.int32)-paeth_pred(a))
    row=dict(item=name,grammar_ctx_bound=bound,paeth_ctx_bound=paeth_bound,w=w,h=h,npx=npx,grammar_ent=gram_ent,grammar_uni=gram_uni,
             paeth=paeth,pca_ent=pca_ent,pca_uni=pca_uni,permuted=perm_total,
             shuffled_px=shuf_total,prim=r["prim_counts"],ntiles=r["ntiles"],
             merge15=MERGE15.get(name))
    rows.append(row)
    print(json.dumps(row),flush=True)

def agg(key,subset=None):
    return sum(r[key] for r in rows if subset is None or r["item"] in subset)
ref=[r["item"] for r in rows if r["merge15"]]
print("HELD aggregate grammar_ent",agg("grammar_ent"),"grammar_uni",agg("grammar_uni"),
      "paeth",agg("paeth"),"pca_ent",agg("pca_ent"),"permuted",agg("permuted"),
      "shuffled_px_subset",sum(r["shuffled_px"] for r in rows if r["shuffled_px"]),"grammar_same_subset",sum(r["grammar_ent"] for r in rows if r["shuffled_px"]))
print("ref subset",ref,"grammar_ent",agg("grammar_ent",ref),"merge15",agg("merge15",ref),
      "ratio",agg("grammar_ent",ref)/agg("merge15",ref))
print("grammar vs best control ratio",agg("grammar_ent")/min(agg("paeth"),agg("pca_ent")))
json.dump(dict(T=T,q=q,pca_K=K,rows=rows),open("held.json","w"),indent=1)
