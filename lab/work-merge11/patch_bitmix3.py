#!/usr/bin/env python3
"""Bitmix3: bitmix.merge10.inc.c -> bitmix.inc.c (hdr31 cfg9 ext).
cfg9: bits0-1 adaptation profile (0=legacy cprof,1/2/3=new),
bit2 copy-ext models 64-67, bit3 lit/id-ext models 68-71,
bits4-5 APM rate code literal stages, bits6-7 APM rate code
non-literal (copy/id/mtf) stages. cfg9=0 payload/decode
identical to merge10 hdr30. HP_BITMIX3=1 selects pruned+retuned
trial set; unset = exact merge10 12 trials.
Creator: Joshua Garrett Watts / Holowatts. Clean-room."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(BASE, "bitmix.merge10.inc.c")).read()
def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:90], s.count(old))
    s = s.replace(old, new)

rep("#define BM_NM 64 /* +12 copy-only (work-copybit) */",
    "#define BM_NM 72 /* +12 copy-only, +8 cfg9 ext (work-bitmix3) */")
rep("""    1<<18,1<<11,1<<12,1<<18,1<<12,1<<18};""",
    """    1<<18,1<<11,1<<12,1<<18,1<<12,1<<18,
    1<<12,1<<12,1<<11,1<<18,1<<11,1<<11,1<<11,1<<19};""")
# state fields
rep("""    int copyctx, prev_hit, prev2_hit;""",
    """    int copyctx, prev_hit, prev2_hit;
    int extctx, adaptprof, cur_copystage, apmrate2;
    size_t enc_limit;
    int runfine, segremfine, cand_agebk2;""")
# adaptation profiles in bm_tab_upd
rep("""static inline void bm_tab_upd(BmState*s,BmTab*t,int idx,int bit){
    int sh=2+s->rate; uint8_t n=t->n[idx];""",
    """static inline void bm_tab_upd(BmState*s,BmTab*t,int idx,int bit){
    int sh=2+s->rate; uint8_t n=t->n[idx];
    if(s->adaptprof){
        static const uint8_t thr[4][5]={
            {0,0,0,0,0},{2,8,32,128,224},{3,12,48,160,0},
            {4,12,32,96,192}};
        for(int k=0;k<5;k++){ int th=thr[s->adaptprof][k];
            if(th&&n>=th)sh++; }
        int diff=(bit<<14)-(int)t->p[idx];
        int d=diff>=0?(diff+(1<<(sh-1)))>>sh:-((-diff+(1<<(sh-1)))>>sh);
        int p=(int)t->p[idx]+d; if(p<2)p=2; if(p>16382)p=16382;
        t->p[idx]=(uint16_t)p; if(n<255)t->n[idx]=n+1; return; }""")
# weight init for ext models: default 512 already (m>=40 not special-cased)
# bm_bit: extmask + cur_copystage
rep("""    int wctx=stage;""",
    """    s->cur_copystage=copystage;
    unsigned extmask=0;
    if(copystage&&(s->extctx&4)) extmask|=0xF;
    if(!copystage&&(s->extctx&8)) extmask|=0xF0;
    int rng[4][2]; int nrng=0;
    rng[nrng][0]=0; rng[nrng++][1]=40;
    if(copystage&&(s->copyctx&27)){ rng[nrng][0]=40; rng[nrng++][1]=64; }
    if(extmask&0xF){ rng[nrng][0]=64; rng[nrng++][1]=68; }
    if(extmask&0xF0){ rng[nrng][0]=68; rng[nrng++][1]=72; }
    int wctx=stage;""")
# ext model indices, after copy models block
rep("""    } else for(int m=40;m<BM_NM;m++) idx[m]=0;""",
    """    } else for(int m=40;m<64;m++) idx[m]=0;
    if(extmask){
    int pc=s->prev_hit==0?0:s->prev_hit==2?1:
           s->prev_hit>=3&&s->prev_hit<=6?2:s->prev_hit==1?3:
           s->prev_hit==7||s->prev_hit==8?4:s->prev_hit==21?6:
           s->prev_hit>=22?7:5;
    int hc=s->hitabove==0?0:s->hitabove==2?1:
           s->hitabove>=3&&s->hitabove<=6?2:s->hitabove==1?3:
           s->hitabove==7||s->hitabove==8?4:s->hitabove==21?6:
           s->hitabove>=22?7:5;
    idx[64]=((s->cand_type*16+s->runfine)<<3)|(s->actbk&7);
    idx[65]=((s->cand_type*16+s->segremfine)<<2)|(pc&3);
    idx[66]=((s->cand_type*8+pc)<<3)|hc;
    idx[67]=(int)(((bm_hash32(s->cand_px
                    ^(uint32_t)(((s->x-s->y)&15)|(((s->x+s->y)&15)<<4))
                      *2654435761u
                    ^((uint32_t)cstage<<8) /* merge11: cstage<0 on lit stages, UB fix, value-identical */
                    ^(uint32_t)(s->cand_agebk2<<20)))
                  *0x9E3779B1u)>>(32-18));
    idx[68]=(((pc*16+sc)<<2)|ch)<<2|(s->actbk&3);
    idx[69]=(((hc*16+sc)<<2)|ch)<<2|(s->streakbk&3);
    { int sp=0; int rv[4]={s->wres,s->nres,s->nwres,s->neres};
      for(int k=0;k<4;k++) sp=sp*3+(rv[k]>0?2:rv[k]<0?0:1);
      idx[70]=(sp*16+sc); }
    idx[71]=(int)(((s->hbase[13]^(uint32_t)(stage<<8)
                    ^(uint32_t)node*40503u)*0x9E3779B1u)>>(32-19));
    } else for(int m=64;m<BM_NM;m++) idx[m]=0;""")
# mixer / update loops respect extmask
rep("""    for(int m=0;m<BM_NM;m++){
        if(!((actmask>>m)&1u)){ logits[m]=0; continue; }""",
    """    for(int r=0;r<nrng;r++) for(int m=rng[r][0];m<rng[r][1];m++){
        if(m<64?!((actmask>>m)&1u):!((extmask>>(m-64))&1u)){
            logits[m]=0; continue; }""")
rep("""    for(int m=0;m<BM_NM;m++)
        if((actmask>>m)&1u) bm_tab_upd(s,&s->tab[m],idx[m],*bit);""",
    """    for(int r=0;r<nrng;r++) for(int m=rng[r][0];m<rng[r][1];m++)
        if(m<64?((actmask>>m)&1u):((extmask>>(m-64))&1u))
            bm_tab_upd(s,&s->tab[m],idx[m],*bit);""")
rep("""    for(int m=0;m<BM_NM;m++){
        if(!((actmask>>m)&1u)) continue;""",
    """    for(int r=0;r<nrng;r++) for(int m=rng[r][0];m<rng[r][1];m++){
        if(m<64?!((actmask>>m)&1u):!((extmask>>(m-64))&1u)) continue;""")
# fine bucket helper + per-pixel fields
rep("""static inline int bm_freq_bk(int c){""",
    """static inline int bm_finebk(int v){
    return v<0?0:v<=4?v:v<=6?5:v<=8?6:v<=12?7:v<=16?8:v<=24?9:v<=32?10:
           v<=48?11:v<=64?12:v<=96?13:v<=128?14:15; }
static inline int bm_agebk2(long age){
    return age<=1?0:age<=2?1:age<=4?2:age<=8?3:age<=16?4:
           age<=32?5:age<=64?6:age<=128?7:age<=256?8:age<=512?9:
           age<=1024?10:age<=2048?11:age<=4096?12:age<=16384?13:
           age<=65536?14:15; }
static inline int bm_freq_bk(int c){""")
rep("""            s->runbk=run==0?0:run==1?1:run<=3?2:run<=7?3:run<=15?4:
                     run<=31?5:run<=63?6:7;""",
    """            s->runbk=run==0?0:run==1?1:run<=3?2:run<=7?3:run<=15?4:
                     run<=31?5:run<=63?6:7;
            s->runfine=bm_finebk(run);
            s->segremfine=bm_finebk(y&&s->seglen_prev[x]>0?
                s->seglen_prev[x]-s->segoff_prev[x]-1:0);""")
# spos for all 6 maps + candidate source age
rep("            uint32_t spos[3];", "            uint32_t spos[6]={0,0,0,0,0,0};")
rep("""                if(s->copyctx&16){ uint32_t dp;
                    succx[0]=bm_smap_get(s,3,
                        ((uint64_t)s->cW<<32)|s->cNW,&succx_hit[0],&dp);
                    succx[1]=bm_smap_get(s,4,
                        ((uint64_t)s->cNW<<32)|s->cN,&succx_hit[1],&dp);
                    succx[2]=bm_smap_get(s,5,
                        ((uint64_t)s->cN<<32)|s->cNE,&succx_hit[2],&dp); }""",
    """                if(s->copyctx&16){
                    succx[0]=bm_smap_get(s,3,
                        ((uint64_t)s->cW<<32)|s->cNW,&succx_hit[0],&spos[3]);
                    succx[1]=bm_smap_get(s,4,
                        ((uint64_t)s->cNW<<32)|s->cN,&succx_hit[1],&spos[4]);
                    succx[2]=bm_smap_get(s,5,
                        ((uint64_t)s->cN<<32)|s->cNE,&succx_hit[2],&spos[5]); }""")
rep("""                        if(s->copyctx&2)
                            bm_col_lookup(s,cands[ci],(long)i,
                                          &s->cand_age_bk,
                                          &s->cand_freq_bk);
                        else { s->cand_age_bk=0; s->cand_freq_bk=0; }""",
    """                        if(s->copyctx&2)
                            bm_col_lookup(s,cands[ci],(long)i,
                                          &s->cand_age_bk,
                                          &s->cand_freq_bk);
                        else { s->cand_age_bk=0; s->cand_freq_bk=0; }
                        { int t=ord[ci]; long age;
                          if(t==0)age=1; else if(t==1)age=s->match_off;
                          else if(t==2)age=w;
                          else if(t>=3&&t<=6)age=(long)i-spos[0];
                          else if(t==7)age=w+1; else if(t==8)age=w-1;
                          else if(t==9||t==11||t==12||t==13)
                              age=(long)i-spos[1];
                          else if(t==10||t==14||t==15)
                              age=(long)i-spos[2];
                          else if(t==16)age=2; else if(t==17)age=2L*w;
                          else if(t>=18)age=(long)i-spos[t-15];
                          else age=1<<20;
                          if(age<0)age=1<<20;
                          s->cand_agebk2=bm_agebk2(age); }""")
rep("    for(int y=0;y<h;y++){\n        s->y=y;",
    "    for(int y=0;y<h;y++){\n        if(s->enc&&s->enc_limit&&s->enc->out_len>=s->enc_limit)"
    " return 2; /* exact abort: payload only grows */\n        s->y=y;")
# apply_cfg cfg9
rep("""static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,
                         int cfg5,int cfg6,int cfg7,int cfg8){""",
    """static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,
                         int cfg5,int cfg6,int cfg7,int cfg8,int cfg9){""")
rep("""    s->apmrate=1;""",
    """    s->extctx=cfg9; s->adaptprof=cfg9&3;
    { static const int apml[4]={1,2,3,4};
      static const int apmn[4]={1,2,6,10};
      s->apmrate=apml[(cfg9>>4)&3];
      s->apmrate2=apmn[(cfg9>>6)&3]; }""")
rep("    { int sv=s->rate; s->rate=s->apmrate; /* APM adaptation */",
    "    { int sv=s->rate; s->rate=lit?s->apmrate:s->apmrate2;")
# encode_cfg cfg9
rep("""static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,int cfg8,unsigned mask,
                                  size_t*out_len){""",
    """static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,int cfg8,int cfg9,unsigned mask,
                                  size_t limit,size_t*out_len){""")
rep("    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8);\n    s->mask=mask;",
    "    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9);\n    s->mask=mask;")
rep("""    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+(size_t)nconst*2;""",
    """    if(cfg9&&!cfg8) cfg8=32; /* cfg9 needs cfg8 carrier */
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+(cfg9?1:0)+(size_t)nconst*2;""")
rep("""    if(cfg8) out[mb++]=(uint8_t)cfg8;""",
    """    if(cfg8) out[mb++]=(uint8_t)cfg8;
    if(cfg9) out[mb++]=(uint8_t)cfg9;""")
rep("    s->enc=&enc;", "    s->enc=&enc; s->enc_limit=limit;")
# decode ext flag
rep("static int bitmix_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){",
    """static int bitmix_decode2(const uint8_t*data,size_t len,uint32_t*px,int w,int h,int ext){""")
rep("""    int cfg7=0, cfg8=0; size_t mb=6;
    if((cfg5&7)==5){ if(len<12) return 1; cfg7=data[6]; mb=7;
        if(((cfg7>>5)&7)==7){ if(len<13) return 1;
            cfg8=data[7]; mb=8; } }""",
    """    int cfg7=0, cfg8=0, cfg9=0; size_t mb=6;
    if((cfg5&7)==5){ if(len<12) return 1; cfg7=data[6]; mb=7;
        if(((cfg7>>5)&7)==7){ if(len<13) return 1;
            cfg8=data[7]; mb=8;
            if(ext){ if(len<14) return 1; cfg9=data[8]; mb=9; } } }
    else if(ext) return 1;""")
rep("    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8);\n    memcpy(&s->mask,data+mb,4);",
    "    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9);\n    memcpy(&s->mask,data+mb,4);")
# encode entry: encode2 with hdr out, trial sets
rep("""static uint8_t *bitmix_encode(uint32_t*px,int w,int h,size_t*out_len){""",
    """static int bitmix_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    return bitmix_decode2(data,len,px,w,h,0); }
static uint8_t *bitmix_encode3(uint32_t*px,int w,int h,size_t*out_len,int*hdr3,size_t host_limit){
    if(hdr3)*hdr3=30;""")
rep("""        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8);
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,mask,out_len); }""",
    """        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9);
        if(hdr3&&cfg9)*hdr3=31;
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,cfg9,mask,0,out_len); }""")
# trial table: 9-wide, legacy 12 + bitmix3 set
old_trials = s[s.index("    static const int trials[][8]={"):s.index("    int nt=hp_env_int")]
new_trials = """    static const int trials[][9]={
        {1,15,255,32,9,64,34,0,0},
        {1,15,255,32,9,96,42,0,0},
        {13,15,255,32,73,66,42,0,0},
        {13,15,255,32,201,66,42,0,0},
        {0,15,255,32,9,64,34,0,0},
        {81,13,255,0,41,0,0,0,0},
        {76,13,255,0,73,0,0,0,0},
        {1,15,255,32,9,32,34,0,0},
        {1,15,255,32,9,64,34,255,0},
        {1,15,255,32,9,96,42,239,0},
        {13,15,255,32,73,66,42,255,0},
        {13,15,255,32,201,66,42,239,0},
    };
    /* work-bitmix3 set (HP_BITMIX3=1): 4 retuned trials, exact abort; legacy trials
       pruned corpus-exact (never won 32), risk in RESULTS */
    static const int trials3[][9]={
        {1,15,255,0,9,64,36,255,104},
        {1,15,255,0,9,224,42,239,40},
        {13,15,255,64,73,194,42,255,241},
        {13,15,255,0,201,66,42,239,241},
    };
    int use3=getenv("HP_BITMIX3")&&atoi(getenv("HP_BITMIX3"));
    const int (*tr)[9]=use3?trials3:trials;
    int ntr=use3?(int)(sizeof(trials3)/sizeof(trials3[0]))
                :(int)(sizeof(trials)/sizeof(trials[0]));
"""
s = s.replace(old_trials, new_trials)
rep("""    int nt=hp_env_int("HP_BITMIX_TRIALS",12);
    if(nt>12)nt=12; if(nt<1)nt=1;
    uint8_t *best=NULL; size_t best_len=0;""",
    """    int nt=hp_env_int("HP_BITMIX_TRIALS",ntr);
    if(nt>ntr)nt=ntr; if(nt<1)nt=1;
    uint8_t *best=NULL; size_t best_len=0; int best_hdr=30;""")
rep("""        uint8_t *p=bitmix_encode_cfg(px,w,h,trials[t][0],trials[t][1],
                                     trials[t][2],trials[t][3],
                                     trials[t][4],trials[t][5],
                                     trials[t][6],trials[t][7],
                                     mask,&len);
        fprintf(stderr,"cand bitmix trial%d cfg%d,%d,%d,%d,%d,%d,%d,%d "
                "size=%zu\\n",t,trials[t][0],trials[t][1],
                trials[t][2],trials[t][3],trials[t][4],trials[t][5],
                trials[t][6],trials[t][7],p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);""",
    """        uint8_t *p=bitmix_encode_cfg(px,w,h,tr[t][0],tr[t][1],
                                     tr[t][2],tr[t][3],
                                     tr[t][4],tr[t][5],
                                     tr[t][6],tr[t][7],tr[t][8],mask,
                                     use3?(best&&(!host_limit||
                                           best_len<host_limit)?best_len
                                           :host_limit):0,&len);
        fprintf(stderr,"cand bitmix trial%d cfg%d,%d,%d,%d,%d,%d,%d,%d,%d "
                "size=%zu\\n",t,tr[t][0],tr[t][1],
                tr[t][2],tr[t][3],tr[t][4],tr[t][5],
                tr[t][6],tr[t][7],tr[t][8],p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            best_hdr=tr[t][8]?31:30; }
        else free(p);""")
rep("""    *out_len=best_len;
    return best;
}""",
    """    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}
static uint8_t *bitmix_encode2(uint32_t*px,int w,int h,size_t*out_len,int*hdr3){
    return bitmix_encode3(px,w,h,out_len,hdr3,0); }
static uint8_t *bitmix_encode(uint32_t*px,int w,int h,size_t*out_len){
    return bitmix_encode2(px,w,h,out_len,NULL); }""")
tmp = os.path.join(BASE, "bitmix.inc.c.tmp")
open(tmp, "w").write(s)
os.replace(tmp, os.path.join(BASE, "bitmix.inc.c"))
print("patched ok", len(s))
