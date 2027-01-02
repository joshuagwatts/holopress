/* ---------- exact-G cascade value sets in D+ / Mode-J hosts ----------
   (work-cascade, hdr[3]=12)
   VS2 (work-vs2) proved exact-first-channel keyed membership/escape
   value sets in the Mode G literal path (cathedral, alpha-photo), but
   G is the wrong host for real alpha frames (alpha-1 VS2 isolation
   283,169 vs base 240,313; D+/img3-VS win there). This mode hosts the
   same cascade model where alpha already wins:
     host 0 = Mode D+ channel-major A,G,R-G,B-G (xf=1 subtract-green,
              per-16x16-tile predictors, D+ alpha/footage cfg contexts)
     host 1 = Mode-J core pixel-major A,G,R-G,B-G (xf=1, per-tile
              predictors, grad729 q6 x max_error x prev-channel
              properties; no RCT/leaf/cluster/weighted -- those are
              measured separately in work-cjxl2 and would confound the
              cascade delta; key=0 is the exact host control)
   Per sample the encoder picks the cheaper (Q8 estimated bits from the
   live adaptive probs) of {exact-layer hit} vs {coarse-layer hit} vs
   {escape bits + host residual}; a hit is never forced. Sets are
   decoder-derived MTF lists (zero transmitted set), updated after
   every sample in both layers identically in encoder/decoder.
   Key modes (cur = A,G,R-G,B-G of this pixel; gb = alpha gradient
   bucket for the alpha channel, which has no earlier channel):
     0 off (host control)          7 key2 with alpha channel off
     1 coarse-prev single layer    8 ch3 layer1 = exact R-G (not coarse G)
     2 exact-first cascade: A|gb, G|exact-A, R-G|exact-G, B-G|exact-G,
       each -> coarse (>>4) of the same key channel
     3 exact-prev cascade (B-G|exact R-G -> coarse R-G)
     4 exact-G cascade, R-G/B-G only   5 exact-G single, R-G/B-G only
     6 coarse-G single, R-G/B-G only
    10 key2 with coarse = >>3      11 key2 with coarse = >>5
   asplit: 0 none, 1 alpha_bucket(4), 2 alpha==0 vs >0,
           3 alpha 0 / mid / 255 (splits classes for ch>0; alpha is
           already coded in both hosts, hidden-RGB classes separate)
   warm flags: bit0 adapt host residual probs on a hit as if coded
   (img3 did); bit1 low esc/tree prob floor 1..4095 (see below).
   Payload: 8B header [host,key,setmax,casc_adapt,subcfg,asplit,warm,
   host_adapt] + one adaptive-binary stream. subcfg: host0 D+ cfg id
   (0 alpha, 1 footage); host1 prevmode (0 value, 1 residual, 2 both,
   3 none; +10 = same with max_error property off). All decode
   arithmetic integer; header carries every decode parameter.
   Env-gated candidate (HP_CASC=1 or HP_CAND contains casc;
   HP_CASC_CFG=host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt
   trials one cfg instead of the default D+J pair; gate + tournament
   in main, never-worse by mode selection). --only-casc isolation.
   cascgctx round (work-cascgctx, hdr[3]=15): gctx properties
   (work-gctx: max_error = bucket of max |residual| over W/N/NW/NE
   same channel; prev-residual = bucket of |residual| of previous
   channel same pixel -- channel-major D host has it fully coded,
   errmap[ch-1][i]) added to the D-host (host 0) literal/residual
   coding. cfg field 9 = gctx enum (0 = merge3 cascade exactly,
   8B payload hdr12; >0 = 9B payload hdr15, byte8 = enum):
     eb_src: residual ctx err-bucket source (0 orig W/cross-err,
             1 prev-residual, 2 max_error) -- replacement, nctx same
     n_src:  residual ctx N-err factor source (0 N, 1 max_error,
             2 prev-residual) -- replacement, nctx same
     extra:  extra residual-ctx factor (0 none, 1 maxerr4,
             2 prevres4, 3 maxerr4 x prevres4, 4 coarse2 x coarse2)
     esc:    esc/tree prob split, sets shared (0 none, 1 maxerr4,
             2 prevres4, 3 coarse2 x coarse2, 4 maxerr4 x prevres4)
   enum: 0 off        1 n=maxerr      2 eb=prevres    3 eb=prevres,n=maxerr
         4 extra=max4 5 extra=prev4   6 extra=16      7 extra=coarse4
         8 esc=max4   9 esc=prev4    10 esc=coarse4  11 =3+esc-coarse4
        12 eb=maxerr 13 n=prevres    14 eb=maxerr,n=prevres
        15 =3+extra-coarse4           16 esc=16
        17 =3+esc-max4                18 =3+esc-prev4
        19 n=maxerr+esc-coarse4       20 eb=prevres+esc-coarse4
        21 n=max+esc-max4 22 n=max+esc-prev4 23 n=max+esc16
        24 eb=max+esc-coarse4 25 eb=max,n=max 26 =25+esc-coarse4
        27 n=max+extra-prevres2 28 extra-prevres2
        29 n=max+esc-maxerr2 30 n=max+esc-prevres2 31 =3+esc16
        32 n=max+extra-prevres4 33 eb=max,n=max,esc-max4
        34 n=max+extra-coarse4+esc-coarse4
   extra 5 = prevres2 factor; esc 5/6 = maxerr2/prevres2 split.
        35 eb=max,n=max,esc-prev4 36 =25+esc-maxerr2 37 =25+esc-prevres2
        38 =25+extra-prevres2 39 =25+extra-prevres4
        40 eb=max8,n=max8 41 eb=max,n=max8 42 eb=max8,n=max
        43 =40+esc-coarse4 44 eb=signed-prevres7,n=max
        45 =44+esc-coarse4 46 eb=max,n=prevres8 47 eb=prevres8,n=max
        48 eb=max8,n=max,esc-coarse4 49 eb=max,n=max8,esc-coarse4
   eb_src 3/5 = maxerr8/prevres8 (EB 8), 4 = signed prevres (EB 7,
   serrmap[ch-1]); n_src 3/4 = maxerr8/prevres8 (factor 8).
        50 eb=max,n=fold 51 eb=fold,n=max 52 =50+esc-coarse4
        53 =50+esc-maxerr2 54 eb=max8,n=fold 55 =50+esc-prevres2
        56 eb=max,n=fold,extra-prevres2 57 eb=prevres,n=fold
        58 eb=max,n=prevres-fold... (n_src5=fold factor1; eb_src6=fold
        EB1. g25's two max4 slots are one partition duplicated;
        folding one cuts nctx 4x; fold sizes measured identical.)
        59 =50+esc(maxb>=1) 60 =50+esc(maxb>=3)
        61 eb=maxerr8nbr,n=fold 62 =61+esc-maxerr2
   esc 7/8 = maxb>=1 / maxb>=3 split; eb_src7 = bucket of max |res|
   over 8 neighbors (W + prev row x-2..x+2 + NW/NE incl).
   Buckets err_bucket (0 / <=2 / <=8 / >8, work-gctx); coarse2 =
   bucket>=2. ch0 has no previous channel: prevres bucket 0 there
   (eb replacement keeps orig source on ch0). J host: gctx must be 0
   (it already carries max_error x prev-channel in its ctx).
   Tournament: HP_CASCGCTX=1 adds D-host gctx trials after cascade
   (HP_CASCGCTX_CFGS="g,g" enum list, HP_CASCGCTX_CFG=full 9-field
   single cfg; scout gate in main), never-worse by mode selection. */
typedef struct { int host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt,gctx,xfsplit; } CascCfg;
/* alpha2 (hdr[3]=20): cascgctx D host + host-coder retune.
   Payload 12B: [8B CascCfg][gctx][floor][qmode][adapt num<<4|shift].
   score/bonus2 are encoder-only trial params, not carried. */
typedef struct { int floor,qmode,score,bonus2,adapt_num,adapt_shift; } A2Cfg;
static _Thread_local A2Cfg g_a2={16,6,2,32,1,4};
static _Thread_local int g_a2_on=0;
static int a2_cfg_valid(const A2Cfg*a){
    return a->floor>=1&&a->floor<=16&&a->qmode>=0&&a->qmode<=7&&
           a->adapt_num>=1&&a->adapt_num<=15&&
           a->adapt_shift>=1&&a->adapt_shift<=8&&
           a->adapt_num<=(1<<a->adapt_shift);
}
static void a2_setup(void){
    if(!g_a2_on) return;
    g_prob_floor=g_a2.floor; g_adapt_num=g_a2.adapt_num;
}
static void a2_restore(void){
    g_prob_floor=16; g_adapt_num=1; g_a2_on=0;
}
static int alpha2_enabled(void){
    const char*e=getenv("HP_ALPHA2");
    if(e) return atoi(e)!=0;
    return getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5"));
}
/* gctx enum -> (eb_src, n_src, extra, esc); see header comment */
static void casc_gctx_params(int g,int*eb,int*n,int*extra,int*esc){
    static const int8_t T[63][4]={
        {0,0,0,0},{0,1,0,0},{1,0,0,0},{1,1,0,0},{0,0,1,0},
        {0,0,2,0},{0,0,3,0},{0,0,4,0},{0,0,0,1},{0,0,0,2},
        {0,0,0,3},{1,1,0,3},{2,0,0,0},{0,2,0,0},{2,2,0,0},
        {1,1,4,0},{0,0,0,4},{1,1,0,1},{1,1,0,2},{0,1,0,3},
        {1,0,0,3},{0,1,0,1},{0,1,0,2},{0,1,0,4},{2,0,0,3},
        {2,1,0,0},{2,1,0,3},{0,1,5,0},{0,0,5,0},{0,1,0,5},
        {0,1,0,6},{1,1,0,4},{0,1,2,0},{2,1,0,1},{0,1,4,3},
        {2,1,0,2},{2,1,0,5},{2,1,0,6},{2,1,5,0},{2,1,2,0},
        {3,3,0,0},{2,3,0,0},{3,1,0,0},{3,3,0,3},{4,1,0,0},
        {4,1,0,3},{2,4,0,0},{5,1,0,0},{3,1,0,3},{2,3,0,3},
        {2,5,0,0},{6,1,0,0},{2,5,0,3},{2,5,0,5},{3,5,0,0},
        {2,5,0,6},{2,5,5,0},{1,5,0,0},{2,5,0,1},
        {2,5,0,7},{2,5,0,8},{7,5,0,0},{7,5,0,5}};
    if(g<0||g>62) g=0;
    *eb=T[g][0]; *n=T[g][1]; *extra=T[g][2]; *esc=T[g][3];
}
static int casc_gctx_escP(int g){
    int eb,n,extra,esc; casc_gctx_params(g,&eb,&n,&extra,&esc);
    return esc==0?1:esc==4?16:(esc>=5&&esc<=8)?2:4;
}
static int casc_gctx_extraP(int g){
    int eb,n,extra,esc; casc_gctx_params(g,&eb,&n,&extra,&esc);
    return extra==0?1:extra==3?16:extra==5?2:4;
}
/* residual ctx count scale vs DState nctx (finer eb/n factors).
   EBorig = (ctx2&6)?7:4; n factor present iff ctxmask&4. Ratios are
   exact: EB in {4,7,8} over EBorig in {4,7} -- eb_src 3/5 (EB8) and
   4 (EB7) are only used with alpha cfg (EBorig 4); guard anyway by
   rounding scale up (ctx space sparse, never out of bounds). */
static int casc_gctx_ctxscale(const CascCfg*c,int ctxmask,int ctx2){
    int eb,n,extra,esc; casc_gctx_params(c->gctx,&eb,&n,&extra,&esc);
    int EB=(eb==3||eb==5)?8:eb==4?7:eb==6?1:(ctx2&6)?7:4;
    int EBo=(ctx2&6)?7:4;
    int nfac=(ctxmask&4)?(n>=3&&n<=4?8:n==5?1:4):1;
    int nfac_o=(ctxmask&4)?4:1;
    /* scale = extraP * EB/EBo * nfac/nfac_o, rounded up */
    long num=(long)casc_gctx_extraP(c->gctx)*EB*nfac;
    long den=(long)EBo*nfac_o;
    return (int)((num+den-1)/den);
}
#define CASC_NCLS (4*4*512)
#define CASC_NCLS_XF (4*20*512) /* work-jcasc: xf(5) x asplit(4) */
typedef struct {
    int16_t *set[2];            /* [2][CASC_NCLS][setmax] */
    uint8_t *sz[2];
    uint16_t *esc[2];           /* [2][CASC_NCLS*escP] */
    uint16_t *tree[2];          /* [2][ncls*escP][24] exp probs */
    int setmax,ncls,escP;
    long samp[4], hitE[4], hitC[4], escp[4];
    uint8_t *tg_flags; int tg_tile,tg_tw,tg_th,tg_update,tg_any_on[4];
} CascState;
static void tg_set_flags(CascState*s,uint8_t*flags,int tile,int tw,int th,
                         int update){
    s->tg_flags=flags; s->tg_tile=tile; s->tg_tw=tw; s->tg_th=th;
    s->tg_update=update;
    for(int ch=0;ch<4;ch++){ s->tg_any_on[ch]=0;
        for(int j=0;j<tw*th;j++)
            if(flags[(size_t)ch*tw*th+j]){ s->tg_any_on[ch]=1; break; } }
}
HP_INLINE int tg_on(CascState*s,int ch,int x,int y){
    if(!s->tg_flags) return 1;
    return s->tg_flags[((size_t)ch*s->tg_th+y/s->tg_tile)*s->tg_tw
                        +x/s->tg_tile];
}
static CascState *casc_new_n(int setmax,int ncls,int escP){
    CascState *s=calloc(1,sizeof(CascState));
    s->setmax=setmax; s->ncls=ncls; s->escP=escP;
    for(int l=0;l<2;l++){
        s->set[l]=calloc((size_t)ncls*setmax,2);
        s->sz[l]=calloc(ncls,1);
        s->esc[l]=malloc((size_t)ncls*escP*2);
        s->tree[l]=malloc((size_t)ncls*escP*24*2);
        for(int i=0;i<ncls*escP;i++) s->esc[l][i]=2048;
        for(size_t i=0;i<(size_t)ncls*escP*24;i++) s->tree[l][i]=2048;
    }
    esc_register_base(s->esc[0],(size_t)ncls*escP,2,escP,1);
    esc_register_base(s->esc[1],(size_t)ncls*escP,3,escP,1);
    esc_register_base(s->tree[0],(size_t)ncls*escP*24,4,escP,1);
    esc_register_base(s->tree[1],(size_t)ncls*escP*24,5,escP,1);
    return s;
}
static CascState *casc_new(int setmax,int escP){
    return casc_new_n(setmax,CASC_NCLS,escP);
}
static void casc_free(CascState*s){
    if(!s) return;
    for(int l=0;l<2;l++){ free(s->set[l]); free(s->sz[l]);
                          free(s->esc[l]); free(s->tree[l]); }
    free(s->tg_flags);
    free(s);
}
static int casc_cfg_valid(const CascCfg*c){
    if(c->host<0||c->host>1) return 0;
    if(c->key<0||c->key>11||c->key==9) return 0;
    if(c->setmax!=8&&c->setmax!=16&&c->setmax!=32&&c->setmax!=64&&
       c->setmax!=128) return 0;
    if(c->casc_adapt<1||c->casc_adapt>8) return 0;
    if(c->host==0){ if(c->subcfg<0||c->subcfg>1) return 0; }
    else if(!(c->subcfg>=0&&c->subcfg<=3)&&
            !(c->subcfg>=10&&c->subcfg<=12)) return 0;
    if(c->asplit<0||c->asplit>3||c->warm<0||c->warm>3) return 0;
    if(c->xfsplit<0||c->xfsplit>1) return 0;
    if(c->host_adapt<0||c->host_adapt>8) return 0;
    if(c->gctx<0||c->gctx>62) return 0;
    if(c->host==1&&c->gctx) return 0; /* J host already has both props */
    if(c->gctx&&c->xfsplit) return 0; /* no payload carries both */
    return 1;
}
static CascCfg casc_cfg_env(void){
    CascCfg c={0,2,64,3,0,0,1,0,0,0};
    const char *e=getenv("HP_CASC_CFG");
    if(e){
        int v[9],k=0; const char *p=e;
        while(k<9&&*p){ v[k++]=strtol(p,(char**)&p,10);
                        if(*p==',') p++; }
        if(k>=1)c.host=v[0]; if(k>=2)c.key=v[1]; if(k>=3)c.setmax=v[2];
        if(k>=4)c.casc_adapt=v[3]; if(k>=5)c.subcfg=v[4];
        if(k>=6)c.asplit=v[5]; if(k>=7)c.warm=v[6];
        if(k>=8)c.host_adapt=v[7];
        if(k>=9)c.gctx=v[8];
    }
    return c;
}
static int cascgctx_enabled(void){
    const char *e=getenv("HP_CASCGCTX");
    if(e) return atoi(e)!=0;
    if(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))) return 1;
    const char *c=getenv("HP_CAND");
    if(!c) return 0;
    size_t nl=8; const char *p=c;
    while(*p){ const char *e2=strchr(p,',');
        size_t l=e2?(size_t)(e2-p):strlen(p);
        if(l==nl&&!strncmp(p,"cascgctx",nl)) return 1;
        if(!e2) break; p=e2+1; }
    return 0;
}
static int casc_enabled(void){
    if(getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3"))) return 1;
    if(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))) return 1;
    const char *e=getenv("HP_CASC");
    if(e) return atoi(e)!=0;
    const char *c=getenv("HP_CAND");
    return c&&strstr(c,"casc")!=NULL;
}
HP_INLINE int casc_gb(int16_t*pl,int w,int x,int y,size_t i){
    int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
        d=(y&&x+1<w)?pl[i-w+1]:b;
    int g1=abs(d-b),g2=abs(b-cc),g3=abs(cc-a);
    int gm=g1>g2?(g1>g3?g1:g3):(g2>g3?g2:g3);
    return gm<=2?0:gm<=8?1:gm<=32?2:3;
}
/* key value for layer, or -1 if this channel/layer has no set */
HP_INLINE int casc_keyval(const CascCfg*c,int layer,int ch,int cur[4],int gb){
    int key=c->key;
    if(key==0) return -1;
    if(key==1){ /* coarse-prev single */
        if(layer) return -1;
        if(ch==0) return gb;
        if(ch==1) return cur[0]>>4;
        if(ch==2) return cur[1]>>4;
        { int k=(cur[2]+256)>>4; return k<0?0:k>31?31:k; }
    }
    if(key==4||key==5||key==6){ /* R-G/B-G only, keyed by G */
        if(ch<2) return -1;
        if(key==6) return layer?-1:(cur[1]>>4);
        if(key==5) return layer?-1:cur[1];
        return layer?(cur[1]>>4):cur[1];
    }
    /* cascade family 2,3,7,8,10,11 */
    if(ch==0){
        if(key==7||layer) return -1;
        return gb;
    }
    int coarse_shift=(key==10)?3:(key==11)?5:4;
    if(ch==1) return layer?(cur[0]>>coarse_shift):cur[0];
    if(ch==2) return layer?(cur[1]>>coarse_shift):cur[1];
    /* ch==3 B-G */
    if(key==3){
        if(!layer){ int k=cur[2]+256; return k<0?0:k>511?511:k; }
        { int k=(cur[2]+256)>>4; return k<0?0:k>31?31:k; }
    }
    if(key==8&&layer){ int k=cur[2]+256; return k<0?0:k>511?511:k; }
    return layer?(cur[1]>>coarse_shift):cur[1];
}
HP_INLINE int casc_cls(const CascCfg*c,int layer,int ch,int cur[4],int gb,
                    int xf){
    int kv=casc_keyval(c,layer,ch,cur,gb);
    if(kv<0) return -1;
    int asp=0;
    if(ch>0){
        if(c->asplit==1) asp=alpha_bucket(cur[0]);
        else if(c->asplit==2) asp=cur[0]!=0;
        else if(c->asplit==3) asp=cur[0]==0?0:cur[0]==255?2:1;
    }
    if(c->xfsplit){
        if(xf<0)xf=0; if(xf>4)xf=4;
        return ((ch*20)+(xf*4+asp))*512+kv;
    }
    return ((ch*4)+asp)*512+kv;
}
HP_INLINE int casc_find(CascState*s,int layer,int cls,int val){
    int16_t *set=s->set[layer]+(size_t)cls*s->setmax;
    for(int k=0;k<s->sz[layer][cls];k++) if(set[k]==val) return k;
    return -1;
}
HP_INLINE void casc_update_one(CascState*s,int layer,int cls,int val){
    if(cls<0) return;
    int16_t *set=s->set[layer]+(size_t)cls*s->setmax;
    int idx=casc_find(s,layer,cls,val);
    if(idx>=0){
        for(int k=idx;k>0;k--) set[k]=set[k-1];
        set[0]=(int16_t)val;
    } else {
        int sz=s->sz[layer][cls];
        int mv=sz<s->setmax?sz:s->setmax-1;
        for(int k=mv;k>0;k--) set[k]=set[k-1];
        set[0]=(int16_t)val;
        if(sz<s->setmax) s->sz[layer][cls]=(uint8_t)(sz+1);
    }
}

/* esc/tree bit coding; flags bit1 (warm&2) = low prob floor 1..4095
   instead of enc_bit's 16..4080. The 16 floor taxes every always-
   escape class >=0.0056 bit/sample/layer (~1.5kB per 2MP channel),
   which is the measured alpha-1 loss mechanism; floor 1 taxes
   0.00035 bit/sample and the cheaper-of decision simply stops
   choosing hits in classes whose esc prob collapsed. Bound math:
   (range>>12)*4095 < 2^32, range>=2^24 invariant => bound in
   [4096, range-4096]-ish, no overflow, no empty interval. */
HP_INLINE void casc_enc_bit(Enc*e,uint16_t*prob,int bit,const CascCfg*c){
    if(g_esc_on&&(c->warm&2)){
        esc_bit_enc(e,prob,bit,c->casc_adapt,1,1); return; }
    if(!(c->warm&2)){ enc_bit(e,prob,bit); return; }
    uint32_t bound=(e->range>>12)*(*prob);
    if(bit){ e->low+=e->range-bound; e->range=bound; }
    else e->range-=bound;
    *prob+=(int)(((bit<<12)-*prob)>>c->casc_adapt);
    if(*prob<1)*prob=1; if(*prob>4095)*prob=4095;
    while(e->range<0x1000000u){ e->range<<=8; enc_shift(e); }
}
HP_INLINE int casc_dec_bit(Dec*d,uint16_t*prob,const CascCfg*c){
    if(g_esc_on&&(c->warm&2))
        return esc_bit_dec(d,prob,c->casc_adapt,1,1);
    if(!(c->warm&2)) return dec_bit(d,prob);
    uint32_t bound=(d->range>>12)*(*prob);
    int bit;
    if(d->code>=d->range-bound){ bit=1; d->code-=d->range-bound; d->range=bound; }
    else { bit=0; d->range-=bound; }
    *prob+=(int)(((bit<<12)-*prob)>>c->casc_adapt);
    if(*prob<1)*prob=1; if(*prob>4095)*prob=4095;
    while(d->range<0x1000000u){ d->range<<=8; d->code=(d->code<<8)|dec_byte(d); }
    return bit;
}
static void casc_enc_exp(Enc*e,uint16_t*P,int m,const CascCfg*c){
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) casc_enc_bit(e,&P[i<10?i:10],1,c);
    casc_enc_bit(e,&P[exp<10?exp:10],0,c);
    for(int i=exp-1;i>=0;i--) casc_enc_bit(e,&P[12+(i<11?i:11)],(m>>i)&1,c);
}
/* encode one sample; P/m = host residual probs + zigzag residual.
   cur[0..3] full pixel values (encoder). Returns path 0/1/2. */
/* ---- tilegate oracle diagnostics (HP_TG_ORACLE) ---- */
static int g_tg_oracle=0, g_tg_x=0, g_tg_y=0, g_tg_w=0, g_tg_h=0;
static const int tg_sizes[3]={32,64,128};
static long long *tg_delta[3]={0,0,0}; static long *tg_hits[3]={0,0,0};
static void tg_oracle_init(int w,int h){
    g_tg_oracle=getenv("HP_TG_ORACLE")!=NULL; g_tg_w=w; g_tg_h=h;
    if(!g_tg_oracle) return;
    for(int s=0;s<3;s++){
        int tw=(w+tg_sizes[s]-1)/tg_sizes[s], th=(h+tg_sizes[s]-1)/tg_sizes[s];
        free(tg_delta[s]); free(tg_hits[s]);
        tg_delta[s]=calloc((size_t)4*tw*th,8);
        tg_hits[s]=calloc((size_t)4*tw*th,sizeof(long));
    }
}
static void tg_oracle_sample(int ch,int delta_q8,int hit){
    for(int s=0;s<3;s++){
        int t=tg_sizes[s], tw=(g_tg_w+t-1)/t;
        size_t idx=((size_t)ch*((g_tg_h+t-1)/t)+g_tg_y/t)*tw+g_tg_x/t;
        tg_delta[s][idx]+=delta_q8; tg_hits[s][idx]+=hit;
    }
}
static void tg_oracle_dump(uint32_t*px,int w,int h,const CascCfg*c){
    if(!g_tg_oracle) return;
    for(int s=0;s<3;s++){
        int t=tg_sizes[s], tw=(w+t-1)/t, th=(h+t-1)/t;
        long long tot=0, neg=0; int nneg=0, ntiles=0;
        long long chtot[4]={0,0,0,0}, chneg[4]={0,0,0,0};
        for(int ch=0;ch<4;ch++)for(int i=0;i<tw*th;i++){
            long long d=tg_delta[s][(size_t)ch*tw*th+i];
            tot+=d; chtot[ch]+=d; ntiles++;
            if(d<0){ neg+=d; chneg[ch]+=d; nneg++; }
        }
        fprintf(stderr,"oracle tile%d host%d key%d delta_bytes=%.1f "
            "neg_tiles=%d/%d oracle_off_gain_bytes=%.1f "
            "ch_delta=%.0f,%.0f,%.0f,%.0f ch_neg=%.0f,%.0f,%.0f,%.0f\n",
            t,c->host,c->key,tot/2048.0,nneg,ntiles,-neg/2048.0,
            chtot[0]/2048.0,chtot[1]/2048.0,chtot[2]/2048.0,chtot[3]/2048.0,
            -chneg[0]/2048.0,-chneg[1]/2048.0,-chneg[2]/2048.0,-chneg[3]/2048.0);
    }
    /* scout proxy per tile64/ch: local (left/top) exact pair repeat,
       pair=(exact key,val); res approx |val-left| log bits */
    {
        int t=64, tw=(w+t-1)/t, th=(h+t-1)/t;
        long *rep=calloc((size_t)4*tw*th,sizeof(long));
        long *cnt=calloc((size_t)4*tw*th,sizeof(long));
        double *resb=calloc((size_t)4*tw*th,8);
        double *repb=calloc((size_t)4*tw*th,8);
        int *prevpair=malloc((size_t)w*4*4), *prevval=malloc((size_t)w*4*4);
        int16_t *aplane=malloc((size_t)w*h*2);
        for(size_t i=0;i<(size_t)w*h;i++) aplane[i]=(px[i]>>24)&255;
        for(int y=0;y<h;y++){
            int leftpair[4]={-2,-2,-2,-2}, leftval[4]={0,0,0,0};
            for(int x=0;x<w;x++){
                size_t i=(size_t)y*w+x; uint32_t p=px[i];
                int cur[4]={(int)(p>>24)&255,(int)(p>>8)&255,0,0};
                cur[2]=((int)p&255)-cur[1];
                cur[3]=((int)(p>>16)&255)-cur[1];
                int gb=casc_gb(aplane,w,x,y,i);
                size_t ti=(size_t)(y/t)*tw+x/t;
                for(int ch=0;ch<4;ch++){
                    int kv=casc_keyval(c,0,ch,cur,gb);
                    int pair=kv<0?-1:kv*1024+(cur[ch]+256);
                    size_t idx=(size_t)ch*tw*th+ti;
                    cnt[idx]++;
                    int r=abs(cur[ch]-leftval[ch]);
                    double rb=r==0?0.2:0.5+log2(1.0+r);
                    resb[idx]+=rb;
                    if(pair>=0&&(pair==leftpair[ch]||
                        (y&&pair==prevpair[(size_t)x*4+ch]))){
                        rep[idx]++; repb[idx]+=rb;
                    }
                    prevpair[(size_t)x*4+ch]=pair;
                    prevval[(size_t)x*4+ch]=cur[ch];
                    leftpair[ch]=pair; leftval[ch]=cur[ch];
                }
            }
        }
        for(int ch=0;ch<4;ch++)for(int ty=0;ty<th;ty++)for(int tx=0;tx<tw;tx++){
            size_t idx=(size_t)ch*tw*th+ty*tw+tx;
            fprintf(stderr,"tile64 ch%d tx%d ty%d n=%ld delta_b=%.1f "
                "hits=%ld rep=%.3f resb=%.2f repb=%.2f\n",ch,tx,ty,cnt[idx],
                tg_delta[1][idx]/2048.0,tg_hits[1][idx],
                cnt[idx]?(double)rep[idx]/cnt[idx]:0,
                cnt[idx]?resb[idx]/cnt[idx]:0,
                cnt[idx]?repb[idx]/cnt[idx]:0);
        }
        free(rep);free(cnt);free(resb);free(repb);free(prevpair);
        free(prevval);free(aplane);
    }
}
static void tg_shadow_bit(uint16_t*prob,int bit,const CascCfg*c){
    *prob+=(int)(((bit<<12)-*prob)>>c->casc_adapt);
    int lo=(c->warm&2)?1:16, hi=(c->warm&2)?4095:4080;
    if(*prob<lo)*prob=(uint16_t)lo; if(*prob>hi)*prob=(uint16_t)hi;
}
static void tg_shadow_exp(uint16_t*P,int idx,const CascCfg*c){
    int m=idx+1,exp=0; while((1<<(exp+1))<=m)exp++;
    for(int i=0;i<exp;i++)tg_shadow_bit(&P[i<10?i:10],1,c);
    tg_shadow_bit(&P[exp<10?exp:10],0,c);
    for(int i=exp-1;i>=0;i--)tg_shadow_bit(&P[12+(i<11?i:11)],(m>>i)&1,c);
}
static void tg_off_update(CascState*s,const CascCfg*c,int ch,int cur[4],
                          int gb,int val,int esc_prop){
    int mode=s->tg_update; if(!mode||!s->tg_any_on[ch]) return;
    int clsE=casc_cls(c,0,ch,cur,gb,1), clsC=casc_cls(c,1,ch,cur,gb,1);
    int eE=clsE>=0?clsE*s->escP+esc_prop:-1;
    int eC=clsC>=0?clsC*s->escP+esc_prop:-1;
    if(mode>=4){
        int idxE=clsE>=0?casc_find(s,0,clsE,val):-1;
        int idxC=clsC>=0?casc_find(s,1,clsC,val):-1;
        CascCfg sc=*c; if(mode==7) sc.casc_adapt+=2;
        if(clsE>=0&&s->sz[0][clsE]>0){
            if(mode!=6) tg_shadow_bit(&s->esc[0][eE],idxE>=0,&sc);
            if(mode!=5&&idxE>=0)
                tg_shadow_exp(s->tree[0]+(size_t)eE*24,idxE,&sc);
        }
        if(idxE<0&&clsC>=0&&s->sz[1][clsC]>0){
            if(mode!=6) tg_shadow_bit(&s->esc[1][eC],idxC>=0,&sc);
            if(mode!=5&&idxC>=0)
                tg_shadow_exp(s->tree[1]+(size_t)eC*24,idxC,&sc);
        }
    }
    if(mode!=3) casc_update_one(s,0,clsE,val);
    if(mode!=2) casc_update_one(s,1,clsC,val);
}
/* cheaper-of decision shared by encode + stats simulation */
static int casc_decide(CascState*s,const CascCfg*c,uint16_t*P,
                       uint16_t*flag_prob,int mult,int r,int m,int val,
                       int ch,int cur[4],int gb,int xf,int esc_prop,
                       int*clsE_out,int*clsC_out,int*eE_out,int*eC_out,
                       int*bestidx_out,int*delta_out,
                       int*nonemptyE_out,int*nonemptyC_out){
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);
    int eE=clsE>=0?clsE*s->escP+esc_prop:-1;
    int eC=clsC>=0?clsC*s->escP+esc_prop:-1;
    int idxE=clsE>=0?casc_find(s,0,clsE,val):-1;
    int idxC=clsC>=0?casc_find(s,1,clsC,val):-1;
    int nonemptyE=clsE>=0&&s->sz[0][clsE]>0;
    int nonemptyC=clsC>=0&&s->sz[1][clsC]>0;
    int res_cost=img3_residual_cost_q8(P,m);
    int div=(mult>1&&!(r%mult));
    if(mult>1) res_cost+=img3_bit_cost_q8(*flag_prob,div);
    int best=0,bestidx=-1;
    int pre=0;
    if(nonemptyE) pre+=img3_bit_cost_q8(s->esc[0][eE],0);
    int bestcost=pre;
    if(nonemptyC) bestcost+=img3_bit_cost_q8(s->esc[1][eC],0);
    bestcost+=res_cost;
    if(nonemptyE&&idxE>=0){
        int cc=img3_bit_cost_q8(s->esc[0][eE],1)
              +img3_exp_cost_q8(s->tree[0]+(size_t)eE*24,idxE+1);
        if(cc<bestcost){ bestcost=cc; best=1; bestidx=idxE; }
    }
    if(nonemptyC&&idxC>=0){
        int cc=pre+img3_bit_cost_q8(s->esc[1][eC],1)
              +img3_exp_cost_q8(s->tree[1]+(size_t)eC*24,idxC+1);
        if(cc<bestcost){ bestcost=cc; best=2; bestidx=idxC; }
    }
    *clsE_out=clsE; *clsC_out=clsC; *eE_out=eE; *eC_out=eC;
    *bestidx_out=bestidx; *delta_out=res_cost-bestcost;
    *nonemptyE_out=nonemptyE; *nonemptyC_out=nonemptyC;
    return best;
}
static int casc_enc_sample2(CascState*s,const CascCfg*c,Enc*ed,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int r,int m,int val,int ch,int cur[4],
                            int gb,int xf,int host_adapt,int esc_prop){
    if(!tg_on(s,ch,g_tg_x,g_tg_y)){
        /* off tile: host residual only. mult>1 (jcasc leaf flag)
           never co-occurs with tg_flags; coded anyway so the
           union core stays stream-consistent if combined. */
        g_adapt_shift=host_adapt;
        enc_residualD2(ed,P,m);
        if(mult>1) enc_bit(ed,flag_prob,!(r%mult));
        s->samp[ch]++; s->escp[ch]++;
        tg_off_update(s,c,ch,cur,gb,val,esc_prop);
        return 0;
    }
    int clsE,clsC,eE,eC,bestidx,delta,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,
                         esc_prop,&clsE,&clsC,&eE,&eC,&bestidx,&delta,
                         &nonemptyE,&nonemptyC);
    int div=(mult>1&&!(r%mult));
    g_adapt_shift=c->casc_adapt;
    if(nonemptyE) casc_enc_bit(ed,&s->esc[0][eE],best==1,c);
    if(best==1) casc_enc_exp(ed,s->tree[0]+(size_t)eE*24,bestidx+1,c);
    else {
        if(nonemptyC) casc_enc_bit(ed,&s->esc[1][eC],best==2,c);
        if(best==2) casc_enc_exp(ed,s->tree[1]+(size_t)eC*24,bestidx+1,c);
    }
    g_adapt_shift=host_adapt;
    if(best==0){ enc_residualD2(ed,P,m);
                 if(mult>1) enc_bit(ed,flag_prob,div); }
    else if(c->warm&1){ img3_residual_adapt(P,m);
        if(mult>1) img3_prob_adapt(flag_prob,div); }
    s->samp[ch]++;
    if(best==1)s->hitE[ch]++; else if(best==2)s->hitC[ch]++;
    else s->escp[ch]++;
    if(g_tg_oracle) tg_oracle_sample(ch,delta,best!=0);
    casc_update_one(s,0,clsE,val);
    casc_update_one(s,1,clsC,val);
    return best;
}
static int casc_enc_sample(CascState*s,const CascCfg*c,Enc*ed,uint16_t*P,
                           int m,int val,int ch,int cur[4],int gb,
                           int host_adapt,int esc_prop){
    return casc_enc_sample2(s,c,ed,P,NULL,1,0,m,val,ch,cur,gb,1,
                            g_a2_on?g_a2.adapt_shift:host_adapt,esc_prop);
}
HP_INLINE int casc_dec_exp_capped(Dec*d,uint16_t*P,int maxv,const CascCfg*c){
    int exp=0;
    while(casc_dec_bit(d,&P[exp<10?exp:10],c)){
        exp++;
        if(exp>7) return -1;
    }
    int m=1<<exp;
    for(int i=exp-1;i>=0;i--)
        if(casc_dec_bit(d,&P[12+(i<11?i:11)],c)) m|=1<<i;
    return m>maxv?-1:m;
}
/* decode one sample; cur[0..ch-1] known. Sets *val_out, *res_out
   (canonical signed residual). Returns 0 ok, -1 corrupt. */
static int casc_dec_sample2(CascState*s,const CascCfg*c,Dec*dd,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int off,int pred,int sign,int ch,
                            int cur[4],int gb,int xf,int host_adapt,
                            int esc_prop,int*val_out,int*res_out){
    if(!tg_on(s,ch,g_tg_x,g_tg_y)){
        g_adapt_shift=host_adapt;
        /* capped residual: corrupt streams must not run exp away
           (off tiles bypass hit-index validation) */
        int m=0;
        if(dec_bit(dd,&P[0])){
            int exp=0;
            while(dec_bit(dd,&P[1+(exp<10?exp:10)])){
                if(++exp>10) return -1;
            }
            m=1<<exp;
            for(int i=exp-1;i>=0;i--)
                if(dec_bit(dd,&P[12+(i<11?i:11)])) m|=1<<i;
        }
        int q=(m%2==0)?m/2:-(m/2)-1;
        int res=off+q;
        if(mult>1){ int div=dec_bit(dd,flag_prob);
                    res=off+(div?q*mult:q); }
        int val=pred+res*sign;
        if(ch<2?(val<0||val>255):(val<-255||val>255)) return -1;
        tg_off_update(s,c,ch,cur,gb,val,esc_prop);
        *val_out=val; *res_out=res;
        return 0;
    }
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);
    int eE=clsE>=0?clsE*s->escP+esc_prop:-1;
    int eC=clsC>=0?clsC*s->escP+esc_prop:-1;
    int val=0,path=0;
    g_adapt_shift=c->casc_adapt;
    if(clsE>=0&&s->sz[0][clsE]>0&&casc_dec_bit(dd,&s->esc[0][eE],c)){
        int idx1=casc_dec_exp_capped(dd,s->tree[0]+(size_t)eE*24,
                                     s->setmax,c);
        if(idx1<1||idx1>s->sz[0][clsE]) return -1;
        val=s->set[0][(size_t)clsE*s->setmax+(idx1-1)];
        path=1;
    } else if(clsC>=0&&s->sz[1][clsC]>0&&
              casc_dec_bit(dd,&s->esc[1][eC],c)){
        int idx1=casc_dec_exp_capped(dd,s->tree[1]+(size_t)eC*24,
                                     s->setmax,c);
        if(idx1<1||idx1>s->sz[1][clsC]) return -1;
        val=s->set[1][(size_t)clsC*s->setmax+(idx1-1)];
        path=2;
    }
    g_adapt_shift=host_adapt;
    int res=(val-pred)*sign;
    if(!path){
        int m=dec_residualD2(dd,P);
        int q=(m%2==0)?m/2:-(m/2)-1;
        if(mult>1){
            int div=dec_bit(dd,flag_prob);
            res=off+(div?q*mult:q);
        } else res=off+q;
        val=pred+res*sign;
    } else if(c->warm&1){
        int r=res-off,div=(mult>1&&!(r%mult));
        int q=div?r/mult:r;
        int m=q>=0?q*2:-q*2-1;
        img3_residual_adapt(P,m);
        if(mult>1) img3_prob_adapt(flag_prob,div);
    }
    casc_update_one(s,0,clsE,val);
    casc_update_one(s,1,clsC,val);
    *val_out=val; *res_out=res;
    return 0;
}
static int casc_dec_sample(CascState*s,const CascCfg*c,Dec*dd,uint16_t*P,
                           int pred,int sign,int ch,int cur[4],int gb,
                           int host_adapt,int esc_prop,
                           int*val_out,int*res_out){
    return casc_dec_sample2(s,c,dd,P,NULL,1,0,pred,sign,ch,cur,gb,1,
                            g_a2_on?g_a2.adapt_shift:host_adapt,esc_prop,
                            val_out,res_out);
}
static void casc_debug_stats(const char*tag,const CascCfg*c,CascState*s){
    if(!getenv("HP_CASC_DEBUG")) return;
    for(int ch=0;ch<4;ch++)
        fprintf(stderr,"casc %s host%d key%d ch%d samp=%ld hitE=%ld "
                "hitC=%ld esc=%ld\n",tag,c->host,c->key,ch,s->samp[ch],
                s->hitE[ch],s->hitC[ch],s->escp[ch]);
}


/* D-host residual ctx with gctx sources. gctx=0 replicates
   d_ctx_index exactly (verified: isolation size = merge3 cascade D).
   max_error: max |res| W/N/NW/NE same channel (errmap, capped 255;
   bucket thresholds <=8 so cap is invisible). prev-residual:
   errmap[ch-1][i], previous channel fully coded (channel-major);
   ch0 bucket 0. Both decoder-computable: residual known on hits too
   (val-pred), errmap updated after every sample in both. */
static int casc_d_ctx(DState*s,const CascCfg*c,int ch,size_t i,int x,int y,
                      int grad,int mode,int*esc_prop){
    DCfg*cfg=&s->cfg;
    int eb_src,n_src,extra,esc;
    casc_gctx_params(c->gctx,&eb_src,&n_src,&extra,&esc);
    uint8_t*em=s->errmap[ch];
    int ew=x?em[i-1]:0, en=y?em[i-s->w]:0,
        enw=(x&&y)?em[i-s->w-1]:0, ene=(y&&x+1<s->w)?em[i-s->w+1]:en;
    int maxerr=ew; if(en>maxerr)maxerr=en;
    if(enw>maxerr)maxerr=enw; if(ene>maxerr)maxerr=ene;
    int maxb=err_bucket(maxerr);
    int prevb=ch>0?err_bucket(s->errmap[ch-1][i]):0;
    int EB=(eb_src==3||eb_src==5)?8:eb_src==4?7:eb_src==6?1
          :(cfg->ctx2&6)?7:4;
    int eb;
    if(eb_src==6) eb=0;
    else if(eb_src==1&&ch>0) eb=prevb;
    else if(eb_src==2) eb=maxb;
    else if(eb_src==7){
        int m8=maxerr;
        if(y){ if(x>=2&&em[i-s->w-2]>m8)m8=em[i-s->w-2];
               if(x+2<s->w&&em[i-s->w+2]>m8)m8=em[i-s->w+2]; }
        eb=err_bucket(m8);
    }
    else if(eb_src==3) eb=cj_errb(maxerr,8);
    else if(eb_src==5) eb=ch>0?cj_errb(s->errmap[ch-1][i],8):0;
    else if(eb_src==4){
        int sr=ch>0?s->serrmap[ch-1][i]:s->prev_sres[ch];
        int mb=sr==0?0:(abs(sr)<=2?1:abs(sr)<=8?2:3);
        eb=3+(sr>0?mb:-mb);
    }
    else if(cfg->ctx2&6){
        int sr=(cfg->ctx2&4)&&ch>0 ? s->serrmap[ch==1?0:1][i]
                                   : s->prev_sres[ch];
        int mb=sr==0?0:(abs(sr)<=2?1:abs(sr)<=8?2:3);
        eb=3+(sr>0?mb:-mb);
    } else {
        int esrc=s->prev_err[ch];
        if((cfg->ctxmask&32)&&ch>0) esrc=s->errmap[ch==1?0:1][i];
        eb=err_bucket(esrc);
    }
    int ctx=grad*EB+eb;
    if(cfg->ctxmask&64){
        int aw=x?s->planes[0][i-1]:0, an=y?s->planes[0][i-s->w]:0;
        int ac=ch==0?((x&&y)?s->planes[0][i-s->w-1]:0):s->planes[0][i];
        ctx=ctx*8+((ac==0)?4:0)+((aw==0)?2:0)+((an==0)?1:0);
    } else if(cfg->ctxmask&2){
        int av=ch==0?(x?s->planes[0][i-1]:0):s->planes[0][i];
        ctx=ctx*4+alpha_bucket(av);
    }
    if(cfg->ctxmask&4){
        if(n_src==5){ /* folded: no factor */ }
        else if(n_src>=3){
            int nb=n_src==3?cj_errb(maxerr,8)
                   :(ch>0?cj_errb(s->errmap[ch-1][i],8):0);
            ctx=ctx*8+nb;
        } else {
            int nb=n_src==1?maxb:n_src==2?prevb:err_bucket(en);
            ctx=ctx*4+nb;
        }
    }
    if(cfg->ctxmask&16) ctx=ctx*8+mode;
    if(extra==1) ctx=ctx*4+maxb;
    else if(extra==2) ctx=ctx*4+prevb;
    else if(extra==3) ctx=ctx*16+maxb*4+prevb;
    else if(extra==4) ctx=ctx*4+(maxb>=2)*2+(prevb>=2);
    else if(extra==5) ctx=ctx*2+(prevb>=2);
    *esc_prop=esc==1?maxb:esc==2?prevb:esc==3?(maxb>=2)*2+(prevb>=2)
             :esc==4?maxb*4+prevb:esc==5?(maxb>=2):esc==6?(prevb>=2)
             :esc==7?(maxb>=1):esc==8?(maxb>=3):0;
    return ctx;
}
/* ---- tilegate scout: sampled cascade simulation ----
   Simulates sets/esc/tree probs and the cheaper-of decision on a
   strided sample; residual cost estimated from median-predictor
   residual magnitude (static table, HP_TG_RESCALE/RESOFF tune).
   Per tile-channel mean delta (Q8 bits/sample) vs threshold. */
static int tg_res_est_q8(int r){
    static int tab[512]; static int init=0;
    if(!init){ init=1;
        double a=hp_env_int("HP_TG_RESA",2200)/1000.0;
        double b=hp_env_int("HP_TG_RESB",1100)/1000.0;
        tab[0]=hp_env_int("HP_TG_RES0",13);
        for(int i=1;i<512;i++) tab[i]=(int)((a+b*log2((double)i))*256+0.5); }
    int a=abs(r); if(a>511)a=511;
    int v=tab[a]*hp_env_int("HP_TG_RESCALE",100)/100
         +hp_env_int("HP_TG_RESOFF",0);
    return v<0?0:v;
}
static void tg_sim_bit(uint16_t*prob,int bit,const CascCfg*c){
    *prob+=(int)(((bit<<12)-*prob)>>c->casc_adapt);
    int lo=(c->warm&2)?1:16, hi=(c->warm&2)?4095:4080;
    if(*prob<lo)*prob=(uint16_t)lo; if(*prob>hi)*prob=(uint16_t)hi;
}
static void tg_sim_exp(uint16_t*P,int m,const CascCfg*c){
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) tg_sim_bit(&P[i<10?i:10],1,c);
    tg_sim_bit(&P[exp<10?exp:10],0,c);
    for(int i=exp-1;i>=0;i--) tg_sim_bit(&P[12+(i<11?i:11)],(m>>i)&1,c);
}
typedef struct { int tile,update,stride; int thresh_q8[4]; } TgCfg;
static TgCfg tg_cfg_env(int host){
    TgCfg t; t.tile=hp_env_int("HP_TG_TILE",64);
    t.update=hp_env_int("HP_TG_UPDATE",host?4:0);
    t.stride=hp_env_int("HP_TG_STRIDE",2);
    int base=hp_env_int("HP_TG_THRESH",0);
    for(int ch=0;ch<4;ch++) t.thresh_q8[ch]=base*256/1000;
    if(!getenv("HP_TG_THRESH")&&!getenv("HP_TG_THRESH_CH")){
        t.thresh_q8[0]=1000000;
        t.thresh_q8[1]=(host?100:-100)*256/1000;
        t.thresh_q8[2]=0; t.thresh_q8[3]=0;
    }
    const char *e=getenv("HP_TG_THRESH_CH");
    if(e){ int v[4],k=0; const char *p=e;
        while(k<4&&*p){ v[k++]=strtol(p,(char**)&p,10); if(*p==',')p++; }
        for(int ch=0;ch<k;ch++) t.thresh_q8[ch]=v[ch]*256/1000; }
    return t;
}
static int tg_cfg_valid(const TgCfg*t){
    return (t->tile==32||t->tile==64||t->tile==128)&&
           (t->update>=0&&t->update<=7);
}
/* planes[4] xf=1; returns flags[4][th][tw] */
static uint8_t *tg_scout(int16_t*planes[4],int w,int h,
                         const CascCfg*c,const TgCfg*t){
    int tw=(w+t->tile-1)/t->tile, th=(h+t->tile-1)/t->tile;
    long long *delta=calloc((size_t)4*tw*th,8);
    long *cnt=calloc((size_t)4*tw*th,sizeof(long));
    CascState *ss=casc_new(c->setmax,1);
    int sx=t->stride>=2?2:1, sy=t->stride>=4?2:1;
    for(int y=0;y<h;y+=sy)for(int x=0;x<w;x+=sx){
        size_t i=(size_t)y*w+x;
        int cur[4]={planes[0][i],planes[1][i],planes[2][i],planes[3][i]};
        int gb=casc_gb(planes[0],w,x,y,i);
        size_t ti=(size_t)(y/t->tile)*tw+x/t->tile;
        for(int ch=0;ch<4;ch++){
            if(t->thresh_q8[ch]>100000||t->thresh_q8[ch]<-100000) continue;
            int16_t*pl=planes[ch];
            int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0;
            int res_cost=tg_res_est_q8(cur[ch]-med(a,b,cc));
            int clsE=casc_cls(c,0,ch,cur,gb,1), clsC=casc_cls(c,1,ch,cur,gb,1);
            int idxE=clsE>=0?casc_find(ss,0,clsE,cur[ch]):-1;
            int idxC=clsC>=0?casc_find(ss,1,clsC,cur[ch]):-1;
            int neE=clsE>=0&&ss->sz[0][clsE]>0;
            int neC=clsC>=0&&ss->sz[1][clsC]>0;
            int pre=neE?img3_bit_cost_q8(ss->esc[0][clsE],0):0;
            int best=0,bestidx=-1;
            int bestcost=pre+(neC?img3_bit_cost_q8(ss->esc[1][clsC],0):0)
                         +res_cost;
            if(neE&&idxE>=0){
                int cc2=img3_bit_cost_q8(ss->esc[0][clsE],1)
                    +img3_exp_cost_q8(ss->tree[0]+(size_t)clsE*24,idxE+1);
                if(cc2<bestcost){ bestcost=cc2; best=1; bestidx=idxE; }
            }
            if(neC&&idxC>=0){
                int cc2=pre+img3_bit_cost_q8(ss->esc[1][clsC],1)
                    +img3_exp_cost_q8(ss->tree[1]+(size_t)clsC*24,idxC+1);
                if(cc2<bestcost){ bestcost=cc2; best=2; bestidx=idxC; }
            }
            if(neE) tg_sim_bit(&ss->esc[0][clsE],best==1,c);
            if(best==1) tg_sim_exp(ss->tree[0]+(size_t)clsE*24,bestidx+1,c);
            else {
                if(neC) tg_sim_bit(&ss->esc[1][clsC],best==2,c);
                if(best==2) tg_sim_exp(ss->tree[1]+(size_t)clsC*24,
                                       bestidx+1,c);
            }
            casc_update_one(ss,0,clsE,cur[ch]);
            casc_update_one(ss,1,clsC,cur[ch]);
            delta[(size_t)ch*tw*th+ti]+=res_cost-bestcost;
            cnt[(size_t)ch*tw*th+ti]++;
        }
    }
    casc_free(ss);
    uint8_t *flags=malloc((size_t)4*tw*th);
    long on[4]={0,0,0,0}, tot[4]={0,0,0,0};
    for(int ch=0;ch<4;ch++)for(int j=0;j<tw*th;j++){
        size_t idx=(size_t)ch*tw*th+j;
        int f=t->thresh_q8[ch]<-100000?1:
              cnt[idx]&&delta[idx]>(long long)t->thresh_q8[ch]*cnt[idx];
        flags[idx]=(uint8_t)f; on[ch]+=f; tot[ch]++;
    }
    fprintf(stderr,"tilegate scout tile%d stride%d on=%ld/%ld,%ld/%ld,"
        "%ld/%ld,%ld/%ld\n",t->tile,t->stride,on[0],tot[0],on[1],tot[1],
        on[2],tot[2],on[3],tot[3]);
    free(delta); free(cnt);
    return flags;
}
static void tg_flags_enc(Enc*ed,uint8_t*flags,int tw,int th){
    uint16_t prob[16]; for(int i=0;i<16;i++)prob[i]=2048;
    g_adapt_shift=4;
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<th;ty++)for(int tx=0;tx<tw;tx++){
        size_t idx=((size_t)ch*th+ty)*tw+tx;
        int left=tx?flags[idx-1]:1, top=ty?flags[idx-tw]:1;
        enc_bit(ed,&prob[ch*4+left*2+top],flags[idx]);
    }
}
static uint8_t *tg_flags_dec(Dec*dd,int tw,int th){
    uint16_t prob[16]; for(int i=0;i<16;i++)prob[i]=2048;
    uint8_t *flags=malloc((size_t)4*tw*th);
    g_adapt_shift=4;
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<th;ty++)for(int tx=0;tx<tw;tx++){
        size_t idx=((size_t)ch*th+ty)*tw+tx;
        int left=tx?flags[idx-1]:1, top=ty?flags[idx-tw]:1;
        flags[idx]=(uint8_t)dec_bit(dd,&prob[ch*4+left*2+top]);
    }
    return flags;
}

/* ---- host 0: Mode D+ channel-major ---- */
static DCfg a2_dcfg(const CascCfg*c){
    DCfg cfg=img3_cfgs[c->subcfg];
    if(g_a2_on){ cfg.qmode=g_a2.qmode; cfg.score=g_a2.score;
                 cfg.bonus2=g_a2.bonus2; }
    return cfg;
}
static uint8_t *casc_encode_d(uint32_t*px,int w,int h,const CascCfg*c,
                              const TgCfg*tg,size_t*out_len){
    DCfg cfg=a2_dcfg(c); /* 0 alpha, 1 footage; both xf=1 */
    int host_adapt=c->host_adapt?c->host_adapt:cfg.adapt;
    cfg.adapt=host_adapt;
    DState s; d_state_init(&s,&cfg,w,h);
    for(size_t i=0;i<s.n;i++) px_to_planes_x(px[i],s.planes,i,cfg.xf);
    CascState *cs=casc_new(c->setmax,casc_gctx_escP(c->gctx));
    int nctx_eff=s.nctx*casc_gctx_ctxscale(c,cfg.ctxmask,cfg.ctx2);
    uint16_t *probs=calloc((size_t)NCH*nctx_eff*NBIT,2);
    uint8_t *touched=calloc((size_t)NCH*nctx_eff,1);
    if(!probs||!touched){ fprintf(stderr,"cascgctx alloc failed\n");
                          exit(1); }
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    a2_setup();
    if(tg){
        tg_set_flags(cs,tg_scout(s.planes,w,h,c,tg),tg->tile,
                     (w+tg->tile-1)/tg->tile,(h+tg->tile-1)/tg->tile,
                     tg->update);
        tg_flags_enc(&ed,cs->tg_flags,cs->tg_tw,cs->tg_th);
    }
    g_adapt_shift=g_a2_on?g_a2.adapt_shift:host_adapt;
    uint8_t *gbarr=malloc(s.n);
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);
        int16_t*pl=s.planes[ch];
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int sign,grad=context_of_q(a,b,cc,d,&sign,cfg.qmode);
            int mode=s.modes[(ch*s.th+y/TILE)*s.tw+x/TILE];
            int pred=predict_mode(mode,a,b,cc,d);
            int val=pl[i];
            int res=(val-pred)*sign;
            int m=res>=0?res*2:-res*2-1;
            int esc_prop;
            int ctx=casc_d_ctx(&s,c,ch,i,x,y,grad,mode,&esc_prop);
            if(!touched[(size_t)ch*nctx_eff+ctx]){
                touched[(size_t)ch*nctx_eff+ctx]=1;
                uint16_t *P0=&probs[((size_t)ch*nctx_eff+ctx)*NBIT];
                for(int q=0;q<NBIT;q++)P0[q]=2048; }
            uint16_t *P=&probs[((size_t)ch*nctx_eff+ctx)*NBIT];
            int cur[4]={s.planes[0][i],s.planes[1][i],
                        s.planes[2][i],s.planes[3][i]};
            int gb=ch==0?(gbarr[i]=(uint8_t)casc_gb(s.planes[0],w,x,y,i)):gbarr[i];
            g_tg_x=x; g_tg_y=y;
            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,host_adapt,
                            esc_prop);
            s.errmap[ch][i]=(uint8_t)(abs(res)>255?255:abs(res));
            s.serrmap[ch][i]=(int8_t)(res>127?127:res<-127?-127:res);
            s.prev_err[ch]=abs(res); s.prev_sres[ch]=res;
        }
    }
    for(int k=0;k<5;k++) enc_shift(&ed);
    g_adapt_shift=5; a2_restore();
    casc_debug_stats("enc-d",c,cs);
    free(probs); free(touched); free(gbarr);
    casc_free(cs); d_state_free(&s);
    *out_len=ed.out_len;
    return ed.out;
}
static int casc_decode_d(const uint8_t*data,size_t len,uint32_t*px,
                         int w,int h,const CascCfg*c,const TgCfg*tg){
    DCfg cfg=a2_dcfg(c);
    int host_adapt=c->host_adapt?c->host_adapt:cfg.adapt;
    cfg.adapt=host_adapt;
    DState s; d_state_init(&s,&cfg,w,h);
    CascState *cs=casc_new(c->setmax,casc_gctx_escP(c->gctx));
    int nctx_eff=s.nctx*casc_gctx_ctxscale(c,cfg.ctxmask,cfg.ctx2);
    uint16_t *probs=calloc((size_t)NCH*nctx_eff*NBIT,2);
    uint8_t *touched=calloc((size_t)NCH*nctx_eff,1);
    if(!probs||!touched){ casc_free(cs); d_state_free(&s); return -1; }
    Dec dd; dec_init(&dd,data,len);
    a2_setup();
    if(tg){
        int tw2=(w+tg->tile-1)/tg->tile, th2=(h+tg->tile-1)/tg->tile;
        tg_set_flags(cs,tg_flags_dec(&dd,tw2,th2),tg->tile,tw2,th2,
                     tg->update);
    }
    g_adapt_shift=g_a2_on?g_a2.adapt_shift:host_adapt;
    uint8_t *gbarr=malloc(s.n);
    int rc=0;
    for(int ch=0;ch<NCH&&!rc;ch++){
        d_read_modes(&s,&dd,ch);
        int16_t*pl=s.planes[ch];
        for(int y=0;y<h&&!rc;y++)for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int sign,grad=context_of_q(a,b,cc,d,&sign,cfg.qmode);
            int mode=s.modes[(ch*s.th+y/TILE)*s.tw+x/TILE];
            int pred=predict_mode(mode,a,b,cc,d);
            int esc_prop;
            int ctx=casc_d_ctx(&s,c,ch,i,x,y,grad,mode,&esc_prop);
            if(!touched[(size_t)ch*nctx_eff+ctx]){
                touched[(size_t)ch*nctx_eff+ctx]=1;
                uint16_t *P0=&probs[((size_t)ch*nctx_eff+ctx)*NBIT];
                for(int q=0;q<NBIT;q++)P0[q]=2048; }
            uint16_t *P=&probs[((size_t)ch*nctx_eff+ctx)*NBIT];
            int cur[4]={s.planes[0][i],s.planes[1][i],
                        s.planes[2][i],s.planes[3][i]};
            int gb=ch==0?(gbarr[i]=(uint8_t)casc_gb(s.planes[0],w,x,y,i)):gbarr[i];
            g_tg_x=x; g_tg_y=y;
            int val,res;
            if(casc_dec_sample(cs,c,&dd,P,pred,sign,ch,cur,gb,
                               host_adapt,esc_prop,&val,&res)){
                rc=-1; break; }
            pl[i]=(int16_t)val;
            s.errmap[ch][i]=(uint8_t)(abs(res)>255?255:abs(res));
            s.serrmap[ch][i]=(int8_t)(res>127?127:res<-127?-127:res);
            s.prev_err[ch]=abs(res); s.prev_sres[ch]=res;
        }
    }
    g_adapt_shift=5; a2_restore();
    if(!rc) for(size_t i=0;i<s.n;i++)
        px[i]=planes_to_px_x(s.planes,i,cfg.xf);
    free(probs); free(touched); free(gbarr);
    casc_free(cs); d_state_free(&s);
    return rc;
}

/* ---- host 1: Mode-J core pixel-major ---- */
typedef struct {
    int w,h,tw,th,prevmode,eb,pb,host_adapt;
    int16_t *planes[4];
    uint8_t *tmodes; uint8_t *errmap[4];
    uint16_t *probs; uint8_t *touched; int nctx;
    uint16_t mode_prob[8][3];
} CascJ;
static void casc_j_init(CascJ*s,const CascCfg*c,int w,int h,int decode){
    memset(s,0,sizeof(*s));
    s->w=w; s->h=h; s->tw=(w+TILE-1)/TILE; s->th=(h+TILE-1)/TILE;
    s->prevmode=c->subcfg>=10?c->subcfg-10:c->subcfg;
    s->eb=c->subcfg>=10?1:4;
    s->pb=s->prevmode==3?1:s->prevmode==2?16:4;
    s->host_adapt=c->host_adapt?c->host_adapt:4;
    size_t n=(size_t)w*h;
    for(int q=0;q<4;q++){
        s->planes[q]=decode?calloc(n,2):malloc(n*2);
        s->errmap[q]=calloc(n,1);
    }
    s->tmodes=malloc((size_t)4*s->tw*s->th);
    s->nctx=4*729*s->eb*s->pb;
    s->probs=calloc((size_t)s->nctx*NBIT,2);
    s->touched=calloc(s->nctx,1);
    for(int i=0;i<8;i++)for(int j=0;j<3;j++)s->mode_prob[i][j]=2048;
}
static void casc_j_free(CascJ*s){
    for(int q=0;q<4;q++){ free(s->planes[q]); free(s->errmap[q]); }
    free(s->tmodes); free(s->probs); free(s->touched);
}
static void casc_j_choose_modes(CascJ*s){
    static double logtab[1024]; static int init=0;
    if(!init){ init=1; for(int q=0;q<1024;q++)logtab[q]=log2(1.0+q); }
    double bonus=hp_env_int("HP_CASC_TBONUS",16);
    int w=s->w,h=s->h;
    for(int ch=0;ch<4;ch++){
        int16_t*pl=s->planes[ch];
        for(int ty=0;ty<s->th;ty++)for(int tx=0;tx<s->tw;tx++){
            double costs[8]={0,0,0,0,0,0,0,0};
            for(int y=ty*TILE;y<h&&y<(ty+1)*TILE;y++)
            for(int x=tx*TILE;x<w&&x<(tx+1)*TILE;x++){
                size_t i=(size_t)y*w+x;
                int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
                    d=(y&&x+1<w)?pl[i-w+1]:b;
                for(int mode=0;mode<8;mode++){
                    int r=abs(pl[i]-predict_mode(mode,a,b,cc,d));
                    costs[mode]+=r==0?0.0:0.5+logtab[r<1023?r:1023];
                }
            }
            int tt=(ch*s->th+ty)*s->tw+tx;
            int lm=tx?s->tmodes[tt-1]:-1;
            int tm=ty?s->tmodes[tt-s->tw]:-1;
            int bm=0; double bc=1e300;
            for(int mode=0;mode<8;mode++){
                double cost=costs[mode];
                if(mode==lm||mode==tm) cost-=bonus;
                if(cost<bc){ bc=cost; bm=mode; }
            }
            s->tmodes[tt]=(uint8_t)bm;
        }
    }
}
static void casc_j_modes_enc(CascJ*s,Enc*ed){
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<s->th;ty++)
    for(int tx=0;tx<s->tw;tx++){
        int tt=(ch*s->th+ty)*s->tw+tx;
        int ctxm=tx?s->tmodes[tt-1]:(ty?s->tmodes[tt-s->tw]:0);
        int bm=s->tmodes[tt];
        for(int b=2;b>=0;b--)
            enc_bit(ed,&s->mode_prob[ctxm][b],(bm>>b)&1);
    }
}
static void casc_j_modes_dec(CascJ*s,Dec*dd){
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<s->th;ty++)
    for(int tx=0;tx<s->tw;tx++){
        int tt=(ch*s->th+ty)*s->tw+tx;
        int ctxm=tx?s->tmodes[tt-1]:(ty?s->tmodes[tt-s->tw]:0);
        int bm=0;
        for(int b=2;b>=0;b--)
            if(dec_bit(dd,&s->mode_prob[ctxm][b])) bm|=1<<b;
        s->tmodes[tt]=(uint8_t)bm;
    }
}
static int casc_j_ctx(CascJ*s,int ch,size_t i,int x,int y,int grad,
                      int cur[4],int prev_res,int wa){
    int w=s->w;
    int maxerr=0;
    if(s->eb>1){
        uint8_t*em=s->errmap[ch];
        int ew=x?em[i-1]:0,en=y?em[i-w]:0,
            enw=(x&&y)?em[i-w-1]:0,ene=(y&&x+1<w)?em[i-w+1]:en;
        maxerr=ew; if(en>maxerr)maxerr=en;
        if(enw>maxerr)maxerr=enw; if(ene>maxerr)maxerr=ene;
    }
    int errb=s->eb>1?cj_errb(maxerr,4):0;
    int prevb=0;
    if(s->pb>1){
        int valb;
        if(ch==0) valb=(wa>>6)&3;
        else if(ch==1) valb=(cur[0]>>6)&3;
        else if(ch==2) valb=(cur[1]>>6)&3;
        else valb=cur[2]<-16?0:cur[2]<0?1:cur[2]<16?2:3;
        int resb=cj_errb(abs(prev_res),4);
        prevb=s->prevmode==0?valb:s->prevmode==1?resb:valb*4+resb;
    }
    return ((ch*729+grad)*s->eb+errb)*s->pb+prevb;
}
static uint8_t *casc_encode_j(uint32_t*px,int w,int h,const CascCfg*c,
                              const TgCfg*tg,size_t*out_len){
    CascJ s; casc_j_init(&s,c,w,h,0);
    size_t n=(size_t)w*h;
    for(size_t i=0;i<n;i++) px_to_planes_x(px[i],s.planes,i,1);
    casc_j_choose_modes(&s);
    CascState *cs=casc_new(c->setmax,1);
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    if(tg){
        tg_set_flags(cs,tg_scout(s.planes,w,h,c,tg),tg->tile,
                     (w+tg->tile-1)/tg->tile,(h+tg->tile-1)/tg->tile,
                     tg->update);
        tg_flags_enc(&ed,cs->tg_flags,cs->tg_tw,cs->tg_th);
    }
    g_adapt_shift=s.host_adapt;
    casc_j_modes_enc(&s,&ed);
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x;
        int cur[4]={s.planes[0][i],s.planes[1][i],
                    s.planes[2][i],s.planes[3][i]};
        int gb=casc_gb(s.planes[0],w,x,y,i);
        int wa=x?s.planes[0][i-1]:(y?s.planes[0][i-w]:0);
        int prev_res=0;
        for(int ch=0;ch<4;ch++){
            int16_t*pl=s.planes[ch];
            int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int sign,grad=context_of_q(a,b,cc,d,&sign,6);
            int mode=s.tmodes[(ch*s.th+y/TILE)*s.tw+x/TILE];
            int pred=predict_mode(mode,a,b,cc,d);
            int val=cur[ch];
            int res=(val-pred)*sign;
            int m=res>=0?res*2:-res*2-1;
            int ctx=casc_j_ctx(&s,ch,i,x,y,grad,cur,prev_res,wa);
            if(!s.touched[ctx]){
                s.touched[ctx]=1;
                uint16_t *P0=&s.probs[(size_t)ctx*NBIT];
                for(int q=0;q<NBIT;q++)P0[q]=2048; }
            uint16_t *P=&s.probs[(size_t)ctx*NBIT];
            g_tg_x=x; g_tg_y=y;
            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,s.host_adapt,0);
            s.errmap[ch][i]=(uint8_t)(abs(res)>255?255:abs(res));
            prev_res=res;
        }
    }
    for(int k=0;k<5;k++) enc_shift(&ed);
    g_adapt_shift=5;
    casc_debug_stats("enc-j",c,cs);
    casc_free(cs); casc_j_free(&s);
    *out_len=ed.out_len;
    return ed.out;
}
static int casc_decode_j(const uint8_t*data,size_t len,uint32_t*px,
                         int w,int h,const CascCfg*c,const TgCfg*tg){
    CascJ s; casc_j_init(&s,c,w,h,1);
    CascState *cs=casc_new(c->setmax,1);
    Dec dd; dec_init(&dd,data,len);
    if(tg){
        int tw2=(w+tg->tile-1)/tg->tile, th2=(h+tg->tile-1)/tg->tile;
        tg_set_flags(cs,tg_flags_dec(&dd,tw2,th2),tg->tile,tw2,th2,
                     tg->update);
    }
    g_adapt_shift=s.host_adapt;
    casc_j_modes_dec(&s,&dd);
    int rc=0;
    for(int y=0;y<h&&!rc;y++)for(int x=0;x<w&&!rc;x++){
        size_t i=(size_t)y*w+x;
        int cur[4]={0,0,0,0};
        int gb=casc_gb(s.planes[0],w,x,y,i);
        int wa=x?s.planes[0][i-1]:(y?s.planes[0][i-w]:0);
        int prev_res=0;
        for(int ch=0;ch<4;ch++){
            int16_t*pl=s.planes[ch];
            int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int sign,grad=context_of_q(a,b,cc,d,&sign,6);
            int mode=s.tmodes[(ch*s.th+y/TILE)*s.tw+x/TILE];
            int pred=predict_mode(mode,a,b,cc,d);
            int ctx=casc_j_ctx(&s,ch,i,x,y,grad,cur,prev_res,wa);
            if(!s.touched[ctx]){
                s.touched[ctx]=1;
                uint16_t *P0=&s.probs[(size_t)ctx*NBIT];
                for(int q=0;q<NBIT;q++)P0[q]=2048; }
            uint16_t *P=&s.probs[(size_t)ctx*NBIT];
            g_tg_x=x; g_tg_y=y;
            int val,res;
            if(casc_dec_sample(cs,c,&dd,P,pred,sign,ch,cur,gb,
                               s.host_adapt,0,&val,&res)){ rc=-1; break; }
            cur[ch]=val;
            pl[i]=(int16_t)val;
            s.errmap[ch][i]=(uint8_t)(abs(res)>255?255:abs(res));
            prev_res=res;
        }
    }
    g_adapt_shift=5;
    if(!rc){
        size_t n=(size_t)w*h;
        for(size_t i=0;i<n;i++) px[i]=planes_to_px_x(s.planes,i,1);
    }
    casc_free(cs); casc_j_free(&s);
    return rc;
}

/* ---- payload wrapper + tournament entry ---- */
static uint8_t *cascade_encode_cfg(uint32_t*px,int w,int h,
                                   const CascCfg*c,size_t*out_len){
    /* hdr12/15 payloads carry no xfsplit (jcasc hdr14 only) */
    if(!casc_cfg_valid(c)||c->xfsplit){ *out_len=0; return NULL; }
    tg_oracle_init(w,h);
    size_t len=0;
    uint8_t *body=c->host==0?casc_encode_d(px,w,h,c,NULL,&len)
                            :casc_encode_j(px,w,h,c,NULL,&len);
    if(!body){ *out_len=0; return NULL; }
    int hdrlen=c->gctx?9:8;
    uint8_t *out=malloc(len+hdrlen);
    out[0]=(uint8_t)c->host; out[1]=(uint8_t)c->key;
    out[2]=(uint8_t)c->setmax; out[3]=(uint8_t)c->casc_adapt;
    out[4]=(uint8_t)c->subcfg; out[5]=(uint8_t)c->asplit;
    out[6]=(uint8_t)c->warm; out[7]=(uint8_t)c->host_adapt;
    if(c->gctx) out[8]=(uint8_t)c->gctx;
    tg_oracle_dump(px,w,h,c);
    memcpy(out+hdrlen,body,len); free(body);
    *out_len=len+hdrlen;
    return out;
}
/* default tournament pair; updated from sweep measurements */
static const CascCfg casc_trial_cfgs[2]={
    {0,3,64,2,0,1,3,3,0,0}, /* D+ host, exact-prev cascade, alpha-split */
    {1,2,64,4,1,0,2,0,0,0}, /* J-core host, exact-first, prev-residual */
};
/* cascgctx tournament trials: D trial cfg + gctx enum(s).
   Default list "62,53" on D trial cfg with host_adapt=4, set from
   work-cascgctx sweep (RESULTS.md);
   HP_CASCGCTX_CFGS="g,g" overrides, HP_CASCGCTX_CFG=9-field single. */
static uint8_t *cascade_gctx_encode(uint32_t*px,int w,int h,
                                    size_t*out_len){
    const char *full=getenv("HP_CASCGCTX_CFG");
    if(full){
        CascCfg c={0,3,64,2,0,1,3,3,0,0};
        int v[9],k=0; const char *p=full;
        while(k<9&&*p){ v[k++]=strtol(p,(char**)&p,10);
                        if(*p==',') p++; }
        if(k>=1)c.host=v[0]; if(k>=2)c.key=v[1]; if(k>=3)c.setmax=v[2];
        if(k>=4)c.casc_adapt=v[3]; if(k>=5)c.subcfg=v[4];
        if(k>=6)c.asplit=v[5]; if(k>=7)c.warm=v[6];
        if(k>=8)c.host_adapt=v[7]; if(k>=9)c.gctx=v[8];
        uint8_t *p2=cascade_encode_cfg(px,w,h,&c,out_len);
        fprintf(stderr,"cand cascgctx cfg gctx%d size=%zu\n",
                c.gctx,p2?*out_len+9:0);
        return p2;
    }
    const char *list=getenv("HP_CASCGCTX_CFGS");
    int cg_default=!list;
    if(!list) list=hp_scout_gate("CASCGCTX1",3)?"62":"62,53";
    char buf[96]; snprintf(buf,sizeof(buf),"%s",list);
    uint8_t *best=NULL; size_t best_len=0;
    for(char *tok=strtok(buf,",");tok;tok=strtok(NULL,",")){
        /* cpugate: g53 improves g62 <=0.16% corpus; skip trial1
           when it cannot flip cur */
        if(best&&cg_default&&hp_cpugate("CASC2")&&g_cpugate_cur&&
           best_len>g_cpugate_cur*1003/1000){
            fprintf(stderr,"cpugate cascgctx skip trial1 best=%zu cur=%zu\n",
                    best_len+9,g_cpugate_cur+9); break; }
        CascCfg c=casc_trial_cfgs[0];
        c.host_adapt=4; /* gctx ctx: slower host adapt wins (sweep);
                           g0/host4 loses, interaction not retune */
        c.gctx=atoi(tok);
        size_t len=0;
        uint8_t *p=cascade_encode_cfg(px,w,h,&c,&len);
        fprintf(stderr,"cand cascgctx gctx%d size=%zu\n",
                c.gctx,p?len+9:0);
        { char lb[32]; snprintf(lb,sizeof(lb),"cascgctx-%d",c.gctx); hp_prof(lb); }
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
static uint8_t *alpha2_encode_cfg(uint32_t*px,int w,int h,
                                  const CascCfg*c,const A2Cfg*a,
                                  size_t*out_len){
    if(!casc_cfg_valid(c)||c->host!=0||!c->gctx||c->xfsplit||
       !a2_cfg_valid(a)){ *out_len=0; return NULL; }
    g_a2=*a; g_a2_on=1;
    size_t len=0;
    uint8_t *body=casc_encode_d(px,w,h,c,NULL,&len);
    g_a2_on=0;
    if(!body){ *out_len=0; return NULL; }
    uint8_t *out=malloc(len+12);
    out[0]=(uint8_t)c->host; out[1]=(uint8_t)c->key;
    out[2]=(uint8_t)c->setmax; out[3]=(uint8_t)c->casc_adapt;
    out[4]=(uint8_t)c->subcfg; out[5]=(uint8_t)c->asplit;
    out[6]=(uint8_t)c->warm; out[7]=(uint8_t)c->host_adapt;
    out[8]=(uint8_t)c->gctx; out[9]=(uint8_t)a->floor;
    out[10]=(uint8_t)a->qmode;
    out[11]=(uint8_t)((a->adapt_num<<4)|a->adapt_shift);
    memcpy(out+12,body,len); free(body);
    *out_len=len+12;
    return out;
}
/* alpha2 tournament trials: cascgctx D cfg, floor4 q3 adapt5/64
   score0 bonus32, g62+g53 (work-alpha2 sweep). HP_ALPHA2_TRIALS=n
   truncates the list (CPU knob). */
static uint8_t *alpha2_encode(uint32_t*px,int w,int h,size_t*out_len){
    static const int gs[2]={62,53};
    int ntr=hp_env_int("HP_ALPHA2_TRIALS",2);
    if(ntr<0)ntr=0; if(ntr>2)ntr=2;
    uint8_t *best=NULL; size_t best_len=0;
    for(int i=0;i<ntr;i++){
        if(best&&!getenv("HP_ALPHA2_TRIALS")&&hp_cpugate("CASC2")&&
           g_cpugate_cur&&best_len>g_cpugate_cur*1003/1000){
            fprintf(stderr,"cpugate alpha2 skip trial1 best=%zu cur=%zu\n",
                    best_len+9,g_cpugate_cur+9); break; }
        CascCfg c=casc_trial_cfgs[0]; c.host_adapt=4; c.gctx=gs[i];
        A2Cfg a={4,3,0,32,5,6};
        size_t len=0;
        uint8_t *p=alpha2_encode_cfg(px,w,h,&c,&a,&len);
        fprintf(stderr,"cand alpha2 gctx%d size=%zu\n",gs[i],p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
static int alpha2_decode(const uint8_t*data,size_t len,uint32_t*px,
                         int w,int h){
    if(len<12) return -1;
    CascCfg c={data[0],data[1],data[2],data[3],
               data[4],data[5],data[6],data[7],data[8],0};
    A2Cfg a={data[9],data[10],0,32,data[11]>>4,data[11]&15};
    if(!casc_cfg_valid(&c)||c.host!=0||!c.gctx||!a2_cfg_valid(&a))
        return -1;
    g_a2=a; g_a2_on=1;
    int rc=casc_decode_d(data+12,len-12,px,w,h,&c,NULL);
    g_a2_on=0;
    return rc;
}
static int g_casc_host_hint=-1; /* -1 both hosts, 0 D only, 1 J only */
static uint8_t *cascade_encode(uint32_t*px,int w,int h,size_t*out_len){
    if(getenv("HP_CASC_CFG")){
        CascCfg c=casc_cfg_env();
        uint8_t *p=cascade_encode_cfg(px,w,h,&c,out_len);
        fprintf(stderr,"cand casc cfg host%d key%d size=%zu\n",
                c.host,c.key,p?*out_len+9:0);
        return p;
    }
    int host_hint=g_casc_host_hint;
    const char *he=getenv("HP_CASC_HOST");
    if(he) host_hint=!strcmp(he,"both")?-1:atoi(he);
    fprintf(stderr,"cand casc host scout hint=%d\n",host_hint);
    uint8_t *best=NULL; size_t best_len=0;
    for(int k=0;k<2;k++){
        if(host_hint>=0&&casc_trial_cfgs[k].host!=host_hint) continue;
        size_t len=0;
        uint8_t *p=cascade_encode_cfg(px,w,h,&casc_trial_cfgs[k],&len);
        fprintf(stderr,"cand casc host%d key%d size=%zu\n",
                casc_trial_cfgs[k].host,casc_trial_cfgs[k].key,
                p?len+9:0);
        { char lb[32]; snprintf(lb,sizeof(lb),"casc-host%d",casc_trial_cfgs[k].host); hp_prof(lb); }
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
static int cascade_decode(const uint8_t*data,size_t len,uint32_t*px,
                          int w,int h,int has_gctx){
    int hdrlen=has_gctx?9:8;
    if(len<(size_t)hdrlen) return -1;
    CascCfg c={data[0],data[1],data[2],data[3],
               data[4],data[5],data[6],data[7],
               has_gctx?data[8]:0,0};
    if(has_gctx&&!c.gctx) return -1; /* hdr15 must carry a real enum */
    if(!casc_cfg_valid(&c)) return -1;
    return c.host==0?casc_decode_d(data+hdrlen,len-hdrlen,px,w,h,&c,NULL)
                    :casc_decode_j(data+hdrlen,len-hdrlen,px,w,h,&c,NULL);
}
/* ---- tilegate payload (hdr[3]=16, hdr[8]=32, 12B header) ---- */
static uint8_t *tilegate_encode_cfg(uint32_t*px,int w,int h,
                                    const CascCfg*c,const TgCfg*t,
                                    size_t*out_len){
    /* hdr16 payload carries no gctx/xfsplit */
    if(!casc_cfg_valid(c)||c->gctx||c->xfsplit||!tg_cfg_valid(t)){
        *out_len=0; return NULL; }
    tg_oracle_init(w,h);
    if(g_esc_on) esc_bit_reset();
    size_t len=0;
    uint8_t *body=c->host==0?casc_encode_d(px,w,h,c,t,&len)
                            :casc_encode_j(px,w,h,c,t,&len);
    if(!body){ *out_len=0; return NULL; }
    tg_oracle_dump(px,w,h,c);
    uint8_t *out=malloc(len+12);
    out[0]=(uint8_t)c->host; out[1]=(uint8_t)c->key;
    out[2]=(uint8_t)c->setmax; out[3]=(uint8_t)c->casc_adapt;
    out[4]=(uint8_t)c->subcfg; out[5]=(uint8_t)c->asplit;
    out[6]=(uint8_t)c->warm; out[7]=(uint8_t)c->host_adapt;
    out[8]=(uint8_t)t->tile; out[9]=(uint8_t)t->update;
    out[10]=0; out[11]=0;
    memcpy(out+12,body,len); free(body);
    *out_len=len+12;
    return out;
}
static size_t g_tg_flat2_len=0, g_tg_cur_best=0;
static int tilegate_enabled(void){
    const char *e=getenv("HP_TILEGATE");
    if(e) return atoi(e)!=0;
    return getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"));
}
static uint8_t *tilegate_encode(uint32_t*px,int w,int h,size_t*out_len){
    if(getenv("HP_CASC_CFG")){
        CascCfg c=casc_cfg_env();
        TgCfg t=tg_cfg_env(c.host);
        uint8_t *p=tilegate_encode_cfg(px,w,h,&c,&t,out_len);
        fprintf(stderr,"cand tilegate cfg host%d key%d size=%zu\n",
                c.host,c.key,p?*out_len+9:0);
        return p;
    }
    int host_hint=g_casc_host_hint;
    const char *he=getenv("HP_CASC_HOST");
    if(he) host_hint=!strcmp(he,"both")?-1:atoi(he);
    if(getenv("HP_TG_BOTH")&&atoi(getenv("HP_TG_BOTH"))) host_hint=-1;
    /* flat-art class: D hint but J-host tilegate wins big when a
       flat2 candidate was competitive; trial J as extra host */
    int extra_j=host_hint==0&&g_tg_flat2_len&&
        g_tg_flat2_len<=g_tg_cur_best*5/4;
    if(extra_j&&hp_scout_gate("TGEXTRAJ",1)&&
       g_tg_flat2_len<=g_tg_cur_best){
        extra_j=0;
        fprintf(stderr,"scout2 tilegate extra-j skip flat2=%zu cur=%zu\n",
                g_tg_flat2_len,g_tg_cur_best); }
    if(extra_j) fprintf(stderr,"cand tilegate extra-j flat2=%zu best=%zu\n",
                        g_tg_flat2_len,g_tg_cur_best);
    uint8_t *best=NULL; size_t best_len=0;
    for(int k=0;k<2;k++){
        if(host_hint>=0&&casc_trial_cfgs[k].host!=host_hint&&
           !(extra_j&&casc_trial_cfgs[k].host==1)) continue;
        size_t len=0;
        TgCfg t=tg_cfg_env(casc_trial_cfgs[k].host);
        uint8_t *p=tilegate_encode_cfg(px,w,h,&casc_trial_cfgs[k],&t,&len);
        fprintf(stderr,"cand tilegate host%d key%d size=%zu\n",
                casc_trial_cfgs[k].host,casc_trial_cfgs[k].key,
                p?len+9:0);
        { char lb[32]; snprintf(lb,sizeof(lb),"tilegate-host%d",casc_trial_cfgs[k].host); hp_prof(lb); }
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
static int tilegate_decode(const uint8_t*data,size_t len,uint32_t*px,
                           int w,int h){
    if(len<12) return -1;
    CascCfg c={data[0],data[1],data[2],data[3],
               data[4],data[5],data[6],data[7],0,0};
    TgCfg t; memset(&t,0,sizeof(t));
    t.tile=data[8]; t.update=data[9];
    if(!casc_cfg_valid(&c)||!tg_cfg_valid(&t)) return -1;
    if(g_esc_on) esc_bit_reset();
    return c.host==0?casc_decode_d(data+12,len-12,px,w,h,&c,&t)
                    :casc_decode_j(data+12,len-12,px,w,h,&c,&t);
}

/* ---- work-jcasc: cascade core hosted in full Mode J ----
   cur[] semantics follow the group's RCT (xf): ch1 is G under
   subtract-green (exact-G cascade), Y/R/B under other RCTs; classes
   optionally split by xf so sets never mix channel semantics.
   Key modes are the cascade family above (2 exact-first default). */
static void *jcasc_new(int setmax,int xfsplit){
    return casc_new_n(setmax,xfsplit?CASC_NCLS_XF:CASC_NCLS,1);
}
static void jcasc_free(void *st){ casc_free((CascState*)st); }
static int jcasc_enc_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,Enc *enc,uint16_t *P,uint16_t *flag_prob,
    int mult,int r,int val,int ch,int cur[4],int gb,int xf,
    int host_adapt){
    CascCfg c={1,key,64,casc_adapt,0,asplit,warm,0,0,xfsplit};
    int div=(mult>1&&!(r%mult));
    int q=div?r/mult:r;
    int m=q>=0?q*2:-q*2-1;
    return casc_enc_sample2((CascState*)st,&c,enc,P,flag_prob,mult,r,m,
                            val,ch,cur,gb,xf,host_adapt,0);
}
static int jcasc_dec_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,Dec *dec,uint16_t *P,uint16_t *flag_prob,
    int mult,int pred,int sign,int off,int ch,int cur[4],int gb,
    int xf,int host_adapt,int *val_out,int *res_out){
    CascCfg c={1,key,64,casc_adapt,0,asplit,warm,0,0,xfsplit};
    return casc_dec_sample2((CascState*)st,&c,dec,P,flag_prob,mult,off,
                            pred,sign,ch,cur,gb,xf,host_adapt,0,
                            val_out,res_out);
}
static void jcasc_stats(void *st,int key){
    CascCfg c={1,key,64,4,0,0,2,0,0,0};
    casc_debug_stats("enc-jfull",&c,(CascState*)st);
}
/* stats-pass simulation: same decision + prob adaptation as encode,
   no coding. Returns path 0 escape / 1 exact hit / 2 coarse hit. */
static void casc_sim_bit(uint16_t*prob,int bit,const CascCfg*c){
    *prob+=(int)(((bit<<12)-*prob)>>c->casc_adapt);
    if(c->warm&2){ if(*prob<1)*prob=1; if(*prob>4095)*prob=4095; }
    else { if(*prob<16)*prob=16; if(*prob>4080)*prob=4080; }
}
static void casc_sim_exp(uint16_t*P,int m,const CascCfg*c){
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) casc_sim_bit(&P[i<10?i:10],1,c);
    casc_sim_bit(&P[exp<10?exp:10],0,c);
    for(int i=exp-1;i>=0;i--)
        casc_sim_bit(&P[12+(i<11?i:11)],(m>>i)&1,c);
}
static int casc_sim_sample(CascState*s,const CascCfg*c,uint16_t*P,
                           uint16_t*flag_prob,int mult,int r,int m,
                           int val,int ch,int cur[4],int gb,int xf,
                           int host_adapt){
    int clsE,clsC,eE,eC,bestidx,delta,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,0,
                         &clsE,&clsC,&eE,&eC,&bestidx,&delta,
                         &nonemptyE,&nonemptyC);
    int div=(mult>1&&!(r%mult));
    if(nonemptyE) casc_sim_bit(&s->esc[0][eE],best==1,c);
    if(best==1) casc_sim_exp(s->tree[0]+(size_t)eE*24,bestidx+1,c);
    else {
        if(nonemptyC) casc_sim_bit(&s->esc[1][eC],best==2,c);
        if(best==2) casc_sim_exp(s->tree[1]+(size_t)eC*24,bestidx+1,c);
    }
    g_adapt_shift=host_adapt;
    if(best==0||(c->warm&1)){
        img3_residual_adapt(P,m);
        if(mult>1) img3_prob_adapt(flag_prob,div);
    }
    s->samp[ch]++;
    if(best==1)s->hitE[ch]++; else if(best==2)s->hitC[ch]++;
    else s->escp[ch]++;
    casc_update_one(s,0,clsE,val);
    casc_update_one(s,1,clsC,val);
    return best;
}
static int jcasc_sim_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,uint16_t *P,uint16_t *flag_prob,int mult,
    int r,int val,int ch,int cur[4],int gb,int xf,int host_adapt){
    CascCfg c={1,key,64,casc_adapt,0,asplit,warm,0,0,xfsplit};
    int div=(mult>1&&!(r%mult));
    int q=div?r/mult:r;
    int m=q>=0?q*2:-q*2-1;
    return casc_sim_sample((CascState*)st,&c,P,flag_prob,mult,r,m,val,
                           ch,cur,gb,xf,host_adapt);
}
