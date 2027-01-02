#!/usr/bin/env python3
"""Flatclose exp3 combos on exp2 base. Env (decode same):
 HP_FCTEMP64=n logit*=n/64   HP_FCTEMPCOPY/LIT/NON=n per-class /64
 HP_FCAPMCTX=1 prev 2 prevfine 3 prev+actpack 4 stageact8 5 prev+ch
 HP_FCOLS=n ols acc shift    HP_FCSMAP=d smap bits delta
 HP_FCWCTXCOPY=1 copy wctx act   HP_FCAPMONLYLIT=1
 HP_FCLOGITCLIP=n clip |logit|   HP_FCWDECAY=k W decay toward 0 >>k per upd
 HP_FCMODELCLIP=n clip model logits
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
s=load("bitmix.exp2.inc.c")
s=rep(s,"    int cfg10, cfg11, cfg12, cur_model; int exp, expval, exp2;",
"""    int cfg10, cfg11, cfg12, cur_model; int exp, expval, exp2;
    int fc_temp,fc_tempc,fc_templ,fc_tempn,fc_apmctx,fc_ols,fc_smap,
        fc_wctxcopy,fc_apmonlylit,fc_logitclip,fc_wdecay,fc_modelclip;""")
s=rep(s,'    s->exp2=getenv("HP_FCEXP2")?atoi(getenv("HP_FCEXP2")):0;',
'''    s->exp2=getenv("HP_FCEXP2")?atoi(getenv("HP_FCEXP2")):0;
#define FCENV(nm) (getenv(nm)?atoi(getenv(nm)):0)
    s->fc_temp=FCENV("HP_FCTEMP64"); s->fc_tempc=FCENV("HP_FCTEMPCOPY");
    s->fc_templ=FCENV("HP_FCTEMPLIT"); s->fc_tempn=FCENV("HP_FCTEMPNON");
    s->fc_apmctx=FCENV("HP_FCAPMCTX"); s->fc_ols=FCENV("HP_FCOLS");
    s->fc_smap=FCENV("HP_FCSMAP"); s->fc_wctxcopy=FCENV("HP_FCWCTXCOPY");
    s->fc_apmonlylit=FCENV("HP_FCAPMONLYLIT");
    s->fc_logitclip=FCENV("HP_FCLOGITCLIP"); s->fc_wdecay=FCENV("HP_FCWDECAY");
    s->fc_modelclip=FCENV("HP_FCMODELCLIP");
#undef FCENV''')
# apm2 enlarge for prevfine (ctx up to 255+9*256=2559)
s=rep(s,"    bm_tab_init(&s->apm2,2048*33);","    bm_tab_init(&s->apm2,4096*33);")
s=rep(s,"      for(int i=0;i<2048;i++) memcpy(s->apm2.e+i*33,pat,sizeof(pat)); }",
      "      for(int i=0;i<4096;i++) memcpy(s->apm2.e+i*33,pat,sizeof(pat)); }")
# smap delta (in addition to exp bit)
s=rep(s,"      if(s->exp&2097152) for(int m=0;m<6;m++) s->sbits[m]+=s->expval; }",
      "      if(s->exp&2097152) for(int m=0;m<6;m++) s->sbits[m]+=s->expval;\n"
      "      for(int m=0;m<6;m++) s->sbits[m]+=s->fc_smap; }")
# wctx copy
s=rep(s,"      else if(s->exp2==18&&copystage) wctx=896+cstage*4+(s->cand_type&3); }",
      "      else if(s->exp2==18&&copystage) wctx=896+cstage*4+(s->cand_type&3);\n"
      "      if(s->fc_wctxcopy&&copystage) wctx=896+cstage*8+s->actbk; }")
# model logit clip in sum loop
s=rep(s,"        logits[m]=lg; sum+=W[m]*lg; }",
"""        if(s->fc_modelclip){ if(lg>s->fc_modelclip)lg=s->fc_modelclip;
            if(lg<-s->fc_modelclip)lg=-s->fc_modelclip; }
        logits[m]=lg; sum+=W[m]*lg; }""")
# temperature / clip after exp2 temp
s=rep(s,"    if(s->exp2==15) logit=logit*s->expval>>4;",
"""    if(s->exp2==15) logit=logit*s->expval>>4;
    { int tp=s->fc_temp;
      if(copystage&&s->fc_tempc) tp=s->fc_tempc;
      else if(lit&&s->fc_templ) tp=s->fc_templ;
      else if(!copystage&&!lit&&s->fc_tempn) tp=s->fc_tempn;
      if(tp) logit=logit*tp>>6;
      if(s->fc_logitclip){ if(logit>s->fc_logitclip)logit=s->fc_logitclip;
          if(logit<-s->fc_logitclip)logit=-s->fc_logitclip; } }""")
# apm2 ctx variants + onlylit
s=rep(s,"      else if(s->exp2==19) ap2ctx+=s->gradbk*256; }",
"""      else if(s->exp2==19) ap2ctx+=s->gradbk*256;
      if(s->fc_apmctx==1) ap2ctx+=pvc*256;
      else if(s->fc_apmctx==2){ int pf=s->prev_hit<8?s->prev_hit
          :s->prev_hit==21?8:9; ap2ctx+=pf*256; }
      else if(s->fc_apmctx==3) ap2ctx=pvc*512+(s->actbk>>1)*128+(sc&7)*16+(node&1);
      else if(s->fc_apmctx==4) ap2ctx=(stage-48)*8+s->actbk;
      else if(s->fc_apmctx==5) ap2ctx+=pvc*256+ch*1024; }""")
s=rep(s,"""    { int apm2off=(s->cfg12&2)||((s->exp&2048)&&!copystage)||((s->exp&4096)&&!lit)""",
"""    { int apm2off=(s->cfg12&2)||(s->fc_apmonlylit&&!lit)||((s->exp&2048)&&!copystage)||((s->exp&4096)&&!lit)""")
# weight decay
s=rep(s,"        W[m]=(int16_t)nw; }",
"""        if(s->fc_wdecay) nw-=nw>>s->fc_wdecay;
        W[m]=(int16_t)nw; }""")
# ols acc shift override
s=rep(s,"                              :s->bias[ch][bctx])+(int)(acc>>((s->exp&4)?s->expval:8));",
      "                              :s->bias[ch][bctx])+(int)(acc>>(s->fc_ols?s->fc_ols:((s->exp&4)?s->expval:8)));")
save("bitmix.exp3.inc.c",s)
h=load("harness_exp2.c")
h=rep(h,'#include "bitmix.exp2.inc.c"','#include "bitmix.exp3.inc.c"')
save("harness_exp3.c",h)
print("exp3 patched ok")
