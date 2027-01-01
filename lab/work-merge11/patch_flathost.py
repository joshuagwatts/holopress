#!/usr/bin/env python3
"""Flathost integration: bitmix3 bitmix.inc.c -> +cfg10/hdr32
(work-flathost bias729 stack, stripped of exp dead weight).
cfg10 bits: 0 bias729+bsh8, 1 hash-wide, 2 lit-ext models 72-75,
3 copy-ext 80-83, 4 copy-ext 84-87, 5 succ slots 4-7 (val[8]
depth + extra candidates), 6 smap+1 bit, 7 bundle (copy weight
shift+1, hash table rate+1, channel order 1,2,0,3). Only cfg10=255
is measured (flat-art-1 319,026 env-form; +1 cfg10 byte in file);
sub-forms decode by construction, unmeasured. cfg10=0 is
byte-identical to the bitmix3 hdr31 path (smap depth gated by
bit5, all other levers bit-gated, table-size bumps output-neutral).
5th archive trial in trials3. Creator: Joshua Garrett Watts /
Holowatts. Clean-room fixed-point."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(BASE, "bitmix.inc.c")).read()
def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:100], s.count(old))
    s = s.replace(old, new)

rep("#define BM_NM 72 /* +12 copy-only, +8 cfg9 ext (work-bitmix3) */",
    "#define BM_NM 88 /* +12 copy, +8 cfg9 ext, +16 cfg10 ext */")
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
    "    BmTab tab[BM_NM]; BmTab apm1, apm2;\n"
    "    int cfg10, cur_model;\n"
    "    int16_t bias729[4][729]; int type_ema[32];\n"
    "    int cand_freqfine, cand_agefine;")
rep("    uint32_t hbase[14];", "    uint32_t hbase[16];")

# bm_tab_upd: hash-rate+1 under cfg10 bit7 (cur_model set by caller;
# APM updates use cur_model=-1). Semantics otherwise identical.
rep("""static inline void bm_tab_upd(BmState*s,BmTab*t,int idx,int bit){
    int sh=2+s->rate; uint8_t n=t->n[idx];""",
"""static inline int bm_ishash(int m){
    static const uint8_t h[88]={
      0,0,0,0,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,
      0,0,1,1,1,0,1,0,1,1,0,0,0,1,0,0,1,1,0,0,1,0,0,0,
      0,0,1,1,0,0,0,1,1,0,0,1,0,1,0,0,0,0,0,0,0,1,0,1,
      0,1,1,0,1,0,0,0,0,1,0,0,0,0,0,1};
    return m>=0&&m<88?h[m]:0; }
static inline void bm_tab_upd(BmState*s,BmTab*t,int idx,int bit){
    int sh=2+s->rate; uint8_t n=t->n[idx];
    if((s->cfg10&128)&&s->cur_model>=0&&bm_ishash(s->cur_model)) sh++;""")

# state init: cfg10 known up front (hash-wide tables, smap size)
rep("""static int bm_state_init(BmState*s,int w){
    memset(s,0,sizeof(*s));
    for(int m=0;m<BM_NM;m++) bm_tab_init(&s->tab[m],bm_sizes[m]);""",
"""static int bm_state_init(BmState*s,int w,int cfg10){
    memset(s,0,sizeof(*s));
    s->cfg10=cfg10; s->cur_model=-1;
    for(int m=0;m<BM_NM;m++)
        bm_tab_init(&s->tab[m],bm_sizes[m]<<((cfg10&2)&&bm_ishash(m)?1:0));
    for(int i=0;i<32;i++) s->type_ema[i]=64;""")
rep("""    static const int sbits[6]={19,18,18,18,18,18};
    for(int m=0;m<6;m++){
        s->smap[m]=malloc(sizeof(BmSEnt)<<(sbits[m]));
        memset(s->smap[m],0xFF,sizeof(BmSEnt)<<(sbits[m])); }""",
"""    int sbits[6]={19,18,18,18,18,18};
    if(cfg10&64) for(int m=0;m<6;m++) sbits[m]++;
    for(int m=0;m<6;m++){
        s->smap[m]=malloc(sizeof(BmSEnt)<<(sbits[m]));
        memset(s->smap[m],0xFF,sizeof(BmSEnt)<<(sbits[m])); }""")
rep("""static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key){
    static const int sbits[6]={19,18,18,18,18,18};""",
"""static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key){
    int sbits[6]={19,18,18,18,18,18};
    if(s->cfg10&64) for(int k=0;k<6;k++) sbits[k]++;""")
# smap depth gated by cfg10 bit5: cfg10=0 keeps bitmix3 val[4] MTF
rep("""    if(e->key!=key){ e->key=key;
        e->val[0]=e->val[1]=e->val[2]=e->val[3]=val; }
    else { int k=0; while(k<4&&e->val[k]!=val)k++;
        if(k==4)k=3;""",
"""    int depth=(s->cfg10&32)?8:4;
    if(e->key!=key){ e->key=key;
        for(int k=0;k<8;k++) e->val[k]=val; }
    else { int k=0; while(k<depth&&e->val[k]!=val)k++;
        if(k==depth)k=depth-1;""")

# bm_bit ranges + idx72-87 + mask conditions + hash-wide + updates
rep("    int rng[4][2]; int nrng=0;", "    int rng[8][2]; int nrng=0;")
rep("""    if(extmask&0xF){ rng[nrng][0]=64; rng[nrng++][1]=68; }
    if(extmask&0xF0){ rng[nrng][0]=68; rng[nrng++][1]=72; }""",
"""    if(extmask&0xF){ rng[nrng][0]=64; rng[nrng++][1]=68; }
    if(extmask&0xF0){ rng[nrng][0]=68; rng[nrng++][1]=72; }
    if(lit&&(s->cfg10&4)){ rng[nrng][0]=72; rng[nrng++][1]=76; }
    if(copystage&&(s->cfg10&8)){ rng[nrng][0]=80; rng[nrng++][1]=84; }
    if(copystage&&(s->cfg10&16)){ rng[nrng][0]=84; rng[nrng++][1]=88; }""")
rep("    } else for(int m=64;m<BM_NM;m++) idx[m]=0;",
"""    } else for(int m=64;m<72;m++) idx[m]=0;
    if(s->cfg10&28){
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
    idx[80]=(s->cand_type&31)*8+((s->type_ema[s->cand_type&31]>>5)>7?7:
            (s->type_ema[s->cand_type&31]>>5));
    idx[81]=(((s->cand_type&31)*8+pc2)*8+hc2);
    idx[82]=(int)(((bm_hash32(s->cand_px^(s->cNW*0x9E3779B1u)
                    ^(s->cNE*0x85EBCA6Bu)^((uint32_t)cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    idx[83]=(((s->vote1&15)*8+(s->nvotes&7))<<5)|(s->cand_type&31);
    idx[84]=((s->runfine*16+s->segremfine)<<5)|(s->cand_type&31);
    idx[85]=(((s->cand_type&31)*16+s->cand_freqfine)<<3)|(s->actbk&7);
    idx[86]=(((s->cand_type&31)*16+s->cand_agefine)<<3)|(s->actbk&7);
    idx[87]=(int)(((bm_hash32((s->cand_px^s->matchpx)*0x9E3779B1u
                    ^(s->cand_px^(s->succ_hit[0]?s->succ[0]:0))
                    ^(uint32_t)(s->prev_hit*40503u)
                    ^((uint32_t)cstage<<8)))*0x9E3779B1u)>>(32-18));
    } else for(int m=72;m<BM_NM;m++) idx[m]=0;""")
s = s.replace("if(m<64?!((actmask>>m)&1u):!((extmask>>(m-64))&1u)){",
              "if(m<64?!((actmask>>m)&1u):m<72?!((extmask>>(m-64))&1u):0){")
s = s.replace("if(m<64?((actmask>>m)&1u):((extmask>>(m-64))&1u))\n            bm_tab_upd(s,&s->tab[m],idx[m],*bit);",
              "if(m<64?((actmask>>m)&1u):m<72?((extmask>>(m-64))&1u):1){\n"
              "            s->cur_model=m; bm_tab_upd(s,&s->tab[m],idx[m],*bit); }")
s = s.replace("if(m<64?!((actmask>>m)&1u):!((extmask>>(m-64))&1u)) continue;",
              "if(m<64?!((actmask>>m)&1u):m<72?!((extmask>>(m-64))&1u):0) continue;")
assert s.count("m<72?!") == 2 and s.count("m<72?(") == 1
rep("    int logits[BM_NM]; long sum=0;",
"""    if(s->cfg10&2){ /* hash-wide: +1 index bit, tables doubled */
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
    int logits[BM_NM]; long sum=0;""")
rep("""    { int sv=s->rate; s->rate=lit?s->apmrate:s->apmrate2;
      bm_tab_upd(s,&s->apm1,ap1,*bit);""",
"""    { int sv=s->rate; s->rate=lit?s->apmrate:s->apmrate2;
      s->cur_model=-1;
      bm_tab_upd(s,&s->apm1,ap1,*bit);""")
rep("""      s->rate=sv; }
    int err=((*bit)<<14)-pmix;""",
"""      s->rate=sv; }
    if(copystage&&(s->cfg10&8)){
        int t=s->cand_type&31;
        s->type_ema[t]+=(((*bit)<<8)-s->type_ema[t])>>4; }
    int err=((*bit)<<14)-pmix;""")
rep("        int dw=(int)(((long)err*logits[m])>>s->wshift);",
    "        int dw=(int)(((long)err*logits[m])>>"
    "(s->wshift+((copystage&&(s->cfg10&128))?1:0)));")

# col lookup fine buckets (fields only; neutral when unused)
rep("""static void bm_col_lookup(BmState*s,uint32_t c,long i,
                          int*age_bk,int*freq_bk){
    uint32_t h=bm_hash32(c)&((1u<<19)-1);""",
"""static void bm_col_lookup(BmState*s,uint32_t c,long i,
                          int*age_bk,int*freq_bk){
    s->cand_freqfine=0; s->cand_agefine=0;
    uint32_t h=bm_hash32(c)&((1u<<19)-1);""")
rep("""        if(s->col_c[h]==c){
            *age_bk=bm_age_bk(i-(long)s->col_pos[h]);
            *freq_bk=bm_freq_bk(s->col_cnt[h]); return; }""",
"""        if(s->col_c[h]==c){
            *age_bk=bm_age_bk(i-(long)s->col_pos[h]);
            *freq_bk=bm_freq_bk(s->col_cnt[h]);
            s->cand_agefine=bm_agebk2(i-(long)s->col_pos[h]);
            { int cc=s->col_cnt[h],f=0; while(cc>1&&f<15){cc>>=1;f++;}
              s->cand_freqfine=f; }
            return; }""")

# walk: hbase14/15, succ slots 4-7 candidates, bias729, ch order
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
                uint32_t call_[25]={s->cW,s->matchpx,s->cN,succslot[0],
                    succslot[1],succslot[2],succslot[3],s->cNW,s->cNE,
                    s->succ[1],s->succ[2],succw1,
                    succw23[0],succw23[1],succn12[0],succn12[1],
                    s->cWW,s->cNN,succx[0],succx[1],succx[2],
                    succslot47[0],succslot47[1],succslot47[2],succslot47[3]};""")
rep("""                int chall[21]={x>0,s->match_len>0&&(long)i>=s->match_off,
                    y>0,s->succ_hit[0],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,x&&y,y>0,
                    s->succ_hit[1],s->succ_hit[2],
                    s->succ_hit[1]&&slotok,
                    s->succ_hit[1]&&slotok,s->succ_hit[1]&&slotok,
                    s->succ_hit[2]&&slotok,s->succ_hit[2]&&slotok,
                    x>1,y>1,succx_hit[0],succx_hit[1],succx_hit[2]};""",
"""                int chall[25]={x>0,s->match_len>0&&(long)i>=s->match_off,
                    y>0,s->succ_hit[0],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,x&&y,y>0,
                    s->succ_hit[1],s->succ_hit[2],
                    s->succ_hit[1]&&slotok,
                    s->succ_hit[1]&&slotok,s->succ_hit[1]&&slotok,
                    s->succ_hit[2]&&slotok,s->succ_hit[2]&&slotok,
                    x>1,y>1,succx_hit[0],succx_hit[1],succx_hit[2],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok};""")
rep("                int ord[21]; int no=0;", "                int ord[25]; int no=0;")
rep("                if(s->copyx) for(int k=12;k<18;k++)ord[no++]=k;",
"""                if(s->copyx) for(int k=12;k<18;k++)ord[no++]=k;
                if(s->cfg10&32) for(int k=21;k<25;k++)ord[no++]=k;""")
rep("                uint32_t cands[21]; int chit[21];",
    "                uint32_t cands[25]; int chit[25];")
rep("                        s->cand_px=cands[ci]; s->cand_type=ord[ci];",
"""                        s->cand_px=cands[ci];
                        s->cand_type=ord[ci]>=21?ord[ci]-9:ord[ci];""")
rep("                    if(bit){ done=1; cur=cands[ci]; hit_ci=ord[ci]; }",
"""                    if(bit){ done=1; cur=cands[ci];
                        hit_ci=ord[ci]>=21?ord[ci]-9:ord[ci]; }""")
# succ-slot candidates 21-24 source from smap0: age vs spos[0]
# (exp read spos[t-15] OOB for t>=21; cand_agebk2 feeds only the
# inactive cfg9 copy-ext idx67 in measured trials, size-neutral)
rep("                          else if(t>=18)age=(long)i-spos[t-15];",
    "                          else if(t>=21)age=(long)i-spos[0];\n"
    "                          else if(t>=18)age=(long)i-spos[t-15];")
rep("            for(int ch=0;ch<4;ch++){",
"""            static const int chorder[4]={0,1,2,3};
            static const int chorder2[4]={1,2,0,3};
            const int *cho=(s->cfg10&128)?chorder2:chorder;
            for(int chi=0;chi<4;chi++){ int ch=cho[chi];""")
rep("                int pred=med+s->bias[ch][bctx]+(int)(acc>>8);",
"""                int pred=med+((s->cfg10&1)?s->bias729[ch][s->grad729]
                              :s->bias[ch][bctx])+(int)(acc>>8);""")
rep("""                        int bsh=s->biasfast?3:4;
                        int nb=s->bias[ch][bctx]+(err>=0?(err+(1<<(bsh-1)))>>bsh
                                                         :-((-err+(1<<(bsh-1)))>>bsh));
                        if(nb>64)nb=64; if(nb<-64)nb=-64;
                        s->bias[ch][bctx]=(int16_t)nb;""",
"""                        int bsh=(s->cfg10&1)?8:s->biasfast?3:4;
                        int bcur=(s->cfg10&1)?s->bias729[ch][s->grad729]
                                             :s->bias[ch][bctx];
                        int nb=bcur+(err>=0?(err+(1<<(bsh-1)))>>bsh
                                                         :-((-err+(1<<(bsh-1)))>>bsh));
                        if(nb>64)nb=64; if(nb<-64)nb=-64;
                        if(s->cfg10&1) s->bias729[ch][s->grad729]=(int16_t)nb;
                        else s->bias[ch][bctx]=(int16_t)nb;""")

# apply_cfg / encode_cfg / decode cfg10 plumbing
rep("""static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,
                         int cfg5,int cfg6,int cfg7,int cfg8,int cfg9){""",
"""static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,
                         int cfg5,int cfg6,int cfg7,int cfg8,int cfg9,
                         int cfg10){
    s->cfg10=cfg10;""")
rep("""static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,int cfg8,int cfg9,unsigned mask,
                                  size_t limit,size_t*out_len){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9);""",
"""static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,int cfg8,int cfg9,int cfg10,
                                  unsigned mask,
                                  size_t limit,size_t*out_len){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);""")
rep("""    if(cfg9&&!cfg8) cfg8=32; /* cfg9 needs cfg8 carrier */
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+(cfg9?1:0)+(size_t)nconst*2;""",
"""    if((cfg9||cfg10)&&!cfg8) cfg8=32; /* cfg9/10 need cfg8 carrier */
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+((cfg9||cfg10)?1:0)
                  +(cfg10?1:0)+(size_t)nconst*2;""")
rep("    if(cfg9) out[mb++]=(uint8_t)cfg9;",
    "    if(cfg9||cfg10) out[mb++]=(uint8_t)cfg9;\n"
    "    if(cfg10) out[mb++]=(uint8_t)cfg10;")
rep("""    int cfg7=0, cfg8=0, cfg9=0; size_t mb=6;
    if((cfg5&7)==5){ if(len<12) return 1; cfg7=data[6]; mb=7;
        if(((cfg7>>5)&7)==7){ if(len<13) return 1;
            cfg8=data[7]; mb=8;
            if(ext){ if(len<14) return 1; cfg9=data[8]; mb=9; } } }
    else if(ext) return 1;
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9);""",
"""    int cfg7=0, cfg8=0, cfg9=0, cfg10=0; size_t mb=6;
    if((cfg5&7)==5){ if(len<12) return 1; cfg7=data[6]; mb=7;
        if(((cfg7>>5)&7)==7){ if(len<13) return 1;
            cfg8=data[7]; mb=8;
            if(ext>=1){ if(len<14) return 1; cfg9=data[8]; mb=9; }
            if(ext>=2){ if(len<15) return 1; cfg10=data[9]; mb=10; } }
        else if(ext) return 1; }
    else if(ext) return 1;
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);""")

# trial entry: HP_BITMIX_CFG 10th value, trials 10-wide, 5th FH trial
rep("""        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9);
        if(hdr3&&cfg9)*hdr3=31;
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,cfg9,mask,0,out_len); }""",
"""        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0,cfg10=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10);
        if(hdr3&&cfg10)*hdr3=32;
        else if(hdr3&&cfg9)*hdr3=31;
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,cfg9,cfg10,mask,0,out_len); }""")
old_trials = s[s.index("    static const int trials[][9]={"):
               s.index("    int nt=hp_env_int")]
new_trials = """    static const int trials[][10]={
        {1,15,255,32,9,64,34,0,0,0},
        {1,15,255,32,9,96,42,0,0,0},
        {13,15,255,32,73,66,42,0,0,0},
        {13,15,255,32,201,66,42,0,0,0},
        {0,15,255,32,9,64,34,0,0,0},
        {81,13,255,0,41,0,0,0,0,0},
        {76,13,255,0,73,0,0,0,0,0},
        {1,15,255,32,9,32,34,0,0,0},
        {1,15,255,32,9,64,34,255,0,0},
        {1,15,255,32,9,96,42,239,0,0},
        {13,15,255,32,73,66,42,255,0,0},
        {13,15,255,32,201,66,42,239,0,0},
    };
    /* work-bitmix3 set (HP_BITMIX3=1): 4 retuned trials + flathost
       cfg10=255 trial (hdr32), exact abort; legacy trials pruned
       corpus-exact (never won 32), risk in RESULTS */
    static const int trials3[][10]={
        {1,15,255,0,9,64,36,255,104,0},
        {1,15,255,0,9,224,42,239,40,0},
        {13,15,255,64,73,194,42,255,241,0},
        {13,15,255,0,201,66,42,239,241,0},
        {1,11,253,0,9,64,36,255,104,255},
    };
    int use3=getenv("HP_BITMIX3")&&atoi(getenv("HP_BITMIX3"));
    const int (*tr)[10]=use3?trials3:trials;
    int ntr=use3?(int)(sizeof(trials3)/sizeof(trials3[0]))
                :(int)(sizeof(trials)/sizeof(trials[0]));
"""
s = s.replace(old_trials, new_trials)
rep("""                                     tr[t][6],tr[t][7],tr[t][8],mask,""",
    """                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],mask,""")
rep("""        fprintf(stderr,"cand bitmix trial%d cfg%d,%d,%d,%d,%d,%d,%d,%d,%d "
                "size=%zu\\n",t,tr[t][0],tr[t][1],
                tr[t][2],tr[t][3],tr[t][4],tr[t][5],
                tr[t][6],tr[t][7],tr[t][8],p?len+9:0);""",
"""        fprintf(stderr,"cand bitmix trial%d cfg%d,%d,%d,%d,%d,%d,%d,%d,%d,%d "
                "size=%zu\\n",t,tr[t][0],tr[t][1],
                tr[t][2],tr[t][3],tr[t][4],tr[t][5],
                tr[t][6],tr[t][7],tr[t][8],tr[t][9],p?len+9:0);""")
rep("            best_hdr=tr[t][8]?31:30; }",
    "            best_hdr=tr[t][9]?32:tr[t][8]?31:30; }")
tmp = os.path.join(BASE, "bitmix.inc.c.tmp")
open(tmp, "w").write(s)
os.replace(tmp, os.path.join(BASE, "bitmix.inc.c"))
print("flathost patched ok", len(s))
