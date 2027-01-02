#!/usr/bin/env python3
"""Flatclose experiment surface (screening only, env HP_FCEXP/HP_FCVAL;
decode needs same env; winners get cfg12 reserved-bit signaling).
Bits (VAL = parameter):
 1 bias729 bsh=VAL        2 bias clamp=VAL      4 ols acc shift=VAL(8 def)
 8 ols clamp=VAL          16 wshift copy+=VAL   32 wshift lit+=VAL
 64 wshift noncopy+=VAL   128 weight clamp=VAL  256 init w scale num/512: w= w*VAL>>9
 512 hash-all x2          1024 subset hash x2 more (x8 total w/ cfg11)
 2048 apm2 only copy      4096 apm2 only lit    8192 apm2 only noncopy
 16384 apm1 only copy     32768 apm1 only lit   65536 apm1 only noncopy
 131072 table rate copy+=VAL 262144 rate lit+=VAL 524288 rate non+=VAL
 1048576 succ depth=VAL   2097152 smap bits+=VAL 4194304 chorder perm VAL
 8388608 model VAL init weight 0 (ablate-soft)  16777216 model VAL table x2
 33554432 apm2 ctx coarse (ap2ctx>>1) 67108864 wctx lit += eqbits class
 134217728 bias729 grad quant coarser (g/2 -> 5^3=125 ctx in bias729)
 268435456 ols init scale VAL/128 for taps1/2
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
s=load("bitmix.inc.c")
s=rep(s,"    int cfg10, cfg11, cfg12, cur_model;",
        "    int cfg10, cfg11, cfg12, cur_model; int exp, expval;")
s=rep(s,"    s->cfg11=lite?0:cfg11; s->cfg12=lite?0:cfg12;",
        "    s->cfg11=lite?0:cfg11; s->cfg12=lite?0:cfg12;\n"
        "    s->exp=getenv(\"HP_FCEXP\")?(int)strtol(getenv(\"HP_FCEXP\"),0,0):0;\n"
        "    s->expval=getenv(\"HP_FCVAL\")?atoi(getenv(\"HP_FCVAL\")):0;")
# init weight scale / ablate-soft
s=rep(s,"""      for(int m=0;m<BM_NM;m++)
          wrow[m]=(m==4||m==26)?768:(m>=12&&m<=16)?640:
                  (m==0||m==31)?384:(m>=32&&m<40)?384:512;""",
"""      for(int m=0;m<BM_NM;m++)
          wrow[m]=(m==4||m==26)?768:(m>=12&&m<=16)?640:
                  (m==0||m==31)?384:(m>=32&&m<40)?384:512;
      if(s->exp&256) for(int m=0;m<BM_NM;m++) wrow[m]=(int16_t)(wrow[m]*s->expval>>9);
      if(s->exp&8388608) wrow[s->expval%BM_NM]=0;""")
# smap bits
s=rep(s,"      if(s->cfg11&2) for(int m=0;m<6;m++) s->sbits[m]++; }",
      "      if(s->cfg11&2) for(int m=0;m<6;m++) s->sbits[m]++;\n"
      "      if(s->exp&2097152) for(int m=0;m<6;m++) s->sbits[m]+=s->expval; }")
# hash table sizes
s=rep(s,"        int sz=bm_sizes[m]<<((bm_ishash(m)?((s->cfg10&2)?1:0)+((s->cfg11&1)?1:0):0));",
"""        int sz=bm_sizes[m]<<((bm_ishash(m)?((s->cfg10&2)?1:0)+((s->cfg11&1)?1:0):0));
        if(bm_ishash(m)&&(s->exp&512)) sz<<=1;
        if((s->exp&1024)&&(m==4||m==5||m==6||m==26||m==30||m==32||m==37||m==40||m==55)) sz<<=1;
        if((s->exp&16777216)&&m==s->expval) sz<<=1;""")
# hash idx split for exp hash widening (mirror holes3: extra bit from hbase)
s=rep(s,"    int logits[BM_NM]; int sum=0;",
"""    if(s->exp&1536){ for(int k=0;k<(copystage?s->nact_copy:lit?s->nact_lit:s->nact_non);k++){
        int m=(copystage?s->act_copy:lit?s->act_lit:s->act_non)[k];
        if(bm_ishash(m)&&((s->exp&512)||(m==4||m==5||m==6||m==26||m==30||m==32||m==37||m==40||m==55)))
            idx[m]=(idx[m]<<1)|((int)(s->hbase[m&15]>>(m%13))&1); } }
    if((s->exp&16777216)&&s->expval<BM_NM)
        idx[s->expval]=(idx[s->expval]<<1)|((int)(s->hbase[s->expval&15]>>(s->expval%13))&1);
    int logits[BM_NM]; int sum=0;""")
# wctx lit eqbits class: reuse wctx 320.. (actsplit uses +160; eqbits>>3 0..7 -> +320+.. check <640 copy zone)
s=rep(s,"    if(wctx>=BM_NWCTX)wctx=BM_NSTAGE-1;",
"""    if((s->exp&67108864)&&lit) wctx=320+stage+((s->eqbits>>3)&3)*BM_NSTAGE/4;
    if(wctx>=BM_NWCTX)wctx=BM_NSTAGE-1;""")
# APM selective + coarse ctx
s=rep(s,"    int p=(s->cfg12&1)?pmix:ap1a+((ap1b-ap1a)*(xx&127)>>7);",
"""    int apm1off=(s->cfg12&1)||((s->exp&16384)&&!copystage)||((s->exp&32768)&&!lit)
        ||((s->exp&65536)&&(copystage||lit));
    int p=apm1off?pmix:ap1a+((ap1b-ap1a)*(xx&127)>>7);""")
s=rep(s,"    int ap2=ap2ctx*33+(yy>>7); if(ap2>ap2ctx*33+31)ap2=ap2ctx*33+31;",
"""    if(s->exp&33554432) ap2ctx>>=1;
    int ap2=ap2ctx*33+(yy>>7); if(ap2>ap2ctx*33+31)ap2=ap2ctx*33+31;""")
s=rep(s,"    if(!(s->cfg12&2)) p=ap2a+((ap2b-ap2a)*(yy&127)>>7);",
"""    { int apm2off=(s->cfg12&2)||((s->exp&2048)&&!copystage)||((s->exp&4096)&&!lit)
        ||((s->exp&8192)&&(copystage||lit));
      if(!apm2off) p=ap2a+((ap2b-ap2a)*(yy&127)>>7); }""")
# wshift per class + weight clamp
s=rep(s,"    int wsh=s->wshift+((copystage&&(s->cfg10&128))?1:0);",
"""    int wsh=s->wshift+((copystage&&(s->cfg10&128))?1:0)
        +(copystage?((s->exp&16)?s->expval:0)
          :lit?((s->exp&32)?s->expval:0):((s->exp&64)?s->expval:0));""")
s=rep(s,"        int cl=(s->cfg12&8)?8192:4096;",
      "        int cl=(s->exp&128)?s->expval:((s->cfg12&8)?8192:4096);")
# table rate per class: shift tables sh_norm reused; apply delta via extra upd? simpler:
# adjust by choosing sh table offset: emulate with sh_of pointer arithmetic is unsafe.
# Instead patch bm_tab_upd_sh call to use a delta-adjusted copy in state.
s=rep(s,"        bm_tab_upd_sh(&s->tab[m],idx[m],*bit,s->sh_of[m]);",
"""        { const uint8_t *sht=s->sh_of[m];
          int rd=copystage?((s->exp&131072)?s->expval:0)
                :lit?((s->exp&262144)?s->expval:0)
                :((s->exp&524288)?s->expval:0);
          if(rd){ static uint8_t shadj[256];
              for(int n=0;n<256;n++){ int v=sht[n]+rd;
                  shadj[n]=(uint8_t)(v<1?1:v>30?30:v); }
              bm_tab_upd_sh(&s->tab[m],idx[m],*bit,shadj); }
          else bm_tab_upd_sh(&s->tab[m],idx[m],*bit,sht); }""")
# succ depth
s=rep(s,"    int depth=(s->cfg10&32)?8:4;",
      "    int depth=(s->exp&1048576)?s->expval:((s->cfg10&32)?8:4);")
# chorder perm
s=rep(s,"            const int *cho=(s->cfg10&128)?chorder2:chorder;",
"""            static const int chperms[6][4]={{0,1,2,3},{1,2,0,3},{2,1,0,3},{1,0,2,3},{2,0,1,3},{0,2,1,3}};
            const int *cho=(s->exp&4194304)?chperms[s->expval%6]
                          :((s->cfg10&128)?chorder2:chorder);""")
# bias bsh + clamp (both sites)
s=rep(s,"                        int bsh=(s->cfg10&1)?8:s->biasfast?3:4;",
      "                        int bsh=(s->cfg10&1)?((s->exp&1)?s->expval:8):s->biasfast?3:4;",cnt=2)
s=s.replace("if(nb>64)nb=64; if(nb<-64)nb=-64;",
            "{ int bc=(s->exp&2)?s->expval:64; if(nb>bc)nb=bc; if(nb<-bc)nb=-bc; }")
# grad729 coarse quant for bias ctx: remap grad729 after compute (models 2/35 also see it;
# that is part of the lever as screened)
s=rep(s,"                s->grad729=(g1*9+g2)*9+g3;",
"""                s->grad729=(g1*9+g2)*9+g3;
                if(s->exp&134217728){ int q1=(g1+2)/2,q2=(g2+2)/2,q3=(g3+2)/2;
                    if(q1>4)q1=4; if(q2>4)q2=4; if(q3>4)q3=4;
                    s->grad729=(q1*5+q2)*5+q3; }""")
# OLS acc shift + clamp
s=rep(s,"                              :s->bias[ch][bctx])+(int)(acc>>8);",
      "                              :s->bias[ch][bctx])+(int)(acc>>((s->exp&4)?s->expval:8));")
s=rep(s,"                            if(nw>512)nw=512; if(nw<-512)nw=-512;",
      "                            { int oc=(s->exp&8)?s->expval:512;"
      " if(nw>oc)nw=oc; if(nw<-oc)nw=-oc; }")
save("bitmix.exp.inc.c",s)
h=load("harness.c")
h=rep(h,'#include "bitmix.inc.c"','#include "bitmix.exp.inc.c"')
save("harness_exp.c",h)
print("exp patched ok")
