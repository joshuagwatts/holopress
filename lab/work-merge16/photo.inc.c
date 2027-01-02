/* ---------- Mode P: fitted photo/footage predictor (work-photopred,
   hdr[3]=14) ----------
   Creator: Joshua Garrett Watts / Holowatts. Ideas only (fitted/weighted
   predictor + activity contexts + RCT variants, QLIC/fitted-predictor
   class), clean-room integer implementation; no AGPL/GPL/libjxl code.
   Per channel x activity-regime least-squares correction on top of MED:
   features are neighbor taps as diffs from MED, GAP/Paeth diffs,
   neighbor residuals (MED-residual or actual-residual feedback), and
   previous-channel residual/gradient cross terms. Weights quantized
   Q8 int16, shipped zstd-compressed and counted. Residuals coded with
   the existing clustered-histogram rANS (ans_build) under activity x
   prev-residual x max-neighbor-residual contexts. Constant planes
   elided. Decode is integer-only; header carries every parameter. */
#define PH_MAXF 64
typedef struct {
    int xf;        /* 0 YCoCg-R 1 subG 2 identity 3 subR 4 subB */
    int regimes;   /* 1,4,8,16 activity regimes (x3 if dirsplit) */
    int dirsplit;  /* regime *= direction class 3 */
    int feat;      /* bit0 corr9 (else corr6) bit1 blend bit2 nres
                      bit3 cross bit4 nres-actual (iterated fit)
                      bit5 cross-value (prev/plane0 level)
                      bit6 corr13 extra taps bit7 corr17 taps */
    int ctxmode;   /* 0 act16xprev4xmax4 1 act8xprev4xmax4
                      2 act16xprev4 3 act8xprev4xmax8 4 g729xprev2 */
    int irls;      /* IRLS iterations (Laplace weights) */
    int quant;     /* weight quantization denominator (256=Q8) */
    int ridge;     /* ridge * regime_count/1000 added to diagonal */
    int K;         /* rANS cluster K (0 = sweep 16,32,64) */
    int signflip;  /* flip residual sign by gradient sign */
    int bias;      /* per-context residual mean offset table */
    int feat2;     /* bit0 corr25 ring taps bit1 wide nres/cross
                      bit2 prev-prev cross bit3 radius5/6 ring
                      bit4 nonlinear prev level (fitpred) */
    int passes;    /* nres-actual fit passes (0=auto by tier) */
} PhCfg;
static PhCfg ph_cfg_default(void){
    PhCfg c={1,8,1,253,3,0,256,10,0,0,0,3}; return c;
}
static int ph_nfeat(const PhCfg*c){
    int f=(c->feat&1)?9:6;
    if(c->feat&2)f+=2;
    if(c->feat&4)f+=4;
    if(c->feat&8)f+=4;
    if(c->feat&32)f+=2;
    if(c->feat&64)f+=4;
    if(c->feat&128)f+=4;
    if(c->feat2&1)f+=8;
    if(c->feat2&2)f+=4;
    if(c->feat2&4)f+=4;
    if(c->feat2&8)f+=8;
    if(c->feat2&16)f+=2;
    return f; /* + intercept stored separately */
}
static int ph_nreg(const PhCfg*c){ return c->regimes*(c->dirsplit?3:1); }
static void ph_planes(uint32_t px,int16_t*planes[4],size_t i,int xf){
    int r=px&0xFF,g=(px>>8)&0xFF,b=(px>>16)&0xFF,a=(px>>24)&0xFF;
    planes[0][i]=(int16_t)a;
    if(xf==1){ planes[1][i]=g; planes[2][i]=r-g; planes[3][i]=b-g; }
    else if(xf==2){ planes[1][i]=r; planes[2][i]=g; planes[3][i]=b; }
    else if(xf==3){ planes[1][i]=r; planes[2][i]=g-r; planes[3][i]=b-r; }
    else if(xf==4){ planes[1][i]=b; planes[2][i]=r-b; planes[3][i]=g-b; }
    else { int co=r-b,t=b+(co>>1),cg=g-t,y=t+(cg>>1);
           planes[1][i]=y; planes[2][i]=co; planes[3][i]=cg; }
}
static uint32_t ph_px(int16_t*planes[4],size_t i,int xf){
    int r,g,b;
    if(xf==1){ g=planes[1][i]; r=planes[2][i]+g; b=planes[3][i]+g; }
    else if(xf==2){ r=planes[1][i]; g=planes[2][i]; b=planes[3][i]; }
    else if(xf==3){ r=planes[1][i]; g=planes[2][i]+r; b=planes[3][i]+r; }
    else if(xf==4){ b=planes[1][i]; r=planes[2][i]+b; g=planes[3][i]+b; }
    else { int y=planes[1][i],co=planes[2][i],cg=planes[3][i];
           int t=y-(cg>>1); g=cg+t; b=t-(co>>1); r=b+co; }
    return (uint32_t)(r&0xFF)|((uint32_t)(g&0xFF)<<8)|
           ((uint32_t)(b&0xFF)<<16)|((uint32_t)(planes[0][i]&0xFF)<<24);
}
static int ph_act_bucket(int act){
    static const int th[15]={0,1,2,3,5,8,12,18,27,40,60,90,135,200,300};
    int b=0; while(b<15&&act>th[b]) b++;
    return b; /* 0..15 */
}
static int ph_bk4(int e){ return e==0?0:e<=2?1:e<=8?2:3; }
static int ph_bk8(int e){ return e==0?0:e<=1?1:e<=2?2:e<=4?3:e<=8?4:e<=16?5:e<=32?6:7; }
/* kodak2 level bucket 0..7: level planes (ch1, or identity xf)
   by brightness octile; diff planes by signed magnitude. Film/
   sensor noise is level-dependent, so level is a context and
   regime property. Decoder-reproducible from causal base. */
static int ph_lb(const PhCfg*c,int ch,int base){
    if(ch==1||c->xf==2){ int b=base<0?0:base>255?255:base; return b>>5; }
    return base<-32?0:base<-16?1:base<-6?2:base<0?3:
           base<6?4:base<16?5:base<32?6:7;
}
static int ph_sp7(int sr){ int mb=sr==0?0:(abs(sr)<=2?1:abs(sr)<=8?2:3);
    return 3+(sr>0?mb:-mb); }

/* Per-pixel context + features for one channel. res_prev = actual
   residuals of previous channel (or NULL); res_cur = residuals of this
   channel so far (actual, for nres-actual / maxerr ctx; may be NULL
   during first fit pass -> MED residuals used). planes[] all channels
   (previous channels fully known at decode; current channel causal). */
typedef struct {
    int base, act, regime, ctxbase; /* ctxbase: within-channel ctx */
    int feat[PH_MAXF];
    int sign;
} PhPx;
static void ph_pixel(const PhCfg*c,int16_t*planes[4],const int16_t*res_prev,
                     const int16_t*res_cur,const int16_t*medres_cur,
                     const int16_t*res_prev2,
                     int w,int h,int x,int y,int ch,PhPx*o){
    size_t i=(size_t)y*w+x;
    int16_t*pl=planes[ch];
    int W=x?pl[i-1]:0, N=y?pl[i-w]:0, NW=(x&&y)?pl[i-w-1]:0,
        NE=(y&&x+1<w)?pl[i-w+1]:N, NN=y>1?pl[i-2*w]:N, WW=x>1?pl[i-2]:W,
        NNE=(y>1&&x+1<w)?pl[i-2*w+1]:NN, WWW=x>2?pl[i-3]:WW,
        NNN=y>2?pl[i-3*w]:NN;
    int base=med(W,N,NW);
    o->base=base;
    int act=abs(W-NW)+abs(N-NW)+abs(NE-N)+abs(W-WW)+abs(N-NN);
    o->act=ph_act_bucket(act);
    int reg=c->regimes>1?o->act/(16/c->regimes):0;
    if(reg>=c->regimes)reg=c->regimes-1;
    if(c->dirsplit){
        int dh=abs(W-NW),dv=abs(N-NW);
        int d=dh>dv*2?0:dv>dh*2?1:2;
        reg=reg*3+d;
    }
    o->regime=reg;
    /* gradient sign (context_of convention) */
    { int sign; context_of(W,N,NW,NE,&sign); o->sign=sign; }
    int f=0;
    int taps9[9]={W,N,NW,NE,NN,WW,NNE,WWW,NNN};
    int nt=(c->feat&1)?9:6;
    for(int t=0;t<nt;t++) o->feat[f++]=taps9[t]-base;
    if(c->feat&2){
        int dh=abs(W-NW)+abs(N-NE)+abs(N-NN);
        int dv=abs(W-WW)+abs(NW-N)+abs(NE-N);
        int gp=(dv-dh>80)?W:(dh-dv>80)?N:(W+N)/2+(NE-NW)/4;
        int p=W+N-NW,pa=abs(p-W),pb=abs(p-N),pc=abs(p-NW);
        int paeth=(pa<=pb&&pa<=pc)?W:(pb<=pc?N:NW);
        o->feat[f++]=gp-base; o->feat[f++]=paeth-base;
    }
    if(c->feat&4){
        const int16_t*rr=(c->feat&16)&&res_cur?res_cur:medres_cur;
        o->feat[f++]=x?rr[i-1]:0;
        o->feat[f++]=y?rr[i-w]:0;
        o->feat[f++]=(x&&y)?rr[i-w-1]:0;
        o->feat[f++]=(y&&x+1<w)?rr[i-w+1]:(y?rr[i-w]:0);
    }
    if(c->feat&8){
        if(ch>0&&res_prev){
            int16_t*pv=planes[ch-1];
            int pW=x?pv[i-1]:0,pN=y?pv[i-w]:0,pNW=(x&&y)?pv[i-w-1]:0;
            int pbase=med(pW,pN,pNW);
            o->feat[f++]=pv[i]-pbase;   /* prev MED residual */
            o->feat[f++]=res_prev[i];   /* prev actual residual */
            o->feat[f++]=pW-pbase;
            o->feat[f++]=pN-pbase;
        } else { o->feat[f++]=0; o->feat[f++]=0; o->feat[f++]=0;
                 o->feat[f++]=0; }
    }
    if(c->feat&64){
        int NW2=(x>1&&y)?pl[i-w-2]:NW, N2W=(x&&y>1)?pl[i-2*w-1]:NN,
            N2E=(y>1&&x+1<w)?pl[i-2*w+1]:NNE, NE2=(y&&x+2<w)?pl[i-w+2]:NE;
        o->feat[f++]=NW2-base; o->feat[f++]=N2W-base;
        o->feat[f++]=N2E-base; o->feat[f++]=NE2-base;
    }
    if(c->feat&128){
        int A=(x>2&&y)?pl[i-w-3]:NW, B=(x&&y>2)?pl[i-3*w-1]:NN,
            C=(y>1&&x+2<w)?pl[i-2*w+2]:NNE, D=(x>1&&y>1)?pl[i-2*w-2]:NW;
        o->feat[f++]=A-base; o->feat[f++]=B-base;
        o->feat[f++]=C-base; o->feat[f++]=D-base;
    }
    if(c->feat2&1){
        static const int off[8][2]={{-3,-2},{-2,-3},{3,-1},{3,-2},
                                    {-4,0},{0,-4},{1,-3},{-3,-3}};
        for(int t=0;t<8;t++){
            int xx=x+off[t][0], yy=y+off[t][1];
            int v=(xx>=0&&xx<w&&yy>=0)?pl[(size_t)yy*w+xx]:base;
            o->feat[f++]=v-base;
        }
    }
    if(c->feat2&2){
        const int16_t*rr=(c->feat&16)&&res_cur?res_cur:medres_cur;
        o->feat[f++]=x>1?rr[i-2]:0;
        o->feat[f++]=y>1?rr[i-2*w]:0;
        if(ch>0){
            int16_t*pv=planes[ch-1];
            int pW=x?pv[i-1]:0,pN=y?pv[i-w]:0,pNW=(x&&y)?pv[i-w-1]:0;
            int pbase=med(pW,pN,pNW);
            o->feat[f++]=((x&&y)?pv[i-w-1]:0)-pbase;
            o->feat[f++]=((y&&x+1<w)?pv[i-w+1]:pN)-pbase;
        } else { o->feat[f++]=0; o->feat[f++]=0; }
    }
    if(c->feat2&4){ /* prev-prev channel cross (work-fitpred) */
        if(ch>1){
            int16_t*pv=planes[ch-2];
            int pW=x?pv[i-1]:0,pN=y?pv[i-w]:0,pNW=(x&&y)?pv[i-w-1]:0;
            o->feat[f++]=pv[i]-med(pW,pN,pNW);
            o->feat[f++]=res_prev2?res_prev2[i]:0;
            o->feat[f++]=pv[i]-128;
            o->feat[f++]=pW-med(pW,pN,pNW);
        } else { o->feat[f++]=0;o->feat[f++]=0;o->feat[f++]=0;o->feat[f++]=0; }
    }
    if(c->feat2&8){ /* radius 5/6 ring taps (work-fitpred) */
        static const int off[8][2]={{-5,0},{0,-5},{-4,-2},{-2,-4},
                                    {4,-1},{4,-2},{-3,-4},{1,-4}};
        for(int t=0;t<8;t++){
            int xx=x+off[t][0], yy=y+off[t][1];
            int v=(xx>=0&&xx<w&&yy>=0)?pl[(size_t)yy*w+xx]:base;
            o->feat[f++]=v-base;
        }
    }
    if(c->feat2&16){ /* nonlinear prev level (work-fitpred) */
        int lv=ch>0?planes[ch-1][i]-128:0;
        o->feat[f++]=(lv*lv)>>7;
        o->feat[f++]=abs(lv);
    }
    if(c->feat&32){
        if(ch>0){ o->feat[f++]=planes[ch-1][i]-128;
                  o->feat[f++]=ch>1?planes[0][i]-128:0; }
        else { o->feat[f++]=0; o->feat[f++]=0; }
    }
    /* context */
    int prev=ch>0&&res_prev?abs(res_prev[i]):0;
    int mx=0;
    if(res_cur){
        int e;
        e=x?abs(res_cur[i-1]):0; if(e>mx)mx=e;
        e=y?abs(res_cur[i-w]):0; if(e>mx)mx=e;
        e=(x&&y)?abs(res_cur[i-w-1]):0; if(e>mx)mx=e;
        e=(y&&x+1<w)?abs(res_cur[i-w+1]):0; if(e>mx)mx=e;
    }
    switch(c->ctxmode){
        case 1: o->ctxbase=((o->act>>1)*4+ph_bk4(prev))*4+ph_bk4(mx); break;
        case 2: o->ctxbase=o->act*4+ph_bk4(prev); break;
        case 3: o->ctxbase=((o->act>>1)*4+ph_bk4(prev))*8+ph_bk8(mx); break;
        case 4: { int sign; int g=context_of(W,N,NW,NE,&sign);
                  o->ctxbase=g*2+(ph_bk4(prev)>=2); break; }
        case 5: case 6: case 7: case 8: case 9:
        case 10: case 11: case 12: {
            /* work-fitpred ctx: alpha bucket / signed prev residual.
               ch0 alpha bucket from W (current alpha unknown). */
            int ab=alpha_bucket(ch>0?planes[0][i]
                                     :(x?planes[0][i-1]:0));
            if(c->ctxmode==5)
                o->ctxbase=((o->act>>1)*4+ph_bk4(prev))*4+ab;
            else if(c->ctxmode==6)
                o->ctxbase=(((o->act>>1)*4+ph_bk4(prev))*4+ph_bk4(mx))*2
                           +(ab>=2);
            else if(c->ctxmode==7)
                o->ctxbase=(((o->act>>2)*4+ph_bk4(prev))*8+ph_bk8(mx))*4+ab;
            else if(c->ctxmode==9)
                o->ctxbase=((o->act>>1)*8+ph_bk8(mx))*4+ab;
            else { int sr=(ch>0&&res_prev)?res_prev[i]:0;
                   int mb=sr==0?0:(abs(sr)<=2?1:abs(sr)<=8?2:3);
                   int sp=3+(sr>0?mb:-mb);
                   if(c->ctxmode==10)
                       o->ctxbase=((o->act>>1)*7+sp)*8+ph_bk8(mx);
                   else if(c->ctxmode==11)
                       o->ctxbase=((o->act>>2)*7+sp)*4+ph_bk4(mx);
                   else if(c->ctxmode==12)
                       o->ctxbase=((o->act>>1)*7+sp)*4+ab;
                   else
                       o->ctxbase=((o->act>>1)*7+sp)*4+ph_bk4(mx); }
            break; }
        case 25: case 29: case 42: {
            /* kodak2 property contexts (pruned to scout-used):
               25 act16 x prev-mag4 x maxerr8
               29 act8 x prev-mag4 x maxerr8 x direction3
               42 act16 x signed-prev7 x maxerr8 */
            int sr=(ch>0&&res_prev)?res_prev[i]:0;
            int sp=ph_sp7(sr), act8=o->act>>1;
            int dh=abs(W-NW),dv=abs(N-NW);
            int dir=dh>dv*2?0:dv>dh*2?1:2;
            if(c->ctxmode==25)
                o->ctxbase=(o->act*4+ph_bk4(prev))*8+ph_bk8(mx);
            else if(c->ctxmode==29)
                o->ctxbase=((act8*4+ph_bk4(prev))*8+ph_bk8(mx))*3+dir;
            else
                o->ctxbase=(o->act*7+sp)*8+ph_bk8(mx);
            break; }
        default: o->ctxbase=(o->act*4+ph_bk4(prev))*4+ph_bk4(mx); break;
    }
    (void)h;
}
static int ph_ctx_per_ch(const PhCfg*c){
    switch(c->ctxmode){
        case 1: return 8*4*4;
        case 2: return 16*4;
        case 3: return 8*4*8;
        case 4: return 729*2;
        case 5: return 8*4*4;
        case 6: return 8*4*4*2;
        case 7: return 4*4*8*4;
        case 8: return 8*7*4;
        case 9: return 8*8*4;
        case 10: return 8*7*8;
        case 11: return 4*7*4;
        case 12: return 8*7*4;
        case 25: return 16*4*8;
        case 29: return 8*4*8*3;
        case 42: return 16*7*8;
        default: return 16*4*4;
    }
}
static int ph_predict(const PhCfg*c,const int16_t*wts,const PhPx*o){
    int nf=ph_nfeat(c);
    long dot=wts[nf]; /* intercept Q8 */
    for(int f=0;f<nf;f++) dot+=(long)wts[f]*o->feat[f];
    int corr=(int)((dot+128)>>8);
    if(corr>512)corr=512; if(corr<-512)corr=-512;
    int pred=o->base+corr;
    if(pred>1023)pred=1023; if(pred<-768)pred=-768;
    return pred;
}
/* solve (F+1)x(F+1) system A coef = v, gaussian elimination */
static void ph_solve(double*A,double*v,double*coef,int m){
    double M[PH_MAXF+1][PH_MAXF+2];
    for(int r=0;r<m;r++){ for(int q=0;q<m;q++)M[r][q]=A[r*m+q]; M[r][m]=v[r]; }
    for(int col=0;col<m;col++){
        int piv=col;
        for(int r=col+1;r<m;r++) if(fabs(M[r][col])>fabs(M[piv][col]))piv=r;
        if(piv!=col) for(int q=col;q<=m;q++){ double t=M[col][q];M[col][q]=M[piv][q];M[piv][q]=t; }
        double d=M[col][col]; if(fabs(d)<1e-12)d=d<0?-1e-12:1e-12;
        for(int r=0;r<m;r++){ if(r==col)continue;
            double f=M[r][col]/d;
            if(f==0)continue;
            for(int q=col;q<=m;q++) M[r][q]-=f*M[col][q];
        }
    }
    for(int r=0;r<m;r++){ double d=M[r][r]; coef[r]=fabs(d)<1e-12?0:M[r][m]/d; }
}
/* Fit weights for one channel. wts_out: nreg*(nf+1) int16 Q8.
   res_prev/medres known; res_cur_hint for nres-actual second pass. */
static void ph_fit_ch(const PhCfg*c,int16_t*planes[4],const int16_t*res_prev,
                      const int16_t*res_cur_hint,int w,int h,int ch,
                      const int16_t*res_prev2,
                      int16_t*wts_out){
    size_t n=(size_t)w*h;
    int nf=ph_nfeat(c), m=nf+1, nreg=ph_nreg(c);
    int16_t*pl=planes[ch];
    /* MED residuals of this channel */
    int16_t*medres=malloc(n*2);
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
        int W=x?pl[i-1]:0,N=y?pl[i-w]:0,NW=(x&&y)?pl[i-w-1]:0;
        medres[i]=(int16_t)(pl[i]-med(W,N,NW));
    }
    double *coef=calloc((size_t)nreg*m,sizeof(double));
    int passes=(c->feat&16)?(c->passes?c->passes:hp_env_int("HP_PHOTO_PASSES",2)):1;
    int16_t*res_cur=NULL;
    if(passes>1) res_cur=malloc(n*2);
    for(int pass=0;pass<passes;pass++){
        const int16_t*rc_hint=pass==0?res_cur_hint:res_cur;
        for(int it=0;it<=c->irls;it++){
            double *A=calloc((size_t)nreg*m*m,sizeof(double));
            double *v=calloc((size_t)nreg*m,sizeof(double));
            long *cnt=calloc(nreg,sizeof(long));
            int stride=(int)((size_t)w*h/600000)+1;
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
                if(stride>1&&(i%stride))continue;
                PhPx o; ph_pixel(c,planes,res_prev,rc_hint,medres,res_prev2,w,h,x,y,ch,&o);
                double fv[PH_MAXF+1];
                for(int f=0;f<nf;f++)fv[f]=o.feat[f];
                fv[nf]=1.0;
                double target=pl[i]-o.base;
                double wt=1.0;
                if(it>0){
                    double pred=0; const double*cf=coef+(size_t)o.regime*m;
                    for(int f=0;f<m;f++)pred+=cf[f]*fv[f];
                    double r=fabs(target-pred);
                    wt=1.0/(r>2.0?r:2.0);
                }
                double*Ar=A+(size_t)o.regime*m*m;
                double*vr=v+(size_t)o.regime*m;
                for(int r=0;r<m;r++){
                    vr[r]+=wt*fv[r]*target;
                    double wr=wt*fv[r];
                    for(int q=r;q<m;q++) Ar[r*m+q]+=wr*fv[q];
                }
                cnt[o.regime]++;
            }
            for(int reg=0;reg<nreg;reg++){
                double*Ar=A+(size_t)reg*m*m;
                for(int r=0;r<m;r++)for(int q=0;q<r;q++)Ar[r*m+q]=Ar[q*m+r];
                double ridge=c->ridge*(cnt[reg]>0?cnt[reg]:1)/1000.0;
                if(ridge<1.0)ridge=1.0;
                for(int r=0;r<m;r++)Ar[r*m+r]+=ridge;
                ph_solve(Ar,v+(size_t)reg*m,coef+(size_t)reg*m,m);
            }
            free(A);free(v);free(cnt);
        }
        if(pass+1<passes){
            /* actual residuals under current (unquantized) coef for
               nres-actual features; quantize first so fit matches decode */
            for(int reg=0;reg<nreg;reg++)for(int f=0;f<m;f++){
                double q=round(coef[(size_t)reg*m+f]*c->quant)/c->quant;
                coef[(size_t)reg*m+f]=q;
            }
            /* temporary int16 weights for prediction */
            int16_t*tw=malloc((size_t)nreg*m*2);
            for(int reg=0;reg<nreg;reg++)for(int f=0;f<m;f++){
                long q=lround(coef[(size_t)reg*m+f]*256);
                if(q>32767)q=32767; if(q<-32768)q=-32768;
                tw[(size_t)reg*m+f]=(int16_t)q;
            }
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
                PhPx o; ph_pixel(c,planes,res_prev,res_cur,medres,res_prev2,w,h,x,y,ch,&o);
                int pred=ph_predict(c,tw+(size_t)o.regime*m,&o);
                res_cur[i]=(int16_t)(pl[i]-pred);
            }
            free(tw);
        }
    }
    for(int reg=0;reg<nreg;reg++)for(int f=0;f<m;f++){
        long q=lround(coef[(size_t)reg*m+f]*256);
        /* re-quantize to cfg grid if coarser than Q8 */
        if(c->quant<256){ long step=256/c->quant;
            q=((q+step/2)/step)*step; }
        if(q>32767)q=32767; if(q<-32768)q=-32768;
        wts_out[(size_t)reg*m+f]=(int16_t)q;
    }
    free(coef);free(medres);free(res_cur);
}
/* Prepare: planes + fitted weights + residuals for one (xf,feat,
   regimes) config. Finish variants (ctxmode/signflip/bias/K) reuse it. */
typedef struct {
    PhCfg c; int w,h;
    int16_t*planes[4]; int16_t*res[4]; int16_t*medres[4];
    int16_t*wts; int const_mask; int16_t const_val[4];
} PhPrep;
static void ph_prepare(uint32_t*px,int w,int h,const PhCfg*c,PhPrep*p){
    size_t n=(size_t)w*h;
    memset(p,0,sizeof(*p)); p->c=*c; p->w=w; p->h=h;
    for(int ch=0;ch<4;ch++)p->planes[ch]=malloc(n*2);
    for(size_t i=0;i<n;i++)ph_planes(px[i],p->planes,i,c->xf);
    for(int ch=0;ch<4;ch++){
        int v=p->planes[ch][0],isconst=1;
        for(size_t i=1;i<n;i++)if(p->planes[ch][i]!=v){isconst=0;break;}
        if(isconst){p->const_mask|=1<<ch;p->const_val[ch]=(int16_t)v;}
    }
    int m=ph_nfeat(c)+1,nreg=ph_nreg(c);
    p->wts=calloc((size_t)4*nreg*m,2);
    for(int ch=0;ch<4;ch++){
        p->res[ch]=calloc(n,2); p->medres[ch]=malloc(n*2);
        int16_t*pl=p->planes[ch];
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
            int W=x?pl[i-1]:0,N=y?pl[i-w]:0,NW=(x&&y)?pl[i-w-1]:0;
            p->medres[ch][i]=(int16_t)(pl[i]-med(W,N,NW));
        }
        if(p->const_mask&(1<<ch)) continue;
        ph_fit_ch(c,p->planes,ch?p->res[ch-1]:NULL,NULL,w,h,ch,
                  ch>1?p->res[ch-2]:NULL,p->wts+(size_t)ch*nreg*m);
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
            PhPx o; ph_pixel(c,p->planes,ch?p->res[ch-1]:NULL,p->res[ch],
                             p->medres[ch],ch>1?p->res[ch-2]:NULL,
                             w,h,x,y,ch,&o);
            int pred=ph_predict(c,p->wts+((size_t)ch*nreg+o.regime)*m,&o);
            p->res[ch][i]=(int16_t)(pl[i]-pred);
        }
    }
}
static void ph_prep_free(PhPrep*p){
    for(int ch=0;ch<4;ch++){free(p->planes[ch]);free(p->res[ch]);
                            free(p->medres[ch]);}
    free(p->wts);
}
/* Finish one variant. If est_only (out_len NULL) returns NULL and sets
   *est_out. cfg ctxmode/signflip/bias/K may differ from prepare cfg. */
static uint8_t*ph_finish(PhPrep*p,const PhCfg*c,size_t*out_len,
                         double*est_out){
    int w=p->w,h=p->h; size_t n=(size_t)w*h;
    int m=ph_nfeat(c)+1,nreg=ph_nreg(c);
    int cpc=ph_ctx_per_ch(c), nctx=4*cpc;
    /* working residuals (bias variant recomputes them) */
    int16_t*res[4];
    for(int ch=0;ch<4;ch++){res[ch]=malloc(n*2);
        memcpy(res[ch],p->res[ch],n*2);}
    int8_t*off=NULL;
    if(c->bias){
        off=calloc(nctx,1);
        for(int ch=0;ch<4;ch++){
            if(p->const_mask&(1<<ch))continue;
            long *sum=calloc(cpc,sizeof(long));
            long *cnt=calloc(cpc,sizeof(long));
            for(size_t i=0;i<n;i++){
                int x=(int)(i%w),y=(int)(i/w);
                PhPx o; ph_pixel(c,p->planes,ch?res[ch-1]:NULL,res[ch],
                                 p->medres[ch],ch>1?res[ch-2]:NULL,
                                 w,h,x,y,ch,&o);
                sum[o.ctxbase]+=res[ch][i]; cnt[o.ctxbase]++;
            }
            for(int q=0;q<cpc;q++){
                long v=cnt[q]?(sum[q]>=0?(sum[q]+cnt[q]/2)/(cnt[q]+16)
                                        :(sum[q]-cnt[q]/2)/(cnt[q]+16)):0;
                if(v>16)v=16; if(v<-16)v=-16;
                off[ch*cpc+q]=(int8_t)v;
            }
            free(sum);free(cnt);
            /* recompute residuals with offsets, sequentially */
            int16_t*pl=p->planes[ch];
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
                PhPx o; ph_pixel(c,p->planes,ch?res[ch-1]:NULL,res[ch],
                                 p->medres[ch],ch>1?res[ch-2]:NULL,
                                 w,h,x,y,ch,&o);
                int pred=ph_predict(c,p->wts+((size_t)ch*nreg+o.regime)*m,&o)
                         +off[ch*cpc+o.ctxbase];
                res[ch][i]=(int16_t)(pl[i]-pred);
            }
        }
    }
    int alpha_res=44;
    int *res_cnt=calloc((size_t)nctx*alpha_res,sizeof(int));
    ASym*syms=malloc(sizeof(ASym)*(n*4+8)); size_t nsym=0;
    Extra*extras=malloc(sizeof(Extra)*(n*4+8)); size_t nextra=0;
    long extra_bits=0;
    int sv_split=g_hyb_split,sv_gctx=g_gctx,sv_tree=g_tree,
        sv_ad=g_adapter_used,sv_tp=g_tilepred,sv_pal=g_palette,
        sv_cs=g_copy_sep,sv_nb=g_nbucket,sv_ctx4=g_ctx4,
        sv_pred=g_pred,sv_xf=g_xform,sv_cb=g_cache_bits,sv_mtf=g_mtf_size;
    g_hyb_split=hp_env_int("HP_PHOTO_SPLIT",2); g_gctx=0; g_tree=0;
    g_adapter_used=0; g_tilepred=0; g_palette=0; g_copy_sep=0;
    g_nbucket=4; g_ctx4=1; g_pred=0; g_xform=c->xf>2?2:c->xf;
    g_cache_bits=10; g_mtf_size=64;
    for(size_t i=0;i<n;i++){
        int x=(int)(i%w),y=(int)(i/w);
        for(int ch=0;ch<4;ch++){
            if(p->const_mask&(1<<ch))continue;
            PhPx o; ph_pixel(c,p->planes,ch?res[ch-1]:NULL,res[ch],
                             p->medres[ch],ch>1?res[ch-2]:NULL,
                             w,h,x,y,ch,&o);
            int r=res[ch][i]*(c->signflip?o.sign:1);
            int mm=r>=0?r*2:-r*2-1;
            uint32_t ex;int nb;int t=hyb_token(mm,&ex,&nb);
            int ctx=ch*cpc+o.ctxbase;
            syms[nsym].sym=(uint16_t)t;syms[nsym].small=-1;
            syms[nsym].ctx=ctx;syms[nsym].prop=1;nsym++; /* escmix hybrid */
            res_cnt[(size_t)ctx*alpha_res+t]++;
            if(nb){extras[nextra].val=ex;extras[nextra].nbits=(uint8_t)nb;
                   nextra++;extra_bits+=nb;}
        }
    }
    int nch_live=0; for(int ch=0;ch<4;ch++)
        if(!(p->const_mask&(1<<ch)))nch_live++;
    size_t wraw_len=(size_t)nch_live*nreg*m*2+(c->bias?nctx:0);
    uint8_t*wraw=malloc(wraw_len?wraw_len:1); size_t wp=0;
    for(int ch=0;ch<4;ch++){ if(p->const_mask&(1<<ch))continue;
        memcpy(wraw+wp,p->wts+(size_t)ch*nreg*m,(size_t)nreg*m*2);
        wp+=(size_t)nreg*m*2; }
    if(c->bias){memcpy(wraw+wp,off,nctx);wp+=nctx;}
    size_t wzcap=ZSTD_compressBound(wraw_len?wraw_len:1);
    uint8_t*wz=malloc(wzcap);
    size_t wzlen=ZSTD_compress(wz,wzcap,wraw,wraw_len,19);
    if(est_out){
        double bits=extra_bits;
        for(int ctx=0;ctx<nctx;ctx++){
            long tot=0; for(int t=0;t<alpha_res;t++)
                tot+=res_cnt[(size_t)ctx*alpha_res+t];
            if(!tot)continue;
            for(int t=0;t<alpha_res;t++){
                int cnt=res_cnt[(size_t)ctx*alpha_res+t];
                if(cnt)bits+=cnt*-log2((cnt+0.25)/(tot+0.25*alpha_res)); }
        }
        *est_out=bits/8.0+wzlen+9+24;
    }
    uint8_t*out=NULL;
    if(out_len){
        size_t ans_len=0; uint8_t*ans=NULL;
        if(c->K>0){
            ans=ans_build(syms,nsym,res_cnt,nctx,alpha_res,NULL,0,
                          extras,nextra,NULL,0,c->K,&ans_len);
        } else {
            static const int Ks[4]={24,32,48,64};
            int nseed=hp_env_int("HP_PHOTO_SEEDS",2);
            for(int ki=0;ki<4;ki++)for(int sd=0;sd<nseed;sd++){
                char buf[16]; snprintf(buf,sizeof(buf),"%d",sd);
                setenv("HP_CLUSTER_SEED",buf,1);
                size_t len; uint8_t*pp=ans_build(syms,nsym,res_cnt,nctx,
                    alpha_res,NULL,0,extras,nextra,NULL,0,Ks[ki],&len);
                if(!ans||len<ans_len){free(ans);ans=pp;ans_len=len;}
                else free(pp);
            }
            unsetenv("HP_CLUSTER_SEED");
        }
        size_t total=12+8+4+wzlen+ans_len;
        out=malloc(total); size_t op=0;
        out[op++]=1;
        out[op++]=(uint8_t)c->xf;
        out[op++]=(uint8_t)c->regimes;
        out[op++]=(uint8_t)c->dirsplit;
        out[op++]=(uint8_t)c->feat;
        out[op++]=(uint8_t)c->ctxmode;
        out[op++]=(uint8_t)c->signflip;
        out[op++]=(uint8_t)p->const_mask;
        out[op++]=(uint8_t)(c->bias?1:0);
        out[op++]=(uint8_t)c->feat2;
        out[op++]=0;out[op++]=0;
        for(int ch=0;ch<4;ch++){ memcpy(out+op,&p->const_val[ch],2); op+=2; }
        uint32_t wz32=(uint32_t)wzlen; memcpy(out+op,&wz32,4); op+=4;
        memcpy(out+op,wz,wzlen); op+=wzlen;
        memcpy(out+op,ans,ans_len); op+=ans_len;
        free(ans);
        *out_len=op;
    }
    g_hyb_split=sv_split;g_gctx=sv_gctx;g_tree=sv_tree;
    g_adapter_used=sv_ad;g_tilepred=sv_tp;g_palette=sv_pal;
    g_copy_sep=sv_cs;g_nbucket=sv_nb;g_ctx4=sv_ctx4;
    g_pred=sv_pred;g_xform=sv_xf;g_cache_bits=sv_cb;g_mtf_size=sv_mtf;
    for(int ch=0;ch<4;ch++)free(res[ch]);
    free(off);free(res_cnt);free(syms);free(extras);free(wraw);free(wz);
    return out;
}
static int ph_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    if(len<24||data[0]!=1)return 1;
    PhCfg c=ph_cfg_default();
    c.xf=data[1];c.regimes=data[2];c.dirsplit=data[3];c.feat=data[4];
    c.ctxmode=data[5];c.signflip=data[6];
    int const_mask=data[7];
    c.bias=data[8]&1; c.feat2=data[9];
    if(c.xf>4||!(c.regimes==1||c.regimes==4||c.regimes==8||c.regimes==16)
       ||c.dirsplit>1||c.signflip>1||c.feat2>31
       ||!(c.ctxmode<=12||c.ctxmode==25||c.ctxmode==29||c.ctxmode==42)
       ||(const_mask&~15)||(data[8]&~1)||data[10]!=0||data[11]!=0)return 1;
    int16_t const_val[4];
    for(int ch=0;ch<4;ch++)memcpy(&const_val[ch],data+12+ch*2,2);
    uint32_t wzlen; memcpy(&wzlen,data+20,4);
    if(24+(size_t)wzlen>len)return 1;
    int m=ph_nfeat(&c)+1,nreg=ph_nreg(&c);
    int cpc=ph_ctx_per_ch(&c),nctx=4*cpc;
    int nch_live=0;for(int ch=0;ch<4;ch++)if(!(const_mask&(1<<ch)))nch_live++;
    size_t wraw_len=(size_t)nch_live*nreg*m*2+(c.bias?nctx:0);
    uint8_t*wraw=malloc(wraw_len?wraw_len:1);
    if(wraw_len&&ZSTD_isError(ZSTD_decompress(wraw,wraw_len,data+24,wzlen))){
        free(wraw);return 1; }
    int16_t*wts=calloc((size_t)4*nreg*m,2);
    int8_t*off=NULL;
    { size_t wp=0;
      for(int ch=0;ch<4;ch++){ if(const_mask&(1<<ch))continue;
          memcpy(wts+(size_t)ch*nreg*m,wraw+wp,(size_t)nreg*m*2);
          wp+=(size_t)nreg*m*2; }
      if(c.bias){off=malloc(nctx);memcpy(off,wraw+wp,nctx);} }
    free(wraw);
    AnsPayload ap;
    if(!ans_parse(data+24+wzlen,len-24-wzlen,&ap)){free(wts);free(off);return 1;}
    if(ap.nctx!=nctx){free(wts);free(off);return 1;}
    for(int i=0;i<ap.nctx;i++)if(ap.assign[i]>=ap.Kc){free(wts);free(off);return 1;}
    size_t n=(size_t)w*h;
    int16_t*planes[4];int16_t*res[4];int16_t*medres[4];
    for(int ch=0;ch<4;ch++){
        planes[ch]=calloc(n,2);res[ch]=calloc(n,2);medres[ch]=calloc(n,2);
        if(const_mask&(1<<ch))
            for(size_t i=0;i<n;i++)planes[ch][i]=const_val[ch];
    }
    RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;
    BitRd br={ap.extra,0,ap.extra_len};
    int x=0,y=0;
    for(size_t i=0;i<n;i++){
        for(int ch=0;ch<4;ch++){
            if(const_mask&(1<<ch))continue;
            PhPx o; ph_pixel(&c,planes,ch?res[ch-1]:NULL,res[ch],
                             medres[ch],ch>1?res[ch-2]:NULL,
                             w,h,x,y,ch,&o);
            int ctx=ch*cpc+o.ctxbase;
            g_esc_ctx=ctx; g_esc_hyb=1;
            int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctx]]);
            int mm=hyb_decode(t,&br);
            int r=(mm&1)?-(mm/2)-1:mm/2;
            if(c.signflip)r*=o.sign;
            int pred=ph_predict(&c,wts+((size_t)ch*nreg+o.regime)*m,&o)
                     +(c.bias?off[ctx]:0);
            planes[ch][i]=(int16_t)(pred+r);
            res[ch][i]=(int16_t)r;
            medres[ch][i]=(int16_t)(planes[ch][i]-o.base);
        }
        if(++x==w){x=0;y++;}
    }
    for(size_t i=0;i<n;i++)px[i]=ph_px(planes,i,c.xf);
    for(int ch=0;ch<4;ch++){free(planes[ch]);free(res[ch]);free(medres[ch]);}
    free(wts);free(off);
    return 0;
}
/* HP_PHOTO_CFG="xf,regimes,feat,ctxmode,irls,quant,ridge,K,dirsplit,
   signflip,bias" forces a single config (isolation experiments). */
static PhCfg ph_cfg_env(int*present){
    PhCfg c=ph_cfg_default(); *present=0;
    const char*e=getenv("HP_PHOTO_CFG");
    if(!e)return c;
    *present=1;
    int v[13]; int nv=0;
    const char*p=e;
    while(*p&&nv<13){ v[nv++]=strtol(p,(char**)&p,10); if(*p==',')p++; }
    if(nv>0)c.xf=v[0]; if(nv>1)c.regimes=v[1]; if(nv>2)c.feat=v[2];
    if(nv>3)c.ctxmode=v[3]; if(nv>4)c.irls=v[4]; if(nv>5)c.quant=v[5];
    if(nv>6)c.ridge=v[6]; if(nv>7)c.K=v[7]; if(nv>8)c.dirsplit=v[8];
    if(nv>9)c.signflip=v[9]; if(nv>10)c.bias=v[10];
    if(nv>11)c.feat2=v[11];
    return c;
}
static int hp_kodak2(void){ const char*e=getenv("HP_KODAK2");
    return e&&atoi(e)!=0; }
static uint8_t*ph_encode(uint32_t*px,int w,int h,size_t*out_len){
    int present; PhCfg ec=ph_cfg_env(&present);
    if(present){
        PhPrep p; ph_prepare(px,w,h,&ec,&p);
        if(getenv("HP_KODAK2_DUMP")){
            FILE*df=fopen(getenv("HP_KODAK2_DUMP"),"wb");
            size_t nn=(size_t)w*h;
            for(size_t i=0;i<nn;i++){ int x=(int)(i%w),y=(int)(i/w);
              for(int ch=0;ch<4;ch++){
                if(p.const_mask&(1<<ch))continue;
                PhPx o; ph_pixel(&ec,p.planes,ch?p.res[ch-1]:NULL,
                    p.res[ch],p.medres[ch],ch>1?p.res[ch-2]:NULL,
                    w,h,x,y,ch,&o);
                int16_t*pl=p.planes[ch];
                int W=x?pl[i-1]:0,N=y?pl[i-w]:0,NW=(x&&y)?pl[i-w-1]:0;
                int dh=abs(W-NW),dv=abs(N-NW);
                int wr=0,nr=0,sabs=0,mx=0;
                wr=x?abs(p.res[ch][i-1]):0; nr=y?abs(p.res[ch][i-w]):0;
                sabs=wr+nr+((x&&y)?abs(p.res[ch][i-w-1]):0)
                    +((y&&x+1<w)?abs(p.res[ch][i-w+1]):0);
                mx=wr>nr?wr:nr;
                if(x&&y&&abs(p.res[ch][i-w-1])>mx)mx=abs(p.res[ch][i-w-1]);
                if(y&&x+1<w&&abs(p.res[ch][i-w+1])>mx)mx=abs(p.res[ch][i-w+1]);
                int16_t row[14]={(int16_t)ch,p.res[ch][i],
                    (int16_t)o.sign,(int16_t)o.act,
                    (int16_t)(ch?p.res[ch-1][i]<0?-p.res[ch-1][i]:p.res[ch-1][i]:0),
                    (int16_t)mx,
                    (int16_t)(ch?p.res[ch-1][i]:0),
                    (int16_t)ph_lb(&ec,ch,o.base),
                    (int16_t)(dh>dv*2?0:dv>dh*2?1:2),
                    (int16_t)wr,(int16_t)nr,(int16_t)sabs,
                    (int16_t)(ch>1?abs(p.res[ch-2][i]):0),
                    (int16_t)o.base};
                fwrite(row,2,14,df);
              } }
            fclose(df);
        }
        double est=0;
        uint8_t*out=ph_finish(&p,&ec,out_len,&est);
        fprintf(stderr,"cand photo cfg xf%d est=%.0f size=%zu\n",
                ec.xf,est,out?*out_len+9:0);
        ph_prep_free(&p);
        return out;
    }
    size_t n=(size_t)w*h;
    int ca=const_alpha(px,n);
    static const int xf_const[3]={1,0,3};
    static const int xf_var[4]={4,2,0,1};
    const int*xfs=ca>=0?xf_const:xf_var;
    int nxf=ca>=0?3:4;
    if(g_tier==1)nxf=2;
    if(hp_timeoutfix()&&nxf>2)nxf=2; /* timeoutfix prep prune */
    /* scout2 turbo PHOTOPREP: band-sample prep+est per xf, full-prep
       winner only (prep dominates photo CPU) */
    static int xf_pick_buf[1];
    if(hp_scout_gate("PHOTOPREP",3)&&nxf==2){
        int sh=0; uint32_t *samp=hp_sample_bands(px,w,h,&sh);
        if(samp){
            double be=0; int pick=0;
            for(int i=0;i<nxf;i++){
                PhCfg base=ph_cfg_default(); base.xf=xfs[i];
                base.passes=2; base.K=32;
                PhPrep sp; ph_prepare(samp,w,sh,&base,&sp);
                PhCfg c=base; c.ctxmode=3; c.signflip=0; c.bias=0;
                double est=0; ph_finish(&sp,&c,NULL,&est);
                fprintf(stderr,"scout2 photo prep sample xf%d est=%.0f\n",
                        base.xf,est);
                { char lb[40]; snprintf(lb,sizeof(lb),"photo-prepsample-xf%d",base.xf); hp_prof(lb); }
                ph_prep_free(&sp);
                if(!be||est<be){ be=est; pick=i; }
            }
            free(samp);
            xf_pick_buf[0]=xfs[pick]; xfs=xf_pick_buf; nxf=1;
            fprintf(stderr,"scout2 photo prep pick xf%d\n",xfs[0]);
        }
    }
    /* scout: fit each xf once, estimate finish variants cheaply */
    typedef struct{PhPrep p;PhCfg c;double est;int is_new;} Sc;
    Sc sc[96]; int nsc=0;
    PhPrep preps[6]; int k2=hp_kodak2()&&g_tier!=2;
    for(int i=0;i<nxf;i++){
        PhCfg base=ph_cfg_default(); base.xf=xfs[i];
        base.passes=(g_tier==0&&!hp_timeoutfix())?3:2;
        if(g_tier==1)base.K=32;
        ph_prepare(px,w,h,&base,&preps[i]);
        { char lb[32]; snprintf(lb,sizeof(lb),"photo-prep-xf%d",base.xf); hp_prof(lb); }
        static const int ctxs[2]={3,2};
        int nctxv=g_tier==1?1:2;
        for(int ci=0;ci<nctxv;ci++)for(int sf=0;sf<(g_tier==1?1:2);sf++)
        for(int bi=0;bi<(g_tier==1?1:2);bi++){
            PhCfg c=base; c.ctxmode=ctxs[ci]; c.signflip=sf; c.bias=bi;
            double est=0;
            ph_finish(&preps[i],&c,NULL,&est);
            sc[nsc].p=preps[i]; sc[nsc].c=c; sc[nsc].est=est;
            sc[nsc].is_new=0; nsc++;
            fprintf(stderr,"cand photo scout xf%d ctx%d sf%d bias%d est=%.0f\n",
                    c.xf,c.ctxmode,sf,bi,est);
        }
        if(k2){ /* kodak2 property contexts on same prep */
            static const int kctx[3]={29,25,42};
            int nk=g_tier==0?3:2;
            for(int ci=0;ci<nk;ci++){
                PhCfg c=base; c.ctxmode=kctx[ci]; c.signflip=0; c.bias=0;
                double est=0; ph_finish(&preps[i],&c,NULL,&est);
                sc[nsc].p=preps[i]; sc[nsc].c=c; sc[nsc].est=est;
                sc[nsc].is_new=1; nsc++;
                fprintf(stderr,"cand photo scout kodak2 xf%d ctx%d est=%.0f\n",
                        c.xf,c.ctxmode,est);
            }
        }
    }
    if(g_tier==0&&!hp_timeoutfix()){
        /* wide taps hurt some content (photo-ish): also prepare
           feat2=0 for the best-est xf and scout its variants */
        int bi=0; for(int i=1;i<nsc;i++)if(sc[i].est<sc[bi].est)bi=i;
        PhCfg base=ph_cfg_default(); base.xf=sc[bi].c.xf; base.feat2=0;
        base.passes=3;
        ph_prepare(px,w,h,&base,&preps[nxf]); hp_prof("photo-prep-feat20");
        static const int ctxs2[2]={3,2};
        for(int ci=0;ci<2;ci++)for(int sf=0;sf<2;sf++)for(int bi2=0;bi2<2;bi2++){
            PhCfg c=base; c.ctxmode=ctxs2[ci]; c.signflip=sf; c.bias=bi2;
            double est=0;
            ph_finish(&preps[nxf],&c,NULL,&est);
            sc[nsc].p=preps[nxf]; sc[nsc].c=c; sc[nsc].est=est;
            sc[nsc].is_new=0; nsc++;
            fprintf(stderr,"cand photo scout xf%d feat2=0 ctx%d sf%d bias%d est=%.0f\n",
                    c.xf,c.ctxmode,sf,bi2,est);
        }
        nxf++;
    }
    if(k2&&ca>=0&&n>=100000&&!hp_timeoutfix()){
        /* kodak2 extra prep: prev-prev cross (feat2=7) + ridge60
           + 3 fit passes on best-est xf; skip if photo est
           already far above tournament best (PHOTOEST skip). */
        int bi=0; for(int i=1;i<nsc;i++)if(sc[i].est<sc[bi].est)bi=i;
        if(!g_photo_cur_best||sc[bi].est<=(double)g_photo_cur_best*1.05){
            PhCfg base=ph_cfg_default(); base.xf=sc[bi].c.xf;
            base.feat2=7; base.ridge=60; base.passes=3;
            if(g_tier==1)base.K=32;
            ph_prepare(px,w,h,&base,&preps[nxf]);
            hp_prof("photo-prep-kodak2");
            static const int kctx2[2]={29,25};
            for(int ci=0;ci<2;ci++){
                PhCfg c=base; c.ctxmode=kctx2[ci];
                c.signflip=0; c.bias=0;
                double est=0; ph_finish(&preps[nxf],&c,NULL,&est);
                sc[nsc].p=preps[nxf]; sc[nsc].c=c; sc[nsc].est=est;
                sc[nsc].is_new=1; nsc++;
                fprintf(stderr,"cand photo scout kodak2 xf%d feat2=7 ctx%d est=%.0f\n",
                        c.xf,c.ctxmode,est);
            }
            nxf++;
        }
    }
    for(int i=0;i<nsc;i++)for(int j=i+1;j<nsc;j++)
        if(sc[j].est<sc[i].est){Sc t=sc[i];sc[i]=sc[j];sc[j]=t;}
    if(hp_scout_gate("PHOTOEST",1)&&g_photo_cur_best&&nsc&&
       sc[0].est>(double)g_photo_cur_best*1.02){
        fprintf(stderr,"scout2 photo est skip est=%.0f cur=%zu\n",
                sc[0].est,g_photo_cur_best);
        for(int i=0;i<nxf;i++)ph_prep_free(&preps[i]);
        *out_len=0; return NULL; }
    /* finish merge6's set (old variants, fast top1/archive top3 by
       est) plus top kodak2 variants (fast 2/archive 1): min wins,
       so photo never regresses vs merge6 when HP_KODAK2=1. */
    int nfull_old=g_tier==0?3:1, nfull_new=k2?(g_tier==0?1:2):0;
    int seen_old=0,seen_new=0;
    uint8_t*best=NULL;size_t best_len=0;
    for(int i=0;i<nsc;i++){
        if(sc[i].is_new){ if(seen_new>=nfull_new)continue; seen_new++; }
        else { if(seen_old>=nfull_old)continue; seen_old++; }
        size_t len=0;double est=0;
        uint8_t*out=ph_finish(&sc[i].p,&sc[i].c,&len,&est);
        fprintf(stderr,"cand photo size=%zu xf%d ctx%d sf%d bias%d\n",
                out?len+9:0,sc[i].c.xf,sc[i].c.ctxmode,
                sc[i].c.signflip,sc[i].c.bias); hp_prof("photo-finish");
        if(out&&(!best||len<best_len)){free(best);best=out;best_len=len;}
        else free(out);
    }
    for(int i=0;i<nxf;i++)ph_prep_free(&preps[i]);
    *out_len=best_len;
    return best;
}
