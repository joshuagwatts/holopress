#!/usr/bin/env python3
"""Prune screening dead ends from candidate: keep ctx25/29/42 only
(plus pre-existing <=12), drop feat2 bits 32/64/128 and regime ext
(measured losers on tune, see RESULTS.md). Exact-size regression
for kept configs is checked in compat.py / smoke rerun."""
import os, re, sys
BASE = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(BASE, "photo.inc.c"); s = open(p).read()
if "pruned" in s:
    print("already"); sys.exit(0)
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)

rep("""                      bit4 nonlinear prev level (fitpred);
                      kodak2: bit5 clipped taps bit6 level/activity
                      nonlinear bit7 interaction terms */
    int passes;    /* nres-actual fit passes (0=auto by tier) */
    int ext;       /* kodak2 regime ext: 0 act, 1 act/2 x level2,
                      2 act/4 x level4 (payload byte10) */""",
"""                      bit4 nonlinear prev level (fitpred) */
    int passes;    /* nres-actual fit passes (0=auto by tier) */""")
for bit in (32, 64, 128):
    rep(f"    if(c->feat2&{bit})f+=4;\n", "")
rep("""    if(c->ext==1&&c->regimes>=2)
        reg=(reg/2)*2+(ph_lb(c,ch,base)>=4);
    else if(c->ext==2&&c->regimes>=4)
        reg=(reg/4)*4+(ph_lb(c,ch,base)>>1);
""", "")
# feat2 new-feature blocks
i = s.index("    if(c->feat2&32){")
j = s.index("    if(c->feat&32){", i)
s = s[:i] + s[j:]
# ctx block rewrite (pruned)
i = s.index("        case 13: case 14:")
j = s.index("        default: o->ctxbase=(o->act*4+ph_bk4(prev))*4+ph_bk4(mx); break;", i)
new = """        case 25: case 29: case 42: {
            /* kodak2 property contexts (pruned to scout-used):
               25 act16 x prev-mag4 x maxerr8
               29 act8 x prev-mag4 x maxerr8 x direction3
               42 act16 x signed-prev7 x maxerr8 */
            int sr=(ch>0&&res_prev)?res_prev[i]:0;
            int sp=ph_sp7(sr), act8=o->act>>1;
            int dh=abs(W-NW),dv=abs(N-NW);
            int dir=dh>dv*2?0:dv>dh*2?1:2;
            if(c->ctxmode==25)
                o->ctxbase=(o->act*4+ph_bk4(prev))*8+ph_bk8(mx);
            else if(c->ctxmode==29)
                o->ctxbase=((act8*4+ph_bk4(prev))*8+ph_bk8(mx))*3+dir;
            else
                o->ctxbase=(o->act*7+sp)*8+ph_bk8(mx);
            break; }
"""
s = s[:i] + new + s[j:]
# per-ch table: drop unused ctx cases
lines = s.split("\n"); out = []
for ln in lines:
    m = re.match(r"\s+case (\d+): return ", ln)
    if m and int(m.group(1)) >= 13 and int(m.group(1)) not in (25, 29, 42):
        continue
    out.append(ln)
s = "\n".join(out)
rep("""        out[op++]=(uint8_t)c->ext;out[op++]=0;""",
    """        out[op++]=0;out[op++]=0;""")
rep("""    c.bias=data[8]&1; c.feat2=data[9]; c.ext=data[10];
    if(c.xf>4||!(c.regimes==1||c.regimes==4||c.regimes==8||c.regimes==16)
       ||c.dirsplit>1||c.ctxmode>42||c.ctxmode==31||c.ctxmode==37||c.signflip>1
       ||(const_mask&~15)||(data[8]&~1)||data[11]!=0||c.ext>2
       ||(c.ext&&c.ctxmode<13&&c.feat2<4))return 1;""",
"""    c.bias=data[8]&1; c.feat2=data[9];
    if(c.xf>4||!(c.regimes==1||c.regimes==4||c.regimes==8||c.regimes==16)
       ||c.dirsplit>1||c.signflip>1||c.feat2>31
       ||!(c.ctxmode<=12||c.ctxmode==25||c.ctxmode==29||c.ctxmode==42)
       ||(const_mask&~15)||(data[8]&~1)||data[10]!=0||data[11]!=0)return 1;""")
rep("""    if(nv>12)c.ext=v[12];
""", "")
tmp = p + ".tmp"; open(tmp, "w").write(s); os.replace(tmp, p)
print("pruned")
