/* HoloPress v5 — v4 modes + rANS entropy coding with symbol clustering (Modes E/F).
   Single raster pass, per-position token choice:
     MATCH  : back-reference to earlier exact RGBA pixel sequence
     CACHE  : pixel found in hash color cache (WebP-style)
     LITERAL: v2 per-channel YCoCg-R+A MED residuals, gradient contexts
   Stored fallback so noise never expands. Alpha exact; --visual zeroes
   RGB under alpha=0 (labeled, FAILs exact hash by design).
   Mode D+ (merged 2026-12-30 from work-cjxl): subtract-green tile-
   predictor arithmetic coding with alpha/N-err/mode/cross-err contexts
   and a fine gradient quantizer; two built-in configs (alpha, footage)
   are trial-encoded alongside original Mode D and every other mode,
   smallest wins (hdr[3]=1 + 16-byte cfg in payload when D+ wins;
   original D payloads stay byte-identical, hdr[3]=0). HP_DPLUS=0
   disables the D+ trials; HP_DXF/HP_DADAPT/HP_DCTX/HP_DSCORE/
   HP_DBONUS2/HP_DQ/HP_DCTX2 trial one extra env config.
   HP7 (2026-12-31): self-correcting weighted predictor (pred 18) inside
   Mode G, plus compact palette+zstd index modes. Ideas from JPEG XL
   modular WP / palette (public descriptions); not a libjxl copy.
   Files that use pred 18 or compact palette write hdr[2]='7'. Decoder
   still reads HP4/5/6. Compact palette: hdr[8]=16, payload u16 np,
   np*4 palette bytes, u8 method (0=zstd raw indices, 1=zstd MED
   residuals), then a zstd frame.
   Usage: holopress4 e W H [--nolz] [--nocache] [--visual] < raw.rgba > out.hp
          holopress3 d < in.hp > raw.rgba */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <time.h>
#include <unistd.h>
#include <sys/wait.h>
static double now_s(void){ struct timespec ts; clock_gettime(CLOCK_MONOTONIC,&ts); return ts.tv_sec+ts.tv_nsec*1e-9; }

/* libzstd (runtime present; prototypes declared, link -l:libzstd.so.1) */
size_t ZSTD_compress(void*,size_t,const void*,size_t,int);
size_t ZSTD_decompress(void*,size_t,const void*,size_t);
size_t ZSTD_compressBound(size_t);
unsigned long long ZSTD_getFrameContentSize(const void*,size_t);
unsigned ZSTD_isError(size_t);

/* ---------- adaptive binary range coder (from v2) ---------- */
typedef struct { uint64_t low; uint32_t range; uint8_t cache; int cache_len;
                 uint8_t *out; size_t out_len, out_cap; } Enc;
static void enc_byte(Enc*e, uint8_t b){
    if(e->out_len>=e->out_cap){ e->out_cap=e->out_cap?e->out_cap*2:65536;
        e->out=realloc(e->out,e->out_cap); }
    e->out[e->out_len++]=b;
}
static void enc_shift(Enc*e){
    if(e->low < 0xFF000000ull || (e->low>>32)){
        uint8_t carry = (e->low>>32)?1:0;
        enc_byte(e,(e->cache+carry)&0xFF);
        for(int i=0;i<e->cache_len-1;i++) enc_byte(e,(0xFF+carry)&0xFF);
        e->cache=(e->low>>24)&0xFF; e->cache_len=1;
    } else e->cache_len++;
    e->low=(e->low<<8)&0xFFFFFFFFull;
}
static int g_adapt_shift=5; /* Mode D+ sets 4/5 during its encode/decode, restores 5 */
static void enc_bit(Enc*e, uint16_t *prob, int bit){
    uint32_t bound = (e->range>>12) * (*prob);
    if(bit){ e->low += e->range - bound; e->range = bound; }
    else   { e->range -= bound; }
    *prob += (int)(((bit<<12) - *prob) >> g_adapt_shift);
    if(*prob<16) *prob=16; if(*prob>4080) *prob=4080;
    while(e->range < 0x1000000u){ e->range<<=8; enc_shift(e); }
}
typedef struct { uint32_t code, range; const uint8_t *data; size_t len, pos; int err; } Dec;
static uint8_t dec_byte(Dec*d){
    if(d->pos<d->len) return d->data[d->pos++];
    d->err=1; return 0;
}
static void dec_init(Dec*d, const uint8_t*data, size_t len){
    d->data=data; d->len=len; d->pos=0; d->code=0; d->range=0xFFFFFFFFu; d->err=0;
    for(int i=0;i<5;i++) d->code=(d->code<<8)|dec_byte(d);
}
static int dec_bit(Dec*d, uint16_t *prob){
    uint32_t bound = (d->range>>12) * (*prob);
    int bit;
    if(d->code >= d->range - bound){ bit=1; d->code -= d->range-bound; d->range=bound; }
    else { bit=0; d->range -= bound; }
    *prob += (int)(((bit<<12) - *prob) >> g_adapt_shift);
    if(*prob<16) *prob=16; if(*prob>4080) *prob=4080;
    while(d->range < 0x1000000u){ d->range<<=8; d->code=(d->code<<8)|dec_byte(d); }
    return bit;
}

/* ---------- probability models ---------- */
#define NCH 4
#define NCTX 729
#define NBIT 24
static uint16_t probs[NCH][NCTX][NBIT];      /* residual bits */
static uint16_t tok_prob[3][2];              /* [prev token][is_match / is_cache] */
static uint16_t len_prob[NBIT];              /* match length exp coding */
static uint16_t dist_prob[8];                /* distance class tree */
static uint16_t dist_extra[24];              /* distance slot/extra bits */
static uint16_t cache_prob[16];              /* cache index bits */
static void probs_init(void){
    for(int i=0;i<NCH;i++)for(int j=0;j<NCTX;j++)for(int k=0;k<NBIT;k++)
        probs[i][j][k]=2048;
    for(int i=0;i<3;i++)for(int j=0;j<2;j++) tok_prob[i][j]=2048;
    for(int i=0;i<NBIT;i++) len_prob[i]=2048;
    for(int i=0;i<8;i++) dist_prob[i]=2048;
    for(int i=0;i<24;i++) dist_extra[i]=2048;
    for(int i=0;i<16;i++) cache_prob[i]=2048;
}
static int quant_grad(int g){
    int a = g<0?-g:g, q;
    if(a<=2)q=0; else if(a<=6)q=1; else if(a<=20)q=2; else if(a<=60)q=3; else q=4;
    return g<0?-q:q;
}
static int context_of(int a,int b,int c,int d,int *sign){
    *sign=1;
    int q1=quant_grad(d-b), q2=quant_grad(b-c), q3=quant_grad(c-a);
    int first = q1?q1:(q2?q2:q3);
    if(first<0){ q1=-q1;q2=-q2;q3=-q3; *sign=-1; }
    return ((q1+4)*9+(q2+4))*9+(q3+4);
}
static int quant_grad_q(int g,int qmode){
    static const int th[8][4]={{2,6,20,60},{0,1,3,8},{1,3,8,24},{0,2,6,18},{0,1,2,3},{0,1,2,5},{0,1,4,10},{0,2,4,9}};
    int a=g<0?-g:g,q;
    const int*t=th[qmode&7];
    q=a<=t[0]?0:a<=t[1]?1:a<=t[2]?2:a<=t[3]?3:4;
    return g<0?-q:q;
}
static int context_of_q(int a,int b,int c,int d,int*sign,int qmode){
    if(!qmode) return context_of(a,b,c,d,sign);
    *sign=1;
    int q1=quant_grad_q(d-b,qmode),q2=quant_grad_q(b-c,qmode),
        q3=quant_grad_q(c-a,qmode);
    int first=q1?q1:(q2?q2:q3);
    if(first<0){q1=-q1;q2=-q2;q3=-q3;*sign=-1;}
    return ((q1+4)*9+(q2+4))*9+(q3+4);
}
static int alpha_bucket(int a){ return a==0?0:a==255?3:(a<128?1:2); }
static int med(int a,int b,int c){
    int mn=a<b?a:b, mx=a>b?a:b;
    if(c>=mx) return mn; if(c<=mn) return mx; return a+b-c;
}
static void enc_residual(Enc*e,int ch,int ctx,int m){
    uint16_t *P = probs[ch][ctx];
    if(m==0){ enc_bit(e,&P[0],0); return; }
    enc_bit(e,&P[0],1);
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) enc_bit(e,&P[1+(i<10?i:10)],1);
    enc_bit(e,&P[1+(exp<10?exp:10)],0);
    for(int i=exp-1;i>=0;i--)
        enc_bit(e,&P[12+(i<11?i:11)], (m>>i)&1);
}
static int dec_residual(Dec*d,int ch,int ctx){
    uint16_t *P = probs[ch][ctx];
    if(!dec_bit(d,&P[0])) return 0;
    int exp=0;
    while(dec_bit(d,&P[1+(exp<10?exp:10)])) exp++;
    int m=1<<exp;
    for(int i=exp-1;i>=0;i--)
        if(dec_bit(d,&P[12+(i<11?i:11)])) m|=1<<i;
    return m;
}
/* generic exp coding for lengths / distance slots */
static void enc_exp(Enc*e,uint16_t*P,int m){ /* m>=1 */
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) enc_bit(e,&P[i<10?i:10],1);
    enc_bit(e,&P[exp<10?exp:10],0);
    for(int i=exp-1;i>=0;i--) enc_bit(e,&P[12+(i<11?i:11)],(m>>i)&1);
}
static int dec_exp(Dec*d,uint16_t*P){
    int exp=0;
    while(dec_bit(d,&P[exp<10?exp:10])) exp++;
    int m=1<<exp;
    for(int i=exp-1;i>=0;i--) if(dec_bit(d,&P[12+(i<11?i:11)])) m|=1<<i;
    return m;
}

/* ---------- color cache ---------- */
#define CACHE_BITS 10
#define CACHE_SIZE 4096
static int g_cache_bits=10;
static int g_mtf_size=64;
static uint32_t color_cache[CACHE_SIZE];
static int cache_idx_of(uint32_t px){
    return (int)((px * 0x9E3779B1u) >> (32-g_cache_bits));
}

/* ---------- planes ---------- */
static int g_pred=0, g_xform=0;
static int g_copy_sep=0; /* copy residuals own context set */
static int g_allow_copy=-1; /* -1 unset: env HP_COPY */
static int g_bands=0, g_g_banded=0;
static int g_nbucket=4;
static int g_tilepred=0, g_tilepred_want=0, g_tilepred_ch=0, g_palette=0;
static int g_tree=0, g_tree_want=0, g_nleaf=0; static uint8_t *g_tilemap=NULL; static size_t g_tilemap_len=0;
static int g_tilesz=32;
#define TILEP g_tilesz
static int err_bucket_g(int e){ return g_nbucket==8 ? (e==0?0:e==1?1:e<=3?2:e<=7?3:e<=15?4:e<=31?5:e<=63?6:7) : (e==0?0:e<=2?1:e<=8?2:3); } /* G-mode variant selectors, stored in blob */
static void px_to_planes_x(uint32_t px,int16_t*planes[NCH],size_t i,int xf){
    int r=px&0xFF,g=(px>>8)&0xFF,b=(px>>16)&0xFF,a=(px>>24)&0xFF;
    if(xf==1){ planes[0][i]=a; planes[1][i]=g; planes[2][i]=r-g; planes[3][i]=b-g; }
    else if(xf==2){ planes[0][i]=a; planes[1][i]=r; planes[2][i]=g; planes[3][i]=b; }
    else { int co=r-b, t=b+(co>>1), cg=g-t, y=t+(cg>>1);
           planes[0][i]=a; planes[1][i]=y; planes[2][i]=co; planes[3][i]=cg; }
}
static uint32_t planes_to_px_x(int16_t*planes[NCH],size_t i,int xf){
    int r,g,b;
    if(xf==1){ g=planes[1][i]; r=planes[2][i]+g; b=planes[3][i]+g; }
    else if(xf==2){ r=planes[1][i]; g=planes[2][i]; b=planes[3][i]; }
    else { int y=planes[1][i],co=planes[2][i],cg=planes[3][i];
           int t=y-(cg>>1); g=cg+t; b=t-(co>>1); r=b+co; }
    return (uint32_t)(r&0xFF)|((uint32_t)(g&0xFF)<<8)|
           ((uint32_t)(b&0xFF)<<16)|((uint32_t)(planes[0][i]&0xFF)<<24);
}
static void px_to_planes(uint32_t px,int16_t*planes[NCH],size_t i){
    px_to_planes_x(px,planes,i,0);
}
static uint32_t planes_to_px(int16_t*planes[NCH],size_t i){
    return planes_to_px_x(planes,i,0);
}
/* predictor variants: a=W b=N c=NW d=NE e=NN f=WW */
static int g_adapter_w[4][7]; static int g_adapter=0, g_adapter_want=0, g_adapter_used=0;
static int g_fast=-1;
static int g_g_cheap=0; /* large-image path: short G search, not the full sweep */
/* Weighted self-correcting predictor. Integer form of the public JPEG XL
   modular WP description: 4 sub-predictors, 3 extra precision bits,
   default weights w1=16,w2=10,w3=w4=w5=7,w6=w7=0. One state per channel. */
typedef struct {
    int w;
    int *se_cur, *se_prev;
    int *ae_cur[4], *ae_prev[4];
    int last_pred, sub[4];
} WPCtx;
static WPCtx g_wp[4];
static int g_wp_on=0, g_file_v7=0, g_wp_row=-1;
static void wp_free_all(void){
    for(int ch=0;ch<4;ch++){
        free(g_wp[ch].se_cur); free(g_wp[ch].se_prev);
        for(int k=0;k<4;k++){ free(g_wp[ch].ae_cur[k]); free(g_wp[ch].ae_prev[k]); }
        memset(&g_wp[ch],0,sizeof(g_wp[ch]));
    }
    g_wp_on=0;
}
static void wp_begin(int w){
    wp_free_all();
    for(int ch=0;ch<4;ch++){
        g_wp[ch].w=w;
        g_wp[ch].se_cur=calloc((size_t)w+2,sizeof(int));
        g_wp[ch].se_prev=calloc((size_t)w+2,sizeof(int));
        for(int k=0;k<4;k++){
            g_wp[ch].ae_cur[k]=calloc((size_t)w+2,sizeof(int));
            g_wp[ch].ae_prev[k]=calloc((size_t)w+2,sizeof(int));
        }
    }
    g_wp_on=1; g_wp_row=-1;
}
static void wp_end_row(void);
static void wp_ensure_row(int y){
    if(!g_wp_on) return;
    if(g_wp_row<0){ g_wp_row=y; return; }
    if(y!=g_wp_row){ wp_end_row(); g_wp_row=y; }
}
static int wp_weight(int errsum){
    if(errsum<1) errsum=1;
    int w=(64*64)/errsum;
    return w<1?1:w;
}
static int wp_predict_store(int ch,int x,int y,int W,int N,int NW,int NE,int NN){
    wp_ensure_row(y);
    WPCtx *s=&g_wp[ch];
    int eW=x?s->se_cur[x-1]:0;
    int eN=s->se_prev[x];
    int eNE=s->se_prev[x+1];
    int eNW=x?s->se_prev[x-1]:0;
    int s0=(W<<3)+(NE<<3)-(N<<3);
    int s1=(N<<3)-((16*(eW+eN+eNE))>>5);
    int s2=(W<<3)-((10*(eW+eN+eNW))>>5);
    int u=7*eNW+7*eN+7*eNE;
    int s3=(N<<3)-(u>>5);
    s->sub[0]=s0; s->sub[1]=s1; s->sub[2]=s2; s->sub[3]=s3;
    int wt[4];
    for(int k=0;k<4;k++){
        int e=(x?s->ae_cur[k][x-1]:8)+s->ae_prev[k][x]+s->ae_prev[k][x+1]
             +(x?s->ae_prev[k][x-1]:0)+(x>1?s->ae_cur[k][x-2]:0);
        wt[k]=wp_weight(e);
    }
    int sw=wt[0]+wt[1]+wt[2]+wt[3];
    int p=(int)(((int64_t)wt[0]*s0+(int64_t)wt[1]*s1+(int64_t)wt[2]*s2+(int64_t)wt[3]*s3+(sw>>1))/sw);
    s->last_pred=p;
    (void)y;(void)NW;(void)NN;
    return (p+3)>>3;
}
static void wp_commit_ch(int ch,int x,int actual){
    WPCtx *s=&g_wp[ch];
    int truth=actual<<3;
    for(int k=0;k<4;k++) s->ae_cur[k][x]=abs(s->sub[k]-truth);
    s->se_cur[x]=s->last_pred-truth;
}
static void wp_end_row(void){
    for(int ch=0;ch<4;ch++){
        int w=g_wp[ch].w;
        memcpy(g_wp[ch].se_prev,g_wp[ch].se_cur,(size_t)(w+2)*sizeof(int));
        for(int k=0;k<4;k++)
            memcpy(g_wp[ch].ae_prev[k],g_wp[ch].ae_cur[k],(size_t)(w+2)*sizeof(int));
    }
}
static int predict_var_ch(int pred,int ch,int a,int b,int c,int d,int e,int f);
static int pred_at_xy(int pred,int ch,int x,int y,int16_t *pl,int w,
                      int a,int b,int c,int d,int e,int f){
    if(pred==18) return wp_predict_store(ch,x,y,a,b,c,d,e);
    return predict_var_ch(pred,ch,a,b,c,d,e,f);
    (void)pl;(void)w;
}
static void wp_commit_pixel(int x,int y,int16_t *planes[4]){
    if(!g_wp_on) return;
    size_t i=(size_t)y*g_wp[0].w+x;
    for(int ch=0;ch<4;ch++) wp_commit_ch(ch,x,planes[ch][i]);
}
static void wp_prepare_pixel(int x,int y,int16_t *planes[4],int w){
    if(!g_wp_on) return;
    size_t i=(size_t)y*w+x;
    for(int ch=0;ch<4;ch++){
        int16_t *pl=planes[ch];
        int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
            d=(y&&x+1<w)?pl[i-w+1]:b;
        int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
        wp_predict_store(ch,x,y,a,b,c,d,e2);
    }
}
static int predict_var_ch(int pred,int ch,int a,int b,int c,int d,int e,int f){
    if(pred==17){
        const int *w=g_adapter_w[ch];
        return (w[0]*a+w[1]*b+w[2]*c+w[3]*d+w[4]*e+w[5]*f+w[6])>>6;
    }
    switch(pred){
        case 1: { /* GAP */
            int dh=abs(a-c)+abs(b-d)+abs(b-e);
            int dv=abs(a-f)+abs(c-b)+abs(d-b);
            if(dv-dh>80) return a;
            if(dh-dv>80) return b;
            return (a+b)/2+(d-c)/4;
        }
        case 2: { /* Paeth */
            int p=a+b-c, pa=abs(p-a), pb=abs(p-b), pc=abs(p-c);
            return (pa<=pb&&pa<=pc)?a:(pb<=pc?b:c);
        }
        case 3: return (a+b)>>1;
        case 4: return (a+b+d)/3;
        case 5: return (2*a+2*b+d-c)>>2;
        case 6: return a;
        case 7: return b;
        case 8: return (3*a+b)>>2;
        case 9: return (a+3*b)>>2;
        case 10: return (2*a+b+d)>>2;
        case 11: return (a+2*b+d)>>2;
        case 12: { int mn=a<d?a:d, mx=a>d?a:d;
                   if(b>=mx) return mn; if(b<=mn) return mx; return a+d-b; }
        case 13: return (5*a+5*b+2*d-2*c)/10;
        case 14: return 2*a-f;
        case 15: return 2*b-e;
        case 16: return a+b-c;
        case 18: return a; /* WP is stateful; callers must use pred_at_xy */
        default: { int mn=a<b?a:b, mx=a>b?a:b;
                   if(c>=mx) return mn; if(c<=mn) return mx; return a+b-c; }
    }
}

/* distance classes: 0:1 1:w-1 2:w 3:w+1 4:other(slot+extra) */
static int dist_class(int dist,int w){
    if(dist==1) return 0;
    if(dist==w-1) return 1;
    if(dist==w) return 2;
    if(dist==w+1) return 3;
    return 4;
}
static void enc_dist(Enc*e,int dist,int w){
    int cls=dist_class(dist,w);
    /* bit tree: other? / near-class bits */
    enc_bit(e,&dist_prob[0],cls==4);
    if(cls==4){
        enc_exp(e,dist_extra,dist); /* full distance, exp coded */
    } else {
        enc_bit(e,&dist_prob[1],cls>=2);
        enc_bit(e,&dist_prob[2+(cls>=2)],cls&1);
    }
}
static int dec_dist(Dec*d,int w){
    if(dec_bit(d,&dist_prob[0])) return dec_exp(d,dist_extra);
    int hi=dec_bit(d,&dist_prob[1]);
    int lo=dec_bit(d,&dist_prob[2+hi]);
    int cls=hi*2+lo;
    return cls==0?1:cls==1?w-1:cls==2?w:w+1;
}


/* ---------- Mode D: per-tile spatial predictors + finer contexts ---------- */
#define TILE 16
static int predict_mode(int mode,int a,int b,int c,int d){
    switch(mode){
        case 0: return med(a,b,c);
        case 1: return a;
        case 2: return b;
        case 3: return (a+b)>>1;
        case 4: return a+b-c;
        case 5: { int p=a+b-c, pa=abs(p-a), pb=abs(p-b), pc=abs(p-c);
                  return (pa<=pb&&pa<=pc)?a:(pb<=pc?b:c); }
        case 6: return d;
        default: return (a+2*b)/3;
    }
}
static int err_bucket(int e){ return e==0?0:e<=2?1:e<=8?2:3; }
/* ---------- v5: rANS entropy coding + symbol clustering ----------
   Residual contexts (4ch x 729 gradient contexts) are clustered into K
   shared histograms (agglomerative assignment by cross-entropy, JXL-style);
   symbols are hybrid-integer tokens (token + raw extra bits). Small
   alphabets (token type, match length, distance) get their own histograms.
   Cache indices stay on a small adaptive-binary substream (histogram
   overhead would swamp them). Mode E = ANS over the v4 token stream,
   Mode F = ANS plane-order. Both mode-selected against A/B/C/D. */
#define NCTX_ALL (NCH*NCTX)
#define NCTX_MAX (NCH*NCTX*4)
#define HYB_ALPHA 112
static int g_hyb_split=2;
static int g_ctx4=1;
static int hyb_alpha_for(int max_e){ return (1<<g_hyb_split)*(max_e-g_hyb_split+2); }
typedef struct { uint16_t sym; int ctx; int small; } ASym; /* small=-1: residual ctx */
typedef struct { uint32_t val; uint8_t nbits; } Extra;
typedef struct { int alpha; int *counts; uint16_t *freq; int *cum; } Hist;

static int hyb_token(int v, uint32_t *extra, int *nbits){
    int sp=g_hyb_split, direct=1<<sp;
    if(v<direct){ *extra=0; *nbits=0; return v; }
    int e=31-__builtin_clz((unsigned)v);
    *nbits=e-sp;
    *extra = e>sp ? (uint32_t)(v & ((1<<(e-sp))-1)) : 0;
    return direct+(e-sp)*direct+((v>>(e-sp))&(direct-1));
}
static void hist_build_freq(Hist *hh){
    hh->freq=malloc(sizeof(uint16_t)*(hh->alpha>0?hh->alpha:1));
    hh->cum=malloc(sizeof(int)*((hh->alpha>0?hh->alpha:1)+1));
    long total=0; for(int i=0;i<hh->alpha;i++) total+=hh->counts[i];
    if(total==0){ if(hh->alpha<1)hh->alpha=1; hh->freq[0]=4096;
        for(int i=1;i<hh->alpha;i++)hh->freq[i]=0; }
    else{
        long sum=0;
        for(int i=0;i<hh->alpha;i++){
            if(hh->counts[i]==0){ hh->freq[i]=0; continue; }
            long f=( (long)hh->counts[i]*4096 + total/2)/total;
            if(f<1)f=1; if(f>4096)f=4096;
            hh->freq[i]=(uint16_t)f; sum+=f;
        }
        while(sum>4096){ int bi=-1; for(int i=0;i<hh->alpha;i++)
            if(hh->freq[i]>1&&(bi<0||hh->freq[i]>hh->freq[bi]))bi=i;
            hh->freq[bi]--; sum--; }
        while(sum<4096){ int bi=0; for(int i=0;i<hh->alpha;i++)
            if(hh->counts[i]>hh->counts[bi])bi=i;
            hh->freq[bi]++; sum++; }
    }
    hh->cum[0]=0;
    for(int i=0;i<hh->alpha;i++) hh->cum[i+1]=hh->cum[i]+hh->freq[i];
}

/* cluster residual contexts into K histograms; returns compacted Kc,
   fills assign[NCTX_ALL] and cluster hists (counts allocated) */
static double *g_ctx_mean;
static int cmp_ctx_mean(const void *a,const void *b){
    double d=g_ctx_mean[*(const int*)a]-g_ctx_mean[*(const int*)b];
    return d<0?-1:d>0?1:0;
}
static int cluster_contexts(int *cnt, int K, uint8_t *assign, Hist *clusters, int nctx, int alpha){
    /* sparse per-context token lists */
    int *ids=malloc(sizeof(int)*nctx), nids=0;
    int *ctot=calloc(nctx,sizeof(int));
    int **stok=malloc(sizeof(int*)*nctx), **scnt=malloc(sizeof(int*)*nctx);
    int *snz=calloc(nctx,sizeof(int));
    g_ctx_mean=calloc(nctx,sizeof(double));
    for(int c=0;c<nctx;c++){
        long t=0,sum=0; int nz=0;
        for(int tkn=0;tkn<alpha;tkn++){ int v=cnt[c*alpha+tkn]; if(v){t+=v;sum+=(long)v*tkn;nz++;} }
        ctot[c]=(int)t;
        if(t>0){
            ids[nids++]=c; g_ctx_mean[c]=(double)sum/t; snz[c]=nz;
            stok[c]=malloc(sizeof(int)*nz); scnt[c]=malloc(sizeof(int)*nz);
            int j=0;
            for(int tkn=0;tkn<alpha;tkn++){ int v=cnt[c*alpha+tkn];
                if(v){ stok[c][j]=tkn; scnt[c][j]=v; j++; } }
        } else { stok[c]=NULL; scnt[c]=NULL; }
    }
    if(K>nids) K=nids>0?nids:1;
    qsort(ids,nids,sizeof(int),cmp_ctx_mean);
    for(int c=0;c<nctx;c++) assign[c]=0;
    for(int i=0;i<nids;i++) assign[ids[i]]=(uint8_t)((long)i*K/nids);
    int *clcnt=calloc((size_t)K*alpha,sizeof(int));
    int *cltot=calloc(K,sizeof(int));
    float *nll=malloc(sizeof(float)*K*alpha);
    for(int iter=0;iter<10;iter++){
        memset(clcnt,0,(size_t)K*alpha*sizeof(int));
        memset(cltot,0,K*sizeof(int));
        for(int i=0;i<nids;i++){ int c=ids[i],k=assign[c];
            cltot[k]+=ctot[c];
            for(int j=0;j<snz[c];j++) clcnt[k*alpha+stok[c][j]]+=scnt[c][j]; }
        for(int k=0;k<K;k++) for(int tkn=0;tkn<alpha;tkn++)
            nll[k*alpha+tkn]= cltot[k]?
                (float)-log2((clcnt[k*alpha+tkn]+0.25)/(cltot[k]+0.25*alpha)) : 1e9f;
        int changed=0;
        for(int i=0;i<nids;i++){ int c=ids[i],bk=assign[c]; double bc=1e300;
            for(int k=0;k<K;k++){ if(!cltot[k])continue; double cost=0;
                for(int j=0;j<snz[c];j++) cost+=scnt[c][j]*nll[k*alpha+stok[c][j]];
                if(cost<bc){bc=cost;bk=k;} }
            if(bk!=assign[c]){assign[c]=(uint8_t)bk;changed=1;} }
        if(!changed) break;
    }
    memset(clcnt,0,(size_t)K*alpha*sizeof(int));
    memset(cltot,0,K*sizeof(int));
    for(int i=0;i<nids;i++){ int c=ids[i],k=assign[c];
        cltot[k]+=ctot[c];
        for(int j=0;j<snz[c];j++) clcnt[k*alpha+stok[c][j]]+=scnt[c][j]; }
    int remap[256], Kc=0, modal=0, modal_n=-1;
    for(int k=0;k<K;k++){ remap[k]= cltot[k]? Kc++ : -1;
        if(cltot[k]>modal_n){modal_n=cltot[k];modal=k;} }
    if(Kc==0){ Kc=1; remap[0]=0; modal=0; }
    for(int c=0;c<nctx;c++)
        assign[c]= ctot[c]? (uint8_t)remap[assign[c]] : (uint8_t)remap[modal];
    for(int k=0;k<K;k++) if(remap[k]>=0){
        Hist *hh=&clusters[remap[k]];
        hh->alpha=alpha;
        hh->counts=malloc(sizeof(int)*alpha);
        memcpy(hh->counts,&clcnt[k*alpha],sizeof(int)*alpha);
        hh->freq=NULL; hh->cum=NULL;
    }
    for(int c=0;c<nctx;c++){ free(stok[c]); free(scnt[c]); }
    free(stok); free(scnt); free(snz);
    free(ids); free(ctot); free(g_ctx_mean); free(clcnt); free(cltot); free(nll);
    return Kc;
}

#define RANS_L (1u<<23)
static uint8_t *rans_encode(ASym *syms, size_t nsym, Hist *hists,
                            const uint8_t *assign, int Kc, size_t *out_len){
    size_t cap=nsym+64, sp=0;
    uint8_t *stack=malloc(cap);
    uint32_t x=RANS_L;
    for(size_t ii=nsym;ii-- >0;){
        ASym *s=&syms[ii];
        Hist *hh=&hists[s->small>=0 ? Kc+s->small : assign[s->ctx]];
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
}
typedef struct { uint32_t x; const uint8_t *data; size_t len,pos; int err; } RDec;
static void rans_dec_init(RDec *d,const uint8_t*data,size_t len){
    d->data=data; d->len=len; d->pos=4; d->err=0;
    if(len<4){ d->err=1; d->x=0; return; }
    d->x=((uint32_t)data[0]<<24)|((uint32_t)data[1]<<16)|((uint32_t)data[2]<<8)|data[3];
}
static long g_dsym_n=0;
static int rans_dec_sym(RDec *d, Hist *hh){
    uint32_t slot=d->x&4095;
    int lo=0, hi=hh->alpha-1;
    while(lo<hi){ int mid=(lo+hi+1)/2;
        if((uint32_t)hh->cum[mid]<=slot) lo=mid; else hi=mid-1; }
    uint32_t f=hh->freq[lo], c=(uint32_t)hh->cum[lo];
    if(getenv("HP_TRACE_SYM")&&g_dsym_n<24)
        fprintf(stderr,"DSYM %ld alpha%d sym%d freq%u cum%u\n",g_dsym_n,hh->alpha,lo,f,c);
    g_dsym_n++;
    d->x=f*(d->x>>12)+slot-c;
    while(d->x<RANS_L){
        uint8_t nb=0;
        if(d->pos<d->len) nb=d->data[d->pos++];
        else d->err=1;
        d->x=(d->x<<8)|nb;
    }
    return lo;
}
typedef struct { const uint8_t *data; size_t bitpos, nbytes; int err; } BitRd;
static uint32_t bitrd(BitRd *b,int nbits){
    uint32_t v=0;
    for(int i=0;i<nbits;i++){
        size_t p=b->bitpos++;
        if((p>>3)>=b->nbytes){ b->err=1; continue; }
        if((b->data[p>>3]>>(p&7))&1) v|=1u<<i;
    }
    return v;
}
static int hyb_decode(int t, BitRd *br){
    int sp=g_hyb_split, direct=1<<sp;
    if(t<direct) return t;
    int e=sp+(t-direct)/direct, top=(t-direct)%direct;
    uint32_t extra = e>sp ? bitrd(br,e-sp) : 0;
    if(getenv("HP_TRACE")) fprintf(stderr,"  hyb t%d e%d extra%u nb%d\n",t,e,extra,e-sp);
    return (int)(((uint32_t)(direct+top)<<(e-sp))|extra);
}


static void ans_stats(ASym *syms,size_t nsym,Hist *hists,const uint8_t *assign,int Kc,Extra *extras,size_t nextra){
    double bits[8]={0}; long cnt[8]={0};
    for(size_t i=0;i<nsym;i++){
        ASym *s=&syms[i];
        Hist *hh=&hists[s->small>=0?Kc+s->small:assign[s->ctx]];
        int comp = s->small<0?7:(s->small<3?0:s->small-2);
        bits[comp]+=-log2(hh->freq[s->sym]/4096.0); cnt[comp]++;
    }
    long xb=0; for(size_t i=0;i<nextra;i++) xb+=extras[i].nbits;
    const char *names[8]={"toktype","len","distcls","distval","cacheidx","?","?","residual"};
    fprintf(stderr,"STATS nsym=%zu extra_bits=%ld (%.0fB)\n",nsym,xb,xb/8.0);
    for(int i=0;i<8;i++) if(cnt[i]) fprintf(stderr,"  %-9s cnt=%7ld bits=%9.0f (%.0fB) avg=%.2f\n",names[i],cnt[i],bits[i],bits[i]/8,cnt[i]?bits[i]/cnt[i]:0);
}
/* assemble ANS payload for a given K; small hists counts pre-filled */
typedef struct { int Kc; uint8_t *assign; float *res_cost; int alpha_res;
                 float **small_cost; int *small_alpha; int nsmall; } AnsCosts;
static uint8_t *ans_build_c(ASym *syms,size_t nsym,int *res_cnt,int nctx,int alpha_res,
                          Hist *small,int nsmall,Extra *extras,size_t nextra,
                          const uint8_t *cache_stream,size_t cache_len,
                          int K,size_t *out_len,AnsCosts *costs_out){
    uint8_t *assign=malloc(nctx);
    Hist *clusters=calloc(256,sizeof(Hist));
    int Kc=cluster_contexts(res_cnt,K,assign,clusters,nctx,alpha_res);
    int nhist=Kc+nsmall;
    Hist *hists=calloc(nhist,sizeof(Hist));
    for(int i=0;i<Kc;i++) hists[i]=clusters[i];
    for(int i=0;i<nsmall;i++){ hists[Kc+i]=small[i];
        /* trim alpha to max used symbol */
        int a=small[i].alpha;
        while(a>1 && small[i].counts[a-1]==0) a--;
        hists[Kc+i].alpha=a;
    }
    for(int i=0;i<nhist;i++) hist_build_freq(&hists[i]);
    if(getenv("HP_TRACE_HIST")&&nsmall>=27)
        fprintf(stderr,"EHIST Kc=%d lennear alpha%d f47=%d f31=%d f3=%d cum47=%d cnt47=%d cnt31=%d\n",
            Kc,hists[Kc+20].alpha,hists[Kc+20].freq[47],hists[Kc+20].freq[31],
            hists[Kc+20].freq[3],hists[Kc+20].cum[47],small[20].counts[47],small[20].counts[31]);
    if(costs_out){
        costs_out->Kc=Kc; costs_out->alpha_res=alpha_res; costs_out->nsmall=nsmall;
        costs_out->assign=malloc(nctx); memcpy(costs_out->assign,assign,nctx);
        costs_out->res_cost=malloc(sizeof(float)*Kc*alpha_res);
        for(int k2=0;k2<Kc;k2++){
            long tot=0; for(int j=0;j<alpha_res;j++) tot+=clusters[k2].counts[j];
            for(int j=0;j<alpha_res;j++)
                costs_out->res_cost[k2*alpha_res+j]=
                    (float)-log2((clusters[k2].counts[j]+0.25)/(tot+0.25*alpha_res));
        }
        costs_out->small_cost=malloc(sizeof(float*)*(nsmall?nsmall:1));
        costs_out->small_alpha=malloc(sizeof(int)*(nsmall?nsmall:1));
        for(int i2=0;i2<nsmall;i2++){
            int a=small[i2].alpha; costs_out->small_alpha[i2]=a;
            costs_out->small_cost[i2]=malloc(sizeof(float)*a);
            long tot=0; for(int j=0;j<a;j++) tot+=small[i2].counts[j];
            for(int j=0;j<a;j++)
                costs_out->small_cost[i2][j]=
                    (float)-log2((small[i2].counts[j]+0.25)/(tot+0.25*a));
        }
    }
    /* blob: u16 nhist, u16 Kc, per hist u8 alpha + alpha*u16 freq, assign */
    size_t blob_cap=16+nctx;
    for(int i=0;i<nhist;i++) blob_cap+=2+2*(size_t)hists[i].alpha;
    uint8_t *blob=malloc(blob_cap); size_t bp=0;
    blob[bp++]=nhist&0xFF; blob[bp++]=(nhist>>8)&0xFF;
    blob[bp++]=Kc&0xFF; blob[bp++]=(Kc>>8)&0xFF;
    blob[bp++]=(uint8_t)(g_hyb_split|(nsmall==35&&g_tree?128:0)|(nsmall==35&&g_adapter_used?64:0)); blob[bp++]=(uint8_t)(g_ctx4|(nsmall==35&&g_copy_sep?2:0)|(nsmall==35&&g_nbucket==8?4:0)|(nsmall==35&&g_tilepred?8:0)|(nsmall==35&&g_tilepred?(g_tilesz==16?16:g_tilesz==64?32:g_tilesz==8?48:0):0)|(nsmall==35&&g_tilepred&&g_tilepred_ch?64:0)|(g_palette?128:0));
    blob[bp++]=(uint8_t)g_cache_bits; blob[bp++]=(uint8_t)g_mtf_size;
    blob[bp++]=(uint8_t)g_pred; blob[bp++]=(uint8_t)g_xform;
    blob[bp++]=nctx&0xFF; blob[bp++]=(nctx>>8)&0xFF;
    for(int i=0;i<nhist;i++){
        blob[bp++]=hists[i].alpha&0xFF; blob[bp++]=(hists[i].alpha>>8)&0xFF;
        for(int j=0;j<hists[i].alpha;j++){
            blob[bp++]=hists[i].freq[j]&0xFF;
            blob[bp++]=(hists[i].freq[j]>>8)&0xFF;
        }
    }
    memcpy(blob+bp,assign,nctx); bp+=nctx;
    if(getenv("HP_TRACE_BLOB")){
        unsigned long long hh=1469598103934665603ull;
        for(size_t q=0;q<bp;q++){ hh^=blob[q]; hh*=1099511628211ull; }
        fprintf(stderr,"EBLOB bp=%zu hash=%llx nhist=%d Kc=%d alphas=",bp,hh,nhist,Kc);
        for(int i=0;i<nhist;i++) fprintf(stderr,"%d,",hists[i].alpha);
        fprintf(stderr,"\n");
    }
    size_t zcap=ZSTD_compressBound(bp);
    uint8_t *zblob=malloc(zcap);
    size_t zlen=ZSTD_compress(zblob,zcap,blob,bp,19);
    if(getenv("HP_STATS")&&K==8) ans_stats(syms,nsym,hists,assign,Kc,extras,nextra);
    size_t ans_len; uint8_t *ans=rans_encode(syms,nsym,hists,assign,Kc,&ans_len);
    if(getenv("HP_ANS_CHECK")){
        RDec rd; rans_dec_init(&rd,ans,ans_len);
        for(size_t q=0;q<nsym;q++){
            Hist *hh=&hists[syms[q].small>=0?Kc+syms[q].small:assign[syms[q].ctx]];
            if(getenv("HP_TRACE_SYM")&&q<12)
                fprintf(stderr,"CSYM %zu small%d ctx%d sym%d alpha%d freq%d cum%d x%u\n",
                    q,syms[q].small,syms[q].ctx,syms[q].sym,hh->alpha,
                    hh->freq[syms[q].sym],hh->cum[syms[q].sym],rd.x);
            int got=rans_dec_sym(&rd,hh);
            if(got!=syms[q].sym){
                fprintf(stderr,"ANS MISMATCH q=%zu want%d got%d small%d ctx%d alpha%d freq%d cum%d\n",
                    q,syms[q].sym,got,syms[q].small,syms[q].ctx,hh->alpha,
                    hh->freq[syms[q].sym],hh->cum[syms[q].sym]);
                break;
            }
        }
    }
    /* pack extra bits LSB-first */
    size_t total_bits=0;
    for(size_t i=0;i<nextra;i++) total_bits+=extras[i].nbits;
    size_t extra_len=(total_bits+7)/8;
    uint8_t *extra_buf=calloc(extra_len?extra_len:1,1);
    size_t bitpos=0;
    for(size_t i=0;i<nextra;i++)
        for(int b=0;b<extras[i].nbits;b++){
            if((extras[i].val>>b)&1) extra_buf[bitpos>>3]|=1<<(bitpos&7);
            bitpos++;
        }
    size_t total=20+zlen+ans_len+extra_len+cache_len;
    if(getenv("HP_TRACE_BLOB")){
        unsigned long long hh=1469598103934665603ull;
        for(size_t q=0;q<ans_len;q++){ hh^=ans[q]; hh*=1099511628211ull; }
        unsigned long long he=1469598103934665603ull;
        for(size_t q=0;q<extra_len;q++){ he^=extra_buf[q]; he*=1099511628211ull; }
        fprintf(stderr,"EANS len=%zu hash=%llx extra_len=%zu ehash=%llx total=%zu\n",ans_len,hh,extra_len,he,total);
    }
    if(getenv("HP_DEBUG")) fprintf(stderr,"  ans nhist=%d split=%d ctx4=%d nctx=%d K=%d Kc=%d blob_raw=%zu blob_z=%zu ans=%zu extra=%zu cache=%zu total=%zu\n",
        nhist,g_hyb_split,g_ctx4,nctx,K,Kc,bp,zlen,ans_len,extra_len,cache_len,total);
    uint8_t *out=malloc(total); size_t op=0;
    uint32_t lens[5]={(uint32_t)bp,(uint32_t)zlen,(uint32_t)ans_len,
                      (uint32_t)extra_len,(uint32_t)cache_len};
    for(int i=0;i<5;i++){ memcpy(out+op,&lens[i],4); op+=4; }
    memcpy(out+op,zblob,zlen); op+=zlen;
    memcpy(out+op,ans,ans_len); op+=ans_len;
    memcpy(out+op,extra_buf,extra_len); op+=extra_len;
    if(cache_len) memcpy(out+op,cache_stream,cache_len);
    for(int i=0;i<nhist;i++){ free(hists[i].freq); free(hists[i].cum); }
    for(int i=0;i<Kc;i++) free(clusters[i].counts);
    free(hists); free(clusters); free(assign); free(blob); free(zblob);
    free(ans); free(extra_buf);
    *out_len=total;
    return out;
}
static uint8_t *ans_build(ASym *syms,size_t nsym,int *res_cnt,int nctx,int alpha_res,
                          Hist *small,int nsmall,Extra *extras,size_t nextra,
                          const uint8_t *cache_stream,size_t cache_len,
                          int K,size_t *out_len){
    return ans_build_c(syms,nsym,res_cnt,nctx,alpha_res,small,nsmall,extras,nextra,
                       cache_stream,cache_len,K,out_len,NULL);
}
static uint8_t *ans_build_sweep(ASym *syms,size_t nsym,int *res_cnt,int nctx,int alpha_res,
                                Hist *small,int nsmall,Extra *extras,size_t nextra,
                                const uint8_t *cache_stream,size_t cache_len,
                                size_t *out_len,int *best_k){
    static const int Ks[]={4,6,8,10,12,16,24,32,64};
    uint8_t *best=NULL; size_t best_len=0;
    for(int i=0;i<9;i++){
        size_t len;
        uint8_t *p=ans_build(syms,nsym,res_cnt,nctx,alpha_res,small,nsmall,extras,nextra,
                             cache_stream,cache_len,Ks[i],&len);
        if(!best||len<best_len){ free(best); best=p; best_len=len; *best_k=Ks[i]; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
/* parse ANS payload (decoder side) */
typedef struct {
    Hist *hists; int nhist, Kc, nctx; uint8_t *assign;
    const uint8_t *ans; size_t ans_len;
    const uint8_t *extra; size_t extra_len;
    const uint8_t *cache; size_t cache_len;
    uint8_t *blob_raw;
} AnsPayload;
static int ans_parse(const uint8_t *data,size_t len,AnsPayload *ap){
    if(len<20) return 0;
    uint32_t lens[5]; memcpy(lens,data,20);
    if(lens[0]==0 || lens[0]>(1u<<26) || lens[2]<4) return 0;
    if(20+(size_t)lens[1]+lens[2]+lens[3]+lens[4]>len) return 0;
    ap->blob_raw=malloc(lens[0]);
    if(!ap->blob_raw) return 0;
    if(ZSTD_isError(ZSTD_decompress(ap->blob_raw,lens[0],data+20,lens[1])))
        return 0;
    const uint8_t *b=ap->blob_raw; size_t bp=0;
    if(lens[0]<12) return 0;
    ap->nhist=b[bp]|(b[bp+1]<<8); bp+=2;
    ap->Kc=b[bp]|(b[bp+1]<<8); bp+=2;
    if(ap->nhist<1 || ap->nhist>4096 || ap->Kc<0 || ap->Kc>ap->nhist) return 0;
    {int rs=b[bp++]; g_hyb_split=rs&7; g_tree=(rs>>7)&1; g_adapter=(rs>>6)&1;} {int raw=b[bp++]; g_ctx4=raw&1; g_copy_sep=(raw>>1)&1; g_nbucket=(raw&4)?8:4; g_tilepred=(raw>>3)&1; {int tc=(raw>>4)&3; g_tilesz=tc==1?16:tc==2?64:tc==3?8:32;} g_tilepred_ch=(raw>>6)&1; g_palette=(raw>>7)&1;} g_cache_bits=b[bp++]; g_mtf_size=b[bp++];
    g_pred=b[bp++]; g_xform=b[bp++];
    if(bp+2>lens[0]) return 0;
    int nctx=b[bp]|(b[bp+1]<<8); bp+=2; ap->nctx=nctx;
    if(nctx<1 || nctx>(1<<22)) return 0;
    ap->hists=calloc(ap->nhist,sizeof(Hist));
    if(!ap->hists) return 0;
    for(int i=0;i<ap->nhist;i++){
        if(bp+2>lens[0]) return 0;
        int alpha=b[bp]|(b[bp+1]<<8); bp+=2;
        if(alpha<1 || alpha>4096 || bp+(size_t)alpha*2>lens[0]) return 0;
        ap->hists[i].alpha=alpha;
        ap->hists[i].freq=malloc(sizeof(uint16_t)*(size_t)alpha);
        ap->hists[i].cum=malloc(sizeof(int)*(size_t)(alpha+1));
        if(!ap->hists[i].freq||!ap->hists[i].cum) return 0;
        ap->hists[i].cum[0]=0;
        for(int j=0;j<alpha;j++){
            ap->hists[i].freq[j]=b[bp]|(b[bp+1]<<8); bp+=2;
            ap->hists[i].cum[j+1]=ap->hists[i].cum[j]+ap->hists[i].freq[j];
        }
    }
    if(bp+(size_t)nctx>lens[0]) return 0;
    ap->assign=malloc(nctx);
    if(!ap->assign) return 0;
    memcpy(ap->assign,b+bp,nctx);
    for(int i=0;i<nctx;i++) if(ap->assign[i]>=ap->Kc) return 0;
    if(getenv("HP_TRACE_BLOB")){
        unsigned long long hh=1469598103934665603ull;
        for(size_t q=0;q<lens[0];q++){ hh^=ap->blob_raw[q]; hh*=1099511628211ull; }
        fprintf(stderr,"DBLOB bp=%u hash=%llx nhist=%d Kc=%d alphas=",lens[0],hh,ap->nhist,ap->Kc);
        for(int i=0;i<ap->nhist;i++) fprintf(stderr,"%d,",ap->hists[i].alpha);
        fprintf(stderr,"\n");
    }
    if(getenv("HP_DEBUG")) fprintf(stderr,"parse nhist=%d Kc=%d split=%d ctx4=%d nctx=%d blobraw=%u\n",ap->nhist,ap->Kc,g_hyb_split,g_ctx4,nctx,lens[0]);
    const uint8_t *p=data+20+lens[1];
    ap->ans=p; ap->ans_len=lens[2]; p+=lens[2];
    ap->extra=p; ap->extra_len=lens[3]; p+=lens[3];
    ap->cache=p; ap->cache_len=lens[4];
    return 1;
}


/* ---------- v6 Mode G: DP optimal parse with true ANS costs ----------
   Token types: 0 match, 1 hash-cache, 2 literal, 3 MTF recent-color.
   Token-type contexts: prev_type x gradient bucket (decoder-known).
   Distance: 10 near classes + far coded as (dy, zigzag dx) hybrid tokens.
   Residual bucket: prev-pixel error (ch<2) / same-pixel Y error (ch>=2),
   both decoder-computable regardless of tokenization. Cache/MTF state is
   a deterministic function of the pixel sequence (updated every pixel),
   so per-position hit/index are precomputable and DP is exact given costs.
   Costs come from clustered histograms of the previous parse; iterate. */
#define G_NSMALL 35
#define G_NTOK 7
/* small hist layout: 0..19 toktype(prev*4+gb), 20 len_near, 21 len_far,
   22 distcls, 23 distdy, 24 distdx, 25 cacheidx, 26 mtfidx.
   Token types: 0 match 1 cache 2 literal 3 mtf 4 copy-predict */
#define MTF_SIZE 64
typedef struct { uint8_t type; int len,dist,cidx; } GEvent;
static int g_near_dists[10];
static int g_dist_class(int dist,int w){
    for(int i=0;i<10;i++) if(dist==g_near_dists[i]) return i;
    return 10;
}
static void g_init_near(int w){
    g_near_dists[0]=1; g_near_dists[1]=2; g_near_dists[2]=w-2; g_near_dists[3]=w-1;
    g_near_dists[4]=w; g_near_dists[5]=w+1; g_near_dists[6]=w+2;
    g_near_dists[7]=2*w-1; g_near_dists[8]=2*w; g_near_dists[9]=2*w+1;
}

typedef struct {
    int w,h; size_t n;
    uint32_t *px; int16_t *planes[NCH];
    int *m;        /* n*4 zigzag residuals */
    int *ctx;      /* n*4 gradient contexts 0..728 */
    uint8_t *gb;   /* gradient bucket 0..3 */
    int *cidx;     /* cache index if hit else -1 */
    int *mtf;      /* mtf index if hit else -1 */
    int *cand_len; /* n*2 */
    int *cand_dist;/* n*2 */
    float *lit_cost; /* residual bits per pixel (excl toktype) */
    int *m_copy;     /* n*4slots*4ch zigzag copy residuals */
    int copy_dist[4]; /* slots 2,3 fixed 1,w; slots 0,1 per-pixel cand */
    float *copy_prefix; /* 4*(n+1) */
    int *leaf;       /* n*4 tree leaf ctx, if g_tree */
    int *m_sym;      /* n*2slots*4ch symmetry residuals (LR,UD) */
    float *sym_prefix; /* 2*(n+1) */
} GPrep;

static int *g_shared_cidx=NULL,*g_shared_mtf=NULL,*g_shared_cl=NULL,*g_shared_cd=NULL;
static int *g_shared_cidx11=NULL;

static void adapter_fit(int16_t *planes[NCH],int w,int h){
    size_t n=(size_t)w*h;
    for(int ch=0;ch<NCH;ch++){
        double A[7][7]={0}, v[7]={0};
        int16_t *pl=planes[ch];
        for(size_t i=0;i<n;i++){
            int x=(int)(i%w), y=(int)(i/w);
            double f[7];
            f[0]=x?pl[i-1]:0; f[1]=y?pl[i-w]:0;
            f[2]=(x&&y)?pl[i-w-1]:0; f[3]=(y&&x+1<w)?pl[i-w+1]:f[1];
            f[4]=y>1?pl[i-2*w]:f[1]; f[5]=x>1?pl[i-2]:f[0]; f[6]=1;
            double t=pl[i];
            for(int r=0;r<7;r++){ v[r]+=f[r]*t;
                for(int c=0;c<7;c++) A[r][c]+=f[r]*f[c]; }
        }
        for(int r=0;r<7;r++) A[r][r]+= n*0.01;
        /* gaussian elimination */
        double M[7][8];
        for(int r=0;r<7;r++){ for(int c=0;c<7;c++) M[r][c]=A[r][c]; M[r][7]=v[r]; }
        for(int c=0;c<7;c++){
            int piv=c; for(int r=c+1;r<7;r++)
                if(fabs(M[r][c])>fabs(M[piv][c])) piv=r;
            for(int k=0;k<8;k++){ double t=M[c][k];M[c][k]=M[piv][k];M[piv][k]=t; }
            for(int r=0;r<7;r++){ if(r==c) continue;
                double f=M[r][c]/M[c][c];
                for(int k=c;k<8;k++) M[r][k]-=f*M[c][k];
            }
        }
        for(int r=0;r<7;r++){
            double coef=M[r][7]/M[r][r];
            long q=lround(coef*64);
            if(r<6){ if(q>127)q=127; if(q<-128)q=-128; }
            else { if(q>32767)q=32767; if(q<-32768)q=-32768; }
            g_adapter_w[ch][r]=(int)q;
        }
    }
    g_adapter=1;
}
static size_t match_len(const uint32_t *px,size_t a,size_t b,size_t maxlen){
    size_t len=0;
    while(len+8<=maxlen){
        if(memcmp(px+a+len,px+b+len,32)) break;
        len+=8;
    }
    while(len+2<=maxlen){
        uint64_t x,y; memcpy(&x,px+a+len,8); memcpy(&y,px+b+len,8);
        if(x!=y) break;
        len+=2;
    }
    while(len<maxlen&&px[a+len]==px[b+len]) len++;
    return len;
}
static void g_prep(GPrep *g, uint32_t *px, int w, int h){
    size_t n=(size_t)w*h;
    g->w=w; g->h=h; g->n=n; g->px=px;
    for(int c=0;c<NCH;c++){ g->planes[c]=malloc(n*2); }
    for(size_t i=0;i<n;i++) px_to_planes_x(px[i],g->planes,i,g_xform);
    g_adapter=0;
    if(g_fast<0) g_fast=getenv("HP_FAST")?1:0;
    if(!g_fast&&(g_adapter_want||g_tilepred_want||g_pred==17||getenv("HP_ADAPTER")))
        adapter_fit(g->planes,w,h);
    int shared = g_shared_cidx!=NULL;
    g->m=malloc(sizeof(int)*n*4); g->ctx=malloc(sizeof(int)*n*4);
    g->gb=malloc(n);
    if(shared){ g->cidx=g_shared_cidx; g->mtf=g_shared_mtf;
                g->cand_len=g_shared_cl; g->cand_dist=g_shared_cd;
                if(g_cache_bits==11){
                    if(!g_shared_cidx11){
                        g_shared_cidx11=malloc(sizeof(int)*n);
                        memset(color_cache,0,sizeof(color_cache));
                        for(size_t i=0;i<n;i++){
                            int ci=cache_idx_of(px[i]);
                            g_shared_cidx11[i]= color_cache[ci]==px[i] ? ci : -1;
                            color_cache[ci]=px[i];
                        }
                    }
                    g->cidx=g_shared_cidx11;
                }
    }
    else { g->cidx=malloc(sizeof(int)*n); g->mtf=malloc(sizeof(int)*n);
           g->cand_len=calloc(n*3,sizeof(int)); g->cand_dist=calloc(n*3,sizeof(int)); }
    g->lit_cost=malloc(sizeof(float)*n);
    g_init_near(w);
    if(g_pred==18) wp_begin(w);
    for(size_t i=0;i<n;i++){
        int x=(int)(i%w), y=(int)(i/w);
        for(int ch=0;ch<NCH;ch++){
            int16_t *pl=g->planes[ch];
            int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int sign,ctx=context_of(a,b,c,d,&sign);
            int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
            int predv=pred_at_xy(g_pred,ch,x,y,pl,w,a,b,c,d,e2,f2);
            int res=(pl[i]-predv)*(g_pred==18?1:sign);
            g->m[i*4+ch]=res>=0?res*2:-res*2-1;
            g->ctx[i*4+ch]=ctx;
            if(ch==1){
                int g1=abs(d-b),g2=abs(b-c),g3=abs(c-a);
                int gm=g1>g2?(g1>g3?g1:g3):(g2>g3?g2:g3);
                g->gb[i]= gm<=2?0:gm<=8?1:gm<=32?2:3;
            }
        }
        if(g_pred==18) wp_commit_pixel(x,y,g->planes);
    }
    g_tilepred=0;
    if(getenv("HP_TILESZ")) g_tilesz=atoi(getenv("HP_TILESZ"));
    g_tilepred_ch=getenv("HP_TILEPRED_CH")?1:0;
    if(g_tilepred_want||getenv("HP_TILEPRED")){
        g_tilepred=1;
        int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
        free(g_tilemap); g_tilemap=malloc((size_t)tw*th*4); g_tilemap_len=(size_t)tw*th*(g_tilepred_ch?4:1);
        /* score each pred per tile by heuristic residual cost, all channels */
        double *score=calloc((size_t)tw*th*4*18,sizeof(double));
        for(size_t i=0;i<n;i+=g_fast?4:1){
            int x=(int)(i%w), y=(int)(i/w);
            int t=(y/TILEP)*tw+(x/TILEP);
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=g->planes[ch];
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                    d=(y&&x+1<w)?pl[i-w+1]:b;
                int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
                for(int p=0;p<(g_fast?14:15);p++){
                    int res=pl[i]-predict_var_ch(p==14?17:p,ch,a,b,c,d,e2,f2);
                    int mm=res>=0?res*2:-res*2-1;
                    score[(t*4+(g_tilepred_ch?ch:0))*18+p]+= mm==0?0.3:1.0+1.2*(31-__builtin_clz((unsigned)mm));
                }
            }
        }
        for(int t=0;t<tw*th;t++){
            int nch2=g_tilepred_ch?4:1;
            for(int cc=0;cc<nch2;cc++){
                int bp=0; for(int p=1;p<(g_fast?14:15);p++)
                    if(score[(t*4+cc)*18+p]<score[(t*4+cc)*18+bp]) bp=p;
                g_tilemap[t*nch2+cc]=(uint8_t)(bp==14?17:bp);
            }
        }
        free(score);
        /* refill m with tile pred residuals */
        for(size_t i=0;i<n;i++){
            int x=(int)(i%w), y=(int)(i/w);
            int tt=(y/TILEP)*tw+(x/TILEP);
            for(int ch=0;ch<NCH;ch++){
                int p=g_tilemap[g_tilepred_ch?tt*4+ch:tt];
                int16_t *pl=g->planes[ch];
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                    d=(y&&x+1<w)?pl[i-w+1]:b;
                int sign; context_of(a,b,c,d,&sign);
                int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
                int res=(pl[i]-predict_var_ch(p,ch,a,b,c,d,e2,f2))*sign;
                g->m[i*4+ch]=res>=0?res*2:-res*2-1;
            }
        }
    }
    if(!shared){
    /* cache + MTF state (deterministic over pixel sequence) */
    memset(color_cache,0,sizeof(color_cache));
    uint32_t mtf[256]; int mtf_n=0;
    for(size_t i=0;i<n;i++){
        int ci=cache_idx_of(px[i]);
        g->cidx[i]= color_cache[ci]==px[i] ? ci : -1;
        color_cache[ci]=px[i];
        int mi=-1;
        for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){ mi=j; break; }
        g->mtf[i]=mi;
        if(mi>=0){ memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi); mtf[0]=px[i]; }
        else{
            int mv=mtf_n<128?mtf_n:127;
            memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);
            mtf[0]=px[i]; if(mtf_n<128)mtf_n++;
        }
    }
    /* match candidates: hash chains + explicit near checks */
    #define GHBITS 16
    int32_t *head=malloc((1<<GHBITS)*4), *prev=malloc(n*4);
    for(int i=0;i<(1<<GHBITS);i++) head[i]=-1;
    for(size_t i=0;i<n;i++){
        int bl[3]={0,0,0}, bd[3]={0,0,0};
        if(i+1<n){
            /* explicit near distances */
            for(int k=0;k<10;k++){
                if(g_fast&&k!=0&&k!=3&&k!=4&&k!=5) continue;
                int dist=g_near_dists[k];
                if(dist<1||(size_t)dist>i) continue;
                if(px[i-dist]!=px[i]||px[i-dist+1]!=px[i+1]) continue;
                size_t maxlen=n-i; if(maxlen>8192)maxlen=8192;
                size_t len=match_len(px,i-dist,i,maxlen);
                if((int)len>bl[0]){ bl[0]=(int)len; bd[0]=dist; }
            }
            uint32_t hh=(((px[i]*0x9E3779B1u)^(px[i+1]*0x85EBCA6Bu))>>(32-GHBITS))&((1<<GHBITS)-1);
            int32_t cand=(g_fast&&bl[0]>=64)?-1:head[hh]; int steps=0;
            while(cand>=0&&steps<(getenv("HP_CHAIN")?atoi(getenv("HP_CHAIN")):(g_fast?32:256))){
                size_t dist=i-(size_t)cand;
                if(dist>(size_t)1<<20) break;
                if(px[cand]==px[i]&&px[cand+1]==px[i+1]){
                    size_t maxlen=n-i; if(maxlen>8192)maxlen=8192;
                    size_t len=match_len(px,cand,i,maxlen);
                    int slot = g_dist_class((int)dist,w)<10?0:1;
                    if(slot==0){ if((int)len>bl[0]){ bl[0]=(int)len; bd[0]=(int)dist; } }
                    else if((int)len>bl[1]){ bl[2]=bl[1]; bd[2]=bd[1];
                        bl[1]=(int)len; bd[1]=(int)dist; }
                    else if((int)len>bl[2]&&(int)dist!=bd[1]){
                        bl[2]=(int)len; bd[2]=(int)dist; }
                    if(len>=128) break;
                }
                cand=prev[cand]; steps++;
            }
            prev[i]=head[hh]; head[hh]=(int32_t)i;
        }
        g->cand_len[i*3]=bl[0]; g->cand_dist[i*3]=bd[0];
        g->cand_len[i*3+1]=bl[1]; g->cand_dist[i*3+1]=bd[1];
        g->cand_len[i*3+2]=bl[2]; g->cand_dist[i*3+2]=bd[2];
    }
    free(head); free(prev);
    g_shared_cidx=g->cidx; g_shared_mtf=g->mtf;
    g_shared_cl=g->cand_len; g_shared_cd=g->cand_dist;
    }
    g->m_sym=malloc(sizeof(int)*n*8);
    g->sym_prefix=malloc(sizeof(float)*2*(n+1));
    for(size_t i=0;i<n;i++){
        int x=(int)(i%w), y=(int)(i/w);
        size_t src[2]={(size_t)y*w+(w-1-x),(size_t)(h-1-y)*w+x};
        for(int k=0;k<2;k++) for(int ch=0;ch<NCH;ch++){
            int res=g->planes[ch][i]-g->planes[ch][src[k]];
            g->m_sym[(i*2+k)*4+ch]=res>=0?res*2:-res*2-1;
        }
    }
    g->copy_dist[2]=1; g->copy_dist[3]=w;
    g->m_copy=malloc(sizeof(int)*n*16);
    g->copy_prefix=malloc(sizeof(float)*4*(n+1));
    if(g_allow_copy) for(size_t i=0;i<n;i++){
        for(int k=0;k<4;k++){
            int dist=k<2?g->cand_dist[i*3+k]:g->copy_dist[k];
            for(int ch=0;ch<NCH;ch++){
                int pred=(dist>0&&(size_t)dist<=i)?g->planes[ch][i-dist]:0;
                int res=g->planes[ch][i]-pred;
                g->m_copy[(i*4+k)*4+ch]=res>=0?res*2:-res*2-1;
            }
        }
    }
}
/* ---------- MA-style learned context tree ----------
   Per-image decision tree over neighborhood properties; leaf = entropy
   context for literal residuals (replaces gradient ctx x bucket).
   Properties (decoder-computable): ch, q1,q2,q3 (sign-canonical gradient
   quantizers), err bucket, gradient bucket, predictor id, alpha bucket.
   Greedy splits by residual-token entropy gain minus penalty; tree is
   serialized into the cache stream and counted in file size. */
#define TREE_NPROP 8
typedef struct { int prop, thresh, left, right, ctx; } TreeNode;
static TreeNode *g_tnodes=NULL; static int g_ntnode=0;
static uint8_t *g_tree_ser=NULL; static size_t g_tree_ser_len=0;

static void tree_props_enc(GPrep *g,size_t i,int ch,int out[TREE_NPROP]){
    int ctx=g->ctx[i*4+ch];
    int bucket = ch<2 ? err_bucket_g(i?g->m[(i-1)*4+ch]/2:0)
                      : err_bucket_g(g->m[i*4+1]/2);
    int x=(int)(i%g->w), y=(int)(i/g->w);
    int predid=g_pred;
    if(g_tilepred){
        int tw=(g->w+TILEP-1)/TILEP;
        int tt=(y/TILEP)*tw+(x/TILEP);
        predid=g_tilemap[g_tilepred_ch?tt*4+ch:tt];
    }
    int ab = ch==0 ? ((x?g->planes[0][i-1]:0)>>6) : (g->planes[0][i]>>6);
    out[0]=ch; out[1]=ctx/81; out[2]=(ctx/9)%9; out[3]=ctx%9;
    out[4]=bucket; out[5]=g->gb[i]; out[6]=predid; out[7]=ab&3;
}
static double tree_entropy(const int *cnt,long tot,double nb_sum){
    if(!tot) return 0;
    double e=nb_sum;
    for(int t=0;t<36;t++) if(cnt[t])
        e -= cnt[t]*log2((double)cnt[t]/tot);
    return e;
}
typedef struct { int *idx; int n; int cnt[36]; double nb; double ent;
                 int best_prop,best_thresh; double best_gain; } TLeaf;
static void tree_eval_leaf(GPrep *g,uint8_t *props,uint8_t *tok,uint8_t *nbb,
                           TLeaf *lf){
    memset(lf->cnt,0,sizeof(lf->cnt)); lf->nb=0;
    for(int s2=0;s2<lf->n;s2++){
        int id=lf->idx[s2]; lf->cnt[tok[id]]++; lf->nb+=nbb[id];
    }
    lf->ent=tree_entropy(lf->cnt,lf->n,lf->nb);
    lf->best_gain=0; lf->best_prop=-1;
    /* prop value ranges */
    static const int pmax[TREE_NPROP]={4,9,9,9,8,4,17,4};
    for(int p=0;p<TREE_NPROP;p++){
        /* cumulative counts per value */
        int vc[17][36]; long vt[17]; double vnb[17];
        memset(vc,0,sizeof(vc)); memset(vt,0,sizeof(vt)); memset(vnb,0,sizeof(vnb));
        for(int s2=0;s2<lf->n;s2++){
            int id=lf->idx[s2]; int v=props[(size_t)id*TREE_NPROP+p];
            if(v>=pmax[p]) v=pmax[p]-1;
            vc[v][tok[id]]++; vt[v]++; vnb[v]+=nbb[id];
        }
        int lc[36]={0}; long lt=0; double lnb=0;
        for(int th=0;th<pmax[p]-1;th++){
            for(int t=0;t<36;t++) lc[t]+=vc[th][t];
            lt+=vt[th]; lnb+=vnb[th];
            if(!lt||lt==lf->n) continue;
            int rc[36]; for(int t=0;t<36;t++) rc[t]=lf->cnt[t]-lc[t];
            double gain=lf->ent - tree_entropy(lc,lt,lnb)
                        - tree_entropy(rc,lf->n-lt,lf->nb-lnb);
            if(gain>lf->best_gain){ lf->best_gain=gain;
                lf->best_prop=p; lf->best_thresh=th; }
        }
    }
}
static void g_tree_learn(GPrep *g){
    size_t ns=g->n*4;
    uint8_t *props=malloc(ns*TREE_NPROP);
    uint8_t *tok=malloc(ns); uint8_t *nbb=malloc(ns);
    for(size_t i=0;i<g->n;i++) for(int ch=0;ch<NCH;ch++){
        size_t id=i*4+ch; int pr[TREE_NPROP];
        tree_props_enc(g,i,ch,pr);
        for(int p=0;p<TREE_NPROP;p++) props[id*TREE_NPROP+p]=(uint8_t)pr[p];
        uint32_t ex; int nb; int t=hyb_token(g->m[id],&ex,&nb);
        tok[id]=(uint8_t)t; nbb[id]=(uint8_t)nb;
    }
    int maxleaf=getenv("HP_LEAVES")?atoi(getenv("HP_LEAVES")):256;
    double penalty=getenv("HP_TREEPEN")?atof(getenv("HP_TREEPEN")):1000.0;
    int cap=2*maxleaf;
    TLeaf *leaves=malloc(sizeof(TLeaf)*cap);
    int *node_of=malloc(sizeof(int)*cap);
    /* tree nodes built alongside: node index per leaf slot */
    free(g_tnodes); g_tnodes=malloc(sizeof(TreeNode)*cap); g_ntnode=1;
    g_tnodes[0].prop=-1; g_tnodes[0].ctx=0;
    int nleaf=1;
    leaves[0].idx=malloc(sizeof(int)*ns); leaves[0].n=(int)ns;
    for(size_t s2=0;s2<ns;s2++) leaves[0].idx[s2]=(int)s2;
    node_of[0]=0;
    tree_eval_leaf(g,props,tok,nbb,&leaves[0]);
    while(nleaf<maxleaf){
        int bi=-1; double bg=penalty;
        for(int i=0;i<nleaf;i++)
            if(leaves[i].best_gain>bg){ bg=leaves[i].best_gain; bi=i; }
        if(bi<0) break;
        TLeaf *lf=&leaves[bi];
        int p=lf->best_prop, th=lf->best_thresh;
        int *lidx=malloc(sizeof(int)*lf->n), *ridx=malloc(sizeof(int)*lf->n);
        int ln=0,rn=0;
        for(int s2=0;s2<lf->n;s2++){
            int id=lf->idx[s2];
            if(props[(size_t)id*TREE_NPROP+p]<=th) lidx[ln++]=id;
            else ridx[rn++]=id;
        }
        int node=node_of[bi];
        int lnode=g_ntnode++, rnode=g_ntnode++;
        g_tnodes[node].prop=p; g_tnodes[node].thresh=th;
        g_tnodes[node].left=lnode; g_tnodes[node].right=rnode;
        g_tnodes[lnode].prop=-1; g_tnodes[rnode].prop=-1;
        free(lf->idx);
        lf->idx=lidx; lf->n=ln; node_of[bi]=lnode;
        leaves[nleaf].idx=ridx; leaves[nleaf].n=rn; node_of[nleaf]=rnode;
        tree_eval_leaf(g,props,tok,nbb,&leaves[bi]);
        tree_eval_leaf(g,props,tok,nbb,&leaves[nleaf]);
        nleaf++;
    }
    /* assign ctx ids to leaf nodes, fill g->leaf */
    g->leaf=malloc(sizeof(int)*ns);
    g_nleaf=nleaf;
    for(int i=0;i<nleaf;i++){
        g_tnodes[node_of[i]].ctx=i;
        for(int s2=0;s2<leaves[i].n;s2++) g->leaf[leaves[i].idx[s2]]=i;
        free(leaves[i].idx);
    }
    free(leaves); free(node_of); free(props); free(tok); free(nbb);
    /* serialize: u16 nnodes, per node prop i8,thresh u8,left u16,right u16,ctx u16 */
    free(g_tree_ser);
    g_tree_ser=malloc(2+(size_t)g_ntnode*8);
    g_tree_ser[0]=g_ntnode&0xFF; g_tree_ser[1]=(g_ntnode>>8)&0xFF;
    for(int i=0;i<g_ntnode;i++){
        uint8_t *q=g_tree_ser+2+(size_t)i*8;
        q[0]=(uint8_t)(int8_t)g_tnodes[i].prop; q[1]=(uint8_t)g_tnodes[i].thresh;
        q[2]=g_tnodes[i].left&0xFF; q[3]=(g_tnodes[i].left>>8)&0xFF;
        q[4]=g_tnodes[i].right&0xFF; q[5]=(g_tnodes[i].right>>8)&0xFF;
        q[6]=g_tnodes[i].ctx&0xFF; q[7]=(g_tnodes[i].ctx>>8)&0xFF;
    }
    g_tree_ser_len=2+(size_t)g_ntnode*8;
    if(getenv("HP_DEBUG"))
        fprintf(stderr,"  tree leaves=%d nodes=%d ser=%zu\n",g_nleaf,g_ntnode,g_tree_ser_len);
}
static int tree_leaf_dec(const uint8_t *ser,int pr[TREE_NPROP]){
    int nn=ser[0]|(ser[1]<<8); (void)nn;
    int node=0;
    for(;;){
        const uint8_t *q=ser+2+(size_t)node*8;
        int prop=(int8_t)q[0];
        if(prop<0) return q[6]|(q[7]<<8);
        node = pr[prop]<=q[1] ? (q[2]|(q[3]<<8)) : (q[4]|(q[5]<<8));
    }
}
static int g_ctxe(GPrep *g,size_t i,int ch){
    if(g_tree) return g->leaf[i*4+ch];
    int bucket = ch<2 ? err_bucket_g(i?g->m[(i-1)*4+ch]/2:0)
                      : err_bucket_g(g->m[i*4+1]/2);
    return (ch*NCTX+g->ctx[i*4+ch])*g_nbucket+bucket;
}

/* re-choose tile predictors using real ANS residual costs */
static void g_tile_rechoose(GPrep *g, AnsCosts *ac){
    int w=g->w,h=g->h; size_t n=g->n;
    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    double *score=calloc((size_t)tw*th*17,sizeof(double));
    for(size_t i=0;i<n;i++){
        int x=(int)(i%w), y=(int)(i/w);
        int t=(y/TILEP)*tw+(x/TILEP);
        for(int ch=0;ch<NCH;ch++){
            int16_t *pl=g->planes[ch];
            int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int sign; context_of(a,b,c,d,&sign);
            int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
            int ctxe=g_ctxe(g,i,ch);
            float *rc=&ac->res_cost[ac->assign[ctxe]*ac->alpha_res];
            for(int p=0;p<14;p++){
                int res=(pl[i]-predict_var_ch(p,ch,a,b,c,d,e2,f2))*sign;
                int mm=res>=0?res*2:-res*2-1;
                uint32_t ex; int nb; int t2=hyb_token(mm,&ex,&nb);
                score[t*17+p]+=rc[t2]+nb;
            }
        }
    }
    for(int t=0;t<tw*th;t++){
        int bp=0; for(int p=1;p<14;p++) if(score[t*17+p]<score[t*17+bp]) bp=p;
        g_tilemap[t]=(uint8_t)bp;
    }
    free(score);
    for(size_t i=0;i<n;i++){
        int x=(int)(i%w), y=(int)(i/w);
        int p=g_tilemap[(y/TILEP)*tw+(x/TILEP)];
        for(int ch=0;ch<NCH;ch++){
            int16_t *pl=g->planes[ch];
            int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int sign; context_of(a,b,c,d,&sign);
            int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
            int res=(pl[i]-predict_var_ch(p,ch,a,b,c,d,e2,f2))*sign;
            g->m[i*4+ch]=res>=0?res*2:-res*2-1;
        }
    }
}
/* build ANS payload from G events; optionally extract costs */
static uint8_t *g_build(GPrep *g,GEvent *ev,size_t nev,int K,size_t *out_len,AnsCosts *costs){
    int alpha_res=hyb_alpha_for(9);
    int nctx=g_tree?g_nleaf:NCH*NCTX*g_nbucket*(g_copy_sep?2:1);
    ASym *syms=malloc(sizeof(ASym)*(g->n*8+16)); size_t nsym=0;
    Extra *extras=malloc(sizeof(Extra)*(g->n*8+16)); size_t nextra=0;
    int *res_cnt=calloc((size_t)nctx*alpha_res,sizeof(int));
    Hist small[G_NSMALL]; memset(small,0,sizeof(small));
    int alphas[G_NSMALL];
    for(int i=0;i<28;i++) alphas[i]=G_NTOK;
    alphas[28]=hyb_alpha_for(13); alphas[29]=hyb_alpha_for(13);
    alphas[30]=11; alphas[31]=hyb_alpha_for(16); alphas[32]=hyb_alpha_for(16);
    alphas[33]=1<<g_cache_bits; alphas[34]=g_mtf_size;
    for(int i=0;i<G_NSMALL;i++){ small[i].alpha=alphas[i];
        small[i].counts=calloc(alphas[i],sizeof(int)); }
    int pt=2; size_t pos=0;
    for(size_t e2=0;e2<nev;e2++){
        if(getenv("HP_TRACE")&&e2<400) fprintf(stderr,"ENC %zu pos%zu type%d len%d dist%d cidx%d\n",e2,pos,ev[e2].type,ev[e2].len,ev[e2].dist,ev[e2].cidx);
        GEvent *E=&ev[e2];
        int tctx=pt*4+g->gb[pos];
        syms[nsym].sym=E->type; syms[nsym].small=tctx; syms[nsym].ctx=0; nsym++;
        small[tctx].counts[E->type]++;
        if(E->type==0){
            uint32_t ex; int nb;
            int cls=g_dist_class(E->dist,g->w);
            syms[nsym].sym=cls; syms[nsym].small=30; nsym++;
            small[30].counts[cls]++;
            int t=hyb_token(E->len-1,&ex,&nb);
            int lh=cls<10?28:29;
            syms[nsym].sym=t; syms[nsym].small=lh; nsym++;
            small[lh].counts[t]++;
            if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            if(cls==10){
                int dy=E->dist/g->w, dx=E->dist%g->w;
                if(dx>g->w/2){ dx-=g->w; dy+=1; }
                t=hyb_token(dy,&ex,&nb);
                syms[nsym].sym=t; syms[nsym].small=31; nsym++;
                small[31].counts[t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                int zz=dx>=0?dx*2:-dx*2-1;
                t=hyb_token(zz,&ex,&nb);
                syms[nsym].sym=t; syms[nsym].small=32; nsym++;
                small[32].counts[t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            }
            pos+=E->len;
        } else if(E->type==1){
            syms[nsym].sym=E->cidx; syms[nsym].small=33; nsym++;
            small[33].counts[E->cidx]++;
            pos++;
        } else if(E->type==3){
            syms[nsym].sym=E->cidx; syms[nsym].small=34; nsym++;
            small[34].counts[E->cidx]++;
            pos++;
        } else if(E->type==4){
            uint32_t ex; int nb;
            int cls=g_dist_class(E->dist,g->w);
            syms[nsym].sym=cls; syms[nsym].small=30; nsym++;
            small[30].counts[cls]++;
            int t=hyb_token(E->len-1,&ex,&nb);
            int lh=cls<10?28:29;
            syms[nsym].sym=t; syms[nsym].small=lh; nsym++;
            small[lh].counts[t]++;
            if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            if(cls==10){
                int dy=E->dist/g->w, dx=E->dist%g->w;
                if(dx>g->w/2){ dx-=g->w; dy+=1; }
                t=hyb_token(dy,&ex,&nb);
                syms[nsym].sym=t; syms[nsym].small=31; nsym++;
                small[31].counts[t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                int zz=dx>=0?dx*2:-dx*2-1;
                t=hyb_token(zz,&ex,&nb);
                syms[nsym].sym=t; syms[nsym].small=32; nsym++;
                small[32].counts[t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            }
            for(int k=0;k<E->len;k++){
                for(int ch=0;ch<NCH;ch++){
                    int res=g->planes[ch][pos+k]-g->planes[ch][pos+k-E->dist];
                    int mm=res>=0?res*2:-res*2-1;
                    int tt=hyb_token(mm,&ex,&nb);
                    int ctxe=g_ctxe(g,pos+k,ch)+(g_copy_sep?NCH*NCTX*g_nbucket:0);
                    syms[nsym].sym=tt; syms[nsym].small=-1; syms[nsym].ctx=ctxe; nsym++;
                    res_cnt[ctxe*alpha_res+tt]++;
                    if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                }
            }
            pos+=E->len;
        } else if(E->type==5||E->type==6){
            uint32_t ex; int nb;
            int t=hyb_token(E->len-1,&ex,&nb);
            syms[nsym].sym=t; syms[nsym].small=28; nsym++;
            small[28].counts[t]++;
            if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            int k=E->type-5;
            for(int j=0;j<E->len;j++) for(int ch=0;ch<NCH;ch++){
                int mm=g->m_sym[((pos+j)*2+k)*4+ch];
                int tt=hyb_token(mm,&ex,&nb);
                int ctxe=g_ctxe(g,pos+j,ch);
                syms[nsym].sym=tt; syms[nsym].small=-1; syms[nsym].ctx=ctxe; nsym++;
                res_cnt[ctxe*alpha_res+tt]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            }
            pos+=E->len;
        } else {
            for(int ch=0;ch<NCH;ch++){
                uint32_t ex; int nb;
                int t=hyb_token(g->m[pos*4+ch],&ex,&nb);
                int ctxe=g_ctxe(g,pos,ch);
                syms[nsym].sym=t; syms[nsym].small=-1; syms[nsym].ctx=ctxe; nsym++;
                res_cnt[ctxe*alpha_res+t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            }
            pos++;
        }
        pt=E->type;
    }
    if(getenv("HP_TRACE_SYM")) for(size_t q=0;q<nsym&&q<24;q++)
        fprintf(stderr,"ESYM %zu small%d ctx%d sym%d\n",q,syms[q].small,syms[q].ctx,syms[q].sym);
    uint8_t *out;
    static uint8_t *csbuf=NULL;
    const uint8_t *cs=NULL; size_t cslen=0;
    {
        g_adapter_used=0;
        if(g_adapter){
            if(g_pred==17) g_adapter_used=1;
            else if(g_tilepred) for(size_t q=0;q<g_tilemap_len;q++)
                if(g_tilemap[q]==17){ g_adapter_used=1; break; }
        }
        size_t need=(g_tree?g_tree_ser_len:0)+(g_tilepred?g_tilemap_len:0)
                   +(g_adapter_used?32:0);
        if(need){
            csbuf=realloc(csbuf,need); size_t op=0;
            if(g_tree){ memcpy(csbuf+op,g_tree_ser,g_tree_ser_len); op+=g_tree_ser_len; }
            if(g_tilepred){ memcpy(csbuf+op,g_tilemap,g_tilemap_len); op+=g_tilemap_len; }
            if(g_adapter_used){
                for(int ch=0;ch<4;ch++){
                    for(int r=0;r<6;r++) csbuf[op++]=(uint8_t)(int8_t)g_adapter_w[ch][r];
                    csbuf[op++]=g_adapter_w[ch][6]&0xFF;
                    csbuf[op++]=(g_adapter_w[ch][6]>>8)&0xFF;
                }
            }
            cs=csbuf; cslen=op;
        }
    }
    if(K>0) out=ans_build_c(syms,nsym,res_cnt,nctx,alpha_res,small,G_NSMALL,
                            extras,nextra,cs,cslen,K,out_len,costs);
    else { int bk; out=ans_build_sweep(syms,nsym,res_cnt,nctx,alpha_res,small,
                            G_NSMALL,extras,nextra,cs,cslen,out_len,&bk);
           if(getenv("HP_DEBUG")) fprintf(stderr,"  G best K=%d\n",bk); }
    for(int i=0;i<G_NSMALL;i++) free(small[i].counts);
    free(syms); free(extras); free(res_cnt);
    return out;
}
/* cost tables for DP, from AnsCosts (or heuristic if NULL) */
typedef struct {
    float tok[28][7];
    float *len_near,*len_far,*distcls,*distdy,*distdx,*cacheidx,*mtfidx;
    int a_len,a_dy,a_dx;
} GCosts;
static float hyb_cost(float *tab,int alpha,int v){
    uint32_t ex; int nb; int t=hyb_token(v,&ex,&nb);
    if(t>=alpha) t=alpha-1;
    return tab[t]+nb;
}
static void g_costs_from(GPrep *g,AnsCosts *ac,GCosts *gc){
    memset(gc,0,sizeof(*gc));
    if(!ac){
        for(int i=0;i<28;i++){ gc->tok[i][0]=2; gc->tok[i][1]=3;
                               gc->tok[i][2]=1.5f; gc->tok[i][3]=3; gc->tok[i][4]=3;
                               gc->tok[i][5]=3; gc->tok[i][6]=3; }
        static float dummy[4096];
        for(int i=0;i<4096;i++) dummy[i]=4;
        gc->len_near=gc->len_far=gc->distdy=gc->distdx=dummy;
        gc->a_len=gc->a_dy=gc->a_dx=4096;
        static float dc[11]; for(int i=0;i<11;i++)dc[i]=i<10?3:4;
        gc->distcls=dc;
        static float ci[CACHE_SIZE]; for(int i=0;i<CACHE_SIZE;i++)ci[i]=9;
        gc->cacheidx=ci;
        static float mi[256]; for(int i=0;i<256;i++)mi[i]=2+0.08f*i;
        gc->mtfidx=mi;
        for(size_t i=0;i<g->n;i++){
            float c=0;
            for(int ch=0;ch<NCH;ch++){ int m=g->m[i*4+ch];
                c+= m==0?0.3f:1.0f+1.2f*(31-__builtin_clz((unsigned)m)); }
            g->lit_cost[i]=c;
        }
        for(int k=0;k<(g_allow_copy?4:0);k++){
            float run=0; g->copy_prefix[k*(g->n+1)]=0;
            for(size_t i=0;i<g->n;i++){
                float c=0;
                for(int ch=0;ch<NCH;ch++){ int m=g->m_copy[(i*4+k)*4+ch];
                    c+= m==0?0.3f:1.0f+1.2f*(31-__builtin_clz((unsigned)m)); }
                run+=c; g->copy_prefix[k*(g->n+1)+i+1]=run;
            }
        }
        for(int k=0;k<2;k++){
            float run=0; g->sym_prefix[k*(g->n+1)]=0;
            for(size_t i=0;i<g->n;i++){
                float c=0;
                for(int ch=0;ch<NCH;ch++){ int m=g->m_sym[(i*2+k)*4+ch];
                    c+= m==0?0.3f:1.0f+1.2f*(31-__builtin_clz((unsigned)m)); }
                run+=c; g->sym_prefix[k*(g->n+1)+i+1]=run;
            }
        }
        return;
    }
    for(int i=0;i<28;i++) for(int t=0;t<7;t++) gc->tok[i][t]=ac->small_cost[i][t];
    gc->len_near=ac->small_cost[28]; gc->len_far=ac->small_cost[29];
    gc->a_len=ac->small_alpha[28];
    gc->distcls=ac->small_cost[30];
    gc->distdy=ac->small_cost[31]; gc->a_dy=ac->small_alpha[31];
    gc->distdx=ac->small_cost[32]; gc->a_dx=ac->small_alpha[32];
    gc->cacheidx=ac->small_cost[33];
    gc->mtfidx=ac->small_cost[34];
    for(size_t i=0;i<g->n;i++){
        float c=0;
        for(int ch=0;ch<NCH;ch++){
            int ctxe=g_ctxe(g,i,ch);
            uint32_t ex; int nb;
            int t=hyb_token(g->m[i*4+ch],&ex,&nb);
            c+=ac->res_cost[ac->assign[ctxe]*ac->alpha_res+t]+nb;
        }
        g->lit_cost[i]=c;
    }
    for(int k=0;k<(g_allow_copy?4:0);k++){
        float run=0; g->copy_prefix[k*(g->n+1)]=0;
        for(size_t i=0;i<g->n;i++){
            float c=0;
            for(int ch=0;ch<NCH;ch++){
                int ctxe=g_ctxe(g,i,ch);
                uint32_t ex; int nb;
                int t=hyb_token(g->m_copy[(i*4+k)*4+ch],&ex,&nb);
                ctxe+=g_copy_sep?NCH*NCTX*g_nbucket:0;
                c+=ac->res_cost[ac->assign[ctxe]*ac->alpha_res+t]+nb;
            }
            run+=c; g->copy_prefix[k*(g->n+1)+i+1]=run;
        }
    }
    for(int k=0;k<2;k++){
        float run=0; g->sym_prefix[k*(g->n+1)]=0;
        for(size_t i=0;i<g->n;i++){
            float c=0;
            for(int ch=0;ch<NCH;ch++){
                int ctxe=g_ctxe(g,i,ch);
                uint32_t ex; int nb;
                int t=hyb_token(g->m_sym[(i*2+k)*4+ch],&ex,&nb);
                c+=ac->res_cost[ac->assign[ctxe]*ac->alpha_res+t]+nb;
            }
            run+=c; g->sym_prefix[k*(g->n+1)+i+1]=run;
        }
    }
}
static float g_dist_cost(GCosts *gc,int dist,int w){
    int cls=g_dist_class(dist,w);
    float c=gc->distcls[cls];
    if(cls==10){
        int dy=dist/w, dx=dist%w;
        if(dx>w/2){ dx-=w; dy+=1; }
        int zz=dx>=0?dx*2:-dx*2-1;
        c+=hyb_cost(gc->distdy,gc->a_dy,dy)+hyb_cost(gc->distdx,gc->a_dx,zz);
    }
    return c;
}
/* DP optimal parse; returns events */
static GEvent *g_parse(GPrep *g,GCosts *gc,size_t *nev_out){
    size_t n=g->n;
    float *dp=malloc(sizeof(float)*(n+1)*7);
    int32_t *choice=malloc(sizeof(int32_t)*n*7); /* type | len<<3 | cand<<24 */
    for(int p=0;p<7;p++) dp[n*7+p]=0;
    for(size_t ii=n;ii-- >0;){
        int gb=g->gb[ii];
        /* best transition per token type, excluding toktype cost */
        float tc[7]; int32_t tbc[7];
        tc[2]=g->lit_cost[ii]+dp[(ii+1)*7+2]; tbc[2]=2;
        tc[1]=1e30f; tbc[1]=1;
        if(g->cidx[ii]>=0) tc[1]=gc->cacheidx[g->cidx[ii]]+dp[(ii+1)*7+1];
        tc[3]=1e30f; tbc[3]=3;
        if(g->mtf[ii]>=0&&g->mtf[ii]<g_mtf_size)
            tc[3]=gc->mtfidx[g->mtf[ii]]+dp[(ii+1)*7+3];
        tc[0]=1e30f; tbc[0]=0;
        for(int k=0;k<3;k++){
            int ml=g->cand_len[ii*3+k], dist=g->cand_dist[ii*3+k];
            if(ml<2) continue;
            int cls=g_dist_class(dist,g->w);
            float base=g_dist_cost(gc,dist,g->w);
            float *ltab=cls<10?gc->len_near:gc->len_far;
            int lim=ml<48?ml:48;
            for(int L=2;L<=lim;L++){
                float c=base+hyb_cost(ltab,gc->a_len,L-1)+dp[(ii+L)*7+0];
                if(c<tc[0]){tc[0]=c;tbc[0]=0|(L<<3)|(k<<24);}
            }
            if(ml>48){
                static const int steps[]={56,64,80,96,128,160,192,256,320,384,512,640,768,1024,1536,2048,3072,4096,6144};
                for(int q=0;q<19;q++){ int L=steps[q]; if(L>=ml) break;
                    float c=base+hyb_cost(ltab,gc->a_len,L-1)+dp[(ii+L)*7+0];
                    if(c<tc[0]){tc[0]=c;tbc[0]=0|(L<<3)|(k<<24);}
                }
                int Ls[3]={ml,ml-1,ml-2};
                for(int q=0;q<3;q++){ int L=Ls[q];
                    float c=base+hyb_cost(ltab,gc->a_len,L-1)+dp[(ii+L)*7+0];
                    if(c<tc[0]){tc[0]=c;tbc[0]=0|(L<<3)|(k<<24);}
                }
            }
        }
        tc[4]=1e30f; tbc[4]=4;
        if(g_allow_copy) for(int k=0;k<4;k++){
            int dist=k<2?g->cand_dist[ii*3+k]:g->copy_dist[k];
            if(dist<1||(size_t)dist>ii) continue;
            int cls=g_dist_class(dist,g->w);
            float base=g_dist_cost(gc,dist,g->w);
            float *ltab=cls<10?gc->len_near:gc->len_far;
            float *pref=&g->copy_prefix[k*(n+1)];
            size_t maxL=n-ii; if(maxL>64)maxL=64;
            for(size_t L=1;L<=maxL;L++){
                float c=base+hyb_cost(ltab,gc->a_len,(int)L-1)
                        +(pref[ii+L]-pref[ii])+dp[(ii+L)*7+4];
                if(c<tc[4]){tc[4]=c;tbc[4]=4|((int)L<<3)|(k<<24);}
            }
        }
        tc[5]=1e30f; tbc[5]=5; tc[6]=1e30f; tbc[6]=6;
        {
            int x=(int)(ii%g->w), y=(int)(ii/g->w);
            int rowrem=g->w-x;
            for(int k=0;k<2;k++){
                int valid = k==0 ? (2*x>g->w-1) : (2*y>g->h-1);
                if(!valid) continue;
                float *pref=&g->sym_prefix[k*(n+1)];
                int maxL=rowrem<64?rowrem:64;
                for(int L=1;L<=maxL;L++){
                    float c=hyb_cost(gc->len_near,gc->a_len,L-1)
                            +(pref[ii+L]-pref[ii])+dp[(ii+L)*7+5+k];
                    if(c<tc[5+k]){tc[5+k]=c;tbc[5+k]=(5+k)|(L<<3);}
                }
            }
        }
        for(int prev=0;prev<7;prev++){
            float *tok=gc->tok[prev*4+gb];
            float best=tok[2]+tc[2]; int32_t bc=tbc[2];
            for(int t=0;t<7;t++){
                if(t==2) continue;
                float c=tok[t]+tc[t];
                if(c<best){best=c;bc=tbc[t];}
            }
            dp[ii*7+prev]=best;
            choice[ii*7+prev]=bc;
        }
    }
    GEvent *ev=malloc(sizeof(GEvent)*(n+1)); size_t nev=0;
    size_t i=0; int prev=2;
    while(i<n){
        int32_t bc=choice[i*7+prev];
        int type=bc&7;
        ev[nev].type=(uint8_t)type; ev[nev].len=1; ev[nev].dist=0; ev[nev].cidx=0;
        if(type==0){
            int L=(bc>>3)&0x1FFFFF, k=(bc>>24)&3;
            ev[nev].len=L; ev[nev].dist=g->cand_dist[i*3+k];
            i+=L;
        } else if(type==4){
            int L=(bc>>3)&0x1FFFFF, k=(bc>>24)&3;
            ev[nev].len=L; ev[nev].cidx=k;
            ev[nev].dist=k<2?g->cand_dist[i*3+k]:g->copy_dist[k];
            i+=L;
        } else if(type==5||type==6){
            int L=(bc>>3)&0x1FFFFF;
            ev[nev].len=L; i+=L;
        } else if(type==1){ ev[nev].cidx=g->cidx[i]; i++; }
        else if(type==3){ ev[nev].cidx=g->mtf[i]; i++; }
        else i++;
        nev++; prev=type;
    }
    free(dp); free(choice);
    *nev_out=nev;
    return ev;
}
static void g_free_costs(AnsCosts *ac){
    if(!ac) return;
    free(ac->assign); free(ac->res_cost);
    for(int i=0;i<ac->nsmall;i++) free(ac->small_cost[i]);
    free(ac->small_cost); free(ac->small_alpha);
}
static uint8_t *g_encode_variant(uint32_t *px,int w,int h,int max_iter,size_t *out_len){
    if(getenv("HP_COPYSEP")) g_copy_sep=atoi(getenv("HP_COPYSEP"));
    if(getenv("HP_BUCKET8")) g_nbucket=8;
    if(g_allow_copy<0) g_allow_copy=getenv("HP_COPY")?1:0;
    double t0=now_s();
    GPrep g; g_prep(&g,px,w,h);
    if(getenv("HP_TIMING")) fprintf(stderr,"prep %.2f\n",now_s()-t0);
    g.leaf=NULL;
    g_tree=(g_tree_want||getenv("HP_TREE"))?1:0;
    if(g_tree) g_tree_learn(&g);
    uint8_t *best=NULL; size_t best_len=0;
    AnsCosts ac; int have_ac=0;
    size_t prev_len=0;
    for(int iter=0;iter<max_iter;iter++){
        GCosts gc;
        g_costs_from(&g,have_ac?&ac:NULL,&gc);
        double tp=now_s();
        size_t nev; GEvent *ev=g_parse(&g,&gc,&nev);
        if(getenv("HP_TIMING")) fprintf(stderr,"parse %.2f\n",now_s()-tp);
        if(have_ac){ g_free_costs(&ac); have_ac=0; }
        size_t len;
        uint8_t *payload=g_build(&g,ev,nev,8,&len,&ac); have_ac=1;
        if(getenv("HP_DEBUG")){
            long tc[7]={0};
            for(size_t e2=0;e2<nev;e2++) tc[ev[e2].type]++;
            fprintf(stderr,"  G xf=%d pred=%d mtf=%d iter%d nev=%zu match=%ld cache=%ld lit=%ld mtf=%ld copy=%ld sym=%ld+%ld len=%zu\n",
                    g_xform,g_pred,g_mtf_size,iter,nev,tc[0],tc[1],tc[2],tc[3],tc[4],tc[5],tc[6],len);
        }
        if(!best||len<best_len){ free(best); best=payload; best_len=len;
            if(getenv("HP_TRACE_EVENTS")){
                size_t p2=0;
                for(size_t e2=0;e2<nev;e2++){
                    fprintf(stderr,"EV xf%d pred%d mtf%d len%zu %zu pos%zu type%d elen%d dist%d cidx%d\n",
                        g_xform,g_pred,g_mtf_size,len,e2,p2,ev[e2].type,ev[e2].len,ev[e2].dist,ev[e2].cidx);
                    p2+= ev[e2].type==0||ev[e2].type==4?ev[e2].len:1;
                }
            }
        }
        else free(payload);
        free(ev);
        if(prev_len && len>prev_len*0.9995) { prev_len=len; break; }
        prev_len=len;
    }
    if(max_iter>1&&!getenv("HP_NOSWEEP")){
        GCosts gc; g_costs_from(&g,&ac,&gc);
        size_t nev; GEvent *ev=g_parse(&g,&gc,&nev);
        size_t len; uint8_t *payload=g_build(&g,ev,nev,0,&len,NULL);
        if(getenv("HP_TRACE_EVENTS")){
            size_t p2=0;
            for(size_t e2=0;e2<nev;e2++){
                fprintf(stderr,"EVSWEEP xf%d pred%d mtf%d len%zu %zu pos%zu type%d elen%d dist%d cidx%d\n",
                    g_xform,g_pred,g_mtf_size,len,e2,p2,ev[e2].type,ev[e2].len,ev[e2].dist,ev[e2].cidx);
                p2+= ev[e2].type==0||ev[e2].type==4?ev[e2].len:1;
            }
        }
        if(len<best_len){ free(best); best=payload; best_len=len; }
        else free(payload);
        free(ev);
    }
    if(have_ac) g_free_costs(&ac);
    for(int c=0;c<NCH;c++) free(g.planes[c]);
    free(g.m); free(g.ctx); free(g.gb); free(g.lit_cost); free(g.m_copy); free(g.copy_prefix); free(g.leaf); free(g.m_sym); free(g.sym_prefix);
    *out_len=best_len;
    return best;
}
static uint8_t *g_encode(uint32_t *px,int w,int h,size_t *out_len){
    static int bands_env_read=0;
    if(!bands_env_read){ bands_env_read=1;
        if(getenv("HP_BANDS")) g_bands=atoi(getenv("HP_BANDS")); }
    if(g_bands>1){
        int nb=g_bands; g_bands=0; g_g_banded=1;
        size_t cap=1+(size_t)nb*6+ (size_t)w*h*2, op=0;
        uint8_t *out=malloc(cap);
        out[op++]=(uint8_t)nb;
        int y0=0;
        for(int bnd=0;bnd<nb;bnd++){
            int rows=(h-y0)/(nb-bnd);
            size_t blen; uint8_t *bp=g_encode(px+(size_t)y0*w,w,rows,&blen);
            if(op+6+blen>cap){ cap=(op+6+blen)*2; out=realloc(out,cap); }
            out[op++]=rows&0xFF; out[op++]=(rows>>8)&0xFF;
            uint32_t bl32=(uint32_t)blen; memcpy(out+op,&bl32,4); op+=4;
            memcpy(out+op,bp,blen); op+=blen; free(bp);
            y0+=rows;
        }
        g_bands=nb;
        *out_len=op;
        return out;
    }
    g_shared_cidx=NULL; g_shared_mtf=NULL; g_shared_cl=NULL; g_shared_cd=NULL;
    g_file_v7=0;
    if(g_g_cheap==2){
        /* Medium search for large photos: rank cheap variants, refine the winner, keep WP. */
        typedef struct { int xf,pred; size_t len; } Var;
        Var bestv={0,0,(size_t)-1};
        static const int rank_preds[4]={0,1,2,5};
        for(int xf=0;xf<3;xf++) for(int pi=0;pi<4;pi++){
            g_xform=xf; g_pred=rank_preds[pi]; g_mtf_size=64;
            size_t len; uint8_t *p=g_encode_variant(px,w,h,1,&len); free(p);
            if(len<bestv.len){ bestv.xf=xf; bestv.pred=rank_preds[pi]; bestv.len=len; }
        }
        g_xform=bestv.xf; g_pred=bestv.pred; g_mtf_size=128;
        size_t best_len=0; uint8_t *best=g_encode_variant(px,w,h,4,&best_len);
        for(int xf=0;xf<3;xf++){
            g_xform=xf; g_pred=18; g_mtf_size=128;
            size_t len; uint8_t *p=g_encode_variant(px,w,h,4,&len);
            if(len<best_len){ free(best); best=p; best_len=len; g_file_v7=1; }
            else free(p);
        }
        g_pred=0; g_xform=0;
        *out_len=best_len;
        return best;
    }
    if(getenv("HP_GONLY") || g_g_cheap){
        int iters=g_g_cheap?4:(getenv("HP_ITER")?atoi(getenv("HP_ITER")):8);
        g_xform=0; g_pred=0; g_mtf_size=128;
        uint8_t *p=g_encode_variant(px,w,h,iters,out_len);
        g_file_v7=0;
        g_xform=0; g_pred=18; g_mtf_size=128;
        size_t len18; uint8_t *p18=g_encode_variant(px,w,h,iters,&len18);
        if(len18<*out_len){ free(p); p=p18; *out_len=len18; g_file_v7=1; }
        else free(p18);
        free(g_shared_cidx); free(g_shared_cidx11); g_shared_cidx11=NULL; free(g_shared_mtf); free(g_shared_cl); free(g_shared_cd);
        g_shared_cidx=NULL; g_pred=0; g_xform=0;
        return p;
    }
    /* rank xform x pred variants with 1 DP iteration, refine top 3 */
    typedef struct { int xf,pred; size_t len; } Var;
    Var vars[24]; int nv=0;
    int saved_mtf=g_mtf_size;
    static const int rank_preds[7]={0,1,2,3,4,5,17};
    for(int xf=0;xf<3;xf++) for(int pi=0;pi<7;pi++){ int pred=rank_preds[pi];
        g_xform=xf; g_pred=pred; g_mtf_size=64;
        size_t len; uint8_t *p=g_encode_variant(px,w,h,1,&len); free(p);
        vars[nv].xf=xf; vars[nv].pred=pred; vars[nv].len=len; nv++;
        if(getenv("HP_DEBUG")) fprintf(stderr,"  G variant xf=%d pred=%d 1iter=%zu\n",xf,pred,len);
    }
    for(int i=0;i<nv;i++) for(int j=i+1;j<nv;j++)
        if(vars[j].len<vars[i].len){ Var t=vars[i]; vars[i]=vars[j]; vars[j]=t; }
    uint8_t *best=NULL; size_t best_len=0;
    for(int i=0;i<3&&i<nv;i++){
        for(int mt=0;mt<2;mt++) for(int tp=0;tp<2;tp++)
        for(int cb=0;cb<(tp?2:1);cb++)
        for(int tr=0;tr<((tp&&mt)?2:1);tr++){
            g_xform=vars[i].xf; g_pred=vars[i].pred;
            g_mtf_size=mt?128:64;
            g_tilepred_want=(vars[i].pred==18)?0:tp;
            g_cache_bits=cb?11:10;
            g_tree_want=tr;
            size_t len; uint8_t *p=g_encode_variant(px,w,h,16,&len);
            if(!best||len<best_len){ free(best); best=p; best_len=len; g_file_v7=(g_pred==18); }
            else free(p);
        }
    }
    /* WP is an extra candidate: never displaces the previous top-3 refine set. */
    for(int xf=0;xf<3;xf++){
        g_xform=xf; g_pred=18; g_mtf_size=128; g_tilepred_want=0; g_cache_bits=10; g_tree_want=0;
        size_t len; uint8_t *p=g_encode_variant(px,w,h,8,&len);
        if(!best||len<best_len){ free(best); best=p; best_len=len; g_file_v7=1; }
        else free(p);
    }
    g_tilepred_want=0; g_cache_bits=10; g_tree_want=0;
    g_mtf_size=saved_mtf; g_pred=0; g_xform=0;
    free(g_shared_cidx); free(g_shared_cidx11); g_shared_cidx11=NULL; free(g_shared_mtf); free(g_shared_cl); free(g_shared_cd);
    g_shared_cidx=NULL;
    *out_len=best_len;
    return best;
}


static uint8_t *palette_encode(uint32_t *px,int w,int h,size_t *out_len){
    size_t n=(size_t)w*h;
    /* count uniques via open addressing */
    int cap=1024; uint32_t *keys=malloc(cap*4); int *cnt=calloc(cap,4);
    uint8_t *used=calloc(cap,1);
    int nuniq=0;
    for(size_t i=0;i<n;i++){
        uint32_t k=px[i]; int s2=(k*0x9E3779B1u)>>(32-10);
        while(used[s2]&&keys[s2]!=k) s2=(s2+1)&(cap-1);
        if(!used[s2]){ used[s2]=1; keys[s2]=k; nuniq++; if(nuniq>256){
            free(keys);free(cnt);free(used); return NULL; } }
        cnt[s2]++;
    }
    /* palette sorted by freq desc */
    uint32_t pal[256]; int pc[256]; int np=0;
    for(int i=0;i<cap;i++) if(used[i]){ pal[np]=keys[i]; pc[np]=cnt[i]; np++; }
    for(int i=0;i<np;i++) for(int j=i+1;j<np;j++)
        if(pc[j]>pc[i]){ int t=pc[i];pc[i]=pc[j];pc[j]=t;
                         uint32_t t2=pal[i];pal[i]=pal[j];pal[j]=t2; }
    uint8_t *idx=malloc(n);
    for(size_t i=0;i<n;i++){
        int s2=(px[i]*0x9E3779B1u)>>(32-10);
        while(keys[s2]!=px[i]) s2=(s2+1)&(cap-1);
        /* find palette position: linear (np small in practice) */
        int p=0; while(pal[p]!=px[i]) p++;
        idx[i]=(uint8_t)p;
    }
    free(keys);free(cnt);free(used);
    int nctx=32, alpha_res=36;
    int *res_cnt=calloc((size_t)nctx*alpha_res,sizeof(int));
    ASym *syms=malloc(sizeof(ASym)*(n+8)); size_t nsym=0;
    Extra *extras=malloc(sizeof(Extra)*(n+8)); size_t nextra=0;
    int prev_m=0;
    for(int y=0;y<h;y++) for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x;
        int a=x?idx[i-1]:0, b=y?idx[i-w]:0, c=(x&&y)?idx[i-w-1]:0;
        int ctx=(a==b?16:0)+(a==c?8:0)+err_bucket(prev_m/2)*2+(b==c?1:0);
        int res=(int)idx[i]-a;
        int m=res>=0?res*2:-res*2-1;
        prev_m=m;
        uint32_t ex; int nb; int t=hyb_token(m,&ex,&nb);
        syms[nsym].sym=t; syms[nsym].small=-1; syms[nsym].ctx=ctx; nsym++;
        res_cnt[ctx*alpha_res+t]++;
        if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
    }
    g_palette=1;
    int bk; uint8_t *out=ans_build_sweep(syms,nsym,res_cnt,nctx,alpha_res,NULL,0,
        extras,nextra,(uint8_t*)pal,(size_t)np*4,out_len,&bk);
    g_palette=0;
    free(idx); free(syms); free(extras); free(res_cnt);
    return out;
}
static int pal_med(int a,int b,int c){
    int mn=a<b?a:b, mx=a>b?a:b;
    if(c>=mx) return mn; if(c<=mn) return mx; return a+b-c;
}
static uint8_t *palette_encode_compact(uint32_t *px,int w,int h,size_t *out_len){
    size_t n=(size_t)w*h;
    int cap=1024; uint32_t *keys=malloc(cap*4); uint8_t *used=calloc(cap,1);
    uint32_t pal[256]; int np=0;
    for(size_t i=0;i<n;i++){
        uint32_t k=px[i]; int s2=(k*0x9E3779B1u)>>(32-10);
        while(used[s2]&&keys[s2]!=k) s2=(s2+1)&(cap-1);
        if(!used[s2]){
            if(np>=256){ free(keys); free(used); return NULL; }
            used[s2]=1; keys[s2]=k; pal[np++]=k;
        }
    }
    uint8_t *idx=malloc(n), *med=malloc(n);
    for(size_t i=0;i<n;i++){
        int s2=(px[i]*0x9E3779B1u)>>(32-10);
        while(keys[s2]!=px[i]) s2=(s2+1)&(cap-1);
        int p=0; while(pal[p]!=px[i]) p++;
        idx[i]=(uint8_t)p;
    }
    free(keys); free(used);
    for(int y=0;y<h;y++) for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x;
        int a=x?idx[i-1]:0, b=y?idx[i-w]:0, c=(x&&y)?idx[i-w-1]:0;
        med[i]=(uint8_t)((int)idx[i]-pal_med(a,b,c));
    }
    size_t zcap=ZSTD_compressBound(n);
    uint8_t *z0=malloc(zcap), *z1=malloc(zcap);
    size_t n0=ZSTD_compress(z0,zcap,idx,n,19);
    size_t n1=ZSTD_compress(z1,zcap,med,n,19);
    int method=0; uint8_t *z=z0; size_t zn=n0;
    if(!ZSTD_isError(n1) && (ZSTD_isError(n0) || n1<n0)){ method=1; z=z1; zn=n1; }
    if(ZSTD_isError(zn)){ free(idx); free(med); free(z0); free(z1); return NULL; }
    size_t total=2+(size_t)np*4+1+zn;
    uint8_t *out=malloc(total); size_t op=0;
    out[op++]=(uint8_t)np; out[op++]=(uint8_t)(np>>8);
    for(int i=0;i<np;i++){
        out[op++]=(uint8_t)(pal[i]&0xFF);
        out[op++]=(uint8_t)((pal[i]>>8)&0xFF);
        out[op++]=(uint8_t)((pal[i]>>16)&0xFF);
        out[op++]=(uint8_t)((pal[i]>>24)&0xFF);
    }
    out[op++]=(uint8_t)method;
    memcpy(out+op,z,zn);
    free(idx); free(med); free(z0); free(z1);
    *out_len=total;
    return out;
}
static int palette_decode_compact(const uint8_t *data,size_t len,uint32_t *px,int w,int h){
    if(len<4) return 1;
    int np=data[0]|(data[1]<<8);
    if(np<1||np>256) return 1;
    size_t need=2+(size_t)np*4+1;
    if(len<need) return 1;
    uint32_t pal[256];
    for(int i=0;i<np;i++){
        const uint8_t *q=data+2+i*4;
        pal[i]=(uint32_t)q[0]|((uint32_t)q[1]<<8)|((uint32_t)q[2]<<16)|((uint32_t)q[3]<<24);
    }
    int method=data[need-1];
    if(method>1) return 1;
    size_t n=(size_t)w*h;
    unsigned long long rlen=ZSTD_getFrameContentSize(data+need,len-need);
    if(rlen!=n) return 1;
    uint8_t *buf=malloc(n);
    if(ZSTD_isError(ZSTD_decompress(buf,n,data+need,len-need))){ free(buf); return 1; }
    if(method==0){
        for(size_t i=0;i<n;i++){ if(buf[i]>=np){ free(buf); return 1; } px[i]=pal[buf[i]]; }
    } else {
        uint8_t *idx=malloc(n);
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int a=x?idx[i-1]:0, b=y?idx[i-w]:0, c=(x&&y)?idx[i-w-1]:0;
            int v=pal_med(a,b,c)+(int8_t)buf[i];
            if(v<0||v>=np){ free(buf); free(idx); return 1; }
            idx[i]=(uint8_t)v; px[i]=pal[idx[i]];
        }
        free(idx);
    }
    free(buf);
    return 0;
}
static int decode_g(const uint8_t *data,size_t len,uint32_t *px,int16_t **planes,int w,int h){
    size_t n=(size_t)w*h;
    AnsPayload ap;
    if(!ans_parse(data,len,&ap)) return 1;
    if(g_palette){
        RDec rd; rans_dec_init(&rd,ap.ans,ap.ans_len);
        BitRd br={ap.extra,0,ap.extra_len,0};
        uint8_t *idx=malloc(n);
        int prev_m=0;
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int a=x?idx[i-1]:0, b=y?idx[i-w]:0, c=(x&&y)?idx[i-w-1]:0;
            int ctx=(a==b?16:0)+(a==c?8:0)+err_bucket(prev_m/2)*2+(b==c?1:0);
            int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctx]]);
            int m=hyb_decode(t,&br);
            prev_m=m;
            int res=(m%2==0)?m/2:-(m/2)-1;
            idx[i]=(uint8_t)(a+res);
            if((size_t)idx[i]*4+4>ap.cache_len){ free(idx); return 1; }
            memcpy(&px[i],ap.cache+(size_t)idx[i]*4,4);
        }
        free(idx);
        return (rd.err||br.err)?1:0;
    }
    int twp=(w+TILEP-1)/TILEP;
    const uint8_t *tile_base=ap.cache+(g_tree?2+((ap.cache[0]|(ap.cache[1]<<8))*8):0);
    if(g_adapter){
        const uint8_t *q=ap.cache+ap.cache_len-32;
        for(int ch=0;ch<4;ch++){
            for(int r=0;r<6;r++) g_adapter_w[ch][r]=(int8_t)q[ch*8+r];
            g_adapter_w[ch][6]=(int16_t)(q[ch*8+6]|(q[ch*8+7]<<8));
        }
    }
    #define PRED_AT(xx,yy,cc) (g_tilepred?tile_base[g_tilepred_ch?(((yy)/TILEP)*twp+((xx)/TILEP))*4+(cc):((yy)/TILEP)*twp+((xx)/TILEP)]:g_pred)
    if(g_pred==18 && !g_tilepred) wp_begin(w);
    if(getenv("HP_TRACE_HIST"))
        fprintf(stderr,"DHIST Kc=%d lennear alpha%d f47=%d f31=%d f3=%d cum47=%d\n",
            ap.Kc,ap.hists[ap.Kc+20].alpha,ap.hists[ap.Kc+20].freq[47],
            ap.hists[ap.Kc+20].freq[31],ap.hists[ap.Kc+20].freq[3],ap.hists[ap.Kc+20].cum[47]);
    if(getenv("HP_TRACE_BLOB")){
        unsigned long long hh=1469598103934665603ull;
        for(size_t q=0;q<ap.ans_len;q++){ hh^=ap.ans[q]; hh*=1099511628211ull; }
        unsigned long long he=1469598103934665603ull;
        for(size_t q=0;q<ap.extra_len;q++){ he^=ap.extra[q]; he*=1099511628211ull; }
        fprintf(stderr,"DANS len=%zu hash=%llx extra_len=%zu ehash=%llx\n",ap.ans_len,hh,ap.extra_len,he);
    }
    RDec rd; rans_dec_init(&rd,ap.ans,ap.ans_len);
    BitRd br={ap.extra,0,ap.extra_len,0};
    memset(color_cache,0,sizeof(color_cache));
    g_init_near(w);
    uint32_t mtf[256]; int mtf_n=0;
    int prev_tok=2, prev_m[4]={0,0,0,0};
    size_t i=0; long evn=0;
    while(i<n){
        size_t i0=i;
        int x=(int)(i%w), y=(int)(i/w);
        /* gradient bucket from Y neighbors */
        int16_t *ply=planes[1];
        int ay=x?ply[i-1]:0, by=y?ply[i-w]:0, cy=(x&&y)?ply[i-w-1]:0,
            dy2=(y&&x+1<w)?ply[i-w+1]:by;
        int g1=abs(dy2-by),g2=abs(by-cy),g3=abs(cy-ay);
        int gm=g1>g2?(g1>g3?g1:g3):(g2>g3?g2:g3);
        int gb=gm<=2?0:gm<=8?1:gm<=32?2:3;
        int tok=rans_dec_sym(&rd,&ap.hists[ap.Kc+prev_tok*4+gb]);
        if(getenv("HP_TRACE")&&evn<400) fprintf(stderr,"DEC %ld pos%zu tok%d\n",evn,i,tok);
        evn++;
        int step=1;
        if(tok==0){
            int cls=rans_dec_sym(&rd,&ap.hists[ap.Kc+30]);
            int lh=cls<10?28:29;
            int ltok=rans_dec_sym(&rd,&ap.hists[ap.Kc+lh]);
            int mlen=hyb_decode(ltok,&br)+1;
            int dist;
            if(getenv("HP_TRACE")&&evn<400) fprintf(stderr,"  match cls%d ltok%d len%d histalpha%d\n",cls,ltok,mlen,ap.hists[ap.Kc+lh].alpha);
            if(cls<10) dist=g_near_dists[cls];
            else{
                int dy=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+31]),&br);
                int zz=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+32]),&br);
                int dx=(zz%2==0)?zz/2:-(zz/2)-1;
                dist=dy*w+dx;
            }
            if(dist<1 || (size_t)dist>i || mlen<1 || (size_t)mlen>n-i) return 1;
            for(int k=0;k<mlen;k++){
                px[i]=px[i-dist];
                px_to_planes_x(px[i],planes,i,g_xform);
                if(g_wp_on){
                    int jx=(int)(i%w), jy=(int)(i/w);
                    wp_prepare_pixel(jx,jy,planes,w);
                    wp_commit_pixel(jx,jy,planes);
                }
                color_cache[cache_idx_of(px[i])]=px[i];
                int mi=-1;
                for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
                if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
                else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                     memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                     if(mtf_n<g_mtf_size)mtf_n++;}
                i++;
            }
            step=0;
        } else if(tok==1){
            int cidx=rans_dec_sym(&rd,&ap.hists[ap.Kc+33]);
            px[i]=color_cache[cidx];
            px_to_planes_x(px[i],planes,i,g_xform);
            if(g_wp_on){ wp_prepare_pixel(x,y,planes,w); wp_commit_pixel(x,y,planes); }
        } else if(tok==3){
            int mi=rans_dec_sym(&rd,&ap.hists[ap.Kc+34]);
            px[i]=mtf[mi];
            px_to_planes_x(px[i],planes,i,g_xform);
            if(g_wp_on){ wp_prepare_pixel(x,y,planes,w); wp_commit_pixel(x,y,planes); }
        } else if(tok==5||tok==6){
            int mlen=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+28]),&br)+1;
            for(int k=0;k<mlen;k++){
                int jx=(int)(i%w), jy=(int)(i/w);
                size_t src = tok==5 ? (size_t)jy*w+(w-1-jx)
                                    : (size_t)(h-1-jy)*w+jx;
                int16_t *tmp[NCH]; int16_t tmpbuf[4];
                for(int ch=0;ch<NCH;ch++) tmp[ch]=&tmpbuf[ch];
                px_to_planes_x(px[src],tmp,0,g_xform);
                int ms[4]; int lit_m1=0;
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=jx?pl[i-1]:0, b=jy?pl[i-w]:0, c=(jx&&jy)?pl[i-w-1]:0,
                        dd=(jy&&jx+1<w)?pl[i-w+1]:b;
                int sign, ctx=context_of(a,b,c,dd,&sign);
                if(PRED_AT(jx,jy,ch)==18) sign=1;
                int bucket=ch<2?err_bucket_g(prev_m[ch]/2):err_bucket_g(lit_m1/2);
                int ctxe;
                if(g_tree){
                    int16_t *ply2=planes[1];
                    int ay2=jx?ply2[i-1]:0, by2=jy?ply2[i-w]:0,
                        cy2=(jx&&jy)?ply2[i-w-1]:0,
                        dy3=(jy&&jx+1<w)?ply2[i-w+1]:by2;
                    int gg1=abs(dy3-by2),gg2=abs(by2-cy2),gg3=abs(cy2-ay2);
                    int gmm=gg1>gg2?(gg1>gg3?gg1:gg3):(gg2>gg3?gg2:gg3);
                    int gb2=gmm<=2?0:gmm<=8?1:gmm<=32?2:3;
                    int pr[TREE_NPROP]={ch,ctx/81,(ctx/9)%9,ctx%9,bucket,gb2,
                        PRED_AT(jx,jy,ch),
                        ((ch==0?(jx?planes[0][i-1]:0):planes[0][i])>>6)&3};
                    ctxe=tree_leaf_dec(ap.cache,pr);
                } else ctxe=(ch*NCTX+ctx)*g_nbucket+bucket;
                int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]]);
                int m=hyb_decode(t,&br);
                ms[ch]=m;
                int res=(m%2==0)?m/2:-(m/2)-1;
                pl[i]=tmpbuf[ch]+res;
                if(ch==1){
                    int e2=jy>1?pl[i-2*w]:b, f2=jx>1?pl[i-2]:a;
                    int lres=(pl[i]-pred_at_xy(PRED_AT(jx,jy,ch),ch,jx,jy,pl,w,a,b,c,dd,e2,f2))*sign;
                    lit_m1=lres>=0?lres*2:-lres*2-1;
                }
            }
            px[i]=planes_to_px_x(planes,i,g_xform);
                if(g_wp_on){ wp_prepare_pixel(jx,jy,planes,w); wp_commit_pixel(jx,jy,planes); }
                color_cache[cache_idx_of(px[i])]=px[i];
                int mi=-1;
                for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
                if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
                else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                     memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                     if(mtf_n<g_mtf_size)mtf_n++;}
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=jx?pl[i-1]:0, b=jy?pl[i-w]:0, c=(jx&&jy)?pl[i-w-1]:0,
                        dd=(jy&&jx+1<w)?pl[i-w+1]:b;
                    int sign; context_of(a,b,c,dd,&sign);
                    if(PRED_AT(jx,jy,ch)==18) sign=1;
                    int e2=jy>1?pl[i-2*w]:b, f2=jx>1?pl[i-2]:a;
                    int res=(pl[i]-pred_at_xy(PRED_AT(jx,jy,ch),ch,jx,jy,pl,w,a,b,c,dd,e2,f2))*sign;
                    prev_m[ch]=res>=0?res*2:-res*2-1;
                }
                i++;
            }
            step=0;
        } else if(tok==4){
            int cls=rans_dec_sym(&rd,&ap.hists[ap.Kc+30]);
            int lh=cls<10?28:29;
            int mlen=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+lh]),&br)+1;
            int dist;
            if(cls<10) dist=g_near_dists[cls];
            else{
                int dy=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+31]),&br);
                int zz=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+32]),&br);
                int dx=(zz%2==0)?zz/2:-(zz/2)-1;
                dist=dy*w+dx;
            }
            if(dist<1 || (size_t)dist>i || mlen<1 || (size_t)mlen>n-i) return 1;
            for(int k=0;k<mlen;k++){
                int jx=(int)(i%w), jy=(int)(i/w);
                int16_t *tmp[NCH]; int16_t tmpbuf[4];
                for(int ch=0;ch<NCH;ch++) tmp[ch]=&tmpbuf[ch];
                px_to_planes_x(px[i-dist],tmp,0,g_xform);
                int ms[4]; int lit_m1=0;
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=jx?pl[i-1]:0, b=jy?pl[i-w]:0, c=(jx&&jy)?pl[i-w-1]:0,
                        dd=(jy&&jx+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,dd,&sign);
                    if(PRED_AT(jx,jy,ch)==18) sign=1;
                    int bucket=ch<2?err_bucket_g(prev_m[ch]/2):err_bucket_g(lit_m1/2);
                    int ctxe;
                    if(g_tree){
                        int16_t *ply2=planes[1];
                        int ay2=jx?ply2[i-1]:0, by2=jy?ply2[i-w]:0,
                            cy2=(jx&&jy)?ply2[i-w-1]:0,
                            dy3=(jy&&jx+1<w)?ply2[i-w+1]:by2;
                        int gg1=abs(dy3-by2),gg2=abs(by2-cy2),gg3=abs(cy2-ay2);
                        int gmm=gg1>gg2?(gg1>gg3?gg1:gg3):(gg2>gg3?gg2:gg3);
                        int gb2=gmm<=2?0:gmm<=8?1:gmm<=32?2:3;
                        int pr[TREE_NPROP]={ch,ctx/81,(ctx/9)%9,ctx%9,bucket,gb2,
                            PRED_AT(jx,jy,ch),
                            ((ch==0?(jx?planes[0][i-1]:0):planes[0][i])>>6)&3};
                        ctxe=tree_leaf_dec(ap.cache,pr);
                    } else ctxe=(ch*NCTX+ctx)*g_nbucket+bucket+(g_copy_sep?ap.nctx/2:0);
                    int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]]);
                    int m=hyb_decode(t,&br);
                    ms[ch]=m;
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    pl[i]=tmpbuf[ch]+res;
                    if(ch==1){
                        int e2=jy>1?pl[i-2*w]:b, f2=jx>1?pl[i-2]:a;
                        int lres=(pl[i]-pred_at_xy(PRED_AT(jx,jy,ch),ch,jx,jy,pl,w,a,b,c,dd,e2,f2))*sign;
                        lit_m1=lres>=0?lres*2:-lres*2-1;
                    }
                }
                px[i]=planes_to_px_x(planes,i,g_xform);
                if(g_wp_on){ wp_prepare_pixel(jx,jy,planes,w); wp_commit_pixel(jx,jy,planes); }
                color_cache[cache_idx_of(px[i])]=px[i];
                int mi=-1;
                for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
                if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
                else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                     memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                     if(mtf_n<g_mtf_size)mtf_n++;}
                /* prev_m for next pixel */
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=jx?pl[i-1]:0, b=jy?pl[i-w]:0, c=(jx&&jy)?pl[i-w-1]:0,
                        dd=(jy&&jx+1<w)?pl[i-w+1]:b;
                    int sign; context_of(a,b,c,dd,&sign);
                    if(PRED_AT(jx,jy,ch)==18) sign=1;
                    int e2=jy>1?pl[i-2*w]:b, f2=jx>1?pl[i-2]:a;
                    int res=(pl[i]-pred_at_xy(PRED_AT(jx,jy,ch),ch,jx,jy,pl,w,a,b,c,dd,e2,f2))*sign;
                    prev_m[ch]=res>=0?res*2:-res*2-1;
                }
                i++;
            }
            step=0;
        } else {
            int ms[4];
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                    dd=(y&&x+1<w)?pl[i-w+1]:b;
                int sign, ctx=context_of(a,b,c,dd,&sign);
                if(PRED_AT(x,y,ch)==18) sign=1;
                int bucket=ch<2?err_bucket_g(prev_m[ch]/2):err_bucket_g(ms[1]/2);
                int ctxe;
                if(g_tree){
                    int pr[TREE_NPROP]={ch,ctx/81,(ctx/9)%9,ctx%9,bucket,gb,
                        PRED_AT(x,y,ch),
                        ((ch==0?(x?planes[0][i-1]:0):planes[0][i])>>6)&3};
                    ctxe=tree_leaf_dec(ap.cache,pr);
                } else ctxe=(ch*NCTX+ctx)*g_nbucket+bucket;
                int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]]);
                int m=hyb_decode(t,&br);
                ms[ch]=m;
                int res=(m%2==0)?m/2:-(m/2)-1;
                int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
                pl[i]=pred_at_xy(PRED_AT(x,y,ch),ch,x,y,pl,w,a,b,c,dd,e2,f2)+res*sign;
            }
            px[i]=planes_to_px_x(planes,i,g_xform);
            if(g_wp_on){ wp_prepare_pixel(x,y,planes,w); wp_commit_pixel(x,y,planes); }
        }
        if(step){
            color_cache[cache_idx_of(px[i])]=px[i];
            int mi=-1;
            for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
            if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
            else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                 memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                 if(mtf_n<g_mtf_size)mtf_n++;}
            i++;
        }
        /* prev_m = residuals of last decoded pixel */
        {
            size_t j=i-1; int jx=(int)(j%w), jy=(int)(j/w);
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                int a=jx?pl[j-1]:0, b=jy?pl[j-w]:0, c=(jx&&jy)?pl[j-w-1]:0,
                    dd=(jy&&jx+1<w)?pl[j-w+1]:b;
                int sign; context_of(a,b,c,dd,&sign);
                if(PRED_AT(jx,jy,ch)==18) sign=1;
                int e2=jy>1?pl[j-2*w]:b, f2=jx>1?pl[j-2]:a;
                int res=(pl[j]-pred_at_xy(PRED_AT(jx,jy,ch),ch,jx,jy,pl,w,a,b,c,dd,e2,f2))*sign;
                prev_m[ch]=res>=0?res*2:-res*2-1;
            }
        }
        prev_tok=tok;
        if(rd.err||br.err) return 1;
    }
    if(g_wp_on) wp_free_all();
    if(rd.err||br.err||i!=n) return 1;
    return 0;
}

/* stored-RGB fallback: constant alpha, output <= n*3+10 */
static int const_alpha(const uint32_t*px,size_t n){
  uint32_t a=px[0]>>24;
  for(size_t i=1;i<n;i++) if((px[i]>>24)!=a) return -1;
  return (int)a;
}
static void write_stored_rgb(const uint32_t*px,size_t n,int w,int h,int alpha){
  uint8_t hdr[9]={'H','P','6',0,(uint8_t)w,(uint8_t)(w>>8),(uint8_t)h,(uint8_t)(h>>8),
                  (uint8_t)(1|(1<<3))};
  fwrite(hdr,1,9,stdout); fputc(alpha,stdout);
  const uint8_t*b=(const uint8_t*)px;
  for(size_t i=0;i<n;i++) fwrite(b+i*4,1,3,stdout);
}

/* ---------- Mode D / D+ : per-tile spatial predictors, adaptive binary
   arithmetic, gradient contexts. Original D (cfg all-default, no cfg
   header, hdr[3]=0) is byte-identical to pre-merge Mode D. D+ configs
   carry a 16-byte cfg at the payload head, signaled by hdr[3]=1, in the
   work-cjxl layout: xf,tile,predset,adapt,ctxmask,interleave,bias,score,
   bonus2,wgt,pbits,qmode,ctx2,0,0,0 (tile=16, predset=0, interleave=0,
   bias=0, pbits=12 are the only supported values; unsupported cfgs are
   rejected on decode, never misdecoded).
   ctxmask: 2 alpha-bucket, 4 N-err, 16 tile-mode, 32 cross-channel err,
            64 alpha-pattern (cur/W/N alpha==0)
   ctx2:    2 signed prev-residual bucket, 4 signed cross-channel bucket
   score:   tile-predictor scoring 0=log2(1+r), 1, 2 (see d_choose_modes)
   bonus2:  mode-continuity bonus (cost -= bonus2/2 if mode matches the
            left or top tile's mode)
   qmode:   gradient quantizer table (6 = {0,1,4,10} fine quantizer)
   Built-in D+ configs, trial-encoded on every encode and mode-selected
   against original D and all other modes, so output is never larger
   than pre-merge holopress6 (same candidate set plus D+; the fast-tier
   tilepred argmin fix above is the one deliberate G change):
     alpha   xf=1(SG) adapt=4 ctx=84  score=2 bonus2=32 q=6 ctx2=0
     footage xf=1(SG) adapt=5 ctx=52  score=0 bonus2=96 q=6 ctx2=4
   Measured exact (work-cjxl/RESULTS.md): alpha-1 242,074, alpha-3
   306,201, footage-3 4,483,503. */
typedef struct { int xf,adapt,ctxmask,score,bonus2,qmode,ctx2; } DCfg;
static DCfg d_cfg_orig(void){ DCfg c={0,5,0,0,0,0,0}; return c; }
static int d_cfg_valid(DCfg*c){
    return c->xf>=0&&c->xf<=2 && c->adapt>=1&&c->adapt<=8 &&
           !(c->ctxmask&~118) && c->score>=0&&c->score<=2 &&
           c->bonus2>=0&&c->bonus2<=255 && c->qmode>=0&&c->qmode<=7 &&
           !(c->ctx2&~6);
}
static DCfg d_cfg_from_env(int*present){
    DCfg c=d_cfg_orig(); *present=0;
    struct { const char *n; int *p; } f[]={
        {"HP_DXF",&c.xf},{"HP_DADAPT",&c.adapt},{"HP_DCTX",&c.ctxmask},
        {"HP_DSCORE",&c.score},{"HP_DBONUS2",&c.bonus2},
        {"HP_DQ",&c.qmode},{"HP_DCTX2",&c.ctx2}};
    for(size_t i=0;i<sizeof(f)/sizeof(f[0]);i++)
        if(getenv(f[i].n)){ *f[i].p=atoi(getenv(f[i].n)); *present=1; }
    return c;
}
typedef struct {
    DCfg cfg; int w,h; size_t n;
    int16_t *planes[NCH];
    uint8_t *modes; int tw,th;
    uint16_t *probs; int nctx;
    uint16_t mode_prob[8][3];
    uint8_t *errmap[NCH]; int8_t *serrmap[NCH];
    int prev_err[NCH]; int prev_sres[NCH];
} DState;
static int d_nctx(DCfg*c){
    int n=729*((c->ctx2&6)?7:4);
    if(c->ctxmask&64)n*=8; else if(c->ctxmask&2)n*=4;
    if(c->ctxmask&4)n*=4;
    if(c->ctxmask&16)n*=8;
    return n;
}
static int d_ctx_index(DState*s,int ch,size_t i,int x,int y,int grad,int mode){
    DCfg*c=&s->cfg;
    int EB=(c->ctx2&6)?7:4;
    int eb;
    if(c->ctx2&6){ /* signed residual bucket, 7 values */
        int sr=(c->ctx2&4)&&ch>0 ? s->serrmap[ch==1?0:1][i] : s->prev_sres[ch];
        int mb=sr==0?0:(abs(sr)<=2?1:abs(sr)<=8?2:3);
        eb=3+(sr>0?mb:-mb);
    } else {
        int esrc=s->prev_err[ch];
        if((c->ctxmask&32)&&ch>0) esrc=s->errmap[ch==1?0:1][i];
        eb=err_bucket(esrc);
    }
    int ctx=grad*EB+eb;
    if(c->ctxmask&64){
        int aw=x?s->planes[0][i-1]:0, an=y?s->planes[0][i-s->w]:0;
        int ac=ch==0?((x&&y)?s->planes[0][i-s->w-1]:0):s->planes[0][i];
        ctx=ctx*8+((ac==0)?4:0)+((aw==0)?2:0)+((an==0)?1:0);
    } else if(c->ctxmask&2){
        int av=ch==0?(x?s->planes[0][i-1]:0):s->planes[0][i];
        ctx=ctx*4+alpha_bucket(av);
    }
    if(c->ctxmask&4){
        int ne=y?s->errmap[ch][i-s->w]:0;
        ctx=ctx*4+err_bucket(ne);
    }
    if(c->ctxmask&16) ctx=ctx*8+mode;
    return ctx;
}
static void d_state_init(DState*s,DCfg*cfg,int w,int h){
    memset(s,0,sizeof(*s)); s->cfg=*cfg; s->w=w; s->h=h; s->n=(size_t)w*h;
    s->tw=(w+TILE-1)/TILE; s->th=(h+TILE-1)/TILE;
    s->modes=malloc((size_t)NCH*s->tw*s->th);
    for(int ch=0;ch<NCH;ch++){ s->planes[ch]=calloc(s->n,2);
        s->errmap[ch]=calloc(s->n,1); s->serrmap[ch]=calloc(s->n,1); }
    s->nctx=d_nctx(cfg);
    size_t nprob=(size_t)NCH*s->nctx*NBIT;
    s->probs=malloc(nprob*2);
    if(!s->modes||!s->probs){ fprintf(stderr,"mode D alloc failed\n"); exit(1); }
    for(int ch=0;ch<NCH;ch++)
        if(!s->planes[ch]||!s->errmap[ch]||!s->serrmap[ch]){
            fprintf(stderr,"mode D alloc failed\n"); exit(1); }
    for(size_t i=0;i<nprob;i++) s->probs[i]=2048;
    for(int i=0;i<8;i++) for(int j=0;j<3;j++) s->mode_prob[i][j]=2048;
}
static void d_state_free(DState*s){
    for(int ch=0;ch<NCH;ch++){ free(s->planes[ch]); free(s->errmap[ch]);
        free(s->serrmap[ch]); }
    free(s->modes); free(s->probs);
}
static void enc_residualD2(Enc*e,uint16_t*P,int m){
    if(m==0){ enc_bit(e,&P[0],0); return; }
    enc_bit(e,&P[0],1);
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) enc_bit(e,&P[1+(i<10?i:10)],1);
    enc_bit(e,&P[1+(exp<10?exp:10)],0);
    for(int i=exp-1;i>=0;i--) enc_bit(e,&P[12+(i<11?i:11)],(m>>i)&1);
}
static int dec_residualD2(Dec*d,uint16_t*P){
    if(!dec_bit(d,&P[0])) return 0;
    int exp=0; while(dec_bit(d,&P[1+(exp<10?exp:10)])) exp++;
    int m=1<<exp;
    for(int i=exp-1;i>=0;i--) if(dec_bit(d,&P[12+(i<11?i:11)])) m|=1<<i;
    return m;
}
static void d_choose_modes(DState*s,Enc*ed,int ch){
    DCfg*c=&s->cfg;
    int16_t*pl=s->planes[ch];
    static double logtab[1024]; static int logtab_init=0;
    if(!logtab_init){ logtab_init=1;
        for(int q=0;q<1024;q++) logtab[q]=log2(1.0+q); }
    for(int ty=0;ty<s->th;ty++)for(int tx=0;tx<s->tw;tx++){
        double best=1e30; int bm=0;
        for(int mode=0;mode<8;mode++){
            double cost=0;
            for(int y=ty*TILE;y<s->h&&y<(ty+1)*TILE;y++)
            for(int x=tx*TILE;x<s->w&&x<(tx+1)*TILE;x++){
                size_t i=(size_t)y*s->w+x;
                int a=x?pl[i-1]:0,b=y?pl[i-s->w]:0,cc=(x&&y)?pl[i-s->w-1]:0,
                    d=(y&&x+1<s->w)?pl[i-s->w+1]:b;
                int r=abs(pl[i]-predict_mode(mode,a,b,cc,d));
                cost+= c->score==1 ? (r==0?0.25:1.0+logtab[r<511?2*r:1023])
                     : c->score==2 ? (r==0?0.0:0.5+logtab[r<1023?r:1023])
                                   : logtab[r<1023?r:1023];
            }
            if(c->bonus2){
                int lm=tx?s->modes[(ch*s->th+ty)*s->tw+tx-1]:-1;
                int tm=ty?s->modes[(ch*s->th+ty-1)*s->tw+tx]:-1;
                if(mode==lm||mode==tm) cost-=c->bonus2/2.0;
            }
            if(cost<best){best=cost;bm=mode;}
        }
        s->modes[(ch*s->th+ty)*s->tw+tx]=(uint8_t)bm;
        int ctxm=tx?s->modes[(ch*s->th+ty)*s->tw+tx-1]
                   :(ty?s->modes[(ch*s->th+ty-1)*s->tw+tx]:0);
        for(int b=2;b>=0;b--)
            enc_bit(ed,&s->mode_prob[ctxm][b],(bm>>b)&1);
    }
}
static void d_read_modes(DState*s,Dec*dd,int ch){
    for(int ty=0;ty<s->th;ty++)for(int tx=0;tx<s->tw;tx++){
        int ctxm=tx?s->modes[(ch*s->th+ty)*s->tw+tx-1]
                   :(ty?s->modes[(ch*s->th+ty-1)*s->tw+tx]:0);
        int bm=0;
        for(int b=2;b>=0;b--)
            if(dec_bit(dd,&s->mode_prob[ctxm][b])) bm|=1<<b;
        s->modes[(ch*s->th+ty)*s->tw+tx]=(uint8_t)bm;
    }
}
static void d_enc_sample(DState*s,Enc*ed,int ch,size_t i,int x,int y){
    int16_t*pl=s->planes[ch]; int w=s->w;
    int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
        d=(y&&x+1<w)?pl[i-w+1]:b;
    int sign,grad=context_of_q(a,b,cc,d,&sign,s->cfg.qmode);
    int mode=s->modes[(ch*s->th+y/TILE)*s->tw+x/TILE];
    int res=(pl[i]-predict_mode(mode,a,b,cc,d))*sign;
    int m=res>=0?res*2:-res*2-1;
    int ctx=d_ctx_index(s,ch,i,x,y,grad,mode);
    enc_residualD2(ed,&s->probs[((size_t)ch*s->nctx+ctx)*NBIT],m);
    s->errmap[ch][i]=(uint8_t)(abs(res)>255?255:abs(res));
    s->serrmap[ch][i]=(int8_t)(res>127?127:res<-127?-127:res);
    s->prev_err[ch]=abs(res); s->prev_sres[ch]=res;
}
static void d_dec_sample(DState*s,Dec*dd,int ch,size_t i,int x,int y){
    int16_t*pl=s->planes[ch]; int w=s->w;
    int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
        d=(y&&x+1<w)?pl[i-w+1]:b;
    int sign,grad=context_of_q(a,b,cc,d,&sign,s->cfg.qmode);
    int mode=s->modes[(ch*s->th+y/TILE)*s->tw+x/TILE];
    int ctx=d_ctx_index(s,ch,i,x,y,grad,mode);
    int m=dec_residualD2(dd,&s->probs[((size_t)ch*s->nctx+ctx)*NBIT]);
    int res=(m%2==0)?m/2:-(m/2)-1;
    pl[i]=(int16_t)(predict_mode(mode,a,b,cc,d)+res*sign);
    s->errmap[ch][i]=(uint8_t)(abs(res)>255?255:abs(res));
    s->serrmap[ch][i]=(int8_t)(res>127?127:res<-127?-127:res);
    s->prev_err[ch]=abs(res); s->prev_sres[ch]=res;
}
static uint8_t *d_encode_cfg(uint32_t*px,int w,int h,DCfg*cfg,int with_cfg,
                             size_t*out_len){
    DState s; d_state_init(&s,cfg,w,h);
    for(size_t i=0;i<s.n;i++) px_to_planes_x(px[i],s.planes,i,cfg->xf);
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    g_adapt_shift=cfg->adapt;
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);
        for(int y=0;y<h;y++)for(int x=0;x<w;x++)
            d_enc_sample(&s,&ed,ch,(size_t)y*w+x,x,y);
    }
    for(int k=0;k<5;k++) enc_shift(&ed);
    g_adapt_shift=5;
    d_state_free(&s);
    if(!with_cfg){ *out_len=ed.out_len; return ed.out; }
    uint8_t *out=malloc(ed.out_len+16);
    uint8_t cb[16]={(uint8_t)cfg->xf,TILE,0,(uint8_t)cfg->adapt,
        (uint8_t)cfg->ctxmask,0,0,(uint8_t)cfg->score,
        (uint8_t)cfg->bonus2,4,12,(uint8_t)cfg->qmode,
        (uint8_t)cfg->ctx2,0,0,0};
    memcpy(out,cb,16); memcpy(out+16,ed.out,ed.out_len);
    free(ed.out); *out_len=ed.out_len+16; return out;
}
static int decode_d(const uint8_t*data,size_t len,uint32_t*px,int w,int h,
                    DCfg*cfg){
    if(!d_cfg_valid(cfg)) return -1;
    DState s; d_state_init(&s,cfg,w,h);
    Dec dd; dec_init(&dd,data,len);
    g_adapt_shift=cfg->adapt;
    for(int ch=0;ch<NCH;ch++){
        d_read_modes(&s,&dd,ch);
        for(int y=0;y<h;y++)for(int x=0;x<w;x++)
            d_dec_sample(&s,&dd,ch,(size_t)y*w+x,x,y);
    }
    g_adapt_shift=5;
    for(size_t i=0;i<s.n;i++) px[i]=planes_to_px_x(s.planes,i,cfg->xf);
    d_state_free(&s);
    return 0;
}

/* ---------- HP9 modular path: WP or clamped gradient, RCT, context ANS, CRC ---------- */
static uint32_t crc32_bytes(const uint8_t *p, size_t n){
    uint32_t c=0xFFFFFFFFu;
    for(size_t i=0;i<n;i++){
        c ^= p[i];
        for(int k=0;k<8;k++) c = (c>>1) ^ (0xEDB88320u & (uint32_t)-(int)(c&1));
    }
    return ~c;
}
static int mod_bucket(int e){
    e=e<0?-e:e;
    if(e==0) return 0;
    if(e<=2) return 1;
    if(e<=6) return 2;
    if(e<=14) return 3;
    if(e<=30) return 4;
    return 5;
}
static int mod_wp_weight(int errsum){
    if(errsum<1) errsum=1;
    int w=(64*64)/errsum;
    return w<1?1:w;
}
static void mod_fill_planes(const uint32_t *px,int w,int h,int gray,int xf,int16_t *pl[4],int *nch){
    size_t n=(size_t)w*h;
    *nch = gray?1:4;
    for(size_t i=0;i<n;i++){
        int r=(int)(px[i]&255), g=(int)((px[i]>>8)&255), b=(int)((px[i]>>16)&255), a=(int)(px[i]>>24);
        if(gray){ pl[0][i]=(int16_t)r; continue; }
        if(xf==1){ pl[0][i]=(int16_t)g; pl[1][i]=(int16_t)(r-g); pl[2][i]=(int16_t)(b-g); pl[3][i]=(int16_t)a; }
        else if(xf==2){ pl[0][i]=(int16_t)r; pl[1][i]=(int16_t)g; pl[2][i]=(int16_t)b; pl[3][i]=(int16_t)a; }
        else {
            int co=r-b, t=b+(co>>1), cg=g-t, y=t+(cg>>1);
            pl[0][i]=(int16_t)y; pl[1][i]=(int16_t)co; pl[2][i]=(int16_t)cg; pl[3][i]=(int16_t)a;
        }
    }
}
static uint32_t mod_pack_pixel(int16_t *pl[4], size_t i, int gray, int xf){
    if(gray){ uint32_t v=(uint16_t)pl[0][i]; return v | (v<<8) | (v<<16) | 0xFF000000u; }
    int c0=pl[0][i], c1=pl[1][i], c2=pl[2][i], a=pl[3][i];
    int r,g,b;
    if(xf==1){ g=c0; r=c1+g; b=c2+g; }
    else if(xf==2){ r=c0; g=c1; b=c2; }
    else {
        int t=c0-(c2>>1), g=c2+t, bb=t-(c1>>1), rr=bb+c1;
        r=rr; g=g; b=bb;
    }
    return (uint32_t)(r&255) | ((uint32_t)(g&255)<<8) | ((uint32_t)(b&255)<<16) | ((uint32_t)(a&255)<<24);
}
static int mod_clamped(int W,int N,int NW){
    int mn=W<N?W:N, mx=W>N?W:N, p=W+N-NW;
    if(p<mn) return mn;
    if(p>mx) return mx;
    return p;
}
/* pred 0 = weighted predictor, 1 = clamped gradient. Returns residual plane coding via ANS. */
static uint8_t *modular_encode_one(const uint32_t *px,int w,int h,int gray,int xf,int pred,
                                   size_t *out_len){
    size_t n=(size_t)w*h;
    int nch=0;
    int16_t *pl[4];
    for(int c=0;c<4;c++) pl[c]=malloc(n*2);
    mod_fill_planes(px,w,h,gray,xf,pl,&nch);
    int nctx=nch*36;
    int alpha_res=hyb_alpha_for(18);
    if(alpha_res<64) alpha_res=64;
    if(alpha_res>HYB_ALPHA) alpha_res=HYB_ALPHA;
    ASym *syms=malloc(sizeof(ASym)*(n*(size_t)nch+8));
    Extra *extras=malloc(sizeof(Extra)*(n*(size_t)nch+8));
    int *res_cnt=calloc((size_t)nctx*alpha_res,sizeof(int));
    size_t nsym=0, nextra=0;
    int saved_split=g_hyb_split, saved_ctx4=g_ctx4, saved_pal=g_palette;
    g_hyb_split=2; g_ctx4=0; g_palette=0;
    for(int ch=0;ch<nch;ch++){
        int *se_cur=calloc((size_t)w+2,sizeof(int)), *se_prev=calloc((size_t)w+2,sizeof(int));
        int *ae_cur[4], *ae_prev[4];
        for(int k=0;k<4;k++){ ae_cur[k]=calloc((size_t)w+2,sizeof(int)); ae_prev[k]=calloc((size_t)w+2,sizeof(int)); }
        int prev_err=0;
        for(int y=0;y<h;y++){
            for(int x=0;x<w;x++){
                size_t i=(size_t)y*w+x;
                int W=x?pl[ch][i-1]:0, N=y?pl[ch][i-w]:0, NW=(x&&y)?pl[ch][i-w-1]:0;
                int NE=(y&&x+1<w)?pl[ch][i-w+1]:N;
                int prediction;
                int maxe=0;
                if(pred==0){
                    int eW=x?se_cur[x-1]:0, eN=se_prev[x], eNE=se_prev[x+1], eNW=x?se_prev[x-1]:0;
                    int s0=(W<<3)+(NE<<3)-(N<<3);
                    int s1=(N<<3)-((16*(eW+eN+eNE))>>5);
                    int s2=(W<<3)-((10*(eW+eN+eNW))>>5);
                    int s3=(N<<3)-((7*(eNW+eN+eNE))>>5);
                    int sub[4]={s0,s1,s2,s3}, wt[4];
                    for(int k=0;k<4;k++){
                        int e=(x?ae_cur[k][x-1]:8)+ae_prev[k][x]+ae_prev[k][x+1]
                             +(x?ae_prev[k][x-1]:0)+(x>1?ae_cur[k][x-2]:0);
                        wt[k]=mod_wp_weight(e);
                    }
                    int sw=wt[0]+wt[1]+wt[2]+wt[3];
                    int p=(int)(((int64_t)wt[0]*s0+(int64_t)wt[1]*s1+(int64_t)wt[2]*s2+(int64_t)wt[3]*s3+(sw>>1))/sw);
                    prediction=(p+3)>>3;
                    maxe=abs(eW); if(abs(eN)>maxe) maxe=abs(eN); if(abs(eNE)>maxe) maxe=abs(eNE);
                    int actual=pl[ch][i], truth=actual<<3;
                    for(int k=0;k<4;k++) ae_cur[k][x]=abs(sub[k]-truth);
                    se_cur[x]=p-truth;
                } else prediction=mod_clamped(W,N,NW);
                int res=pl[ch][i]-prediction;
                int m=res>=0?res*2:-res*2-1;
                int ctx=ch*36 + mod_bucket(maxe>>3)*6 + mod_bucket(prev_err);
                uint32_t ex; int nb; int t=hyb_token(m,&ex,&nb);
                if(t<0 || t>=alpha_res){ t=alpha_res-1; }
                syms[nsym].sym=(uint16_t)t; syms[nsym].small=-1; syms[nsym].ctx=ctx; nsym++;
                res_cnt[ctx*alpha_res+t]++;
                if(nb){ extras[nextra].val=ex; extras[nextra].nbits=(uint8_t)nb; nextra++; }
                prev_err=res;
            }
            if(pred==0){
                memcpy(se_prev,se_cur,(size_t)(w+2)*sizeof(int));
                for(int k=0;k<4;k++) memcpy(ae_prev[k],ae_cur[k],(size_t)(w+2)*sizeof(int));
            }
        }
        free(se_cur); free(se_prev);
        for(int k=0;k<4;k++){ free(ae_cur[k]); free(ae_prev[k]); }
    }
    size_t ans_len=0; int bk=0;
    uint8_t *ans=ans_build_sweep(syms,nsym,res_cnt,nctx,alpha_res,NULL,0,extras,nextra,NULL,0,&ans_len,&bk);
    g_hyb_split=saved_split; g_ctx4=saved_ctx4; g_palette=saved_pal;
    uint8_t *out=malloc(ans_len+3);
    out[0]=(uint8_t)((gray?1:0) | (pred<<1) | (xf<<2));
    out[1]=(uint8_t)alpha_res; out[2]=(uint8_t)(alpha_res>>8);
    memcpy(out+3,ans,ans_len);
    *out_len=ans_len+3;
    free(ans); free(syms); free(extras); free(res_cnt);
    for(int c=0;c<4;c++) free(pl[c]);
    return out;
}
static uint8_t *modular_encode(const uint32_t *px,int w,int h,size_t *out_len){
    size_t n=(size_t)w*h;
    int gray=1;
    for(size_t i=0;i<n;i++){
        uint32_t p=px[i];
        if((p&255)!=((p>>8)&255) || ((p>>8)&255)!=((p>>16)&255) || (p>>24)!=255){ gray=0; break; }
    }
    uint8_t *best=NULL; size_t best_len=0;
    int xfs=gray?1:3;
    for(int xf=0;xf<xfs;xf++) for(int pred=0;pred<2;pred++){
        size_t len=0;
        uint8_t *p=modular_encode_one(px,w,h,gray,gray?2:xf,pred,&len);
        if(!best || len<best_len){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
static int modular_decode(const uint8_t *data,size_t len,uint32_t *px,int w,int h){
    if(len<8) return 1;
    int flags=data[0];
    int gray=flags&1, pred=(flags>>1)&1, xf=(flags>>2)&3;
    if(xf>2) return 1;
    int alpha_res=data[1]|(data[2]<<8);
    if(alpha_res<4 || alpha_res>HYB_ALPHA) return 1;
    AnsPayload ap;
    int saved_split=g_hyb_split, saved_ctx4=g_ctx4, saved_pal=g_palette;
    if(!ans_parse(data+3,len-3,&ap)) return 1;
    g_hyb_split=2; g_ctx4=0;
    int nch=gray?1:4;
    if(ap.nctx!=nch*36){ g_hyb_split=saved_split; g_ctx4=saved_ctx4; g_palette=saved_pal; return 1; }
    size_t n=(size_t)w*h;
    int16_t *pl[4];
    for(int c=0;c<4;c++) pl[c]=calloc(n,2);
    RDec rd; rans_dec_init(&rd,ap.ans,ap.ans_len);
    BitRd br={ap.extra,0,ap.extra_len,0};
    int ok=1;
    for(int ch=0;ch<nch && ok;ch++){
        int *se_cur=calloc((size_t)w+2,sizeof(int)), *se_prev=calloc((size_t)w+2,sizeof(int));
        int *ae_cur[4], *ae_prev[4];
        for(int k=0;k<4;k++){ ae_cur[k]=calloc((size_t)w+2,sizeof(int)); ae_prev[k]=calloc((size_t)w+2,sizeof(int)); }
        int prev_err=0;
        for(int y=0;y<h && ok;y++){
            for(int x=0;x<w;x++){
                size_t i=(size_t)y*w+x;
                int W=x?pl[ch][i-1]:0, N=y?pl[ch][i-w]:0, NW=(x&&y)?pl[ch][i-w-1]:0;
                int NE=(y&&x+1<w)?pl[ch][i-w+1]:N;
                int prediction, maxe=0, pstore=0, sub[4]={0,0,0,0};
                if(pred==0){
                    int eW=x?se_cur[x-1]:0, eN=se_prev[x], eNE=se_prev[x+1], eNW=x?se_prev[x-1]:0;
                    int s0=(W<<3)+(NE<<3)-(N<<3);
                    int s1=(N<<3)-((16*(eW+eN+eNE))>>5);
                    int s2=(W<<3)-((10*(eW+eN+eNW))>>5);
                    int s3=(N<<3)-((7*(eNW+eN+eNE))>>5);
                    sub[0]=s0; sub[1]=s1; sub[2]=s2; sub[3]=s3;
                    int wt[4];
                    for(int k=0;k<4;k++){
                        int e=(x?ae_cur[k][x-1]:8)+ae_prev[k][x]+ae_prev[k][x+1]
                             +(x?ae_prev[k][x-1]:0)+(x>1?ae_cur[k][x-2]:0);
                        wt[k]=mod_wp_weight(e);
                    }
                    int sw=wt[0]+wt[1]+wt[2]+wt[3];
                    pstore=(int)(((int64_t)wt[0]*s0+(int64_t)wt[1]*s1+(int64_t)wt[2]*s2+(int64_t)wt[3]*s3+(sw>>1))/sw);
                    prediction=(pstore+3)>>3;
                    maxe=abs(eW); if(abs(eN)>maxe) maxe=abs(eN); if(abs(eNE)>maxe) maxe=abs(eNE);
                } else prediction=mod_clamped(W,N,NW);
                int ctx=ch*36 + mod_bucket(maxe>>3)*6 + mod_bucket(prev_err);
                if(ctx<0 || ctx>=ap.nctx || ap.assign[ctx]>=ap.Kc){ ok=0; break; }
                int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctx]]);
                if(t<0 || t>=alpha_res){ ok=0; break; }
                int m=hyb_decode(t,&br);
                int res=(m%2==0)?m/2:-(m/2)-1;
                int actual=prediction+res;
                pl[ch][i]=(int16_t)actual;
                if(pred==0){
                    int truth=actual<<3;
                    for(int k=0;k<4;k++) ae_cur[k][x]=abs(sub[k]-truth);
                    se_cur[x]=pstore-truth;
                }
                prev_err=res;
                if(rd.err||br.err){ ok=0; break; }
            }
            if(pred==0){
                memcpy(se_prev,se_cur,(size_t)(w+2)*sizeof(int));
                for(int k=0;k<4;k++) memcpy(ae_prev[k],ae_cur[k],(size_t)(w+2)*sizeof(int));
            }
        }
        free(se_cur); free(se_prev);
        for(int k=0;k<4;k++){ free(ae_cur[k]); free(ae_prev[k]); }
    }
    if(ok) for(size_t i=0;i<n;i++) px[i]=mod_pack_pixel(pl,i,gray,xf);
    for(int c=0;c<4;c++) free(pl[c]);
    g_hyb_split=saved_split; g_ctx4=saved_ctx4; g_palette=saved_pal;
    return ok?0:1;
}
static void write_hp9(const uint32_t *px,size_t n,int w,int h,const uint8_t *payload,size_t plen){
    uint8_t hdr[9]={'H','P','9',0,(uint8_t)w,(uint8_t)(w>>8),(uint8_t)h,(uint8_t)(h>>8),0};
    fwrite(hdr,1,9,stdout);
    fwrite(payload,1,plen,stdout);
    uint32_t crc=crc32_bytes((const uint8_t*)px,n*4);
    uint8_t cb[4]={(uint8_t)crc,(uint8_t)(crc>>8),(uint8_t)(crc>>16),(uint8_t)(crc>>24)};
    fwrite(cb,1,4,stdout);
}
static int mod_clamped_i(int W,int N,int NW){
    int mn=W<N?W:N, mx=W>N?W:N, p=W+N-NW;
    if(p<mn) return mn;
    if(p>mx) return mx;
    return p;
}
static uint8_t *smooth_encode(const uint32_t *px,int w,int h,size_t *out_len){
    size_t n=(size_t)w*h;
    uint16_t *raw=malloc(n*4*sizeof(uint16_t));
    for(int ch=0;ch<4;ch++){
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int cur=(int)((px[i]>>(8*ch))&255);
            int W=x?(int)((px[i-1]>>(8*ch))&255):0;
            int N=y?(int)((px[i-w]>>(8*ch))&255):0;
            int NW=(x&&y)?(int)((px[i-w-1]>>(8*ch))&255):0;
            int res=cur-mod_clamped_i(W,N,NW);
            raw[(size_t)ch*n+i]=(uint16_t)(res>=0?res*2:-res*2-1);
        }
    }
    uint8_t *rle=malloc(n*12+8); size_t rn=0;
    for(size_t i=0;i<n*4;){
        uint16_t v=raw[i]; size_t j=i+1;
        while(j<n*4 && raw[j]==v && j-i<255) j++;
        rle[rn++]=(uint8_t)v; rle[rn++]=(uint8_t)(v>>8); rle[rn++]=(uint8_t)(j-i); i=j;
    }
    free(raw);
    size_t zcap=ZSTD_compressBound(rn);
    uint8_t *z=malloc(zcap+1);
    size_t zn=ZSTD_compress(z+1,zcap,rle,rn,19);
    free(rle);
    if(ZSTD_isError(zn)){ free(z); return NULL; }
    z[0]=0x40;
    *out_len=zn+1;
    return z;
}
static int smooth_decode(const uint8_t *data,size_t len,uint32_t *px,int w,int h){
    if(len<2 || data[0]!=0x40) return 1;
    size_t n=(size_t)w*h;
    unsigned long long rlen=ZSTD_getFrameContentSize(data+1,len-1);
    if(ZSTD_isError(rlen) || rlen<3 || rlen>n*12+8 || rlen%3) return 1;
    uint8_t *rle=malloc((size_t)rlen);
    if(!rle || ZSTD_isError(ZSTD_decompress(rle,(size_t)rlen,data+1,len-1))){ free(rle); return 1; }
    uint16_t *raw=malloc(n*4*sizeof(uint16_t)); size_t rp=0;
    for(size_t i=0;i<(size_t)rlen;i+=3){
        int v=rle[i]|(rle[i+1]<<8), run=rle[i+2];
        if(run<1 || v>1023 || rp+(size_t)run>n*4){ free(rle); free(raw); return 1; }
        for(int k=0;k<run;k++) raw[rp++]=(uint16_t)v;
    }
    free(rle);
    if(rp!=n*4){ free(raw); return 1; }
    memset(px,0,n*4);
    for(int ch=0;ch<4;ch++){
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int W=x?(int)((px[i-1]>>(8*ch))&255):0;
            int N=y?(int)((px[i-w]>>(8*ch))&255):0;
            int NW=(x&&y)?(int)((px[i-w-1]>>(8*ch))&255):0;
            int m=raw[(size_t)ch*n+i];
            int res=(m%2==0)?m/2:-(m/2)-1;
            int cur=mod_clamped_i(W,N,NW)+res;
            if(cur<0 || cur>255){ free(raw); return 1; }
            px[i]=(px[i] & ~(255u<<(8*ch))) | ((uint32_t)cur<<(8*ch));
        }
    }
    free(raw);
    return 0;
}

static uint8_t *encode_self(const char *self,const uint32_t *px,int w,int h,size_t *out_len){
    int inpipe[2], outpipe[2];
    if(pipe(inpipe)||pipe(outpipe)) return NULL;
    pid_t pid=fork();
    if(pid<0) return NULL;
    if(pid==0){
        dup2(inpipe[0],0); dup2(outpipe[1],1);
        close(inpipe[0]); close(inpipe[1]); close(outpipe[0]); close(outpipe[1]);
        char ws[16], hs[16];
        snprintf(ws,sizeof ws,"%d",w); snprintf(hs,sizeof hs,"%d",h);
        execl(self,self,"e",ws,hs,(char*)NULL);
        _exit(127);
    }
    close(inpipe[0]); close(outpipe[1]);
    size_t n=(size_t)w*h, wrote=0;
    const uint8_t *src=(const uint8_t*)px;
    while(wrote<n*4){
        ssize_t k=write(inpipe[1],src+wrote,n*4-wrote);
        if(k<=0) break;
        wrote+=(size_t)k;
    }
    close(inpipe[1]);
    size_t cap=1<<16, len=0; uint8_t *out=malloc(cap);
    for(;;){
        if(len==cap){ cap*=2; out=realloc(out,cap); }
        ssize_t k=read(outpipe[0],out+len,cap-len);
        if(k<=0) break;
        len+=(size_t)k;
    }
    close(outpipe[0]);
    int st=0; waitpid(pid,&st,0);
    if(!WIFEXITED(st) || WEXITSTATUS(st)!=0 || len<9){ free(out); return NULL; }
    *out_len=len;
    return out;
}
static uint8_t *alpha_split_encode(const char *self,const uint32_t *px,int w,int h,size_t *out_len){
    size_t n=(size_t)w*h;
    int varied=0;
    for(size_t i=1;i<n;i++) if((px[i]>>24)!=(px[0]>>24)){ varied=1; break; }
    if(!varied) return NULL;
    uint32_t *rgb=malloc(n*4), *alp=malloc(n*4);
    for(size_t i=0;i<n;i++){
        rgb[i]=px[i] | 0xFF000000u;
        uint32_t a=px[i]>>24;
        alp[i]=a | (a<<8) | (a<<16) | 0xFF000000u;
    }
    size_t rl=0, al=0;
    uint8_t *rb=encode_self(self,rgb,w,h,&rl);
    uint8_t *ab=encode_self(self,alp,w,h,&al);
    free(rgb); free(alp);
    if(!rb||!ab){ free(rb); free(ab); return NULL; }
    size_t total=1+4+rl+4+al;
    uint8_t *out=malloc(total); size_t op=0;
    out[op++]=0x41;
    out[op++]=(uint8_t)rl; out[op++]=(uint8_t)(rl>>8); out[op++]=(uint8_t)(rl>>16); out[op++]=(uint8_t)(rl>>24);
    memcpy(out+op,rb,rl); op+=rl;
    out[op++]=(uint8_t)al; out[op++]=(uint8_t)(al>>8); out[op++]=(uint8_t)(al>>16); out[op++]=(uint8_t)(al>>24);
    memcpy(out+op,ab,al); op+=al;
    free(rb); free(ab);
    *out_len=op;
    return out;
}
static int decode_self(const char *self,const uint8_t *blob,size_t len,uint32_t *px,size_t n){
    int inpipe[2], outpipe[2];
    if(pipe(inpipe)||pipe(outpipe)) return 1;
    pid_t pid=fork();
    if(pid<0) return 1;
    if(pid==0){
        dup2(inpipe[0],0); dup2(outpipe[1],1);
        close(inpipe[0]); close(inpipe[1]); close(outpipe[0]); close(outpipe[1]);
        execl(self,self,"d",(char*)NULL);
        _exit(127);
    }
    close(inpipe[0]); close(outpipe[1]);
    size_t wrote=0;
    while(wrote<len){
        ssize_t k=write(inpipe[1],blob+wrote,len-wrote);
        if(k<=0) break;
        wrote+=(size_t)k;
    }
    close(inpipe[1]);
    size_t got=0; uint8_t *dst=(uint8_t*)px;
    while(got<n*4){
        ssize_t k=read(outpipe[0],dst+got,n*4-got);
        if(k<=0) break;
        got+=(size_t)k;
    }
    close(outpipe[0]);
    int st=0; waitpid(pid,&st,0);
    return (got==n*4 && WIFEXITED(st) && WEXITSTATUS(st)==0)?0:1;
}
static int alpha_split_decode(const char *self,const uint8_t *data,size_t len,uint32_t *px,int w,int h){
    if(len<9 || data[0]!=0x41) return 1;
    size_t n=(size_t)w*h, p=1;
    uint32_t rl=data[p]|(data[p+1]<<8)|(data[p+2]<<16)|(data[p+3]<<24); p+=4;
    if(p+rl+4>len) return 1;
    const uint8_t *rb=data+p; p+=rl;
    uint32_t al=data[p]|(data[p+1]<<8)|(data[p+2]<<16)|(data[p+3]<<24); p+=4;
    if(p+al!=len) return 1;
    uint32_t *rgb=malloc(n*4), *alp=malloc(n*4);
    int bad=decode_self(self,rb,rl,rgb,n) || decode_self(self,data+p,al,alp,n);
    if(!bad) for(size_t i=0;i<n;i++) px[i]=(rgb[i]&0x00FFFFFFu)|((alp[i]&255u)<<24);
    free(rgb); free(alp);
    return bad;
}

int main(int argc,char**argv){
    if(argc<2){ fprintf(stderr,"usage: holopress5 e W H [--nolz] [--nocache] [--visual] [--force-ans-token] [--force-ans-plane] | d\n"); return 1; }
    if(argv[1][0]=='e'){
        int w=atoi(argv[2]), h=atoi(argv[3]);
        if(w<1||h<1||w>65535||h>65535){ fprintf(stderr,"bad dimensions\n"); return 1; }
        if(!strcmp(argv[1],"e16")){
            size_t n=(size_t)w*h;
            uint16_t *src=malloc(n*8);
            if(!src || fread(src,2,n*4,stdin)!=n*4){ fprintf(stderr,"short input\n"); return 1; }
            uint32_t *hi=malloc(n*4), *lo=malloc(n*4);
            for(size_t i=0;i<n*4;i++){
                /* src is RGBA uint16; pack each sample's high and low bytes into two RGBA8 images */
            }
            for(size_t i=0;i<n;i++){
                uint32_t H=0, L=0;
                for(int c=0;c<4;c++){
                    uint16_t v=src[i*4+c];
                    H |= (uint32_t)(v>>8) << (8*c);
                    L |= (uint32_t)(v&255) << (8*c);
                }
                hi[i]=H; lo[i]=L;
            }
            size_t hl=0, ll=0;
            uint8_t *hb=encode_self(argv[0],hi,w,h,&hl);
            uint8_t *lb=encode_self(argv[0],lo,w,h,&ll);
            if(!hb||!lb){ fprintf(stderr,"16-bit encode failed\n"); return 1; }
            size_t plen=1+4+hl+4+ll;
            uint8_t *payload=malloc(plen); size_t op=0;
            payload[op++]=0x42;
            payload[op++]=(uint8_t)hl; payload[op++]=(uint8_t)(hl>>8); payload[op++]=(uint8_t)(hl>>16); payload[op++]=(uint8_t)(hl>>24);
            memcpy(payload+op,hb,hl); op+=hl;
            payload[op++]=(uint8_t)ll; payload[op++]=(uint8_t)(ll>>8); payload[op++]=(uint8_t)(ll>>16); payload[op++]=(uint8_t)(ll>>24);
            memcpy(payload+op,lb,ll); op+=ll;
            uint8_t hdr[9]={'H','P','9',1,(uint8_t)w,(uint8_t)(w>>8),(uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout);
            fwrite(payload,1,plen,stdout);
            uint32_t crc=crc32_bytes((const uint8_t*)src,n*8);
            uint8_t cb[4]={(uint8_t)crc,(uint8_t)(crc>>8),(uint8_t)(crc>>16),(uint8_t)(crc>>24)};
            fwrite(cb,1,4,stdout);
            fprintf(stderr,"16-bit size %zu\n",9+plen+4);
            return 0;
        }
        int use_lz=1, use_cache=1, visual=0, force_d=0, force_e=0, force_f=0, force_g=0;
        for(int i=4;i<argc;i++){
            if(!strcmp(argv[i],"--nolz"))use_lz=0;
            if(!strcmp(argv[i],"--nocache"))use_cache=0;
            if(!strcmp(argv[i],"--visual"))visual=1;
            if(!strcmp(argv[i],"--mode-d"))force_d=1;
            if(!strcmp(argv[i],"--force-ans-token"))force_e=1;
            if(!strcmp(argv[i],"--force-ans-plane"))force_f=1;
            if(!strcmp(argv[i],"--force-g"))force_g=1;
            if(!strcmp(argv[i],"--only-g"))force_g=2;
            if(!strcmp(argv[i],"--only-d"))force_d=2;
        }
        if(getenv("HP_SPLIT")) g_hyb_split=atoi(getenv("HP_SPLIT"));
        if(getenv("HP_CTX4")) g_ctx4=atoi(getenv("HP_CTX4"));
        if(getenv("HP_CACHE_BITS")) g_cache_bits=atoi(getenv("HP_CACHE_BITS"));
        if(getenv("HP_MTF")) g_mtf_size=atoi(getenv("HP_MTF"));
        size_t n=(size_t)w*h;
        uint32_t *px=malloc(n*4);
        if(!strcmp(argv[1],"eg")){
            uint8_t *g=malloc(n);
            if(!g || fread(g,1,n,stdin)!=n){ fprintf(stderr,"short input\n"); return 1; }
            for(size_t i=0;i<n;i++) px[i]=(uint32_t)g[i]*0x00010101u | 0xFF000000u;
            free(g);
        } else if(fread(px,4,n,stdin)!=n){ fprintf(stderr,"short input\n"); return 1; }
        if(visual) for(size_t i=0;i<n;i++)
            if((px[i]>>24)==0) px[i]&=0xFF000000u;
        if(force_g==2){
            size_t glen; uint8_t *gp=g_encode(px,w,h,&glen);
            int ca=const_alpha(px,n);
            if(ca>=0 && glen+9>=n*3+10){ write_stored_rgb(px,n,w,h,ca);
                fprintf(stderr,"only-g stored-rgb size %zu\n",n*3+10); return 0; }
            int stored=glen+9>=n*4;
            uint8_t hdr[9]={'H','P',(uint8_t)(g_file_v7?'7':'6'),0,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),
                            (uint8_t)(stored?1:((1<<1)|(g_g_banded<<2)))};
            fwrite(hdr,1,9,stdout);
            if(stored) fwrite(px,4,n,stdout);
            else fwrite(gp,1,glen,stdout);
            fprintf(stderr,"only-g size %zu\n",stored?n*4+9:glen+9);
            return 0;
        }
        /* Mode D candidates: original D + both D+ configs (+ env cfg).
           Trial-encoded here, mode-selected below against A/B/C/E/F/G/P. */
        DCfg d_cfgs[4]={{0,5,0,0,0,0,0},      /* orig */
                        {1,4,84,2,32,6,0},    /* D+ alpha */
                        {1,5,52,0,96,6,4},    /* D+ footage */
                        {0,5,0,0,0,0,0}};     /* env (filled below) */
        const char *d_names[4]={"orig","dplus-alpha","dplus-footage","env"};
        uint8_t *d_buf[4]={NULL,NULL,NULL,NULL};
        size_t d_len[4]={0,0,0,0};
        int d_env_present=0;
        d_cfgs[3]=d_cfg_from_env(&d_env_present);
        int dplus_on=!getenv("HP_DPLUS")||atoi(getenv("HP_DPLUS"))!=0;
        d_buf[0]=d_encode_cfg(px,w,h,&d_cfgs[0],0,&d_len[0]);
        if(dplus_on){
            d_buf[1]=d_encode_cfg(px,w,h,&d_cfgs[1],1,&d_len[1]);
            d_buf[2]=d_encode_cfg(px,w,h,&d_cfgs[2],1,&d_len[2]);
        }
        if(d_env_present){
            if(d_cfg_valid(&d_cfgs[3]))
                d_buf[3]=d_encode_cfg(px,w,h,&d_cfgs[3],1,&d_len[3]);
            else fprintf(stderr,"ignoring invalid HP_D* env cfg\n");
        }
        int d_best=0;
        for(int k=1;k<4;k++)
            if(d_buf[k]&&d_len[k]<d_len[d_best]) d_best=k;
        size_t d_best_len=d_len[d_best];
        fprintf(stderr,"d-candidates orig=%zu dplus-alpha=%zu dplus-footage=%zu env=%zu chosen-d=%s\n",
                d_len[0],d_len[1],d_len[2],d_len[3],d_names[d_best]);
        if(force_d==2){
            int ca=const_alpha(px,n);
            if(ca>=0 && d_best_len+9>=n*3+10){ write_stored_rgb(px,n,w,h,ca);
                fprintf(stderr,"only-d stored-rgb size %zu\n",n*3+10); return 0; }
            int stored=d_best_len+9>=n*4;
            uint8_t hdr[9]={'H','P','6',(uint8_t)((d_best>0&&!stored)?1:0),
                            (uint8_t)w,(uint8_t)(w>>8),(uint8_t)h,(uint8_t)(h>>8),
                            (uint8_t)(stored?1:32)};
            fwrite(hdr,1,9,stdout);
            if(stored) fwrite(px,4,n,stdout);
            else fwrite(d_buf[d_best],1,d_best_len,stdout);
            fprintf(stderr,"only-d size %zu\n",stored?n*4+9:d_best_len+9);
            return 0;
        }
        /* Large images: full A/C/E/F/G tournament is minutes per megapixel.
           Keep D+, plane-zstd, a short Mode G search, and palette, plus stored fallback.
           HP_FULL restores the full tournament. */
        if(n>1000000 && !getenv("HP_FULL") && !force_d && !force_e && !force_f && !force_g){
            int16_t *lp[NCH];
            for(int c=0;c<NCH;c++) lp[c]=malloc(n*2);
            for(size_t i=0;i<n;i++) px_to_planes(px[i],lp,i);
            uint8_t *rstream=malloc(n*NCH*2); size_t rlen=0;
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=lp[ch];
                for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                    size_t i=(size_t)y*w+x;
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0;
                    int res=pl[i]-med(a,b,c);
                    int m=res>=0?res*2:-res*2-1;
                    while(m>=128){ rstream[rlen++]=(m&127)|128; m>>=7; }
                    rstream[rlen++]=m;
                }
            }
            size_t zcap=ZSTD_compressBound(rlen);
            uint8_t *zout=malloc(zcap);
            size_t zlen=ZSTD_compress(zout,zcap,rstream,rlen,19);
            size_t ansP_len=0; uint8_t *ansP=palette_encode(px,w,h,&ansP_len);
            size_t ansQ_len=0; uint8_t *ansQ=palette_encode_compact(px,w,h,&ansQ_len);
            g_g_cheap=1;
            size_t ansG_len=0; uint8_t *ansG=g_encode(px,w,h,&ansG_len);
            g_g_cheap=0;
            size_t best_len=d_best_len; int which=3;
            if(!ZSTD_isError(zlen) && zlen<best_len){ best_len=zlen; which=1; }
            if(ansG && ansG_len<best_len){ best_len=ansG_len; which=6; }
            if(ansP && ansP_len<best_len){ best_len=ansP_len; which=7; }
            if(ansQ && ansQ_len<best_len){ best_len=ansQ_len; which=8; }
            fprintf(stderr,"large-path B=%zu D=%zu(%s) G=%zu P=%zu Q=%zu chosen %d\n",
                    (size_t)zlen,d_best_len,d_names[d_best],ansG_len,ansP?ansP_len:0,ansQ?ansQ_len:0,which);
            int ca=const_alpha(px,n);
            if(ca>=0 && best_len+9>=n*3+10){
                write_stored_rgb(px,n,w,h,ca);
                fprintf(stderr,"stored-rgb size %zu\n",n*3+10); return 0;
            }
            int stored=best_len+9>=n*4;
            int mode_b=which==1, mode_d=which==3, mode_g=which==6||which==7;
            uint8_t ver=(uint8_t)((which==8 || (which==6 && g_file_v7))?'7':'6');
            uint8_t hdr[9]={'H','P',ver,(uint8_t)((mode_d&&d_best>0&&!stored)?1:0),
                            (uint8_t)w,(uint8_t)(w>>8),(uint8_t)h,(uint8_t)(h>>8),
                            (uint8_t)(stored?1:(which==8?16:((mode_g<<1)|(mode_b<<3)|(mode_d<<5))))};
            fwrite(hdr,1,9,stdout);
            if(stored) fwrite(px,4,n,stdout);
            else if(mode_b) fwrite(zout,1,zlen,stdout);
            else if(mode_d) fwrite(d_buf[d_best],1,d_best_len,stdout);
            else if(which==6) fwrite(ansG,1,ansG_len,stdout);
            else if(which==7) fwrite(ansP,1,ansP_len,stdout);
            else fwrite(ansQ,1,ansQ_len,stdout);
            size_t sm_len=0; uint8_t *sm=n>1000000?NULL:smooth_encode(px,w,h,&sm_len);
            size_t cur=stored?n*4+9:best_len+9;
            if(sm && sm_len+13<cur && sm_len+13<n*4+10){
                write_hp9(px,n,w,h,sm,sm_len);
                fprintf(stderr,"smooth size %zu\n",sm_len+13);
                free(sm); return 0;
            }
            free(sm);
            size_t sp_len=0; uint8_t *sp=getenv("HP_NOSPLIT")?NULL:alpha_split_encode(argv[0],px,w,h,&sp_len);
            if(sp && sp_len+13<cur && sp_len+13<n*4+10){
                write_hp9(px,n,w,h,sp,sp_len);
                fprintf(stderr,"alpha-split size %zu\n",sp_len+13);
                free(sp); return 0;
            }
            free(sp);
            size_t mod_len=0; uint8_t *mod=getenv("HP_MODULAR")?modular_encode(px,w,h,&mod_len):NULL;
            if(mod && mod_len+13< (stored?n*4+9:best_len+9) && mod_len+13<n*4+10){
                write_hp9(px,n,w,h,mod,mod_len);
                fprintf(stderr,"modular size %zu\n",mod_len+13);
                free(mod); return 0;
            }
            free(mod);
            fprintf(stderr,"chosen mode %d size %zu\n",which,stored?n*4+9:best_len+9);
            return 0;
        }
        int16_t *planes[NCH];
        for(int c=0;c<NCH;c++) planes[c]=malloc(n*2);
        for(size_t i=0;i<n;i++) px_to_planes(px[i],planes,i);

        /* per-pixel literal cost estimate, bits*10, for token choice */
        int *litcost=malloc(n*4);
        for(size_t i=0;i<n;i++){
            int x=(int)(i%w), y=(int)(i/w), cost=20; /* token bits */
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0;
                int res=pl[i]-med(a,b,c); if(res<0)res=-res;
                int m=res*2;
                if(m==0) cost+=2;
                else { int lg=0; while((1<<(lg+1))<=m) lg++; cost+=10+15*lg; }
            }
            litcost[i]=cost;
        }
        /* hash chains for match finding: key = pixel pair hash */
        #define HBITS 16
        int32_t *head=malloc((1<<HBITS)*4), *prev=malloc(n*4);
        for(int i=0;i<(1<<HBITS);i++) head[i]=-1;
        #define PHASH(i) ((((px[i]*0x9E3779B1u)^(px[(i)+1]*0x85EBCA6Bu))>>(32-HBITS))&((1<<HBITS)-1))

        /* record token events for ANS Mode E */
        typedef struct { uint8_t type; int len,dist,cidx; int m[4]; int ctx[4]; } Event;
        Event *events=malloc(sizeof(Event)*(n+1)); size_t nev=0;
        probs_init();
        int saved_cache_bits=g_cache_bits; g_cache_bits=10;
        memset(color_cache,0,sizeof(color_cache));
        Enc e={0}; e.range=0xFFFFFFFFu; e.cache=0; e.cache_len=1;
        int prev_tok=2;
        size_t i=0;
        while(i<n){
            /* find best match */
            int best_len=0, best_dist=0;
            if(use_lz && i+1<n){
                int32_t cand=head[PHASH(i)];
                int steps=0;
                while(cand>=0 && steps<128){
                    size_t dist=i-(size_t)cand;
                    if(dist> (size_t)1<<20) break;
                    if(px[cand]==px[i] && px[cand+1]==px[i+1]){
                        size_t len=2, maxlen=n-i;
                        if(maxlen>8192) maxlen=8192;
                        while(len<maxlen && px[cand+len]==px[i+len]) len++;
                        int score=(int)len - (dist_class((int)dist,w)==4?1:0);
                        int bscore=best_len - (best_dist&&dist_class(best_dist,w)==4?1:0);
                        if(score>bscore){ best_len=(int)len; best_dist=(int)dist; }
                        if(len>=64) break;
                    }
                    cand=prev[cand]; steps++;
                }
            }
            int cidx=cache_idx_of(px[i]);
            int cache_hit = use_cache && color_cache[cidx]==px[i];
            if(cache_hit && litcost[i] < 130) cache_hit=0; /* index ~11 bits */
            int take_match=0;
            if(best_len>=2){
                int mcost=60+(dist_class(best_dist,w)==4?110:30);
                int lcost=0, lim=best_len<16?best_len:16;
                for(int k=0;k<lim;k++) lcost+=litcost[i+k];
                if(best_len>16) lcost+= (best_len-16)*40;
                take_match = lcost > mcost + 20;
            }
            if(take_match){
                enc_bit(&e,&tok_prob[prev_tok][0],1);
                enc_exp(&e,len_prob,best_len-1); /* >=1 */
                enc_dist(&e,best_dist,w);
                events[nev].type=0; events[nev].len=best_len;
                events[nev].dist=best_dist; nev++;
                for(int k=0;k<best_len;k++){
                    color_cache[cache_idx_of(px[i+k])]=px[i+k];
                    if(i+k+1<n){ int hh=PHASH(i+k); prev[i+k]=head[hh]; head[hh]=(int32_t)(i+k); }
                }
                i+=best_len; prev_tok=0;
            } else if(cache_hit){
                enc_bit(&e,&tok_prob[prev_tok][0],0);
                enc_bit(&e,&tok_prob[prev_tok][1],1);
                for(int b=CACHE_BITS-1;b>=0;b--)
                    enc_bit(&e,&cache_prob[b],(cidx>>b)&1);
                events[nev].type=1; events[nev].cidx=cidx; nev++;
                if(i+1<n){ int hh=PHASH(i); prev[i]=head[hh]; head[hh]=(int32_t)i; }
                i++; prev_tok=1;
            } else {
                enc_bit(&e,&tok_prob[prev_tok][0],0);
                enc_bit(&e,&tok_prob[prev_tok][1],0);
                int x=(int)(i%w), y=(int)(i/w);
                events[nev].type=2;
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                        d=(y&&x+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,d,&sign);
                    int res=(pl[i]-med(a,b,c))*sign;
                    int m=res>=0?res*2:-res*2-1;
                    enc_residual(&e,ch,ctx,m);
                    events[nev].m[ch]=m; events[nev].ctx[ch]=ch*NCTX+ctx;
                }
                nev++;
                color_cache[cidx]=px[i];
                if(i+1<n){ int hh=PHASH(i); prev[i]=head[hh]; head[hh]=(int32_t)i; }
                i++; prev_tok=2;
            }
        }
        for(int k=0;k<5;k++) enc_shift(&e);
        g_cache_bits=saved_cache_bits;
        /* Mode B: plane residual varint stream + zstd (dictionary over
           residuals; wins on gradient/flat where pixel-LZ cannot) */
        uint8_t *rstream=malloc(n*NCH*2); size_t rlen=0;
        for(int ch=0;ch<NCH;ch++){
            int16_t *pl=planes[ch];
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                size_t i=(size_t)y*w+x;
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0;
                int res=pl[i]-med(a,b,c);
                int m=res>=0?res*2:-res*2-1;
                while(m>=128){ rstream[rlen++]=(m&127)|128; m>>=7; }
                rstream[rlen++]=m;
            }
        }
        size_t zcap=ZSTD_compressBound(rlen);
        uint8_t *zout=malloc(zcap);
        size_t zlen=ZSTD_compress(zout,zcap,rstream,rlen,19);
        /* Mode C: v2 plane-order context arithmetic (wins on photo) */
        probs_init();
        Enc ec={0}; ec.range=0xFFFFFFFFu; ec.cache=0; ec.cache_len=1;
        for(int ch=0;ch<NCH;ch++){
            int16_t *pl=planes[ch];
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                size_t i=(size_t)y*w+x;
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                    d=(y&&x+1<w)?pl[i-w+1]:b;
                int sign, ctx=context_of(a,b,c,d,&sign);
                int res=(pl[i]-med(a,b,c))*sign;
                int m=res>=0?res*2:-res*2-1;
                enc_residual(&ec,ch,ctx,m);
            }
        }
        for(int k=0;k<5;k++) enc_shift(&ec);

        /* Mode D/D+: trial-encoded above, selected below */

        /* Mode E: rANS over token events, clustered residual histograms */
        uint8_t *ansE=NULL; size_t ansE_len=0; int ansE_k=0;
        {
            int alpha_res=hyb_alpha_for(9);
            int nctx=g_ctx4?NCTX_MAX:NCTX_ALL;
            ASym *syms=malloc(sizeof(ASym)*(nev*5+8)); size_t nsym=0;
            Extra *extras=malloc(sizeof(Extra)*(nev*5+8)); size_t nextra=0;
            int *res_cnt=calloc((size_t)nctx*alpha_res,sizeof(int));
            Hist small[7]; memset(small,0,sizeof(small));
            int alphas[7]={3,3,3,hyb_alpha_for(12),5,hyb_alpha_for(19),CACHE_SIZE};
            for(int i2=0;i2<7;i2++){ small[i2].alpha=alphas[i2];
                small[i2].counts=calloc(alphas[i2],sizeof(int)); }
            int pt=2, prev_err[4]={0,0,0,0};
            for(size_t ev=0;ev<nev;ev++){
                if(getenv("HP_TRACE")&&ev<30) fprintf(stderr,"ENC ev%zu type%d len%d dist%d cidx%d\n",ev,events[ev].type,events[ev].len,events[ev].dist,events[ev].cidx);
                Event *E=&events[ev];
                syms[nsym].sym=E->type; syms[nsym].small=pt; syms[nsym].ctx=0; nsym++;
                small[pt].counts[E->type]++;
                if(E->type==0){
                    uint32_t ex; int nb;
                    int t=hyb_token(E->len-1,&ex,&nb);
                    syms[nsym].sym=t; syms[nsym].small=3; nsym++;
                    small[3].counts[t]++;
                    if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                    int cls=dist_class(E->dist,w);
                    syms[nsym].sym=cls; syms[nsym].small=4; nsym++;
                    small[4].counts[cls]++;
                    if(cls==4){
                        t=hyb_token(E->dist,&ex,&nb);
                        syms[nsym].sym=t; syms[nsym].small=5; nsym++;
                        small[5].counts[t]++;
                        if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                    }
                } else if(E->type==1){
                    syms[nsym].sym=E->cidx; syms[nsym].small=6; nsym++;
                    small[6].counts[E->cidx]++;
                } else {
                    for(int ch=0;ch<NCH;ch++){
                        uint32_t ex; int nb;
                        int t=hyb_token(E->m[ch],&ex,&nb);
                        int bucket = ch<2 ? err_bucket(prev_err[ch])
                                          : err_bucket(E->m[1]/2);
                        int ctxe = g_ctx4 ? E->ctx[ch]*4+bucket : E->ctx[ch];
                        syms[nsym].sym=t; syms[nsym].small=-1;
                        syms[nsym].ctx=ctxe; nsym++;
                        res_cnt[ctxe*alpha_res+t]++;
                        if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                    }
                    for(int ch=0;ch<NCH;ch++) prev_err[ch]=E->m[ch]/2;
                }
                pt=E->type;
            }
            ansE=ans_build_sweep(syms,nsym,res_cnt,nctx,alpha_res,small,7,extras,nextra,
                                 NULL,0,&ansE_len,&ansE_k);
            for(int i2=0;i2<7;i2++) free(small[i2].counts);
            free(syms); free(extras); free(res_cnt);
        }
        /* Mode F: rANS plane-order, clustered residual histograms */
        uint8_t *ansF=NULL; size_t ansF_len=0; int ansF_k=0;
        {
            int alpha_res=hyb_alpha_for(9);
            int nctx=g_ctx4?NCTX_MAX:NCTX_ALL;
            ASym *syms=malloc(sizeof(ASym)*(n*NCH+8)); size_t nsym=0;
            Extra *extras=malloc(sizeof(Extra)*(n*NCH+8)); size_t nextra=0;
            int *res_cnt=calloc((size_t)nctx*alpha_res,sizeof(int));
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                int prev_err=0;
                for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                    size_t i=(size_t)y*w+x;
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                        d=(y&&x+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,d,&sign);
                    int res=(pl[i]-med(a,b,c))*sign;
                    int m=res>=0?res*2:-res*2-1;
                    uint32_t ex; int nb;
                    int t=hyb_token(m,&ex,&nb);
                    int ctxe=g_ctx4 ? (ch*NCTX+ctx)*4+err_bucket(prev_err)
                                    : ch*NCTX+ctx;
                    syms[nsym].sym=t; syms[nsym].small=-1;
                    syms[nsym].ctx=ctxe; nsym++;
                    res_cnt[ctxe*alpha_res+t]++;
                    if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                    prev_err=m/2;
                }
            }
            ansF=ans_build_sweep(syms,nsym,res_cnt,nctx,alpha_res,NULL,0,extras,nextra,
                                 NULL,0,&ansF_len,&ansF_k);
            free(syms); free(extras); free(res_cnt);
        }
        size_t ansG_len=0; uint8_t *ansG=g_encode(px,w,h,&ansG_len);
        size_t ansP_len=0; uint8_t *ansP=palette_encode(px,w,h,&ansP_len);
        size_t ansQ_len=0; uint8_t *ansQ=palette_encode_compact(px,w,h,&ansQ_len);
        fprintf(stderr,"modes A=%zu B=%zu C=%zu D=%zu(%s) E(ans-tok K=%d)=%zu F(ans-plane K=%d)=%zu G(dp)=%zu P(pal)=%zu Q(cpal)=%zu\n",
                e.out_len,(size_t)zlen,ec.out_len,d_best_len,d_names[d_best],ansE_k,ansE_len,ansF_k,ansF_len,ansG_len,ansP?ansP_len:0,ansQ?ansQ_len:0);
        size_t best_len = e.out_len; int which=0;
        if(!ZSTD_isError(zlen) && zlen<best_len){best_len=zlen;which=1;}
        if(ec.out_len<best_len){best_len=ec.out_len;which=2;}
        if(d_best_len<best_len){best_len=d_best_len;which=3;}
        if(ansE_len<best_len){best_len=ansE_len;which=4;}
        if(ansF_len<best_len){best_len=ansF_len;which=5;}
        if(ansG_len<best_len){best_len=ansG_len;which=6;}
        if(ansP&&ansP_len<best_len){best_len=ansP_len;which=7;}
        if(ansQ&&ansQ_len<best_len){best_len=ansQ_len;which=8;}
        if(force_d){which=3;best_len=d_best_len;}
        if(force_e){which=4;best_len=ansE_len;}
        if(force_f){which=5;best_len=ansF_len;}
        if(force_g){which=6;best_len=ansG_len;}
        fprintf(stderr,"chosen mode %d size %zu\n",which,best_len+9);
        size_t mod_len=0; uint8_t *mod=NULL;
        if(!force_d && !force_e && !force_f && !force_g){
            size_t sm_len=0; uint8_t *sm=n>1000000?NULL:smooth_encode(px,w,h,&sm_len);
            if(sm && sm_len+13<best_len+9 && sm_len+13<n*4+10){
                write_hp9(px,n,w,h,sm,sm_len);
                fprintf(stderr,"smooth size %zu\n",sm_len+13);
                free(sm); free(mod); return 0;
            }
            free(sm);
            size_t sp_len=0; uint8_t *sp=getenv("HP_NOSPLIT")?NULL:alpha_split_encode(argv[0],px,w,h,&sp_len);
            if(sp && sp_len+13<best_len+9 && sp_len+13<n*4+10){
                write_hp9(px,n,w,h,sp,sp_len);
                fprintf(stderr,"alpha-split size %zu\n",sp_len+13);
                free(sp); free(mod); return 0;
            }
            free(sp);
            mod=getenv("HP_MODULAR")?modular_encode(px,w,h,&mod_len):NULL;
            if(getenv("HP_MODLOG")) fprintf(stderr,"modular candidate %zu\n", mod?mod_len+13:0);
            if(mod && mod_len+13<best_len+9 && mod_len+13<n*4+10){
                write_hp9(px,n,w,h,mod,mod_len);
                fprintf(stderr,"modular size %zu\n",mod_len+13);
                free(mod); return 0;
            }
            free(mod);
        }
        int mode_b=which==1, mode_c=which==2, mode_d=which==3,
            mode_e=which==4, mode_f=which==5, mode_g=which==6||which==7;
        int ca=const_alpha(px,n);
        if(ca>=0 && best_len+9>=n*3+10 && !force_d && !force_e && !force_f && !force_g){
            write_stored_rgb(px,n,w,h,ca);
            fprintf(stderr,"stored-rgb size %zu\n",n*3+10); return 0; }
        int stored = best_len + 9 >= n*4;
        int g_wp_used=0;
        if(mode_g && which==6 && ansG_len>8){
            /* blob stores g_pred after split/ctx flags; scan is unnecessary:
               g_encode leaves the winning predictor in the payload header. */
            g_wp_used = g_file_v7;
        }
        uint8_t ver = (uint8_t)((which==8 || g_wp_used) ? '7' : '6');
        uint8_t hdr[9]={'H','P',ver,(uint8_t)((mode_d&&d_best>0&&!stored)?1:0),
                        (uint8_t)w,(uint8_t)(w>>8),
                        (uint8_t)h,(uint8_t)(h>>8),
                        (uint8_t)(stored?1:(which==8?16:((mode_g<<1)|((mode_g&&g_g_banded)<<2)|(mode_b<<3)|(mode_c<<4)|(mode_d<<5)|(mode_e<<6)|(mode_f<<7))))};
        fwrite(hdr,1,9,stdout);
        if(stored) fwrite(px,4,n,stdout);
        else if(mode_b) fwrite(zout,1,zlen,stdout);
        else if(mode_c) fwrite(ec.out,1,ec.out_len,stdout);
        else if(mode_d) fwrite(d_buf[d_best],1,d_best_len,stdout);
        else if(mode_e) fwrite(ansE,1,ansE_len,stdout);
        else if(mode_f) fwrite(ansF,1,ansF_len,stdout);
        else if(which==7) fwrite(ansP,1,ansP_len,stdout);
        else if(which==8) fwrite(ansQ,1,ansQ_len,stdout);
        else if(mode_g) fwrite(ansG,1,ansG_len,stdout);
        else fwrite(e.out,1,e.out_len,stdout);
        return 0;
    } else {
        uint8_t hdr[9];
        if(fread(hdr,1,9,stdin)!=9||memcmp(hdr,"HP",2)||(hdr[2]!='4'&&hdr[2]!='5'&&hdr[2]!='6'&&hdr[2]!='7'&&hdr[2]!='9')){ fprintf(stderr,"bad header\n"); return 1; }
        int w=hdr[4]|(hdr[5]<<8), h=hdr[6]|(hdr[7]<<8);
        int stored=hdr[8]&1;
        if(w<1||h<1){ fprintf(stderr,"bad dimensions\n"); return 1; }
        size_t n=(size_t)w*(size_t)h;
        if(n>(size_t)64*1024*1024){ fprintf(stderr,"image too large\n"); return 1; }
        uint32_t *px=malloc(n*4);
        if(!px){ fprintf(stderr,"oom\n"); return 1; }
        if(stored && (hdr[8]&8)){ /* stored RGB + constant alpha */
            int alpha=fgetc(stdin); if(alpha==EOF) return 1;
            uint8_t *b=(uint8_t*)px;
            for(size_t i=0;i<n;i++){ if(fread(b+i*4,1,3,stdin)!=3) return 1; b[i*4+3]=(uint8_t)alpha; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(stored){
            if(fread(px,4,n,stdin)!=n) return 1;
            fwrite(px,4,n,stdout); return 0;
        }
        size_t cap=1<<20,len=0; uint8_t *data=malloc(cap);
        size_t r; while((r=fread(data+len,1,cap-len,stdin))>0){
            len+=r; if(len==cap){cap*=2;data=realloc(data,cap);} }
        if(hdr[2]=='9'){
            if(len<4){ fprintf(stderr,"short modular\n"); return 1; }
            size_t plen=len-4;
            int bad;
            if(hdr[3]==1){
                if(!plen || data[0]!=0x42 || plen<9){ fprintf(stderr,"bad 16-bit stream\n"); return 1; }
                size_t p=1;
                uint32_t hl=data[p]|(data[p+1]<<8)|(data[p+2]<<16)|(data[p+3]<<24); p+=4;
                if(p+hl+4>plen) return 1;
                const uint8_t *hb=data+p; p+=hl;
                uint32_t ll=data[p]|(data[p+1]<<8)|(data[p+2]<<16)|(data[p+3]<<24); p+=4;
                if(p+ll!=plen) return 1;
                uint32_t *hi=malloc(n*4), *lo=malloc(n*4);
                if(decode_self(argv[0],hb,hl,hi,n) || decode_self(argv[0],data+p,ll,lo,n)){
                    fprintf(stderr,"bad 16-bit planes\n"); return 1; }
                uint16_t *out=malloc(n*8);
                for(size_t i=0;i<n;i++) for(int c=0;c<4;c++)
                    out[i*4+c]=(uint16_t)((((hi[i]>>(8*c))&255)<<8) | ((lo[i]>>(8*c))&255));
                uint32_t want=(uint32_t)data[plen]|((uint32_t)data[plen+1]<<8)|((uint32_t)data[plen+2]<<16)|((uint32_t)data[plen+3]<<24);
                if(want!=crc32_bytes((const uint8_t*)out,n*8)){ fprintf(stderr,"checksum mismatch\n"); return 1; }
                fwrite(out,2,n*4,stdout); return 0;
            }
            if(plen && data[0]==0x40) bad=smooth_decode(data,plen,px,w,h);
            else if(plen && data[0]==0x41) bad=alpha_split_decode(argv[0],data,plen,px,w,h);
            else bad=modular_decode(data,plen,px,w,h);
            if(bad){ fprintf(stderr,"bad modular\n"); return 1; }
            uint32_t want=(uint32_t)data[plen]|((uint32_t)data[plen+1]<<8)|((uint32_t)data[plen+2]<<16)|((uint32_t)data[plen+3]<<24);
            uint32_t got=crc32_bytes((const uint8_t*)px,n*4);
            if(want!=got){ fprintf(stderr,"checksum mismatch\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        int16_t *planes[NCH];
        for(int c=0;c<NCH;c++) planes[c]=calloc(n,2);
        if(hdr[8]&8){ /* mode B */
            unsigned long long rlen=ZSTD_getFrameContentSize(data,len);
            if(ZSTD_isError(rlen)||rlen==(unsigned long long)-1||rlen>(unsigned long long)n*NCH*5ull+16)
                return 1;
            uint8_t *rs=malloc((size_t)rlen?(size_t)rlen:1);
            if(!rs) return 1;
            if(ZSTD_isError(ZSTD_decompress(rs,(size_t)rlen,data,len))) return 1;
            size_t p=0;
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                    size_t i=(size_t)y*w+x;
                    int m=0,sh=0; uint8_t bb;
                    do{
                        if(p>=(size_t)rlen || sh>28) return 1;
                        bb=rs[p++]; m|=(bb&127)<<sh; sh+=7;
                    }while(bb&128);
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0;
                    pl[i]=med(a,b,c)+res;
                }
            }
            for(size_t i=0;i<n;i++) px[i]=planes_to_px(planes,i);
            fwrite(px,4,n,stdout);
            return 0;
        }

        if(hdr[8]&32){ /* mode D / D+ */
            DCfg cfg=d_cfg_orig();
            const uint8_t *dp=data; size_t dl=len;
            if(hdr[3]==1){
                if(len<16){ fprintf(stderr,"short D+ cfg\n"); return 1; }
                if(data[1]!=TILE||data[2]!=0||data[5]!=0||data[6]!=0||
                   (data[10]!=0&&data[10]!=12)){
                    fprintf(stderr,"unsupported D+ cfg\n"); return 1; }
                cfg.xf=data[0]; cfg.adapt=data[3]; cfg.ctxmask=data[4];
                cfg.score=data[7]; cfg.bonus2=data[8];
                cfg.qmode=data[11]; cfg.ctx2=data[12];
                dp=data+16; dl=len-16;
            } else if(hdr[3]!=0){
                fprintf(stderr,"bad hdr[3]=%d for mode D\n",hdr[3]); return 1;
            }
            if(decode_d(dp,dl,px,w,h,&cfg)){
                fprintf(stderr,"invalid D cfg\n"); return 1; }
            fwrite(px,4,n,stdout);
            return 0;
        }

        if(hdr[2]=='7' && hdr[8]==16){
            if(palette_decode_compact(data,len,px,w,h)){ fprintf(stderr,"bad compact palette\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if((hdr[2]=='6'||hdr[2]=='7')&&(hdr[8]&2)){ /* mode G */
            if(hdr[8]&4){ /* banded */
                if(len<1) return 1;
                int nb=data[0]; size_t p=1; int y0=0;
                if(nb<1||nb>h) return 1;
                for(int bnd=0;bnd<nb;bnd++){
                    if(p+6>len) return 1;
                    int rows=data[p]|(data[p+1]<<8); p+=2;
                    uint32_t blen; memcpy(&blen,data+p,4); p+=4;
                    if(rows<1 || y0+rows>h || p+blen>len) return 1;
                    int16_t *bplanes[NCH];
                    for(int c=0;c<NCH;c++) bplanes[c]=planes[c]+(size_t)y0*w;
                    if(decode_g(data+p,blen,px+(size_t)y0*w,bplanes,w,rows)) return 1;
                    p+=blen; y0+=rows;
                }
            } else if(decode_g(data,len,px,planes,w,h)) return 1;
            fwrite(px,4,n,stdout);
            return 0;
        }
        if(hdr[8]&192){ /* mode E (64) / F (128): rANS */
            AnsPayload ap;
            if(!ans_parse(data,len,&ap)) return 1;
            RDec rd; rans_dec_init(&rd,ap.ans,ap.ans_len);
            BitRd br={ap.extra,0,ap.extra_len,0};
            if(hdr[8]&128){ /* F: plane order */
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int prev_err=0;
                    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                        size_t i=(size_t)y*w+x;
                        int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                            dd=(y&&x+1<w)?pl[i-w+1]:b;
                        int sign, ctx=context_of(a,b,c,dd,&sign);
                        int ctxe=g_ctx4?(ch*NCTX+ctx)*4+err_bucket(prev_err):ch*NCTX+ctx;
                        if(ctxe<0||ctxe>=ap.nctx) return 1;
                        int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]]);
                        int m=hyb_decode(t,&br);
                        int res=(m%2==0)?m/2:-(m/2)-1;
                        pl[i]=med(a,b,c)+res*sign;
                        prev_err=m/2;
                    }
                }
                for(size_t i=0;i<n;i++) px[i]=planes_to_px(planes,i);
                if(rd.err||br.err) return 1;
                fwrite(px,4,n,stdout);
                return 0;
            }
            /* E: token stream; small hists at Kc+0..5 */
            memset(color_cache,0,sizeof(color_cache));
            int prev_tok=2, prev_err[4]={0,0,0,0};
            size_t i=0;
            long evn=0;
            while(i<n){
                int tok=rans_dec_sym(&rd,&ap.hists[ap.Kc+prev_tok]);
                if(getenv("HP_TRACE")&&evn<30) fprintf(stderr,"DEC ev%ld tok%d i%zu\n",evn,tok,i);
                evn++;
                if(tok==0){
                    int mlen=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+3]),&br)+1;
                    int cls=rans_dec_sym(&rd,&ap.hists[ap.Kc+4]);
                    int dist = cls==4 ?
                        hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+5]),&br) :
                        cls==0?1:cls==1?w-1:cls==2?w:w+1;
                    if(dist<1 || (size_t)dist>i || mlen<1 || (size_t)mlen>n-i) return 1;
                    for(int k=0;k<mlen;k++){
                        px[i]=px[i-dist];
                        px_to_planes(px[i],planes,i);
                        color_cache[cache_idx_of(px[i])]=px[i];
                        i++;
                    }
                } else if(tok==1){
                    int cidx=rans_dec_sym(&rd,&ap.hists[ap.Kc+6]);
                    px[i]=color_cache[cidx];
                    px_to_planes_x(px[i],planes,i,g_xform);
                    i++;
                } else {
                    int x=(int)(i%w), y=(int)(i/w);
                    int ms[4];
                    for(int ch=0;ch<NCH;ch++){
                        int16_t *pl=planes[ch];
                        int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                            dd=(y&&x+1<w)?pl[i-w+1]:b;
                        int sign, ctx=context_of(a,b,c,dd,&sign);
                        int bucket = ch<2 ? err_bucket(prev_err[ch])
                                          : err_bucket(ms[1]/2);
                        int ctxe=g_ctx4?(ch*NCTX+ctx)*4+bucket:ch*NCTX+ctx;
                        int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]]);
                        int m=hyb_decode(t,&br);
                        ms[ch]=m;
                        int res=(m%2==0)?m/2:-(m/2)-1;
                        pl[i]=med(a,b,c)+res*sign;
                    }
                    for(int ch=0;ch<NCH;ch++) prev_err[ch]=ms[ch]/2;
                    px[i]=planes_to_px(planes,i);
                    color_cache[cache_idx_of(px[i])]=px[i];
                    i++;
                }
                prev_tok=tok;
                if(rd.err||br.err) return 1;
            }
            if(rd.err||br.err) return 1;
            fwrite(px,4,n,stdout);
            return 0;
        }
        probs_init();
        if(hdr[8]&16){ /* mode C */
            Dec d; dec_init(&d,data,len);
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                    size_t i=(size_t)y*w+x;
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                        dd=(y&&x+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,dd,&sign);
                    int m=dec_residual(&d,ch,ctx);
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    pl[i]=med(a,b,c)+res*sign;
                }
            }
            for(size_t i=0;i<n;i++) px[i]=planes_to_px(planes,i);
            if(d.err) return 1;
            fwrite(px,4,n,stdout);
            return 0;
        }
        memset(color_cache,0,sizeof(color_cache));
        Dec d; dec_init(&d,data,len);
        int prev_tok=2;
        size_t i=0;
        while(i<n){
            if(dec_bit(&d,&tok_prob[prev_tok][0])){
                int mlen=dec_exp(&d,len_prob)+1;
                int dist=dec_dist(&d,w);
                if(d.err || dist<1 || (size_t)dist>i || mlen<1 || (size_t)mlen>n-i) return 1;
                for(int k=0;k<mlen;k++){
                    px[i]=px[i-dist];
                    px_to_planes(px[i],planes,i);
                    color_cache[cache_idx_of(px[i])]=px[i];
                    i++;
                }
                prev_tok=0;
            } else if(dec_bit(&d,&tok_prob[prev_tok][1])){
                int cidx=0;
                for(int b=CACHE_BITS-1;b>=0;b--)
                    if(dec_bit(&d,&cache_prob[b])) cidx|=1<<b;
                px[i]=color_cache[cidx];
                px_to_planes(px[i],planes,i);
                i++; prev_tok=1;
            } else {
                int x=(int)(i%w), y=(int)(i/w);
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                        dd=(y&&x+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,dd,&sign);
                    int m=dec_residual(&d,ch,ctx);
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    pl[i]=med(a,b,c)+res*sign;
                }
                px[i]=planes_to_px(planes,i);
                color_cache[cache_idx_of(px[i])]=px[i];
                i++; prev_tok=2;
            }
            if(d.err) return 1;
        }
        if(d.err) return 1;
        fwrite(px,4,n,stdout);
        return 0;
    }
}
