#!/usr/bin/env python3
"""Kodak2 patch on merge6 photo.inc.c: property contexts 13-24,
feat2 bits 32/64/128, regime ext (level-split) in payload byte10,
decode validation widened. Encode scout changes are separate
(patch_scout.py) so isolation screening can run first.
Asserted hunks, atomic write. Idempotent check via marker."""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(BASE, "photo.inc.c")
s = open(p).read()
if "kodak2" in s:
    print("already patched"); sys.exit(0)
def rep(old, new, n=1):
    global s
    assert s.count(old) == n, (s.count(old), old[:80])
    s = s.replace(old, new)

rep("""    int feat2;     /* bit0 corr25 ring taps bit1 wide nres/cross */
    int passes;    /* nres-actual fit passes (0=auto by tier) */""",
"""    int feat2;     /* bit0 corr25 ring taps bit1 wide nres/cross
                      bit2 prev-prev cross bit3 radius5/6 ring
                      bit4 nonlinear prev level (fitpred);
                      kodak2: bit5 clipped taps bit6 level/activity
                      nonlinear bit7 interaction terms */
    int passes;    /* nres-actual fit passes (0=auto by tier) */
    int ext;       /* kodak2 regime ext: 0 act, 1 act/2 x level2,
                      2 act/4 x level4 (payload byte10) */""")

rep("""    if(c->feat2&16)f+=2;
    return f; /* + intercept stored separately */""",
"""    if(c->feat2&16)f+=2;
    if(c->feat2&32)f+=4;
    if(c->feat2&64)f+=4;
    if(c->feat2&128)f+=4;
    return f; /* + intercept stored separately */""")

# level bucket helper + regime ext
rep("""static int ph_bk8(int e){ return e==0?0:e<=1?1:e<=2?2:e<=4?3:e<=8?4:e<=16?5:e<=32?6:7; }""",
"""static int ph_bk8(int e){ return e==0?0:e<=1?1:e<=2?2:e<=4?3:e<=8?4:e<=16?5:e<=32?6:7; }
/* kodak2 level bucket 0..7: level planes (ch1, or identity xf)
   by brightness octile; diff planes by signed magnitude. Film/
   sensor noise is level-dependent, so level is a context and
   regime property. Decoder-reproducible from causal base. */
static int ph_lb(const PhCfg*c,int ch,int base){
    if(ch==1||c->xf==2){ int b=base<0?0:base>255?255:base; return b>>5; }
    return base<-32?0:base<-16?1:base<-6?2:base<0?3:
           base<6?4:base<16?5:base<32?6:7;
}
static int ph_sp7(int sr){ int mb=sr==0?0:(abs(sr)<=2?1:abs(sr)<=8?2:3);
    return 3+(sr>0?mb:-mb); }""")

rep("""    int reg=c->regimes>1?o->act/(16/c->regimes):0;
    if(reg>=c->regimes)reg=c->regimes-1;""",
"""    int reg=c->regimes>1?o->act/(16/c->regimes):0;
    if(reg>=c->regimes)reg=c->regimes-1;
    if(c->ext==1&&c->regimes>=2)
        reg=(reg/2)*2+(ph_lb(c,ch,base)>=4);
    else if(c->ext==2&&c->regimes>=4)
        reg=(reg/4)*4+(ph_lb(c,ch,base)>>1);""")

# new features, inserted before feat&32 block (order must match
# ph_nfeat additions at end: feat2 bits in increasing order after
# bit4; feat&32 comes after feat2 in ph_pixel, keep that order)
rep("""    if(c->feat&32){
        if(ch>0){ o->feat[f++]=planes[ch-1][i]-128;""",
"""    if(c->feat2&32){ /* kodak2 clipped taps: robust edge features */
        int t4[4]={W,N,NW,NE};
        for(int t=0;t<4;t++){ int d=t4[t]-base;
            o->feat[f++]=d>24?24:d<-24?-24:d; }
    }
    if(c->feat2&64){ /* kodak2 level + neighbor-residual activity */
        int lv=(ch==1||c->xf==2)?base-128:base;
        o->feat[f++]=lv;
        o->feat[f++]=((lv*lv)>>7)*(lv<0?-1:1);
        const int16_t*rr=(c->feat&16)&&res_cur?res_cur:medres_cur;
        o->feat[f++]=x?abs(rr[i-1]):0;
        o->feat[f++]=y?abs(rr[i-w]):0;
    }
    if(c->feat2&128){ /* kodak2 interaction terms */
        int dw=W-base,dn=N-base;
        int p1=(dw*dn)>>6; o->feat[f++]=p1>64?64:p1<-64?-64:p1;
        int p2=((W-NW)*(N-NW))>>6; o->feat[f++]=p2>64?64:p2<-64?-64:p2;
        o->feat[f++]=(abs(W-NW)+abs(N-NE))-(abs(W-WW)+abs(NW-N));
        int sr=(ch>0&&res_prev)?res_prev[i]:0;
        int p3=(sr*dw)>>6; o->feat[f++]=p3>64?64:p3<-64?-64:p3;
    }
    if(c->feat&32){
        if(ch>0){ o->feat[f++]=planes[ch-1][i]-128;""")

# new contexts: extend switch before default
rep("""        default: o->ctxbase=(o->act*4+ph_bk4(prev))*4+ph_bk4(mx); break;
    }""",
"""        case 13: case 14: case 15: case 16: case 17: case 18:
        case 19: case 20: case 21: case 22: case 23: case 24: {
            /* kodak2 property contexts: level, signed/finer prev
               residual, finer maxerr, direction, neighbor-residual
               split, prev-prev residual, gradient sign. */
            int sr=(ch>0&&res_prev)?res_prev[i]:0;
            int sp=ph_sp7(sr), lb=ph_lb(c,ch,base);
            int act8=o->act>>1, act4=o->act>>2;
            int dh=abs(W-NW),dv=abs(N-NW);
            int dir=dh>dv*2?0:dv>dh*2?1:2;
            int wr=0,nr=0,sabs=0;
            if(res_cur){
                wr=x?abs(res_cur[i-1]):0;
                nr=y?abs(res_cur[i-w]):0;
                sabs=wr+nr+((x&&y)?abs(res_cur[i-w-1]):0)
                    +((y&&x+1<w)?abs(res_cur[i-w+1]):0);
            }
            int prev2=(ch>1&&res_prev2)?abs(res_prev2[i]):0;
            switch(c->ctxmode){
            case 13: o->ctxbase=(act8*7+sp)*8+ph_bk8(mx); break;
            case 14: o->ctxbase=((act8*4+ph_bk4(prev))*4+ph_bk4(mx))*4+(lb>>1); break;
            case 15: o->ctxbase=((act4*7+sp)*4+ph_bk4(mx))*4+(lb>>1); break;
            case 16: o->ctxbase=(act8*8+ph_bk8(prev))*4+ph_bk4(mx); break;
            case 17: o->ctxbase=((act8*4+ph_bk4(prev))*4+ph_bk4(mx))*3+dir; break;
            case 18: o->ctxbase=(o->act*7+sp)*4+ph_bk4(mx); break;
            case 19: o->ctxbase=((act8*7+sp)*4+ph_bk4(mx))*2+(lb>=4); break;
            case 20: o->ctxbase=((act8*4+ph_bk4(wr))*4+ph_bk4(nr))*4+ph_bk4(prev); break;
            case 21: o->ctxbase=((act8*8+ph_bk8(mx))*4+ph_bk4(prev))*4+ph_bk4(prev2); break;
            case 22: o->ctxbase=(act8*7+sp)*8+ph_bk8(sabs/2); break;
            case 23: o->ctxbase=(lb*4+act4)*7+sp; break;
            default: o->ctxbase=((act8*4+ph_bk4(prev))*8+ph_bk8(mx))*2+(o->sign>0); break;
            }
            break; }
        default: o->ctxbase=(o->act*4+ph_bk4(prev))*4+ph_bk4(mx); break;
    }""")

rep("""        case 12: return 8*7*4;
        default: return 16*4*4;""",
"""        case 12: return 8*7*4;
        case 13: return 8*7*8;
        case 14: return 8*4*4*4;
        case 15: return 4*7*4*4;
        case 16: return 8*8*4;
        case 17: return 8*4*4*3;
        case 18: return 16*7*4;
        case 19: return 8*7*4*2;
        case 20: return 8*4*4*4;
        case 21: return 8*8*4*4;
        case 22: return 8*7*8;
        case 23: return 8*4*7;
        case 24: return 8*4*8*2;
        default: return 16*4*4;""")

# payload byte10 = ext (was 0)
rep("""        out[op++]=(uint8_t)c->feat2;
        out[op++]=0;out[op++]=0;""",
"""        out[op++]=(uint8_t)c->feat2;
        out[op++]=(uint8_t)c->ext;out[op++]=0;""")

rep("""    c.bias=data[8]&1; c.feat2=data[9];
    if(c.xf>4||!(c.regimes==1||c.regimes==4||c.regimes==8||c.regimes==16)
       ||c.dirsplit>1||c.ctxmode>4||c.signflip>1
       ||(const_mask&~15)||(data[8]&~1)||c.feat2>3)return 1;""",
"""    c.bias=data[8]&1; c.feat2=data[9]; c.ext=data[10];
    if(c.xf>4||!(c.regimes==1||c.regimes==4||c.regimes==8||c.regimes==16)
       ||c.dirsplit>1||c.ctxmode>24||c.signflip>1
       ||(const_mask&~15)||(data[8]&~1)||data[11]!=0||c.ext>2
       ||(c.ext&&c.ctxmode<13&&c.feat2<4))return 1;""")

# HP_PHOTO_CFG 13th value = ext
rep("""    int v[12]; int nv=0;
    const char*p=e;
    while(*p&&nv<12){ v[nv++]=strtol(p,(char**)&p,10); if(*p==',')p++; }""",
"""    int v[13]; int nv=0;
    const char*p=e;
    while(*p&&nv<13){ v[nv++]=strtol(p,(char**)&p,10); if(*p==',')p++; }""")
rep("""    if(nv>11)c.feat2=v[11];
    return c;""",
"""    if(nv>11)c.feat2=v[11];
    if(nv>12)c.ext=v[12];
    return c;""")

tmp = p + ".tmp"
open(tmp, "w").write(s)
os.replace(tmp, p)
print("patched photo.inc.c")
