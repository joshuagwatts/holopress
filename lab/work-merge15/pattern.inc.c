/* ---------- pattern basis / per-tile fitted transform
   (work-pattern-basis; merge9 hdr[3]=29, internal mixg ext bit 256,
   payload byte15 carries low bits 32|2) ----------
   Creator: Joshua Garrett Watts / Holowatts. Clean-room integer
   design; no fm4/PAQ/libjxl/GPL/AGPL/Grok code.
   Idea: the 32px tilemap already pays 1 byte/tile to pick a
   predictor per tile. Pattern basis adds, as extra tilemap ids,
   K fitted predictor classes (ids 22..22+K-1, K<=32) plus 8 fixed
   directional steerable predictors (ids 54..61). Tiles are
   clustered (seed: gradient orientation x activity quantiles;
   Lloyd iterations: assign tile to class minimizing heuristic
   residual cost, refit per class x channel by ridge least squares
   toward the global fit). Each class is a wide causal stencil
   (12 taps to radius 3 + optional 2 prev-channel gradient terms +
   intercept), in one of three modes:
     mode 0 lin:      pred = sum w_j * tap_j
     mode 1 medcorr:  pred = MED + sum w_j * (tap_j - MED)
     mode 2 wp19corr: pred = WP19 + sum w_j * (tap_j - WP19)
   Weights Q6 int8 (intercept int16), transmitted in a counted
   blob with the tilemap (zstd-compressed when smaller; raw
   fallback flag). Alpha channel (ch0) uses MED. Decode is
   integer-only: fixed taps, integer weights, symmetric rounding,
   clamp [-256,511]; no float in the decode path (fit/cluster is
   encode-only). Env scout knobs (encode only, never needed to
   decode): HP_PB_K, HP_PB_MODE, HP_PB_CROSS, HP_PB_DIR,
   HP_PB_ITERS, HP_PB_RIDGE (per-mille), HP_PB_EXCL, HP_PB_TMAP,
   HP_PB_STRIDE. */
#define PB_MAXK 32
#define PB_NTAP 12
#define PB_NF 15 /* 12 taps + 2 cross + intercept */
static _Thread_local int g_pb_want=0, g_pb_k=0, g_pb_mode=2,
    g_pb_cross=0, g_pb_dir=1;
static _Thread_local int g_pb_w[PB_MAXK][4][PB_NF];
static const int pb_dx[PB_NTAP]={-1,0,-1,1,0,-2,1,-1,-2,2,0,-3};
static const int pb_dy[PB_NTAP]={0,-1,-1,-1,-2,0,-2,-2,-1,-1,-3,0};
HP_INLINE int pb_tap(const int16_t*pl,int w,int x,int y,int dx,int dy){
    int xx=x+dx, yy=y+dy;
    if(yy<0) return y?pl[(size_t)(y-1)*w+x]:0;
    if(xx<0){ if(yy==y) return 0; xx=0; }
    if(xx>=w) xx=w-1;
    return pl[(size_t)yy*w+xx];
}
HP_INLINE int pb_med(int a,int b,int c){
    int mn=a<b?a:b, mx=a>b?a:b;
    if(c>=mx) return mn; if(c<=mn) return mx; return a+b-c;
}
/* fixed directional steerable predictors, ids 54..61 */
static int pb_dir_pred(int id,const int16_t*pl,int w,int x,int y){
    int a=pb_tap(pl,w,x,y,-1,0), b=pb_tap(pl,w,x,y,0,-1),
        c=pb_tap(pl,w,x,y,-1,-1), d=pb_tap(pl,w,x,y,1,-1),
        e=pb_tap(pl,w,x,y,0,-2), f=pb_tap(pl,w,x,y,-2,0);
    switch(id){
        case 54: return 2*a-pb_tap(pl,w,x,y,-2,-1);
        case 55: return 2*b-pb_tap(pl,w,x,y,-1,-2);
        case 56: return 2*d-pb_tap(pl,w,x,y,2,-2);
        case 57: return a+((d-b)>>1);
        case 58: return b+((d-c)>>1);
        case 59: return (a+d)>>1;
        case 60: return a+((a-f)>>1);
        default: return b+((b-e)>>1);
    }
}
/* planes may be NULL (parse-cost approximation in predict_at):
   cross terms then contribute 0. Literal encode/decode always
   pass planes, so coded residuals match exactly. */
static int pb_predict(int id,int ch,int16_t**planes,const int16_t*pl,
                      int w,int h,int x,int y){
    (void)h;
    int a=pb_tap(pl,w,x,y,-1,0), b=pb_tap(pl,w,x,y,0,-1),
        c=pb_tap(pl,w,x,y,-1,-1);
    if(ch==0) return pb_med(a,b,c);
    if(id>=54) return pb_dir_pred(id,pl,w,x,y);
    int k=id-22; if(k<0)k=0; if(k>=PB_MAXK)k=PB_MAXK-1;
    const int *wt=g_pb_w[k][ch];
    int base=0;
    if(g_pb_mode==1) base=pb_med(a,b,c);
    else if(g_pb_mode==2) base=predict_at(19,ch,pl,w,x,y);
    long sum=wt[PB_NF-1];
    for(int j=0;j<PB_NTAP;j++){
        int t=pb_tap(pl,w,x,y,pb_dx[j],pb_dy[j]);
        sum+=(long)wt[j]*(g_pb_mode?t-base:t);
    }
    if(g_pb_cross&&planes&&ch>0){
        const int16_t*pv=planes[ch-1]; size_t i=(size_t)y*w+x;
        int f12,f13;
        if(g_pb_cross==2){
            f12=pv[i]-predict_at(19,ch-1,pv,w,x,y);
            f13=pv[i]-(x?pv[i-1]:0);
        } else {
            f12=pv[i]-(x?pv[i-1]:0);
            f13=pv[i]-(y?pv[i-w]:0);
        }
        sum+=(long)wt[12]*f12+(long)wt[13]*f13;
    }
    int corr=sum>=0?(int)((sum+32)>>6):-(int)((-sum+32)>>6);
    int p=(g_pb_mode?base:0)+corr;
    return p<-256?-256:p>511?511:p;
}
/* ---- encode-only fitting ---- */
static double pb_cost_tab[2048]; static int pb_cost_init=0;
static double pb_hcost(int r){
    int mm=r>=0?r*2:-r*2-1;
    if(!pb_cost_init){ pb_cost_init=1;
        for(int q=0;q<2048;q++)
            pb_cost_tab[q]=q==0?0.3:1.0+1.2*(31-__builtin_clz((unsigned)q)); }
    return mm<2048?pb_cost_tab[mm]
                  :1.0+1.2*(31-__builtin_clz((unsigned)mm));
}
static void pb_solve(double A[PB_NF][PB_NF],double v[PB_NF],double out[PB_NF]){
    double M[PB_NF][PB_NF+1];
    for(int r=0;r<PB_NF;r++){ for(int c=0;c<PB_NF;c++)M[r][c]=A[r][c];
        M[r][PB_NF]=v[r]; }
    for(int c=0;c<PB_NF;c++){
        int piv=c; for(int r=c+1;r<PB_NF;r++)
            if(fabs(M[r][c])>fabs(M[piv][c])) piv=r;
        if(fabs(M[piv][c])<1e-12) M[piv][c]=1e-12;
        for(int k=0;k<=PB_NF;k++){ double t=M[c][k];M[c][k]=M[piv][k];M[piv][k]=t; }
        for(int r=0;r<PB_NF;r++){ if(r==c) continue;
            double fc=M[r][c]/M[c][c];
            for(int k=c;k<=PB_NF;k++) M[r][k]-=fc*M[c][k];
        }
    }
    for(int r=0;r<PB_NF;r++) out[r]=M[r][PB_NF]/M[r][r];
}
/* Fit classes for planes (xf already applied). Sets g_pb_*.
   Returns 0 ok. Deterministic. */
static int pb_fit(int16_t*planes[NCH],int w,int h){
    int K=hp_env_int("HP_PB_K",24);
    if(K<1)K=1; if(K>PB_MAXK)K=PB_MAXK;
    g_pb_mode=hp_env_int("HP_PB_MODE",2);
    if(g_pb_mode<0)g_pb_mode=0; if(g_pb_mode>2)g_pb_mode=2;
    g_pb_cross=hp_env_int("HP_PB_CROSS",2);
    if(g_pb_cross<0)g_pb_cross=0; if(g_pb_cross>2)g_pb_cross=2;
    g_pb_dir=hp_env_int("HP_PB_DIR",0)?1:0;
    int iters=hp_env_int("HP_PB_ITERS",3);
    if(iters<1)iters=1; if(iters>6)iters=6;
    double rho=hp_env_int("HP_PB_RIDGE",10)/1000.0;
    int excl=hp_env_int("HP_PB_EXCL",0);
    int stride=hp_env_int("HP_PB_STRIDE",1);
    if(stride<1)stride=1; if(stride>4)stride=4;
    size_t n=(size_t)w*h;
    if(n>16777216){ g_pb_k=0; return 1; } /* feat mem guard */
    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP, nt=tw*th;
    /* features [3][n][PB_NF] int16, target/base [3][n] int16 */
    int16_t *feat=malloc(sizeof(int16_t)*3*(n?n:1)*PB_NF);
    int16_t *tgt=malloc(sizeof(int16_t)*3*(n?n:1));
    int16_t *base=malloc(sizeof(int16_t)*3*(n?n:1));
    int *assign=malloc(sizeof(int)*(nt?nt:1));
    double *tile_wp=malloc(sizeof(double)*(nt?nt:1));
    if(!feat||!tgt||!base||!assign||!tile_wp){
        free(feat);free(tgt);free(base);free(assign);free(tile_wp);
        g_pb_k=0; return 1; }
    for(int t=0;t<nt;t++) tile_wp[t]=0;
    for(int ch=1;ch<4;ch++){
        int16_t*pl=planes[ch];
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int bs=0;
            if(g_pb_mode==1) bs=pb_med(pb_tap(pl,w,x,y,-1,0),
                pb_tap(pl,w,x,y,0,-1),pb_tap(pl,w,x,y,-1,-1));
            else if(g_pb_mode==2) bs=predict_at(19,ch,pl,w,x,y);
            base[(ch-1)*n+i]=(int16_t)bs;
            tgt[(ch-1)*n+i]=(int16_t)(g_pb_mode?pl[i]-bs:pl[i]);
            int16_t*F=&feat[((size_t)(ch-1)*n+i)*PB_NF];
            for(int j=0;j<PB_NTAP;j++){
                int t=pb_tap(pl,w,x,y,pb_dx[j],pb_dy[j]);
                F[j]=(int16_t)(g_pb_mode?t-bs:t);
            }
            F[12]=0; F[13]=0;
            if(g_pb_cross){
                const int16_t*pv=planes[ch-1];
                if(g_pb_cross==2){
                    F[12]=(int16_t)(pv[i]-predict_at(19,ch-1,pv,w,x,y));
                    F[13]=(int16_t)(pv[i]-(x?pv[i-1]:0));
                } else {
                    F[12]=(int16_t)(pv[i]-(x?pv[i-1]:0));
                    F[13]=(int16_t)(pv[i]-(y?pv[i-w]:0));
                }
            }
            F[14]=1;
            if(excl){
                int wp=(g_pb_mode==2)?bs:predict_at(19,ch,pl,w,x,y);
                tile_wp[(y/TILEP)*tw+(x/TILEP)]+=pb_hcost(pl[i]-wp);
            }
        }
    }
    /* seed assignment: orientation-ratio x activity quantile grid */
    {
        double *act=malloc(sizeof(double)*nt),*rat=malloc(sizeof(double)*nt);
        double *sa=calloc(nt,sizeof(double)),*sb=calloc(nt,sizeof(double));
        int16_t*pl=planes[1];
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x; int t=(y/TILEP)*tw+(x/TILEP);
            sa[t]+=abs(pl[i]-(x?pl[i-1]:pl[i]));
            sb[t]+=abs(pl[i]-(y?pl[i-w]:pl[i]));
        }
        for(int t=0;t<nt;t++){ act[t]=sa[t]+sb[t];
            rat[t]=sa[t]/(sb[t]+1.0); }
        /* rank buckets via counting sort on doubles (nt small) */
        int nr=1,na=K; /* ratio x activity grid, nr*na>=K */
        while(nr*na>K&&na>1){ nr*=2; na=(K+nr-1)/nr; }
        if(nr*na<K){ nr=K; na=1; }
        for(int t=0;t<nt;t++){
            int ra=0,rr=0;
            for(int u=0;u<nt;u++){ if(act[u]<act[t])ra++;
                                   if(rat[u]<rat[t])rr++; }
            int ba=nt?ra*na/nt:0, br=nt?rr*nr/nt:0;
            if(ba>=na)ba=na-1; if(br>=nr)br=nr-1;
            assign[t]=(br*na+ba)%K;
        }
        free(act);free(rat);free(sa);free(sb);
    }
    /* global fit (ridge prior) + per-feature second moments */
    double Wg[3][PB_NF], smom[3][PB_NF];
    for(int ch=0;ch<3;ch++){
        double A[PB_NF][PB_NF]={{0}},v[PB_NF]={0};
        for(size_t i=0;i<n;i+=stride){
            const int16_t*F=&feat[((size_t)ch*n+i)*PB_NF];
            double t=tgt[(size_t)ch*n+i];
            for(int r=0;r<PB_NF;r++){ v[r]+=F[r]*t;
                for(int c=r;c<PB_NF;c++) A[r][c]+=(double)F[r]*F[c]; }
        }
        for(int r=0;r<PB_NF;r++){ smom[ch][r]=A[r][r]/((n+stride-1)/stride);
            for(int c=0;c<r;c++) A[r][c]=A[c][r];
            A[r][r]+=rho*((n+stride-1)/stride)*(smom[ch][r]+1.0); }
        pb_solve(A,v,Wg[ch]);
    }
    double W[PB_MAXK][3][PB_NF];
    for(int it=0;it<iters;it++){
        /* refit per class */
        for(int k=0;k<K;k++)for(int ch=0;ch<3;ch++)
            for(int j=0;j<PB_NF;j++) W[k][ch][j]=Wg[ch][j];
        {
            static _Thread_local double A[PB_MAXK][3][PB_NF][PB_NF];
            static _Thread_local double v[PB_MAXK][3][PB_NF];
            long cnt[PB_MAXK]={0};
            memset(A,0,sizeof(A)); memset(v,0,sizeof(v));
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                size_t i=(size_t)y*w+x;
                if(stride>1&&(i%stride)) continue;
                int k=assign[(y/TILEP)*tw+(x/TILEP)];
                if(k<0) continue;
                cnt[k]++;
                for(int ch=0;ch<3;ch++){
                    const int16_t*F=&feat[((size_t)ch*n+i)*PB_NF];
                    double t=tgt[(size_t)ch*n+i];
                    for(int r=0;r<PB_NF;r++){ v[k][ch][r]+=F[r]*t;
                        for(int c=r;c<PB_NF;c++)
                            A[k][ch][r][c]+=(double)F[r]*F[c]; }
                }
            }
            for(int k=0;k<K;k++)for(int ch=0;ch<3;ch++){
                if(cnt[k]<PB_NF*4) continue;
                for(int r=0;r<PB_NF;r++){
                    for(int c=0;c<r;c++) A[k][ch][r][c]=A[k][ch][c][r];
                    double lam=rho*cnt[k]*(smom[ch][r]+1.0);
                    A[k][ch][r][r]+=lam; v[k][ch][r]+=lam*Wg[ch][r];
                }
                pb_solve(A[k][ch],v[k][ch],W[k][ch]);
            }
        }
        if(it==iters-1||K==1) break;
        /* reassign tiles by heuristic cost (float weights) */
        {
            double *costs=calloc((size_t)nt*K,sizeof(double));
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                size_t i=(size_t)y*w+x; int t=(y/TILEP)*tw+(x/TILEP);
                for(int ch=0;ch<3;ch++){
                    const int16_t*F=&feat[((size_t)ch*n+i)*PB_NF];
                    int truth=planes[ch+1][i];
                    int bs=base[(size_t)ch*n+i];
                    for(int k=0;k<K;k++){
                        double s=0; const double*wt=W[k][ch];
                        for(int j=0;j<PB_NF;j++) s+=wt[j]*F[j];
                        int p=(g_pb_mode?bs:0)+(int)lround(s);
                        if(p<-256)p=-256; if(p>511)p=511;
                        costs[(size_t)t*K+k]+=pb_hcost(truth-p);
                    }
                }
            }
            for(int t=0;t<nt;t++){
                int bk=0; for(int k=1;k<K;k++)
                    if(costs[(size_t)t*K+k]<costs[(size_t)t*K+bk]) bk=k;
                assign[t]=bk;
                /* excl: tiles where PB cannot beat WP19 do not
                   pull the next refit */
                if(excl&&costs[(size_t)t*K+bk]>=tile_wp[t])
                    assign[t]=-1;
            }
            free(costs);
        }
    }
    /* quantize Q6 int8 / intercept int16 */
    memset(g_pb_w,0,sizeof(g_pb_w));
    for(int k=0;k<K;k++)for(int ch=1;ch<4;ch++)
        for(int j=0;j<PB_NF;j++){
            long q=lround(W[k][ch-1][j]*64.0);
            if(j<PB_NF-1){ if(q>127)q=127; if(q<-128)q=-128; }
            else { if(q>32767)q=32767; if(q<-32768)q=-32768; }
            g_pb_w[k][ch][j]=(int)q;
        }
    g_pb_k=K;
    fprintf(stderr,"cand pattern fit K=%d mode=%d cross=%d dir=%d "
            "iters=%d rho=%g tiles=%d\n",K,g_pb_mode,g_pb_cross,
            g_pb_dir,iters,rho,nt);
    free(feat);free(tgt);free(base);free(assign);free(tile_wp);
    return 0;
}
