#!/usr/bin/env python3
"""Merge14 wiring (candidate only): flatclose base (HP_FLATCLOSE=1
implies merge13, hdr36 cfg12 bits4-7, archive 4,345,848) +
fastdec round-2 exact trim (work-fastdec/patch_fastdec2.py)
adapted to the flatclose/merge13 engine. Adaptations vs the
round-2 patch, all semantics-preserving: cfg11 models 88-99 in
the BmAct lists; sh_hashm1/cfg12 hash-rate shift selection;
flatclose logit temperature 38/64 (fc&1) in the mixer tail;
APM-off cfg12 bits0/1 (p selection + update skip); weight clamp
cfg12&8 (8192 vs 4096); hash-wide table sizing hs=(cfg10&2)+
(cfg11&1) in arena total + alloc; segremfine need_seg includes
cfg11&8 (idx95); smap free loop shape. Every trim change is
output-identical for every config: plain / merge13 / flatclose
encoded bytes unchanged, no format change (hdr36 as flatclose).
Host: HP_MERGE14=1 implies HP_FLATCLOSE=1 (explicit lane env
wins), which implies HP_MERGE13=1 -> holes3+merge12 chain.
BM_STAGE_MAX caps trim stages (dev A/B); default all.
Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(BASE, "bitmix.inc.c")).read()
MAXSTAGE = int(os.environ.get("BM_STAGE_MAX", "5"))
def rep(old, new, n=1):
    global src
    c = src.count(old)
    assert c == n, (c, old[:90])
    src = src.replace(old, new)

rep("""   work-fastdec/merge13: exact decode-cost trim, byte-identical
   for every config (see patch_fastdec.py),""",
"""   work-fastdec/merge13+merge14: exact decode-cost trim (rounds
   1+2, patch_merge14.py), byte-identical for every config,""")

# ================= stage 1: mixer core =================
if MAXSTAGE >= 1:
    rep("typedef struct { uint64_t key; uint32_t val[8]; uint32_t pos; } BmSEnt;",
        "typedef struct { uint64_t key; uint32_t val[8]; uint32_t pos; } BmSEnt;\n"
        "typedef struct { uint32_t *e; int mask; const uint8_t *sh; int m; } BmAct;")
    rep("    int act_copy[BM_NM], act_lit[BM_NM], act_non[BM_NM];",
        "    BmAct act_copy[BM_NM], act_lit[BM_NM], act_non[BM_NM];")
    # act list fill -> BmAct entries (sh patched after sh_of known)
    i0 = src.index("    { int nc=0,nl=0,nn=0;")
    i1 = src.index("    { static const uint8_t thr[4][5]=", i0)
    src = src[:i0] + """    { int nc=0,nl=0,nn=0;
#define BM_ACT(dst,cnt,m) dst[cnt++]=(BmAct){s->tab_e[m],s->tabmask[m],0,m}
      for(int m=0;m<40;m++) if(act[m]){
          BM_ACT(s->act_copy,nc,m); BM_ACT(s->act_lit,nl,m);
          BM_ACT(s->act_non,nn,m); }
      for(int m=40;m<64;m++) if(act[m]) BM_ACT(s->act_copy,nc,m);
      if(s->extctx&4) for(int m=64;m<68;m++) BM_ACT(s->act_copy,nc,m);
      if(s->extctx&8) for(int m=68;m<72;m++){
          BM_ACT(s->act_lit,nl,m); BM_ACT(s->act_non,nn,m); }
      if(s->cfg10&4) for(int m=72;m<76;m++) BM_ACT(s->act_lit,nl,m);
      if(s->cfg10&8) for(int m=80;m<84;m++) BM_ACT(s->act_copy,nc,m);
      if(s->cfg10&16) for(int m=84;m<88;m++) BM_ACT(s->act_copy,nc,m);
      if(s->cfg11&4) for(int m=88;m<92;m++) BM_ACT(s->act_lit,nl,m);
      if(s->cfg11&8) for(int m=92;m<96;m++) BM_ACT(s->act_copy,nc,m);
      if(s->cfg11&16) for(int m=96;m<100;m++) BM_ACT(s->act_non,nn,m);
#undef BM_ACT
      s->nact_copy=nc; s->nact_lit=nl; s->nact_non=nn; }
""" + src[i1:]
    rep("""      for(int m=0;m<BM_NM;m++)
          s->sh_of[m]=bm_ishash(m)?
              ((s->cfg10&128)&&!(s->cfg12&4)?s->sh_hash:
               !(s->cfg10&128)&&(s->cfg12&4)?s->sh_hashm1:
               s->sh_norm):s->sh_norm; }""",
"""      for(int m=0;m<BM_NM;m++)
          s->sh_of[m]=bm_ishash(m)?
              ((s->cfg10&128)&&!(s->cfg12&4)?s->sh_hash:
               !(s->cfg10&128)&&(s->cfg12&4)?s->sh_hashm1:
               s->sh_norm):s->sh_norm;
      { BmAct *lists[3]={s->act_copy,s->act_lit,s->act_non};
        int ns[3]={s->nact_copy,s->nact_lit,s->nact_non};
        for(int l=0;l<3;l++) for(int k=0;k<ns[l];k++)
            lists[l][k].sh=s->sh_of[lists[l][k].m]; } }""")
    # bm_bit tail: sum/APM/range/update, slice-replace
    i0 = src.index("    int logits[BM_NM]; int sum=0;")
    i1 = src.index("/* precomputed candidate residual predbit parts")
    src = src[:i0] + """    int logits[BM_NM]; uint32_t *eptr[BM_NM]; uint32_t eval_[BM_NM];
    int sum=0;
    int16_t *W=s->wgt[wctx];
    const BmAct *actlist=copystage?s->act_copy:lit?s->act_lit:s->act_non;
    int nact=copystage?s->nact_copy:lit?s->nact_lit:s->nact_non;
    for(int k=0;k<nact;k++){ const BmAct*a=&actlist[k];
        eptr[k]=a->e+(idx[a->m]&a->mask); }
    for(int k=0;k<nact;k++) __builtin_prefetch(eptr[k],1,1);
    { const int16_t *stretch=s->stretch_xor;
      for(int k=0;k<nact;k++){ uint32_t en=*eptr[k]; eval_[k]=en;
          int lg=stretch[en&0xFFFF]; logits[k]=lg;
          sum+=W[actlist[k].m]*lg; } }
    int logit=sum>>14;
    if(s->fc&1) logit=logit*38>>6; /* flatclose temperature */
    int pmix=s->squash_full[logit<-2048?0:logit>2047?4095:logit+2048];
    /* APM1: per weight-context; APM2: stageclass x activity */
    int xx=logit+2048; if(xx<0)xx=0; if(xx>4095)xx=4095;
    int ap1=wctx*33+(xx>>7); if(ap1>wctx*33+31)ap1=wctx*33+31;
    uint32_t a1e0=s->apm1.e[ap1], a1e1=s->apm1.e[ap1+1];
    int ap1a=(int)(a1e0&0xFFFF)^8192;
    int ap1b=(int)(a1e1&0xFFFF)^8192;
    int p=(s->cfg12&1)?pmix:ap1a+((ap1b-ap1a)*(xx&127)>>7);
    int lg2=s->stretch_xor[(p<2?2:p>16382?16382:p)^8192];
    int yy=lg2+2048; if(yy<0)yy=0; if(yy>4095)yy=4095;
    int ap2ctx=(copystage&&(s->copyctx&4)&&!s->rich)?
        256+cstage*16+(s->actbk<<1)+(s->prev_hit==s->cand_type)
        :s->rich?
        ((((stage<16?0:stage<48?1:2)*16+(sc&15))*8+(s->actbk&7))<<1)
            |(node&1)
        :((sc*8+(s->actbk&7))<<1)|(node&1);
    int ap2=ap2ctx*33+(yy>>7); if(ap2>ap2ctx*33+31)ap2=ap2ctx*33+31;
    uint32_t a2e0=s->apm2.e[ap2], a2e1=s->apm2.e[ap2+1];
    int ap2a=(int)(a2e0&0xFFFF)^8192;
    int ap2b=(int)(a2e1&0xFFFF)^8192;
    if(!(s->cfg12&2)) p=ap2a+((ap2b-ap2a)*(yy&127)>>7);
    if(p<2)p=2; if(p>16382)p=16382;
    if(s->enc){
        if(bm_stat_on<0) bm_stat_on=getenv("HP_BITMIX_STATS")?1:0;
        if(bm_stat_on&&stage<128){ double q=p/16384.0;
            bm_stat_cost[stage]+=-log2(*bit?q:1.0-q);
            bm_stat_cnt[stage]++; bm_stat_one[stage]+=*bit; }
        Enc*e=s->enc;
        uint32_t bound=(e->range>>14)*(uint32_t)p;
        if(*bit){ e->low+=e->range-bound; e->range=bound; }
        else e->range-=bound;
        while(e->range<0x1000000u){ e->range<<=8; enc_shift(e); }
    } else {
        Dec*d=s->dec;
        uint32_t bound=(d->range>>14)*(uint32_t)p;
        if(d->code>=d->range-bound){
            *bit=1; d->code-=d->range-bound; d->range=bound;
        } else { *bit=0; d->range-=bound; }
        while(d->range<0x1000000u){
            d->range<<=8; d->code=(d->code<<8)|dec_byte(d); }
    }
    int bitv=*bit;
    int err=(bitv<<14)-pmix;
    int wsh=s->wshift+((copystage&&(s->cfg10&128))?1:0);
    int cl=(s->cfg12&8)?8192:4096;
    /* tab update sign is known from bit (p in [2,16382]);
       weight update is identity when logit==0 (W already
       clamped to [-2048,4096] by init/updates) */
    if(bitv){
      for(int k=0;k<nact;k++){ uint32_t en=eval_[k];
        int pp=(int)(en&0xFFFF)^8192;
        int sh=actlist[k].sh[en>>16];
        pp+=(16384-pp+(1<<(sh-1)))>>sh; if(pp>16382)pp=16382;
        int n=(int)(en>>16); if(n<255)n++;
        *eptr[k]=(uint32_t)(pp^8192)|((uint32_t)n<<16);
        int lg=logits[k];
        if(lg){ int m=actlist[k].m;
          int nw=W[m]+((err*lg)>>wsh);
          if(nw>cl)nw=cl; if(nw<-cl/2)nw=-cl/2;
          W[m]=(int16_t)nw; } }
    } else {
      for(int k=0;k<nact;k++){ uint32_t en=eval_[k];
        int pp=(int)(en&0xFFFF)^8192;
        int sh=actlist[k].sh[en>>16];
        pp-=(pp+(1<<(sh-1)))>>sh; if(pp<2)pp=2;
        int n=(int)(en>>16); if(n<255)n++;
        *eptr[k]=(uint32_t)(pp^8192)|((uint32_t)n<<16);
        int lg=logits[k];
        if(lg){ int m=actlist[k].m;
          int nw=W[m]+((err*lg)>>wsh);
          if(nw>cl)nw=cl; if(nw<-cl/2)nw=-cl/2;
          W[m]=(int16_t)nw; } }
    }
    { const uint8_t *ash=s->sh_apm[lit?0:1];
      uint32_t *aptr[4]={&s->apm1.e[ap1],&s->apm1.e[ap1+1],
                         &s->apm2.e[ap2],&s->apm2.e[ap2+1]};
      uint32_t aen[4]={a1e0,a1e1,a2e0,a2e1};
      if(bitv) for(int k=0;k<4;k++){
          if(k<2?(s->cfg12&1):(s->cfg12&2)) continue;
          uint32_t en=aen[k];
          int pp=(int)(en&0xFFFF)^8192, sh=ash[en>>16];
          pp+=(16384-pp+(1<<(sh-1)))>>sh; if(pp>16382)pp=16382;
          int n=(int)(en>>16); if(n<255)n++;
          *aptr[k]=(uint32_t)(pp^8192)|((uint32_t)n<<16); }
      else for(int k=0;k<4;k++){
          if(k<2?(s->cfg12&1):(s->cfg12&2)) continue;
          uint32_t en=aen[k];
          int pp=(int)(en&0xFFFF)^8192, sh=ash[en>>16];
          pp-=(pp+(1<<(sh-1)))>>sh; if(pp<2)pp=2;
          int n=(int)(en>>16); if(n<255)n++;
          *aptr[k]=(uint32_t)(pp^8192)|((uint32_t)n<<16); } }
    if(copystage&&(s->cfg10&8)){
        int t=s->cand_type&31;
        s->type_ema[t]+=((bitv<<8)-s->type_ema[t])>>4; }
}
""" + src[i1:]

# ================= stage 2: successor map 32B =================
if MAXSTAGE >= 2:
    rep("typedef struct { uint64_t key; uint32_t val[8]; uint32_t pos; } BmSEnt;",
        "typedef struct { uint64_t key; uint32_t val[4]; uint32_t pos; } BmSEnt;")
    rep("    BmSEnt *smap[6]; uint8_t *smap_valid[6];",
        "    BmSEnt *smap[6]; uint8_t *smap_valid[6]; uint32_t *smapx[6];")
    rep("""        s->smap[m]=calloc((size_t)1<<(s->sbits[m]),sizeof(BmSEnt));
        s->smap_valid[m]=calloc((size_t)1<<(s->sbits[m]-3),1);""",
"""        s->smap[m]=calloc((size_t)1<<(s->sbits[m]),sizeof(BmSEnt));
        s->smap_valid[m]=calloc((size_t)1<<(s->sbits[m]-3),1);
        s->smapx[m]=(s->cfg10&32)?
            calloc((size_t)1<<(s->sbits[m]),16):NULL;""")
    rep("    for(int m=0;m<6;m++){ free(s->smap[m]); free(s->smap_valid[m]); }",
        "    for(int m=0;m<6;m++){ free(s->smap[m]); free(s->smapx[m]);\n"
        "        free(s->smap_valid[m]); }")
    # ent/hit/get/put helpers, slice-replace
    i0 = src.index("static inline BmSEnt* bm_smap_ent")
    i1 = src.index("/* one mixer bit;")
    src = src[:i0] + """static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key,
                                   uint32_t*slot){
    uint32_t h=bm_hash32((uint32_t)key^(uint32_t)(key>>32)*0x85EBCA6Bu);
    *slot=h&((1u<<s->sbits[m])-1);
    return &s->smap[m][*slot]; }
/* 0 miss, 1 valid hit, 2 sentinel false-hit: original memset
   0xFF entry has key=~0,val/pos=0xFFFFFFFF, so an empty slot
   "hits" key ~0 (white/white neighbor pair) -- format semantics,
   emulated exactly */
static inline int bm_smap_hit(BmState*s,int m,uint32_t slot,
                              BmSEnt*e,uint64_t key){
    if((s->smap_valid[m][slot>>3]>>(slot&7))&1)
        return e->key==key?1:0;
    return key==~0ull?2:0; }
static inline uint32_t bm_smap_get(BmState*s,int m,uint64_t key,
                                   int*hit,uint32_t*pos){
    uint32_t slot; BmSEnt*e=bm_smap_ent(s,m,key,&slot);
    int st=bm_smap_hit(s,m,slot,e,key);
    *hit=st!=0;
    *pos=st==1?e->pos:0xFFFFFFFFu;
    return st==1?e->val[0]:0xFFFFFFFFu; }
/* st = hit status from pixel start (no smap writes between
   then and put, per map); val[4..7] live in smapx (cfg10&32) */
static inline void bm_smap_put_ent(BmState*s,int m,BmSEnt*e,
                                   uint32_t slot,int st,
                                   uint64_t key,uint32_t val,
                                   uint32_t pos){
    uint32_t *vx=s->smapx[m]?s->smapx[m]+(size_t)slot*4:NULL;
    if(!st){ e->key=key;
        s->smap_valid[m][slot>>3]|=(uint8_t)(1u<<(slot&7));
        for(int k=0;k<4;k++) e->val[k]=val;
        if(vx) for(int k=0;k<4;k++) vx[k]=val; }
    else { if(st==2){ e->key=key;
            for(int k=0;k<4;k++) e->val[k]=0xFFFFFFFFu;
            if(vx) for(int k=0;k<4;k++) vx[k]=0xFFFFFFFFu;
            s->smap_valid[m][slot>>3]|=(uint8_t)(1u<<(slot&7)); }
        if(vx){ int k=0;
            while(k<8&&(k<4?e->val[k]:vx[k-4])!=val)k++;
            if(k==8)k=7;
            for(int j=k;j>0;j--){
                uint32_t pv=j-1<4?e->val[j-1]:vx[j-5];
                if(j<4)e->val[j]=pv; else vx[j-4]=pv; }
            e->val[0]=val; }
        else { int k=0; while(k<4&&e->val[k]!=val)k++;
            if(k==4)k=3;
            for(int j=k;j>0;j--) e->val[j]=e->val[j-1];
            e->val[0]=val; } }
    e->pos=pos; }
static inline void bm_smap_put(BmState*s,int m,uint64_t key,
                               uint32_t val,uint32_t pos){
    uint32_t slot; BmSEnt*e=bm_smap_ent(s,m,key,&slot);
    bm_smap_put_ent(s,m,e,slot,bm_smap_hit(s,m,slot,e,key),
                    key,val,pos); }
""" + src[i1:]
    # walk call sites
    rep("""            BmSEnt *se0=bm_smap_ent(s,0,key0);
            BmSEnt *se1=bm_smap_ent(s,1,s->cW);
            BmSEnt *se2=bm_smap_ent(s,2,s->cN);
            BmSEnt *se3=NULL,*se4=NULL,*se5=NULL;
            uint64_t key3=0,key4=0,key5=0;
            int st0=bm_smap_hit(s,0,se0,key0);
            int st1=bm_smap_hit(s,1,se1,s->cW);
            int st2=bm_smap_hit(s,2,se2,s->cN);""",
"""            uint32_t sl0,sl1,sl2,sl3=0,sl4=0,sl5=0;
            int st3=0,st4=0,st5=0;
            BmSEnt *se0=bm_smap_ent(s,0,key0,&sl0);
            BmSEnt *se1=bm_smap_ent(s,1,s->cW,&sl1);
            BmSEnt *se2=bm_smap_ent(s,2,s->cN,&sl2);
            BmSEnt *se3=NULL,*se4=NULL,*se5=NULL;
            uint64_t key3=0,key4=0,key5=0;
            int st0=bm_smap_hit(s,0,sl0,se0,key0);
            int st1=bm_smap_hit(s,1,sl1,se1,s->cW);
            int st2=bm_smap_hit(s,2,sl2,se2,s->cN);""")
    rep("""                    se3=bm_smap_ent(s,3,key3);
                    se4=bm_smap_ent(s,4,key4);
                    se5=bm_smap_ent(s,5,key5);
                    int st3=bm_smap_hit(s,3,se3,key3);
                    int st4=bm_smap_hit(s,4,se4,key4);
                    int st5=bm_smap_hit(s,5,se5,key5);""",
"""                    se3=bm_smap_ent(s,3,key3,&sl3);
                    se4=bm_smap_ent(s,4,key4,&sl4);
                    se5=bm_smap_ent(s,5,key5,&sl5);
                    st3=bm_smap_hit(s,3,sl3,se3,key3);
                    st4=bm_smap_hit(s,4,sl4,se4,key4);
                    st5=bm_smap_hit(s,5,sl5,se5,key5);""")
    rep("                  for(int k=0;k<4;k++) succslot47[k]=se0->val[4+k];",
        "                  for(int k=0;k<4;k++)\n"
        "                      succslot47[k]=s->smapx[0][(size_t)sl0*4+k];")
    rep("""            bm_smap_put_ent(s,0,se0,key0,cur,(uint32_t)i);
            bm_smap_put_ent(s,1,se1,s->cW,cur,(uint32_t)i);
            bm_smap_put_ent(s,2,se2,s->cN,cur,(uint32_t)i);""",
"""            bm_smap_put_ent(s,0,se0,sl0,st0,key0,cur,(uint32_t)i);
            bm_smap_put_ent(s,1,se1,sl1,st1,s->cW,cur,(uint32_t)i);
            bm_smap_put_ent(s,2,se2,sl2,st2,s->cN,cur,(uint32_t)i);""")
    rep("""                    bm_smap_put_ent(s,3,se3,key3,cur,(uint32_t)i);
                    bm_smap_put_ent(s,4,se4,key4,cur,(uint32_t)i);
                    bm_smap_put_ent(s,5,se5,key5,cur,(uint32_t)i);""",
"""                    bm_smap_put_ent(s,3,se3,sl3,st3,key3,cur,(uint32_t)i);
                    bm_smap_put_ent(s,4,se4,sl4,st4,key4,cur,(uint32_t)i);
                    bm_smap_put_ent(s,5,se5,sl5,st5,key5,cur,(uint32_t)i);""")

# ================= stage 3: walk arrays =================
if MAXSTAGE >= 3:
    rep("    int *hrun_prev, *hrun_cur;\n", "")
    rep("    int *hitrow_prev, *hitrow_cur;\n    int *seglen_prev, *segoff_prev, *seglen_cur, *segoff_cur;",
        "    uint8_t *hitrow_prev, *hitrow_cur;")
    rep("    int32_t *indres;", "    int32_t *indres; uint8_t *vrun8;")
    # vrun field: keep name, change type
    rep("    int *vrun;\n", "")
    rep("""    s->vrun=calloc(w,4);
    s->hrun_prev=calloc(w,4); s->hrun_cur=calloc(w,4);
    s->hitrow_prev=calloc(w,4); s->hitrow_cur=calloc(w,4);
    s->seglen_prev=calloc(w,4); s->segoff_prev=calloc(w,4);
    s->seglen_cur=calloc(w,4); s->segoff_cur=calloc(w,4);""",
"""    s->vrun8=calloc(w,1);
    s->hitrow_prev=calloc(w,1); s->hitrow_cur=calloc(w,1);""")
    rep("""    free(s->mtf); free(s->palvalid); free(s->vrun); free(s->indres);
    free(s->hrun_prev); free(s->hrun_cur);
    free(s->col_c); free(s->col_pos); free(s->col_cnt);
    free(s->hitrow_prev); free(s->hitrow_cur);
    free(s->seglen_prev); free(s->segoff_prev);
    free(s->seglen_cur); free(s->segoff_cur);""",
"""    free(s->mtf); free(s->palvalid); free(s->vrun8); free(s->indres);
    free(s->col_c); free(s->col_pos); free(s->col_cnt);
    free(s->hitrow_prev); free(s->hitrow_cur);""")
    # prev-row run pointer state at walk start
    rep("""    for(int y=0;y<h;y++){
        int16_t *valcur=s->valrow[y&3];""",
"""    int need_seg=(s->copyctx&9)||(s->extctx&12)||(s->cfg10&16)||(s->cfg11&8);
    for(int y=0;y<h;y++){
        /* prev-row equal-run [ps,pe] containing x, monotonic;
           seglen=pe-ps, segoff=x-ps, segrem=pe-x-1,
           hrun_prev[x]=x-ps (exact vs old seg/hrun arrays) */
        int ps=0,pe=0,ps_prev=0;
        const uint32_t *prow=y?px+(size_t)(y-1)*w:NULL;
        if(y&&need_seg){ while(pe+1<w&&prow[pe+1]==prow[0])pe++; }
        int16_t *valcur=s->valrow[y&3];""")
    rep("""        for(int x=0;x<w;x++){
            s->x=x;""",
"""        for(int x=0;x<w;x++){
            s->x=x;
            if(y&&need_seg) while(x>pe){ ps_prev=ps; ps=pe+1; pe=ps;
                while(pe+1<w&&prow[pe+1]==prow[ps])pe++; }""")
    rep("""            if((s->extctx&4)||(s->cfg10&16)||(s->cfg11&8)){
                s->runfine=bm_finebk(run);
                s->segremfine=bm_finebk(y&&s->seglen_prev[x]>0?
                    s->seglen_prev[x]-s->segoff_prev[x]-1:0); }
            s->vrunbk=bm_runbk_of(s->vrun[x]);
            s->hitabove=y?s->hitrow_prev[x]:24;
            if((s->copyctx&8)||(s->extctx&12)){
              s->seglenbk=bm_runbk_of(y?s->seglen_prev[x]:0);
              s->segoffbk=bm_runbk_of(y?s->segoff_prev[x]:0);
              s->segrembk=bm_runbk_of(y&&s->seglen_prev[x]>0?
                  s->seglen_prev[x]-s->segoff_prev[x]-1:0);""",
"""            if((s->extctx&4)||(s->cfg10&16)||(s->cfg11&8)){
                s->runfine=bm_finebk(run);
                s->segremfine=bm_finebk(y&&pe>ps?pe-x-1:0); }
            s->vrunbk=bm_runbk_of(s->vrun8[x]);
            s->hitabove=y?s->hitrow_prev[x]:24;
            if((s->copyctx&8)||(s->extctx&12)){
              s->seglenbk=bm_runbk_of(y?pe-ps:0);
              s->segoffbk=bm_runbk_of(y?x-ps:0);
              s->segrembk=bm_runbk_of(y&&pe>ps?pe-x-1:0);""")
    rep("""                        if(s->copyctx&1) s->cand_runbk=
                            ord[ci]==0||ord[ci]==16?s->runbk:
                            ord[ci]==2?bm_runbk_of(y?s->hrun_prev[x]:0):
                            ord[ci]==7?bm_runbk_of((x&&y)?
                                s->hrun_prev[x-1]:0):
                            ord[ci]==8?bm_runbk_of(y?
                                s->hrun_prev[x+1<w?x+1:x]:0):
                            ord[ci]==17?s->vrunbk:0;""",
"""                        if(s->copyctx&1) s->cand_runbk=
                            ord[ci]==0||ord[ci]==16?s->runbk:
                            ord[ci]==2?bm_runbk_of(y?x-ps:0):
                            ord[ci]==7?bm_runbk_of((x&&y)?
                                (x>ps?x-1-ps:(x-1)-ps_prev):0):
                            ord[ci]==8?bm_runbk_of(y?
                                (x+1<w?(x+1<=pe?x+1-ps:0):x-ps):0):
                            ord[ci]==17?s->vrunbk:0;""")
    rep("            s->vrun[x]=(y&&cur==s->cN)?s->vrun[x]+1:0;",
        "            s->vrun8[x]=(y&&cur==s->cN)?\n"
        "                (s->vrun8[x]<64?s->vrun8[x]+1:64):0;")
    rep("            s->hrun_cur[x]=(x&&cur==s->cW)?s->hrun_cur[x-1]+1:0;\n", "")
    # row-end swaps + seg scan
    i0 = src.index("        { int *t=s->hrun_prev;")
    i1 = src.index("    }\n    return 0;\n}", i0)
    src = src[:i0] + """        { uint8_t *t=s->hitrow_prev; s->hitrow_prev=s->hitrow_cur;
          s->hitrow_cur=t; }
""" + src[i1:]
    # dead spreadbk on hits (only literal bits read it; done
    # pixels evaluate no literal bit, next pixel overwrites)
    rep("""                int spread=0;
                { int mn=Wv[ch],mx=Wv[ch];""",
"""                int spread=0;
                if(!done){ int mn=Wv[ch],mx=Wv[ch];""")

# ================= stage 4: arena =================
if MAXSTAGE >= 4:
    rep("typedef struct { uint32_t *e; } BmTab; /* (p^8192)|(n<<16) */",
        "typedef struct { uint32_t *e; } BmTab; /* (p^8192)|(n<<16) */\n"
        "#if defined(__linux__)\n#include <sys/mman.h>\n#endif")
    rep("    int idmapalloc, colmask;",
        "    int idmapalloc, colmask;\n"
        "    void *arena; size_t arena_len, arena_off;")
    # arena helpers before bm_tab_init
    rep("""static void bm_tab_init(BmTab*t,int size){
    t->e=calloc((size_t)size,4); } /* p=8192,n=0 */""",
"""/* zeroed arena for tabs/smaps: one mmap, MADV_HUGEPAGE where
   available (random access over ~40MB of tables; TLB reach).
   Allocation strategy only -- no format semantics. Fallback:
   calloc per object (arena NULL) when mmap unavailable. */
static void *bm_arena_alloc(BmState*s,size_t bytes){
    bytes=(bytes+63)&~(size_t)63;
    if(s->arena){ void *p=(char*)s->arena+s->arena_off;
        s->arena_off+=bytes; return p; }
    return calloc(1,bytes); }
static void bm_arena_open(BmState*s,size_t total){
    s->arena=NULL; s->arena_len=0; s->arena_off=0;
#if defined(__linux__)
    total=(total+(2u<<20)-1)&~((size_t)(2u<<20)-1);
    void *p=mmap(NULL,total,PROT_READ|PROT_WRITE,
                 MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(p!=MAP_FAILED){ s->arena=p; s->arena_len=total;
#ifdef MADV_HUGEPAGE
        madvise(p,total,MADV_HUGEPAGE);
#endif
    }
#else
    (void)total;
#endif
}
static void bm_tab_init(BmTab*t,int size){
    t->e=calloc((size_t)size,4); } /* p=8192,n=0 */""")
    # tabs_init: compute total + open arena, allocate from it
    rep("""    for(int m=0;m<BM_NM;m++){
        if(!act[m]){ s->tab[m].e=NULL; s->tab_e[m]=NULL;
                      s->tabmask[m]=0; continue; }
        int sz=bm_sizes[m]<<((bm_ishash(m)?((s->cfg10&2)?1:0)+((s->cfg11&1)?1:0):0));
        if(s->lite&&sz>(1<<18)) sz=1<<18;
        bm_tab_init(&s->tab[m],sz);
        s->tab_e[m]=s->tab[m].e;
        s->tabmask[m]=sz-1; }""",
"""    { size_t total=0;
      for(int m=0;m<BM_NM;m++) if(act[m]){
          int sz=bm_sizes[m]<<((bm_ishash(m)?((s->cfg10&2)?1:0)+((s->cfg11&1)?1:0):0));
          if(s->lite&&sz>(1<<18)) sz=1<<18;
          total+=(size_t)sz*4+64; }
      for(int m=0;m<6;m++){
          if(m>=3&&!(s->copyctx&16)) continue;
          total+=((size_t)1<<s->sbits[m])*sizeof(BmSEnt)+64;
          total+=((size_t)1<<(s->sbits[m]-3))+64;
          if(s->cfg10&32) total+=((size_t)1<<s->sbits[m])*16+64; }
      if(s->copyctx&2){ int cb=s->lite?17:19;
          total+=(size_t)(1<<cb)*12+192; }
      total+=(size_t)(s->lite?s->idmapsz:262144)*8+64;
      if(act[29]) total+=(size_t)(1<<18)*4+64;
      bm_arena_open(s,total); }
    for(int m=0;m<BM_NM;m++){
        if(!act[m]){ s->tab[m].e=NULL; s->tab_e[m]=NULL;
                      s->tabmask[m]=0; continue; }
        int sz=bm_sizes[m]<<((bm_ishash(m)?((s->cfg10&2)?1:0)+((s->cfg11&1)?1:0):0));
        if(s->lite&&sz>(1<<18)) sz=1<<18;
        s->tab[m].e=bm_arena_alloc(s,(size_t)sz*4);
        s->tab_e[m]=s->tab[m].e;
        s->tabmask[m]=sz-1; }""")
    rep("""        s->smap[m]=calloc((size_t)1<<(s->sbits[m]),sizeof(BmSEnt));
        s->smap_valid[m]=calloc((size_t)1<<(s->sbits[m]-3),1);
        s->smapx[m]=(s->cfg10&32)?
            calloc((size_t)1<<(s->sbits[m]),16):NULL;""",
"""        s->smap[m]=bm_arena_alloc(s,
            ((size_t)1<<(s->sbits[m]))*sizeof(BmSEnt));
        s->smap_valid[m]=bm_arena_alloc(s,
            (size_t)1<<(s->sbits[m]-3));
        s->smapx[m]=(s->cfg10&32)?bm_arena_alloc(s,
            ((size_t)1<<(s->sbits[m]))*16):NULL;""")
    rep("""        int cb=s->lite?17:19; s->colmask=(1<<cb)-1;
        s->col_c=malloc(sizeof(uint32_t)*(1<<cb));
        s->col_pos=malloc(sizeof(int32_t)*(1<<cb));
        s->col_cnt=calloc(1<<cb,4);""",
"""        int cb=s->lite?17:19; s->colmask=(1<<cb)-1;
        s->col_c=bm_arena_alloc(s,sizeof(uint32_t)*(1<<cb));
        s->col_pos=bm_arena_alloc(s,sizeof(int32_t)*(1<<cb));
        s->col_cnt=bm_arena_alloc(s,sizeof(int32_t)*(1<<cb));""")
    rep("    s->idmap_e=calloc((size_t)s->idmapalloc,8);",
        "    s->idmap_e=bm_arena_alloc(s,(size_t)s->idmapalloc*8);")
    rep("        s->indres=malloc(sizeof(int32_t)*(1<<18));",
        "        s->indres=bm_arena_alloc(s,sizeof(int32_t)*(1<<18));")
    # state_free: arena objects freed by munmap only
    i0 = src.index("static void bm_state_free(BmState*s){")
    i1 = src.index("static inline BmSEnt* bm_smap_ent", i0)
    src = src[:i0] + """static void bm_state_free(BmState*s){
    if(s->arena){
#if defined(__linux__)
        munmap(s->arena,s->arena_len);
#endif
        s->arena=NULL;
    } else {
        for(int m=0;m<BM_NM;m++) free(s->tab[m].e);
        for(int m=0;m<6;m++){ free(s->smap[m]); free(s->smapx[m]);
            free(s->smap_valid[m]); }
        free(s->col_c); free(s->col_pos); free(s->col_cnt);
        free(s->idmap_e); free(s->indres);
    }
    free(s->apm1.e); free(s->apm2.e);
    free(s->stretch_xor); free(s->squash_full);
    for(int r=0;r<4;r++) free(s->valrow[r]);
    free(s->mtf); free(s->palvalid); free(s->vrun8);
    free(s->hitrow_prev); free(s->hitrow_cur);
    for(int r=0;r<3;r++) free(s->resrow[r]); }
""" + src[i1:]

# ================= stage 5: hash sharing + skips =================
if MAXSTAGE >= 5:
    rep("""static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key,
                                   uint32_t*slot){
    uint32_t h=bm_hash32((uint32_t)key^(uint32_t)(key>>32)*0x85EBCA6Bu);
    *slot=h&((1u<<s->sbits[m])-1);
    return &s->smap[m][*slot]; }""",
"""static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key,
                                   uint32_t*slot){
    uint32_t h=bm_hash32((uint32_t)key^(uint32_t)(key>>32)*0x85EBCA6Bu);
    *slot=h&((1u<<s->sbits[m])-1);
    return &s->smap[m][*slot]; }
/* entry from precomputed hash32(key) (single-pixel keys W/N) */
static inline BmSEnt* bm_smap_ent_h(BmState*s,int m,uint32_t h,
                                    uint32_t*slot){
    *slot=h&((1u<<s->sbits[m])-1);
    return &s->smap[m][*slot]; }""")
    rep("""    uint32_t *vx=s->smapx[m]?s->smapx[m]+(size_t)slot*4:NULL;""",
"""    if(st==1&&e->val[0]==val){ e->pos=pos; return; }
    uint32_t *vx=s->smapx[m]?s->smapx[m]+(size_t)slot*4:NULL;""")
    # id lookup with precomputed hash
    i0 = src.index("static int bm_id_lookup(BmState*s,uint32_t c){")
    i1 = src.index("static void bm_id_insert", i0)
    src = src[:i0] + """static int bm_id_lookup_h(BmState*s,uint32_t c,uint32_t hc){
    if(bm_hashcache(s)){
        int slot=(int)(hc&(uint32_t)(s->mtfsz-1));
        return (s->palvalid[slot]&&s->mtf[slot]==c)?slot:-1; }
    uint32_t h=hc&(uint32_t)s->idmapmask;
    for(;;){ uint64_t e=s->idmap_e[h];
        if(!(e>>32)) return -1;
        if((uint32_t)e==c){ int id=(int)(e>>32)-1;
            return (id<s->mtfn&&s->mtf[id]==c)?id:-1; }
        h=(h+1)&(uint32_t)s->idmapmask; } }
static int bm_id_lookup(BmState*s,uint32_t c){
    return bm_id_lookup_h(s,c,bm_hash32(c)); }
""" + src[i1:]
    # walk: prev_hash state
    rep("    int need_seg=(s->copyctx&9)||(s->extctx&12)||(s->cfg10&16)||(s->cfg11&8);",
        "    int need_seg=(s->copyctx&9)||(s->extctx&12)||(s->cfg10&16)||(s->cfg11&8);\n"
        "    uint32_t prev_hash=0; /* hash32(prev cur) */")
    rep("""            uint32_t sl0,sl1,sl2,sl3=0,sl4=0,sl5=0;
            int st3=0,st4=0,st5=0;
            BmSEnt *se0=bm_smap_ent(s,0,key0,&sl0);
            BmSEnt *se1=bm_smap_ent(s,1,s->cW,&sl1);
            BmSEnt *se2=bm_smap_ent(s,2,s->cN,&sl2);""",
"""            uint32_t sl0,sl1,sl2,sl3=0,sl4=0,sl5=0;
            int st3=0,st4=0,st5=0;
            uint32_t hashW=x?prev_hash:0; /* hash32(cW), cW=0 at x=0 */
            uint32_t hashN=y?bm_hash32(s->cN):0;
            BmSEnt *se0=bm_smap_ent(s,0,key0,&sl0);
            BmSEnt *se1=bm_smap_ent_h(s,1,hashW,&sl1);
            BmSEnt *se2=bm_smap_ent_h(s,2,hashN,&sl2);""")
    rep("            if(s->need_hbase&(1<<1)) s->hbase[1]=bm_hash32(s->cW);",
        "            if(s->need_hbase&(1<<1)) s->hbase[1]=hashW;")
    rep("            if(s->need_hbase&(1<<2)) s->hbase[2]=bm_hash32(s->cN);",
        "            if(s->need_hbase&(1<<2)) s->hbase[2]=hashN;")
    rep("""                    cid[2]=y?bm_id_lookup(s,s->cN):-1;
                    cid[3]=x?bm_id_lookup(s,s->cW):-1;""",
"""                    cid[2]=y?bm_id_lookup_h(s,s->cN,hashN):-1;
                    cid[3]=x?bm_id_lookup_h(s,s->cW,hashW):-1;""")
    rep("                s->grad729=(g1*9+g2)*9+g3;",
        "                if(!done||(s->cfg10&1)) s->grad729=(g1*9+g2)*9+g3;")
    # end of pixel: hash cur once, id-lookup skip on hits
    rep("""            if(s->mtfsz>0&&s->idcode){
                if(bm_hashcache(s)){""",
"""            prev_hash=bm_hash32(cur);
            if(s->mtfsz>0&&s->idcode){
                if(s->palmode==0&&done&&s->mtfn<s->mtfsz){
                    /* cur is a prior pixel value: already in
                       palette (every prior cur inserted while
                       not full), lookup would be a no-op */ }
                else if(bm_hashcache(s)){""")
    rep("                    int slot=(int)(bm_hash32(cur)&",
        "                    int slot=(int)(prev_hash&")
    rep("""                    if(bm_id_lookup(s,cur)<0){
                        int slot;""",
"""                    if(bm_id_lookup_h(s,cur,prev_hash)<0){
                        int slot;""")
    rep("                else if(bm_id_lookup(s,cur)<0&&s->mtfn<s->mtfsz){",
        "                else if(bm_id_lookup_h(s,cur,prev_hash)<0&&s->mtfn<s->mtfsz){")
    rep("""                else if(s->palmode==7){
                    int pos=bm_id_lookup(s,cur);""",
"""                else if(s->palmode==7){
                    int pos=bm_id_lookup_h(s,cur,prev_hash);""")

def save(name, s):
    tmp = os.path.join(BASE, name + ".tmp")
    open(tmp, "w").write(s)
    os.replace(tmp, os.path.join(BASE, name))
    print("patched", name, len(s))

save("bitmix.inc.c", src)

h = open(os.path.join(BASE, "holopress6.c")).read()
old = """    /* flatclose: HP_FLATCLOSE=1 = merge13 + hdr36 archive"""
assert h.count(old) == 1
h = h.replace(old, """    /* merge14: HP_MERGE14=1 = flatclose (hdr36 archive trials)
       + merge13 chain; fastdec round-2 exact trim is always on
       in the engine and byte-identical. Explicit lane env
       values win. */
    if(getenv("HP_MERGE14")&&atoi(getenv("HP_MERGE14"))){
        if(!getenv("HP_FLATCLOSE")) setenv("HP_FLATCLOSE","1",1);
    }
""" + old)
save("holopress6.c", h)
print("patch_merge14 stage_max", MAXSTAGE, "ok")
