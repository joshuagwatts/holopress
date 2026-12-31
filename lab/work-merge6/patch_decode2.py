#!/usr/bin/env python3
"""work-decode2 patch: merge5 base.c + *.inc.c.orig -> candidate.
Decode-speed (size-neutral, byte-identical encode at defaults) +
opt-in rANS lanes (HP_LANES=2/4/8) + opt-in learned G mixer
(HP_GMIX=1, weights from mixer_train.py). Every hunk asserted;
atomic writes. See RESULTS.md."""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))
files = {}
def load(name, src):
    files[name] = open(os.path.join(BASE, src)).read()
load("holopress6.c", "base.c")
for inc in ("cascade", "cath", "fitpred", "photo", "vs2"):
    load(inc + ".inc.c", inc + ".inc.c.orig")
def rep(fname, old, new, cnt=1):
    s = files[fname]
    assert s.count(old) == cnt, (fname, s.count(old), old[:120])
    files[fname] = s.replace(old, new)
def repall(fname, old, new):
    s = files[fname]
    assert old in s, (fname, old[:120])
    files[fname] = s.replace(old, new)

M = "holopress6.c"
# ---- 1. inline macro + plain adapt globals (binary coder is
# single-threaded; G band workers never touch enc/dec_bit) ----
rep(M, "static _Thread_local int g_adapt_shift=5; /* Mode D+ sets 4/5 during its encode/decode, restores 5 */\n"
       "static _Thread_local int g_prob_floor=16; /* alpha2 hdr20: host prob floor */\n"
       "static _Thread_local int g_adapt_num=1;   /* alpha2 hdr20: adapt = num>>shift */",
    "/* work-decode2: adapt params plain (not TLS) -- binary coder is\n"
    "   single-threaded by design; G band workers use rANS only. */\n"
    "static int g_adapt_shift=5; /* Mode D+ sets 4/5 during its encode/decode, restores 5 */\n"
    "static int g_prob_floor=16; /* alpha2 hdr20: host prob floor */\n"
    "static int g_adapt_num=1;   /* alpha2 hdr20: adapt = num>>shift */\n"
    "#define HP_INLINE static inline __attribute__((always_inline))")
# hot function inlining (decode + encode paths, semantics unchanged)
for sig in [
    "static void enc_bit(Enc*e, uint16_t *prob, int bit){",
    "static int dec_bit(Dec*d, uint16_t *prob){",
    "static uint8_t dec_byte(Dec*d){",
    "static int quant_grad(int g){",
    "static int context_of(int a,int b,int c,int d,int *sign){",
    "static int quant_grad_q(int g,int qmode){",
    "static int context_of_q(int a,int b,int c,int d,int*sign,int qmode){",
    "static int alpha_bucket(int a){",
    "static int med(int a,int b,int c){",
    "static int err_bucket(int e){",
    "static int err_bucket_g(int e){",
    "static int gctx_bk4(int e){",
    "static int gctx_prevval_bk(int ch,int v,int xf){",
    "static int gctx_combine(int ch,int grad,int bucket,int packed){",
    "static int gctx_propcombo(int packed){",
    "static void px_to_planes_x(uint32_t px,int16_t*planes[NCH],size_t i,int xf){",
    "static uint32_t planes_to_px_x(int16_t*planes[NCH],size_t i,int xf){",
    "static int predict_var_ch(int pred,int ch,int a,int b,int c,int d,int e,int f){",
    "static int predict_mode(int mode,int a,int b,int c,int d){",
    "static int cache_idx_of(uint32_t px){",
    "static int hyb_token(int v, uint32_t *extra, int *nbits){",
    "static int rans_dec_sym(RDec *d, Hist *hh){",
    "static uint32_t bitrd(BitRd *b,int nbits){",
    "static int hyb_decode(int t, BitRd *br){",
    "static int dec_residualD2(Dec*d,uint16_t*P){",
    "static void enc_residualD2(Enc*e,uint16_t*P,int m){",
    "static void img3_prob_adapt(uint16_t*prob,int bit){",
    "static void img3_residual_adapt(uint16_t*P,int m){",
    "static int g_dist_class(int dist,int w){",
]:
    assert sig.startswith("static "), sig
    rep(M, sig, "HP_INLINE " + sig[len("static "):])
# dec_bit/enc_bit renorm expect + local prob
rep(M, """HP_INLINE int dec_bit(Dec*d, uint16_t *prob){
    uint32_t bound = (d->range>>12) * (*prob);
    int bit;
    if(d->code >= d->range - bound){ bit=1; d->code -= d->range-bound; d->range=bound; }
    else { bit=0; d->range -= bound; }
    *prob += (int)((((bit<<12) - *prob)*g_adapt_num) >> g_adapt_shift);
    if(*prob<g_prob_floor) *prob=(uint16_t)g_prob_floor;
    if(*prob>4096-g_prob_floor) *prob=(uint16_t)(4096-g_prob_floor);
    while(d->range < 0x1000000u){ d->range<<=8; d->code=(d->code<<8)|dec_byte(d); }
    return bit;
}""",
    """HP_INLINE int dec_bit(Dec*d, uint16_t *prob){
    int p=*prob;
    uint32_t bound = (d->range>>12) * (uint32_t)p;
    int bit;
    if(d->code >= d->range - bound){ bit=1; d->code -= d->range-bound; d->range=bound; }
    else { bit=0; d->range -= bound; }
    p += (int)((((bit<<12) - p)*g_adapt_num) >> g_adapt_shift);
    if(p<g_prob_floor) p=g_prob_floor;
    if(p>4096-g_prob_floor) p=4096-g_prob_floor;
    *prob=(uint16_t)p;
    if(__builtin_expect(d->range < 0x1000000u,0))
        do{ d->range<<=8; d->code=(d->code<<8)|dec_byte(d); }
        while(d->range < 0x1000000u);
    return bit;
}""")
# ---- 2. quant LUTs for context_of / context_of_q ----
rep(M, """HP_INLINE int quant_grad(int g){
    int a = g<0?-g:g, q;
    if(a<=2)q=0; else if(a<=6)q=1; else if(a<=20)q=2; else if(a<=60)q=3; else q=4;
    return g<0?-q:q;
}""",
    """HP_INLINE int quant_grad(int g){
    /* LUT over clamped grad; identical thresholds */
    static int8_t lut[1021]; static int lut_init=0;
    if(__builtin_expect(!lut_init,0)){ lut_init=1;
        for(int i=-510;i<=510;i++){ int a=i<0?-i:i,q;
            q=a<=2?0:a<=6?1:a<=20?2:a<=60?3:4;
            lut[i+510]=(int8_t)(i<0?-q:q); } }
    if(g<-510)g=-510; if(g>510)g=510;
    return lut[g+510];
}""")
rep(M, """HP_INLINE int quant_grad_q(int g,int qmode){
    static const int th[8][4]={{2,6,20,60},{0,1,3,8},{1,3,8,24},{0,2,6,18},{0,1,2,3},{0,1,2,5},{0,1,4,10},{0,2,4,9}};
    int a=g<0?-g:g,q;
    const int*t=th[qmode&7];
    q=a<=t[0]?0:a<=t[1]?1:a<=t[2]?2:a<=t[3]?3:4;
    return g<0?-q:q;
}""",
    """HP_INLINE int quant_grad_q(int g,int qmode){
    static const int th[8][4]={{2,6,20,60},{0,1,3,8},{1,3,8,24},{0,2,6,18},{0,1,2,3},{0,1,2,5},{0,1,4,10},{0,2,4,9}};
    static int8_t lut[8][1021]; static int lut_init=0;
    if(__builtin_expect(!lut_init,0)){ lut_init=1;
        for(int m=0;m<8;m++)for(int i=-510;i<=510;i++){
            int a=i<0?-i:i; const int*t=th[m];
            int q=a<=t[0]?0:a<=t[1]?1:a<=t[2]?2:a<=t[3]?3:4;
            lut[m][i+510]=(int8_t)(i<0?-q:q); } }
    if(g<-510)g=-510; if(g>510)g=510;
    return lut[qmode&7][g+510];
}""")
# ---- 3. Hist slot: lazy build (u32 packed measured slower: cache) ----
rep(M, "typedef struct { int alpha; int *counts; uint16_t *freq; int *cum; uint16_t *slot; } Hist;",
    "typedef struct { int alpha; int *counts; uint16_t *freq; int *cum; uint16_t *slot; } Hist; /* slot: sym, lazy build */")
rep(M, """typedef struct { uint32_t x; const uint8_t *data; size_t len,pos; } RDec;
static void rans_dec_init(RDec *d,const uint8_t*data,size_t len){
    d->data=data; d->len=len; d->pos=4;
    d->x=((uint32_t)data[0]<<24)|((uint32_t)data[1]<<16)|((uint32_t)data[2]<<8)|data[3];
}
static long g_dsym_n=0;
HP_INLINE int rans_dec_sym(RDec *d, Hist *hh){
    uint32_t slot=d->x&4095;
    int lo;
    if(hh->slot) lo=hh->slot[slot];
    else { int hi=hh->alpha-1; lo=0;
        while(lo<hi){ int mid=(lo+hi+1)/2;
            if((uint32_t)hh->cum[mid]<=slot) lo=mid; else hi=mid-1; } }
    uint32_t f=hh->freq[lo], c=(uint32_t)hh->cum[lo];
    { static int _ts=-1; if(_ts<0)_ts=getenv("HP_TRACE_SYM")?1:0;
      if(_ts&&g_dsym_n<24)
        fprintf(stderr,"DSYM %ld alpha%d sym%d freq%u cum%u\\n",g_dsym_n,hh->alpha,lo,f,c); }
    g_dsym_n++;
    d->x=f*(d->x>>12)+slot-c;
    while(d->x<RANS_L){
        d->x=(d->x<<8)|(d->pos<d->len?d->data[d->pos++]:0);
    }
    return lo;
}""",
    """typedef struct { uint32_t x; const uint8_t *data; size_t len,pos; } RDec;
static void rans_dec_init(RDec *d,const uint8_t*data,size_t len){
    d->data=data; d->len=len; d->pos=4;
    d->x=((uint32_t)data[0]<<24)|((uint32_t)data[1]<<16)|((uint32_t)data[2]<<8)|data[3];
}
static long g_dsym_n=0;
/* build packed slot table for one hist on first use (decode2):
   ans_parse no longer builds 4096-entry tables for every hist. */
static void hist_slot_build(Hist *hh){
    hh->slot=malloc(sizeof(uint16_t)*4096);
    for(int j=0;j<hh->alpha;j++)
        for(int q=hh->cum[j];q<hh->cum[j+1]&&q<4096;q++) hh->slot[q]=(uint16_t)j;
}
HP_INLINE int rans_dec_sym(RDec *d, Hist *hh){
    uint32_t slot=d->x&4095;
    int lo; uint32_t c;
    if(__builtin_expect(hh->slot!=NULL,1)){
        lo=hh->slot[slot]; c=(uint32_t)hh->cum[lo];
    } else if(hh->alpha<=8192&&hh->cum[hh->alpha]==4096){
        hist_slot_build(hh);
        lo=hh->slot[slot]; c=(uint32_t)hh->cum[lo];
    } else { int hi=hh->alpha-1; lo=0;
        while(lo<hi){ int mid=(lo+hi+1)/2;
            if((uint32_t)hh->cum[mid]<=slot) lo=mid; else hi=mid-1; }
        c=(uint32_t)hh->cum[lo]; }
    uint32_t f=hh->freq[lo];
    { static int _ts=-1; if(__builtin_expect(_ts<0,0))_ts=getenv("HP_TRACE_SYM")?1:0;
      if(__builtin_expect(_ts!=0,0)&&g_dsym_n<24)
        fprintf(stderr,"DSYM %ld alpha%d sym%d freq%u cum%u\\n",g_dsym_n,hh->alpha,lo,f,c);
      if(__builtin_expect(_ts!=0,0)) g_dsym_n++; }
    d->x=f*(d->x>>12)+slot-c;
    if(__builtin_expect(d->x<RANS_L,0)){
        do{ d->x=(d->x<<8)|(d->pos<d->len?d->data[d->pos++]:0); }
        while(d->x<RANS_L);
    }
    return lo;
}""")
rep(M, """    if(hp_speed()) for(int i=0;i<ap->nhist;i++){
        ap->hists[i].slot=malloc(sizeof(uint16_t)*4096);
        for(int j=0;j<ap->hists[i].alpha;j++)
            for(int q=ap->hists[i].cum[j];q<ap->hists[i].cum[j+1];q++)
                ap->hists[i].slot[q]=(uint16_t)j;
    }""",
    """    /* decode2: slot tables built lazily in rans_dec_sym */""")
# ---- 4. bitrd window + hyb shifts ----
rep(M, """typedef struct { const uint8_t *data; size_t bitpos; } BitRd;
HP_INLINE uint32_t bitrd(BitRd *b,int nbits){
    uint32_t v=0;
    for(int i=0;i<nbits;i++){
        size_t p=b->bitpos++;
        if((b->data[p>>3]>>(p&7))&1) v|=1u<<i;
    }
    return v;
}
HP_INLINE int hyb_decode(int t, BitRd *br){
    int sp=g_hyb_split, direct=1<<sp;
    if(t<direct) return t;
    int e=sp+(t-direct)/direct, top=(t-direct)%direct;
    uint32_t extra = e>sp ? bitrd(br,e-sp) : 0;
    { static int _th=-1; if(_th<0)_th=getenv("HP_TRACE")?1:0;
      if(_th) fprintf(stderr,"  hyb t%d e%d extra%u nb%d\\n",t,e,extra,e-sp); }
    return (int)(((uint32_t)(direct+top)<<(e-sp))|extra);
}""",
    """typedef struct { const uint8_t *data; size_t bitpos; size_t len; } BitRd;
HP_INLINE uint32_t bitrd(BitRd *b,int nbits){
    size_t p=b->bitpos; b->bitpos=p+(size_t)nbits;
    size_t byte=p>>3; int sh=(int)(p&7);
    if(__builtin_expect(byte+4<=b->len,1)){
        uint32_t w; memcpy(&w,b->data+byte,4);
        return (w>>sh)&((1u<<nbits)-1);
    }
    uint32_t v=0;
    for(int i=0;i<nbits;i++){
        size_t q=p+(size_t)i;
        if(q>>3<b->len&&((b->data[q>>3]>>(q&7))&1)) v|=1u<<i;
    }
    return v;
}
HP_INLINE int hyb_decode(int t, BitRd *br){
    int sp=g_hyb_split, direct=1<<sp;
    if(t<direct) return t;
    int u=t-direct, e=sp+(u>>sp), top=u&(direct-1);
    uint32_t extra = e>sp ? bitrd(br,e-sp) : 0;
    { static int _th=-1; if(__builtin_expect(_th<0,0))_th=getenv("HP_TRACE")?1:0;
      if(__builtin_expect(_th!=0,0)) fprintf(stderr,"  hyb t%d e%d extra%u nb%d\\n",t,e,extra,e-sp); }
    return (int)(((uint32_t)(direct+top)<<(e-sp))|extra);
}""")
for f in (M, "fitpred.inc.c", "photo.inc.c", "vs2.inc.c"):
    repall(f, "BitRd br={ap.extra,0};", "BitRd br={ap.extra,0,ap.extra_len};")
# ---- 5. cascade/cath/vs2 inline hot helpers ----
C = "cascade.inc.c"
for sig in [
    "static int casc_gb(int16_t*pl,int w,int x,int y,size_t i){",
    "static int casc_keyval(const CascCfg*c,int layer,int ch,int cur[4],int gb){",
    "static int casc_cls(const CascCfg*c,int layer,int ch,int cur[4],int gb,",
    "static int casc_find(CascState*s,int layer,int cls,int val){",
    "static void casc_update_one(CascState*s,int layer,int cls,int val){",
    "static int casc_dec_bit(Dec*d,uint16_t*prob,const CascCfg*c){",
    "static void casc_enc_bit(Enc*e,uint16_t*prob,int bit,const CascCfg*c){",
    "static int casc_dec_exp_capped(Dec*d,uint16_t*P,int maxv,const CascCfg*c){",
    "static int tg_on(CascState*s,int ch,int x,int y){",
]:
    rep(C, sig, "HP_INLINE " + sig[len("static "):])
V = "vs2.inc.c"
for sig in [
    "static int vs2_gb_of(int16_t*ply,int w,size_t i){",
    "static int vs2_find(Vs2State*s,int layer,int cls,int val){",
    "static void vs2_update_one(Vs2State*s,int layer,int cls,int val){",
]:
    if sig in files[V]:
        rep(V, sig, "HP_INLINE " + sig[len("static "):])
    else:
        print("note: vs2 sig not found", sig)
# manual shift in casc_update_one (avoid memmove call for small idx)
rep(C, """    int idx=casc_find(s,layer,cls,val);
    if(idx>=0){
        memmove(&set[1],&set[0],sizeof(int16_t)*idx);
        set[0]=(int16_t)val;
    } else {
        int sz=s->sz[layer][cls];
        int mv=sz<s->setmax?sz:s->setmax-1;
        memmove(&set[1],&set[0],sizeof(int16_t)*mv);
        set[0]=(int16_t)val;
        if(sz<s->setmax) s->sz[layer][cls]=(uint8_t)(sz+1);
    }""",
    """    int idx=casc_find(s,layer,cls,val);
    if(idx>=0){
        for(int k=idx;k>0;k--) set[k]=set[k-1];
        set[0]=(int16_t)val;
    } else {
        int sz=s->sz[layer][cls];
        int mv=sz<s->setmax?sz:s->setmax-1;
        for(int k=mv;k>0;k--) set[k]=set[k-1];
        set[0]=(int16_t)val;
        if(sz<s->setmax) s->sz[layer][cls]=(uint8_t)(sz+1);
    }""")

# ---- 6. cascade D-host gb cache (gb identical for all 4 channels) ----
rep(C, """    g_adapt_shift=g_a2_on?g_a2.adapt_shift:host_adapt;
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);""",
    """    g_adapt_shift=g_a2_on?g_a2.adapt_shift:host_adapt;
    uint8_t *gbarr=malloc(s.n);
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);""")
rep(C, """            int gb=casc_gb(s.planes[0],w,x,y,i);
            g_tg_x=x; g_tg_y=y;
            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,host_adapt,""",
    """            int gb=ch==0?(gbarr[i]=(uint8_t)casc_gb(s.planes[0],w,x,y,i)):gbarr[i];
            g_tg_x=x; g_tg_y=y;
            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,host_adapt,""")
rep(C, """    free(probs); free(touched);
    casc_free(cs); d_state_free(&s);
    *out_len=ed.out_len;""",
    """    free(probs); free(touched); free(gbarr);
    casc_free(cs); d_state_free(&s);
    *out_len=ed.out_len;""")
rep(C, """    g_adapt_shift=g_a2_on?g_a2.adapt_shift:host_adapt;
    int rc=0;
    for(int ch=0;ch<NCH&&!rc;ch++){""",
    """    g_adapt_shift=g_a2_on?g_a2.adapt_shift:host_adapt;
    uint8_t *gbarr=malloc(s.n);
    int rc=0;
    for(int ch=0;ch<NCH&&!rc;ch++){""")
rep(C, """            int gb=casc_gb(s.planes[0],w,x,y,i);
            g_tg_x=x; g_tg_y=y;
            int val,res;""",
    """            int gb=ch==0?(gbarr[i]=(uint8_t)casc_gb(s.planes[0],w,x,y,i)):gbarr[i];
            g_tg_x=x; g_tg_y=y;
            int val,res;""")
rep(C, """    free(probs); free(touched);
    casc_free(cs); d_state_free(&s);
    return rc;""",
    """    free(probs); free(touched); free(gbarr);
    casc_free(cs); d_state_free(&s);
    return rc;""")
# ---- 7. photo/fitpred decode x/y tracking (no per-pixel div) ----
P = "photo.inc.c"
rep(P, """    for(size_t i=0;i<n;i++){
        int x=(int)(i%w),y=(int)(i/w);
        for(int ch=0;ch<4;ch++){
            if(const_mask&(1<<ch))continue;""",
    """    int x=0,y=0;
    for(size_t i=0;i<n;i++){
        for(int ch=0;ch<4;ch++){
            if(const_mask&(1<<ch))continue;""")
rep(P, """            medres[ch][i]=(int16_t)(planes[ch][i]-o.base);
        }
    }
    for(size_t i=0;i<n;i++)px[i]=ph_px(planes,i,c.xf);""",
    """            medres[ch][i]=(int16_t)(planes[ch][i]-o.base);
        }
        if(++x==w){x=0;y++;}
    }
    for(size_t i=0;i<n;i++)px[i]=ph_px(planes,i,c.xf);""")
F = "fitpred.inc.c"
rep(F, """    int rc=0;
    for(size_t i=0;i<n&&!rc;i++){
        int x=(int)(i%w),y=(int)(i/w);""",
    """    int rc=0;
    int x=0,y=0;
    for(size_t i=0;i<n&&!rc;i++){""")
rep(F, """            casc_update_one(cs,0,clsE,val);
            casc_update_one(cs,1,clsC,val);
        }
    }
    g_adapt_shift=5;""",
    """            casc_update_one(cs,0,clsE,val);
            casc_update_one(cs,1,clsC,val);
        }
        if(++x==w){x=0;y++;}
    }
    g_adapt_shift=5;""")
# ---- 8. main decode: lazy planes + big stdio buffers ----
rep(M, """        size_t cap=1<<20,len=0; uint8_t *data=malloc(cap);
        size_t r; while((r=fread(data+len,1,cap-len,stdin))>0){
            len+=r; if(len==cap){cap*=2;data=realloc(data,cap);} }
        int16_t *planes[NCH];
        for(int c=0;c<NCH;c++) planes[c]=calloc(n,2);""",
    """        size_t cap=1<<20,len=0; uint8_t *data=malloc(cap);
        size_t r; while((r=fread(data+len,1,cap-len,stdin))>0){
            len+=r; if(len==cap){cap*=2;data=realloc(data,cap);} }
        int16_t *planes[NCH]={NULL,NULL,NULL,NULL}; /* lazy: hdr9-20 modes own theirs */""")
rep(M, """        if(hdr[8]&8){ /* mode B */""",
    """        for(int c=0;c<NCH;c++) planes[c]=calloc(n,2);
        if(hdr[8]&8){ /* mode B */""")
rep(M, """int main(int argc,char**argv){
    if(argc<2){ fprintf(stderr,"usage: holopress6 e W H [--tier=archive|fast|edit] | d\\n"); return 1; }""",
    """int main(int argc,char**argv){
    setvbuf(stdin,NULL,_IOFBF,1<<20);
    setvbuf(stdout,NULL,_IOFBF,1<<20);
    if(argc<2){ fprintf(stderr,"usage: holopress6 e W H [--tier=archive|fast|edit] | d\\n"); return 1; }""")

# ---- 9. learned G mixer (HP_GMIX=1) + rANS lanes (HP_LANES) ----
# Mixer: integer linear score -> bucket 0..3 replacing maxerr bucket
# in gctx packed prop. Weights/thresholds from mixer_train.py
# (license-clean training only; see RESULTS.md). Signaled in ANS v2
# blob (pred byte high bit) + lens[2] high bit (old decoders reject
# cleanly in ans_parse length check). VS2 suppresses mixer (its
# packed prop has no prevval/alpha features); G/tree/copy/sym use it.
rep(M, """HP_INLINE void px_to_planes_x(uint32_t px,int16_t*planes[NCH],size_t i,int xf){""",
    """static int g_ans_mixer=0;      /* decode: blob mixer flag */
static int g_mixer_encode=1;   /* encode: 0 inside VS2 build */
static int hp_gmix(void){ static int v=-1;
    if(v<0)v=getenv("HP_GMIX")&&atoi(getenv("HP_GMIX"))?1:0; return v; }
static const int16_t gmix_w[14]={0,2,1,-2,-1,3,6,4,11,8,4,7,1,-1};
static const int16_t gmix_thr[3]={0,16,32};
HP_INLINE int gmix_lb(int mag){
    if(mag<=0)return 0;
    int b=32-__builtin_clz((unsigned)mag);
    return b>8?8:b;
}
HP_INLINE int gmix_bucket(int ch,int maxerr,int ew,int en,int prevres,
                          int g1,int g2,int g3,int pvb,int abk){
    int s=gmix_w[0]+gmix_w[1+ch]
        +gmix_w[5]*gmix_lb(maxerr)+gmix_w[6]*gmix_lb(ew)
        +gmix_w[7]*gmix_lb(en)+gmix_w[8]*gmix_lb(prevres)
        +gmix_w[9]*gmix_lb(g1)+gmix_w[10]*gmix_lb(g2)
        +gmix_w[11]*gmix_lb(g3)+gmix_w[12]*pvb+gmix_w[13]*abk;
    return s>=gmix_thr[2]?3:s>=gmix_thr[1]?2:s>=gmix_thr[0]?1:0;
}
HP_INLINE int gmix_abk(int av){
    return av==0?0:av==255?3:(av<128?1:2);
}
HP_INLINE void px_to_planes_x(uint32_t px,int16_t*planes[NCH],size_t i,int xf){""")
# g_prep prop: mixer bucket replaces maxerr bucket
rep(M, """                int prevres=ch?((g->m[i*4+ch-1]+1)>>1):0;
                int v=ch==0?(x?g->planes[0][i-1]:0):g->planes[ch-1][i];
                g->prop[i*4+ch]=(uint8_t)(gctx_bk4(mx)
                    |(gctx_bk4(prevres)<<2)
                    |(gctx_prevval_bk(ch,v,g_xform)<<4));""",
    """                int prevres=ch?((g->m[i*4+ch-1]+1)>>1):0;
                int v=ch==0?(x?g->planes[0][i-1]:0):g->planes[ch-1][i];
                int bk0;
                if(hp_gmix()&&g_mixer_encode){
                    int16_t *pl=g->planes[ch];
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0,
                        cc=(x&&y)?pl[i-w-1]:0, d=(y&&x+1<w)?pl[i-w+1]:b;
                    int av=ch==0?(x?g->planes[0][i-1]:0):g->planes[0][i];
                    bk0=gmix_bucket(ch,mx,ew,en,prevres,
                        abs(d-b),abs(b-cc),abs(cc-a),
                        gctx_prevval_bk(ch,v,g_xform),gmix_abk(av));
                } else bk0=gctx_bk4(mx);
                g->prop[i*4+ch]=(uint8_t)(bk0
                    |(gctx_bk4(prevres)<<2)
                    |(gctx_prevval_bk(ch,v,g_xform)<<4));""")
# gctx_packed_dec mixer-aware
rep(M, """static int gctx_packed_dec(int16_t **planes,int w,int x,int y,int ch,
                           const uint8_t *resmag,const int *cur_mag){
    int mx=0;
    if(resmag){
        const uint8_t *pr=resmag+(size_t)((y&1)^1)*w*4;
        const uint8_t *cr=resmag+(size_t)(y&1)*w*4;
        int en=y?pr[x*4+ch]:0;
        int ew=x?cr[(x-1)*4+ch]:en;
        int enw=(x&&y)?pr[(x-1)*4+ch]:en;
        int ene=(y&&x+1<w)?pr[(x+1)*4+ch]:en;
        mx=ew; if(en>mx)mx=en; if(enw>mx)mx=enw; if(ene>mx)mx=ene;
    }
    size_t i=(size_t)y*w+x;
    int prevres=ch?cur_mag[ch-1]:0;
    int v=ch==0?(x?planes[0][i-1]:0):planes[ch-1][i];
    return gctx_bk4(mx)|(gctx_bk4(prevres)<<2)
           |(gctx_prevval_bk(ch,v,g_xform)<<4);
}""",
    """static int gctx_packed_dec(int16_t **planes,int w,int x,int y,int ch,
                           const uint8_t *resmag,const int *cur_mag){
    int mx=0, ew=0, en=0;
    if(resmag){
        const uint8_t *pr=resmag+(size_t)((y&1)^1)*w*4;
        const uint8_t *cr=resmag+(size_t)(y&1)*w*4;
        en=y?pr[x*4+ch]:0;
        ew=x?cr[(x-1)*4+ch]:en;
        int enw=(x&&y)?pr[(x-1)*4+ch]:en;
        int ene=(y&&x+1<w)?pr[(x+1)*4+ch]:en;
        mx=ew; if(en>mx)mx=en; if(enw>mx)mx=enw; if(ene>mx)mx=ene;
    }
    size_t i=(size_t)y*w+x;
    int prevres=ch?cur_mag[ch-1]:0;
    int v=ch==0?(x?planes[0][i-1]:0):planes[ch-1][i];
    int bk0;
    if(g_ans_mixer){
        int16_t *pl=planes[ch];
        int a=x?pl[i-1]:0, b=y?pl[i-w]:0,
            cc=(x&&y)?pl[i-w-1]:0, d=(y&&x+1<w)?pl[i-w+1]:b;
        int av=ch==0?(x?planes[0][i-1]:0):planes[0][i];
        bk0=gmix_bucket(ch,mx,ew,en,prevres,
            abs(d-b),abs(b-cc),abs(cc-a),
            gctx_prevval_bk(ch,v,g_xform),gmix_abk(av));
    } else bk0=gctx_bk4(mx);
    return bk0|(gctx_bk4(prevres)<<2)
           |(gctx_prevval_bk(ch,v,g_xform)<<4);
}""")
# decode_g resmag also when mixer (maxerr features)
rep(M, "    uint8_t *resmag=g_gctx_has(0)?calloc((size_t)2*w*4,1):NULL;\n    int gctx_p_dec=g_gctx_p();",
    "    uint8_t *resmag=(g_gctx_has(0)||g_ans_mixer)?calloc((size_t)2*w*4,1):NULL;\n    int gctx_p_dec=g_gctx_p();")
# main: HP_GMIX defaults g_gctx=1
rep(M, """        if(getenv("HP_GCTX")){ g_gctx=atoi(getenv("HP_GCTX"));
            if(g_gctx<0||g_gctx>7){ fprintf(stderr,"ignoring invalid HP_GCTX\\n"); g_gctx=0; } }""",
    """        if(getenv("HP_GCTX")){ g_gctx=atoi(getenv("HP_GCTX"));
            if(g_gctx<0||g_gctx>7){ fprintf(stderr,"ignoring invalid HP_GCTX\\n"); g_gctx=0; } }
        if(hp_gmix()&&!getenv("HP_GCTX")) g_gctx=1;""")
# VS2 suppresses mixer
rep(V, """    int sv_gctx=g_gctx, sv_fold=g_gctx_fold, sv_cap=g_gctx_restarts_cap;""",
    """    int sv_gctx=g_gctx, sv_fold=g_gctx_fold, sv_cap=g_gctx_restarts_cap;
    int sv_mixenc=g_mixer_encode; g_mixer_encode=0;""")
rep(V, """    g_gctx=sv_gctx; g_gctx_fold=sv_fold; g_gctx_restarts_cap=sv_cap;
    *out_len=best_len;""",
    """    g_gctx=sv_gctx; g_gctx_fold=sv_fold; g_gctx_restarts_cap=sv_cap;
    g_mixer_encode=sv_mixenc;
    *out_len=best_len;""")
# ---- lanes: rans_encode partition, RDec lanes, v2 signaling ----
rep(M, """#define RANS_L (1u<<23)
static uint8_t *rans_encode(ASym *syms, size_t nsym, Hist *hists,
                            const uint8_t *assign, int Kc, int P, size_t *out_len){
    size_t cap=nsym+64, sp=0;
    uint8_t *stack=malloc(cap);
    uint32_t x=RANS_L;
    for(size_t ii=nsym;ii-- >0;){
        ASym *s=&syms[ii];
        Hist *hh=&hists[s->small>=0 ? Kc+s->small : (P>1?assign[s->ctx]*P+s->prop:assign[s->ctx])];
        uint32_t f=hh->freq[s->sym], c=(uint32_t)hh->cum[s->sym];
        uint32_t x_max=(uint32_t)((RANS_L>>12)<<8)*f;
        while(x>=x_max){
            if(sp>=cap){cap*=2;stack=realloc(stack,cap);}
            stack[sp++]=(uint8_t)(x&0xFF); x>>=8;
        }
        x=((x/f)<<12)+(x%f)+c;
    }
    uint8_t *out=malloc(sp+4);
    out[0]=(x>>24)&0xFF; out[1]=(x>>16)&0xFF; out[2]=(x>>8)&0xFF; out[3]=x&0xFF;
    for(size_t i=0;i<sp;i++) out[4+i]=stack[sp-1-i];
    free(stack);
    *out_len=sp+4;
    return out;
}""",
    """#define RANS_L (1u<<23)
static int g_ans_last_lanes=1;
static int hp_lanes(void){ static int v=-1;
    if(v<0){ v=1; const char*e=getenv("HP_LANES");
        if(e){ int n=atoi(e); if(n==2||n==4||n==8)v=n; } }
    return v; }
/* one lane: syms[start], syms[start+step], ... encoded reverse */
static uint8_t *rans_encode_lane(ASym *syms, size_t nsym, size_t start,
                            int step, Hist *hists,
                            const uint8_t *assign, int Kc, int P, size_t *out_len){
    size_t cap=nsym/step+64, sp=0;
    uint8_t *stack=malloc(cap);
    uint32_t x=RANS_L;
    /* last index in this lane */
    size_t last=start;
    if(nsym>start) last=start+((nsym-1-start)/step)*step;
    for(size_t ii=last;;ii-=step){
        ASym *s=&syms[ii];
        Hist *hh=&hists[s->small>=0 ? Kc+s->small : (P>1?assign[s->ctx]*P+s->prop:assign[s->ctx])];
        uint32_t f=hh->freq[s->sym], c=(uint32_t)hh->cum[s->sym];
        uint32_t x_max=(uint32_t)((RANS_L>>12)<<8)*f;
        while(x>=x_max){
            if(sp>=cap){cap*=2;stack=realloc(stack,cap);}
            stack[sp++]=(uint8_t)(x&0xFF); x>>=8;
        }
        x=((x/f)<<12)+(x%f)+c;
        if(ii==start) break;
    }
    uint8_t *out=malloc(sp+4);
    out[0]=(x>>24)&0xFF; out[1]=(x>>16)&0xFF; out[2]=(x>>8)&0xFF; out[3]=x&0xFF;
    for(size_t i=0;i<sp;i++) out[4+i]=stack[sp-1-i];
    free(stack);
    *out_len=sp+4;
    return out;
}
static uint8_t *rans_encode(ASym *syms, size_t nsym, Hist *hists,
                            const uint8_t *assign, int Kc, int P, size_t *out_len){
    int lanes=hp_lanes();
    /* gate: lane overhead ~8B/lane; skip tiny streams */
    if(nsym<16384||g_cache_bits>15) lanes=1;
    g_ans_last_lanes=lanes;
    if(lanes==1)
        return rans_encode_lane(syms,nsym,0,1,hists,assign,Kc,P,out_len);
    uint8_t *parts[8]; size_t plens[8], total=(size_t)(lanes-1)*4;
    for(int l=0;l<lanes;l++){
        parts[l]=rans_encode_lane(syms,nsym,(size_t)l,lanes,hists,assign,Kc,P,&plens[l]);
        total+=plens[l];
    }
    uint8_t *out=malloc(total); size_t op=0;
    for(int l=0;l<lanes-1;l++){
        uint32_t v=(uint32_t)plens[l]; memcpy(out+op,&v,4); op+=4; }
    for(int l=0;l<lanes;l++){ memcpy(out+op,parts[l],plens[l]); op+=plens[l]; free(parts[l]); }
    *out_len=total;
    return out;
}""")
# RDec lanes
rep(M, """typedef struct { uint32_t x; const uint8_t *data; size_t len,pos; } RDec;
static void rans_dec_init(RDec *d,const uint8_t*data,size_t len){
    d->data=data; d->len=len; d->pos=4;
    d->x=((uint32_t)data[0]<<24)|((uint32_t)data[1]<<16)|((uint32_t)data[2]<<8)|data[3];
}""",
    """typedef struct { uint32_t x[8]; const uint8_t *data[8];
                 size_t len[8],pos[8]; int lanes; unsigned ctr; } RDec;
static int rans_dec_init(RDec *d,const uint8_t*data,size_t len,int lanes){
    d->lanes=lanes; d->ctr=0;
    if(lanes<1||lanes>8||(lanes&(lanes-1))) return 0;
    size_t off=(size_t)(lanes-1)*4;
    if(len<off+4*(size_t)lanes) return 0;
    size_t acc=off;
    for(int l=0;l<lanes;l++){
        size_t ll;
        if(l<lanes-1){ uint32_t v; memcpy(&v,data+l*4,4); ll=v; }
        else ll=len-acc;
        if(ll<4||acc+ll>len) return 0;
        const uint8_t *p=data+acc;
        d->data[l]=p; d->len[l]=ll; d->pos[l]=4;
        d->x[l]=((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];
        acc+=ll;
    }
    return acc==len;
}""")
rep(M, """HP_INLINE int rans_dec_sym(RDec *d, Hist *hh){
    uint32_t slot=d->x&4095;""",
    """HP_INLINE int rans_dec_sym(RDec *d, Hist *hh){
    int lane=d->lanes>1?(int)(d->ctr++&(unsigned)(d->lanes-1)):0;
    uint32_t slot=d->x[lane]&4095;""")
rep(M, """    d->x=f*(d->x>>12)+slot-c;
    if(__builtin_expect(d->x<RANS_L,0)){
        do{ d->x=(d->x<<8)|(d->pos<d->len?d->data[d->pos++]:0); }
        while(d->x<RANS_L);
    }
    return lo;""",
    """    uint32_t x=f*(d->x[lane]>>12)+slot-c;
    if(__builtin_expect(x<RANS_L,0)){
        const uint8_t *data=d->data[lane]; size_t pos=d->pos[lane], len=d->len[lane];
        do{ x=(x<<8)|(pos<len?data[pos++]:0); } while(x<RANS_L);
        d->pos[lane]=pos;
    }
    d->x[lane]=x;
    return lo;""")
# ans_build blob v2 bits + lens high bit
rep(M, """    blob[bp++]=(uint8_t)(g_cache_bits|(nsmall==35&&g_gctx_fold?128:0)); blob[bp++]=(uint8_t)g_mtf_size;
    blob[bp++]=(uint8_t)g_pred; blob[bp++]=(uint8_t)g_xform;""",
    """    int ans_mixer=(nsmall==35&&hp_gmix()&&g_mixer_encode&&g_gctx)?1:0;
    int ans_lanes_pre=hp_lanes();
    int ans_v2=(ans_mixer||ans_lanes_pre>1)?1:0;
    blob[bp++]=(uint8_t)(ans_v2?((g_cache_bits&15)|16|((ans_lanes_pre==2?1:ans_lanes_pre==4?2:ans_lanes_pre==8?3:0)<<5)|(nsmall==35&&g_gctx_fold?128:0))
                               :(g_cache_bits|(nsmall==35&&g_gctx_fold?128:0)));
    blob[bp++]=(uint8_t)g_mtf_size;
    blob[bp++]=(uint8_t)(g_pred|(ans_mixer?128:0)); blob[bp++]=(uint8_t)g_xform;""")
# note: lanes gate may reduce lanes to 1 in rans_encode; blob then
# claims lanes>1 while stream is 1-lane -> fix after encode below.
rep(M, """    size_t ans_len; uint8_t *ans=rans_encode(syms,nsym,hists,assign,Kc,P,&ans_len);""",
    """    size_t ans_len; uint8_t *ans=rans_encode(syms,nsym,hists,assign,Kc,P,&ans_len);
    if(ans_v2&&g_ans_last_lanes!=ans_lanes_pre){
        /* lane gate fired: rewrite blob cb byte (offset 6) + re-zstd */
        int ll=g_ans_last_lanes;
        blob[6]=(uint8_t)((g_cache_bits&15)|16|((ll==2?1:ll==4?2:ll==8?3:0)<<5)|(nsmall==35&&g_gctx_fold?128:0));
        zlen=ZSTD_compress(zblob,zcap,blob,bp,hp_env_int("HP_BLOBLEVEL",19));
    }""")
rep(M, """    uint32_t lens[5]={(uint32_t)bp,(uint32_t)zlen,(uint32_t)ans_len,
                      (uint32_t)extra_len,(uint32_t)cache_len};""",
    """    uint32_t lens[5]={(uint32_t)bp,(uint32_t)zlen,
                      (uint32_t)ans_len|(ans_v2?0x80000000u:0),
                      (uint32_t)extra_len,(uint32_t)cache_len};""")
# encode-check site rans_dec_init
rep(M, """        RDec rd; rans_dec_init(&rd,ans,ans_len);""",
    """        RDec rd; rans_dec_init(&rd,ans,ans_len,g_ans_last_lanes);""")
# AnsPayload lanes/mixer + ans_parse v2
rep(M, """typedef struct {
    Hist *hists; int nhist, Kc, nctx; uint8_t *assign;""",
    """typedef struct {
    Hist *hists; int nhist, Kc, nctx, lanes, mixer; uint8_t *assign;""")
rep(M, """static int ans_parse(const uint8_t *data,size_t len,AnsPayload *ap){
    if(len<20) return 0;
    uint32_t lens[5]; memcpy(lens,data,20);
    if(20+(size_t)lens[1]+lens[2]+lens[3]+lens[4]>len) return 0;""",
    """static int ans_parse(const uint8_t *data,size_t len,AnsPayload *ap){
    if(len<20) return 0;
    uint32_t lens[5]; memcpy(lens,data,20);
    int v2=(lens[2]>>31)!=0;
    lens[2]&=0x7FFFFFFFu;
    ap->lanes=1; ap->mixer=0;
    if(20+(size_t)lens[1]+lens[2]+lens[3]+lens[4]>len) return 0;
    if(lens[0]<12) return 0;""")
rep(M, """    {int rs=b[bp++]; g_hyb_split=rs&7; g_gctx=(rs>>3)&7; g_tree=(rs>>7)&1; g_adapter=(rs>>6)&1;} {int raw=b[bp++]; g_ctx4=raw&1; g_copy_sep=(raw>>1)&1; g_nbucket=(raw&4)?8:4; g_tilepred=(raw>>3)&1; {int tc=(raw>>4)&3; g_tilesz=tc==1?16:tc==2?64:tc==3?8:32;} g_tilepred_ch=(raw>>6)&1; g_palette=(raw>>7)&1;} {int cb=b[bp++]; g_gctx_fold=(cb>>7)&1; g_cache_bits=cb&31;} g_mtf_size=b[bp++];
    g_pred=b[bp++]; g_xform=b[bp++];""",
    """    {int rs=b[bp++]; g_hyb_split=rs&7; g_gctx=(rs>>3)&7; g_tree=(rs>>7)&1; g_adapter=(rs>>6)&1;} {int raw=b[bp++]; g_ctx4=raw&1; g_copy_sep=(raw>>1)&1; g_nbucket=(raw&4)?8:4; g_tilepred=(raw>>3)&1; {int tc=(raw>>4)&3; g_tilesz=tc==1?16:tc==2?64:tc==3?8:32;} g_tilepred_ch=(raw>>6)&1; g_palette=(raw>>7)&1;} {int cb=b[bp++]; g_gctx_fold=(cb>>7)&1;
      if(v2){ if(!(cb&16)) return 0;
              ap->lanes=1<<((cb>>5)&3); g_cache_bits=cb&15; }
      else { if(cb&0x60) return 0; g_cache_bits=cb&31; } }
    g_mtf_size=b[bp++];
    {int pr=b[bp++]; ap->mixer=v2?(pr>>7)&1:0; g_pred=pr&127;
     if(!v2&&pr&128) return 0; }
    g_ans_mixer=ap->mixer;
    g_xform=b[bp++];""")
rep(M, """    if(ap->nhist<1||ap->nhist>512||ap->Kc<0||ap->Kc>ap->nhist||nctx<1
       ||g_cache_bits<1||g_cache_bits>12) return 0;""",
    """    if(ap->nhist<1||ap->nhist>512||ap->Kc<1||ap->Kc>ap->nhist||nctx<1
       ||g_cache_bits<1||g_cache_bits>12) return 0;""")
rep(M, """    ap->assign=malloc(nctx);
    memcpy(ap->assign,b+bp,nctx);""",
    """    ap->assign=malloc(nctx);
    memcpy(ap->assign,b+bp,nctx);
    for(int i=0;i<nctx;i++) if(ap->assign[i]>=ap->Kc) return 0;""")
# rans_dec_init call sites -> ap.lanes with check where cheap
for f in (M, "fitpred.inc.c", "photo.inc.c", "vs2.inc.c"):
    repall(f, "RDec rd; rans_dec_init(&rd,ap.ans,ap.ans_len);",
           "RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;")

rep(M, "hh->freq[syms[q].sym],hh->cum[syms[q].sym],rd.x);",
       "hh->freq[syms[q].sym],hh->cum[syms[q].sym],rd.x[0]);")

# ---- 10. flat2 decode x/y tracking + inline ctx ----
rep(M, "static int zz_dec(int m){ return (m&1)?-(m/2)-1:m/2; }",
       "HP_INLINE int zz_dec(int m){ return (m&1)?-(m>>1)-1:m>>1; }")
rep(M, """    int mtf[64]; int mtf_n=0; for(int k=0;k<64;k++)mtf[k]=-1;
    int prevtok=3;
    size_t i=0;
    while(i<n){
        int x=(int)(i%w), y=(int)(i/w);""",
    """    int mtf[64]; int mtf_n=0; for(int k=0;k<64;k++)mtf[k]=-1;
    int prevtok=3;
    size_t i=0; int x=0, y=0;
    while(i<n){""")
rep(M, """        prevtok=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:(tok==10||tok==11)?2:3;
        i+=adv;
    }""",
    """        prevtok=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:(tok==10||tok==11)?2:3;
        i+=adv; x+=(int)adv;
        while(x>=w){ x-=w; y++; }
    }""")

for name, s in files.items():
    tmp = os.path.join(BASE, name + ".tmp")
    with open(tmp, "w") as f: f.write(s)
    os.replace(tmp, os.path.join(BASE, name))
print("patch_decode2 applied:", ", ".join(files))
