/* gradfix (work-gradfix, hdr[3]=39): smooth-gradient mode.
   Creator: Joshua Garrett Watts / Holowatts. Clean-room own code;
   no fm4/PAQ/libjxl/AGPL/GPL code.
   Diagnosis (held-out gradient hole, dev split): existing hosts use
   first-order predictors (MED/plane/avg sub-predictors, gradient
   contexts). On a steep smooth field the plane residual is the
   mixed second derivative (mean |r| ~1.5, H ~1.3-2.3 bits/sample
   clean) and no context recovers the curvature, so we paid ~34-38KB
   where a curvature-aware predictor pays ~10-12KB. A large causal
   stencil (rows -R..-1 x cols -R..R, current row -R..-1) with
   per-channel ridge-LS fitted weights averages rounding noise over
   ~40 neighbors and extrapolates curvature: interior residual
   H ~0.41-0.48 bits/sample clean dev. Weights are fitted on
   INTERIOR samples only (border fallback samples contaminate the
   Gram and cost ~0.15 bits/sample interior); border pixels use a
   second fitted weight set over clamped-fallback features.
   Model per channel: pred = mu + a*(m-mu) + sum_i w_i*(f_i-m),
   m=(L+T)/2, f_i = causal neighbor values (clamp fallback at
   borders). a,w quantized Q10, entropy-coded (adaptive exp coding,
   tap-ring contexts); mu 1 byte. Residual zigzag exp-coded with
   adaptive probs, contexts channel x gradient-bucket x border.
   All decode arithmetic integer fixed-point. Trial configs
   (R, tile) are exact-size tournamented inside the mode; the mode
   itself is a min-selection candidate vs merge15 => never-worse.
   Payload: cfg byte, [alpha byte if const], arith stream
   (weights for each set/channel, then pixel-major residuals).
   cfg: 0=R4 global, 1=R3 global, 2=R4 tile128, 3=R4 tile64,
        4=R6 global, 5=R4 global no-border-set, 6=R5 global,
        7=R7 global; +16 = const alpha (alpha byte follows cfg).
   Env (encode only): HP_GRADFIX_CFG=<n> single trial,
   HP_GRADFIX_ADAPT=<shift> residual adapt (default 4),
   HP_GF_LAM=<ridge scale x1000>, HP_GF_NOGATE=1. */
#define GF_MAXR 7
#define GF_MAXTAP (GF_MAXR*(2*GF_MAXR+1)+GF_MAXR) /* 60 */
#define GF_NF (GF_MAXTAP+1)
typedef struct { int R, tile, border; } GFCfg;
static int gf_lam_idx=3;
static const int gf_lams[8]={30,100,300,1000,3000,10000,30000,100000};
static const GFCfg gf_cfgs[8]={
    {4,0,1},{3,0,1},{4,128,1},{4,64,1},{6,0,1},{4,0,0},{5,0,1},{7,0,1}};
static int gf_ntap(int R){ return R*(2*R+1)+R; }
static void gf_taps(int R,int taps[][2]){
    int n=0;
    for(int dy=-R;dy<0;dy++)for(int dx=-R;dx<=R;dx++){
        taps[n][0]=dx; taps[n][1]=dy; n++; }
    for(int dx=-R;dx<0;dx++){ taps[n][0]=dx; taps[n][1]=0; n++; }
}
static int gf_is_border(int x,int y,int w,int R){
    return x<R||x>=w-R||y<R;
}
/* feature vector x2 (integers): f2[i]=2*v_i-(L+T), f2[ntap]=2*(m-mu)
   with m2=L+T; pred*2048 = 2048*mu + aq*(m2-2mu) + sum wq_i*f2[i]
   where aq,wq are Q10. px is RGBA uint32 array (decoded so far). */
static void gf_feat(const uint32_t*px,int w,int h,int x,int y,int ch,
                    int R,const int taps[][2],int ntap,int mu,
                    int32_t*f2,int *m2out){
    int sh=ch*8;
    int L=x>0?(int)((px[(size_t)y*w+x-1]>>sh)&255)
             :(y>0?(int)((px[(size_t)(y-1)*w+x]>>sh)&255):128);
    int T=y>0?(int)((px[(size_t)(y-1)*w+x]>>sh)&255):L;
    int m2=L+T; *m2out=m2;
    for(int i=0;i<ntap;i++){
        int xx=x+taps[i][0], yy=y+taps[i][1], v;
        if(yy<0||yy>=h||xx<0||xx>=w||(taps[i][1]==0&&xx>=x)){
            int cx=xx<0?0:xx>=w?w-1:xx;
            int cy=yy<0?0:yy>y?y:yy;
            v=(cy==y&&cx>=x)?L:(int)((px[(size_t)cy*w+cx]>>sh)&255);
        } else v=(int)((px[(size_t)yy*w+xx]>>sh)&255);
        f2[i]=2*v-m2;
    }
    f2[ntap]=m2-2*mu;
    (void)R;
}
static int gf_pred(const int32_t*f2,const int32_t*wq,int ntap,int mu){
    int64_t s=2048LL*mu;
    for(int i=0;i<=ntap;i++) s+=(int64_t)wq[i]*f2[i];
    /* round to nearest, floor division for negatives */
    int64_t q=s+1024;
    int p=(int)(q>=0?q>>11:-((-q+2047)>>11));
    return p;
}
static int gf_gbucket(const uint32_t*px,int w,int x,int y,int ch){
    int sh=ch*8;
    int l1=x>0?(int)((px[(size_t)y*w+x-1]>>sh)&255):128;
    int l2=x>1?(int)((px[(size_t)y*w+x-2]>>sh)&255):l1;
    int t1=y>0?(int)((px[(size_t)(y-1)*w+x]>>sh)&255):l1;
    int t2=y>1?(int)((px[(size_t)(y-2)*w+x]>>sh)&255):t1;
    int g=abs(l1-l2)+abs(t1-t2);
    return g==0?0:g<=2?1:g<=5?2:g<=10?3:g<=20?4:g<=40?5:6;
}
/* ridge solve (Gauss-Jordan, partial pivot), n<=GF_NF */
static int gf_solve(double*G,double*b,double*w,int n,double lam){
    double A[GF_NF][GF_NF+1];
    for(int i=0;i<n;i++){ for(int j=0;j<n;j++)A[i][j]=G[i*n+j];
        A[i][i]+=lam; A[i][n]=b[i]; }
    for(int c=0;c<n;c++){
        int piv=c; double best=fabs(A[c][c]);
        for(int r=c+1;r<n;r++){ double v=fabs(A[r][c]);
            if(v>best){best=v;piv=r;} }
        if(best<1e-9) return 1;
        if(piv!=c)for(int j=c;j<=n;j++){
            double t=A[c][j];A[c][j]=A[piv][j];A[piv][j]=t; }
        double d=A[c][c];
        for(int r=0;r<n;r++){ if(r==c)continue;
            double f=A[r][c]/d; if(f==0)continue;
            for(int j=c;j<=n;j++)A[r][j]-=f*A[c][j]; }
    }
    for(int i=0;i<n;i++)w[i]=A[i][n]/A[i][i];
    return 0;
}
/* Gram cache: ridge trials share Grams (only the solve differs).
   Keyed by image pointer/dims/rect/channel; encode-only. */
typedef struct { const uint32_t*px; int w,h,ch,R,mu,x0,x1,y0,y1,wb;
                 long cap; int nf; long ns; double *G,*b; } GFGram;
static GFGram gf_grams[256]; static int gf_ngrams=0;
static void gf_gram_clear(const uint32_t*px,int w,int h){
    if(gf_ngrams&&gf_grams[0].px==px&&gf_grams[0].w==w&&gf_grams[0].h==h)
        return;
    for(int i=0;i<gf_ngrams;i++){ free(gf_grams[i].G); free(gf_grams[i].b); }
    gf_ngrams=0;
}
/* Fit one weight set: samples in rect [x0,x1)x[y0,y1) with
   borderflag==want_border (want_border<0: any). Returns 0 ok. */
static int gf_fit(const uint32_t*px,int w,int h,int ch,int R,
                  const int taps[][2],int ntap,int mu,
                  int x0,int x1,int y0,int y1,int want_border,
                  int32_t*wq){
    int nf=ntap+1;
    long cap=hp_env_int("HP_GF_CAP",g_tier==1?65536:1048576);
    gf_gram_clear(px,w,h);
    GFGram *gr=NULL;
    for(int i=0;i<gf_ngrams;i++){
        GFGram*g=&gf_grams[i];
        if(g->ch==ch&&g->R==R&&g->mu==mu&&g->x0==x0&&g->x1==x1&&
           g->y0==y0&&g->y1==y1&&g->wb==want_border&&g->cap==cap){
            gr=g; break; }
    }
    if(!gr){
        if(gf_ngrams>=256)return 1;
        gr=&gf_grams[gf_ngrams];
        gr->px=px;gr->w=w;gr->h=h;gr->ch=ch;gr->R=R;gr->mu=mu;
        gr->x0=x0;gr->x1=x1;gr->y0=y0;gr->y1=y1;gr->wb=want_border;
        gr->cap=cap;gr->nf=nf;
        gr->G=calloc((size_t)nf*nf,sizeof(double));
        gr->b=calloc(nf,sizeof(double));
        if(!gr->G||!gr->b){ free(gr->G);free(gr->b); return 1; }
        long area=(long)(x1-x0)*(y1-y0);
        int stride=1;
        while(area/(stride*stride)>cap) stride++;
        long ns=0; int32_t f2[GF_NF];
        for(int y=y0;y<y1;y+=stride)for(int x=x0;x<x1;x+=stride){
            if(want_border>=0&&gf_is_border(x,y,w,R)!=want_border)continue;
            int m2; gf_feat(px,w,h,x,y,ch,R,taps,ntap,mu,f2,&m2);
            double t=(int)((px[(size_t)y*w+x]>>(ch*8))&255)-mu;
            for(int i=0;i<nf;i++){ double fi=f2[i]*0.5; gr->b[i]+=fi*t;
                for(int j=i;j<nf;j++)gr->G[i*nf+j]+=fi*(f2[j]*0.5); }
            ns++;
        }
        gr->ns=ns;
        for(int i=0;i<nf;i++)for(int j=0;j<i;j++)
            gr->G[i*nf+j]=gr->G[j*nf+i];
        gf_ngrams++;
    }
    if(gr->ns<200)return 1;
    double *G=malloc(sizeof(double)*nf*nf);
    double *b=malloc(sizeof(double)*nf);
    if(!G||!b){ free(G);free(b); return 1; }
    memcpy(G,gr->G,sizeof(double)*nf*nf);
    memcpy(b,gr->b,sizeof(double)*nf);
    double trace=0; for(int i=0;i<nf;i++)trace+=G[i*nf+i];
    double lam_scale=(getenv("HP_GF_LAM")?hp_env_int("HP_GF_LAM",1000):gf_lams[gf_lam_idx&7])/1000.0;
    double lam=lam_scale*(trace/nf)*1e-6+1e-9;
    if(hp_env_int("HP_GF_LAMMODE",0)==1){
        double eps=hp_env_int("HP_GF_LAMREL",1000)*1e-9;
        for(int i=0;i<nf;i++)G[i*nf+i]*=(1.0+eps);
        lam=1e-9;
    }
    double wd[GF_NF];
    int rc=gf_solve(G,b,wd,nf,lam);
    free(G);free(b);
    if(rc) return 1;
    for(int i=0;i<ntap;i++){
        long v=lround(wd[i]*1024.0);
        if(v>8192)v=8192; if(v<-8192)v=-8192;
        wq[i]=(int32_t)v;
    }
    long va=lround((wd[ntap])*1024.0); /* a itself, ~1024 */
    if(va>8192)va=8192; if(va<-8192)va=-8192;
    wq[ntap]=(int32_t)va;
    return 0;
}
/* adaptive exp coding of zigzag values, own probs */
#define GF_WCTX 8
static void gf_enc_zz(Enc*e,uint16_t*P,int v){
    int m=v>=0?2*v:-2*v-1;
    if(m==0){ enc_bit(e,&P[0],0); return; }
    enc_bit(e,&P[0],1);
    int exp=0; while((1<<(exp+1))<=m)exp++;
    for(int i=0;i<exp;i++)enc_bit(e,&P[1+(i<10?i:10)],1);
    enc_bit(e,&P[1+(exp<10?exp:10)],0);
    for(int i=exp-1;i>=0;i--)enc_bit(e,&P[12+(i<11?i:11)],(m>>i)&1);
}
static int gf_dec_zz(Dec*d,uint16_t*P,int *ok){
    if(!dec_bit(d,&P[0]))return 0;
    int exp=0;
    while(dec_bit(d,&P[1+(exp<10?exp:10)])){ exp++; if(exp>14){*ok=0;return 0;} }
    int m=1<<exp;
    for(int i=exp-1;i>=0;i--)if(dec_bit(d,&P[12+(i<11?i:11)]))m|=1<<i;
    return (m&1)?-(m+1)/2:m/2;
}
static int gf_tap_ctx(const int taps[][2],int i,int ntap){
    if(i>=ntap)return 7;
    int dx=abs(taps[i][0]),dy=abs(taps[i][1]);
    int r=dx>dy?dx:dy; return r>6?6:r;
}
/* encode one cfg; abort_limit>0: return NULL if payload exceeds it */
static uint8_t* gf_encode_cfg(const uint32_t*px,int w,int h,int cfgidx,
                              int lamidx,int ca,size_t abort_limit,size_t*out_len){
    gf_lam_idx=lamidx&7;
    const GFCfg*cfg=&gf_cfgs[cfgidx&7];
    int R=cfg->R, ntap=gf_ntap(R), nf=ntap+1;
    int taps[GF_MAXTAP][2]; gf_taps(R,taps);
    int nch=ca>=0?3:4;
    int ntx=cfg->tile?(w+cfg->tile-1)/cfg->tile:1;
    int nty=cfg->tile?(h+cfg->tile-1)/cfg->tile:1;
    int nsets=ntx*nty+(cfg->border?1:0);
    /* weights[set][ch][nf], mu[ch] */
    int32_t *weights=calloc((size_t)nsets*4*GF_NF,sizeof(int32_t));
    int mu[4]={128,128,128,128};
    if(!weights)return NULL;
    size_t n=(size_t)w*h;
    for(int ch=0;ch<nch;ch++){
        double s=0; for(size_t i=0;i<n;i++)s+=(px[i]>>(ch*8))&255;
        mu[ch]=(int)lround(s/(double)n);
        if(mu[ch]<0)mu[ch]=0; if(mu[ch]>255)mu[ch]=255;
    }
    for(int ty=0;ty<nty;ty++)for(int tx=0;tx<ntx;tx++){
        int set=ty*ntx+tx;
        int x0=cfg->tile?tx*cfg->tile:0, x1=cfg->tile?x0+cfg->tile:w;
        int y0=cfg->tile?ty*cfg->tile:0, y1=cfg->tile?y0+cfg->tile:h;
        if(x1>w)x1=w; if(y1>h)y1=h;
        for(int ch=0;ch<nch;ch++){
            int32_t*wq=&weights[((size_t)set*4+ch)*GF_NF];
            /* interior samples only */
            if(gf_fit(px,w,h,ch,R,(const int(*)[2])taps,ntap,mu[ch],
                      x0,x1,y0,y1,0,wq)){
                if(gf_fit(px,w,h,ch,R,(const int(*)[2])taps,ntap,mu[ch],
                          0,w,0,h,0,wq)){
                    memset(wq,0,sizeof(int32_t)*GF_NF); wq[ntap]=1024;
                }
            }
        }
    }
    if(cfg->border){
        int set=ntx*nty;
        for(int ch=0;ch<nch;ch++){
            int32_t*wq=&weights[((size_t)set*4+ch)*GF_NF];
            if(gf_fit(px,w,h,ch,R,(const int(*)[2])taps,ntap,mu[ch],
                      0,w,0,h,1,wq)){
                memcpy(wq,&weights[(size_t)ch*GF_NF],
                       sizeof(int32_t)*GF_NF);
            }
        }
    }
    Enc e={0}; e.range=0xFFFFFFFFu; e.cache=0; e.cache_len=1;
    int saved_shift=g_adapt_shift, saved_floor=g_prob_floor,
        saved_num=g_adapt_num, saved_esc=g_esc_on;
    g_esc_on=0; g_adapt_num=1; g_prob_floor=8;
    /* weights stream, adapt shift 5 */
    g_adapt_shift=5;
    static uint16_t wprobs[GF_WCTX][24];
    for(int i=0;i<GF_WCTX;i++)for(int j=0;j<24;j++)wprobs[i][j]=2048;
    for(int set=0;set<nsets;set++)for(int ch=0;ch<nch;ch++){
        int32_t*wq=&weights[((size_t)set*4+ch)*GF_NF];
        for(int i=0;i<nf;i++){
            int v=(i==ntap)?wq[i]-1024:wq[i];
            gf_enc_zz(&e,wprobs[gf_tap_ctx((const int(*)[2])taps,i,ntap)],v);
        }
    }
    if(getenv("HP_GF_DEBUG"))fprintf(stderr,"gf weights bytes=%zu sets=%d\n",e.out_len,nsets);
    /* residuals */
    g_adapt_shift=hp_env_int("HP_GRADFIX_ADAPT",5);
    if(g_adapt_shift<1)g_adapt_shift=1; if(g_adapt_shift>8)g_adapt_shift=8;
    static uint16_t rprobs[4][7][2][2][24];
    int pinit=hp_env_int("HP_GF_PINIT",1024);
    int ctxbit=hp_env_int("HP_GF_CTXBIT",1);
    for(int a=0;a<4;a++)for(int b2=0;b2<7;b2++)for(int c=0;c<2;c++)
        for(int d2=0;d2<2;d2++)for(int j=0;j<24;j++)
            rprobs[a][b2][c][d2][j]=(j==0?pinit:2048);
    int32_t f2[GF_NF];
    for(int y=0;y<h;y++){
        if(abort_limit&&e.out_len>abort_limit){
            free(e.out); free(weights);
            g_adapt_shift=saved_shift; g_prob_floor=saved_floor;
            g_adapt_num=saved_num; g_esc_on=saved_esc;
            return NULL;
        }
        for(int x=0;x<w;x++){
            int border=gf_is_border(x,y,w,R);
            int set=(cfg->border&&border)?ntx*nty
                :(cfg->tile?(y/cfg->tile)*ntx+(x/cfg->tile):0);
            uint32_t pix=px[(size_t)y*w+x];
            for(int ch=0;ch<nch;ch++){
                int m2; gf_feat(px,w,h,x,y,ch,R,(const int(*)[2])taps,
                                ntap,mu[ch],f2,&m2);
                int32_t*wq=&weights[((size_t)set*4+ch)*GF_NF];
                int pred=gf_pred(f2,wq,ntap,mu[ch]);
                int r=(int)((pix>>(ch*8))&255)-pred;
                int gb=gf_gbucket(px,w,x,y,ch);
                int cb=ctxbit==1?(pred>=mu[ch]):ctxbit==2?(m2>=2*mu[ch]):0;
                gf_enc_zz(&e,rprobs[ch][gb][border][cb],r);
            }
        }
    }
    /* flush range coder */
    for(int i=0;i<5;i++)enc_shift(&e); /* flush, as other hosts */
    g_adapt_shift=saved_shift; g_prob_floor=saved_floor;
    g_adapt_num=saved_num; g_esc_on=saved_esc;
    free(weights);
    /* payload: cfg byte, [alpha], mu[4] (only nch used, store 4 for
       simplicity of parse? store nch), stream */
    size_t plen=1+(ca>=0?1:0)+nch+e.out_len;
    uint8_t*out=malloc(plen);
    if(!out){ free(e.out); return NULL; }
    size_t o=0;
    out[o++]=(uint8_t)((cfgidx&7)|(ca>=0?16:0)|((lamidx&7)<<5));
    if(ca>=0)out[o++]=(uint8_t)ca;
    for(int ch=0;ch<nch;ch++)out[o++]=(uint8_t)mu[ch];
    memcpy(out+o,e.out,e.out_len); o+=e.out_len;
    free(e.out);
    *out_len=o;
    return out;
}
static uint8_t* gradfix_encode(const uint32_t*px,int w,int h,
                               size_t abort_limit,size_t*out_len,
                               int*cfg_out){
    int ca=const_alpha(px,(size_t)w*h);
    int single=hp_env_int("HP_GRADFIX_CFG",-1);
    int single_lam=hp_env_int("HP_GF_LAMIDX",3);
    /* (cfg,lamidx) trials: ridge choice is erratic per image
       (ill-conditioned Gram), so tournament it exactly */
    static const int trials_arch[][2]={{6,3},{6,2},{6,4},{0,3},{2,3}};
    static const int trials_fast[][2]={{6,3},{0,3}};
    const int (*trials)[2]=g_tier==1?trials_fast:trials_arch;
    int ntr=single>=0?1:(g_tier==1?2:5);
    uint8_t*best=NULL; size_t best_len=0; int best_cfg=-1;
    for(int t=0;t<ntr;t++){
        int ci=single>=0?single&7:trials[t][0];
        int li=single>=0?single_lam:trials[t][1];
        size_t len=0;
        size_t lim=abort_limit;
        if(best&&(!lim||best_len<lim))lim=best_len;
        uint8_t*p=gf_encode_cfg(px,w,h,ci,li,ca,lim,&len);
        fprintf(stderr,"cand gradfix cfg%d lam%d size=%zu\n",ci,gf_lams[li&7],p?len+9:0);
        if(p&&(!best||len<best_len)){
            free(best);best=p;best_len=len;best_cfg=ci;
        } else free(p);
        (void)0;
    }
    if(cfg_out)*cfg_out=best_cfg;
    *out_len=best_len;
    return best;
}
static int gradfix_decode(const uint8_t*data,size_t len,uint32_t*px,
                          int w,int h){
    if(len<2)return 1;
    int cfgidx=data[0]&7, ca=(data[0]&16)?1:0;
    if(data[0]&0x08)return 1;
    const GFCfg*cfg=&gf_cfgs[cfgidx];
    int R=cfg->R, ntap=gf_ntap(R), nf=ntap+1;
    int taps[GF_MAXTAP][2]; gf_taps(R,taps);
    int nch=ca?3:4;
    size_t o=1; int alpha=255;
    if(ca){ if(len<2)return 1; alpha=data[o++]; }
    if(len<o+(size_t)nch)return 1;
    int mu[4]={128,128,128,128};
    for(int ch=0;ch<nch;ch++)mu[ch]=data[o++];
    int ntx=cfg->tile?(w+cfg->tile-1)/cfg->tile:1;
    int nty=cfg->tile?(h+cfg->tile-1)/cfg->tile:1;
    int nsets=ntx*nty+(cfg->border?1:0);
    if(nsets>4096)return 1;
    int32_t *weights=calloc((size_t)nsets*4*GF_NF,sizeof(int32_t));
    if(!weights)return 1;
    Dec d; dec_init(&d,data+o,len-o);
    int saved_shift=g_adapt_shift, saved_floor=g_prob_floor,
        saved_num=g_adapt_num, saved_esc=g_esc_on;
    g_esc_on=0; g_adapt_num=1; g_prob_floor=8; g_adapt_shift=5;
    static uint16_t wprobs[GF_WCTX][24];
    for(int i=0;i<GF_WCTX;i++)for(int j=0;j<24;j++)wprobs[i][j]=2048;
    int ok=1;
    for(int set=0;set<nsets&&ok;set++)for(int ch=0;ch<nch&&ok;ch++){
        int32_t*wq=&weights[((size_t)set*4+ch)*GF_NF];
        for(int i=0;i<nf;i++){
            int v=gf_dec_zz(&d,wprobs[gf_tap_ctx((const int(*)[2])taps,
                                                 i,ntap)],&ok);
            if(!ok||v>16384||v<-16384){ ok=0; break; }
            wq[i]=(i==ntap)?v+1024:v;
        }
    }
    if(!ok){ free(weights);
        g_adapt_shift=saved_shift;g_prob_floor=saved_floor;
        g_adapt_num=saved_num;g_esc_on=saved_esc; return 1; }
    /* adapt shift must match encoder default; stored implicitly:
       encoder env override is a probing knob only, files made with
       it are not part of the format (documented). */
    g_adapt_shift=5;
    static uint16_t rprobs[4][7][2][2][24];
    int pinit=hp_env_int("HP_GF_PINIT",1024);
    int ctxbit=hp_env_int("HP_GF_CTXBIT",1);
    for(int a=0;a<4;a++)for(int b2=0;b2<7;b2++)for(int c=0;c<2;c++)
        for(int d2=0;d2<2;d2++)for(int j=0;j<24;j++)
            rprobs[a][b2][c][d2][j]=(j==0?pinit:2048);
    int32_t f2[GF_NF];
    for(int y=0;y<h&&ok;y++)for(int x=0;x<w&&ok;x++){
        int border=gf_is_border(x,y,w,R);
        int set=(cfg->border&&border)?ntx*nty
            :(cfg->tile?(y/cfg->tile)*ntx+(x/cfg->tile):0);
        uint32_t pix=ca?((uint32_t)alpha<<24):0;
        for(int ch=0;ch<nch;ch++){
            int m2; gf_feat(px,w,h,x,y,ch,R,(const int(*)[2])taps,
                            ntap,mu[ch],f2,&m2);
            int32_t*wq=&weights[((size_t)set*4+ch)*GF_NF];
            int pred=gf_pred(f2,wq,ntap,mu[ch]);
            int gb=gf_gbucket(px,w,x,y,ch);
            int cb=ctxbit==1?(pred>=mu[ch]):ctxbit==2?(m2>=2*mu[ch]):0;
            int r=gf_dec_zz(&d,rprobs[ch][gb][border][cb],&ok);
            if(!ok||r>1024||r<-1024){ ok=0; break; }
            int v=pred+r;
            if(v<0||v>255){ ok=0; break; }
            pix|=(uint32_t)v<<(ch*8);
        }
        px[(size_t)y*w+x]=pix;
    }
    free(weights);
    g_adapt_shift=saved_shift;g_prob_floor=saved_floor;
    g_adapt_num=saved_num;g_esc_on=saved_esc;
    return ok?0:1;
}
/* smooth scout: plane-residual vs gradient energy on a sample.
   Smooth steep fields: large gradients, small plane residual.
   Photo/texture: plane residual comparable to gradient. */
static int gradfix_scout(const uint32_t*px,int w,int h){
    if(w<16||h<16)return 0;
    double sr=0,sg=0; long cnt=0;
    int ystep=h>128?h/128:1, xstep=w>128?w/128:1;
    for(int y=ystep;y<h;y+=ystep)for(int x=xstep;x<w;x+=xstep){
        size_t i=(size_t)y*w+x;
        for(int ch=0;ch<3;ch++){
            int sh=ch*8;
            int cur=(px[i]>>sh)&255, L=(px[i-1]>>sh)&255,
                T=(px[i-w]>>sh)&255, TL=(px[i-w-1]>>sh)&255;
            sr+=abs(cur-(L+T-TL)); sg+=abs(L-TL)+abs(T-TL);
        }
        cnt++;
    }
    if(!cnt)return 0;
    double mr=sr/(cnt*3), mg=sg/(cnt*3);
    fprintf(stderr,"cand gradfix scout plane_resid=%.2f grad=%.2f\n",mr,mg);
    return mr<(g_tier==1?4.0:5.0)&&mg>1.0;
}
