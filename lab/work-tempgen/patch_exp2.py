#!/usr/bin/env python3
"""Flatclose exp2 surface on top of patch_exp.py output.
Env HP_FCEXP2=mode, HP_FCVAL=param (decode needs same env).
Modes: 1 apm2 lit ctx (stage-48)*4+actbk>>1
 2 apm2 lit ctx base+ch*256   3 base+prevclass*256  4 base+(eqbits>>3)*256
 5 apm lit rate=VAL           6 apm nonlit rate=VAL
 7 wctx lit 320+(stage-48)*4+actbk>>1
 8 wctx lit 320+(stage-48)*4+prevclass
 9 wctx copy 896+cstage*8+actbk
 11 apm2 lit ctx (stage-48)*8+actbk
 13 apm2 iterated twice (lit)
 15 logit temperature VAL/16  16 weight-update err scale VAL/16
 18 wctx copy 896+cstage*4+(cand_type&3)  [cand_type class coarse]
 19 apm2 lit ctx base+gradbk*256
 20 wctx lit 320+(stage-48)*2+(actbk>=4) + (prevclass)*160
Creator: Joshua Garrett Watts / Holowatts."""
import os
BASE=os.path.dirname(os.path.abspath(__file__))
def load(n): return open(os.path.join(BASE,n)).read()
def save(n,s):
    tmp=os.path.join(BASE,n+".tmp");open(tmp,"w").write(s)
    os.replace(tmp,os.path.join(BASE,n));print("patched",n,len(s))
def rep(s,old,new,cnt=1):
    assert s.count(old)==cnt,(old[:90],s.count(old))
    return s.replace(old,new)
s=load("bitmix.exp.inc.c")
s=rep(s,"    int cfg10, cfg11, cfg12, cur_model; int exp, expval;",
        "    int cfg10, cfg11, cfg12, cur_model; int exp, expval, exp2;")
s=rep(s,'    s->expval=getenv("HP_FCVAL")?atoi(getenv("HP_FCVAL")):0;',
        '    s->expval=getenv("HP_FCVAL")?atoi(getenv("HP_FCVAL")):0;\n'
        '    s->exp2=getenv("HP_FCEXP2")?atoi(getenv("HP_FCEXP2")):0;')
# enlarge apm2 ctx space (unused rows inert)
s=rep(s,"    bm_tab_init(&s->apm2,768*33);","    bm_tab_init(&s->apm2,2048*33);")
s=rep(s,"      for(int i=0;i<768;i++) memcpy(s->apm2.e+i*33,pat,sizeof(pat)); }",
      "      for(int i=0;i<2048;i++) memcpy(s->apm2.e+i*33,pat,sizeof(pat)); }")
# apm rates override (sh_apm[0]=lit apmrate, [1]=nonlit apmrate2)
s=rep(s,"      int rates[5]={s->rate,s->rate,s->rate,s->apmrate,s->apmrate2};",
"""      int rates[5]={s->rate,s->rate,s->rate,
          s->exp2==5?s->expval:s->apmrate,
          s->exp2==6?s->expval:s->apmrate2};""")
# wctx variants (after exp eqbits hook, before clamp)
s=rep(s,"    if(wctx>=BM_NWCTX)wctx=BM_NSTAGE-1;",
"""    { int pvc=s->prev_hit==21?0:s->prev_hit>=22?1:s->prev_hit<8?2:3;
      if(s->exp2==7&&lit) wctx=320+(stage-48)*4+(s->actbk>>1);
      else if(s->exp2==8&&lit) wctx=320+(stage-48)*4+pvc;
      else if(s->exp2==20&&lit) wctx=320+(stage-48)*2+(s->actbk>=4)+pvc*160;
      else if(s->exp2==9&&copystage) wctx=896+cstage*8+s->actbk;
      else if(s->exp2==18&&copystage) wctx=896+cstage*4+(s->cand_type&3); }
    if(wctx>=BM_NWCTX)wctx=BM_NSTAGE-1;""")
# logit temperature
s=rep(s,"    int logit=sum>>14;",
      "    int logit=sum>>14;\n"
      "    if(s->exp2==15) logit=logit*s->expval>>4;")
# apm2 lit ctx variants: patch ap2ctx computation tail
s=rep(s,"""        :((sc*8+(s->actbk&7))<<1)|(node&1);""",
"""        :((sc*8+(s->actbk&7))<<1)|(node&1);
    if(lit){ int pvc=s->prev_hit==21?0:s->prev_hit>=22?1:s->prev_hit<8?2:3;
      if(s->exp2==1) ap2ctx=(stage-48)*4+(s->actbk>>1);
      else if(s->exp2==2) ap2ctx+=ch*256;
      else if(s->exp2==3) ap2ctx+=pvc*256;
      else if(s->exp2==4) ap2ctx+=(s->eqbits>>3)*256;
      else if(s->exp2==11) ap2ctx=(stage-48)*8+s->actbk;
      else if(s->exp2==19) ap2ctx+=s->gradbk*256; }""")
# apm2 iterated (lit): after apm2off block, apply again
s=rep(s,"""      if(!apm2off) p=ap2a+((ap2b-ap2a)*(yy&127)>>7); }""",
"""      if(!apm2off) p=ap2a+((ap2b-ap2a)*(yy&127)>>7);
      if(s->exp2==13&&lit&&!apm2off){ int lg3=s->stretch_xor[(p<2?2:p>16382?16382:p)^8192];
          int yy2=lg3+2048; if(yy2<0)yy2=0; if(yy2>4095)yy2=4095;
          int ap2b2=ap2ctx*33+(yy2>>7); if(ap2b2>ap2ctx*33+31)ap2b2=ap2ctx*33+31;
          int a3=(int)(s->apm2.e[ap2b2]&0xFFFF)^8192;
          int b3=(int)(s->apm2.e[ap2b2+1]&0xFFFF)^8192;
          p=a3+((b3-a3)*(yy2&127)>>7); } }""")
# weight update err scale
s=rep(s,"        int nw=W[m]+((err*logits[m])>>wsh);",
"""        int nw=W[m]+(((s->exp2==16?(err*s->expval>>4):err)*logits[m])>>wsh);""")
save("bitmix.exp2.inc.c",s)
h=load("harness_exp.c")
h=rep(h,'#include "bitmix.exp.inc.c"','#include "bitmix.exp2.inc.c"')
save("harness_exp2.c",h)
print("exp2 patched ok")
