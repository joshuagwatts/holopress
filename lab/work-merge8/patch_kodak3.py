#!/usr/bin/env python3
"""Kodak3 lane patch: mixg property models / WP / regime adapter.
Asserted replacements, atomic writes. Base = merge7 sources."""
import os, sys

def patch(path, pairs):
    s = open(path).read()
    for old, new in pairs:
        if s.count(old) != 1:
            print(f"FAIL {path}: count={s.count(old)} for {old[:90]!r}")
            sys.exit(1)
        s = s.replace(old, new)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(s)
    os.replace(tmp, path)
    print("patched", path, len(pairs), "hunks")

# ---------------- holopress6.c ----------------
patch("holopress6.c", [
# rap globals + regime + pred20
("""static _Thread_local int g_adapter_w[4][7]; static _Thread_local int g_adapter=0, g_adapter_want=0, g_adapter_used=0;""",
 """static _Thread_local int g_adapter_w[4][7]; static _Thread_local int g_adapter=0, g_adapter_want=0, g_adapter_used=0;
/* kodak3 regime adapter (pred20): per ch x activity-regime linear
   weights Q6, fitted offline, transmitted in hdr27 payload. */
static _Thread_local int g_rap_w[4][8][7];
static _Thread_local int g_rap_want=0, g_wp21_want=0, g_tilech_want=0, g_tilesz_lock=0;
HP_INLINE int rap_regime(int a,int b,int c,int d){
    int act=abs(a-c)+abs(b-c)+abs(d-b);
    return act<=2?0:act<=5?1:act<=10?2:act<=18?3:act<=32?4:
           act<=56?5:act<=100?6:7; }"""),
("""    if(pred==17){
        const int *w=g_adapter_w[ch];
        return (w[0]*a+w[1]*b+w[2]*c+w[3]*d+w[4]*e+w[5]*f+w[6])>>6;
    }""",
 """    if(pred==17){
        const int *w=g_adapter_w[ch];
        return (w[0]*a+w[1]*b+w[2]*c+w[3]*d+w[4]*e+w[5]*f+w[6])>>6;
    }
    if(pred==20){
        const int *w=g_rap_w[ch][rap_regime(a,b,c,d)];
        int p=(w[0]*a+w[1]*b+w[2]*c+w[3]*d+w[4]*e+w[5]*f+w[6])>>6;
        return p<-256?-256:p>511?511:p;
    }"""),
# predict_at pred20/21 handling
("""    int v[6]; wp_neigh(pl,w,x,y,v);
    if(pred<18) return predict_var_ch(pred,ch,v[0],v[1],v[2],v[3],v[4],v[5]);""",
 """    int v[6]; wp_neigh(pl,w,x,y,v);
    if(pred<18||pred==20) return predict_var_ch(pred,ch,v[0],v[1],v[2],v[3],v[4],v[5]);
    if(pred==21) return predict_at(19,ch,pl,w,x,y); /* stateful WP proxy for parse/score */"""),
# rap_fit after adapter_fit
("""    g_adapter=1;
}
static size_t match_len""",
 """    g_adapter=1;
}
static void rap_fit(int16_t *planes[NCH],int w,int h){
    size_t n=(size_t)w*h;
    for(int ch=0;ch<NCH;ch++){
        double A[8][7][7]={0}, v[8][7]={0}; long cnt[8]={0};
        int16_t *pl=planes[ch];
        for(size_t i=0;i<n;i++){
            int x=(int)(i%w), y=(int)(i/w);
            double f[7];
            f[0]=x?pl[i-1]:0; f[1]=y?pl[i-w]:0;
            f[2]=(x&&y)?pl[i-w-1]:0; f[3]=(y&&x+1<w)?pl[i-w+1]:f[1];
            f[4]=y>1?pl[i-2*w]:f[1]; f[5]=x>1?pl[i-2]:f[0]; f[6]=1;
            int rg=rap_regime((int)f[0],(int)f[1],(int)f[2],(int)f[3]);
            double t=pl[i]; cnt[rg]++;
            for(int r=0;r<7;r++){ v[rg][r]+=f[r]*t;
                for(int c=0;c<7;c++) A[rg][r][c]+=f[r]*f[c]; }
        }
        for(int rg=0;rg<8;rg++){
            for(int r=0;r<7;r++) A[rg][r][r]+= (cnt[rg]?cnt[rg]:1)*0.02;
            double M[7][8];
            for(int r=0;r<7;r++){ for(int c=0;c<7;c++) M[r][c]=A[rg][r][c];
                                  M[r][7]=v[rg][r]; }
            for(int c=0;c<7;c++){
                int piv=c; for(int r=c+1;r<7;r++)
                    if(fabs(M[r][c])>fabs(M[piv][c])) piv=r;
                for(int k=0;k<8;k++){ double t=M[c][k];M[c][k]=M[piv][k];M[piv][k]=t; }
                if(fabs(M[c][c])<1e-9) M[c][c]=1e-9;
                for(int r=0;r<7;r++){ if(r==c) continue;
                    double fc=M[r][c]/M[c][c];
                    for(int k=c;k<8;k++) M[r][k]-=fc*M[c][k];
                }
            }
            for(int r=0;r<7;r++){
                double coef=cnt[rg]?M[r][7]/M[r][r]:0;
                long q=lround(coef*64);
                if(r<6){ if(q>127)q=127; if(q<-128)q=-128; }
                else { if(q>32767)q=32767; if(q<-32768)q=-32768; }
                g_rap_w[ch][rg][r]=(int)q;
            }
        }
    }
}
static size_t match_len"""),
# g_prep: rap fit + tilech + tp_n + score stride/mapping
("""    if(!g_fast&&(g_adapter_want||g_tilepred_want||g_pred==17||getenv("HP_ADAPTER")))
        adapter_fit(g->planes,w,h);""",
 """    if(!g_fast&&(g_adapter_want||g_tilepred_want||g_pred==17||getenv("HP_ADAPTER")))
        adapter_fit(g->planes,w,h);
    if(g_rap_want) rap_fit(g->planes,w,h);"""),
("""    g_tilepred_ch=getenv("HP_TILEPRED_CH")?1:0;""",
 """    g_tilepred_ch=(getenv("HP_TILEPRED_CH")||g_tilech_want)?1:0;"""),
("""    if(getenv("HP_TILESZ")) g_tilesz=atoi(getenv("HP_TILESZ"));""",
 """    if(getenv("HP_TILESZ")&&!g_tilesz_lock) g_tilesz=atoi(getenv("HP_TILESZ"));"""),
("""        double *score=calloc((size_t)tw*th*4*18,sizeof(double));""",
 """        double *score=calloc((size_t)tw*th*4*24,sizeof(double));"""),
("""        int tp_n=hp_env_int("HP_TILEPRED_N",(g_fast?14:15)+(g_wp_tile?2:0));""",
 """        int tp_n=hp_env_int("HP_TILEPRED_N",g_fast?14:15);
        if(g_wp_tile&&tp_n<17)tp_n=17;
        if(g_rap_want&&tp_n<18)tp_n=18;
        if(g_wp21_want&&tp_n<19)tp_n=19;
        if(tp_n>19)tp_n=19;"""),
("""                    int res=pl[i]-predict_at(p==14?17:p==15?18:p==16?19:p,ch,pl,w,x,y);
                    int mm=res>=0?res*2:-res*2-1;
                    score[(t*4+(g_tilepred_ch?ch:0))*18+p]+= mm<2048?stab[mm]:1.0+1.2*(31-__builtin_clz((unsigned)mm));""",
 """                    int res=pl[i]-predict_at(p==14?17:p==15?18:p==16?19:p==17?20:p==18?21:p,ch,pl,w,x,y);
                    int mm=res>=0?res*2:-res*2-1;
                    score[(t*4+(g_tilepred_ch?ch:0))*24+p]+= mm<2048?stab[mm]:1.0+1.2*(31-__builtin_clz((unsigned)mm));"""),
("""                int bp=0; for(int p=1;p<tp_n;p++)
                    if(score[(t*4+cc)*18+p]<score[(t*4+cc)*18+bp]) bp=p;
                g_tilemap[t*nch2+cc]=(uint8_t)(bp==14?17:bp==15?18:bp==16?19:bp);""",
 """                int bp=0; for(int p=1;p<tp_n;p++){
                    if((p==15||p==16)&&!g_wp_tile) continue;
                    if(p==17&&!g_rap_want) continue;
                    if(p==18&&!g_wp21_want) continue;
                    if(score[(t*4+cc)*24+p]<score[(t*4+cc)*24+bp]) bp=p; }
                g_tilemap[t*nch2+cc]=(uint8_t)(bp==14?17:bp==15?18:bp==16?19:bp==17?20:bp==18?21:bp);"""),
# only-mixg hdr27 when ext
("""        if(only_mixg){
            size_t len=0; uint8_t *p=mix_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-mixg failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',21,(uint8_t)w,(uint8_t)(w>>8),""",
 """        if(only_mixg){
            size_t len=0; uint8_t *p=mix_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-mixg failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',(uint8_t)(p[15]?27:21),(uint8_t)w,(uint8_t)(w>>8),"""),
# tournament kodak3 hook after mixg block: anchor on lm block start
("""            if(lm_enabled()&&g_tier!=2){""",
 """            if(getenv("HP_KODAK3")&&atoi(getenv("HP_KODAK3"))&&g_tier!=2){
                /* kodak3 (hdr27): extra mixg trial with property
                   models / WP / regime-adapter ext bits; min wins,
                   never-worse. Spend gate: mixg ran and is within
                   2% of cur best (else ext gain cannot flip). */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=g_mix_len&&n>=65536&&
                       g_mix_len<=cur_best*102/100;
                fprintf(stderr,"cand kodak3 gate cur=%zu mixg=%zu go=%d\\n",
                        cur_best+9,g_mix_len?g_mix_len+9:0,go);
                if(go){
                    size_t len=0;
                    uint8_t *p=k3_encode(px,w,h,&len);
                    fprintf(stderr,"cand kodak3 size=%zu\\n",p?len+9:0);
                    hp_prof("cand-kodak3");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=27; cand_hdr8=1;
                        cand_name="kodak3"; }
                    else free(p);
                }
            }
            if(lm_enabled()&&g_tier!=2){"""),
# hdr27 decode
("""        if(hdr[3]==21){ /* context mixing in G (work-mixg) */""",
 """        if(hdr[3]==27){ /* kodak3 mixg ext (work-kodak3) */
            if(mix_decode(data,len,px,w,h)){
                fprintf(stderr,"kodak3 decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==21){ /* context mixing in G (work-mixg) */"""),
])

# ---------------- mixg.inc.c ----------------
patch("mixg.inc.c", [
# cfg ext field
("""typedef struct { int xf,pred,tilepred,mtf,cache_bits,copy,lr,mask,apm,
                 adapt,adapter,wsh,flags; } MixCfg;
static MixCfg mix_default_cfg(void){
    MixCfg c={1,0,1,128,10,0,16,0xFFFF,1,0,0,1,0}; return c; }
static int mix_cfg_valid(const MixCfg*c){
    return c->xf>=0&&c->xf<=2&&c->pred>=0&&c->pred<=17&&""",
 """typedef struct { int xf,pred,tilepred,mtf,cache_bits,copy,lr,mask,apm,
                 adapt,adapter,wsh,flags,ext; } MixCfg;
/* kodak3 ext bits (payload byte15, hdr27): 1 extra property models,
   2 WP18/19 tile preds, 4 regime-adapter pred20, 8 LMS2 correction,
   16 per-channel tilemap, 32 tilesz16, 64 stateful WP21 tile pred */
static MixCfg mix_default_cfg(void){
    MixCfg c={1,0,1,128,10,0,16,0xFFFF,1,0,0,1,0,0}; return c; }
static int mix_cfg_valid(const MixCfg*c){
    return c->xf>=0&&c->xf<=2&&c->pred>=0&&
           (c->pred<=17||(c->pred<=19&&(c->ext&2))||
            (c->pred==20&&(c->ext&4))||(c->pred==21&&(c->ext&64)))&&
           c->ext>=0&&c->ext<128&&"""),
("""    if(e){ int v[12],k=0; const char *p=e;
        while(k<12&&*p){ v[k++]=(int)strtol(p,(char**)&p,0);
                         if(*p==',') p++; }
        int *f[12]={&c.xf,&c.pred,&c.tilepred,&c.mtf,&c.cache_bits,
                    &c.copy,&c.lr,&c.mask,&c.apm,&c.adapt,&c.wsh,&c.flags};""",
 """    if(e){ int v[13],k=0; const char *p=e;
        while(k<13&&*p){ v[k++]=(int)strtol(p,(char**)&p,0);
                         if(*p==',') p++; }
        int *f[13]={&c.xf,&c.pred,&c.tilepred,&c.mtf,&c.cache_bits,
                    &c.copy,&c.lr,&c.mask,&c.apm,&c.adapt,&c.wsh,&c.flags,&c.ext};"""),
# models 16..21
("""#define MIX_NMODEL 16""",
 """#define MIX_NMODEL 22"""),
("""    int16_t lms_w[4*4*6];  /* LMS correction weights Q8 */""",
 """    int16_t lms_w[4*4*10]; /* LMS correction weights Q8 */
    int wp_err[4*8];       /* kodak3 stateful WP sub-pred err EMA <<4 */"""),
("""static const int mix_w_prior[MIX_NMODEL]={16,64,48,56,48,48,32,56,56,24,32,40,56,40,32,56};""",
 """static const int mix_w_prior[MIX_NMODEL]={16,64,48,56,48,48,32,56,56,24,32,40,56,40,32,56,48,40,40,40,48,48};"""),
("""        4*8*5,          /* 14 zero-residual run bk */
        262144};        /* 15 hash exact (W,N,prevval) */
    static const int s0s[MIX_NMODEL]={3,4,4,4,4,4,3,3,3,3,4,4,4,4,3,3};
    static const int smaxs[MIX_NMODEL]={7,7,7,7,6,7,6,5,5,6,7,7,6,6,6,5};""",
 """        4*8*5,          /* 14 zero-residual run bk */
        262144,         /* 15 hash exact (W,N,prevval) */
        4*7*7*5,        /* 16 kodak3 prev-ch W/N residual pair */
        4*8*8*64,       /* 17 kodak3 pred level x act x node */
        4*3*8*64,       /* 18 kodak3 direction x gradmag x node */
        4*7*7*5,        /* 19 kodak3 WW/NN residual pair */
        4*16*8*5,       /* 20 kodak3 prev-resid fine x act */
        262144};        /* 21 kodak3 hash (W,N,prevresid,grad) */
    static const int s0s[MIX_NMODEL]={3,4,4,4,4,4,3,3,3,3,4,4,4,4,3,3,4,4,4,4,4,3};
    static const int smaxs[MIX_NMODEL]={7,7,7,7,6,7,6,5,5,6,7,7,6,6,6,5,6,7,7,6,6,5};"""),
("""        if((c->flags&64)&&(i==7||i==8||i==15)){""",
 """        if((c->flags&64)&&(i==7||i==8||i==15||i==21)){"""),
("""    for(int i=0;i<4;i++) s->ema[i]=16; }""",
 """    for(int i=0;i<4;i++) s->ema[i]=16;
    for(int i=0;i<32;i++) s->wp_err[i]=16<<4; }"""),
# ctx fields
("""    int ap,bp,cp,dp,runbk,pred,sign,feat[6];
    uint32_t hash1,hash2,hash3; int big_hash;""",
 """    int ap,bp,cp,dp,runbk,pred,sign,feat[10];
    int pcw,pcn,lvl,dir,magbk,rww,rnn,prevfine;
    uint32_t hash1,hash2,hash3,hash4; int big_hash;"""),
("""    keys[15]=(int)((c->hash3^(uint32_t)(ng*0x9E3779B1u)^(uint32_t)(c->prefix*0x85EBCA6Bu))&(c->big_hash?1048575u:262143u)); }""",
 """    keys[15]=(int)((c->hash3^(uint32_t)(ng*0x9E3779B1u)^(uint32_t)(c->prefix*0x85EBCA6Bu))&(c->big_hash?1048575u:262143u));
    keys[16]=((ch*7+c->pcw)*7+c->pcn)*5+ng;
    keys[17]=((ch*8+c->lvl)*8+c->act)*64+nd;
    keys[18]=((ch*3+c->dir)*8+c->magbk)*64+nd;
    keys[19]=((ch*7+c->rww)*7+c->rnn)*5+ng;
    keys[20]=((ch*16+c->prevfine)*8+c->act)*5+ng;
    keys[21]=(int)((c->hash4^(uint32_t)(ng*0xC2B2AE35u)^(uint32_t)(c->prefix*0x27D4EB2Fu))&(c->big_hash?1048575u:262143u)); }"""),
# mix_bit model gating
("""    for(int i=0;i<MIX_NMODEL;i++){
        if(!(s->cfg.mask&(1<<i))){ logits[i]=0; continue; }
        logits[i]=mix_stretch(s->tab[i].p[keys[i]]);
        sum+=W[i]*logits[i]; }""",
 """    for(int i=0;i<MIX_NMODEL;i++){
        if(i<16?!(s->cfg.mask&(1<<i)):!(s->cfg.ext&1)){ logits[i]=0; continue; }
        logits[i]=mix_stretch(s->tab[i].p[keys[i]]);
        sum+=W[i]*logits[i]; }"""),
("""    for(int i=0;i<MIX_NMODEL;i++){
        if(!(s->cfg.mask&(1<<i))) continue;""",
 """    for(int i=0;i<MIX_NMODEL;i++){
        if(i<16?!(s->cfg.mask&(1<<i)):!(s->cfg.ext&1)) continue;"""),
# pred_at tilech
("""static int mix_pred_at(const MixCfg*c,int w,int x,int y,int ch){
    if(c->tilepred&&g_tilemap){
        int tw=(w+TILEP-1)/TILEP;
        return g_tilemap[(y/TILEP)*tw+(x/TILEP)]; }
    (void)ch; return c->pred; }""",
 """static int mix_pred_at(const MixCfg*c,int w,int x,int y,int ch){
    if(c->tilepred&&g_tilemap){
        int tw=(w+TILEP-1)/TILEP;
        int t=(y/TILEP)*tw+(x/TILEP);
        return g_tilemap[(c->ext&16)?t*4+ch:t]; }
    (void)ch; return c->pred; }"""),
# wp21 + lit_residual with state
("""static int mix_lit_residual(const MixCfg*c,int16_t**planes,int w,int h,
                            size_t i,int ch,int *sign_out){""",
 """static const int mix_wp21_subs[8]={0,16,1,2,4,6,7,5};
static int mix_wp21_pred(MixState*s,int ch,int a,int b,int cc,int d,int e,int f){
    long num=0,den=0;
    for(int k=0;k<8;k++){
        int p=predict_var_ch(mix_wp21_subs[k],ch,a,b,cc,d,e,f);
        int err=(s->wp_err[ch*8+k]>>4)+4;
        long wgt=(1L<<20)/(err*err);
        num+=wgt*p; den+=wgt; }
    return (int)(num/den); }
static int mix_pred_val(MixState*s,const MixCfg*c,int16_t**planes,int w,int h,
                        size_t i,int ch,int a,int b,int cc,int d,int e2,int f2){
    int x=(int)(i%w), y=(int)(i/w); (void)h;
    int pid=mix_pred_at(c,w,x,y,ch);
    if((c->flags&4)) return mix_weighted_pred(planes,w,h,i,ch,a,b,cc,d);
    if(pid==21&&s) return mix_wp21_pred(s,ch,a,b,cc,d,e2,f2);
    if(pid==18||pid==19) return predict_at(pid,ch,planes[ch],w,x,y);
    return predict_var_ch(pid,ch,a,b,cc,d,e2,f2); }
static int mix_lit_residual_s(MixState*s,const MixCfg*c,int16_t**planes,int w,int h,
                            size_t i,int ch,int *sign_out){"""),
("""    int sign; context_of(a,b,cc,d,&sign);
    int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
    int pred=(c->flags&4)?mix_weighted_pred(planes,w,h,i,ch,a,b,cc,d)
             :predict_var_ch(mix_pred_at(c,w,x,y,ch),ch,a,b,cc,d,e2,f2);
    if(sign_out)*sign_out=sign;
    (void)h;
    return (pl[i]-pred)*sign; }""",
 """    int sign; context_of(a,b,cc,d,&sign);
    int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
    int pred=mix_pred_val(s,c,planes,w,h,i,ch,a,b,cc,d,e2,f2);
    if(sign_out)*sign_out=sign;
    (void)h;
    return (pl[i]-pred)*sign; }
static int mix_lit_residual(const MixCfg*c,int16_t**planes,int w,int h,
                            size_t i,int ch,int *sign_out){
    return mix_lit_residual_s(NULL,c,planes,w,h,i,ch,sign_out); }"""),
# ctx_fill pred + neighbor residuals with state + k3 fields
("""    int sign,grad=context_of(a,b,cc,d,&sign);
    int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
    int pred=(cfg->flags&4)?mix_weighted_pred(planes,w,h,i,ch,a,b,cc,d)
             :predict_var_ch(mix_pred_at(cfg,w,x,y,ch),ch,a,b,cc,d,e2,f2);
    c->pred=pred; c->sign=sign;
    /* neighbor literal residuals (causal) */
    int rw=x?mix_lit_residual(cfg,planes,w,h,i-1,ch,NULL):0;
    int rn=y?mix_lit_residual(cfg,planes,w,h,i-w,ch,NULL):0;
    int rnw=(x&&y)?mix_lit_residual(cfg,planes,w,h,i-w-1,ch,NULL):rn;
    int rne=(y&&x+1<w)?mix_lit_residual(cfg,planes,w,h,i-w+1,ch,NULL):rn;""",
 """    int sign,grad=context_of(a,b,cc,d,&sign);
    int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
    int pred=mix_pred_val(s,cfg,planes,w,h,i,ch,a,b,cc,d,e2,f2);
    c->pred=pred; c->sign=sign;
    /* neighbor literal residuals (causal) */
    int rw=x?mix_lit_residual_s(s,cfg,planes,w,h,i-1,ch,NULL):0;
    int rn=y?mix_lit_residual_s(s,cfg,planes,w,h,i-w,ch,NULL):0;
    int rnw=(x&&y)?mix_lit_residual_s(s,cfg,planes,w,h,i-w-1,ch,NULL):rn;
    int rne=(y&&x+1<w)?mix_lit_residual_s(s,cfg,planes,w,h,i-w+1,ch,NULL):rn;"""),
("""    { int f[6]={a-b,b-cc,d-b,prev_r*sign,rw,rn};
      for(int k=0;k<6;k++){ int v=f[k];
          c->feat[k]=v>64?64:v<-64?-64:v; } }""",
 """    { int pcg=ch?(planes[ch-1][i]-(x?planes[ch-1][i-1]:planes[ch-1][i]))*sign:0;
      int f[10]={a-b,b-cc,d-b,prev_r*sign,rw,rn,(a-pred)*sign,(b-pred)*sign,
                 pcg,(pred-128)/4};
      for(int k=0;k<10;k++){ int v=f[k];
          c->feat[k]=v>64?64:v<-64?-64:v; } }
    /* kodak3 property fields (ext&1 models) */
    c->pcw=3; c->pcn=3; c->rww=3; c->rnn=3;
    if(cfg->ext&1){
        if(ch>0){
            c->pcw=mix_sbk7(x?mix_lit_residual_s(s,cfg,planes,w,h,i-1,ch-1,NULL):0);
            c->pcn=mix_sbk7(y?mix_lit_residual_s(s,cfg,planes,w,h,i-w,ch-1,NULL):0);
        }
        c->rww=mix_sbk7(x>1?mix_lit_residual_s(s,cfg,planes,w,h,i-2,ch,NULL):rw);
        c->rnn=mix_sbk7(y>1?mix_lit_residual_s(s,cfg,planes,w,h,i-2*(size_t)w,ch,NULL):rn);
    }
    if(ch==1||cfg->xf==2){ int v=pred<0?0:pred>255?255:pred; c->lvl=v>>5; }
    else c->lvl=pred<-32?0:pred<-16?1:pred<-6?2:pred<0?3:
                pred<6?4:pred<16?5:pred<32?6:7;
    { int dh=abs(a-cc), dv=abs(b-cc);
      c->dir=dh>dv*2?0:dv>dh*2?1:2;
      int g1=abs(d-b),g2=abs(b-cc),g3=abs(cc-a);
      int gm=g1>g2?(g1>g3?g1:g3):(g2>g3?g2:g3);
      c->magbk=mix_bk8(gm); }
    { int pr=ch?prev_r:rw; int pm=pr<0?-pr:pr;
      c->prevfine=mix_bk8(pm)*2+(pr>0); }
    { uint32_t h4=(uint32_t)(a+512)*0x9E3779B1u^(uint32_t)(b+512)*0x85EBCA6Bu
                 ^(uint32_t)(prev_r+512)*0xC2B2AE35u
                 ^(uint32_t)(grad*0x27D4EB2Fu)^(uint32_t)(ch*0x165667B1u);
      c->hash4=mix_hash32(h4); }"""),
# LMS2 corr
("""static int mix_corr(MixState*s,const MixCtx*c){
    int corr=0;
    if(s->cfg.flags&1) corr+=s->bias[c->ch*125+c->coarse]>>4;
    if(s->cfg.flags&2){
        int act4=c->act>3?3:c->act;
        const int16_t*w=&s->lms_w[(c->ch*4+act4)*6];
        int sum=0;
        for(int k=0;k<6;k++) sum+=w[k]*c->feat[k];
        corr+=sum>>8; }""",
 """static int mix_corr(MixState*s,const MixCtx*c){
    int corr=0;
    if(s->cfg.ext&8){
        corr+=s->bias[c->ch*125+c->coarse]>>4;
        int act4=c->act>3?3:c->act;
        const int16_t*w=&s->lms_w[(c->ch*4+act4)*10];
        int sum=0;
        for(int k=0;k<10;k++) sum+=w[k]*c->feat[k];
        corr+=sum>>8;
    } else {
    if(s->cfg.flags&1) corr+=s->bias[c->ch*125+c->coarse]>>4;
    if(s->cfg.flags&2){
        int act4=c->act>3?3:c->act;
        const int16_t*w=&s->lms_w[(c->ch*4+act4)*10];
        int sum=0;
        for(int k=0;k<6;k++) sum+=w[k]*c->feat[k];
        corr+=sum>>8; } }"""),
("""static void mix_corr_update(MixState*s,const MixCtx*c,int resid_pd,int corr){
    if(s->cfg.flags&1){""",
 """static void mix_corr_update(MixState*s,const MixCtx*c,int resid_pd,int corr){
    if(s->cfg.ext&8){
        int16_t*b=&s->bias[c->ch*125+c->coarse];
        *b=(int16_t)(*b+(((resid_pd*16)-*b)>>5));
        int act4=c->act>3?3:c->act;
        int16_t*w=&s->lms_w[(c->ch*4+act4)*10];
        int err=resid_pd-corr;
        for(int k=0;k<10;k++){
            int v=w[k]+((err*c->feat[k])>>11);
            if(v>512)v=512; if(v<-512)v=-512;
            w[k]=(int16_t)v; }
        return; }
    if(s->cfg.flags&1){"""),
# UBSan: negative left-shift in pre-existing bias update (ext8/flags1)
("""    if(s->cfg.flags&1){
        int16_t*b=&s->bias[c->ch*125+c->coarse];
        *b=(int16_t)(*b+(((resid_pd<<4)-*b)>>5)); }""",
 """    if(s->cfg.flags&1){
        int16_t*b=&s->bias[c->ch*125+c->coarse];
        *b=(int16_t)(*b+(((resid_pd*16)-*b)>>5)); }"""),
("""        int16_t*w=&s->lms_w[(c->ch*4+act4)*6];
        int err=resid_pd-corr;""",
 """        int16_t*w=&s->lms_w[(c->ch*4+act4)*10];
        int err=resid_pd-corr;"""),
# ema_update wp21 err + stateful residual
("""    for(int ch=0;ch<NCH;ch++){
        int r=mix_lit_residual(&s->cfg,planes,w,h,i,ch,NULL);
        int mag=r<0?-r:r;
        s->ema[ch]+=((mag<<4)-s->ema[ch])>>5;
        s->run[ch]=r==0?(s->run[ch]<255?s->run[ch]+1:255):0; }""",
 """    for(int ch=0;ch<NCH;ch++){
        int r=mix_lit_residual_s(s,&s->cfg,planes,w,h,i,ch,NULL);
        int mag=r<0?-r:r;
        s->ema[ch]+=((mag<<4)-s->ema[ch])>>5;
        s->run[ch]=r==0?(s->run[ch]<255?s->run[ch]+1:255):0; }
    if(s->cfg.ext&64){
        int x=(int)(i%w), y=(int)(i/w);
        for(int ch=0;ch<NCH;ch++){
            int16_t *pl=planes[ch];
            int a=x?pl[i-1]:0, b=y?pl[i-w]:0, cc=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
            for(int k=0;k<8;k++){
                int p=predict_var_ch(mix_wp21_subs[k],ch,a,b,cc,d,e2,f2);
                int err=pl[i]-p; if(err<0)err=-err;
                int *E=&s->wp_err[ch*8+k];
                *E+=((err<<4)-*E)>>4; } } }"""),
# encode events payload: tilech/rap/ext byte
("""    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    size_t tile_len=cfg->tilepred?(size_t)tw*th:0;
    size_t ad_len=cfg->adapter?32:0;
    size_t dict_len=(cfg->flags&512)?(size_t)(1+g_lm_ndict*4):0;
    size_t total=16+dict_len+tile_len+ad_len+e.out_len;""",
 """    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    size_t tile_len=cfg->tilepred?(size_t)tw*th*((cfg->ext&16)?4:1):0;
    size_t ad_len=cfg->adapter?32:0;
    size_t rap_len=(cfg->ext&4)?256:0;
    size_t dict_len=(cfg->flags&512)?(size_t)(1+g_lm_ndict*4):0;
    size_t total=16+dict_len+tile_len+ad_len+rap_len+e.out_len;"""),
("""    out[12]=cfg->wsh; out[13]=cfg->flags&0xFF;
    out[14]=(cfg->flags>>8)&0xFF; out[15]=0;""",
 """    out[12]=cfg->wsh; out[13]=cfg->flags&0xFF;
    out[14]=(cfg->flags>>8)&0xFF; out[15]=(uint8_t)cfg->ext;"""),
("""    memcpy(out+16+dict_len+tile_len+ad_len,e.out,e.out_len);""",
 """    if(rap_len){ uint8_t*q=out+16+dict_len+tile_len+ad_len;
        for(int ch=0;ch<4;ch++)for(int rg=0;rg<8;rg++){
            for(int r=0;r<6;r++) q[(ch*8+rg)*8+r]=(uint8_t)(int8_t)g_rap_w[ch][rg][r];
            q[(ch*8+rg)*8+6]=g_rap_w[ch][rg][6]&0xFF;
            q[(ch*8+rg)*8+7]=(g_rap_w[ch][rg][6]>>8)&0xFF; } }
    memcpy(out+16+dict_len+tile_len+ad_len+rap_len,e.out,e.out_len);"""),
# encode_cfg globals
("""    g_adapter_want=(cfg.flags&32)?1:0; g_palette=0;""",
 """    g_adapter_want=(cfg.flags&32)?1:0; g_palette=0;
    g_wp_tile=(cfg.ext&2)?1:0;
    g_rap_want=(cfg.ext&4)?1:0;
    g_wp21_want=(cfg.ext&64)?1:0;
    g_tilech_want=(cfg.ext&16)?1:0;
    g_tilesz=(cfg.ext&32)?16:32; g_tilesz_lock=(cfg.ext&32)?1:0;"""),
# adapter weights transmitted whenever tilemap/pred uses pred17,
# even if not fitted this trial (fast ext2 tile scoring includes
# p14; weights used in scoring are the weights transmitted)
("""    cfg.adapter=0;
    if(g_adapter){
        if(cfg.pred==17) cfg.adapter=1;
        else if(g_tilepred) for(size_t q=0;q<g_tilemap_len;q++)
            if(g_tilemap[q]==17){ cfg.adapter=1; break; } }""",
 """    cfg.adapter=0;
    if(cfg.pred==17) cfg.adapter=1;
    else if(g_tilepred) for(size_t q=0;q<g_tilemap_len;q++)
        if(g_tilemap[q]==17){ cfg.adapter=1; break; }"""),
# trials initializers add ext=0 (aggregate init would zero-fill, but be explicit for lm too)
("""        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,96},   /* YCoCg tile */
        {1,0,1,128,10,0,16,0xFFFF,1,0,0,1,96},   /* SG tile */
        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,100},  /* YCoCg weighted */
        {2,0,1,128,10,0,16,0xFFFF,1,0,0,1,96},   /* RGB tile */""",
 """        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,96,0},   /* YCoCg tile */
        {1,0,1,128,10,0,16,0xFFFF,1,0,0,1,96,0},   /* SG tile */
        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,100,0},  /* YCoCg weighted */
        {2,0,1,128,10,0,16,0xFFFF,1,0,0,1,96,0},   /* RGB tile */"""),
# decode cfg ext + tile/rap lengths + validation
("""    cfg.wsh=data[12]; cfg.flags=data[13]|(data[14]<<8);
    if(!mix_cfg_valid(&cfg)) return 1;
    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    size_t tile_len=cfg.tilepred?(size_t)tw*th:0;
    size_t ad_len=cfg.adapter?32:0;""",
 """    cfg.wsh=data[12]; cfg.flags=data[13]|(data[14]<<8); cfg.ext=data[15];
    if(!mix_cfg_valid(&cfg)) return 1;
    g_tilesz=(cfg.ext&32)?16:32;
    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    size_t tile_len=cfg.tilepred?(size_t)tw*th*((cfg.ext&16)?4:1):0;
    size_t ad_len=cfg.adapter?32:0;
    size_t rap_len=(cfg.ext&4)?256:0;"""),
("""    if(len<16+dict_len+tile_len+ad_len) return 1;""",
 """    if(len<16+dict_len+tile_len+ad_len+rap_len) return 1;"""),
("""        for(size_t q=0;q<tile_len;q++) if(g_tilemap[q]>17) return 1; }""",
 """        for(size_t q=0;q<tile_len;q++){ int tp=g_tilemap[q];
            if(tp>17&&!((tp<=19&&(cfg.ext&2))||(tp==20&&(cfg.ext&4))||
                        (tp==21&&(cfg.ext&64)))) return 1; } }"""),
("""    size_t n=(size_t)w*h;
    int16_t *planes[NCH];
    for(int c=0;c<NCH;c++) planes[c]=calloc(n?n:1,2);
    MixState s; mix_state_init(&s,&cfg,w,h);
    Dec d; dec_init(&d,data+16+dict_len+tile_len+ad_len,
                    len-16-dict_len-tile_len-ad_len);""",
 """    if(rap_len){ const uint8_t*q=data+16+dict_len+tile_len+ad_len;
        for(int ch=0;ch<4;ch++)for(int rg=0;rg<8;rg++){
            for(int r=0;r<6;r++) g_rap_w[ch][rg][r]=(int8_t)q[(ch*8+rg)*8+r];
            g_rap_w[ch][rg][6]=(int16_t)(q[(ch*8+rg)*8+6]|(q[(ch*8+rg)*8+7]<<8)); } }
    size_t n=(size_t)w*h;
    int16_t *planes[NCH];
    for(int c=0;c<NCH;c++) planes[c]=calloc(n?n:1,2);
    MixState s; mix_state_init(&s,&cfg,w,h);
    Dec d; dec_init(&d,data+16+dict_len+tile_len+ad_len+rap_len,
                    len-16-dict_len-tile_len-ad_len-rap_len);"""),
# decode sign calls with state
("""                        int sign; mix_lit_residual(&cfg,planes,w,h,i,ch,&sign);
                        MixCtx c; mix_ctx_fill(&s,planes,w,h,i,ch,prev_r,4,&c);""",
 """                        int sign; mix_lit_residual_s(&s,&cfg,planes,w,h,i,ch,&sign);
                        MixCtx c; mix_ctx_fill(&s,planes,w,h,i,ch,prev_r,4,&c);"""),
("""                    int sign; mix_lit_residual(&cfg,planes,w,h,i,ch,&sign);
                    MixCtx c; mix_ctx_fill(&s,planes,w,h,i,ch,prev_r,tok,&c);""",
 """                    int sign; mix_lit_residual_s(&s,&cfg,planes,w,h,i,ch,&sign);
                    MixCtx c; mix_ctx_fill(&s,planes,w,h,i,ch,prev_r,tok,&c);"""),
# encode sign calls with state
("""                        int sign; mix_lit_residual(cfg,g->planes,w,h,i,ch,&sign);
                        int base=g->planes[ch][i-E->dist]+(k?delta[ch]:0);""",
 """                        int sign; mix_lit_residual_s(&s,cfg,g->planes,w,h,i,ch,&sign);
                        int base=g->planes[ch][i-E->dist]+(k?delta[ch]:0);"""),
("""                    int sign; mix_lit_residual(cfg,g->planes,w,h,i,ch,&sign);
                    int mm=g->m_sym[(i*2+kk)*4+ch];""",
 """                    int sign; mix_lit_residual_s(&s,cfg,g->planes,w,h,i,ch,&sign);
                    int mm=g->m_sym[(i*2+kk)*4+ch];"""),
# new-model prior scale: flags2048 zero prior, flags4096 prior/8
# (payload flags, decoder-identical; ext1 models only)
("""    for(int i=0;i<160;i++) for(int j=0;j<MIX_NMODEL;j++)
        s->weights[i*MIX_NMODEL+j]=(int16_t)(mix_w_prior[j]>>c->wsh);""",
 """    for(int i=0;i<160;i++) for(int j=0;j<MIX_NMODEL;j++){
        int pr=mix_w_prior[j];
        if(j>=16&&(c->flags&2048)) pr=0;
        else if(j>=16&&(c->flags&4096)) pr>>=3;
        s->weights[i*MIX_NMODEL+j]=(int16_t)(pr>>c->wsh); }"""),
# lm trials ext
("""        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024},
        {1,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024},
        {2,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024},""",
 """        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024,0},
        {1,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024,0},
        {2,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024,0},"""),
])

patch("mixg.inc.c", [
("""    uint8_t *sv_tilemap=g_tilemap; size_t sv_tilemap_len=g_tilemap_len;
    int sv_adapter_w[4][7]; memcpy(sv_adapter_w,g_adapter_w,sizeof(sv_adapter_w));
    hp_g_shared_reset();
    g_tilemap=NULL; g_tilemap_len=0;
    int present=0; MixCfg env_cfg=mix_cfg_env(&present);""",
 """    uint8_t *sv_tilemap=g_tilemap; size_t sv_tilemap_len=g_tilemap_len;
    int sv_adapter_w[4][7]; memcpy(sv_adapter_w,g_adapter_w,sizeof(sv_adapter_w));
    int sv_tilesz=g_tilesz,sv_wpt=g_wp_tile,sv_rap=g_rap_want,
        sv_wp21=g_wp21_want,sv_tch=g_tilech_want,sv_tlock=g_tilesz_lock;
    hp_g_shared_reset();
    g_tilemap=NULL; g_tilemap_len=0;
    int present=0; MixCfg env_cfg=mix_cfg_env(&present);"""),
])
# k3_encode + g_mix_len: append helpers via holopress6.c global + mixg end of mix_encode
patch("holopress6.c", [
("""static _Thread_local int g_mix_best_xf=-1;""",
 """static _Thread_local int g_mix_best_xf=-1;
static _Thread_local size_t g_mix_len=0;
static uint8_t *k3_encode(uint32_t*px,int w,int h,size_t*out_len);"""),
])
patch("mixg.inc.c", [
("""    memset(color_cache,0,sizeof(color_cache));
    *out_len=best_len;
    return best; }

static int mix_decode""",
 """    g_tilesz=sv_tilesz; g_wp_tile=sv_wpt; g_rap_want=sv_rap;
    g_wp21_want=sv_wp21; g_tilech_want=sv_tch; g_tilesz_lock=sv_tlock;
    memset(color_cache,0,sizeof(color_cache));
    g_mix_len=best_len;
    *out_len=best_len;
    return best; }

/* kodak3 tournament trial: ext bits from HP_KODAK3_EXT (default set
   by lane results), xf = mixg best xf (+ optional second xf). */
static uint8_t *k3_encode(uint32_t*px,int w,int h,size_t*out_len){
    int ext=hp_env_int("HP_KODAK3_EXT",K3_DEFAULT_EXT);
    int nxf=hp_env_int("HP_KODAK3_XF",1);
    int kpasses=hp_env_int("HP_KODAK3_PASSES",K3_DEFAULT_PASSES);
    int kflags=hp_env_int("HP_KODAK3_FLAGS",K3_DEFAULT_FLAGS);
    int xf0=g_mix_best_xf>=0&&g_mix_best_xf<=1?g_mix_best_xf:0;
    uint8_t *best=NULL; size_t best_len=0;
    for(int t=0;t<nxf&&t<2;t++){
        MixCfg c={t?1-xf0:xf0,0,1,128,10,0,16,0xFFFF,1,0,0,1,96,ext};
        size_t len=0;
        /* reuse mix_encode single-trial path via env cfg */
        char buf[96];
        snprintf(buf,sizeof(buf),"%d,0,1,128,10,0,16,65535,1,0,1,%d,%d",c.xf,kflags,ext);
        const char *sv=getenv("HP_MIXG_CFG");
        char svbuf[128]={0}; if(sv)snprintf(svbuf,sizeof(svbuf),"%s",sv);
        const char *svp=getenv("HP_MIXG_PASSES");
        char svpbuf[32]={0}; if(svp)snprintf(svpbuf,sizeof(svpbuf),"%s",svp);
        setenv("HP_MIXG_CFG",buf,1);
        if(kpasses>0){ char pb[16]; snprintf(pb,sizeof(pb),"%d",kpasses);
                       setenv("HP_MIXG_PASSES",pb,1); }
        uint8_t *p=mix_encode(px,w,h,&len);
        if(sv)setenv("HP_MIXG_CFG",svbuf,1); else unsetenv("HP_MIXG_CFG");
        if(kpasses>0){ if(svp)setenv("HP_MIXG_PASSES",svpbuf,1);
                       else unsetenv("HP_MIXG_PASSES"); }
        fprintf(stderr,"cand kodak3 trial xf%d ext%d size=%zu\\n",
                c.xf,ext,p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best; }

static int mix_decode"""),
])
# K3_DEFAULT_EXT placeholder define at top of mixg
patch("mixg.inc.c", [
("""typedef struct { int xf,pred,tilepred,mtf,cache_bits,copy,lr,mask,apm,""",
 """#ifndef K3_DEFAULT_EXT
#define K3_DEFAULT_EXT 2
#endif
#ifndef K3_DEFAULT_PASSES
#define K3_DEFAULT_PASSES 4
#endif
#ifndef K3_DEFAULT_FLAGS
#define K3_DEFAULT_FLAGS 96
#endif
typedef struct { int xf,pred,tilepred,mtf,cache_bits,copy,lr,mask,apm,"""),
])
print("ok")
