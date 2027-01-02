#!/usr/bin/env python3
"""Serialize grammar encoding of one held item to bytes, decode from bytes
alone, SHA-256 exact check. Creator: Joshua Garrett Watts / Holowatts."""
import sys, math, hashlib, lzma, struct
import numpy as np
from grammar import load, Grammar, resid_bytes

T=int(sys.argv[1]); q=float(sys.argv[2]); name=sys.argv[3] if len(sys.argv)>3 else "cathedral-nave-helix"
a=load(name); h,w,_=a.shape
g=Grammar(T,q,score="both"); r=g.encode_image(a)

NAMES=["const","plane","quad"]+[f"per{p}" for p in (8,12,16,24,32)]+ \
      ["shape-half","shape-disk","shape-rect"]+ \
      [f"copy-{s}" for s in ("left","above","above-left","left-mirror","above-mirror")]
def varint(k):
    z=2*k if k>=0 else -2*k-1; out=b""
    while True:
        b=z&127; z>>=7
        if z: out+=bytes([b|128])
        else: return out+bytes([b])
blob=lzma.compress(resid_bytes(r["resid"],"interleaved"),preset=6)
stream=struct.pack("<4sHHBB",b"HPG1",w,h,T,int(q*2))
for ty,tx,pname,kints in r["records"]:
    stream+=bytes([NAMES.index(pname)])+b"".join(varint(int(k)) for k in kints)
stream+=struct.pack("<I",len(blob))+blob
print(name,"serialized bytes",len(stream),"records",len(r["records"]),
      "resid blob",len(blob),"prim",r["prim_counts"])

# ---- decode from stream alone ----
magic,w2,h2,T2,q2=struct.unpack_from("<4sHHBB",stream,0); pos=10; qq=q2/2
assert magic==b"HPG1" and (w2,h2,T2)==(w,h,T)
# residual blob is at end; find it by decoding records first is impossible
# without lengths, so records carry implicit kint counts per primitive:
def kcount(pname):
    if pname=="const": return 4
    if pname=="plane": return 12
    if pname=="quad": return 24
    if pname.startswith("per"): return 28
    if pname=="shape-half": return 3+8
    if pname=="shape-disk": return 4+8
    if pname=="shape-rect": return 5+8
    return 16  # copy
def read_varint(s,pos):
    z=0; shift=0
    while True:
        b=s[pos]; pos+=1; z|=(b&127)<<shift; shift+=7
        if not b&128: break
    return (z//2 if z%2==0 else -(z//2)-1),pos
Hp,Wp=int(math.ceil(h/T)*T),int(math.ceil(w/T)*T)
recs=[]
for ty in range(0,Hp,T):
    for tx in range(0,Wp,T):
        pname=NAMES[stream[pos]]; pos+=1; ks=[]
        for _ in range(kcount(pname)):
            k,pos=read_varint(stream,pos); ks.append(k)
        recs.append((ty,tx,pname,np.array(ks)))
blen=struct.unpack_from("<I",stream,pos)[0]; pos+=4
raw=lzma.decompress(stream[pos:pos+blen]); assert pos+blen==len(stream)
# unpack planar zigzag residual
low=np.frombuffer(raw[:h*w*4],np.uint8).reshape(h,w,4).astype(np.int32)
nb=int(math.ceil(h*w*4/8))
high=np.unpackbits(np.frombuffer(raw[h*w*4:h*w*4+nb],np.uint8))[:h*w*4].reshape(h,w,4).astype(np.int32)
assert h*w*4+nb==len(raw)
z=low|(high<<8)
resid=np.where(z%2==0,z//2,-(z//2)-1)
# reconstruct raster order (copy sources are already-reconstructed pixels)
recon=np.zeros((Hp,Wp,4),np.int32)
resid_pad=np.pad(resid,((0,Hp-h),(0,Wp-w),(0,0)))
B=g.B; yy,xx=np.mgrid[0:T,0:T]
OFF={"left":(0,-T,None),"above":(-T,0,None),"above-left":(-T,-T,None),
     "above-right":(-T,T,None),"left2":(0,-2*T,None),"above2":(-2*T,0,None),
     "left-mirror":(0,-T,"h"),"above-mirror":(-T,0,"v")}
for ty,tx,pname,ks in recs:
    if pname=="const":
        pred=np.broadcast_to(ks,(T,T,4)).astype(np.float64)
    elif pname in B:
        Bf=B[pname].reshape(-1,B[pname].shape[2])
        pred=(Bf@(ks.reshape(-1,4)*qq)).reshape(T,T,4)
    elif pname.startswith("shape"):
        if pname=="shape-half":
            ai,ti,tag=ks[:3]; th=ai*np.pi/16; proj=xx*np.cos(th)+yy*np.sin(th)
            t=proj.min()+(proj.max()-proj.min())*(ti+0.5)/16
            reg=proj>t if tag==0 else proj<=t; col_in,col_out=ks[3:7],ks[7:11]
        elif pname=="shape-disk":
            cx,cy,rr,tag=ks[:4]; dist=np.sqrt((xx-cx)**2+(yy-cy)**2)
            reg=dist<=rr if tag==0 else dist>rr; col_in,col_out=ks[4:8],ks[8:12]
        else:
            x0,x1,y0,y1,tag=ks[:5]; reg=np.zeros((T,T),bool); reg[y0:y1+1,x0:x1+1]=True
            if tag: reg=~reg
            col_in,col_out=ks[5:9],ks[9:13]
        pred=np.where(reg[:,:,None],col_in,col_out).astype(np.float64)
    else:
        dy,dx,flip=OFF[pname[5:]]
        src=recon[ty+dy:ty+dy+T,tx+dx:tx+dx+T].astype(np.float64)
        if flip=="h": src=src[:,::-1]
        if flip=="v": src=src[::-1,:]
        k=ks.reshape(4,4)  # coef x chan
        xn=B["plane"][:,:,1]; yn=B["plane"][:,:,2]
        pred=np.zeros((T,T,4))
        for c in range(4):
            pred[:,:,c]=k[0,c]*qq+k[1,c]*qq*xn+k[2,c]*qq*yn+src[:,:,c]*(k[3,c]/64.0)
    pi=np.clip(np.round(pred),0,255).astype(np.int32)
    recon[ty:ty+T,tx:tx+T]=pi+resid_pad[ty:ty+T,tx:tx+T]
out=recon[:h,:w].astype(np.uint8).tobytes()
orig=a.tobytes()
print("sha orig",hashlib.sha256(orig).hexdigest())
print("sha recon",hashlib.sha256(out).hexdigest())
print("ROUNDTRIP","PASS" if out==orig else "FAIL")
assert out==orig
