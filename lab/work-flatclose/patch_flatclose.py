#!/usr/bin/env python3
"""Flatclose lane on merge13 sources (bitmix.inc.c + holopress6.c
copies in this dir; merge13 dir untouched).
Format: hdr36 = hdr35 payload layout, cfg12 bits4-7 new:
 bit4 logit temperature 38/64 (mixer calibration shrink)
 bit5 OLS correction acc shift 10 (was 8)
 bit6 successor-map bits -1
 bit7 copy-stage weight ctx 896+cstage*8+actbk
Old (merge13) decoder clean-rejects hdr36 (hdr>35). New decoder
rejects cfg12 bits4-7 under hdr35 and hdr36 without them.
Trials (HP_FLATCLOSE=1, archive, after holes3 trials, exact
abort, gate = completed merge12/holes3 best): screenshot cfg
+temp, helix cfg +temp, flat cfg +all bits last.
Exact trim: skip APM table updates for APM-off stages (tables
never read when off; byte-identical every config).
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
# state fields
s=rep(s,"    int cfg10, cfg11, cfg12, cur_model;",
        "    int cfg10, cfg11, cfg12, cur_model; int fc; /* cfg12>>4 */")
s=rep(s,"    s->cfg11=lite?0:cfg11; s->cfg12=lite?0:cfg12;",
        "    s->cfg11=lite?0:cfg11; s->cfg12=lite?0:cfg12;\n"
        "    s->fc=lite?0:(cfg12>>4)&15;")
# smap -1 (bit6 -> fc&4)
s=rep(s,"      if(s->cfg11&2) for(int m=0;m<6;m++) s->sbits[m]++; }",
      "      if(s->cfg11&2) for(int m=0;m<6;m++) s->sbits[m]++;\n"
      "      if(s->fc&4) for(int m=0;m<6;m++) s->sbits[m]--; }")
# copy wctx (bit7 -> fc&8)
s=rep(s,"    if(wctx>=BM_NWCTX)wctx=BM_NSTAGE-1;",
      "    if((s->fc&8)&&copystage) wctx=896+cstage*8+s->actbk;\n"
      "    if(wctx>=BM_NWCTX)wctx=BM_NSTAGE-1;")
# temperature (bit4 -> fc&1)
s=rep(s,"    int logit=sum>>14;",
      "    int logit=sum>>14;\n"
      "    if(s->fc&1) logit=logit*38>>6; /* flatclose temperature */")
# APM update skip when off (exact)
s=rep(s,"""    { const uint8_t *ash=s->sh_apm[lit?0:1];
      bm_tab_upd_sh(&s->apm1,ap1,*bit,ash);
      bm_tab_upd_sh(&s->apm1,ap1+1,*bit,ash);
      bm_tab_upd_sh(&s->apm2,ap2,*bit,ash);
      bm_tab_upd_sh(&s->apm2,ap2+1,*bit,ash); }""",
"""    { const uint8_t *ash=s->sh_apm[lit?0:1];
      if(!(s->cfg12&1)){ bm_tab_upd_sh(&s->apm1,ap1,*bit,ash);
          bm_tab_upd_sh(&s->apm1,ap1+1,*bit,ash); }
      if(!(s->cfg12&2)){ bm_tab_upd_sh(&s->apm2,ap2,*bit,ash);
          bm_tab_upd_sh(&s->apm2,ap2+1,*bit,ash); } }""")
# OLS acc shift (bit5 -> fc&2)
s=rep(s,"                              :s->bias[ch][bctx])+(int)(acc>>8);",
      "                              :s->bias[ch][bctx])+(int)(acc>>((s->fc&2)?10:8));")
# decode ext6 + validation
s=rep(s,"            if(ext==2||ext==4||ext==5){ if(len<15) return 1; cfg10=data[9]; mb=10; }",
      "            if(ext==2||ext>=4){ if(len<15) return 1; cfg10=data[9]; mb=10; }")
s=rep(s,"            if(ext==4||ext==5){ if(len<16) return 1; cfg11=data[10]; mb=11; }",
      "            if(ext>=4){ if(len<16) return 1; cfg11=data[10]; mb=11; }")
s=rep(s,"            if(ext==5){ if(len<17) return 1; cfg12=data[11]; mb=12; } }",
      "            if(ext>=5){ if(len<17) return 1; cfg12=data[11]; mb=12; } }")
s=rep(s,"    BmState *s=malloc(sizeof(BmState));\n    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12);",
"""    if(ext==5&&(cfg12&0xF0)) return 1; /* flatclose bits need hdr36 */
    if(ext==6&&!(cfg12&0xF0)) return 1;
    if(ext>6) return 1;
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12);""")
# forced cfg hdr selection
s=rep(s,"        else if(hdr3&&cfg12)*hdr3=35;",
      "        else if(hdr3&&(cfg12&0xF0))*hdr3=36;\n"
      "        else if(hdr3&&cfg12)*hdr3=35;")
# flatclose trials after holes3 block
s=rep(s,"""    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}""",
"""    /* flatclose added trials (HP_FLATCLOSE=1 only; hdr36 cfg12
       bits4-7, exact abort, min-selection never-worse; gate:
       only refine a completed merge12/holes3 best). Screenshot
       + helix cfg with temperature bit, then flat cfg with all
       bits last (catastrophic off-class, abort-bounded). */
    if(use3&&merge12&&best&&getenv("HP_FLATCLOSE")
       &&atoi(getenv("HP_FLATCLOSE"))){
        static const int trials_fc[][12]={
            {0,207,255,0,9,160,42,143,40,18,1,26},
            {13,15,191,64,73,226,42,155,241,31,61,27},
            {2,15,253,0,9,64,36,159,248,191,29,255},
        };
        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_fc[t][0],trials_fc[t][1],trials_fc[t][2],
                trials_fc[t][3],trials_fc[t][4],trials_fc[t][5],
                trials_fc[t][6],trials_fc[t][7],trials_fc[t][8],
                trials_fc[t][9],trials_fc[t][10],trials_fc[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0);
            fprintf(stderr,"cand bitmix flatclose trial%d size=%zu\\n",
                    t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=36; }
            else free(p);
        }
    }
    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}""")
save("bitmix.inc.c",s)

h=load("holopress6.c")
h=rep(h,"""    if(getenv("HP_MERGE13")&&atoi(getenv("HP_MERGE13"))){""",
"""    /* flatclose: HP_FLATCLOSE=1 = merge13 + hdr36 archive
       trials (cfg12 bits4-7). Explicit lane env wins. */
    if(getenv("HP_FLATCLOSE")&&atoi(getenv("HP_FLATCLOSE"))){
        if(!getenv("HP_MERGE13")) setenv("HP_MERGE13","1",1);
    }
    if(getenv("HP_MERGE13")&&atoi(getenv("HP_MERGE13"))){""")
h=rep(h,'        if(hdr[3]>35){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);',
        '        if(hdr[3]>36){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);')
save("holopress6.c",h)
hh=load("harness.c")
hh=rep(hh,"if(n<9||(in[3]!=28&&(in[3]<30||in[3]>35))) return 1;",
          "if(n<9||(in[3]!=28&&(in[3]<30||in[3]>36))) return 1;")
save("harness.c",hh)
print("flatclose patched ok")
