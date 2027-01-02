#!/usr/bin/env python3
"""Procedural Tier B/C generators, frozen before generation. 256x256 RGBA.
Variant = family index; even=dev odd=test (split by source family)."""
import numpy as np
S=256
def rng(seed): return np.random.default_rng(seed)
def base(c): 
    a=np.empty((S,S,4),np.uint8); a[:]=c; return a
def rect(a,x,y,w,h,c):
    a[max(y,0):y+h,max(x,0):x+w]=c
def screenshot(seed,var):
    r=rng(seed); bg=tuple(r.integers(220,256,3))+(255,); a=base(bg)
    rect(a,0,0,S,28,tuple(r.integers(30,90,3))+(255,))
    for i in range(r.integers(6,14)):
        y=40+i*16; rect(a,12,y,int(r.integers(60,220)),8,tuple(r.integers(40,160,3))+(255,))
    for i in range(r.integers(3,8)):
        rect(a,int(r.integers(0,180)),int(r.integers(40,220)),int(r.integers(30,70)),int(r.integers(14,30)),tuple(r.integers(0,256,3))+(255,))
    if var%4==3: a[::2]= (a[::2].astype(int)*0.92).astype(np.uint8)  # scanline variant
    return a
def flat(seed,var):
    r=rng(seed); a=base(tuple(r.integers(0,256,3))+(255,))
    yy,xx=np.mgrid[0:S,0:S]
    for i in range(r.integers(4,12)):
        c=tuple(r.integers(0,256,3))+(255,); cx,cy,rad=r.integers(0,S,3)
        if i%2: a[(xx-cx)**2+(yy-cy)**2< (rad//2+10)**2]=c
        else: rect(a,int(cx),int(cy),int(rad),int(rad//2+8),c)
    return a
def alpha(seed,var):
    r=rng(seed); a=np.zeros((S,S,4),np.uint8)
    yy,xx=np.mgrid[0:S,0:S]
    for i in range(r.integers(3,9)):
        cx,cy,rad=r.integers(20,S-20,3); m=(xx-cx)**2+(yy-cy)**2<(rad//2+12)**2
        a[m]=tuple(r.integers(0,256,3))+(int(r.integers(60,256)),)
    # hidden RGB under transparency (exact tier must preserve)
    hid=~ (a[:,:,3]>0); a[hid,:3]=r.integers(0,256,(hid.sum(),3))
    return a
def palette_text(seed,var):
    r=rng(seed); pal=r.integers(0,256,(int(r.integers(4,32)),3))
    a=base(tuple(pal[0])+(255,))
    for row in range(16):
        x=8
        while x<S-16:
            w=int(r.integers(4,28)); rect(a,x,10+row*15,w,9,tuple(pal[r.integers(0,len(pal))])+(255,)); x+=w+int(r.integers(3,10))
    return a
def gradient(seed,var):
    r=rng(seed); yy,xx=np.mgrid[0:S,0:S].astype(float)
    a=np.empty((S,S,4),np.uint8)
    for ch in range(3):
        f1,f2,p=r.uniform(0.5,6,3)
        v=127+110*np.sin((xx*f1+yy*f2)/S*6.28+p)
        if var%3==2: v=np.clip(v+r.normal(0,2,(S,S)),0,255)
        a[:,:,ch]=v.astype(np.uint8)
    a[:,:,3]=255; return a
def texture(seed,var):
    r=rng(seed); a=np.empty((S,S,4),np.uint8)
    for ch in range(3):
        n=r.normal(128,40,(S//8,S//8)); up=np.kron(n,np.ones((8,8)))
        a[:,:,ch]=np.clip(up+r.normal(0,int(r.integers(2,30)),(S,S)),0,255).astype(np.uint8)
    a[:,:,3]=255; return a
GEN={'screenshot-ui':screenshot,'flat-art':flat,'alpha':alpha,'palette-text':palette_text,'gradient':gradient,'texture-noise':texture}
def make(cls,seed,var): return GEN[cls](seed,var)
