#!/usr/bin/env python3
"""work-bitmix2: bitmix.orig.inc.c (work-bitmix hdr28 engine) ->
bitmix.inc.c with env/cfg-gated levers, all OFF in old cfg bytes
(cfg6 bits2-7 and cfg5 bit7 were unused; old payloads decode
byte-identically, old cfg encode byte-identical):
 cfg6 bits2-4 palmode: 1 cap8192 2 cap16384 3 ring8192
   4 ring2048 (FIFO evict/reuse id slot) 5 xor-id2048
   (id bits code id^neighbor-id) 6 hashcache8192
   7 transpose-id2048 (swap id with id-1 after each pixel)
   (cap65536/hash2048/hash16384 measured losers, removed)
 cfg6 bit5 olsx: +6 OLS taps (WWW,NNN,prev-channel residual,
   successor-dev, match-dev, W-residual)
 cfg6 bit6 mixx: +8 mixer models (32->40)
 cfg6 bit7 rich: 4-way activity weight contexts + richer APM2 ctx
 cfg5 bit7 copyx: +6 copy candidates (succW2/3, succN1/2, WW, NN)
New stages 128+bp (palette id, palmode!=0), 144..149 (copyx);
BM_NSTAGE 160, BM_NWCTX 640. Creator: Joshua Garrett Watts."""
import os
BASE=os.path.dirname(os.path.abspath(__file__))
s=open(os.path.join(BASE,"bitmix.orig.inc.c")).read()
def rep(old,new,cnt=1):
    global s
    assert s.count(old)==cnt,(old[:90],s.count(old))
    s=s.replace(old,new)

rep("   HP_BITMIX_ONLY=1 = isolation, HP_BITMIX_CFG forces one trial. */",
"""   HP_BITMIX_ONLY=1 = isolation, HP_BITMIX_CFG forces one trial.
   work-bitmix2 levers (cfg6 bits2-7, cfg5 bit7; all zero in old
   payloads): palmode cap/hashcache/transpose palette, olsx +6
   OLS taps, mixx +8 models, rich 4-way activity weight ctx +
   richer APM2, copyx +6 copy candidates. See patch_bitmix2.py. */""")

rep("#define BM_NM 32\n#define BM_NSTAGE 128\n#define BM_NWCTX 256",
    "#define BM_NM 40\n#define BM_NSTAGE 160\n#define BM_NWCTX 640")
rep("""    1<<16,1<<15,1<<17,1<<15,1<<20,1<<19,1<<19,1<<18,
    1<<19,1<<18,1<<18,1<<16,1<<12,1<<13,1<<13,1<<13,
    1<<14,1<<15,1<<15,1<<17,1<<14,1<<18,1<<19,1<<18,
    1<<18,1<<15,1<<20,1<<18,1<<18,1<<16,1<<19,1<<14};""",
"""    1<<16,1<<15,1<<17,1<<15,1<<20,1<<19,1<<19,1<<18,
    1<<19,1<<18,1<<18,1<<16,1<<12,1<<13,1<<13,1<<13,
    1<<14,1<<15,1<<15,1<<18,1<<14,1<<18,1<<19,1<<18,
    1<<18,1<<15,1<<20,1<<18,1<<18,1<<16,1<<19,1<<15,
    1<<19,1<<18,1<<18,1<<15,1<<15,1<<19,1<<18,1<<16};""")
rep("    int iddelta, actall;",
"""    int iddelta, actall;
    int palmode, olsx, mixx, rich, copyx;
    uint64_t mask64; uint8_t *palvalid;
    int idmapsz, idmapmask, ringptr, ringn;""")
rep("    uint32_t *idmap_c; int *idmap_v;",
    "    uint32_t *idmap_c; int *idmap_v;")
rep("    int16_t olsw[4][8][6];","    int16_t olsw[4][8][12];")
rep("    uint32_t cW,cN,cNW,cNE,cWW,cNN,succ[3],matchpx;",
    "    uint32_t cW,cN,cNW,cNE,cWW,cNN,cWWW,cNNN,succ[3],matchpx;")
rep("    uint32_t hbase[10];","    uint32_t hbase[14];")

# state init: apm2 bigger, weights for new models, palette allocs
rep("    bm_tab_init(&s->apm2,16*8*2*33);",
    "    bm_tab_init(&s->apm2,768*33);")
rep("""            s->wgt[i][m]=(m==4||m==26)?768:(m>=12&&m<=16)?640:
                         (m==0||m==31)?384:512; } /* sum=17280, 1.05x */""",
"""            s->wgt[i][m]=(m==4||m==26)?768:(m>=12&&m<=16)?640:
                         (m==0||m==31)?384:m>=32?384:512; }""")
rep("    for(int i=0;i<16*8*2;i++)","    for(int i=0;i<768;i++)")
rep("""    s->mtf=malloc(sizeof(uint32_t)*2048);
    s->idmap_c=malloc(sizeof(uint32_t)*8192);
    s->idmap_v=malloc(sizeof(int)*8192);
    for(int i=0;i<8192;i++) s->idmap_v[i]=-1;""",
"""    s->mtf=malloc(sizeof(uint32_t)*65536);
    s->palvalid=calloc(65536,1);
    s->idmap_c=malloc(sizeof(uint32_t)*262144);
    s->idmap_v=malloc(sizeof(int)*262144);
    for(int i=0;i<262144;i++) s->idmap_v[i]=-1;
    s->idmapsz=8192; s->idmapmask=8191;""")
rep("    free(s->mtf); free(s->vrun); free(s->indres);",
    "    free(s->mtf); free(s->palvalid); free(s->vrun); free(s->indres);")

# id lookup/insert: variable map size + hashcache mode + id set helper
rep("""static int bm_id_lookup(BmState*s,uint32_t c){
    uint32_t h=bm_hash32(c)&8191;
    while(s->idmap_v[h]>=0){
        if(s->idmap_c[h]==c) return s->idmap_v[h];
        h=(h+1)&8191; }
    return -1; }
static void bm_id_insert(BmState*s,uint32_t c,int id){
    uint32_t h=bm_hash32(c)&8191;
    while(s->idmap_v[h]>=0){
        if(s->idmap_c[h]==c) return;
        h=(h+1)&8191; }
    s->idmap_c[h]=c; s->idmap_v[h]=id; }""",
"""static int bm_hashcache(BmState*s){ return s->palmode==6; }
static int bm_ring(BmState*s){ return s->palmode==3||s->palmode==4; }
static int bm_id_lookup(BmState*s,uint32_t c){
    if(bm_hashcache(s)){
        int slot=(int)(bm_hash32(c)&(uint32_t)(s->mtfsz-1));
        return (s->palvalid[slot]&&s->mtf[slot]==c)?slot:-1; }
    uint32_t h=bm_hash32(c)&(uint32_t)s->idmapmask;
    while(s->idmap_v[h]>=0){
        if(s->idmap_c[h]==c){ int id=s->idmap_v[h];
            return (id<s->mtfn&&s->mtf[id]==c)?id:-1; }
        h=(h+1)&(uint32_t)s->idmapmask; }
    return -1; }
static void bm_id_insert(BmState*s,uint32_t c,int id){
    uint32_t h=bm_hash32(c)&(uint32_t)s->idmapmask;
    while(s->idmap_v[h]>=0){
        if(s->idmap_c[h]==c){ s->idmap_v[h]=id; return; }
        h=(h+1)&(uint32_t)s->idmapmask; }
    s->idmap_c[h]=c; s->idmap_v[h]=id; }""")

# bm_bit: wctx rich, extra model idx, mask64, apm2 rich
rep("""    int lit=stage>=48;
    int wctx=stage;
    if(s->actsplit&&(lit||s->actall))
        wctx=stage+(s->actbk>=4?BM_NSTAGE:0);
    if(wctx>=BM_NWCTX)wctx=BM_NSTAGE-1;""",
"""    int lit=stage>=48&&stage<128;
    int wctx=stage;
    if(s->rich) wctx=stage+BM_NSTAGE*(s->actbk>>1);
    else if(s->actsplit&&(lit||s->actall))
        wctx=stage+(s->actbk>=4?BM_NSTAGE:0);
    if(wctx>=BM_NWCTX)wctx=BM_NSTAGE-1;""")
rep("""    idx[31]=(stage<<7)|(s->actbk<<4)|(s->gradbk<<1)|(node&1);""",
"""    idx[31]=(stage<<7)|(s->actbk<<4)|(s->gradbk<<1)|(node&1);
    if(s->mixx){
    idx[32]=(int)(((s->hbase[10]^(uint32_t)(stage<<8)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-19));
    idx[33]=(int)(((s->hbase[11]^(uint32_t)(stage<<8)^(uint32_t)node*131u)
                  *0x9E3779B1u)>>(32-18));
    idx[34]=(int)(((bm_hash32((uint32_t)((s->prevchv&255)*512+s->wres+512)
                    ^(uint32_t)(ch<<4)^(uint32_t)sc
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-18));
    idx[35]=((s->grad729*16+(sc&15))<<1)|(node&1);
    idx[36]=(stage<<7)|((s->actbk&7)<<4)|((s->eqbits>>1)&7);
    idx[37]=(int)(((s->hbase[12]^(uint32_t)(stage<<8)^(uint32_t)node*97u)
                  *0x9E3779B1u)>>(32-19));
    idx[38]=(int)(((bm_hash32((uint32_t)(s->nwres*131+s->neres*17
                    +s->wwres*7+s->nnres+65536)^(uint32_t)(ch<<4)
                    ^(uint32_t)sc^(uint32_t)node*40503u))
                    *0x9E3779B1u)>>(32-18));
    idx[39]=(((s->x&63)<<7)|((s->y&63)<<1)|(node&1));
    } else for(int m=32;m<BM_NM;m++) idx[m]=0;""")
s=s.replace("if(!(s->mask&(1u<<m)))","if(!((s->mask64>>m)&1u))")
s=s.replace("if(s->mask&(1u<<m))","if((s->mask64>>m)&1u)")
assert "s->mask&" not in s
rep("    int ap2ctx=((sc*8+(s->actbk&7))<<1)|(node&1);",
"""    int ap2ctx=s->rich?
        ((((stage<16?0:stage<48?1:2)*16+(sc&15))*8+(s->actbk&7))<<1)
            |(node&1)
        :((sc*8+(s->actbk&7))<<1)|(node&1);""")

# walk: WWW/NNN pixels + extra hbase
rep("            s->cWW=x>1?px[i-2]:s->cW; s->cNN=y>1?px[i-2*w]:s->cN;",
"""            s->cWW=x>1?px[i-2]:s->cW; s->cNN=y>1?px[i-2*w]:s->cN;
            s->cWWW=x>2?px[i-3]:s->cWW;
            s->cNNN=y>2?px[i-3*w]:s->cNN;""")
rep("""            s->hbase[9]=bm_hash32((s->cW^s->cN)*0x9E3779B1u^
                                  (s->cNW^s->cNE));""",
"""            s->hbase[9]=bm_hash32((s->cW^s->cN)*0x9E3779B1u^
                                  (s->cNW^s->cNE));
            s->hbase[10]=bm_hash32(((s->cW>>4)&0x0F0F0F0Fu)*0x9E3779B1u^
                                   ((s->cN>>4)&0x0F0F0F0Fu)^s->cNW);
            s->hbase[11]=bm_hash32(s->cNW^s->cNE*0x85EBCA6Bu^
                                   s->cWW*3u^s->cNN*5u);
            s->hbase[12]=bm_hash32(s->cW^s->cNW*0x85EBCA6Bu^
                                   s->cN*3u^s->cNE*7u);
            s->hbase[13]=bm_hash32(s->cWWW^s->cNNN*3u^s->cW*5u);""")

# copyx: 18 candidates
rep("""                uint32_t call_[12]={s->cW,s->matchpx,s->cN,succslot[0],
                    succslot[1],succslot[2],succslot[3],s->cNW,s->cNE,
                    s->succ[1],s->succ[2],succw1};
                int slotok=!s->noslots;
                int chall[12]={x>0,s->match_len>0&&(long)i>=s->match_off,
                    y>0,s->succ_hit[0],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,x&&y,y>0,
                    s->succ_hit[1],s->succ_hit[2],
                    s->succ_hit[1]&&slotok};""",
"""                uint32_t succw23[2],succn12[2];
                { BmSEnt*e1=bm_smap_ent(s,1,s->cW);
                  succw23[0]=e1->val[2]; succw23[1]=e1->val[3];
                  BmSEnt*e2=bm_smap_ent(s,2,s->cN);
                  succn12[0]=e2->val[1]; succn12[1]=e2->val[2]; }
                uint32_t call_[18]={s->cW,s->matchpx,s->cN,succslot[0],
                    succslot[1],succslot[2],succslot[3],s->cNW,s->cNE,
                    s->succ[1],s->succ[2],succw1,
                    succw23[0],succw23[1],succn12[0],succn12[1],
                    s->cWW,s->cNN};
                int slotok=!s->noslots;
                int chall[18]={x>0,s->match_len>0&&(long)i>=s->match_off,
                    y>0,s->succ_hit[0],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,x&&y,y>0,
                    s->succ_hit[1],s->succ_hit[2],
                    s->succ_hit[1]&&slotok,
                    s->succ_hit[1]&&slotok,s->succ_hit[1]&&slotok,
                    s->succ_hit[2]&&slotok,s->succ_hit[2]&&slotok,
                    x>1,y>1};""")
rep("""                const int *ord=ords[s->copyorder<5?s->copyorder:0];
                uint32_t cands[12]; int chit[12];
                for(int k=0;k<12;k++){ cands[k]=call_[ord[k]];
                    chit[k]=chall[ord[k]]&&
                        (ord[k]>=8||(s->copymask&(1<<ord[k]))); }""",
"""                const int *ord0=ords[s->copyorder<5?s->copyorder:0];
                int ord[18]; for(int k=0;k<12;k++)ord[k]=ord0[k];
                for(int k=12;k<18;k++)ord[k]=k;
                int ncand=s->copyx?18:12;
                uint32_t cands[18]; int chit[18];
                for(int k=0;k<ncand;k++){ cands[k]=call_[ord[k]];
                    chit[k]=chall[ord[k]]&&
                        (ord[k]>=8||(s->copymask&(1<<ord[k]))); }""")
rep("                for(int ci=0;ci<12&&!done;ci++){",
    "                for(int ci=0;ci<ncand&&!done;ci++){")
rep("""                    int v1=0,nv=0;
                    for(int k=0;k<12;k++) if(chit[k]&&k!=ci){""",
"""                    int v1=0,nv=0;
                    for(int k=0;k<ncand;k++) if(chit[k]&&k!=ci){""")
rep("                    bm_bit(s,ci,&bit);",
    "                    bm_bit(s,ci<12?ci:144+(ci-12),&bit);")


# xor-id (palmode5): code id^pred_id bits
rep("""                    else for(int bp=idbits-1;bp>=0;bp--){
                        int bb=s->enc?((id>>bp)&1):0;""",
"""                    else { int pred_id=0;
                      if(s->palmode==5)
                        pred_id=cid[1]>=0?cid[1]:cid[2]>=0?cid[2]:
                                cid[3]>=0?cid[3]:0;
                      int codev=s->enc?(id^pred_id):0;
                      for(int bp=idbits-1;bp>=0;bp--){
                        int bb=s->enc?((codev>>bp)&1):0;""")
rep("                              pb[k]=cid[k]>=0?((cid[k]>>bp)&1):-1;",
"""                              pb[k]=cid[k]>=0?
                                  (((cid[k]^pred_id)>>bp)&1):-1;""")
rep("""                        if(!s->enc&&bb) id|=1<<bp;
                        node=(node<<1)|bb; }""",
"""                        if(!s->enc&&bb) codev|=1<<bp;
                        node=(node<<1)|bb; }
                      if(!s->enc) id=codev^pred_id; }""")
# palette id bits: general idbits + new stages when palmode
rep("                    int idbits=s->mtfsz<=128?7:s->mtfsz<=512?9:11;",
    "                    int idbits=31-__builtin_clz((unsigned)s->mtfsz);")
rep("                        bm_bit(s,27-bp,&bb);",
    "                        bm_bit(s,s->palmode?128+bp:27-bp,&bb);")
# decode id validation for hashcache (both iddelta and plain paths)
rep("""                        if(!s->enc){
                            if(id<0||id>=s->mtfn) return 1;
                            cur=s->mtf[id]; }""",
"""                        if(!s->enc){
                            if(id<0||id>=s->mtfn) return 1;
                            if(bm_hashcache(s)&&!s->palvalid[id])
                                return 1;
                            cur=s->mtf[id]; }""")
rep("""                    if(!s->enc){
                        if(id>=s->mtfn) return 1;
                        cur=s->mtf[id]; }""",
"""                    if(!s->enc){
                        if(id>=s->mtfn) return 1;
                        if(bm_hashcache(s)&&!s->palvalid[id])
                            return 1;
                        cur=s->mtf[id]; }""")

# OLS extra taps
rep("""            int Mv[4],Sv[4];
            bm_vals(s,s->matchpx,Mv);""",
"""            int Mv[4],Sv[4],WWWv[4],NNNv[4];
            bm_vals(s,s->cWWW,WWWv); bm_vals(s,s->cNNN,NNNv);
            bm_vals(s,s->matchpx,Mv);""")
rep("""                int taps[6]={Wv[ch]-med,Nv[ch]-med,NWv[ch]-med,
                             NEv[ch]-med,WWv[ch]-med,NNv[ch]-med};""",
"""                int taps[12]={Wv[ch]-med,Nv[ch]-med,NWv[ch]-med,
                             NEv[ch]-med,WWv[ch]-med,NNv[ch]-med,
                             0,0,0,0,0,0};
                if(s->olsx){
                    taps[6]=WWWv[ch]-med; taps[7]=NNNv[ch]-med;
                    taps[8]=prevres;
                    taps[9]=s->succ_hit[0]?Sv[ch]-med:0;
                    taps[10]=s->match_len>0?Mv[ch]-med:0;
                    taps[11]=s->wres; }""")
rep("                for(int k=0;k<6;k++) acc+=(long)ow[k]*taps[k];",
    "                for(int k=0;k<12;k++) acc+=(long)ow[k]*taps[k];")
rep("""                        for(int k=0;k<6;k++){
                            int pr=err*taps[k];""",
"""                        for(int k=0;k<12;k++){
                            int pr=err*taps[k];""")

# palette update: hashcache insert + transpose
rep("""            if(s->mtfsz>0&&s->idcode){
                if(bm_id_lookup(s,cur)<0&&s->mtfn<s->mtfsz){
                    bm_id_insert(s,cur,s->mtfn);
                    s->mtf[s->mtfn++]=cur; }
            }""",
"""            if(s->mtfsz>0&&s->idcode){
                if(bm_hashcache(s)){
                    int slot=(int)(bm_hash32(cur)&
                                   (uint32_t)(s->mtfsz-1));
                    s->mtf[slot]=cur; s->palvalid[slot]=1; }
                else if(bm_ring(s)){
                    if(bm_id_lookup(s,cur)<0){
                        int slot;
                        if(s->mtfn<s->mtfsz) slot=s->mtfn++;
                        else { slot=s->ringptr;
                            s->ringptr=(s->ringptr+1)%s->mtfsz; }
                        s->mtf[slot]=cur;
                        bm_id_insert(s,cur,slot);
                        if(++s->ringn>200000){
                            for(int k=0;k<262144;k++)
                                s->idmap_v[k]=-1;
                            for(int k=0;k<s->mtfn;k++)
                                bm_id_insert(s,s->mtf[k],k);
                            s->ringn=0; } } }
                else if(bm_id_lookup(s,cur)<0&&s->mtfn<s->mtfsz){
                    bm_id_insert(s,cur,s->mtfn);
                    s->mtf[s->mtfn++]=cur; }
                else if(s->palmode==7){
                    int pos=bm_id_lookup(s,cur);
                    if(pos>0){ uint32_t other=s->mtf[pos-1];
                        s->mtf[pos-1]=cur; s->mtf[pos]=other;
                        bm_id_insert(s,cur,pos-1);
                        bm_id_insert(s,other,pos); } }
            }""")

# cfg parse: shared helper replacing both copies
oldparse="""    s->xf=cfg&3;
    static const int mtfsz_[4]={0,128,512,2048};
    static const int mtfpos_[4]={0,127,511,2047};
    s->mtfsz=mtfsz_[(cfg>>2)&3]; s->mtfmaxpos=mtfpos_[(cfg>>2)&3];
    s->rate=(cfg>>4)&3; s->wshift=17+((cfg>>6)&3);
    s->olsshift=5+2*(cfg2&3); s->actsplit=(cfg2>>2)&1;
    s->copyon=(cfg2>>3)&1; s->olsinit=(cfg2>>4)&1;
    s->biasfast=(cfg2>>5)&1; s->predbase=(cfg2>>6)&3;
    s->copymask=cfg3&255; s->baserule=cfg4&7;
    s->cprof=(cfg4>>5)&3; s->runext=(cfg4>>7)&1;
    { static const int ml[4]={2047,15,63,255};
      s->mtflimit=ml[(cfg4>>3)&3]; }
    s->copyorder=cfg5&7; s->possrc=(cfg5>>3)&1;
    s->transpose=(cfg5>>4)&1; s->noslots=(cfg5>>5)&1;
    s->idcode=(cfg5>>6)&1;
    s->iddelta=cfg6&1; s->actall=(cfg6>>1)&1;"""
assert s.count(oldparse)==2, s.count(oldparse)
s=s.replace(oldparse,"    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6);")
helper="""static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,
                         int cfg5,int cfg6){
    s->xf=cfg&3;
    static const int mtfsz_[4]={0,128,512,2048};
    static const int mtfpos_[4]={0,127,511,2047};
    s->mtfsz=mtfsz_[(cfg>>2)&3]; s->mtfmaxpos=mtfpos_[(cfg>>2)&3];
    s->rate=(cfg>>4)&3; s->wshift=17+((cfg>>6)&3);
    s->olsshift=5+2*(cfg2&3); s->actsplit=(cfg2>>2)&1;
    s->copyon=(cfg2>>3)&1; s->olsinit=(cfg2>>4)&1;
    s->biasfast=(cfg2>>5)&1; s->predbase=(cfg2>>6)&3;
    s->copymask=cfg3&255; s->baserule=cfg4&7;
    s->cprof=(cfg4>>5)&3; s->runext=(cfg4>>7)&1;
    { static const int ml[4]={2047,15,63,255};
      s->mtflimit=ml[(cfg4>>3)&3]; }
    s->copyorder=cfg5&7; s->possrc=(cfg5>>3)&1;
    s->transpose=(cfg5>>4)&1; s->noslots=(cfg5>>5)&1;
    s->idcode=(cfg5>>6)&1; s->copyx=(cfg5>>7)&1;
    s->iddelta=cfg6&1; s->actall=(cfg6>>1)&1;
    /* work-bitmix2 levers */
    s->palmode=(cfg6>>2)&7; s->olsx=(cfg6>>5)&1;
    s->mixx=(cfg6>>6)&1; s->rich=(cfg6>>7)&1;
    if(s->palmode==1||s->palmode==2)
        s->mtfsz=s->palmode==1?8192:16384;
    else if(s->palmode==3||s->palmode==4)
        s->mtfsz=s->palmode==3?8192:2048;
    else if(s->palmode==6){ s->mtfsz=8192; s->mtfn=s->mtfsz; }
    if(s->palmode>=1&&s->palmode<=6){
        s->mtfmaxpos=s->mtfsz-1; s->mtflimit=s->mtfsz-1; }
    s->idmapsz=(s->palmode==3||s->palmode==4)?262144:s->mtfsz*4;
    if(s->idmapsz<8192)s->idmapsz=8192;
    if(s->idmapsz>262144)s->idmapsz=262144;
    s->idmapmask=s->idmapsz-1;
}
"""
rep("static uint8_t *bitmix_encode_cfg(",helper+"static uint8_t *bitmix_encode_cfg(")
# mask64 set in encode + decode
rep("    s->mask=mask; if(!s->mask)s->mask=0xFFFFFFFFu;",
"""    s->mask=mask; if(!s->mask)s->mask=0xFFFFFFFFu;
    s->mask64=s->mask|(s->mixx?0xFF00000000ull:0);""")
rep("""    memcpy(&s->mask,data+6,4);
    if(!s->mask){ bm_state_free(s); free(s); return 1; }""",
"""    memcpy(&s->mask,data+6,4);
    if(!s->mask){ bm_state_free(s); free(s); return 1; }
    s->mask64=s->mask|(s->mixx?0xFF00000000ull:0);""")

tmp=os.path.join(BASE,"bitmix.inc.c.tmp")
open(tmp,"w").write(s); os.replace(tmp,os.path.join(BASE,"bitmix.inc.c"))
print("patched bitmix2 ok",len(s))
