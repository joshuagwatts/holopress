/* ---------- spatial/joint value-set cascade (work-cathfm4, hdr[3]=19)
   Clean-room integer ideas only; no fm4/libjxl/AGPL/GPL code.
   Diagnosis (cathedral six): R-G/B-G given exact G hit ~99.5% in
   MTF sets (nearly free); the cost is G, whose cascade key is exact
   alpha (=255 const on cathedral: one global MTF set). Spatial keys
   are far stronger: G|(W_G,N_G) hit 61-74% avg-index <0.8, joint
   pixel|(W,N) hit 49-60% avg-index ~0.2, pixel|N hit 73-80%.
   This mode = J-core host (SG xf=1, pixel-major, per-16x16-tile
   predictors, grad729 x max_error x prev-channel contexts, exact-G
   channel cascade key2) + two cheaper-of value-set layers on top:
     joint pixel sets keyed by neighbor pixels (W,N) / N / W
       (hashed buckets, MTF RGBA values; hit skips all channels)
     per-channel spatial sets keyed by (W_ch,N_ch) exact pair
       (hashed; or N-only/W-only class) before the channel cascade
   Sets are decoder-derived MTF lists (zero transmitted set),
   updated after every pixel/channel on every path. Esc/tree probs
   are keyed by coarse neighbor-equality contexts (not the exact
   bucket) to avoid adaptation dilution; per-bucket esc is a flag.
   Encoder picks min estimated Q8 cost among joint-hit / spatial-hit
   / cascade paths, accounting sequential esc-bit taxes exactly.
   Payload: 12B cfg [joint_mask,joint_setmax,spatial_mask,
   spatial_setmax,casc_adapt,warm,host_adapt,prevmode,flags,key,0,0]
   + tile-mode bits + one adaptive-binary stream.
   flags: 1 extra tile modes (12 vs 8), 2 spatial N-only,
   4 spatial W-only, 8 joint order N,WN,W, 16 joint esc per bucket,
   32 spatial esc per bucket.
   Env: HP_CATH=1 / HP_MERGE4 tournament candidate (gate in main),
   HP_CATH_CFG=10 ints isolation override, HP_CATH_BIAS_JOINT /
   HP_CATH_BIAS_SPATIAL Q8 decision bias (encoder-only),
   HP_CATH_TBONUS / HP_CATH_TILECAP tile scoring (encoder-only),
   HP_CATH_DEBUG stats. --only-cath isolation. */
typedef struct { int joint_mask,joint_setmax,spatial_mask,
                 spatial_setmax,casc_adapt,warm,host_adapt,
                 prevmode,flags,key,joint_adapt,flags2; } CathCfg;
static int cath_cfg_valid(const CathCfg*c){
    if(c->joint_mask<0||c->joint_mask>255) return 0;
    if(c->joint_setmax!=8&&c->joint_setmax!=16&&
       c->joint_setmax!=32&&c->joint_setmax!=64) return 0;
    if(c->spatial_mask<0||c->spatial_mask>15) return 0;
    if(c->spatial_setmax!=8&&c->spatial_setmax!=16&&
       c->spatial_setmax!=32&&c->spatial_setmax!=64) return 0;
    if(c->casc_adapt<1||c->casc_adapt>8) return 0;
    if(c->warm<0||c->warm>3) return 0;
    if(c->host_adapt<1||c->host_adapt>8) return 0;
    if(!(c->prevmode>=0&&c->prevmode<=3)&&
       !(c->prevmode>=10&&c->prevmode<=12)) return 0;
    if(c->flags<0||c->flags>63) return 0;
    if(c->key<0||c->key>11||c->key==9) return 0;
    if(c->joint_adapt<0||c->joint_adapt>8) return 0;
    if(c->flags2<0||c->flags2>15) return 0;
    return 1;
}
static CathCfg cath_default_cfg(void){
    CathCfg c={14,32,0,16,3,1,4,1,1,4,4,0}; return c;
}
static CathCfg cath_cfg_env(void){
    CathCfg c=cath_default_cfg();
    const char *e=getenv("HP_CATH_CFG");
    if(e){ int v[12],k=0; const char *p=e;
        while(k<12&&*p){ v[k++]=strtol(p,(char**)&p,10);
                         if(*p==',') p++; }
        int *f[12]={&c.joint_mask,&c.joint_setmax,&c.spatial_mask,
            &c.spatial_setmax,&c.casc_adapt,&c.warm,&c.host_adapt,
            &c.prevmode,&c.flags,&c.key,&c.joint_adapt,&c.flags2};
        for(int i=0;i<k;i++) *f[i]=v[i];
    }
    return c;
}
static int cath_enabled(void){
    const char *e=getenv("HP_CATH");
    if(e) return atoi(e)!=0;
    if(getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5"))) return 1;
    const char *c=getenv("HP_CAND");
    return c&&strstr(c,"cath")!=NULL;
}
static uint32_t cath_mix(uint32_t a,uint32_t b){
    uint32_t h=a*0x9E3779B1u^b*0x85EBCA6Bu;
    h^=h>>13; h*=0xC2B2AE35u; h^=h>>16; return h;
}
#define CATH_JBUCKETS(l) (((l)==0||(l)==5||(l)==6)?32768:16384)
typedef struct {
    CathCfg cfg; int w,h,tw,th;
    int16_t *planes[4]; uint8_t *errmap[4]; uint8_t *tmodes;
    uint16_t *probs; uint8_t *touched; int nctx,eb,pb,prevmode;
    uint16_t mode_prob[16][4];
    CascState *cs; CascCfg cc;
    uint32_t *jset[8]; uint8_t *jsz[8];
    uint16_t jesc[8][16], jtree[8][16][24];
    uint16_t *jesc_b[8]; CascCfg ccj;
    int16_t *sset[4]; uint8_t *ssz[4]; int sbuckets;
    uint16_t sesc[4][8], stree[4][8][24];
    uint16_t *sesc_b[4];
    long stat_jhit[8],stat_shit[4],stat_esc;
} CathState;
static int cath_pred(int mode,int a,int b,int c,int d){
    switch(mode){
        case 8: return (a+d)>>1;
        case 9: return (b+d)>>1;
        case 10: return med(a,b,d);
        case 11: return (2*a+2*b+d-c)>>2;
        default: return predict_mode(mode,a,b,c,d);
    }
}
static int cath_nmodes(const CathCfg*c){ return (c->flags&1)?12:8; }
static void cath_init(CathState*s,const CathCfg*c,int w,int h,int decode){
    memset(s,0,sizeof(*s));
    s->cfg=*c; s->w=w; s->h=h; s->tw=(w+TILE-1)/TILE;
    s->th=(h+TILE-1)/TILE;
    s->prevmode=c->prevmode>=10?c->prevmode-10:c->prevmode;
    s->eb=c->prevmode>=10?1:4;
    s->pb=s->prevmode==3?1:s->prevmode==2?16:4;
    size_t n=(size_t)w*h;
    for(int q=0;q<4;q++){
        s->planes[q]=decode?calloc(n,2):malloc(n*2);
        s->errmap[q]=calloc(n,1);
    }
    s->tmodes=malloc((size_t)4*s->tw*s->th);
    s->nctx=4*729*s->eb*s->pb;
    s->probs=calloc((size_t)s->nctx*NBIT,2);
    esc_register_base(s->probs,(size_t)s->nctx*NBIT,1,s->eb,s->pb);
    esc_register_base(&s->jesc[0][0],8*16,7,1,1);
    esc_register_base(&s->jtree[0][0][0],8*16*24,8,1,1);
    esc_register_base(&s->sesc[0][0],4*8,9,1,1);
    esc_register_base(&s->stree[0][0][0],4*8*24,10,1,1);
    esc_register_base(&s->mode_prob[0][0],16*4,11,1,1);
    s->touched=calloc(s->nctx,1);
    for(int i=0;i<16;i++)for(int j=0;j<4;j++)s->mode_prob[i][j]=2048;
    s->cc=(CascCfg){1,c->key,64,c->casc_adapt,0,0,c->warm,0,0,0};
    s->ccj=s->cc;
    if(c->joint_adapt)s->ccj.casc_adapt=c->joint_adapt;
    s->cs=casc_new(64,1);
    for(int l=0;l<8;l++){
        for(int i=0;i<16;i++){ s->jesc[l][i]=2048;
            for(int j=0;j<24;j++)s->jtree[l][i][j]=2048; }
        if(c->joint_mask&(1<<l)){
            s->jset[l]=calloc((size_t)CATH_JBUCKETS(l)*c->joint_setmax,4);
            s->jsz[l]=calloc(CATH_JBUCKETS(l),1);
            if(c->flags&16){
                s->jesc_b[l]=malloc((size_t)CATH_JBUCKETS(l)*2);
                for(int i=0;i<CATH_JBUCKETS(l);i++)s->jesc_b[l][i]=2048;
            }
        }
    }
    s->sbuckets=(c->flags&6)?512:32768;
    for(int ch=0;ch<4;ch++){
        for(int i=0;i<8;i++){ s->sesc[ch][i]=2048;
            for(int j=0;j<24;j++)s->stree[ch][i][j]=2048; }
        if(c->spatial_mask&(1<<ch)){
            s->sset[ch]=calloc((size_t)s->sbuckets*c->spatial_setmax,2);
            s->ssz[ch]=calloc(s->sbuckets,1);
            if(c->flags&32){
                s->sesc_b[ch]=malloc((size_t)s->sbuckets*2);
                for(int i=0;i<s->sbuckets;i++)s->sesc_b[ch][i]=2048;
            }
        }
    }
}
static void cath_free(CathState*s){
    for(int q=0;q<4;q++){ free(s->planes[q]); free(s->errmap[q]);
        free(s->sset[q]); free(s->ssz[q]); free(s->sesc_b[q]); }
    for(int l=0;l<8;l++){ free(s->jset[l]); free(s->jsz[l]);
        free(s->jesc_b[l]); }
    free(s->tmodes); free(s->probs); free(s->touched);
    casc_free(s->cs);
}
static void cath_choose_modes(CathState*s){
    static double logtab[1024]; static int init=0;
    if(!init){ init=1; for(int q=0;q<1024;q++)logtab[q]=log2(1.0+q); }
    double bonus=hp_env_int("HP_CATH_TBONUS",16);
    double cap=hp_env_int("HP_CATH_TILECAP",0)/10.0;
    int w=s->w,h=s->h,nm=cath_nmodes(&s->cfg);
    for(int ch=0;ch<4;ch++){
        int16_t*pl=s->planes[ch];
        for(int ty=0;ty<s->th;ty++)for(int tx=0;tx<s->tw;tx++){
            double costs[12]={0};
            for(int y=ty*TILE;y<h&&y<(ty+1)*TILE;y++)
            for(int x=tx*TILE;x<w&&x<(tx+1)*TILE;x++){
                size_t i=(size_t)y*w+x;
                int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
                    d=(y&&x+1<w)?pl[i-w+1]:b;
                for(int mode=0;mode<nm;mode++){
                    int r=abs(pl[i]-cath_pred(mode,a,b,cc,d));
                    double co=r==0?0.0:0.5+logtab[r<1023?r:1023];
                    if(cap>0&&co>cap)co=cap;
                    costs[mode]+=co;
                }
            }
            int tt=(ch*s->th+ty)*s->tw+tx;
            int lm=tx?s->tmodes[tt-1]:-1;
            int tm=ty?s->tmodes[tt-s->tw]:-1;
            int bm=0; double bc=1e300;
            for(int mode=0;mode<nm;mode++){
                double cost=costs[mode];
                if(mode==lm||mode==tm)cost-=bonus;
                if(cost<bc){bc=cost;bm=mode;}
            }
            s->tmodes[tt]=(uint8_t)bm;
        }
    }
}
static void cath_modes_enc(CathState*s,Enc*ed){
    int nm=cath_nmodes(&s->cfg),bits=nm>8?4:3;
    g_adapt_shift=s->cfg.host_adapt;
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<s->th;ty++)
    for(int tx=0;tx<s->tw;tx++){
        int tt=(ch*s->th+ty)*s->tw+tx;
        int ctxm=tx?s->tmodes[tt-1]:(ty?s->tmodes[tt-s->tw]:0);
        for(int b=bits-1;b>=0;b--)
            enc_bit(ed,&s->mode_prob[ctxm][b],(s->tmodes[tt]>>b)&1);
    }
}
static int cath_modes_dec(CathState*s,Dec*dd){
    int nm=cath_nmodes(&s->cfg),bits=nm>8?4:3;
    g_adapt_shift=s->cfg.host_adapt;
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<s->th;ty++)
    for(int tx=0;tx<s->tw;tx++){
        int tt=(ch*s->th+ty)*s->tw+tx;
        int ctxm=tx?s->tmodes[tt-1]:(ty?s->tmodes[tt-s->tw]:0);
        int bm=0;
        for(int b=bits-1;b>=0;b--)
            if(dec_bit(dd,&s->mode_prob[ctxm][b]))bm|=1<<b;
        if(bm>=nm)return -1;
        s->tmodes[tt]=(uint8_t)bm;
    }
    return 0;
}
/* joint layers: 0 (W,N) 1 N 2 W 3 NE 4 NW 5 (N,NE) 6 (W,NW) 7 NN */
static int cath_jbucket(int layer,uint32_t pw,uint32_t pn,
                        uint32_t pne,uint32_t pnw,uint32_t pnn){
    uint32_t hh;
    switch(layer){
        case 0: hh=cath_mix(pw,pn); break;
        case 5: hh=cath_mix(pn,pne); break;
        case 6: hh=cath_mix(pw,pnw); break;
        case 1: hh=cath_mix(pn,0x1234567u+layer); break;
        case 2: hh=cath_mix(pw,0x1234567u+layer); break;
        case 3: hh=cath_mix(pne,0x1234567u+layer); break;
        case 4: hh=cath_mix(pnw,0x1234567u+layer); break;
        default: hh=cath_mix(pnn,0x1234567u+layer); break;
    }
    return (int)(hh>>(32-(CATH_JBUCKETS(layer)==32768?15:14)));
}
static int cath_sbucket(CathState*s,int a,int b){
    if(s->cfg.flags&2) return b+256<0?0:b+256>511?511:b+256;
    if(s->cfg.flags&4) return a+256<0?0:a+256>511?511:a+256;
    return (int)(cath_mix((uint32_t)(a+256),(uint32_t)(b+256))>>17);
}
static int cath_jfind(CathState*s,int l,int bk,uint32_t px){
    uint32_t*set=s->jset[l]+(size_t)bk*s->cfg.joint_setmax;
    for(int k=0;k<s->jsz[l][bk];k++)if(set[k]==px)return k;
    return -1;
}
static void cath_jupdate(CathState*s,int l,int bk,uint32_t px){
    uint32_t*set=s->jset[l]+(size_t)bk*s->cfg.joint_setmax;
    int idx=cath_jfind(s,l,bk,px);
    if(idx>=0&&(s->cfg.flags2&1)){ if(idx>0){ set[idx]=set[idx-1];
        set[idx-1]=px; } }
    else if(idx>=0&&(s->cfg.flags2&2)){ int to=idx>4?idx-4:0;
        memmove(&set[to+1],&set[to],4*(size_t)(idx-to)); set[to]=px; }
    else if(idx>=0){ memmove(&set[1],&set[0],4*(size_t)idx); set[0]=px; }
    else{ int sz=s->jsz[l][bk];
        int mv=sz<s->cfg.joint_setmax?sz:s->cfg.joint_setmax-1;
        memmove(&set[1],&set[0],4*(size_t)mv); set[0]=px;
        if(sz<s->cfg.joint_setmax)s->jsz[l][bk]=(uint8_t)(sz+1); }
}
static int cath_sfind(CathState*s,int ch,int bk,int val){
    int16_t*set=s->sset[ch]+(size_t)bk*s->cfg.spatial_setmax;
    for(int k=0;k<s->ssz[ch][bk];k++)if(set[k]==val)return k;
    return -1;
}
static void cath_supdate(CathState*s,int ch,int bk,int val){
    if(bk<0)return;
    int16_t*set=s->sset[ch]+(size_t)bk*s->cfg.spatial_setmax;
    int idx=cath_sfind(s,ch,bk,val);
    if(idx>=0&&(s->cfg.flags2&1)){ if(idx>0){ set[idx]=set[idx-1];
        set[idx-1]=(int16_t)val; } }
    else if(idx>=0&&(s->cfg.flags2&2)){ int to=idx>4?idx-4:0;
        memmove(&set[to+1],&set[to],2*(size_t)(idx-to));
        set[to]=(int16_t)val; }
    else if(idx>=0){ memmove(&set[1],&set[0],2*(size_t)idx);
        set[0]=(int16_t)val; }
    else{ int sz=s->ssz[ch][bk];
        int mv=sz<s->cfg.spatial_setmax?sz:s->cfg.spatial_setmax-1;
        memmove(&set[1],&set[0],2*(size_t)mv); set[0]=(int16_t)val;
        if(sz<s->cfg.spatial_setmax)s->ssz[ch][bk]=(uint8_t)(sz+1); }
}
/* one pixel-major pass; mode 1 encode, 2 decode. px filled both. */
static int cath_pass(CathState*s,uint32_t*px,Enc*enc,Dec*dec,int mode){
    CathCfg*c=&s->cfg; int w=s->w,h=s->h;
    int bias_j=hp_env_int("HP_CATH_BIAS_JOINT",-64);
    int bias_s=hp_env_int("HP_CATH_BIAS_SPATIAL",0);
    int order[8]={0,1,2,3,4,5,6,7};
    if(c->flags&8){ order[0]=1; order[1]=0; }
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x;
        uint32_t pw=x?px[i-1]:(y?px[i-w]:0);
        uint32_t pn=y?px[i-w]:pw;
        uint32_t pnw=(x&&y)?px[i-w-1]:pn;
        uint32_t pne=(y&&x+1<w)?px[i-w+1]:pn;
        int jctx=((pw==pn)?8:0)|((pw==pnw)?4:0)|((pn==pne)?2:0)|
                 ((pne==pnw)?1:0);
        uint32_t pnn=y>=2?px[i-2*(size_t)w]:pn;
        int jbk[8],jidx[8];
        for(int l=0;l<8;l++){ jbk[l]=-1; jidx[l]=-1;
            if(c->joint_mask&(1<<l)){
                jbk[l]=cath_jbucket(l,pw,pn,pne,pnw,pnn);
                if(mode==1)jidx[l]=cath_jfind(s,l,jbk[l],px[i]);
            } }
        int cur[4]={0,0,0,0};
        if(mode==1)for(int q=0;q<4;q++)cur[q]=s->planes[q][i];
        int gb=casc_gb(s->planes[0],w,x,y,i);
        int pred[4],signv[4],resv[4]={0,0,0,0},mv[4]={0,0,0,0};
        int sbk[4],sidx[4],sctx[4];
        uint16_t*P[4];
        int prev_res=0;
        /* per-channel context/predictor; decoder prev_res and cur[0..]
           for valb need actual previous channels, so decoder recomputes
           ctx inside its channel loop below. Encoder does it here. */
        int nab[4][4];
        for(int ch=0;ch<4;ch++){
            int16_t*pl=s->planes[ch];
            int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            nab[ch][0]=a; nab[ch][1]=b; nab[ch][2]=cc; nab[ch][3]=d;
            int sign,grad=context_of_q(a,b,cc,d,&sign,6);
            int tmode=s->tmodes[(ch*s->th+y/TILE)*s->tw+x/TILE];
            pred[ch]=cath_pred(tmode,a,b,cc,d); signv[ch]=sign;
            sctx[ch]=((a==b)?4:0)|((a==cc)?2:0)|((b==d)?1:0);
            sbk[ch]=-1; sidx[ch]=-1;
            if(c->spatial_mask&(1<<ch)){
                sbk[ch]=cath_sbucket(s,a,b);
                if(mode==1)sidx[ch]=cath_sfind(s,ch,sbk[ch],cur[ch]);
            }
            (void)grad;
        }
        /* ctx/P per channel, given cur[0..ch-1] and prev_res chain.
           Encoder: cur full, prev_res from actual residuals.
           Decoder joint-hit: cur from px, residuals computed.
           Decoder escape: computed channel by channel in loop. */
        #define CATH_CTX(ch_,prev_res_) do{ \
            int a_=nab[ch_][0],b_=nab[ch_][1],cc_=nab[ch_][2], \
                d_=nab[ch_][3]; \
            int sg_,grad_=context_of_q(a_,b_,cc_,d_,&sg_,6); \
            int errb_=0; \
            if(s->eb>1){ uint8_t*em_=s->errmap[ch_]; \
                int ew_=x?em_[i-1]:0,en_=y?em_[i-w]:0, \
                    enw_=(x&&y)?em_[i-w-1]:0, \
                    ene_=(y&&x+1<w)?em_[i-w+1]:en_; \
                int me_=ew_; if(en_>me_)me_=en_; if(enw_>me_)me_=enw_; \
                if(ene_>me_)me_=ene_; errb_=cj_errb(me_,4); } \
            int prevb_=0; \
            if(s->pb>1){ int valb_; \
                if(ch_==0)valb_=((x?s->planes[0][i-1]:0)>>6)&3; \
                else if(ch_==1)valb_=(cur[0]>>6)&3; \
                else if(ch_==2)valb_=(cur[1]>>6)&3; \
                else valb_=cur[2]<-16?0:cur[2]<0?1:cur[2]<16?2:3; \
                int resb_=cj_errb(abs(prev_res_),4); \
                prevb_=s->prevmode==0?valb_:s->prevmode==1?resb_: \
                       valb_*4+resb_; } \
            int ctx_=((ch_*729+grad_)*s->eb+errb_)*s->pb+prevb_; \
            if(!s->touched[ctx_]){ s->touched[ctx_]=1; \
                uint16_t*P0_=&s->probs[(size_t)ctx_*NBIT]; \
                for(int q_=0;q_<NBIT;q_++)P0_[q_]=2048; } \
            P[ch_]=&s->probs[(size_t)ctx_*NBIT]; \
        }while(0)
        { /* escmix v3 spatial context (decoder-identical) */
            uint32_t h1=0x811C9DC5u;
            for(int q=0;q<4;q++) for(int t=0;t<4;t++){
                h1^=(uint32_t)(nab[q][t]+512); h1*=0x01000193u; }
            g_esc_sp1=h1; g_esc_sp_ch=4;
            for(int q=0;q<4;q++){
                uint32_t hh=esc_hash32((uint32_t)(nab[q][0]+512)*0x9E3779B1u^
                    (uint32_t)(nab[q][1]+512)*0x85EBCA6Bu^
                    (uint32_t)(nab[q][2]+512)*0xC2B2AE35u^
                    (uint32_t)(nab[q][3]+512)*0x27D4EB2Fu^
                    (uint32_t)(pred[q]+512)*0x165667B1u^(uint32_t)q);
                g_esc_sp_ch_hash[q]=hh; }
            g_esc_sp_ch_hash[4]=h1;
        }
        if(mode==1){
            prev_res=0;
            for(int ch=0;ch<4;ch++){
                CATH_CTX(ch,prev_res);
                resv[ch]=(cur[ch]-pred[ch])*signv[ch];
                mv[ch]=resv[ch]>=0?resv[ch]*2:-resv[ch]*2-1;
                prev_res=resv[ch];
            }
            int use_sp[4]; long total_ch=0;
            for(int ch=0;ch<4;ch++){
                int clsE,clsC,eE,eC,bidx,delta,neE,neC;
                casc_decide(s->cs,&s->cc,P[ch],NULL,1,0,mv[ch],cur[ch],
                            ch,cur,gb,1,0,&clsE,&clsC,&eE,&eC,&bidx,
                            &delta,&neE,&neC);
                int casc_cost=img3_residual_cost_q8(P[ch],mv[ch])-delta;
                int best=casc_cost; use_sp[ch]=0;
                if(sbk[ch]>=0&&s->ssz[ch][sbk[ch]]>0){
                    uint16_t ep=(c->flags&32)?s->sesc_b[ch][sbk[ch]]
                                             :s->sesc[ch][sctx[ch]];
                    int esc0=img3_bit_cost_q8(ep,0);
                    if(sidx[ch]>=0){
                        int sp=img3_bit_cost_q8(ep,1)+
                            img3_exp_cost_q8(s->stree[ch][sctx[ch]],
                                             sidx[ch]+1)+bias_s;
                        if(sp<esc0+casc_cost){ best=sp; use_sp[ch]=1; }
                        else best=esc0+casc_cost;
                    } else best=esc0+casc_cost;
                }
                total_ch+=best;
            }
            long tax=0,best_total=0; int best_layer=-1;
            for(int oi=0;oi<8;oi++){
                int l=order[oi];
                if(!(c->joint_mask&(1<<l)))continue;
                if(s->jsz[l][jbk[l]]==0)continue;
                uint16_t ep=(c->flags&16)?s->jesc_b[l][jbk[l]]
                                         :s->jesc[l][jctx];
                if(jidx[l]>=0){
                    long hc=tax+img3_bit_cost_q8(ep,1)+
                        img3_exp_cost_q8(s->jtree[l][jctx],jidx[l]+1)
                        +bias_j;
                    if(best_layer<0||hc<best_total){
                        best_total=hc; best_layer=l; }
                }
                tax+=img3_bit_cost_q8(ep,0);
            }
            long esc_total=tax+total_ch;
            if(best_layer>=0&&best_total<esc_total){
                int l=best_layer;
                for(int oi=0;oi<8;oi++){
                    int l2=order[oi];
                    if(!(c->joint_mask&(1<<l2)))continue;
                    if(s->jsz[l2][jbk[l2]]==0)continue;
                    uint16_t*ep=(c->flags&16)?&s->jesc_b[l2][jbk[l2]]
                                             :&s->jesc[l2][jctx];
                    g_adapt_shift=s->ccj.casc_adapt;
                    casc_enc_bit(enc,ep,l2==l,&s->ccj);
                    if(l2==l){
                        casc_enc_exp(enc,s->jtree[l][jctx],jidx[l]+1,
                                     &s->ccj);
                        break;
                    }
                }
                s->stat_jhit[l]++;
                for(int ch=0;ch<4;ch++){
                    int clsE=casc_cls(&s->cc,0,ch,cur,gb,1);
                    int clsC=casc_cls(&s->cc,1,ch,cur,gb,1);
                    casc_update_one(s->cs,0,clsE,cur[ch]);
                    casc_update_one(s->cs,1,clsC,cur[ch]);
                    if(sbk[ch]>=0)cath_supdate(s,ch,sbk[ch],cur[ch]);
                    if(c->warm&1){ g_adapt_shift=c->host_adapt;
                        img3_residual_adapt(P[ch],mv[ch]); }
                    s->errmap[ch][i]=(uint8_t)(abs(resv[ch])>255?255:
                                               abs(resv[ch]));
                }
            } else {
                s->stat_esc++;
                for(int oi=0;oi<8;oi++){
                    int l=order[oi];
                    if(!(c->joint_mask&(1<<l)))continue;
                    if(s->jsz[l][jbk[l]]==0)continue;
                    uint16_t*ep=(c->flags&16)?&s->jesc_b[l][jbk[l]]
                                             :&s->jesc[l][jctx];
                    g_adapt_shift=s->ccj.casc_adapt;
                    casc_enc_bit(enc,ep,0,&s->ccj);
                }
                for(int ch=0;ch<4;ch++){
                    g_esc_sp_ch=ch;
                    if(use_sp[ch]){
                        uint16_t*ep=(c->flags&32)?
                            &s->sesc_b[ch][sbk[ch]]
                            :&s->sesc[ch][sctx[ch]];
                        g_adapt_shift=c->casc_adapt;
                        casc_enc_bit(enc,ep,1,&s->cc);
                        casc_enc_exp(enc,s->stree[ch][sctx[ch]],
                                     sidx[ch]+1,&s->cc);
                        s->stat_shit[ch]++;
                        int clsE=casc_cls(&s->cc,0,ch,cur,gb,1);
                        int clsC=casc_cls(&s->cc,1,ch,cur,gb,1);
                        casc_update_one(s->cs,0,clsE,cur[ch]);
                        casc_update_one(s->cs,1,clsC,cur[ch]);
                        if(c->warm&1){ g_adapt_shift=c->host_adapt;
                            img3_residual_adapt(P[ch],mv[ch]); }
                    } else {
                        if(sbk[ch]>=0&&s->ssz[ch][sbk[ch]]>0){
                            uint16_t*ep=(c->flags&32)?
                                &s->sesc_b[ch][sbk[ch]]
                                :&s->sesc[ch][sctx[ch]];
                            g_adapt_shift=c->casc_adapt;
                            casc_enc_bit(enc,ep,0,&s->cc);
                        }
                        g_tg_x=x; g_tg_y=y;
                        casc_enc_sample(s->cs,&s->cc,enc,P[ch],mv[ch],
                                        cur[ch],ch,cur,gb,
                                        c->host_adapt,0);
                    }
                    if(sbk[ch]>=0)cath_supdate(s,ch,sbk[ch],cur[ch]);
                    s->errmap[ch][i]=(uint8_t)(abs(resv[ch])>255?255:
                                               abs(resv[ch]));
                }
            }
            for(int l=0;l<8;l++)if(c->joint_mask&(1<<l))
                cath_jupdate(s,l,jbk[l],px[i]);
        } else {
            int hit_layer=-1;
            for(int oi=0;oi<8;oi++){
                int l=order[oi];
                if(!(c->joint_mask&(1<<l)))continue;
                if(s->jsz[l][jbk[l]]==0)continue;
                uint16_t*ep=(c->flags&16)?&s->jesc_b[l][jbk[l]]
                                         :&s->jesc[l][jctx];
                g_adapt_shift=s->ccj.casc_adapt;
                if(casc_dec_bit(dec,ep,&s->ccj)){ hit_layer=l; break; }
            }
            if(hit_layer>=0){
                int l=hit_layer;
                g_adapt_shift=s->ccj.casc_adapt;
                int idx1=casc_dec_exp_capped(dec,s->jtree[l][jctx],
                                             c->joint_setmax,&s->ccj);
                if(idx1<1||idx1>s->jsz[l][jbk[l]])return -1;
                px[i]=s->jset[l][(size_t)jbk[l]*c->joint_setmax+idx1-1];
                int16_t*pl4[4]={s->planes[0],s->planes[1],
                                 s->planes[2],s->planes[3]};
                px_to_planes_x(px[i],pl4,i,1);
                for(int q=0;q<4;q++)cur[q]=s->planes[q][i];
                prev_res=0;
                for(int ch=0;ch<4;ch++){
                    CATH_CTX(ch,prev_res);
                    resv[ch]=(cur[ch]-pred[ch])*signv[ch];
                    mv[ch]=resv[ch]>=0?resv[ch]*2:-resv[ch]*2-1;
                    prev_res=resv[ch];
                    int clsE=casc_cls(&s->cc,0,ch,cur,gb,1);
                    int clsC=casc_cls(&s->cc,1,ch,cur,gb,1);
                    casc_update_one(s->cs,0,clsE,cur[ch]);
                    casc_update_one(s->cs,1,clsC,cur[ch]);
                    if(sbk[ch]>=0)cath_supdate(s,ch,sbk[ch],cur[ch]);
                    if(c->warm&1){ g_adapt_shift=c->host_adapt;
                        img3_residual_adapt(P[ch],mv[ch]); }
                    s->errmap[ch][i]=(uint8_t)(abs(resv[ch])>255?255:
                                               abs(resv[ch]));
                }
            } else {
                prev_res=0;
                for(int ch=0;ch<4;ch++){
                    g_esc_sp_ch=ch;
                    CATH_CTX(ch,prev_res);
                    int val,res;
                    int sp_hit=0;
                    if(sbk[ch]>=0&&s->ssz[ch][sbk[ch]]>0){
                        uint16_t*ep=(c->flags&32)?
                            &s->sesc_b[ch][sbk[ch]]
                            :&s->sesc[ch][sctx[ch]];
                        g_adapt_shift=c->casc_adapt;
                        sp_hit=casc_dec_bit(dec,ep,&s->cc);
                    }
                    if(sp_hit){
                        g_adapt_shift=c->casc_adapt;
                        int idx1=casc_dec_exp_capped(dec,
                            s->stree[ch][sctx[ch]],c->spatial_setmax,
                            &s->cc);
                        if(idx1<1||idx1>s->ssz[ch][sbk[ch]])return -1;
                        val=s->sset[ch][(size_t)sbk[ch]*
                                        c->spatial_setmax+idx1-1];
                        res=(val-pred[ch])*signv[ch];
                        int clsE=casc_cls(&s->cc,0,ch,cur,gb,1);
                        int clsC=casc_cls(&s->cc,1,ch,cur,gb,1);
                        casc_update_one(s->cs,0,clsE,val);
                        casc_update_one(s->cs,1,clsC,val);
                        if(c->warm&1){ g_adapt_shift=c->host_adapt;
                            int mm=res>=0?res*2:-res*2-1;
                            img3_residual_adapt(P[ch],mm); }
                    } else {
                        g_tg_x=x; g_tg_y=y;
                        if(casc_dec_sample(s->cs,&s->cc,dec,P[ch],
                                pred[ch],signv[ch],ch,cur,gb,
                                c->host_adapt,0,&val,&res))return -1;
                    }
                    if(ch<2?(val<0||val>255):(val<-255||val>255))
                        return -1;
                    cur[ch]=val;
                    s->planes[ch][i]=(int16_t)val;
                    if(sbk[ch]>=0)cath_supdate(s,ch,sbk[ch],val);
                    s->errmap[ch][i]=(uint8_t)(abs(res)>255?255:abs(res));
                    prev_res=res;
                }
                if(cur[2]+cur[1]<0||cur[2]+cur[1]>255||
                   cur[3]+cur[1]<0||cur[3]+cur[1]>255)return -1;
                int16_t*pl4[4]={s->planes[0],s->planes[1],
                                 s->planes[2],s->planes[3]};
                px[i]=planes_to_px_x(pl4,i,1);
            }
            for(int l=0;l<8;l++)if(c->joint_mask&(1<<l))
                cath_jupdate(s,l,jbk[l],px[i]);
        }
        #undef CATH_CTX
    }
    return 0;
}
static uint8_t *cath_encode_cfg(uint32_t*px,int w,int h,const CathCfg*c,
                                size_t*out_len){
    if(!cath_cfg_valid(c)){ *out_len=0; return NULL; }
    CathState s; cath_init(&s,c,w,h,0);
    size_t n=(size_t)w*h;
    for(size_t i=0;i<n;i++){
        int16_t*pl4[4]={s.planes[0],s.planes[1],s.planes[2],s.planes[3]};
        px_to_planes_x(px[i],pl4,i,1);
    }
    cath_choose_modes(&s);
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    if(g_esc_on) esc_bit_reset();
    cath_modes_enc(&s,&ed);
    if(cath_pass(&s,px,&ed,NULL,1)){ cath_free(&s); free(ed.out);
        *out_len=0; return NULL; }
    for(int k=0;k<5;k++)enc_shift(&ed);
    g_adapt_shift=5;
    if(getenv("HP_CATH_DEBUG"))
        fprintf(stderr,"cath jhit %ld,%ld,%ld,%ld,%ld,%ld,%ld,%ld "
                "esc=%ld shit=%ld,%ld,%ld,%ld\n",s.stat_jhit[0],
                s.stat_jhit[1],s.stat_jhit[2],s.stat_jhit[3],
                s.stat_jhit[4],s.stat_jhit[5],s.stat_jhit[6],
                s.stat_jhit[7],s.stat_esc,s.stat_shit[0],s.stat_shit[1],
                s.stat_shit[2],s.stat_shit[3]);
    cath_free(&s);
    uint8_t*out=malloc(ed.out_len+12);
    out[0]=(uint8_t)c->joint_mask; out[1]=(uint8_t)c->joint_setmax;
    out[2]=(uint8_t)c->spatial_mask; out[3]=(uint8_t)c->spatial_setmax;
    out[4]=(uint8_t)c->casc_adapt; out[5]=(uint8_t)c->warm;
    out[6]=(uint8_t)c->host_adapt; out[7]=(uint8_t)c->prevmode;
    out[8]=(uint8_t)c->flags; out[9]=(uint8_t)c->key;
    out[10]=(uint8_t)c->joint_adapt; out[11]=(uint8_t)c->flags2;
    memcpy(out+12,ed.out,ed.out_len); free(ed.out);
    *out_len=ed.out_len+12;
    return out;
}
static int cath_decode(const uint8_t*data,size_t len,uint32_t*px,
                       int w,int h){
    if(len<12)return -1;
    CathCfg c={data[0],data[1],data[2],data[3],data[4],data[5],data[6],
               data[7],data[8],data[9],data[10],data[11]};
    if(!cath_cfg_valid(&c))return -1;
    CathState s; cath_init(&s,&c,w,h,1);
    Dec dd; dec_init(&dd,data+12,len-12);
    int rc=cath_modes_dec(&s,&dd);
    if(!rc)rc=cath_pass(&s,px,NULL,&dd,2);
    g_adapt_shift=5;
    cath_free(&s);
    return rc;
}
