#!/usr/bin/env python3
"""Experiment knobs HP_FH bitmask on bitmix3 bitmix.inc.c (screening
only; winners move to cfg10/hdr32 in patch_flathost.py).
Creator: Joshua Garrett Watts / Holowatts."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(BASE, "bitmix.inc.c")).read()
def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:100], s.count(old))
    s = s.replace(old, new)

rep("#define BM_NM 72 /* +12 copy-only, +8 cfg9 ext (work-bitmix3) */",
    "#define BM_NM 88 /* +12 copy, +8 cfg9 ext, +16 fh exp */")
rep("""    1<<19,1<<18,1<<12,1<<16,1<<16,1<<14,
    1<<12,1<<12,1<<14,1<<11,1<<18,1<<18,
    1<<12,1<<14,1<<12,1<<19,1<<18,1<<12,
    1<<18,1<<11,1<<12,1<<18,1<<12,1<<18,
    1<<12,1<<12,1<<11,1<<18,1<<11,1<<11,1<<11,1<<19};""",
"""    1<<19,1<<18,1<<13,1<<16,1<<16,1<<14,
    1<<12,1<<12,1<<14,1<<12,1<<18,1<<18,
    1<<13,1<<14,1<<13,1<<19,1<<18,1<<12,
    1<<18,1<<12,1<<12,1<<18,1<<12,1<<18,
    1<<12,1<<12,1<<11,1<<18,1<<11,1<<11,1<<11,1<<19,
    1<<12,1<<18,1<<11,1<<19,1<<19,1<<12,1<<18,1<<10,
    1<<9,1<<12,1<<18,1<<13,1<<13,1<<12,1<<12,1<<18};""")
rep("typedef struct { uint64_t key; uint32_t val[4]; uint32_t pos; } BmSEnt;",
    "typedef struct { uint64_t key; uint32_t val[8]; uint32_t pos; } BmSEnt;")
rep("    BmTab tab[BM_NM]; BmTab apm1, apm2;",
    "    BmTab tab[BM_NM]; BmTab apm1, apm2, apm3;\n"
    "    int fh, cur_model, colbits;\n"
    "    int16_t bias81[4][81]; int type_ema[32];\n"
    "    int cand_freqfine, cand_agefine;")
rep("    uint32_t hbase[14];", "    uint32_t hbase[16];")

# --- bm_tab_upd rewrite: per-group rate + APM cprof ---
old_upd = s[s.index("static inline void bm_tab_upd"):s.index("static int bm_fdiv2")]
new_upd = """static inline int bm_ishash(int m){
    static const uint8_t h[88]={
      0,0,0,0,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,
      0,0,1,1,1,0,1,0,1,1,0,0,0,1,0,0,1,1,0,0,1,0,0,0,
      0,0,1,1,0,0,0,1,1,0,0,1,0,1,0,0,0,0,0,0,0,1,0,1,
      0,1,1,0,1,0,0,0,0,1,0,0,0,0,0,1};
    return m>=0&&m<88?h[m]:0; }
static inline void bm_tab_upd(BmState*s,BmTab*t,int idx,int bit){
    int sh=2+s->rate; uint8_t n=t->n[idx];
    if(s->fh&&s->cur_model>=0){
        int m=s->cur_model;
        if(bm_ishash(m)){ if(s->fh&16)sh++; if(s->fh&32)sh--; }
        else { if(s->fh&128)sh++; if(s->fh&64)sh--; }
        if(m>=40&&m<64){ if(s->fh&16777216)sh++;
                         if(s->fh&33554432)sh--; }
        if(sh<1)sh=1; }
    if(s->cur_model<0&&(s->fh&268435456)){
        if(n>=4)sh++; if(n>=16)sh++; if(n>=64)sh++; if(n>=192)sh++; }
    else if(s->adaptprof){
        static const uint8_t thr[4][5]={
            {0,0,0,0,0},{2,8,32,128,224},{3,12,48,160,0},
            {4,12,32,96,192}};
        for(int k=0;k<5;k++){ int th=thr[s->adaptprof][k];
            if(th&&n>=th)sh++; } }
    else if(s->cur_model>=0||!(s->fh&268435456)){
        if(s->cprof==1){ if(n>=8)sh++; if(n>=32)sh++; if(n>=128)sh++; }
        else if(s->cprof==2){ if(n>=2)sh++; if(n>=6)sh++;
            if(n>=16)sh++; if(n>=48)sh++; if(n>=128)sh++; }
        else if(s->cprof==0){ if(n>=4)sh++; if(n>=16)sh++;
            if(n>=64)sh++; if(n>=192)sh++; } }
    int diff=(bit<<14)-(int)t->p[idx];
    int d=diff>=0?(diff+(1<<(sh-1)))>>sh:-((-diff+(1<<(sh-1)))>>sh);
    int p=(int)t->p[idx]+d; if(p<2)p=2; if(p>16382)p=16382;
    t->p[idx]=(uint16_t)p; if(n<255)t->n[idx]=n+1; }
"""
s = s.replace(old_upd, new_upd)

# --- state init ---
rep("""static int bm_state_init(BmState*s,int w){
    memset(s,0,sizeof(*s));
    for(int m=0;m<BM_NM;m++) bm_tab_init(&s->tab[m],bm_sizes[m]);
    bm_tab_init(&s->apm1,BM_NWCTX*33);
    bm_tab_init(&s->apm2,768*33);""",
"""static int bm_state_init(BmState*s,int w){
    memset(s,0,sizeof(*s));
    s->fh=getenv("HP_FH")?atoi(getenv("HP_FH")):0;
    s->cur_model=-1;
    for(int m=0;m<BM_NM;m++)
        bm_tab_init(&s->tab[m],bm_sizes[m]<<((s->fh&4096)&&bm_ishash(m)?1:0));
    bm_tab_init(&s->apm1,BM_NWCTX*3*33);
    bm_tab_init(&s->apm2,768*33);
    bm_tab_init(&s->apm3,256*33);
    for(int i=0;i<256;i++) for(int j=0;j<33;j++)
        s->apm3.p[i*33+j]=(uint16_t)bm_squash((j-16)*128);
    for(int i=0;i<32;i++) s->type_ema[i]=64;
    if(s->fh&65536){ /* stage prior init for models 0/31 */
        for(int st=0;st<160;st++){
            int p=8192;
            if(st==0)p=11264; else if(st==1)p=6144;
            else if(st<12)p=4096; else if(st>=144)p=4096;
            else if(st>=48&&st<128){ int sc=(st-48)%20;
                p=sc==0?12288:sc==1?8192:sc<=10?6144:8192; }
            for(int nd=0;nd<256;nd++) s->tab[0].p[(st<<8)|nd]=(uint16_t)p;
            for(int k=0;k<128;k++) s->tab[31].p[(st<<7)|k]=(uint16_t)p; } }""")

rep("""        for(int m=0;m<BM_NM;m++)
            s->wgt[i][m]=(m==4||m==26)?768:(m>=12&&m<=16)?640:
                         (m==0||m==31)?384:(m>=32&&m<40)?384:512; }""",
"""        for(int m=0;m<BM_NM;m++){
            s->wgt[i][m]=(m==4||m==26)?768:(m>=12&&m<=16)?640:
                         (m==0||m==31)?384:(m>=32&&m<40)?384:512;
            if((s->fh&536870912)&&bm_ishash(m)) s->wgt[i][m]=256; } }""")
rep("""    for(int i=0;i<BM_NWCTX;i++){
        for(int j=0;j<33;j++)
            s->apm1.p[i*33+j]=(uint16_t)bm_squash((j-16)*128);""",
"""    for(int i=0;i<BM_NWCTX*3;i++)
        for(int j=0;j<33;j++)
            s->apm1.p[i*33+j]=(uint16_t)bm_squash((j-16)*128);
    for(int i=0;i<BM_NWCTX;i++){""")
rep("    static const int sbits[6]={19,18,18,18,18,18};\n    for(int m=0;m<6;m++){",
    "    int sbits[6]={19,18,18,18,18,18};\n"
    "    if(s->fh&2048) for(int m=0;m<6;m++) sbits[m]++;\n"
    "    for(int m=0;m<6;m++){")
rep("""    s->col_c=malloc(sizeof(uint32_t)*(1<<19));
    s->col_pos=malloc(sizeof(int32_t)*(1<<19));
    s->col_cnt=calloc(1<<19,4);
    for(int i=0;i<(1<<19);i++) s->col_pos[i]=-1;""",
"""    s->colbits=(s->fh&1048576)?21:19;
    s->col_c=malloc(sizeof(uint32_t)*(1<<s->colbits));
    s->col_pos=malloc(sizeof(int32_t)*(1<<s->colbits));
    s->col_cnt=calloc(1<<s->colbits,4);
    for(int i=0;i<(1<<s->colbits);i++) s->col_pos[i]=-1;""")
rep("    free(s->apm1.p); free(s->apm1.n); free(s->apm2.p); free(s->apm2.n);",
    "    free(s->apm1.p); free(s->apm1.n); free(s->apm2.p); free(s->apm2.n);\n"
    "    free(s->apm3.p); free(s->apm3.n);")
rep("""static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key){
    static const int sbits[6]={19,18,18,18,18,18};""",
"""static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key){
    int sbits[6]={19,18,18,18,18,18};
    if(s->fh&2048) for(int k=0;k<6;k++) sbits[k]++;""")
rep("""    if(e->key!=key){ e->key=key;
        e->val[0]=e->val[1]=e->val[2]=e->val[3]=val; }
    else { int k=0; while(k<4&&e->val[k]!=val)k++;
        if(k==4)k=3;""",
"""    if(e->key!=key){ e->key=key;
        for(int k=0;k<8;k++) e->val[k]=val; }
    else { int k=0; while(k<8&&e->val[k]!=val)k++;
        if(k==8)k=7;""")

# --- bm_bit: ranges, wctx, idx72-87, apm, updates ---
rep("""    if(extmask&0xF){ rng[nrng][0]=64; rng[nrng++][1]=68; }
    if(extmask&0xF0){ rng[nrng][0]=68; rng[nrng++][1]=72; }""",
"""    if(extmask&0xF){ rng[nrng][0]=64; rng[nrng++][1]=68; }
    if(extmask&0xF0){ rng[nrng][0]=68; rng[nrng++][1]=72; }
    if(lit&&(s->fh&131072)){ rng[nrng][0]=72; rng[nrng++][1]=76; }
    if(lit&&(s->fh&262144)){ rng[nrng][0]=76; rng[nrng++][1]=80; }
    if(copystage&&(s->fh&524288)){ rng[nrng][0]=80; rng[nrng++][1]=84; }
    if(copystage&&(s->fh&67108864)){ rng[nrng][0]=84; rng[nrng++][1]=88; }""")
rep("    int rng[4][2]; int nrng=0;", "    int rng[8][2]; int nrng=0;")
rep("""    else if(s->rich) wctx=stage+BM_NSTAGE*(s->actbk>>1);""",
"""    else if(lit&&(s->fh&512)) wctx=stage+BM_NSTAGE*(s->actbk>>1);
    else if(s->rich) wctx=stage+BM_NSTAGE*(s->actbk>>1);""")
rep("    } else for(int m=64;m<BM_NM;m++) idx[m]=0;",
"""    } else for(int m=64;m<72;m++) idx[m]=0;
    if(s->fh&(131072|262144|524288|67108864)){
    int pc2=s->prev_hit==0?0:s->prev_hit==2?1:
           s->prev_hit>=3&&s->prev_hit<=6?2:s->prev_hit==1?3:
           s->prev_hit==7||s->prev_hit==8?4:s->prev_hit==21?6:
           s->prev_hit>=22?7:5;
    int hc2=s->hitabove==0?0:s->hitabove==2?1:
           s->hitabove>=3&&s->hitabove<=6?2:s->hitabove==1?3:
           s->hitabove==7||s->hitabove==8?4:s->hitabove==21?6:
           s->hitabove>=22?7:5;
    idx[72]=((bm_magbk(s->wres)*8+bm_magbk(s->nres))*16+sc)*4+ch;
    idx[73]=(int)(((bm_hash32((uint32_t)(s->wres*512+s->nres+262144)
                    ^(uint32_t)(s->prevres*131+65536)
                    ^(uint32_t)(ch<<4)^(uint32_t)sc
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-18));
    { int d1=s->wv>s->nwv?s->wv-s->nwv:s->nwv-s->wv;
      int d2=s->nv>s->nwv?s->nv-s->nwv:s->nwv-s->nv;
      int dir=d1*2<d2?0:d2*2<d1?1:2;
      idx[74]=((dir*8+(s->actbk&7))*16+sc)*4+ch; }
    idx[75]=(int)(((s->hbase[14]^(uint32_t)(stage<<8)
                    ^(uint32_t)node*40503u)*0x9E3779B1u)>>(32-19));
    idx[76]=(int)(((s->hbase[15]^(uint32_t)(stage<<8)
                    ^(uint32_t)node*131u)*0x9E3779B1u)>>(32-19));
    idx[77]=((s->segrembk*8+s->segoffbk)*16+sc)*4+ch;
    idx[78]=(int)(((bm_hash32(((s->cW>>3)&0x1F1F1F1Fu)*0x9E3779B1u^
                    ((s->cN>>3)&0x1F1F1F1Fu)^((s->cNW>>3)&0x1F1F1F1Fu)
                    ^(uint32_t)(stage<<8)^(uint32_t)node))
                  *0x9E3779B1u)>>(32-18));
    idx[79]=((s->streakbk*16+sc)*4+ch);
    idx[80]=(s->cand_type&31)*8+((s->type_ema[s->cand_type&31]>>5)>7?7:
            (s->type_ema[s->cand_type&31]>>5));
    idx[81]=(((s->cand_type&31)*8+pc2)*8+hc2);
    idx[82]=(int)(((bm_hash32(s->cand_px^(s->cNW*0x9E3779B1u)
                    ^(s->cNE*0x85EBCA6Bu)^(uint32_t)(cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    idx[83]=(((s->vote1&15)*8+(s->nvotes&7))<<5)|(s->cand_type&31);
    idx[84]=((s->runfine*16+s->segremfine)<<5)|(s->cand_type&31);
    idx[85]=(((s->cand_type&31)*16+s->cand_freqfine)<<3)|(s->actbk&7);
    idx[86]=(((s->cand_type&31)*16+s->cand_agefine)<<3)|(s->actbk&7);
    idx[87]=(int)(((bm_hash32((s->cand_px^s->matchpx)*0x9E3779B1u
                    ^(s->cand_px^(s->succ_hit[0]?s->succ[0]:0))
                    ^(uint32_t)(s->prev_hit*40503u)
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-18));
    } else for(int m=72;m<BM_NM;m++) idx[m]=0;""")
# mask conditions m>=72 active
s = s.replace("if(m<64?!((actmask>>m)&1u):!((extmask>>(m-64))&1u)){",
              "if(m<64?!((actmask>>m)&1u):m<72?!((extmask>>(m-64))&1u):0){")
s = s.replace("if(m<64?((actmask>>m)&1u):((extmask>>(m-64))&1u))\n            bm_tab_upd(s,&s->tab[m],idx[m],*bit);",
              "if(m<64?((actmask>>m)&1u):m<72?((extmask>>(m-64))&1u):1){\n"
              "            s->cur_model=m; bm_tab_upd(s,&s->tab[m],idx[m],*bit); }")
s = s.replace("if(m<64?!((actmask>>m)&1u):!((extmask>>(m-64))&1u)) continue;",
              "if(m<64?!((actmask>>m)&1u):m<72?!((extmask>>(m-64))&1u):0) continue;")
assert "m<72" in s
# hash table x2: idx shift for hash models when fh4096 -- handled by
# widening idx: multiply hash idx by 2 + bit from hash; simpler: in
# bm_bit after idx compute, if fh4096 for hash m idx[m]=(idx[m]<<1)|((idx[m]>>3)&1)
rep("    int logits[BM_NM]; long sum=0;",
"""    if(s->fh&4096) for(int m=0;m<BM_NM;m++)
        if(bm_ishash(m)) idx[m]=(idx[m]<<1)|((idx[m]>>5)&1);
    int logits[BM_NM]; long sum=0;""")
# APM1 stageclass split + rich APM2 decouple + APM3
rep("""    int ap1=wctx*33+(xx>>7); if(ap1>wctx*33+31)ap1=wctx*33+31;""",
"""    int ap1ctx=wctx+((s->fh&8388608)?BM_NWCTX*(copystage?0:lit?2:1):0);
    int ap1=ap1ctx*33+(xx>>7); if(ap1>ap1ctx*33+31)ap1=ap1ctx*33+31;""")
rep("""    int ap2ctx=(copystage&&(s->copyctx&4)&&!s->rich)?
        256+cstage*16+(s->actbk<<1)+(s->prev_hit==s->cand_type)
        :s->rich?""",
"""    int ap2ctx=(copystage&&(s->copyctx&4)&&!s->rich)?
        256+cstage*16+(s->actbk<<1)+(s->prev_hit==s->cand_type)
        :(s->rich||(s->fh&256))?""")
rep("""    p=s->apm2.p[ap2]+(((int)s->apm2.p[ap2+1]-s->apm2.p[ap2])*(yy&127)>>7);
    if(p<2)p=2; if(p>16382)p=16382;""",
"""    p=s->apm2.p[ap2]+(((int)s->apm2.p[ap2+1]-s->apm2.p[ap2])*(yy&127)>>7);
    if(p<2)p=2; if(p>16382)p=16382;
    int ap3=0;
    if(s->fh&1024){
        int lg3=bm_stretch(p);
        int zz=lg3+2048; if(zz<0)zz=0; if(zz>4095)zz=4095;
        int ap3ctx=((copystage?0:lit?2:1)*8+(s->actbk&7))*4+(sc&3);
        ap3=ap3ctx*33+(zz>>7); if(ap3>ap3ctx*33+31)ap3=ap3ctx*33+31;
        p=s->apm3.p[ap3]+(((int)s->apm3.p[ap3+1]-s->apm3.p[ap3])*(zz&127)>>7);
        if(p<2)p=2; if(p>16382)p=16382; }""")
rep("""    { int sv=s->rate; s->rate=lit?s->apmrate:s->apmrate2;
      bm_tab_upd(s,&s->apm1,ap1,*bit);
      bm_tab_upd(s,&s->apm1,ap1+1,*bit);
      bm_tab_upd(s,&s->apm2,ap2,*bit);
      bm_tab_upd(s,&s->apm2,ap2+1,*bit);
      s->rate=sv; }""",
"""    { int sv=s->rate; s->rate=lit?s->apmrate:s->apmrate2;
      s->cur_model=-1;
      bm_tab_upd(s,&s->apm1,ap1,*bit);
      bm_tab_upd(s,&s->apm1,ap1+1,*bit);
      bm_tab_upd(s,&s->apm2,ap2,*bit);
      bm_tab_upd(s,&s->apm2,ap2+1,*bit);
      if(s->fh&1024){ bm_tab_upd(s,&s->apm3,ap3,*bit);
                      bm_tab_upd(s,&s->apm3,ap3+1,*bit); }
      s->rate=sv; }
    if(copystage&&(s->fh&524288)){
        int t=s->cand_type&31;
        s->type_ema[t]+=(((*bit)<<8)-s->type_ema[t])>>4; }""")
rep("""        int dw=(int)(((long)err*logits[m])>>s->wshift);
        int nw=W[m]+dw; if(nw>4096)nw=4096; if(nw<-2048)nw=-2048;""",
"""        int ws=s->wshift+(copystage?((s->fh&1)?1:0)-((s->fh&2)?1:0)
                          :lit?((s->fh&4)?1:0)-((s->fh&8)?1:0):0);
        int dw=(int)(((long)err*logits[m])>>ws);
        int nw=W[m]+dw;
        int hi=(s->fh&32768)?2048:4096, lo=(s->fh&32768)?-1024:-2048;
        if(nw>hi)nw=hi; if(nw<lo)nw=lo;""")

# --- col lookup fine buckets + colbits ---
rep("""static void bm_col_lookup(BmState*s,uint32_t c,long i,
                          int*age_bk,int*freq_bk){
    uint32_t h=bm_hash32(c)&((1u<<19)-1);""",
"""static void bm_col_lookup(BmState*s,uint32_t c,long i,
                          int*age_bk,int*freq_bk){
    s->cand_freqfine=0; s->cand_agefine=0;
    uint32_t h=bm_hash32(c)&((1u<<s->colbits)-1);""")
rep("""        if(s->col_c[h]==c){
            *age_bk=bm_age_bk(i-(long)s->col_pos[h]);
            *freq_bk=bm_freq_bk(s->col_cnt[h]); return; }
        h=(h+1)&((1u<<19)-1); }""",
"""        if(s->col_c[h]==c){
            *age_bk=bm_age_bk(i-(long)s->col_pos[h]);
            *freq_bk=bm_freq_bk(s->col_cnt[h]);
            s->cand_agefine=bm_agebk2(i-(long)s->col_pos[h]);
            { int cc=s->col_cnt[h],f=0; while(cc>1&&f<15){cc>>=1;f++;}
              s->cand_freqfine=f; }
            return; }
        h=(h+1)&((1u<<s->colbits)-1); }""")
rep("""static void bm_col_update(BmState*s,uint32_t c,long i){
    uint32_t h0=bm_hash32(c)&((1u<<19)-1), h=h0;""",
"""static void bm_col_update(BmState*s,uint32_t c,long i){
    uint32_t h0=bm_hash32(c)&((1u<<s->colbits)-1), h=h0;""")
rep("        h=(h+1)&((1u<<19)-1); }\n    s->col_c[h0]=c;",
    "        h=(h+1)&((1u<<s->colbits)-1); }\n    s->col_c[h0]=c;")

# --- walk: hbase14/15, extra candidates, bias81, ols clamp, ch order ---
rep("            s->hbase[13]=bm_hash32(s->cWWW^s->cNNN*3u^s->cW*5u);",
"""            s->hbase[13]=bm_hash32(s->cWWW^s->cNNN*3u^s->cW*5u);
            s->hbase[14]=bm_hash32(s->cW*0x9E3779B1u^s->cNW);
            s->hbase[15]=bm_hash32(s->cN*0x9E3779B1u^s->cNE);""")
rep("""                uint32_t call_[21]={s->cW,s->matchpx,s->cN,succslot[0],
                    succslot[1],succslot[2],succslot[3],s->cNW,s->cNE,
                    s->succ[1],s->succ[2],succw1,
                    succw23[0],succw23[1],succn12[0],succn12[1],
                    s->cWW,s->cNN,succx[0],succx[1],succx[2]};""",
"""                uint32_t succslot47[4];
                { BmSEnt*e0=bm_smap_ent(s,0,((uint64_t)s->cW<<32)|s->cN);
                  for(int k=0;k<4;k++) succslot47[k]=e0->val[4+k]; }
                uint32_t call_[29]={s->cW,s->matchpx,s->cN,succslot[0],
                    succslot[1],succslot[2],succslot[3],s->cNW,s->cNE,
                    s->succ[1],s->succ[2],succw1,
                    succw23[0],succw23[1],succn12[0],succn12[1],
                    s->cWW,s->cNN,succx[0],succx[1],succx[2],
                    succslot47[0],succslot47[1],succslot47[2],succslot47[3],
                    s->cWWW,s->cNNN,
                    (x>1&&y)?px[i-w-2]:0,(y&&x+2<w)?px[i-w+2]:0};""")
rep("""                int chall[21]={x>0,s->match_len>0&&(long)i>=s->match_off,
                    y>0,s->succ_hit[0],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,x&&y,y>0,
                    s->succ_hit[1],s->succ_hit[2],
                    s->succ_hit[1]&&slotok,
                    s->succ_hit[1]&&slotok,s->succ_hit[1]&&slotok,
                    s->succ_hit[2]&&slotok,s->succ_hit[2]&&slotok,
                    x>1,y>1,succx_hit[0],succx_hit[1],succx_hit[2]};""",
"""                int chall[29]={x>0,s->match_len>0&&(long)i>=s->match_off,
                    y>0,s->succ_hit[0],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,x&&y,y>0,
                    s->succ_hit[1],s->succ_hit[2],
                    s->succ_hit[1]&&slotok,
                    s->succ_hit[1]&&slotok,s->succ_hit[1]&&slotok,
                    s->succ_hit[2]&&slotok,s->succ_hit[2]&&slotok,
                    x>1,y>1,succx_hit[0],succx_hit[1],succx_hit[2],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    x>2,y>2,x>1&&y,y>0&&x+2<w};""")
rep("                int ord[21]; int no=0;", "                int ord[29]; int no=0;")
rep("                if(s->copyx) for(int k=12;k<18;k++)ord[no++]=k;",
"""                if(s->copyx) for(int k=12;k<18;k++)ord[no++]=k;
                if(s->fh&2097152) for(int k=21;k<25;k++)ord[no++]=k;
                if(s->fh&4194304) for(int k=25;k<29;k++)ord[no++]=k;""")
rep("                uint32_t cands[21]; int chit[21];",
    "                uint32_t cands[29]; int chit[29];")
# cand_type remap for extra candidates: ord>=21 -> family codes
rep("                        s->cand_px=cands[ci]; s->cand_type=ord[ci];",
"""                        s->cand_px=cands[ci];
                        s->cand_type=ord[ci]>=21&&ord[ci]<25?ord[ci]-9:
                            ord[ci]==25?16:ord[ci]==26?17:
                            ord[ci]==27?12:ord[ci]==28?13:ord[ci];""")
rep("                    if(bit){ done=1; cur=cands[ci]; hit_ci=ord[ci]; }",
"""                    if(bit){ done=1; cur=cands[ci];
                        hit_ci=ord[ci]>=21&&ord[ci]<25?ord[ci]-9:
                            ord[ci]==25?16:ord[ci]==26?17:
                            ord[ci]==27?12:ord[ci]==28?13:ord[ci]; }""")
rep("                int bctx=((g1/3)*3+(g2/3))*3+(g3/3);",
"""                int bctx=((g1/3)*3+(g2/3))*3+(g3/3);
                int bctx81=((g1/3)*3+(g2/3))*9+g3;""")
rep("                int pred=med+s->bias[ch][bctx]+(int)(acc>>8);",
"""                int pred=med+((s->fh&8192)?s->bias81[ch][bctx81]
                              :s->bias[ch][bctx])+(int)(acc>>8);""")
rep("""                            int nw=ow[k]+dw;
                            if(nw>512)nw=512; if(nw<-512)nw=-512;""",
"""                            int nw=ow[k]+dw;
                            int oc=(s->fh&16384)?256:512;
                            if(nw>oc)nw=oc; if(nw<-oc)nw=-oc;""")
rep("""                        int bsh=s->biasfast?3:4;
                        int nb=s->bias[ch][bctx]+(err>=0?(err+(1<<(bsh-1)))>>bsh
                                                         :-((-err+(1<<(bsh-1)))>>bsh));
                        if(nb>64)nb=64; if(nb<-64)nb=-64;
                        s->bias[ch][bctx]=(int16_t)nb;""",
"""                        int bsh=s->biasfast?3:4;
                        int bcur=(s->fh&8192)?s->bias81[ch][bctx81]
                                             :s->bias[ch][bctx];
                        int nb=bcur+(err>=0?(err+(1<<(bsh-1)))>>bsh
                                                         :-((-err+(1<<(bsh-1)))>>bsh));
                        if(nb>64)nb=64; if(nb<-64)nb=-64;
                        if(s->fh&8192) s->bias81[ch][bctx81]=(int16_t)nb;
                        else s->bias[ch][bctx]=(int16_t)nb;""")
rep("            for(int ch=0;ch<4;ch++){",
"""            static const int chorder[4]={0,1,2,3};
            static const int chorder2[4]={1,2,0,3};
            const int *cho=(s->fh&134217728)?chorder2:chorder;
            for(int chi=0;chi<4;chi++){ int ch=cho[chi];""")

# apply_cfg fh from env (screening)
rep("static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,",
"""static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,""")
rep("    s->xf=cfg&3;",
    "    s->fh=getenv(\"HP_FH\")?atoi(getenv(\"HP_FH\")):s->fh;\n    s->xf=cfg&3;")


# --- FH2 second experiment mask (HP_FH2) ---
rep("    int fh, cur_model, colbits;",
    "    int fh, fh2, cur_model, colbits;\n"
    "    int16_t bias729[4][729]; int16_t biasact[4][16];\n"
    "    int16_t biasprev[4][16];")
rep('    s->fh=getenv("HP_FH")?atoi(getenv("HP_FH")):0;',
    '    s->fh=getenv("HP_FH")?atoi(getenv("HP_FH")):0;\n'
    '    s->fh2=getenv("HP_FH2")?atoi(getenv("HP_FH2")):0;')
rep('    s->fh=getenv("HP_FH")?atoi(getenv("HP_FH")):s->fh;',
    '    s->fh=getenv("HP_FH")?atoi(getenv("HP_FH")):s->fh;\n'
    '    s->fh2=getenv("HP_FH2")?atoi(getenv("HP_FH2")):s->fh2;')
# sweep cfg@fh,fh2 handled in sweep.py
# bias selection: fh2 1=bias729 2=bias81alt(g1*9+g2) 4096=bias81xact
rep("""                int bctx81=((g1/3)*3+(g2/3))*9+g3;""",
"""                int bctx81=((g1/3)*3+(g2/3))*9+g3;
                if(s->fh2&2) bctx81=g1*9+g2;
                if(s->fh2&4096) bctx81=bctx81*2+(s->actbk>=4);""")
rep("""                int pred=med+((s->fh&8192)?s->bias81[ch][bctx81]
                              :s->bias[ch][bctx])+(int)(acc>>8);""",
"""                int pred=med+((s->fh2&1)?s->bias729[ch][s->grad729]
                              :(s->fh&8192)?s->bias81[ch][bctx81<162?bctx81:161]
                              :s->bias[ch][bctx])+(int)(acc>>8);
                if(s->fh2&64) pred+=s->biasact[ch][s->actclass];
                if(s->fh2&2048) pred+=s->biasprev[ch][bm_resbk(prevres)];
                if(s->fh2&1024) pred+=((Wv[ch]+Nv[ch]-NWv[ch])-med)>>2;""")
# bias81 array widen for xact
rep("    int16_t bias81[4][81];", "    int16_t bias81[4][162];")
rep("""                        int bsh=s->biasfast?3:4;
                        int bcur=(s->fh&8192)?s->bias81[ch][bctx81]
                                             :s->bias[ch][bctx];
                        int nb=bcur+(err>=0?(err+(1<<(bsh-1)))>>bsh
                                                         :-((-err+(1<<(bsh-1)))>>bsh));
                        if(nb>64)nb=64; if(nb<-64)nb=-64;
                        if(s->fh&8192) s->bias81[ch][bctx81]=(int16_t)nb;
                        else s->bias[ch][bctx]=(int16_t)nb;""",
"""                        int bsh=s->biasfast?3:4;
                        if(s->fh2&4)bsh=3; if(s->fh2&8)bsh=5;
                        if(s->fh2&1)bsh=5;
                        int bcur=(s->fh2&1)?s->bias729[ch][s->grad729]
                                :(s->fh&8192)?s->bias81[ch][bctx81<162?bctx81:161]
                                             :s->bias[ch][bctx];
                        int nb=bcur+(err>=0?(err+(1<<(bsh-1)))>>bsh
                                                         :-((-err+(1<<(bsh-1)))>>bsh));
                        int bc=(s->fh2&16)?32:(s->fh2&32)?128:64;
                        if(nb>bc)nb=bc; if(nb<-bc)nb=-bc;
                        if(!((s->fh2&2097152)&&done)){
                        if(s->fh2&1) s->bias729[ch][s->grad729]=(int16_t)nb;
                        else if(s->fh&8192) s->bias81[ch][bctx81<162?bctx81:161]=(int16_t)nb;
                        else s->bias[ch][bctx]=(int16_t)nb; }
                        if(s->fh2&64){ int v=s->biasact[ch][s->actclass]
                            +(err>=0?(err+8)>>4:-((-err+8)>>4));
                            if(v>64)v=64; if(v<-64)v=-64;
                            s->biasact[ch][s->actclass]=(int16_t)v; }
                        if(s->fh2&2048){ int v=s->biasprev[ch][bm_resbk(prevres)]
                            +(err>=0?(err+8)>>4:-((-err+8)>>4));
                            if(v>64)v=64; if(v<-64)v=-64;
                            s->biasprev[ch][bm_resbk(prevres)]=(int16_t)v; }""")
# OLS actclass finer (fh2 128) + literal-only OLS update (fh2 4194304)
rep("""                s->actclass=act==0?0:act<=4?1:act<=16?2:act<=48?3:
                            act<=128?4:act<=320?5:act<=768?6:7;""",
"""                s->actclass=act==0?0:act<=4?1:act<=16?2:act<=48?3:
                            act<=128?4:act<=320?5:act<=768?6:7;
                if(s->fh2&128) s->actclass=act==0?0:act<=2?1:act<=4?2:
                    act<=8?3:act<=16?4:act<=32?5:act<=48?6:act<=80?7:
                    act<=128?8:act<=192?9:act<=320?10:act<=512?11:
                    act<=768?12:act<=1152?13:act<=1536?14:15;""")
rep("""                    if(!s->constch[ch]){
                        for(int k=0;k<12;k++){""",
"""                    if(!s->constch[ch]&&!((s->fh2&4194304)&&done)){
                        for(int k=0;k<12;k++){""")
# smap +2 (fh2 16384)
s = s.replace("if(s->fh&2048) for(int m=0;m<6;m++) sbits[m]++;",
              "if(s->fh&2048) for(int m=0;m<6;m++) sbits[m]++;\n"
              "    if(s->fh2&16384) for(int m=0;m<6;m++) sbits[m]+=2;")
s = s.replace("if(s->fh&2048) for(int k=0;k<6;k++) sbits[k]++;",
              "if(s->fh&2048) for(int k=0;k<6;k++) sbits[k]++;\n"
              "    if(s->fh2&16384) for(int k=0;k<6;k++) sbits[k]+=2;")
# succ slots earlier order (fh2 32768): insert after succslot3 in ord build
rep("""                if(s->fh&2097152) for(int k=21;k<25;k++)ord[no++]=k;""",
"""                if((s->fh&2097152)&&!(s->fh2&32768))
                    for(int k=21;k<25;k++)ord[no++]=k;
                if((s->fh&2097152)&&(s->fh2&32768)){
                    /* move slots47 right after type6 position */
                    int pos=-1; for(int k=0;k<no;k++) if(ord[k]==6)pos=k;
                    if(pos>=0){ memmove(ord+pos+5,ord+pos+1,
                                        (size_t)(no-pos-1)*4);
                        for(int k=0;k<4;k++)ord[pos+1+k]=21+k; no+=4; }
                    else for(int k=21;k<25;k++)ord[no++]=k; }""")
# wider hash idx (fh2 8192): recompute main hash models +1 bit,
# tables doubled in init when fh2&8192
rep("        bm_tab_init(&s->tab[m],bm_sizes[m]<<((s->fh&4096)&&bm_ishash(m)?1:0));",
    "        bm_tab_init(&s->tab[m],bm_sizes[m]<<(((s->fh&4096)||(s->fh2&8192))&&bm_ishash(m)?1:0));")
rep("""    if(s->fh&4096) for(int m=0;m<BM_NM;m++)
        if(bm_ishash(m)) idx[m]=(idx[m]<<1)|((idx[m]>>5)&1);""",
"""    if(s->fh2&8192){
    idx[4]=(int)(((s->hbase[0]^(uint32_t)(stage<<8)^(uint32_t)node*2654435761u)
                  *0x9E3779B1u)>>(32-21));
    idx[5]=(int)(((s->hbase[1]^(uint32_t)(stage<<16)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-20));
    idx[6]=(int)(((s->hbase[2]^(uint32_t)(stage<<16)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-20));
    idx[26]=(int)(((s->hbase[6]^(uint32_t)(stage<<8)^(uint32_t)node*2654435761u)
                  *0x9E3779B1u)>>(32-21));
    idx[30]=(int)(((s->hbase[9]^(uint32_t)(stage<<8)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-20));
    idx[32]=(int)(((s->hbase[10]^(uint32_t)(stage<<8)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-20));
    idx[37]=(int)(((s->hbase[12]^(uint32_t)(stage<<8)^(uint32_t)node*97u)
                  *0x9E3779B1u)>>(32-20));
    if(copystage&&(s->copyctx&27)){
    idx[40]=(int)(((bm_hash32(s->cand_px^(uint32_t)(cstage*2654435761u)))
                  *0x9E3779B1u)>>(32-20));
    idx[55]=(int)(((bm_hash32(s->hbase[0]^s->cand_px*0x85EBCA6Bu
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-20));
    } }
    else if(s->fh&4096) for(int m=0;m<BM_NM;m++)
        if(bm_ishash(m)) idx[m]=(idx[m]<<1)|((idx[m]>>5)&1);""")

# --- FH2 bias-space round 2 ---
rep("    int16_t bias729[4][729]; int16_t biasact[4][16];",
    "    int16_t bias729[4][5832]; int16_t biasact[4][16];\n"
    "    int16_t biasfp[4][729]; uint8_t biascnt[4][729];\n"
    "    int16_t bias1331[4][1331];")
rep("""                if(s->fh2&64) pred+=s->biasact[ch][s->actclass];""",
"""                if(s->fh2&67108864) pred+=s->bias729[ch][s->grad729*4+(s->actbk>>1)]
                                          -s->bias729[ch][s->grad729];
                if(s->fh2&134217728) pred+=s->bias81[ch][g1*9+g2];
                if(s->fh2&33554432) pred+=(s->biasfp[ch][s->grad729]>>4)
                                          -s->bias729[ch][s->grad729];
                if(s->fh2&536870912){
                    /* finer grad quantizer 11 levels for bias ctx */
                    int qq[3]; int dd[3]={Wv[ch]-NWv[ch],Nv[ch]-NWv[ch],
                                          NEv[ch]-Nv[ch]};
                    for(int k=0;k<3;k++){ int d=dd[k],a=d<0?-d:d;
                        int q=a==0?0:a<=1?1:a<=2?2:a<=4?3:a<=8?4:a<=16?5:
                              a<=32?6:a<=64?7:a<=128?8:a<=254?9:10;
                        qq[k]=d<0?10-q:q; }
                    pred+=s->bias1331[ch][(qq[0]*11+qq[1])*11+qq[2]]
                         -s->bias729[ch][s->grad729]; }
                if(s->fh2&64) pred+=s->biasact[ch][s->actclass];""")
rep("""                        if(s->fh2&4)bsh=3; if(s->fh2&8)bsh=5;
                        if(s->fh2&1)bsh=5;""",
"""                        if(s->fh2&4)bsh=3; if(s->fh2&8)bsh=5;
                        if(s->fh2&1)bsh=5;
                        if(s->fh2&8388608)bsh=6;
                        if(s->fh2&16777216)bsh=7;
                        if(s->fh2&268435456){ int cn=s->biascnt[ch][s->grad729];
                            bsh=4+(cn>=16)+(cn>=64)+(cn>=192);
                            if(cn<255)s->biascnt[ch][s->grad729]=cn+1; }""")
rep("""                        if(!((s->fh2&2097152)&&done)){
                        if(s->fh2&1) s->bias729[ch][s->grad729]=(int16_t)nb;""",
"""                        if(s->fh2&67108864){ int ix=s->grad729*4+(s->actbk>>1);
                            int v=s->bias729[ch][ix]
                                +(err>=0?(err+(1<<(bsh-1)))>>bsh
                                        :-((-err+(1<<(bsh-1)))>>bsh));
                            if(v>64)v=64; if(v<-64)v=-64;
                            s->bias729[ch][ix]=(int16_t)v; }
                        if(s->fh2&134217728){ int ix=g1*9+g2;
                            int v=s->bias81[ch][ix]
                                +(err>=0?(err+(1<<(bsh-1)))>>bsh
                                        :-((-err+(1<<(bsh-1)))>>bsh));
                            if(v>64)v=64; if(v<-64)v=-64;
                            s->bias81[ch][ix]=(int16_t)v; }
                        if(s->fh2&33554432){ int v=s->biasfp[ch][s->grad729]
                                +(err>=0?((err<<4)+(1<<(bsh-1)))>>bsh
                                        :-(((-err<<4)+(1<<(bsh-1)))>>bsh));
                            if(v>1024)v=1024; if(v<-1024)v=-1024;
                            s->biasfp[ch][s->grad729]=(int16_t)v; }
                        if(s->fh2&536870912){
                            int qq[3]; int dd[3]={Wv[ch]-NWv[ch],
                                Nv[ch]-NWv[ch],NEv[ch]-Nv[ch]};
                            for(int k=0;k<3;k++){ int d=dd[k],a=d<0?-d:d;
                                int q=a==0?0:a<=1?1:a<=2?2:a<=4?3:a<=8?4:
                                      a<=16?5:a<=32?6:a<=64?7:a<=128?8:
                                      a<=254?9:10;
                                qq[k]=d<0?10-q:q; }
                            int ix=(qq[0]*11+qq[1])*11+qq[2];
                            int v=s->bias1331[ch][ix]
                                +(err>=0?(err+(1<<(bsh-1)))>>bsh
                                        :-((-err+(1<<(bsh-1)))>>bsh));
                            if(v>64)v=64; if(v<-64)v=-64;
                            s->bias1331[ch][ix]=(int16_t)v; }
                        if(!((s->fh2&2097152)&&done)){
                        if(s->fh2&1) s->bias729[ch][s->grad729]=(int16_t)nb;""")

# --- FH3 mask ---
rep("    int fh, fh2, cur_model, colbits;",
    "    int fh, fh2, fh3, cur_model, colbits;")
rep('    s->fh2=getenv("HP_FH2")?atoi(getenv("HP_FH2")):0;',
    '    s->fh2=getenv("HP_FH2")?atoi(getenv("HP_FH2")):0;\n'
    '    s->fh3=getenv("HP_FH3")?atoi(getenv("HP_FH3")):0;')
rep('    s->fh2=getenv("HP_FH2")?atoi(getenv("HP_FH2")):s->fh2;',
    '    s->fh2=getenv("HP_FH2")?atoi(getenv("HP_FH2")):s->fh2;\n'
    '    s->fh3=getenv("HP_FH3")?atoi(getenv("HP_FH3")):s->fh3;\n'
    '    if(s->fh3&32)s->olsshift+=2;\n'
    '    if(s->fh3&64)s->olsshift+=4;')
rep("""                        if(s->fh2&8388608)bsh=6;
                        if(s->fh2&16777216)bsh=7;""",
"""                        if(s->fh2&8388608)bsh=6;
                        if(s->fh2&16777216)bsh=7;
                        if(s->fh3&1)bsh=8;
                        if(s->fh3&2)bsh=9;""")
# bias err clipping: introduce berr used in nb computation
rep("""                        int nb=bcur+(err>=0?(err+(1<<(bsh-1)))>>bsh
                                                         :-((-err+(1<<(bsh-1)))>>bsh));""",
"""                        int berr=err;
                        { int clip=(s->fh3&4)?8:(s->fh3&8)?16:(s->fh3&16)?4:0;
                          if(clip){ if(berr>clip)berr=clip;
                                    if(berr<-clip)berr=-clip; } }
                        int nb=bcur+(berr>=0?(berr+(1<<(bsh-1)))>>bsh
                                                         :-((-berr+(1<<(bsh-1)))>>bsh));""")
# OLS err clip
rep("""                        for(int k=0;k<12;k++){
                            int pr=err*taps[k];""",
"""                        for(int k=0;k<12;k++){
                            int oerr=err;
                            if(s->fh3&128){ if(oerr>16)oerr=16;
                                            if(oerr<-16)oerr=-16; }
                            int pr=oerr*taps[k];""")
tmp = os.path.join(BASE, "bitmix.inc.c.tmp")
open(tmp, "w").write(s)
os.replace(tmp, os.path.join(BASE, "bitmix.inc.c"))
print("fh exp patched", len(s))
