#!/usr/bin/env python3
"""HoloPress fund1: parameterized 2D program grammar falsify lane.
Creator: Joshua Garrett Watts / Holowatts.

Cheap oracle/MDL test. Per-tile program (const / plane / quad / periodic /
2-color shape[halfplane|disk|rect] / copy-with-affine-transform from causal
neighbor tile) + residual coded by ONE shared coder (planar zigzag + LZMA)
for every method. Program+selection+params counted two ways:
 (a) universal code per quantized coefficient (decodable as-is, pessimistic)
 (b) per-coefficient-position empirical entropy + 16b/position header
     (generous to grammar; KILL decision uses this generous accounting)
Controls, same residual coder:
 - paeth: plain causal residual baseline, zero side info
 - pca: matched-capacity generic control; basis learned on TRAIN tiles only
   (fixed codec basis, not per-image side info, same status as the grammar
   primitive definitions), K chosen so train param bits ~= grammar's
 - permuted-program: grammar predictions permuted across tiles of the same
   image (random-program control, identical param-bit count)
 - shuffled-pixel: pixels permuted within each tile, grammar refit
   (destroys 2D structure, keeps per-tile histogram)
Held-out protocol: hyperparameters (tile size T, coef step q, residual
stream layout, PCA K) selected on TRAIN items only, frozen, then applied
to HELD items. Per-tile program choice on a held item is encoding (its
bits are counted), not training.
Pre-committed gates (written before held-out run):
 KEEP (host-integration trial justified) iff on HELD aggregate grammar
   (generous accounting) <= 0.97 * best control (paeth/pca) AND
   <= 1.05 * merge15-archive reference on the subset with a reference.
 Otherwise KILL. A single class beating merge15 is reported as a niche
 exception, not a KEEP.
Hash-exact: grammar encoding of helix serialized to bytes (program records
+ LZMA residual), decoded from the byte stream alone, SHA-256 compared.
No corpus redistribution: images read in place, aggregates only.
"""
import os, sys, json, math, hashlib, lzma, struct
import numpy as np
HP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HP, "work-flat2"))
import corpus as flatcorpus
META = json.load(open(os.path.join(HP, "work-cjxl2/corpus/meta.json")))
MERGE15 = {  # work-merge15/archive.jsonl, merge15-archive sizes
 "cathedral-nave-helix":54978,"cathedral-nave-curved":59151,
 "cathedral-nave-coffer":57397,"cathedral-nave-crypt":57343,
 "flat-art-1":310625,"footage-1-crop512":262224,
 "cathedral-nave-mirror":51642,"cathedral-deco-mandala":63170,
 "flat-art-13":32284,"photo-ish":116642,"flat-logo-5":2947,
 "screenshot-1":240403}

def load(name):
    if name in ("screenshot-top","screenshot-bottom"):
        w,h,rgba = flatcorpus.load("screenshot-1")
        a = np.frombuffer(rgba,np.uint8).reshape(h,w,4)
        half = a[:h//2] if name.endswith("top") else a[h//2:]
        return half[186:954,156:924].copy()  # 768x768 crop of the half
    if name == "photo-phone-crop":
        w,h = META["photo-phone-1"]
        a = np.frombuffer(open(os.path.join(HP,"work-cjxl2/corpus/photo-phone-1.rgba"),"rb").read(),np.uint8).reshape(h,w,4)
        y,x = (h-768)//2,(w-768)//2
        return a[y:y+768,x:x+768].copy()
    if name in META and name not in dict(flatcorpus.ITEMS):
        w,h = META[name]
        return np.frombuffer(open(os.path.join(HP,"work-cjxl2/corpus",name+".rgba"),"rb").read(),np.uint8).reshape(h,w,4).copy()
    w,h,rgba = flatcorpus.load(name)
    a=np.frombuffer(rgba,np.uint8).reshape(h,w,4)
    if name=="flat-logo-5": a=a[:,(w-1024)//2:(w-1024)//2+1024]
    return a.copy()

TRAIN = ["cathedral-nave-mirror","cathedral-deco-mandala","flat-art-13",
         "screenshot-top","photo-ish","flat-logo-5"]
HELD = ["cathedral-nave-helix","cathedral-nave-curved","cathedral-nave-coffer",
        "cathedral-nave-crypt","flat-art-1","screenshot-bottom",
        "photo-phone-crop","footage-1-crop512"]

# ---------- residual coder (shared by every method) ----------
def resid_bytes(resid, layout="planar"):
    """resid int16 HxWx4 in [-255,255] -> zigzag -> bytes for LZMA."""
    z = np.where(resid>=0, 2*resid, -2*resid-1).astype(np.uint16)  # 0..509
    if layout=="planar":
        parts=[]
        for c in range(4):
            parts.append((z[:,:,c]&255).astype(np.uint8).tobytes())
            parts.append(np.packbits((z[:,:,c]>>8).astype(np.uint8)).tobytes())
        return b"".join(parts)
    else:  # interleaved low bytes + packed high bits
        return (z&255).astype(np.uint8).tobytes()+np.packbits((z>>8).astype(np.uint8)).tobytes()
def resid_cost(resid, layout="planar"):
    return len(lzma.compress(resid_bytes(resid,layout), preset=6))

def paeth_pred(a):
    h,w,_ = a.shape; ai = a.astype(np.int32); p = np.zeros_like(ai)
    p[0,:] = ai[0,:]; p[:,0] = ai[:,0]  # first row/col: pred=actual (resid 0) -- generous, counted 0; border only
    # proper: left for row0, up for col0
    p[0,1:] = ai[0,:-1]; p[1:,0] = ai[:-1,0]; p[0,0]=0
    L,U,UL = ai[1:,:-1],ai[:-1,1:],ai[:-1,:-1]
    pp = L+U-UL
    pa,pb,pc = np.abs(pp-L),np.abs(pp-U),np.abs(pp-UL)
    p[1:,1:] = np.where((pa<=pb)&(pa<=pc),L,np.where(pb<=pc,U,UL))
    return p

# ---------- grammar ----------
def bases(T):
    y,x = np.mgrid[0:T,0:T].astype(np.float64)
    xn,yn = (x-(T-1)/2)/max(T/2,1), (y-(T-1)/2)/max(T/2,1)
    B = {}
    B["const"] = np.ones((T,T,1))
    B["plane"] = np.stack([np.ones_like(xn),xn,yn],-1)
    B["quad"] = np.stack([np.ones_like(xn),xn,yn,xn*xn,xn*yn,yn*yn],-1)
    for per in (8,12,16,24,32):
        if per>T*2: continue
        B[f"per{per}"] = np.stack([np.ones_like(xn),xn,yn,
            np.sin(2*np.pi*x/per),np.cos(2*np.pi*x/per),
            np.sin(2*np.pi*y/per),np.cos(2*np.pi*y/per)],-1)
    return B

def ubits(k):
    k=np.abs(np.asarray(k,dtype=np.int64))
    return 1+2*np.floor(np.log2(k+1)).astype(np.int64)

def tile_hist_bits(resid_tile):
    """proxy residual bits: per-channel histogram entropy of zigzag values"""
    z = np.where(resid_tile>=0,2*resid_tile,-2*resid_tile-1)
    n=z.shape[0]*z.shape[1]
    zz=(z+511*np.arange(4)).ravel()
    cnt=np.bincount(zz,minlength=2044).reshape(4,511).astype(np.float64)
    p=cnt/n
    return float(-n*np.sum(p[p>0]*np.log2(p[p>0])))

def tile_diffhist_bits(resid_tile):
    """selection proxy v2: entropy of left/up differences of residual
    (approximates causal/dictionary coding of the residual stream)."""
    tot=0.0; n=resid_tile.shape[0]*resid_tile.shape[1]
    for d in (np.diff(resid_tile,axis=1,prepend=resid_tile[:,:1]),
              np.diff(resid_tile,axis=0,prepend=resid_tile[:1,:])):
        z=np.where(d>=0,2*d,-2*d-1)  # 0..1020
        zz=(z+1021*np.arange(4)).ravel()
        cnt=np.bincount(zz,minlength=4084).reshape(4,1021).astype(np.float64)
        p=cnt/n
        tot+= -n*np.sum(p[p>0]*np.log2(p[p>0]))
    return tot/2.0

class Grammar:
    def __init__(self,T,q,score="hist"):
        self.T,self.q,self.score=T,q,score
        self.B=bases(T)
        self.pinv={k:np.linalg.pinv(v.reshape(-1,v.shape[2])) for k,v in self.B.items()}
        self.Bf={k:v.reshape(-1,v.shape[2]) for k,v in self.B.items()}
        yy,xx=np.mgrid[0:T,0:T]
        self.proj=np.stack([xx*np.cos(ai*np.pi/16)+yy*np.sin(ai*np.pi/16) for ai in range(16)])  # 16xTxT
        lo=self.proj.min(axis=(1,2)); hi=self.proj.max(axis=(1,2))
        self.thr=lo[:,None]+(hi-lo)[:,None]*(np.arange(16)+0.5)/16  # 16 angles x 16 thr
    def candidates(self,tile,src_tiles):
        """yield (name, pred TxTx4 float, param_universal_bits, coef_key, coef_ints)
        coef_key groups coefficients for entropy accounting."""
        T,q=self.T,self.q; tf=tile.reshape(-1,4).astype(np.float64)
        for name,Bf in self.Bf.items():
            if name=="const":
                col=np.round(tf.mean(0)).astype(np.int64)
                pred=np.broadcast_to(col,(T,T,4)).astype(np.float64)
                yield name,pred,8*4+3,("const",),col.copy()
                continue
            coef=self.pinv[name]@tf                     # Bx4
            k=np.round(coef/q).astype(np.int64)
            pred=(Bf@(k*q)).reshape(T,T,4)
            extra=3 if name.startswith("per") else 0    # period choice
            yield name,pred,int(ubits(k).sum())+3+extra,(name,),k.ravel().copy()
        # --- 2-color shape ---
        px=tile.reshape(-1,4).astype(np.float64)
        if len(np.unique(tile[:,:,:3].astype(np.int32)@np.array([65536,256,1])))>160:
            px=None
        if px is not None:
            lum=px[:,:3].mean(1)
            c0,c1=px[np.argmin(lum)].copy(),px[np.argmax(lum)].copy()
            for _ in range(8):
                d0=((px-c0)**2).sum(1); d1=((px-c1)**2).sum(1); m=d1<d0
                if m.sum()==0 or m.sum()==len(px): break
                c0,c1=px[~m].mean(0),px[m].mean(0)
            mask=m.reshape(T,T)
            if 0<mask.sum()<T*T:
                yy,xx=np.mgrid[0:T,0:T]
                shapes=[]
                # halfplane: 16 angles x 16 thresholds, vectorized agreement
                gt=self.proj[:,:,:,None]>self.thr[:,None,None,:]  # 16 x T x T x 16
                agree_gt=(gt==mask[None,:,:,None]).mean(axis=(1,2))  # 16x16
                ai,ti=np.unravel_index(np.argmax(np.maximum(agree_gt,1-agree_gt)),agree_gt.shape)
                if agree_gt[ai,ti]>=1-agree_gt[ai,ti]:
                    reg=self.proj[ai]>self.thr[ai,ti]; tag=0
                else:
                    reg=self.proj[ai]<=self.thr[ai,ti]; tag=1
                shapes.append(("shape-half",reg,4+4+1,("shape-half",),np.array([ai,ti,tag])))
                # disk (center quantized first: decoder must reproduce region exactly)
                cy,cx=[int(round(v)) for v in np.argwhere(mask).mean(0)]
                dist=np.sqrt((xx-cx)**2+(yy-cy)**2)
                regs=dist[None,:,:]<=np.arange(1,T+1)[:,None,None]
                agree=(regs==mask[None]).mean(axis=(1,2))
                ri=int(np.argmax(np.maximum(agree,1-agree)))
                if agree[ri]>=1-agree[ri]: reg,tag=regs[ri],0
                else: reg,tag=~regs[ri],1
                shapes.append(("shape-disk",reg,2*int(math.ceil(math.log2(T)))+int(math.ceil(math.log2(T+1)))+1,("shape-disk",),np.array([cx,cy,ri+1,tag])))
                # rect (bbox of mask, and bbox of complement)
                for mm,tag in ((mask,0),(~mask,1)):
                    ys,xs=np.where(mm)
                    reg=np.zeros((T,T),bool); reg[ys.min():ys.max()+1,xs.min():xs.max()+1]=True
                    if tag: reg=~reg
                    shapes.append(("shape-rect",reg,4*int(math.ceil(math.log2(T)))+1,("shape-rect",),np.array([xs.min(),xs.max(),ys.min(),ys.max(),tag])))
                for name,reg,gbits,key,geom in shapes:
                    if reg.sum()==0 or reg.sum()==T*T: continue
                    col_in=np.round(px[reg.ravel()].mean(0)).astype(np.int64)
                    col_out=np.round(px[~reg.ravel()].mean(0)).astype(np.int64)
                    pred=np.where(reg[:,:,None],col_in,col_out).astype(np.float64)
                    yield name,pred,gbits+2*8*4+3+2,key,np.concatenate([geom,col_in,col_out])
        # --- copy-with-transform: pred = g*src + a + b*xn + c*yn per channel ---
        xn=self.B["plane"][:,:,1].ravel(); yn=self.B["plane"][:,:,2].ravel()
        for si,(sname,src) in enumerate(src_tiles):
            sf=src.reshape(-1,4).astype(np.float64)
            for c in range(4):
                pass
            # design per channel differs only in src column; solve 4 systems
            A=np.stack([np.ones(T*T),xn,yn],1)  # shared part
            # normal equations with src column appended per channel
            AtA=A.T@A; AtY=A.T@tf
            ks=[]; pred=np.zeros((T*T,4))
            ok=True
            for c in range(4):
                s=sf[:,c]
                M=np.zeros((4,4)); M[:3,:3]=AtA; M[:3,3]=A.T@s; M[3,:3]=M[:3,3]; M[3,3]=s@s
                rhs=np.concatenate([AtY[:,c],[s@tf[:,c]]])
                try: coef=np.linalg.solve(M+1e-9*np.eye(4),rhs)
                except np.linalg.LinAlgError: ok=False; break
                # quantize: gain step 1/64, others step q
                k=np.array([round(coef[0]/q),round(coef[1]/q),round(coef[2]/q),round(coef[3]*64)],dtype=np.int64)
                ks.append(k)
                pred[:,c]=A@(k[:3]*q)+s*(k[3]/64.0)
            if not ok: continue
            k=np.stack(ks,1)  # 4x4 (coef x chan)
            yield f"copy-{sname}",pred.reshape(T,T,4),int(ubits(k).sum())+3+3,("copy",),k.ravel().copy()
    def encode_image(self,a,shuffle_pixels=False,seed=0):
        T=self.T; h,w,_=a.shape
        Hp,Wp=int(math.ceil(h/T)*T),int(math.ceil(w/T)*T)
        pad=np.pad(a,((0,Hp-h),(0,Wp-w),(0,0)),mode="edge")
        rng=np.random.default_rng(seed)
        pred=np.zeros((Hp,Wp,4),np.int32)
        records=[]; coef_groups={}
        uni_bits=0; prim_counts={}
        for ty in range(0,Hp,T):
            for tx in range(0,Wp,T):
                tile=pad[ty:ty+T,tx:tx+T]
                work=tile
                if shuffle_pixels:
                    perm=rng.permutation(T*T)
                    work=tile.reshape(-1,4)[perm].reshape(T,T,4)
                srcs=[]
                if not shuffle_pixels:
                    offs=[("left",0,-T,None),("above",-T,0,None),("above-left",-T,-T,None),
                          ("left-mirror",0,-T,"h"),("above-mirror",-T,0,"v")]
                    for sname,dy,dx,flip in offs:
                        sy,sx=ty+dy,tx+dx
                        if 0<=sy and 0<=sx and sx+T<=Wp:
                            s=pad[sy:sy+T,sx:sx+T]
                            if flip=="h": s=s[:,::-1]
                            if flip=="v": s=s[::-1,:]
                            srcs.append((sname,s))
                best=None
                for name,p,pbits,key,kints in self.candidates(work,srcs):
                    pi=np.clip(np.round(p),0,255).astype(np.int32)
                    resid=work.astype(np.int32)-pi
                    score=((tile_hist_bits(resid) if self.score=="hist" else
                        tile_diffhist_bits(resid) if self.score=="diffhist" else
                        0.5*(tile_hist_bits(resid)+tile_diffhist_bits(resid)))+pbits)
                    if best is None or score<best[0]:
                        best=(score,name,pi,pbits,key,kints)
                _,name,pi,pbits,key,kints=best
                pred[ty:ty+T,tx:tx+T]=pi
                uni_bits+=pbits
                prim_counts[name.split("-")[0] if not name.startswith("per") else "periodic"]=prim_counts.get(name.split("-")[0] if not name.startswith("per") else "periodic",0)+1
                coef_groups.setdefault(key,[]).append(kints)
                records.append((ty//T,tx//T,name,kints))
                if shuffle_pixels:
                    # residual is vs shuffled tile; caller uses shuffled image
                    pass
        # entropy-coded param bits (generous): per coef position empirical entropy
        ent_bits=0.0
        for key,lst in coef_groups.items():
            arr=np.stack(lst)  # tiles x ncoef
            ent_bits+=3*len(lst)  # primitive selection per tile (already in uni via +3; here add)
            for j in range(arr.shape[1]):
                vals,cnt=np.unique(arr[:,j],return_counts=True)
                p=cnt/cnt.sum()
                ent_bits+= -len(lst)*np.sum(p*np.log2(p)) + 16  # header allowance
        target=pad
        if shuffle_pixels:
            # rebuild shuffled target exactly as encoded (same rng sequence)
            rng=np.random.default_rng(seed); target=pad.copy()
            for ty in range(0,Hp,T):
                for tx in range(0,Wp,T):
                    perm=rng.permutation(T*T)
                    target[ty:ty+T,tx:tx+T]=pad[ty:ty+T,tx:tx+T].reshape(-1,4)[perm].reshape(T,T,4)
        resid=(target.astype(np.int32)-pred)[:h,:w]
        return dict(pred=pred[:h,:w],resid=resid,uni_bits=uni_bits,ent_bits=ent_bits,
                    records=records,prim_counts=prim_counts,ntiles=len(records))

def total_bytes(resid,side_bits,layout="planar"):
    if layout=="min":  # per-image layout choice, 1 bit counted in side_bits by caller convention (+0.125B here)
        return min(resid_cost(resid,"planar"),resid_cost(resid,"interleaved"))+side_bits/8.0+0.125
    return resid_cost(resid,layout)+side_bits/8.0

# ---------- PCA control ----------
class PCA:
    def __init__(self,T,K):
        self.T,self.K=T,K
    def fit(self,images):
        T=self.T; tiles=[]
        for a in images:
            h,w,_=a.shape
            for ty in range(0,h-T+1,T):
                for tx in range(0,w-T+1,T):
                    tiles.append(a[ty:ty+T,tx:tx+T].reshape(-1).astype(np.float64))
        X=np.stack(tiles); self.mean=X.mean(0)
        # randomized-ish: covariance eig via SVD of centered (subsample rows)
        rng=np.random.default_rng(1)
        Xs=X[rng.choice(len(X),min(len(X),1500),replace=False)]-self.mean
        # randomized SVD (top-K only; full SVD of 1500x4096 is waste)
        Om=rng.standard_normal((Xs.shape[1],self.K+8))
        Q,_=np.linalg.qr(Xs@Om)
        _,_,Vt=np.linalg.svd(Q.T@Xs,full_matrices=False)
        self.basis=Vt[:self.K]  # K x dim
        return self
    def encode_image(self,a,q=2.0):
        T=self.T; h,w,_=a.shape
        Hp,Wp=int(math.ceil(h/T)*T),int(math.ceil(w/T)*T)
        pad=np.pad(a,((0,Hp-h),(0,Wp-w),(0,0)),mode="edge")
        pred=np.zeros((Hp,Wp,4),np.int32); allk=[]
        for ty in range(0,Hp,T):
            for tx in range(0,Wp,T):
                v=pad[ty:ty+T,tx:tx+T].reshape(-1).astype(np.float64)-self.mean
                coef=self.basis@v; k=np.round(coef/q).astype(np.int64); allk.append(k)
                rec=self.mean+self.basis.T@(k*q)
                pred[ty:ty+T,tx:tx+T]=np.clip(np.round(rec),0,255).astype(np.int32).reshape(T,T,4)
        arr=np.stack(allk)
        uni=int(ubits(arr).sum())
        ent=0.0
        for j in range(arr.shape[1]):
            vals,cnt=np.unique(arr[:,j],return_counts=True); p=cnt/cnt.sum()
            ent+= -len(arr)*np.sum(p*np.log2(p))+16
        resid=(pad.astype(np.int32)-pred)[:h,:w]
        return dict(pred=pred[:h,:w],resid=resid,uni_bits=uni,ent_bits=ent,ntiles=len(allk))

if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="train":
        TRAIN_SUB=["cathedral-nave-mirror","flat-art-13","screenshot-top","photo-ish"]
        imgs={n:load(n) for n in TRAIN_SUB}
        for n,a in imgs.items(): print(n,a.shape,flush=True)
        # residual layout check on paeth
        for layout in ("planar","interleaved"):
            tot=sum(resid_cost(imgs[n].astype(np.int32)-paeth_pred(imgs[n]),layout) for n in ("cathedral-nave-mirror","photo-ish"))
            print("paeth layout",layout,tot,flush=True)
        for T in (16,32):
            for q in (1.0,2.0):
                g=Grammar(T,q); tot_u=tot_e=0; prim={}
                for n in TRAIN_SUB:
                    r=g.encode_image(imgs[n])
                    bu=total_bytes(r["resid"],r["uni_bits"]); be=total_bytes(r["resid"],r["ent_bits"])
                    tot_u+=bu; tot_e+=be
                    for k,v in r["prim_counts"].items(): prim[k]=prim.get(k,0)+v
                    print(f"T{T} q{q} {n} uni={bu:.0f} ent={be:.0f} tiles={r['ntiles']}",flush=True)
                print(f"== T{T} q{q} TRAIN total uni={tot_u:.0f} ent={tot_e:.0f} prim={prim}",flush=True)
