/* ---------- PAQ-style context mixing in Mode G literal path
   (work-mixg, hdr[3]=21) ----------
   Clean-room integer ideas only (PAQ-family logistic context mixing,
   APM calibration); no PAQ/fm4/libjxl/AGPL/GPL code.
   Design: keep Mode G exactly where it is strong -- DP optimal parse
   over match / hash-cache / MTF / literal / copy / symmetry tokens,
   same predictors, same color transforms, same tile predictors --
   and replace ONLY the entropy coder for the literal-path residuals
   (literal/copy/sym) plus the small token symbols. G's clustered
   static rANS histograms (K clusters over ch x grad729 x bucket,
   hybrid token + RAW extra bits, transmitted histogram blob) become
   an online binary context mixer:
     - residual r (sign-canonical) decomposed bit-wise:
       nonzero / sign / exponent-unary / mantissa MSB->LSB, so the
       mantissa bits G sends raw are predicted too;
     - ~12 adaptive probability models per bit (gradient context,
       coarse gradient, activity/max-error/prev-channel, neighbor
       residual mag+sign, prev-channel value, alpha, neighbor-equality
       pattern, gradient magnitude, token type, local activity EMA,
       two hashed exact-neighbor / neighbor-residual models);
     - logistic (stretch/squash table) mixing, weights per
       (channel x node-group x activity), online gradient update;
     - APM/SSE calibration stage per (channel x node-group x act).
   Token-type/length/distance/cache/MTF symbols use adaptive binary
   trees (no transmitted histograms at all). Decode is integer-only:
   fixed-point tables below, no libm, no float in the decode path.
   Payload: 16B cfg + tilemap (if tilepred) + adapter (if used) +
   one adaptive-binary stream.
   Env: HP_MIXG=1 tournament candidate (after fitpred), HP_CAND=mixg,
   HP_MIXG_CFG=xf,pred,tilepred,mtf,cachebits,copy,lrshift,mask,apm,
   adaptprofile (isolation override, single trial), HP_MIXG_TRIALS=n,
   HP_MIXG_NOGATE. --only-mixg isolation. */
#ifndef K3_DEFAULT_EXT
#define K3_DEFAULT_EXT 2
#endif
#ifndef K3_DEFAULT_PASSES
#define K3_DEFAULT_PASSES 4
#endif
#ifndef K3_DEFAULT_FLAGS
#define K3_DEFAULT_FLAGS 96
#endif
typedef struct { int xf,pred,tilepred,mtf,cache_bits,copy,lr,mask,apm,
                 adapt,adapter,wsh,flags,ext; } MixCfg;
/* pattern-basis ext bit256 internal (hdr29; payload byte15 low bits only): per-tile fitted classes + directional
   preds (pattern.inc.c). kodak3 ext bits (payload byte15, hdr27):
   1 extra property models,
   2 WP18/19 tile preds, 4 regime-adapter pred20, 8 LMS2 correction,
   16 per-channel tilemap, 32 tilesz16, 64 stateful WP21 tile pred */
static MixCfg mix_default_cfg(void){
    MixCfg c={1,0,1,128,10,0,16,0xFFFF,1,0,0,1,0,0}; return c; }
static int mix_cfg_valid(const MixCfg*c){
    return c->xf>=0&&c->xf<=2&&c->pred>=0&&
           (c->pred<=17||(c->pred<=19&&(c->ext&2))||
            (c->pred==20&&(c->ext&4))||(c->pred==21&&(c->ext&64)))&&
           c->ext>=0&&c->ext<512&&
           (c->tilepred==0||c->tilepred==1)&&
           (c->mtf==64||c->mtf==128)&&
           (c->cache_bits==10||c->cache_bits==11)&&
           (c->copy==0||c->copy==1)&&c->lr>=12&&c->lr<=24&&
           c->mask>0&&c->mask<0x10000&&(c->apm==0||c->apm==1)&&
           c->adapt>=0&&c->adapt<=3&&(c->adapter==0||c->adapter==1)&&
           c->wsh>=0&&c->wsh<=4&&c->flags>=0&&c->flags<=65535; }
static int mix_enabled(void){
    const char *e=getenv("HP_MIXG");
    if(e) return atoi(e)!=0;
    e=getenv("HP_MERGE6");
    if(e&&atoi(e)!=0) return 1;
    const char *c=getenv("HP_CAND");
    return c&&strstr(c,"mixg")!=NULL; }
static MixCfg mix_cfg_env(int *present){
    MixCfg c=mix_default_cfg(); *present=0;
    const char *e=getenv("HP_MIXG_CFG");
    if(e){ int v[13],k=0; const char *p=e;
        while(k<13&&*p){ v[k++]=(int)strtol(p,(char**)&p,0);
                         if(*p==',') p++; }
        int *f[13]={&c.xf,&c.pred,&c.tilepred,&c.mtf,&c.cache_bits,
                    &c.copy,&c.lr,&c.mask,&c.apm,&c.adapt,&c.wsh,&c.flags,&c.ext};
        for(int i=0;i<k;i++) *f[i]=v[i];
        *present=1; }
    return c; }

/* stretch: logit Q8 of p=(i/256), i=0..256 (clamped p in [1/4096,
   1-1/4096]); squash: p12 of logit=(i-128)/16, i=0..256. */
static const int16_t mix_stretch_tab[257]={
-2129,-1419,-1240,-1135,-1061,-1002,-955,-914,-879,-848,-820,-794,
-771,-750,-730,-711,-693,-677,-661,-646,-632,-618,-605,-593,
-581,-569,-558,-547,-537,-527,-517,-507,-498,-489,-480,-472,
-463,-455,-447,-439,-432,-424,-417,-410,-403,-396,-389,-382,
-375,-369,-362,-356,-350,-344,-338,-332,-326,-320,-314,-309,
-303,-298,-292,-287,-281,-276,-271,-265,-260,-255,-250,-245,
-240,-235,-230,-226,-221,-216,-211,-207,-202,-197,-193,-188,
-183,-179,-174,-170,-166,-161,-157,-152,-148,-144,-139,-135,
-131,-127,-122,-118,-114,-110,-105,-101,-97,-93,-89,-85,
-81,-77,-72,-68,-64,-60,-56,-52,-48,-44,-40,-36,
-32,-28,-24,-20,-16,-12,-8,-4,0,4,8,12,
16,20,24,28,32,36,40,44,48,52,56,60,
64,68,72,77,81,85,89,93,97,101,105,110,
114,118,122,127,131,135,139,144,148,152,157,161,
166,170,174,179,183,188,193,197,202,207,211,216,
221,226,230,235,240,245,250,255,260,265,271,276,
281,287,292,298,303,309,314,320,326,332,338,344,
350,356,362,369,375,382,389,396,403,410,417,424,
432,439,447,455,463,472,480,489,498,507,517,527,
537,547,558,569,581,593,605,618,632,646,661,677,
693,711,730,750,771,794,820,848,879,914,955,1002,
1061,1135,1240,1419,2129};
static const uint16_t mix_squash_tab[257]={
1,1,2,2,2,2,2,2,2,2,3,3,
3,3,3,4,4,4,4,5,5,5,5,6,
6,7,7,7,8,8,9,10,10,11,11,12,
13,14,15,16,17,18,19,20,21,23,24,26,
27,29,31,33,35,37,40,42,45,48,51,54,
58,61,65,69,74,78,83,89,94,100,106,113,
120,128,136,144,153,162,172,183,194,206,219,232,
246,261,277,293,311,329,349,369,391,413,437,462,
488,516,545,575,606,639,674,710,747,786,827,869,
912,957,1004,1052,1102,1153,1205,1259,1314,1370,1428,1487,
1546,1607,1668,1731,1793,1857,1920,1984,2048,2112,2176,2239,
2303,2365,2428,2489,2550,2609,2668,2726,2782,2837,2891,2943,
2994,3044,3092,3139,3184,3227,3269,3310,3349,3386,3422,3457,
3490,3521,3551,3580,3608,3634,3659,3683,3705,3727,3747,3767,
3785,3803,3819,3835,3850,3864,3877,3890,3902,3913,3924,3934,
3943,3952,3960,3968,3976,3983,3990,3996,4002,4007,4013,4018,
4022,4027,4031,4035,4038,4042,4045,4048,4051,4054,4056,4059,
4061,4063,4065,4067,4069,4070,4072,4073,4075,4076,4077,4078,
4079,4080,4081,4082,4083,4084,4085,4085,4086,4086,4087,4088,
4088,4089,4089,4089,4090,4090,4091,4091,4091,4091,4092,4092,
4092,4092,4093,4093,4093,4093,4093,4094,4094,4094,4094,4094,
4094,4094,4094,4095,4095};
static int mix_stretch(int p12){ /* p12 in 0..4096 -> logit Q8 */
    int i=p12>>4; if(i>255)i=255;
    int f=p12&15;
    return mix_stretch_tab[i]+((mix_stretch_tab[i+1]-mix_stretch_tab[i])*f>>4); }
static int mix_squash(int logit){ /* logit Q8 -> p12 */
    int x=logit+2048; if(x<0)x=0; if(x>4095)x=4095;
    int i=x>>4, f=x&15;
    return mix_squash_tab[i]+(((int)mix_squash_tab[i+1]-mix_squash_tab[i])*f>>4); }

/* adaptive probability table */
typedef struct { uint16_t *p; uint8_t *n; int size,s0,smax; } MixTab;
static void mix_tab_init(MixTab*t,int size,int s0,int smax){
    t->size=size; t->s0=s0; t->smax=smax;
    t->p=malloc(sizeof(uint16_t)*(size?size:1));
    t->n=calloc(size?size:1,1);
    for(int i=0;i<size;i++) t->p[i]=2048; }
static void mix_tab_free(MixTab*t){ free(t->p); free(t->n); }
static void mix_tab_update(MixTab*t,int idx,int bit){
    int s=t->s0; uint8_t n=t->n[idx];
    if(n>=4)s++; if(n>=16)s++; if(n>=64)s++; if(n>=192)s++;
    if(s>t->smax)s=t->smax;
    int diff=(bit<<12)-(int)t->p[idx];
    int d=diff>=0?(diff+(1<<(s-1)))>>s:-((-diff+(1<<(s-1)))>>s);
    int p=(int)t->p[idx]+d;
    if(p<8)p=8; if(p>4088)p=4088;
    t->p[idx]=(uint16_t)p;
    if(n<255)t->n[idx]=n+1; }

#define MIX_NMODEL 23
#define MIX_NODEGRP 5
typedef struct {
    MixCfg cfg; int w,h;
    MixTab tab[MIX_NMODEL];
    int16_t *weights; /* [160][MIX_NMODEL] */
    MixTab apm;       /* [160][33] */
    int16_t bias[4*125];   /* CALIC-style bias, avg residual <<4 */
    int16_t lms_w[4*4*10]; /* LMS correction weights Q8 */
    int wp_err[4*8];       /* kodak3 stateful WP sub-pred err EMA <<4 */
    int run[4];            /* zero literal-residual run per ch */
    /* value sets (flags 128 joint pixel, 256 per-channel) */
    uint32_t *jset; uint8_t *jsz;      /* [32768][32] */
    int16_t *cset; uint8_t *csz;       /* [4][16384][32] */
    MixTab esc;            /* [4*8+8] decision bits */
    int resid_ema[4*8];    /* avg residual bits <<4 per ch x act */
    MixTab tok;       /* [28][8] */
    MixTab val;       /* [6][64] len-near,len-far,dy,dx,mtf,distcls-tree */
    MixTab cache;     /* [4][4096] prefix nodes */
    int ema[4];       /* local activity EMA, mag<<4 */
    long nbits;
} MixState;
static const int mix_w_prior[MIX_NMODEL]={16,64,48,56,48,48,32,56,56,24,32,40,56,40,32,56,48,40,40,40,48,48,16};
static int mix_pat_var(const MixCfg*c){ return (c->ext&128)?((c->flags>>13)&7):-1; }
static int mix_pat_splitw(const MixCfg*c){ int v=mix_pat_var(c);
    return 0; }
static int mix_pat_splitapm(const MixCfg*c){ int v=mix_pat_var(c);
    return v==6; }
static void mix_state_init(MixState*s,const MixCfg*c,int w,int h){
    memset(s,0,sizeof(*s)); s->cfg=*c; s->w=w; s->h=h;
    /* adapt profile: 0 default, 1 faster, 2 slower, 3 much faster */
    int da=c->adapt==1?-1:c->adapt==2?1:c->adapt==3?-2:0;
    /* model table sizes (see mix_model_keys) */
    static const int sizes[MIX_NMODEL]={
        4*5,            /* 0 bias ch x nodegrp */
        4*729*5,        /* 1 grad729 */
        4*125*64,       /* 2 coarse grad x node */
        4*8*4*64,       /* 3 activity x prevres x node */
        4*7*7*5,        /* 4 neighbor signed-res bk */
        4*16*64,        /* 5 prev-channel mag/sign x node */
        4*4*4*5,        /* 6 prevval x alpha */
        262144,         /* 7 hash exact neighbors */
        131072,         /* 8 hash neighbor residuals */
        4*7*5,          /* 9 token type */
        4*8*64,         /* 10 local activity EMA x node */
        4*16*64,        /* 11 neighbor-equality pattern x node */
        4*7*7*5,        /* 12 (W-pred)x(N-pred) signed bk */
        4*7*7*5,        /* 13 (NW-pred)x(NE-pred) signed bk */
        4*8*5,          /* 14 zero-residual run bk */
        262144,         /* 15 hash exact (W,N,prevval) */
        4*7*7*5,        /* 16 kodak3 prev-ch W/N residual pair */
        4*8*8*64,       /* 17 kodak3 pred level x act x node */
        4*3*8*64,       /* 18 kodak3 direction x gradmag x node */
        4*7*7*5,        /* 19 kodak3 WW/NN residual pair */
        4*16*8*5,       /* 20 kodak3 prev-resid fine x act */
        262144,         /* 21 kodak3 hash (W,N,prevresid,grad) */
        4*256*5};       /* 22 pattern pat256 x nodegrp (ext128 var3) */
    static const int s0s[MIX_NMODEL]={3,4,4,4,4,4,3,3,3,3,4,4,4,4,3,3,4,4,4,4,4,3,5};
    static const int smaxs[MIX_NMODEL]={7,7,7,7,6,7,6,5,5,6,7,7,6,6,6,5,6,7,7,6,6,5,7};
    for(int i=0;i<MIX_NMODEL;i++){
        int s0=s0s[i]+da; if(s0<2)s0=2;
        int sm=smaxs[i]+da; if(sm<s0)sm=s0;
        int sz=sizes[i];
        { int pv=mix_pat_var(c);
          if(i==11&&pv>=0&&pv!=3) sz=4*256*64;
          if(i==14&&(pv==4||pv==1)) sz=4*16*5;
          if(i==11&&(pv==7||pv==1)){ s0=3; sm=6; }
          if(i==11&&pv==0){ s0=2; sm=5; } }
        if((c->flags&64)&&(i==7||i==8||i==15||i==21)){
            sz=(i==8)?524288:1048576; s0=2; sm=4; }
        mix_tab_init(&s->tab[i],sz,s0,sm); }
    { int nw=mix_pat_splitw(c)?160*16:160;
    s->weights=malloc(sizeof(int16_t)*nw*MIX_NMODEL);
    for(int i=0;i<nw;i++) for(int j=0;j<MIX_NMODEL;j++){
        int pr=mix_w_prior[j];
        if(j>=16&&(c->flags&2048)) pr=0;
        else if(j>=16&&(c->flags&4096)) pr>>=3;
        s->weights[i*MIX_NMODEL+j]=(int16_t)(pr>>c->wsh); } }
    { int na=mix_pat_splitapm(c)?160*16:160;
    mix_tab_init(&s->apm,na*33,5,7);
    for(int i=0;i<na;i++) for(int j=0;j<33;j++)
        s->apm.p[i*33+j]=(uint16_t)mix_squash((j-16)*128); }
    mix_tab_init(&s->tok,28*8,2,5);
    mix_tab_init(&s->val,8*64,2,5);
    mix_tab_init(&s->esc,40,2,5);
    for(int i=0;i<32;i++) s->resid_ema[i]=64;
    if(c->flags&128){ s->jset=calloc((size_t)32768*32,4);
                       s->jsz=calloc(32768,1); }
    if(c->flags&256){ s->cset=calloc((size_t)4*16384*32,2);
                       s->csz=calloc((size_t)4*16384,1); }
    mix_tab_init(&s->cache,4*4096,2,5);
    for(int i=0;i<4;i++) s->ema[i]=16;
    for(int i=0;i<32;i++) s->wp_err[i]=16<<4; }
static void mix_state_free(MixState*s){
    for(int i=0;i<MIX_NMODEL;i++) mix_tab_free(&s->tab[i]);
    free(s->weights);
    mix_tab_free(&s->apm); mix_tab_free(&s->tok);
    mix_tab_free(&s->val); mix_tab_free(&s->cache);
    mix_tab_free(&s->esc); free(s->jset); free(s->jsz);
    free(s->cset); free(s->csz); }

/* per-residual context (causal, decoder-computable) */
typedef struct {
    int ch,node,nodegrp,prefix,tok;
    int grad,coarse,act,prevres,prevch,prevval,alpha_bk;
    int ews,ens,eqpat,local;
    int ap,bp,cp,dp,runbk,pred,sign,feat[10];
    int pcw,pcn,lvl,dir,magbk,rww,rnn,prevfine;
    int pat,pat16,patvar; /* pattern-ctx (ext128) */
    uint32_t hash1,hash2,hash3,hash4; int big_hash;
} MixCtx;
static int mix_bk8(int e){ return e==0?0:e==1?1:e<=3?2:e<=7?3:e<=15?4:
                                  e<=31?5:e<=63?6:7; }
static int mix_bk4(int e){ return e==0?0:e<=2?1:e<=8?2:3; }
static int mix_sbk7(int r){ /* signed residual bucket -3..3 -> 0..6 */
    int m=r<0?-r:r; int b=m==0?0:m<=2?1:m<=8?2:3;
    return r<0?3-b:3+b; }
static uint32_t mix_hash32(uint32_t x){
    x*=0x9E3779B1u; x^=x>>13; x*=0xC2B2AE35u; x^=x>>16; return x; }
static void mix_model_keys(const MixCtx*c,int keys[MIX_NMODEL]){
    int ch=c->ch, ng=c->nodegrp, nd=c->node;
    keys[0]=ch*5+ng;
    keys[1]=(ch*729+c->grad)*5+ng;
    keys[2]=(ch*125+c->coarse)*64+nd;
    keys[3]=((ch*8+c->act)*4+c->prevres)*64+nd;
    keys[4]=((ch*7+c->ews)*7+c->ens)*5+ng;
    keys[5]=(ch*16+c->prevch)*64+nd;
    keys[6]=((ch*4+c->prevval)*4+c->alpha_bk)*5+ng;
    keys[7]=(int)((c->hash1^(uint32_t)(ng*0x9E3779B1u)^(uint32_t)(c->prefix*0x85EBCA6Bu))&(c->big_hash?1048575u:262143u));
    keys[8]=(int)((c->hash2^(uint32_t)(ng*0xC2B2AE35u)^(uint32_t)(c->prefix*0x27D4EB2Fu))&(c->big_hash?524287u:131071u));
    keys[9]=(ch*7+c->tok)*5+ng;
    keys[10]=(ch*8+c->local)*64+nd;
    keys[11]=(c->patvar>=0&&c->patvar!=3)
             ?(ch*256+c->pat)*64+nd:(ch*16+c->eqpat)*64+nd;
    keys[12]=((ch*7+c->ap)*7+c->bp)*5+ng;
    keys[13]=((ch*7+c->cp)*7+c->dp)*5+ng;
    keys[14]=(c->patvar==4||c->patvar==1)?((ch*16+c->pat16)*5+ng):(ch*8+c->runbk)*5+ng;
    keys[15]=(int)((c->hash3^(uint32_t)(ng*0x9E3779B1u)^(uint32_t)(c->prefix*0x85EBCA6Bu))&(c->big_hash?1048575u:262143u));
    keys[16]=((ch*7+c->pcw)*7+c->pcn)*5+ng;
    keys[17]=((ch*8+c->lvl)*8+c->act)*64+nd;
    keys[18]=((ch*3+c->dir)*8+c->magbk)*64+nd;
    keys[19]=((ch*7+c->rww)*7+c->rnn)*5+ng;
    keys[20]=((ch*16+c->prevfine)*8+c->act)*5+ng;
    keys[21]=(int)((c->hash4^(uint32_t)(ng*0xC2B2AE35u)^(uint32_t)(c->prefix*0x27D4EB2Fu))&(c->big_hash?1048575u:262143u));
    keys[22]=((ch*256+c->pat)*5+ng); }

/* arithmetic bit with explicit p12 (no adaptation here) */
static void mix_enc_bit(Enc*e,int p,int bit){
    if(p<1)p=1; if(p>4095)p=4095;
    uint32_t bound=(e->range>>12)*(uint32_t)p;
    if(bit){ e->low+=e->range-bound; e->range=bound; }
    else e->range-=bound;
    while(e->range<0x1000000u){ e->range<<=8; enc_shift(e); } }
static int mix_dec_bit(Dec*d,int p){
    if(p<1)p=1; if(p>4095)p=4095;
    uint32_t bound=(d->range>>12)*(uint32_t)p;
    int bit;
    if(d->code>=d->range-bound){ bit=1; d->code-=d->range-bound;
                                 d->range=bound; }
    else { bit=0; d->range-=bound; }
    while(d->range<0x1000000u){ d->range<<=8;
        d->code=(d->code<<8)|dec_byte(d); }
    return bit; }

/* one mixed bit; enc!=NULL encodes *bit, else decodes into *bit.
   cost (encoder only, may be NULL) accumulates -log2(p_bit). */
static void mix_bit(MixState*s,const MixCtx*c,Enc*enc,Dec*dec,
                    int *bit,double *cost){
    int keys[MIX_NMODEL]; mix_model_keys(c,keys);
    int logits[MIX_NMODEL];
    int wctx=(s->cfg.flags&16)?(c->ch*5+c->nodegrp)*8+c->act
                             :(c->ch*5+c->nodegrp)*4+(c->act>3?3:c->act);
    int patv=c->patvar==4?(c->pat16&7):c->patvar==7?(c->pat16&3):c->pat16;
    int wctxw=mix_pat_splitw(&s->cfg)?wctx*16+patv:wctx;
    int wctxa=mix_pat_splitapm(&s->cfg)?wctx*16+patv:wctx;
    int16_t *W=&s->weights[wctxw*MIX_NMODEL];
    int sum=0;
    for(int i=0;i<MIX_NMODEL;i++){
        if(i<16?!(s->cfg.mask&(1<<i)):i<22?!(s->cfg.ext&1)
           :!(c->patvar==3||c->patvar==5)){ logits[i]=0; continue; }
        logits[i]=mix_stretch(s->tab[i].p[keys[i]]);
        sum+=W[i]*logits[i]; }
    int logit=sum>>8;
    int p_mix=mix_squash(logit);
    int p=p_mix;
    int apm_idx=0, apm_frac=0;
    if(s->cfg.apm){
        int x=logit+2048; if(x<0)x=0; if(x>4095)x=4095;
        apm_idx=x>>7; if(apm_idx>31)apm_idx=31; apm_frac=x&127;
        int p0=s->apm.p[wctxa*33+apm_idx];
        int p1=s->apm.p[wctxa*33+apm_idx+1];
        p=p0+(((p1-p0)*apm_frac)>>7); }
    if(enc){ mix_enc_bit(enc,p,*bit);
        if(cost){ double pb=(*bit?p:4096-p)/4096.0;
                  *cost+=-log2(pb<1e-9?1e-9:pb); } }
    else *bit=mix_dec_bit(dec,p);
    s->nbits++;
    int err=(*bit<<12)-p_mix;
    for(int i=0;i<MIX_NMODEL;i++){
        if(i<16?!(s->cfg.mask&(1<<i)):i<22?!(s->cfg.ext&1)
           :!(c->patvar==3||c->patvar==5)) continue;
        int dw=(int)(((int64_t)err*logits[i])>>s->cfg.lr);
        int w=W[i]+dw;
        if(w<-512)w=-512; if(w>1024)w=1024;
        W[i]=(int16_t)w;
        mix_tab_update(&s->tab[i],keys[i],*bit); }
    if(s->cfg.apm){
        mix_tab_update(&s->apm,wctxa*33+apm_idx,*bit);
        mix_tab_update(&s->apm,wctxa*33+apm_idx+1,*bit); } }

/* adaptive-table bit (token symbols) */
static void mix_at_bit(MixState*s,MixTab*t,int idx,Enc*enc,Dec*dec,
                       int *bit,double *cost){
    int p=t->p[idx];
    if(enc){ mix_enc_bit(enc,p,*bit);
        if(cost){ double pb=(*bit?p:4096-p)/4096.0;
                  *cost+=-log2(pb<1e-9?1e-9:pb); } }
    else *bit=mix_dec_bit(dec,p);
    s->nbits++;
    mix_tab_update(t,idx,*bit); }

/* residual: nonzero / sign / exponent-unary / mantissa.
   Returns 0 ok, 1 invalid (decode). */
static int mix_residual(MixState*s,MixCtx*c,Enc*enc,Dec*dec,int *r,
                        double *cost){
    if(s->cfg.flags&8){ /* hybrid-token tree + predicted extra bits */
        c->prefix=1;
        int m=enc?(*r>=0?2**r:-2**r-1):0;
        int t=0,nb=0,e=0; uint32_t extra=0;
        if(enc){ if(m<4)t=m;
            else { while((1<<(e+1))<=m)e++; nb=e-2;
                   extra=m&((1u<<nb)-1); t=4+(e-2)*4+((m>>nb)&3); } }
        int lo=0,hi=64;
        for(int pos=0;hi-lo>1;pos++){
            int mid=(lo+hi)/2;
            int bit=enc?(t>=mid):0;
            c->node=pos; c->nodegrp=pos<4?pos:4;
            mix_bit(s,c,enc,dec,&bit,cost);
            c->prefix=(c->prefix<<1)|bit;
            if(bit)lo=mid; else hi=mid; }
        if(!enc){ t=lo;
            if(t>=4){ e=2+(t-4)/4; nb=e-2; } }
        for(int pos=0,j=nb-1;j>=0;j--,pos++){
            int bit=enc?((extra>>j)&1):0;
            c->node=16+(e<<2)+(pos<3?pos:3);
            c->nodegrp=pos<2?3:4;
            mix_bit(s,c,enc,dec,&bit,cost);
            c->prefix=(c->prefix<<1)|bit;
            if(!enc&&bit) extra|=1u<<j; }
        if(!enc){
            if(t<4)m=t;
            else m=(int)(((4+((t-4)&3))<<nb)|extra);
            if(m>2047) return 1;
            *r=(m%2==0)?m/2:-(m/2)-1; }
        return 0; }
    c->prefix=1;
    c->node=0; c->nodegrp=0;
    int bit=enc?(*r!=0):0;
    mix_bit(s,c,enc,dec,&bit,cost);
    c->prefix=(c->prefix<<1)|bit;
    if(!bit){ if(!enc)*r=0; return 0; }
    c->node=1; c->nodegrp=1;
    bit=enc?(*r>0):0;
    mix_bit(s,c,enc,dec,&bit,cost);
    c->prefix=(c->prefix<<1)|bit;
    int sign=bit?1:-1;
    int mag=enc?(*r<0?-*r:*r):0;
    int e=0;
    if(enc){ while((1<<(e+1))<=mag) e++; }
    for(int k=1;k<=9;k++){
        c->node=1+k; c->nodegrp=2;
        bit=enc?(e>=k):0;
        mix_bit(s,c,enc,dec,&bit,cost);
        c->prefix=(c->prefix<<1)|bit;
        if(!enc){ if(bit)e=k; else break; }
        else if(e<k) break; }
    if(!enc) mag=1<<e;
    for(int pos=0,j=e-1;j>=0;j--,pos++){
        c->node=16+(e<<2)+(pos<3?pos:3);
        c->nodegrp=pos<2?3:4;
        bit=enc?((mag>>j)&1):0;
        mix_bit(s,c,enc,dec,&bit,cost);
        c->prefix=(c->prefix<<1)|bit;
        if(!enc&&bit) mag|=1<<j; }
    if(!enc){ if(mag>1023) return 1; *r=sign*mag; }
    return 0; }

/* non-negative value via nonzero/exponent/mantissa on class table */
static int mix_value(MixState*s,int cls,Enc*enc,Dec*dec,int *v,
                     double *cost){
    MixTab*t=&s->val; int base=cls*64;
    int bit=enc?(*v!=0):0;
    mix_at_bit(s,t,base+0,enc,dec,&bit,cost);
    if(!bit){ if(!enc)*v=0; return 0; }
    int e=0;
    if(enc){ while((1<<(e+1))<=*v) e++; }
    for(int k=1;k<=20;k++){
        bit=enc?(e>=k):0;
        mix_at_bit(s,t,base+1+(k<20?k:20),enc,dec,&bit,cost);
        if(!enc){ if(bit)e=k; else break; }
        else if(e<k) break; }
    if(e>24) return 1;
    int val=enc?*v:(1<<e);
    for(int pos=0,j=e-1;j>=0;j--,pos++){
        bit=enc?((val>>j)&1):0;
        mix_at_bit(s,t,base+24+(pos<20?pos:20)+(e>8?16:0),enc,dec,&bit,cost);
        if(!enc&&bit) val|=1<<j; }
    if(!enc)*v=val;
    return 0; }

/* context for one channel of one pixel. planes = decoded-so-far
   (encoder: full planes, only causal entries read). prev_r = coded
   residual of previous channel this pixel (0 for ch0). tok = token
   type carrying this residual. pred_at via globals g_tilemap/g_pred
   set by caller to cfg values. */
static int mix_pred_at(const MixCfg*c,int w,int x,int y,int ch){
    if(c->tilepred&&g_tilemap){
        int tw=(w+TILEP-1)/TILEP;
        int t=(y/TILEP)*tw+(x/TILEP);
        return g_tilemap[(c->ext&16)?t*4+ch:t]; }
    (void)ch; return c->pred; }
static int mix_med_res_mag(int16_t**planes,int w,size_t i,int ch){
    int x=(int)(i%w), y=(int)(i/w);
    int16_t *pl=planes[ch];
    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, cc=(x&&y)?pl[i-w-1]:0;
    int r=pl[i]-med(a,b,cc);
    return r<0?-r:r; }
static int mix_weighted_pred(int16_t**planes,int w,int h,size_t i,int ch,
                             int a,int b,int cc,int d){
    int x=(int)(i%w), y=(int)(i/w); (void)h;
    int vals[4]={a,b,cc,d};
    size_t pos[4]={x?i-1:i,y?i-(size_t)w:i,(x&&y)?i-(size_t)w-1:i,
                   (y&&x+1<w)?i-(size_t)w+1:i};
    long num=0,den=0;
    for(int k=0;k<4;k++){
        int err=(k==0&&!x)||(k==1&&!y)||(k==2&&!(x&&y))||(k==3&&(!y||x+1>=w))
                ?64:mix_med_res_mag(planes,w,pos[k],ch);
        int wgt=1024/(err+8);
        num+=(long)wgt*vals[k]; den+=wgt; }
    return (int)(num/den); }
static const int mix_wp21_subs[8]={0,16,1,2,4,6,7,5};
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
    if(pid>=22) return pb_predict(pid,ch,planes,planes[ch],w,h,x,y);
    if(pid==21&&s) return mix_wp21_pred(s,ch,a,b,cc,d,e2,f2);
    if(pid==18||pid==19) return predict_at(pid,ch,planes[ch],w,x,y);
    return predict_var_ch(pid,ch,a,b,cc,d,e2,f2); }
static int mix_lit_residual_s(MixState*s,const MixCfg*c,int16_t**planes,int w,int h,
                            size_t i,int ch,int *sign_out){
    int x=(int)(i%w), y=(int)(i/w);
    int16_t *pl=planes[ch];
    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, cc=(x&&y)?pl[i-w-1]:0,
        d=(y&&x+1<w)?pl[i-w+1]:b;
    int sign; context_of(a,b,cc,d,&sign);
    int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
    int pred=mix_pred_val(s,c,planes,w,h,i,ch,a,b,cc,d,e2,f2);
    if(sign_out)*sign_out=sign;
    (void)h;
    return (pl[i]-pred)*sign; }
static int mix_lit_residual(const MixCfg*c,int16_t**planes,int w,int h,
                            size_t i,int ch,int *sign_out){
    return mix_lit_residual_s(NULL,c,planes,w,h,i,ch,sign_out); }
static void mix_ctx_fill(MixState*s,int16_t**planes,int w,int h,size_t i,
                         int ch,int prev_r,int tok,MixCtx*c){
    const MixCfg*cfg=&s->cfg;
    int x=(int)(i%w), y=(int)(i/w);
    int16_t *pl=planes[ch];
    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, cc=(x&&y)?pl[i-w-1]:0,
        d=(y&&x+1<w)?pl[i-w+1]:b;
    int sign,grad=context_of(a,b,cc,d,&sign);
    int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
    int pred=mix_pred_val(s,cfg,planes,w,h,i,ch,a,b,cc,d,e2,f2);
    c->pred=pred; c->sign=sign;
    /* neighbor literal residuals (causal) */
    int rw=x?mix_lit_residual_s(s,cfg,planes,w,h,i-1,ch,NULL):0;
    int rn=y?mix_lit_residual_s(s,cfg,planes,w,h,i-w,ch,NULL):0;
    int rnw=(x&&y)?mix_lit_residual_s(s,cfg,planes,w,h,i-w-1,ch,NULL):rn;
    int rne=(y&&x+1<w)?mix_lit_residual_s(s,cfg,planes,w,h,i-w+1,ch,NULL):rn;
    int mx=rw<0?-rw:rw, t;
    t=rn<0?-rn:rn; if(t>mx)mx=t;
    t=rnw<0?-rnw:rnw; if(t>mx)mx=t;
    t=rne<0?-rne:rne; if(t>mx)mx=t;
    /* coarse gradient: q1,q2,q3 clipped to -2..2 (sign-canonical) */
    int q1=quant_grad(d-b),q2=quant_grad(b-cc),q3=quant_grad(cc-a);
    int first=q1?q1:(q2?q2:q3);
    if(first<0){q1=-q1;q2=-q2;q3=-q3;}
    if(q1>2)q1=2; if(q1<-2)q1=-2;
    if(q2>2)q2=2; if(q2<-2)q2=-2;
    if(q3>2)q3=2; if(q3<-2)q3=-2;
    c->ch=ch; c->tok=tok; c->grad=grad;
    c->big_hash=(cfg->flags&64)?1:0;
    c->coarse=((q1+2)*5+(q2+2))*5+(q3+2);
    c->act=mix_bk8(mx);
    c->prevres=mix_bk4(ch?(prev_r<0?-prev_r:prev_r):(rw<0?-rw:rw));
    int pm=ch?(prev_r<0?-prev_r:prev_r):(x?planes[0][i-1]:0);
    c->prevch=mix_bk8(pm)*2+(ch?(prev_r>0):0);
    int pv=ch==0?(x?planes[0][i-1]:0):planes[ch-1][i];
    c->prevval=gctx_prevval_bk(ch,pv,cfg->xf);
    int av=ch==0?(x?planes[0][i-1]:0):planes[0][i];
    c->alpha_bk=av==0?0:av==255?3:(av<128?1:2);
    c->ews=mix_sbk7(rw); c->ens=mix_sbk7(rn);
    c->eqpat=(pred==a?1:0)|(pred==b?2:0)|(pred==cc?4:0)|(pred==d?8:0);
    c->local=mix_bk8(s->ema[ch]>>4);
    c->ap=mix_sbk7((a-pred)*sign); c->bp=mix_sbk7((b-pred)*sign);
    c->cp=mix_sbk7((cc-pred)*sign); c->dp=mix_sbk7((d-pred)*sign);
    c->runbk=mix_bk8(s->run[ch]);
    uint32_t h3=(uint32_t)(a+512)*0x9E3779B1u^(uint32_t)(b+512)*0x85EBCA6Bu
               ^(uint32_t)(pv+512)*0xC2B2AE35u^(uint32_t)(ch*0x165667B1u);
    c->hash3=mix_hash32(h3);
    uint32_t h1=(uint32_t)(a+512)*0x9E3779B1u^(uint32_t)(b+512)*0x85EBCA6Bu
               ^(uint32_t)(cc+512)*0xC2B2AE35u^(uint32_t)(d+512)*0x27D4EB2Fu
               ^(uint32_t)(ch*0x165667B1u)^(uint32_t)(pred+512)*0xD3A2646Cu;
    c->hash1=mix_hash32(h1);
    uint32_t h2=(uint32_t)(rw+512)*0x9E3779B1u^(uint32_t)(rn+512)*0x85EBCA6Bu
               ^(uint32_t)(prev_r+512)*0xC2B2AE35u
               ^(uint32_t)(ch*0x165667B1u)^(uint32_t)(grad*0x27D4EB2Fu);
    c->hash2=mix_hash32(h2);
    { int pcg=ch?(planes[ch-1][i]-(x?planes[ch-1][i-1]:planes[ch-1][i]))*sign:0;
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
      c->hash4=mix_hash32(h4); }
    c->pat=0; c->pat16=0; c->patvar=mix_pat_var(cfg);
    if(c->patvar>=0){
        int b0=rw>0,b1=rn>0,b4=(a-f2)*sign>0,b5=(b-e2)*sign>0;
        c->pat=b0|(b1<<1)|((rnw>0)<<2)|((rne>0)<<3)|(b4<<4)|(b5<<5)
              |(((a-b)*sign>0)<<6)
              |((ch?(prev_r>0):((d-a)*sign>0))<<7);
        c->pat16=b0|(b1<<1)|(b4<<2)|(b5<<3);
    }
    c->node=0; c->nodegrp=0; c->prefix=1; }
static int mix_corr(MixState*s,const MixCtx*c){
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
        corr+=sum>>8; } }
    if(corr>48)corr=48; if(corr<-48)corr=-48;
    return corr; }
static void mix_corr_update(MixState*s,const MixCtx*c,int resid_pd,int corr){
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
    if(s->cfg.flags&1){
        int16_t*b=&s->bias[c->ch*125+c->coarse];
        *b=(int16_t)(*b+(((resid_pd*16)-*b)>>5)); }
    if(s->cfg.flags&2){
        int act4=c->act>3?3:c->act;
        int16_t*w=&s->lms_w[(c->ch*4+act4)*10];
        int err=resid_pd-corr;
        for(int k=0;k<6;k++){
            int v=w[k]+((err*c->feat[k])>>11);
            if(v>512)v=512; if(v<-512)v=-512;
            w[k]=(int16_t)v; } } }
static uint32_t mix_jbucket(uint32_t wpx,uint32_t npx){
    return mix_hash32(wpx*0x9E3779B1u^npx*0x85EBCA6Bu)&32767u; }
static int mix_cbucket(const MixState*s,int16_t**planes,int w,size_t i,int ch){
    int x=(int)(i%w), y=(int)(i/w);
    int a=x?planes[ch][i-1]:0, b=y?planes[ch][i-w]:0;
    int pv=ch?planes[ch-1][i]:(x?planes[0][i-1]:0);
    int km=(s->cfg.flags>>10)&3;
    uint32_t hh;
    if(km==1) hh=(uint32_t)(pv+512)*0x9E3779B1u^(uint32_t)(ch*0x165667B1u);
    else if(km==2) hh=(uint32_t)(a+512)*0x9E3779B1u^(uint32_t)(b+512)*0x85EBCA6Bu
                     ^(uint32_t)(pv+512)*0xC2B2AE35u^(uint32_t)(ch*0x165667B1u);
    else if(km==3) hh=(uint32_t)(b+512)*0x9E3779B1u^(uint32_t)(ch*0x165667B1u);
    else hh=(uint32_t)(a+512)*0x9E3779B1u^(uint32_t)(b+512)*0x85EBCA6Bu
           ^(uint32_t)(ch*0x165667B1u);
    return (int)(mix_hash32(hh)&16383u); }
static void mix_joint_update(MixState*s,uint32_t wpx,uint32_t npx,
                             uint32_t pxval);
static void mix_ema_update(MixState*s,int16_t**planes,int w,int h,size_t i,
                           const uint32_t*pxarr){
    for(int ch=0;ch<NCH;ch++){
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
                *E+=((err<<4)-*E)>>4; } } }
    if(s->jset){
        int x=(int)(i%w), y=(int)(i/w);
        mix_joint_update(s,x?pxarr[i-1]:0,y?pxarr[i-w]:0,pxarr[i]); }
    if(s->cset) for(int ch=0;ch<NCH;ch++){
        int bk=mix_cbucket(s,planes,w,i,ch);
        int16_t *set=&s->cset[((size_t)ch*16384+bk)*32];
        uint8_t *sz=&s->csz[(size_t)ch*16384+bk];
        int16_t v=planes[ch][i]; int idx=-1;
        for(int j=0;j<*sz;j++) if(set[j]==v){ idx=j; break; }
        if(idx>=0){ memmove(&set[1],&set[0],sizeof(int16_t)*idx);
                    set[0]=v; }
        else { int mv=*sz<32?*sz:31;
               memmove(&set[1],&set[0],sizeof(int16_t)*mv);
               set[0]=v; if(*sz<32)(*sz)++; } }
    (void)pxarr; }
static void mix_joint_update(MixState*s,uint32_t wpx,uint32_t npx,
                             uint32_t pxval){
    if(!s->jset) return;
    uint32_t bk=mix_jbucket(wpx,npx);
    uint32_t *set=&s->jset[(size_t)bk*32];
    uint8_t *sz=&s->jsz[bk];
    int idx=-1;
    for(int j=0;j<*sz;j++) if(set[j]==pxval){ idx=j; break; }
    if(idx>=0){ memmove(&set[1],&set[0],sizeof(uint32_t)*idx);
                set[0]=pxval; }
    else { int mv=*sz<32?*sz:31;
           memmove(&set[1],&set[0],sizeof(uint32_t)*mv);
           set[0]=pxval; if(*sz<32)(*sz)++; } }

/* token-type unary tree: 2,0,1,3,4,5,6 */
static const int mix_tok_order[7]={2,0,1,3,4,5,6};
static void mix_toktype(MixState*s,int prev_tok,int gb,Enc*enc,Dec*dec,
                        int *tok,double *cost){
    int base=(prev_tok*4+gb)*8;
    for(int k=0;k<6;k++){
        int bit=enc?(*tok==mix_tok_order[k]):0;
        mix_at_bit(s,&s->tok,base+k,enc,dec,&bit,cost);
        if(bit){ if(!enc)*tok=mix_tok_order[k]; return; } }
    if(!enc)*tok=6; }

/* encode events (from g_parse) with the mixer. lit_cost_out (n floats,
   may be NULL) receives per-pixel residual bit cost for literal/copy/
   sym pixels, -1 elsewhere. Returns payload (cfg+tilemap+adapter+
   stream), caller frees. */
static size_t g_mix_limit=0; /* timeoutfix: 0=off */
static int g_mix_aborted=0;
static uint8_t *mix_encode_events(GPrep*g,GEvent*ev,size_t nev,
                                  const MixCfg*cfg,size_t*out_len,
                                  float*lit_cost_out,GCosts*gc_assumed,
                                  double tok_delta[7],long tok_cnt[7]){
    int w=g->w,h=g->h; size_t n=g->n;
    MixState s; mix_state_init(&s,cfg,w,h);
    Enc e={0}; e.range=0xFFFFFFFFu; e.cache=0; e.cache_len=1;
    if(lit_cost_out) for(size_t i=0;i<n;i++) lit_cost_out[i]=-1;
    int pt=2; size_t pos=0;
    size_t proj_next=n/16;
    for(size_t ei=0;ei<nev;ei++){
        if(g_mix_limit&&pos>=proj_next){
            proj_next+=n/16;
            if(hp_proj_abort(e.out_len,pos,n,g_mix_limit)){
                g_mix_aborted=1;
                mix_state_free(&s); free(e.out);
                *out_len=0; return NULL; } }
        GEvent*E=&ev[ei];
        int tok=E->type;
        double oc=0;
        double assumed=gc_assumed?gc_assumed->tok[pt*4+g->gb[pos]][tok]:0;
        mix_toktype(&s,pt,g->gb[pos],&e,NULL,&tok,&oc);
        if(E->type==0||E->type==4){
            int cls=g_dist_class(E->dist,w);
            int didx=(cfg->flags&512)?lm_dict_idx(E->dist):-1;
            int far=cls==10&&didx<0;
            if(gc_assumed) assumed+=gc_assumed->distcls[cls]
                +hyb_cost(far?gc_assumed->len_far:gc_assumed->len_near,
                          gc_assumed->a_len,E->len-1);
            if(cfg->flags&512){
                int kind=didx>=0?2:(far?1:0);
                int b0=kind!=0;
                mix_at_bit(&s,&s.val,5*64+0,&e,NULL,&b0,&oc);
                if(b0){ int b1=kind==2;
                    mix_at_bit(&s,&s.val,5*64+16,&e,NULL,&b1,&oc);
                    if(b1){ int node=1;
                        for(int b=3;b>=0;b--){ int bit=(didx>>b)&1;
                            mix_at_bit(&s,&s.val,6*64+node,&e,NULL,&bit,&oc);
                            node=node*2+bit; } } }
                else { int node=1;
                    for(int b=3;b>=0;b--){ int bit=(cls>>b)&1;
                        mix_at_bit(&s,&s.val,5*64+node,&e,NULL,&bit,&oc);
                        node=node*2+bit; } }
            } else {
            mix_at_bit(&s,&s.val,5*64+0,&e,NULL,&far,&oc);
            if(!far){ int node=1;
                for(int b=3;b>=0;b--){ int bit=(cls>>b)&1;
                    mix_at_bit(&s,&s.val,5*64+node,&e,NULL,&bit,&oc);
                    node=node*2+bit; } }
            }
            int lv=E->len-1;
            mix_value(&s,far?1:0,&e,NULL,&lv,&oc);
            if(far){
                int dy=E->dist/w, dx=E->dist%w;
                if(dx>w/2){ dx-=w; dy+=1; }
                int zz=dx>=0?dx*2:-dx*2-1;
                if(gc_assumed) assumed+=hyb_cost(gc_assumed->distdy,
                        gc_assumed->a_dy,dy)
                    +hyb_cost(gc_assumed->distdx,gc_assumed->a_dx,zz);
                mix_value(&s,2,&e,NULL,&dy,&oc);
                mix_value(&s,3,&e,NULL,&zz,&oc); }
            if(E->type==4){
                int delta[4]={0,0,0,0};
                if(cfg->flags&1024) for(int ch=0;ch<NCH;ch++)
                    delta[ch]=g->planes[ch][pos]-g->planes[ch][pos-E->dist];
                for(int k=0;k<E->len;k++){
                    size_t i=pos+k; double pc=0; int prev_r=0;
                    if((cfg->flags&1024)&&k>0){
                        if(lit_cost_out) lit_cost_out[i]=-2.0f;
                        mix_ema_update(&s,g->planes,w,h,i,g->px);
                        continue; }
                    for(int ch=0;ch<NCH;ch++){
                        int sign; mix_lit_residual_s(&s,cfg,g->planes,w,h,i,ch,&sign);
                        int base=g->planes[ch][i-E->dist]+(k?delta[ch]:0);
                        int r=(g->planes[ch][i]-base)*sign;
                        MixCtx c; mix_ctx_fill(&s,g->planes,w,h,i,ch,prev_r,4,&c);
                        mix_residual(&s,&c,&e,NULL,&r,&pc);
                        prev_r=r; }
                    if(lit_cost_out) lit_cost_out[i]=g_lm?-2.0f:(float)pc;
                    mix_ema_update(&s,g->planes,w,h,i,g->px); } }
            else for(int k=0;k<E->len;k++)
                mix_ema_update(&s,g->planes,w,h,pos+k,g->px);
            pos+=E->len;
        } else if(E->type==1){
            if(gc_assumed) assumed+=gc_assumed->cacheidx[E->cidx];
            int node=1;
            for(int b=cfg->cache_bits-1;b>=0;b--){
                int bit=(E->cidx>>b)&1;
                mix_at_bit(&s,&s.cache,g->gb[pos]*4096+node,&e,NULL,&bit,&oc);
                node=node*2+bit; }
            mix_ema_update(&s,g->planes,w,h,pos,g->px);
            pos++;
        } else if(E->type==3){
            int v=E->cidx;
            if(gc_assumed) assumed+=gc_assumed->mtfidx[v];
            mix_value(&s,4,&e,NULL,&v,&oc);
            mix_ema_update(&s,g->planes,w,h,pos,g->px);
            pos++;
        } else if(E->type==5||E->type==6){
            int lv=E->len-1;
            if(gc_assumed) assumed+=hyb_cost(gc_assumed->len_near,
                                             gc_assumed->a_len,lv);
            mix_value(&s,0,&e,NULL,&lv,&oc);
            int kk=E->type-5;
            for(int j=0;j<E->len;j++){
                size_t i=pos+j; double pc=0; int prev_r=0;
                for(int ch=0;ch<NCH;ch++){
                    int sign; mix_lit_residual_s(&s,cfg,g->planes,w,h,i,ch,&sign);
                    int mm=g->m_sym[(i*2+kk)*4+ch];
                    int res=(mm%2==0)?mm/2:-(mm/2)-1;
                    int r=res*sign;
                    MixCtx c; mix_ctx_fill(&s,g->planes,w,h,i,ch,prev_r,E->type,&c);
                    mix_residual(&s,&c,&e,NULL,&r,&pc);
                    prev_r=r; }
                if(lit_cost_out) lit_cost_out[i]=g_lm?-2.0f:(float)pc;
                mix_ema_update(&s,g->planes,w,h,i,g->px); }
            pos+=E->len;
        } else { /* literal */
            size_t i=pos; double pc=0; int prev_r=0; int joint_done=0;
            if(cfg->flags&128){
                int x=(int)(i%w), y=(int)(i/w);
                uint32_t bk=mix_jbucket(x?g->px[i-1]:0,y?g->px[i-w]:0);
                int idx=-1;
                for(int j=0;j<s.jsz[bk];j++)
                    if(s.jset[(size_t)bk*32+j]==g->px[i]){ idx=j; break; }
                double est=0;
                for(int ch=0;ch<NCH;ch++)
                    est+=s.resid_ema[ch*8+g->gb[i]]/16.0;
                int hit=idx>=0&&(1.0+1.2*log2(idx+1)<est);
                mix_at_bit(&s,&s.esc,32+g->gb[i],&e,NULL,&hit,&pc);
                if(hit){ mix_value(&s,6,&e,NULL,&idx,&pc);
                         joint_done=1; } }
            if(!joint_done) for(int ch=0;ch<NCH;ch++){
                MixCtx c; mix_ctx_fill(&s,g->planes,w,h,i,ch,prev_r,2,&c);
                int corr=mix_corr(&s,&c);
                int resid_pd=g->planes[ch][i]-c.pred;
                int r=(resid_pd-corr)*c.sign;
                int hit=0;
                if(cfg->flags&256){
                    int bk=mix_cbucket(&s,g->planes,w,i,ch);
                    int idx=-1;
                    int16_t *set=&s.cset[((size_t)ch*16384+bk)*32];
                    for(int j=0;j<s.csz[(size_t)ch*16384+bk];j++)
                        if(set[j]==g->planes[ch][i]){ idx=j; break; }
                    double est=s.resid_ema[ch*8+c.act]/16.0;
                    hit=idx>=0&&(1.0+1.2*log2(idx+1)<est);
                    mix_at_bit(&s,&s.esc,ch*8+c.act,&e,NULL,&hit,&pc);
                    if(hit) mix_value(&s,7,&e,NULL,&idx,&pc); }
                if(!hit){
                    double pc0=pc;
                    mix_residual(&s,&c,&e,NULL,&r,&pc);
                    int *ema=&s.resid_ema[ch*8+c.act];
                    *ema+=((int)((pc-pc0)*16)-*ema)>>4; }
                mix_corr_update(&s,&c,resid_pd,corr);
                prev_r=r; }
            if(lit_cost_out) lit_cost_out[i]=(float)pc;
            mix_ema_update(&s,g->planes,w,h,i,g->px);
            pos++;
        }
        if(tok_delta){ tok_delta[E->type]+=oc-assumed;
                       tok_cnt[E->type]++; }
        pt=E->type;
    }
    for(int k=0;k<5;k++) enc_shift(&e);
    /* payload header */
    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    size_t tile_len=cfg->tilepred?(size_t)tw*th*((cfg->ext&16)?4:1):0;
    size_t ad_len=cfg->adapter?32:0;
    size_t rap_len=(cfg->ext&4)?256:0;
    size_t dict_len=(cfg->flags&512)?(size_t)(1+g_lm_ndict*4):0;
    /* pattern blob: [flag][u32 stored][u32 raw][data]; raw =
       [K][mode|cross<<2|dir<<3][K*48B weights][tilemap] */
    uint8_t *pb_sec=NULL; size_t pb_sec_len=0;
    if(cfg->ext&256){
        size_t raw_len=2+(size_t)g_pb_k*48+tile_len;
        uint8_t *raw=malloc(raw_len? raw_len:1);
        raw[0]=(uint8_t)g_pb_k;
        raw[1]=(uint8_t)(g_pb_mode|(g_pb_cross<<2)|(g_pb_dir<<4));
        size_t op=2;
        for(int k=0;k<g_pb_k;k++)for(int ch=1;ch<4;ch++){
            for(int j=0;j<14;j++) raw[op++]=(uint8_t)(int8_t)g_pb_w[k][ch][j];
            raw[op++]=g_pb_w[k][ch][14]&0xFF;
            raw[op++]=(g_pb_w[k][ch][14]>>8)&0xFF; }
        if(tile_len) memcpy(raw+op,g_tilemap,tile_len);
        const uint8_t *data=raw; size_t data_len=raw_len; int flag=0;
        uint8_t *zb=NULL;
        if(hp_env_int("HP_PB_TMAP",1)){
            size_t zcap=ZSTD_compressBound(raw_len);
            zb=malloc(zcap);
            size_t zl=ZSTD_compress(zb,zcap,raw,raw_len,19);
            if(!ZSTD_isError(zl)&&zl<raw_len){
                data=zb; data_len=zl; flag=1; }
        }
        pb_sec_len=9+data_len;
        pb_sec=malloc(pb_sec_len);
        pb_sec[0]=(uint8_t)flag;
        uint32_t v=(uint32_t)data_len; memcpy(pb_sec+1,&v,4);
        v=(uint32_t)raw_len; memcpy(pb_sec+5,&v,4);
        memcpy(pb_sec+9,data,data_len);
        fprintf(stderr,"cand pattern-basis blob raw=%zu stored=%zu "
                "tilemap=%zu weights=%zu K=%d zstd=%d\n",
                raw_len,pb_sec_len,tile_len,(size_t)g_pb_k*48,
                g_pb_k,flag);
        free(zb); free(raw);
    }
    size_t tile_sec=(cfg->ext&256)?pb_sec_len:tile_len;
    size_t total=16+dict_len+tile_sec+ad_len+rap_len+e.out_len;
    uint8_t *out=malloc(total);
    out[0]=cfg->xf; out[1]=cfg->pred; out[2]=cfg->tilepred;
    out[3]=cfg->mtf; out[4]=cfg->cache_bits; out[5]=cfg->copy;
    out[6]=cfg->lr; out[7]=cfg->mask&0xFF; out[8]=(cfg->mask>>8)&0xFF;
    out[9]=cfg->apm; out[10]=cfg->adapt; out[11]=cfg->adapter;
    out[12]=cfg->wsh; out[13]=cfg->flags&0xFF;
    out[14]=(cfg->flags>>8)&0xFF; out[15]=(uint8_t)cfg->ext;
    if(dict_len){ out[16]=(uint8_t)g_lm_ndict;
        for(int k=0;k<g_lm_ndict;k++){
            uint32_t d=(uint32_t)g_lm_dict[k];
            memcpy(out+17+k*4,&d,4); } }
    if(cfg->ext&256) memcpy(out+16+dict_len,pb_sec,pb_sec_len);
    else if(tile_len) memcpy(out+16+dict_len,g_tilemap,tile_len);
    free(pb_sec);
    if(ad_len){ uint8_t*q=out+16+dict_len+tile_sec;
        for(int ch=0;ch<4;ch++){
            for(int r=0;r<6;r++) q[ch*8+r]=(uint8_t)(int8_t)g_adapter_w[ch][r];
            q[ch*8+6]=g_adapter_w[ch][6]&0xFF;
            q[ch*8+7]=(g_adapter_w[ch][6]>>8)&0xFF; } }
    if(rap_len){ uint8_t*q=out+16+dict_len+tile_sec+ad_len;
        for(int ch=0;ch<4;ch++)for(int rg=0;rg<8;rg++){
            for(int r=0;r<6;r++) q[(ch*8+rg)*8+r]=(uint8_t)(int8_t)g_rap_w[ch][rg][r];
            q[(ch*8+rg)*8+6]=g_rap_w[ch][rg][6]&0xFF;
            q[(ch*8+rg)*8+7]=(g_rap_w[ch][rg][6]>>8)&0xFF; } }
    memcpy(out+16+dict_len+tile_sec+ad_len+rap_len,e.out,e.out_len);
    free(e.out);
    mix_state_free(&s);
    *out_len=total;
    return out; }

static _Thread_local GEvent *g_lm_ev=NULL;
static _Thread_local size_t g_lm_nev=0;
static _Thread_local int g_lm_collect=0;
/* one config trial: prep, parse (heuristic -> rANS costs -> mixer
   costs), mixer-encode, keep best. Globals saved/restored by caller
   wrapper mix_encode. */
static uint8_t *mix_encode_cfg(uint32_t*px,int w,int h,const MixCfg*cfg0,
                               size_t*out_len){
    MixCfg cfg=*cfg0;
    g_xform=cfg.xf; g_pred=cfg.pred; g_mtf_size=cfg.mtf;
    g_cache_bits=cfg.cache_bits; g_tilepred_want=cfg.tilepred;
    g_tilepred_ch=0; g_tree_want=0; g_tree=0; g_gctx=0; g_gctx_fold=0;
    g_copy_sep=0; g_nbucket=4; g_allow_copy=cfg.copy;
    g_adapter_want=(cfg.flags&32)?1:0; g_palette=0;
    g_wp_tile=(cfg.ext&2)?1:0;
    g_rap_want=(cfg.ext&4)?1:0;
    g_wp21_want=(cfg.ext&64)?1:0;
    g_tilech_want=(cfg.ext&16)?1:0;
    g_tilesz=(cfg.ext&32)?16:32; g_tilesz_lock=(cfg.ext&32)?1:0;
    g_pb_want=(cfg.ext&256)?1:0;
    if(g_pb_want){
        int16_t *pl[NCH]; size_t nn=(size_t)w*h;
        for(int c=0;c<NCH;c++) pl[c]=malloc((nn?nn:1)*2);
        for(size_t i=0;i<nn;i++) px_to_planes_x(px[i],pl,i,cfg.xf);
        pb_fit(pl,w,h);
        for(int c=0;c<NCH;c++) free(pl[c]);
    }
    int sv_fast=g_fast;
    if(cfg.flags&32) g_fast=0;
    GPrep g; g_prep(&g,px,w,h);
    g_fast=sv_fast;
    if(g_pb_want&&g_tilepred){
        /* compact used PB classes to 22..22+ku-1, reorder weights */
        int remap[PB_MAXK]; for(int k=0;k<PB_MAXK;k++) remap[k]=-1;
        int ku=0;
        for(size_t q=0;q<g_tilemap_len;q++){
            int tp=g_tilemap[q];
            if(tp>=22&&tp<22+g_pb_k&&remap[tp-22]<0)
                remap[tp-22]=ku++;
        }
        static _Thread_local int nw[PB_MAXK][4][PB_NF];
        memset(nw,0,sizeof(nw));
        for(int k=0;k<g_pb_k;k++) if(remap[k]>=0)
            memcpy(nw[remap[k]],g_pb_w[k],sizeof(nw[0]));
        memcpy(g_pb_w,nw,sizeof(nw));
        for(size_t q=0;q<g_tilemap_len;q++){
            int tp=g_tilemap[q];
            if(tp>=22&&tp<22+g_pb_k) g_tilemap[q]=(uint8_t)(22+remap[tp-22]);
        }
        fprintf(stderr,"cand pattern-basis classes used=%d/%d\n",ku,g_pb_k);
        g_pb_k=ku;
    }
    g.leaf=NULL;
    cfg.adapter=0;
    if(cfg.pred==17) cfg.adapter=1;
    else if(g_tilepred) for(size_t q=0;q<g_tilemap_len;q++)
        if(g_tilemap[q]==17){ cfg.adapter=1; break; }
    uint8_t *best=NULL; size_t best_len=0;
    float *lit_cost=malloc(sizeof(float)*(g.n?g.n:1));
    /* pass 1: heuristic parse -> rANS costs -> parse -> mixer */
    GCosts gc; g_costs_from(&g,NULL,&gc);
    size_t nev; GEvent*ev=g_parse(&g,&gc,&nev);
    AnsCosts ac; size_t blen;
    uint8_t *bp=g_build(&g,ev,nev,8,&blen,&ac); free(bp); free(ev);
    g_costs_from(&g,&ac,&gc);
    int passes=hp_env_int("HP_MIXG_PASSES",hp_tier_env()==0?3:2);
    if(passes<1)passes=1; if(passes>4)passes=4;
    if(hp_timeoutfix()&&passes>2)passes=2;
    for(int pass=0;pass<passes;pass++){
        ev=g_parse(&g,&gc,&nev);
        double tok_delta[7]={0}; long tok_cnt[7]={0};
        size_t len=0;
        g_mix_aborted=0;
        uint8_t *p=mix_encode_events(&g,ev,nev,&cfg,&len,lit_cost,
                                     &gc,tok_delta,tok_cnt);
        if(!p){ free(ev); break; } /* projected abort: keep earlier best */
        if(getenv("HP_MIXG_PASSLOG"))
            fprintf(stderr,"mixg pass xf%d pass%d size=%zu\n",
                    cfg.xf,pass,len+9);
        if(!best||len<best_len){ free(best); best=p; best_len=len;
            if(g_lm_collect){ free(g_lm_ev); g_lm_ev=ev; g_lm_nev=nev; }
            else free(ev); }
        else { free(p); free(ev); }
        if(pass+1>=passes) break;
        /* reparse with measured mixer literal + token-overhead costs
           (scaled fill for pixels that were not literal/copy/sym) */
        double sum_m=0,sum_a=0; long cnt=0;
        for(size_t i=0;i<g.n;i++) if(lit_cost[i]>=0){
            sum_m+=lit_cost[i]; sum_a+=g.lit_cost[i]; cnt++; }
        double scale=(cnt&&sum_a>0)?sum_m/sum_a:1.0;
        for(size_t i=0;i<g.n;i++)
            g.lit_cost[i]=lit_cost[i]>=0?lit_cost[i]
                                         :(float)(g.lit_cost[i]*scale);
        for(int t=0;t<7;t++) if(tok_cnt[t]>20){
            double d=tok_delta[t]/tok_cnt[t];
            double lo=g_lm?-4:-2, hi=g_lm?12:4;
            if(d<lo)d=lo; if(d>hi)d=hi;
            for(int q=0;q<28;q++) gc.tok[q][t]+=(float)d; }
    }
    g_free_costs(&ac);
    free(lit_cost);
    for(int c=0;c<NCH;c++) free(g.planes[c]);
    free(g.m); free(g.ctx); free(g.gb); free(g.lit_cost);
    free(g.m_copy); free(g.copy_prefix); free(g.leaf);
    free(g.m_sym); free(g.sym_prefix); free(g.prop);
    free(g.dcand_len); free(g.dcand_dist);
    *out_len=best_len;
    return best; }

static uint8_t *mix_encode(uint32_t*px,int w,int h,size_t*out_len){
    /* save globals we perturb; restore after (tournament safety) */
    int sv_xf=g_xform,sv_pred=g_pred,sv_mtf=g_mtf_size,sv_cb=g_cache_bits;
    int sv_tpw=g_tilepred_want,sv_tp=g_tilepred,sv_tpc=g_tilepred_ch;
    int sv_trw=g_tree_want,sv_tr=g_tree,sv_gctx=g_gctx,sv_fold=g_gctx_fold;
    int sv_cs=g_copy_sep,sv_nb=g_nbucket,sv_ac=g_allow_copy;
    int sv_aw=g_adapter_want,sv_ad=g_adapter,sv_pal=g_palette;
    uint8_t *sv_tilemap=g_tilemap; size_t sv_tilemap_len=g_tilemap_len;
    int sv_adapter_w[4][7]; memcpy(sv_adapter_w,g_adapter_w,sizeof(sv_adapter_w));
    int sv_tilesz=g_tilesz,sv_wpt=g_wp_tile,sv_rap=g_rap_want,
        sv_wp21=g_wp21_want,sv_tch=g_tilech_want,sv_tlock=g_tilesz_lock;
    int sv_pbw=g_pb_want,sv_pbk=g_pb_k,sv_pbm=g_pb_mode,
        sv_pbc=g_pb_cross,sv_pbd=g_pb_dir;
    static _Thread_local int sv_pb_weights[PB_MAXK][4][PB_NF];
    memcpy(sv_pb_weights,g_pb_w,sizeof(sv_pb_weights));
    hp_g_shared_reset();
    g_tilemap=NULL; g_tilemap_len=0;
    int present=0; MixCfg env_cfg=mix_cfg_env(&present);
    /* flags: 64 big/fast hash, 32 force adapter fit, 4 weighted pred.
       Measured (sweep2/3): xf0 best mirror/alpha-photo, xf1 best
       some alpha, weighted best alpha-photo xf1, set layers (128/256)
       KILL (DP tokens already took the hits), bias/LMS KILL as
       implemented, token-tree KILL, finer APM KILL. */
    static const MixCfg trials[]={
        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,96,0},   /* YCoCg tile */
        {1,0,1,128,10,0,16,0xFFFF,1,0,0,1,96,0},   /* SG tile */
        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,100,0},  /* YCoCg weighted */
        {2,0,1,128,10,0,16,0xFFFF,1,0,0,1,96,0},   /* RGB tile */
    };
    int ntr=present?1:hp_env_int("HP_MIXG_TRIALS",
                                 hp_tier_env()==0?4:2);
    if(ntr<1)ntr=1;
    if(ntr>4)ntr=4;
    uint8_t *best=NULL; size_t best_len=0;
    g_mix_ntrial=0; /* kodak4 trial record, this mix_encode call */
    /* cpugate: exact grayscale => xf0/xf1 planes identical
       (YCoCg y=g,co=cg=0; SG g,r-g=0,b-g=0), trial1 is a duplicate */
    int cg_gray=0;
    if(hp_cpugate("MIXG")&&!present&&ntr>1){
        cg_gray=1; size_t nn=(size_t)w*h;
        for(size_t i=0;i<nn;i++){ uint32_t p=px[i];
            if((p&0xFF)!=((p>>8)&0xFF)||(p&0xFF)!=((p>>16)&0xFF)){
                cg_gray=0; break; } }
        if(cg_gray) fprintf(stderr,"cpugate mixg grayscale xf1 dup\n");
    }
    for(int ti=0;ti<ntr;ti++){
        const MixCfg*c=present?&env_cfg:&trials[ti];
        if(!mix_cfg_valid(c)) continue;
        if(cg_gray&&ti==1) continue;
        /* cpugate sequential: weighted trial2 improves best-of-01
           <=1.1% corpus; skip it when it cannot flip cur (trial3
           still runs). After trials 0/1, later trials improve
           <=3.8%; stop when best cannot flip cur. */
        if(hp_cpugate("MIXG")&&!present&&g_cpugate_cur&&best){
            if(ti==2&&best_len>g_cpugate_cur*102/100){
                fprintf(stderr,"cpugate mixg skip trial2 best=%zu cur=%zu\n",
                        best_len+9,g_cpugate_cur+9); continue; }
            if(ti>=2&&best_len>g_cpugate_cur*1045/1000){
                fprintf(stderr,"cpugate mixg stop ti%d best=%zu cur=%zu\n",
                        ti,best_len+9,g_cpugate_cur+9); break; }
            if(ntr==2&&ti==1&&best_len>g_cpugate_cur*1045/1000){
                fprintf(stderr,"cpugate mixg stop ti1 best=%zu cur=%zu\n",
                        best_len+9,g_cpugate_cur+9); break; }
        }
        size_t len=0;
        g_mix_limit=hp_timeoutfix()?
            (best&&(!g_cpugate_cur||best_len<g_cpugate_cur)
             ?best_len:g_cpugate_cur):0;
        uint8_t *p=mix_encode_cfg(px,w,h,c,&len);
        g_mix_limit=0;
        fprintf(stderr,"cand mixg trial%d xf%d tp%d size=%zu\n",
                ti,c->xf,c->tilepred,p?len+9:0);
        if(p&&g_mix_ntrial<4){ int q=g_mix_ntrial++;
            g_mix_trial_xf[q]=c->xf; g_mix_trial_flags[q]=c->flags;
            g_mix_trial_len[q]=len; }
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            g_mix_best_xf=c->xf; g_mix_best_flags=c->flags;
            g_mix_last_ext=c->ext; }
        else free(p);
        /* shared match/cache candidates are pixel-only: keep across
           trials unless cache_bits changed (all trials 10) */
    }
    hp_g_shared_reset();
    free(g_tilemap);
    g_xform=sv_xf; g_pred=sv_pred; g_mtf_size=sv_mtf; g_cache_bits=sv_cb;
    g_tilepred_want=sv_tpw; g_tilepred=sv_tp; g_tilepred_ch=sv_tpc;
    g_tree_want=sv_trw; g_tree=sv_tr; g_gctx=sv_gctx; g_gctx_fold=sv_fold;
    g_copy_sep=sv_cs; g_nbucket=sv_nb; g_allow_copy=sv_ac;
    g_adapter_want=sv_aw; g_adapter=sv_ad; g_palette=sv_pal;
    g_tilemap=sv_tilemap; g_tilemap_len=sv_tilemap_len;
    memcpy(g_adapter_w,sv_adapter_w,sizeof(sv_adapter_w));
    g_tilesz=sv_tilesz; g_wp_tile=sv_wpt; g_rap_want=sv_rap;
    g_wp21_want=sv_wp21; g_tilech_want=sv_tch; g_tilesz_lock=sv_tlock;
    g_pb_want=sv_pbw; g_pb_k=sv_pbk; g_pb_mode=sv_pbm;
    g_pb_cross=sv_pbc; g_pb_dir=sv_pbd;
    memcpy(g_pb_w,sv_pb_weights,sizeof(sv_pb_weights));
    memset(color_cache,0,sizeof(color_cache));
    g_mix_len=best_len;
    *out_len=best_len;
    return best; }

/* kodak3 tournament trial: ext bits from HP_KODAK3_EXT (default set
   by lane results), xf = mixg best xf (+ optional second xf).
   kodak4: HP_KODAK4=1 + archive tier appends extra xf/flags
   trial(s) (modes in patch_kodak4.py header); the merge8 trial
   always runs first and min-selection keeps the result
   never-worse than merge8. Extra trials are ordinary hdr27
   payloads; no format change. */
#ifndef K4_DEFAULT_MODE
#define K4_DEFAULT_MODE 4
#endif
#ifndef K4_DEFAULT_GATE
#define K4_DEFAULT_GATE 2
#endif
static uint8_t *k3_encode(uint32_t*px,int w,int h,size_t*out_len){
    int ext=hp_env_int("HP_KODAK3_EXT",K3_DEFAULT_EXT);
    int nxf=hp_env_int("HP_KODAK3_XF",1);
    int kpasses=hp_env_int("HP_KODAK3_PASSES",K3_DEFAULT_PASSES);
    int kflags=hp_env_int("HP_KODAK3_FLAGS",K3_DEFAULT_FLAGS);
    int xf0=g_mix_best_xf>=0&&g_mix_best_xf<=1?g_mix_best_xf:0;
    /* snapshot mixg trial record before our own mix_encode calls
       overwrite it; restored at exit (hook also save/restores). */
    int snap_bx=g_mix_best_xf,snap_bf=g_mix_best_flags;
    int snap_nt=g_mix_ntrial; size_t snap_ml=g_mix_len;
    int snap_tx[4],snap_tf[4]; size_t snap_tl[4];
    memcpy(snap_tx,g_mix_trial_xf,sizeof(snap_tx));
    memcpy(snap_tf,g_mix_trial_flags,sizeof(snap_tf));
    memcpy(snap_tl,g_mix_trial_len,sizeof(snap_tl));
    /* trial list: merge8 base trial(s) first, kodak4 extras after */
    int txf[8],tfl[8],text[8],thdr[8],nt=0;
    /* merge9 pattern-ctx replacement: base trial(s) carry ext128 /
       var<<13 (hdr28) when HP_PATTERN_CTX=1; kodak4 extras below
       stay plain ext/hdr27 min-selected candidates. */
    int patctx=getenv("HP_PATTERN_CTX")&&atoi(getenv("HP_PATTERN_CTX"));
    int pext=patctx?(ext|128):ext;
    int pflags=patctx?(kflags|((hp_env_int("HP_PATTERN_VAR",1)&7)<<13))
                      :kflags;
    g_k3_hdr3=27;
    txf[nt]=xf0; tfl[nt]=pflags; text[nt]=pext; thdr[nt++]=patctx?28:27;
    if(nxf>=2){ txf[nt]=1-xf0; tfl[nt]=pflags; text[nt]=pext;
                thdr[nt++]=patctx?28:27; }
    int k4=getenv("HP_KODAK4")&&atoi(getenv("HP_KODAK4"))&&
           hp_tier_env()==0;
    if(k4){
        int mode=hp_env_int("HP_KODAK4_MODE",K4_DEFAULT_MODE);
        int gate=hp_env_int("HP_KODAK4_GATE",K4_DEFAULT_GATE);
        static const int cand[4][2]={{0,96},{1,96},{2,96},{0,100}};
        for(int ci=0;ci<4&&nt<8;ci++){
            int cx=cand[ci][0],cf=cand[ci][1],want=0;
            if(mode==1) want=(cx==snap_bx&&cf==snap_bf);
            else if(mode==2) want=(cx==1-xf0&&cf==kflags);
            else if(mode==3) want=(cf==kflags);
            else if(mode==4){
                /* scout: spend only if this combo's ext0 mixg
                   trial ran and landed within gate permille of
                   mixg's best trial; unrun combos never spend. */
                for(int q=0;q<snap_nt;q++)
                    if(snap_tx[q]==cx&&snap_tf[q]==cf&&snap_ml&&
                       snap_tl[q]<=(snap_ml*(size_t)(1000+gate))/1000)
                        want=1;
            }
            if(!want) continue;
            int dup=0;
            for(int q=0;q<nt;q++) if(txf[q]==cx&&tfl[q]==cf) dup=1;
            if(!dup){ txf[nt]=cx; tfl[nt]=cf; text[nt]=ext;
                      thdr[nt++]=27; }
        }
        fprintf(stderr,"cand kodak4 mode%d gate%d trials%d snap_bx%d"
                " snap_bf%d snap_nt%d\n",mode,gate,nt,snap_bx,snap_bf,
                snap_nt);
    }
    uint8_t *best=NULL; size_t best_len=0;
    for(int t=0;t<nt;t++){
        size_t len=0;
        /* reuse mix_encode single-trial path via env cfg */
        char buf[96];
        snprintf(buf,sizeof(buf),"%d,0,1,128,10,0,16,65535,1,0,1,%d,%d",
                 txf[t],tfl[t],text[t]);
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
        fprintf(stderr,"cand %s trial xf%d flags%d ext%d size=%zu\n",
                t<(nxf>=2?2:1)?(thdr[t]==28?"pattern-ctx":"kodak3")
                               :"kodak4",txf[t],tfl[t],text[t],
                p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            g_k3_hdr3=thdr[t]; }
        else free(p);
    }
    g_mix_best_xf=snap_bx; g_mix_best_flags=snap_bf;
    g_mix_ntrial=snap_nt; g_mix_len=snap_ml;
    memcpy(g_mix_trial_xf,snap_tx,sizeof(snap_tx));
    memcpy(g_mix_trial_flags,snap_tf,sizeof(snap_tf));
    memcpy(g_mix_trial_len,snap_tl,sizeof(snap_tl));
    *out_len=best_len;
    return best; }

/* pattern tournament trial: mixg cfg ext256|32|2 (WP + fitted classes),
   xf = mixg best xf + alternate (true-cost min), passes scout. */
static uint8_t *pb_encode(uint32_t*px,int w,int h,size_t*out_len){
    int ext=hp_env_int("HP_PB_EXT",290);
    int nxf=hp_env_int("HP_PB_XF",1); /* merge9: measured isolation form */
    int passes=hp_env_int("HP_PB_PASSES",2); /* merge9: isolation passes */
    int flags=hp_env_int("HP_PB_FLAGS",96);
    int xf0=g_mix_best_xf>=0&&g_mix_best_xf<=2?g_mix_best_xf:0;
    int xfs[3]={xf0,xf0==1?0:1,2};
    uint8_t *best=NULL; size_t best_len=0;
    for(int t=0;t<nxf&&t<3;t++){
        if(t&&xfs[t]==xfs[0]) continue;
        char buf[96];
        snprintf(buf,sizeof(buf),"%d,0,1,128,10,0,16,65535,1,0,1,%d,%d",
                 xfs[t],flags,ext);
        const char *sv=getenv("HP_MIXG_CFG");
        char svbuf[128]={0}; if(sv)snprintf(svbuf,sizeof(svbuf),"%s",sv);
        const char *svp=getenv("HP_MIXG_PASSES");
        char svpbuf[32]={0}; if(svp)snprintf(svpbuf,sizeof(svpbuf),"%s",svp);
        setenv("HP_MIXG_CFG",buf,1);
        if(passes>0){ char pb[16]; snprintf(pb,sizeof(pb),"%d",passes);
                      setenv("HP_MIXG_PASSES",pb,1); }
        size_t len=0;
        uint8_t *p=mix_encode(px,w,h,&len);
        if(sv)setenv("HP_MIXG_CFG",svbuf,1); else unsetenv("HP_MIXG_CFG");
        if(passes>0){ if(svp)setenv("HP_MIXG_PASSES",svpbuf,1);
                      else unsetenv("HP_MIXG_PASSES"); }
        fprintf(stderr,"cand pattern-basis trial xf%d ext%d size=%zu\n",
                xfs[t],ext,p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best; }

static int mix_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    if(len<16) return 1;
    MixCfg cfg; cfg.xf=data[0]; cfg.pred=data[1]; cfg.tilepred=data[2];
    cfg.mtf=data[3]; cfg.cache_bits=data[4]; cfg.copy=data[5];
    cfg.lr=data[6]; cfg.mask=data[7]|(data[8]<<8); cfg.apm=data[9];
    cfg.adapt=data[10]; cfg.adapter=data[11];
    cfg.wsh=data[12]; cfg.flags=data[13]|(data[14]<<8); cfg.ext=data[15];
    if(g_mix_hdr3==29) cfg.ext|=256; /* merge9 pattern-basis */
    if(!mix_cfg_valid(&cfg)) return 1;
    g_tilesz=(cfg.ext&32)?16:32;
    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    size_t tile_len=cfg.tilepred?(size_t)tw*th*((cfg.ext&16)?4:1):0;
    size_t ad_len=cfg.adapter?32:0;
    size_t rap_len=(cfg.ext&4)?256:0;
    size_t dict_len=0; int dict[16]; int ndict=0;
    if(cfg.flags&512){
        if(len<17) return 1;
        ndict=data[16]; if(ndict>16) return 1;
        dict_len=1+(size_t)ndict*4;
        if(len<16+dict_len) return 1;
        for(int k=0;k<ndict;k++){
            uint32_t d; memcpy(&d,data+17+k*4,4);
            if(d<1||d>(uint32_t)w*h) return 1;
            dict[k]=(int)d; }
    }
    size_t pb_sec_len=0; uint8_t *pb_raw=NULL; size_t pb_raw_len=0;
    if(cfg.ext&256){
        if(len<16+dict_len+9) return 1;
        const uint8_t*sec=data+16+dict_len;
        int flag=sec[0]; if(flag>1) return 1;
        uint32_t slen,rawlen;
        memcpy(&slen,sec+1,4); memcpy(&rawlen,sec+5,4);
        if(rawlen<2||rawlen>2+32*48+tile_len) return 1;
        if(len<16+dict_len+9+(size_t)slen) return 1;
        pb_raw=malloc(rawlen);
        if(flag){
            size_t dl=ZSTD_decompress(pb_raw,rawlen,sec+9,slen);
            if(ZSTD_isError(dl)||dl!=rawlen){ free(pb_raw); return 1; }
        } else {
            if(slen!=rawlen){ free(pb_raw); return 1; }
            memcpy(pb_raw,sec+9,rawlen);
        }
        pb_raw_len=rawlen; pb_sec_len=9+(size_t)slen;
        g_pb_k=pb_raw[0]; g_pb_mode=pb_raw[1]&3;
        g_pb_cross=(pb_raw[1]>>2)&3; g_pb_dir=(pb_raw[1]>>4)&1;
        if(g_pb_k>PB_MAXK||g_pb_mode>2||g_pb_cross>2||
           pb_raw_len!=2+(size_t)g_pb_k*48+tile_len){
            free(pb_raw); return 1; }
        memset(g_pb_w,0,sizeof(g_pb_w));
        size_t op=2;
        for(int k=0;k<g_pb_k;k++)for(int ch=1;ch<4;ch++){
            for(int j=0;j<14;j++) g_pb_w[k][ch][j]=(int8_t)pb_raw[op++];
            g_pb_w[k][ch][14]=(int16_t)(pb_raw[op]|(pb_raw[op+1]<<8));
            op+=2; }
        g_pb_want=1;
    }
    size_t tile_sec=(cfg.ext&256)?pb_sec_len:tile_len;
    if(len<16+dict_len+tile_sec+ad_len+rap_len){ free(pb_raw); return 1; }
    /* globals for pred_at / planes conversion */
    g_xform=cfg.xf; g_pred=cfg.pred; g_mtf_size=cfg.mtf;
    g_cache_bits=cfg.cache_bits; g_tilepred=cfg.tilepred;
    g_tilepred_ch=0; g_tree=0; g_gctx=0;
    free(g_tilemap); g_tilemap=NULL; g_tilemap_len=0;
    if(tile_len){ g_tilemap=malloc(tile_len);
        if(cfg.ext&256)
            memcpy(g_tilemap,pb_raw+2+(size_t)g_pb_k*48,tile_len);
        else memcpy(g_tilemap,data+16+dict_len,tile_len);
        g_tilemap_len=tile_len;
        for(size_t q=0;q<tile_len;q++){ int tp=g_tilemap[q];
            if(tp>17&&!((tp<=19&&(cfg.ext&2))||(tp==20&&(cfg.ext&4))||
                        (tp==21&&(cfg.ext&64))||
                        ((cfg.ext&256)&&tp>=22&&tp<22+g_pb_k)||
                        ((cfg.ext&256)&&g_pb_dir&&tp>=54&&tp<=61))){
                free(pb_raw); return 1; } } }
    free(pb_raw);
    if(ad_len){ const uint8_t*q=data+16+dict_len+tile_sec;
        for(int ch=0;ch<4;ch++){
            for(int r=0;r<6;r++) g_adapter_w[ch][r]=(int8_t)q[ch*8+r];
            g_adapter_w[ch][6]=(int16_t)(q[ch*8+6]|(q[ch*8+7]<<8)); }
        g_adapter=1; }
    if(rap_len){ const uint8_t*q=data+16+dict_len+tile_sec+ad_len;
        for(int ch=0;ch<4;ch++)for(int rg=0;rg<8;rg++){
            for(int r=0;r<6;r++) g_rap_w[ch][rg][r]=(int8_t)q[(ch*8+rg)*8+r];
            g_rap_w[ch][rg][6]=(int16_t)(q[(ch*8+rg)*8+6]|(q[(ch*8+rg)*8+7]<<8)); } }
    size_t n=(size_t)w*h;
    int16_t *planes[NCH];
    for(int c=0;c<NCH;c++) planes[c]=calloc(n?n:1,2);
    MixState s; mix_state_init(&s,&cfg,w,h);
    Dec d; dec_init(&d,data+16+dict_len+tile_sec+ad_len+rap_len,
                    len-16-dict_len-tile_sec-ad_len-rap_len);
    memset(color_cache,0,sizeof(color_cache));
    g_init_near(w);
    uint32_t mtf[256]; int mtf_n=0;
    int pt=2; size_t i=0; int rc=1;
    while(i<n){
        int x=(int)(i%w), y=(int)(i/w);
        int16_t *ply=planes[1];
        int ay=x?ply[i-1]:0, by=y?ply[i-w]:0, cy=(x&&y)?ply[i-w-1]:0,
            dy2=(y&&x+1<w)?ply[i-w+1]:by;
        int g1=abs(dy2-by),g2=abs(by-cy),g3=abs(cy-ay);
        int gm=g1>g2?(g1>g3?g1:g3):(g2>g3?g2:g3);
        int gb=gm<=2?0:gm<=8?1:gm<=32?2:3;
        int tok=0;
        mix_toktype(&s,pt,gb,NULL,&d,&tok,NULL);
        if(tok==0||tok==4){
            int far=0, didx=-1;
            mix_at_bit(&s,&s.val,5*64+0,NULL,&d,&far,NULL);
            int cls=10;
            if(cfg.flags&512){
                if(far){ int b1=0;
                    mix_at_bit(&s,&s.val,5*64+16,NULL,&d,&b1,NULL);
                    if(b1){ int node=1; didx=0;
                        for(int b=3;b>=0;b--){ int bit=0;
                            mix_at_bit(&s,&s.val,6*64+node,NULL,&d,&bit,NULL);
                            node=node*2+bit; didx=(didx<<1)|bit; }
                        if(didx>=ndict) goto done;
                        far=0; }
                } else { int node=1; cls=0;
                    for(int b=3;b>=0;b--){ int bit=0;
                        mix_at_bit(&s,&s.val,5*64+node,NULL,&d,&bit,NULL);
                        node=node*2+bit; cls=(cls<<1)|bit; }
                    if(cls>9) goto done; }
            } else if(!far){ int node=1; cls=0;
                for(int b=3;b>=0;b--){ int bit=0;
                    mix_at_bit(&s,&s.val,5*64+node,NULL,&d,&bit,NULL);
                    node=node*2+bit; cls=(cls<<1)|bit; }
                if(cls>9) goto done; }
            int lv=0;
            if(mix_value(&s,far?1:0,NULL,&d,&lv,NULL)) goto done;
            int mlen=lv+1;
            if(mlen<1||i+(size_t)mlen>n) goto done;
            int dist;
            if(didx>=0) dist=dict[didx];
            else if(far){
                int dy=0,zz=0;
                if(mix_value(&s,2,NULL,&d,&dy,NULL)) goto done;
                if(mix_value(&s,3,NULL,&d,&zz,NULL)) goto done;
                int dx=(zz%2==0)?zz/2:-(zz/2)-1;
                dist=dy*w+dx;
            } else dist=g_near_dists[cls];
            if(dist<1||(size_t)dist>i) goto done;
            int delta4[4]={0,0,0,0};
            for(int k=0;k<mlen;k++){
                if(tok==0){
                    px[i]=px[i-dist];
                    px_to_planes_x(px[i],planes,i,cfg.xf);
                } else {
                    int16_t tmpbuf[4]; int16_t *tmp[NCH];
                    for(int ch=0;ch<NCH;ch++) tmp[ch]=&tmpbuf[ch];
                    px_to_planes_x(px[i-dist],tmp,0,cfg.xf);
                    if((cfg.flags&1024)&&k>0){
                        for(int ch=0;ch<NCH;ch++)
                            planes[ch][i]=(int16_t)(tmpbuf[ch]+delta4[ch]);
                        px[i]=planes_to_px_x(planes,i,cfg.xf);
                    } else {
                    int prev_r=0;
                    for(int ch=0;ch<NCH;ch++){
                        int sign; mix_lit_residual_s(&s,&cfg,planes,w,h,i,ch,&sign);
                        MixCtx c; mix_ctx_fill(&s,planes,w,h,i,ch,prev_r,4,&c);
                        int r=0;
                        if(mix_residual(&s,&c,NULL,&d,&r,NULL)) goto done;
                        int base=tmpbuf[ch]+
                            ((cfg.flags&1024)&&k?delta4[ch]:0);
                        planes[ch][i]=(int16_t)(base+r*sign);
                        if(k==0)delta4[ch]=planes[ch][i]-tmpbuf[ch];
                        prev_r=r; }
                    px[i]=planes_to_px_x(planes,i,cfg.xf);
                    }
                }
                color_cache[cache_idx_of(px[i])]=px[i];
                int mi=-1;
                for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
                if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
                else{int mv=mtf_n<cfg.mtf?mtf_n:cfg.mtf-1;
                     memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                     if(mtf_n<cfg.mtf)mtf_n++;}
                mix_ema_update(&s,planes,w,h,i,px);
                i++; }
        } else if(tok==1){
            int node=1,cidx=0;
            for(int b=cfg.cache_bits-1;b>=0;b--){ int bit=0;
                mix_at_bit(&s,&s.cache,gb*4096+node,NULL,&d,&bit,NULL);
                node=node*2+bit; cidx=(cidx<<1)|bit; }
            px[i]=color_cache[cidx];
            px_to_planes_x(px[i],planes,i,cfg.xf);
            color_cache[cache_idx_of(px[i])]=px[i];
            int mi=-1;
            for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
            if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
            else{int mv=mtf_n<cfg.mtf?mtf_n:cfg.mtf-1;
                 memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                 if(mtf_n<cfg.mtf)mtf_n++;}
            mix_ema_update(&s,planes,w,h,i,px);
            i++;
        } else if(tok==3){
            int mi=0;
            if(mix_value(&s,4,NULL,&d,&mi,NULL)) goto done;
            if(mi>=mtf_n) goto done;
            px[i]=mtf[mi];
            px_to_planes_x(px[i],planes,i,cfg.xf);
            color_cache[cache_idx_of(px[i])]=px[i];
            memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi); mtf[0]=px[i];
            mix_ema_update(&s,planes,w,h,i,px);
            i++;
        } else if(tok==5||tok==6){
            int lv=0;
            if(mix_value(&s,0,NULL,&d,&lv,NULL)) goto done;
            int mlen=lv+1;
            if(mlen<1||i+(size_t)mlen>n) goto done;
            for(int k=0;k<mlen;k++){
                int jx=(int)(i%w), jy=(int)(i/w);
                size_t src=tok==5?(size_t)jy*w+(w-1-jx)
                                 :(size_t)(h-1-jy)*w+jx;
                if(src>=i&&src!=i) { /* sym source must be decoded;
                    encoder only emits on second half, src<i there;
                    src==i is center column/row, residual vs itself
                    is still well-defined only if px known -- reject */
                    if(src>=i) goto done; }
                int16_t tmpbuf[4]; int16_t *tmp[NCH];
                for(int ch=0;ch<NCH;ch++) tmp[ch]=&tmpbuf[ch];
                px_to_planes_x(px[src],tmp,0,cfg.xf);
                int prev_r=0;
                for(int ch=0;ch<NCH;ch++){
                    int sign; mix_lit_residual_s(&s,&cfg,planes,w,h,i,ch,&sign);
                    MixCtx c; mix_ctx_fill(&s,planes,w,h,i,ch,prev_r,tok,&c);
                    int r=0;
                    if(mix_residual(&s,&c,NULL,&d,&r,NULL)) goto done;
                    planes[ch][i]=(int16_t)(tmpbuf[ch]+r*sign);
                    prev_r=r; }
                px[i]=planes_to_px_x(planes,i,cfg.xf);
                color_cache[cache_idx_of(px[i])]=px[i];
                int mi=-1;
                for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
                if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
                else{int mv=mtf_n<cfg.mtf?mtf_n:cfg.mtf-1;
                     memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                     if(mtf_n<cfg.mtf)mtf_n++;}
                mix_ema_update(&s,planes,w,h,i,px);
                i++; }
        } else { /* literal */
            int prev_r=0; int joint_done=0;
            if(cfg.flags&128){
                int hit=0;
                mix_at_bit(&s,&s.esc,32+gb,NULL,&d,&hit,NULL);
                if(hit){
                    uint32_t bk=mix_jbucket(x?px[i-1]:0,y?px[i-w]:0);
                    int idx=0;
                    if(mix_value(&s,6,NULL,&d,&idx,NULL)) goto done;
                    if(idx>=s.jsz[bk]) goto done;
                    px[i]=s.jset[(size_t)bk*32+idx];
                    px_to_planes_x(px[i],planes,i,cfg.xf);
                    joint_done=1; } }
            if(!joint_done) for(int ch=0;ch<NCH;ch++){
                MixCtx c; mix_ctx_fill(&s,planes,w,h,i,ch,prev_r,2,&c);
                int corr=mix_corr(&s,&c);
                int r=0; int hit=0;
                if(cfg.flags&256){
                    mix_at_bit(&s,&s.esc,ch*8+c.act,NULL,&d,&hit,NULL);
                    if(hit){
                        int bk=mix_cbucket(&s,planes,w,i,ch);
                        int idx=0;
                        if(mix_value(&s,7,NULL,&d,&idx,NULL)) goto done;
                        if(idx>=s.csz[(size_t)ch*16384+bk]) goto done;
                        planes[ch][i]=s.cset[((size_t)ch*16384+bk)*32+idx];
                        r=(planes[ch][i]-(c.pred+corr))*c.sign; } }
                if(!hit){
                    if(mix_residual(&s,&c,NULL,&d,&r,NULL)) goto done;
                    planes[ch][i]=(int16_t)(c.pred+corr+r*c.sign); }
                mix_corr_update(&s,&c,planes[ch][i]-c.pred,corr);
                prev_r=r; }
            px[i]=planes_to_px_x(planes,i,cfg.xf);
            color_cache[cache_idx_of(px[i])]=px[i];
            int mi=-1;
            for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
            if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
            else{int mv=mtf_n<cfg.mtf?mtf_n:cfg.mtf-1;
                 memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                 if(mtf_n<cfg.mtf)mtf_n++;}
            mix_ema_update(&s,planes,w,h,i,px);
            i++;
        }
        pt=tok;
    }
    rc=0;
done:
    mix_state_free(&s);
    for(int c=0;c<NCH;c++) free(planes[c]);
    return rc; }

/* ---------- long-match candidate (work-longmatch, hdr22 sub=1) ----
   mixg host + lm candidate generation (8 Pareto slots, full window)
   + dictionary distances: frequent far (dy,dx) from the best parse
   re-coded by 4-bit index (flags 512), candidates re-generated with
   dict dists checked explicitly, DP dist cost = 6 bits (true mixer
   reparse still arbitrates). Tournament min vs merge6 candidates. */
static int lm_build_dict(GEvent*ev,size_t nev,int w){
    /* count far dists, score = count * (est cost - 6) */
    int cap=1024; while(cap<(int)nev*2&&cap<1<<20)cap*=2;
    int *keys=calloc(cap,4), *cnt=calloc(cap,4);
    for(size_t e=0;e<nev;e++){
        if(ev[e].type!=0&&ev[e].type!=4)continue;
        int d=ev[e].dist;
        if(g_dist_class(d,w)<10)continue;
        unsigned hh=(unsigned)(d*0x9E3779B1u)>>(32-__builtin_ctz((unsigned)cap));
        while(keys[hh]&&keys[hh]!=d)hh=(hh+1)&(cap-1);
        keys[hh]=d; cnt[hh]++;
    }
    g_lm_ndict=0;
    for(int k=0;k<16;k++){
        int best=-1; double bs=200; /* min saving bits */
        for(int i=0;i<cap;i++) if(keys[i]&&cnt[i]>=4){
            int dup=0;
            for(int q=0;q<g_lm_ndict;q++) if(g_lm_dict[q]==keys[i])dup=1;
            if(dup)continue;
            double s=cnt[i]*(lm_dist_cost_est(keys[i],w)-6.0);
            if(s>bs){bs=s;best=i;}
        }
        if(best<0)break;
        g_lm_dict[g_lm_ndict++]=keys[best];
    }
    free(keys); free(cnt);
    return g_lm_ndict;
}
static uint8_t *lm_encode(uint32_t*px,int w,int h,size_t*out_len){
    int sv_xf=g_xform,sv_pred=g_pred,sv_mtf=g_mtf_size,sv_cb=g_cache_bits;
    int sv_tpw=g_tilepred_want,sv_tp=g_tilepred,sv_tpc=g_tilepred_ch;
    int sv_trw=g_tree_want,sv_tr=g_tree,sv_gctx=g_gctx,sv_fold=g_gctx_fold;
    int sv_cs=g_copy_sep,sv_nb=g_nbucket,sv_ac=g_allow_copy;
    int sv_aw=g_adapter_want,sv_ad=g_adapter,sv_pal=g_palette;
    uint8_t *sv_tilemap=g_tilemap; size_t sv_tilemap_len=g_tilemap_len;
    int sv_adapter_w[4][7]; memcpy(sv_adapter_w,g_adapter_w,sizeof(sv_adapter_w));
    hp_g_shared_reset();
    g_tilemap=NULL; g_tilemap_len=0;
    g_lm=1; g_lm_ndict=0; g_lm_collect=1;
    free(g_lm_ev); g_lm_ev=NULL; g_lm_nev=0;
    g_lm_match_pen=(float)hp_env_int("HP_LM_MATCHPEN",0);
    g_lm_dpen=(float)hp_env_int("HP_LM_DPEN",8);
    MixCfg trials[3]={
        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024,0},
        {1,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024,0},
        {2,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024,0},
    };
    int present=0; MixCfg env_cfg=mix_cfg_env(&present);
    if(present)env_cfg.flags|=1024;
    int ntr=present?1:hp_env_int("HP_LM_TRIALS",1);
    if(ntr<1)ntr=1; if(ntr>3)ntr=3;
    if(!present&&g_mix_best_xf>=0&&g_mix_best_xf<=2){
        MixCfg t0=trials[g_mix_best_xf];
        trials[g_mix_best_xf]=trials[0]; trials[0]=t0; }
    uint8_t *best=NULL; size_t best_len=0;
    MixCfg best_cfg=trials[0];
    GEvent *best_ev=NULL; size_t best_nev=0;
    for(int ti=0;ti<ntr;ti++){
        const MixCfg*c=present?&env_cfg:&trials[ti];
        if(!mix_cfg_valid(c))continue;
        hp_g_shared_reset();
        size_t len=0;
        uint8_t *p=mix_encode_cfg(px,w,h,c,&len);
        fprintf(stderr,"cand longmatch trial%d xf%d size=%zu\n",
                ti,c->xf,p?len+10:0);
        if(p&&(!best||len<best_len)){
            free(best); best=p; best_len=len; best_cfg=*c;
            free(best_ev); best_ev=g_lm_ev; best_nev=g_lm_nev;
            g_lm_ev=NULL; g_lm_nev=0;
        } else { free(p); free(g_lm_ev); g_lm_ev=NULL; g_lm_nev=0; }
    }
    /* dictionary-distance rounds */
    int rounds=hp_env_int("HP_LM_DICT",2);
    for(int r=0;r<rounds&&best_ev;r++){
        int nd=lm_build_dict(best_ev,best_nev,w);
        fprintf(stderr,"cand longmatch dict round%d ndict=%d",r,nd);
        for(int k=0;k<nd;k++)fprintf(stderr," %d",g_lm_dict[k]);
        fprintf(stderr,"\n");
        if(nd<2)break;
        MixCfg c=best_cfg; c.flags|=512;
        hp_g_shared_reset();
        size_t len=0;
        uint8_t *p=mix_encode_cfg(px,w,h,&c,&len);
        fprintf(stderr,"cand longmatch dict size=%zu\n",p?len+10:0);
        if(p&&len<best_len){
            size_t gain=best_len-len;
            free(best); best=p; best_len=len; best_cfg=c;
            if(gain<32){ free(g_lm_ev); g_lm_ev=NULL; g_lm_nev=0;
                         break; }
            free(best_ev); best_ev=g_lm_ev; best_nev=g_lm_nev;
            g_lm_ev=NULL; g_lm_nev=0;
        } else { free(p); free(g_lm_ev); g_lm_ev=NULL; g_lm_nev=0;
                 break; }
    }
    free(best_ev);
    g_lm=0; g_lm_ndict=0; g_lm_collect=0;
    hp_g_shared_reset();
    free(g_tilemap);
    g_xform=sv_xf; g_pred=sv_pred; g_mtf_size=sv_mtf; g_cache_bits=sv_cb;
    g_tilepred_want=sv_tpw; g_tilepred=sv_tp; g_tilepred_ch=sv_tpc;
    g_tree_want=sv_trw; g_tree=sv_tr; g_gctx=sv_gctx; g_gctx_fold=sv_fold;
    g_copy_sep=sv_cs; g_nbucket=sv_nb; g_allow_copy=sv_ac;
    g_adapter_want=sv_aw; g_adapter=sv_ad; g_palette=sv_pal;
    g_tilemap=sv_tilemap; g_tilemap_len=sv_tilemap_len;
    memcpy(g_adapter_w,sv_adapter_w,sizeof(sv_adapter_w));
    memset(color_cache,0,sizeof(color_cache));
    if(!best){ *out_len=0; return NULL; }
    uint8_t *out=malloc(best_len+1); out[0]=1;
    memcpy(out+1,best,best_len); free(best);
    *out_len=best_len+1;
    return out; }
