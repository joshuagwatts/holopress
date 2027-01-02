/* ---------- escmix: context mixer as entropy coder for escapes
   (work-esc-mix, hdr[3]=22 wrapper) ----------
   Creator: Joshua Garrett Watts / Holowatts. Ideas only, clean-room
   integer (logistic context mixing + APM calibration, PAQ-family
   class); no PAQ/fm4/libjxl/AGPL/GPL code read or copied, no Grok
   code run. Decode is integer-only (fixed-point stretch/squash
   tables, same construction as work-mixg's, prefixed esc_).

   Two entropy coders, one per host family, both replacing ONLY the
   entropy layer of an existing merge6 host (predictor / value-set /
   token parse unchanged, host decision estimates unchanged):

   A) Bit mixer for adaptive-binary hosts (cath hdr19, Mode-J cjxl
      hdr10, fitpred escape bits): enc_bit/dec_bit and the casc
      warm&2 variant route through esc_bit_enc/dec while g_esc_on.
      The host's own adaptive prob (which summarizes its spatial
      context + node) enters the mixer as one input logit; extra
      models key on bit-stream history the host cannot see: prev
      4/8/12/16/24/32-bit patterns (hashed, crossed with host-prob
      bucket), same-bit run, bits-since-1, local bit-density EMA.
      Host prob adaptation is replicated exactly after each bit so
      host cheaper-of decisions stay in sync enc/dec.

   B) Symbol mixer for ans_build hosts (flat2 hdr13, photo hdr17,
      fitpred escape residuals hdr18): ans_build_c returns an
      'ESCM' payload instead of clustered-rANS blob + raw extra
      bits. Each ASym is coded as its merged value v (hybrid token
      + extra bits recombined; prop=1 marks hybrid syms, set by
      f2_hyb / photo / fitpred sym creation) decomposed
      nonzero / lsb(sign) / exponent-unary / mantissa, so extra
      bits are predicted, not raw. Models key on exact host ctx
      (rANS only saw its K-cluster), ctx coarsenings, prev value /
      prev ctx sequence, hashed (ctx,prev) pairs, zero/same runs,
      magnitude EMA. No transmitted histograms, no assign table.
      Decoder: ans_parse detects magic, host decode sites set
      g_esc_ctx before rans_dec_sym (flat2 F2_DEC macro, photo,
      fitpred), hyb_decode returns the stashed merged value.

   Tournament (main): HP_ESCMIX=1 appends an escmix candidate after
   search. It re-runs the winning host cfg/var (cath cfg, cj ci,
   flat2 var recorded during the merge6 tournament; photo/fitpred
   full re-run) with g_esc_on, plus cath whenever the winner is
   flat/cath-class, and flat2/cjxl when their merge6 length was
   within 15% of best. Payload = [host_hdr3][host payload] under
   hdr[3]=22, hdr[8]=1 guard. Min-selection vs the merge6 winner
   => never-worse vs merge6 by construction. Plain / HP_MERGE6
   without HP_ESCMIX never sets g_esc_on: byte-identical merge6.
   HP_ESCMIX_HOSTS=flat2,cjxl,cath,photo,fitpred overrides the
   shortlist; HP_ESCMIX_FORCE=1 bypasses the B/px gate;
   HP_ESCMIX_FULL=1 re-searches all host cfgs/vars instead of the
   recorded winner. Edit tier excluded. */

/* stretch/squash tables: same fixed-point construction as mixg */
static const int16_t esc_stretch_tab[257]={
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
static const uint16_t esc_squash_tab[257]={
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
static int esc_stretch(int p12){
    int i=p12>>4; if(i>255)i=255; int f=p12&15;
    return esc_stretch_tab[i]+((esc_stretch_tab[i+1]-esc_stretch_tab[i])*f>>4); }
static int esc_squash(int logit){
    int x=logit+2048; if(x<0)x=0; if(x>4095)x=4095;
    int i=x>>4, f=x&15;
    return esc_squash_tab[i]+(((int)esc_squash_tab[i+1]-esc_squash_tab[i])*f>>4); }
static uint32_t esc_hash32(uint32_t x){
    x*=0x9E3779B1u; x^=x>>13; x*=0xC2B2AE35u; x^=x>>16; return x; }

/* adaptive probability table (count-scheduled adaptation) */
typedef struct { uint16_t *p; uint8_t *n; int size,s0,smax; } EscTab;
static void esc_tab_init(EscTab*t,int size,int s0,int smax){
    t->size=size; t->s0=s0; t->smax=smax;
    t->p=malloc(sizeof(uint16_t)*(size?size:1));
    t->n=calloc(size?size:1,1);
    for(int i=0;i<size;i++) t->p[i]=2048; }
static void esc_tab_free(EscTab*t){ free(t->p); free(t->n); }
static void esc_tab_update(EscTab*t,int idx,int bit){
    int s=t->s0; uint8_t n=t->n[idx];
    if(n>=4)s++; if(n>=16)s++; if(n>=64)s++; if(n>=192)s++;
    if(s>t->smax)s=t->smax;
    int diff=(bit<<12)-(int)t->p[idx];
    int d=diff>=0?(diff+(1<<(s-1)))>>s:-((-diff+(1<<(s-1)))>>s);
    int p=(int)t->p[idx]+d;
    if(p<8)p=8; if(p>4088)p=4088;
    t->p[idx]=(uint16_t)p;
    if(n<255)t->n[idx]=n+1; }

/* generic logistic mixer: NM models, weights per wctx, APM stage.
   Model 0 may be an external logit (host prob) instead of a table:
   pass ext_logit != ESC_NOEXT and keys[0] ignored. */
#define ESC_NOEXT 0x7FFFFFFF
typedef struct {
    int nm, nwctx, lr, mask, apm_on, freeze0;
    EscTab tab[14];
    int16_t *weights; /* [nwctx][nm] */
    EscTab apm;       /* [nwctx][33] */
} EscMixer;
/* parameter profiles, id carried in hdr22 wrapper byte 1 so decode
   matches encode; HP_ESC_PROFILE selects at encode (default 0).
   bit_mask/sym_mask bit i = model i enabled. */
static int g_esc_profile=0;
typedef struct { int bit_hostw,bit_lr,bit_s0,bit_mask,bit_prior_div;
                 int sym_lr,sym_s0,sym_mask,sym_prior_div,apm;
                 int v2,freeze0,sym_warm; } EscProfile;
static const EscProfile esc_profiles[]={
 /*0 v1*/      {96,16,3,0x3FF,1, 16,3,0xFFF,1,1},
 /*1 hot*/     {224,13,2,0x3FF,1, 13,2,0xFFF,2,1},
 /*2 sparse*/  {192,14,2,(1<<0)|(1<<1)|(1<<2)|(1<<3)|(1<<9),1,
                14,2,(1<<0)|(1<<1)|(1<<2)|(1<<4)|(1<<5)|(1<<10),1,1},
 /*3 hotter*/  {256,12,1,0x3FF,1, 12,1,0xFFF,2,1},
 /*4 noapm*/   {160,15,2,0x3FF,1, 15,2,0xFFF,1,0},
 /*5 mid*/     {224,14,2,0x3FF,1, 14,2,0xFFF,1,1},
 /*6 hostonly+hash*/ {224,13,2,(1<<0)|(1<<2)|(1<<3)|(1<<9),1,
                13,2,(1<<0)|(1<<1)|(1<<5)|(1<<10),2,1},
 /*7 symexact*/{224,13,2,0x3FF,1, 13,2,(1<<0)|(1<<1)|(1<<2)|(1<<3),1,1},
 /*8 hostonly*/{256,16,3,1,1, 16,3,(1<<0)|(1<<1),1,1},
 /*9 hostonly noapm*/{256,16,3,1,1, 16,3,(1<<0)|(1<<1),1,0},
 /*10 gentle*/ {256,19,4,0x3FF,4, 19,4,0xFFF,4,1},
 /*11 gentle2*/{256,18,4,0x3FF,2, 18,4,0xFFF,2,1},
 /*12 gentle3*/{224,18,4,0x3FF,4, 19,4,0xFFF,4,1},
 /*13 host+hash gentle*/{256,18,4,(1<<0)|(1<<2)|(1<<3)|(1<<9),2,
                18,4,(1<<0)|(1<<1)|(1<<2)|(1<<5)|(1<<10),2,1},
 /*14 v1 slowlr*/{96,19,4,0x3FF,1, 19,4,0xFFF,1,1},
 /*15 host288*/{288,18,4,0x3FF,4, 18,4,0xFFF,4,1},
 /*16 v2 spatial+hist*/{256,16,3,0x3FFF,1, 16,3,0xFFF,1,1,1,1},
 /*17 v2 slow*/{256,18,4,0x3FFF,1, 16,3,0xFFF,1,1,1,1},
 /*18 v2 spatial only*/{256,16,3,0x3FFF&~((1<<6)|(1<<7)|(1<<8)|(1<<13)),1,
                16,3,0xFFF,1,1,1,1},
 /*19 v2 host192*/{192,16,3,0x3FFF,1, 16,3,0xFFF,1,1,1,1},
 /*20 hostonly freeze*/{256,16,3,1,1, 16,3,(1<<0)|(1<<1),1,1,0,1},
 /*21 v2 lr15 s02*/{256,15,2,0x3FFF,1, 16,3,0xFFF,1,1,1,1},
 /*22 v2 noexact*/{256,16,3,0x3FFF&~(1<<1),1, 16,3,0xFFF,1,1,1,1},
 /*23 v2 hist only*/{256,16,3,(1<<0)|(1<<6)|(1<<7)|(1<<8)|(1<<13),1,
                16,3,0xFFF,1,1,1,1},
 /*24 hostonly freeze noapm*/{256,16,3,1,1, 16,3,(1<<0)|(1<<1),1,0,0,1},
 /*25 v2 host0*/{0,16,3,0x3FFF,1, 16,3,0xFFF,1,1,1,1},
 /*26 v2 host64*/{64,16,3,0x3FFF,1, 16,3,0xFFF,1,1,1,1},
 /*27 v2 host128 gentle*/{128,17,4,0x3FFF,2, 16,3,0xFFF,1,1,1,1},
 /*28 v2 spatial host128 gentle*/{128,17,4,
                0x3FFF&~((1<<6)|(1<<7)|(1<<8)|(1<<13)),2,
                16,3,0xFFF,1,1,1,1},
 /*29 v2 very gentle*/{256,20,5,0x3FFF,4, 16,3,0xFFF,1,1,1,1},
 /*30 v2 host0 spatial*/{0,16,3,0x3FFF&~((1<<6)|(1<<7)|(1<<8)|(1<<13)),1,
                16,3,0xFFF,1,1,1,1},
 /*31 v2 host256 noapm*/{256,16,3,0x3FFF,1, 16,3,0xFFF,1,0,1,1},
 /*32 v2 noapm lr14 s04 div2*/{256,14,4,0x3FFF,2, 16,3,0xFFF,1,0,1,1},
 /*33 v2 noapm lr13*/{256,13,3,0x3FFF,1, 16,3,0xFFF,1,0,1,1},
 /*34 v2 apm lr14 s05 div2*/{256,14,5,0x3FFF,2, 16,3,0xFFF,1,1,1,1},
 /*35 v2 noapm s05 div4*/{256,16,5,0x3FFF,4, 16,3,0xFFF,1,0,1,1},
 /*36 v2 noapm lr12*/{256,12,3,0x3FFF,1, 16,3,0xFFF,1,0,1,1},
 /*37 v3 spatial-hash*/{256,16,3,0x3FFF,1, 16,3,0xFFF,1,1,2,1},
 /*38 v3 noapm lr14*/{256,14,3,0x3FFF,1, 16,3,0xFFF,1,0,2,1},
 /*39 v3 sp only +host*/{256,16,3,(1<<0)|(1<<6)|(1<<7)|(1<<8)|(1<<13),1,
                16,3,0xFFF,1,1,2,1},
 /*40 v3 host128*/{128,16,3,0x3FFF,1, 16,3,0xFFF,1,1,2,1},
 /*41 v3 lr14 s04 div2 noapm*/{256,14,4,0x3FFF,2, 16,3,0xFFF,1,0,2,1},
 /*42 v3 host160 div4*/{160,16,3,0x3FFF,4, 16,3,0xFFF,1,1,2,1},
 /*43 v3 host192 div2*/{192,16,3,0x3FFF,2, 16,3,0xFFF,1,1,2,1},
 /*44 v2 host160 div4*/{160,16,3,0x3FFF,4, 16,3,0xFFF,1,1,1,1},
 /*45 sym warm*/{160,16,3,0x3FFF,4, 16,3,0xFFF,1,1,2,1,1},
 /*46 sym warm lr14*/{160,16,3,0x3FFF,4, 14,3,0xFFF,1,1,2,1,1},
 /*47 sym warm sparse*/{160,16,3,0x3FFF,4, 16,3,
                (1<<0)|(1<<1)|(1<<2)|(1<<4)|(1<<5)|(1<<10),1,1,2,1,1},
 /*48 sym warm s04 div2*/{160,16,3,0x3FFF,4, 16,4,0xFFF,2,1,2,1,1},
 /*49 extra-only*/{160,16,3,0x3FFF,4, 16,3,0xFFF,1,1,2,1,2},
 /*50 extra-only lr14 div2*/{160,16,3,0x3FFF,4, 14,3,0xFFF,2,1,2,1,2},
 /*51 extra-only sparse*/{160,16,3,0x3FFF,4, 16,3,
                (1<<0)|(1<<1)|(1<<2)|(1<<4)|(1<<5)|(1<<10),1,1,2,1,2},
 /*52 extra lr13 div2*/{160,16,3,0x3FFF,4, 13,3,0xFFF,2,1,2,1,2},
 /*53 extra lr12 div2*/{160,16,3,0x3FFF,4, 12,3,0xFFF,2,1,2,1,2},
 /*54 extra lr14 div4*/{160,16,3,0x3FFF,4, 14,3,0xFFF,4,1,2,1,2},
 /*55 extra lr14 div2 s04*/{160,16,3,0x3FFF,4, 14,4,0xFFF,2,1,2,1,2},
 /*56 extra lr14 div2 noapm*/{160,16,3,0x3FFF,4, 14,3,0xFFF,2,0,2,1,2},
 /*57 extra lr15 div2*/{160,16,3,0x3FFF,4, 15,3,0xFFF,2,1,2,1,2},
 /*58 extra lr14 div1*/{160,16,3,0x3FFF,4, 14,3,0xFFF,1,1,2,1,2},
 /*59 extra lr14 div2 sparse*/{160,16,3,0x3FFF,4, 14,3,
                (1<<0)|(1<<1)|(1<<2)|(1<<4)|(1<<5)|(1<<10),2,1,2,1,2},
 /*60 sparse lr13*/{160,16,3,0x3FFF,4, 13,3,
                (1<<0)|(1<<1)|(1<<2)|(1<<4)|(1<<5)|(1<<10),2,1,2,1,2},
 /*61 sparse lr15*/{160,16,3,0x3FFF,4, 15,3,
                (1<<0)|(1<<1)|(1<<2)|(1<<4)|(1<<5)|(1<<10),2,1,2,1,2},
 /*62 sparse lr14 div4*/{160,16,3,0x3FFF,4, 14,3,
                (1<<0)|(1<<1)|(1<<2)|(1<<4)|(1<<5)|(1<<10),4,1,2,1,2},
 /*63 sparse+prevctx*/{160,16,3,0x3FFF,4, 14,3,
                (1<<0)|(1<<1)|(1<<2)|(1<<4)|(1<<5)|(1<<10)|(1<<11),2,1,2,1,2},
 /*64 sparse+fam/run/ema*/{160,16,3,0x3FFF,4, 14,3,
                (1<<0)|(1<<1)|(1<<2)|(1<<3)|(1<<4)|(1<<5)|(1<<8)|(1<<9)|(1<<10),2,1,2,1,2},
 /*65 sparse no ctx>>2*/{160,16,3,0x3FFF,4, 14,3,
                (1<<0)|(1<<1)|(1<<4)|(1<<5)|(1<<10),2,1,2,1,2},
};
#define ESC_NPROFILE (int)(sizeof(esc_profiles)/sizeof(esc_profiles[0]))
static const EscProfile* esc_profile(void){
    int i=g_esc_profile;
    if(i<0||i>=ESC_NPROFILE)i=0;
    return &esc_profiles[i]; }
static void esc_mixer_init(EscMixer*m,int nm,const int*sizes,
                           const int*s0s,const int*smaxs,
                           const int*prior,int nwctx,int lr){
    memset(m,0,sizeof(*m)); m->nm=nm; m->nwctx=nwctx; m->lr=lr;
    m->mask=(1<<nm)-1; m->apm_on=1;
    for(int i=0;i<nm;i++) esc_tab_init(&m->tab[i],sizes[i],s0s[i],smaxs[i]);
    m->weights=malloc(sizeof(int16_t)*(size_t)nwctx*nm);
    for(int i=0;i<nwctx;i++) for(int j=0;j<nm;j++)
        m->weights[i*nm+j]=(int16_t)prior[j];
    esc_tab_init(&m->apm,nwctx*33,5,7);
    for(int i=0;i<nwctx;i++) for(int j=0;j<33;j++)
        m->apm.p[i*33+j]=(uint16_t)esc_squash((j-16)*128); }
static void esc_mixer_free(EscMixer*m){
    for(int i=0;i<m->nm;i++) esc_tab_free(&m->tab[i]);
    free(m->weights); esc_tab_free(&m->apm); }
static void esc_mix_bit(EscMixer*m,int wctx,const int*keys,int ext_logit,
                        Enc*enc,Dec*dec,int*bit){
    int logits[14]; int16_t *W=&m->weights[wctx*m->nm];
    int sum=0;
    for(int i=0;i<m->nm;i++){
        if(!(m->mask&(1<<i))){ logits[i]=0; continue; }
        logits[i]=(i==0&&ext_logit!=ESC_NOEXT)?ext_logit
                  :esc_stretch(m->tab[i].p[keys[i]]);
        sum+=W[i]*logits[i]; }
    int logit=sum>>8;
    int p_mix=esc_squash(logit);
    int x=logit+2048; if(x<0)x=0; if(x>4095)x=4095;
    int ai=x>>7; if(ai>31)ai=31; int af=x&127;
    int p=p_mix;
    if(m->apm_on){
        int p0=m->apm.p[wctx*33+ai], p1=m->apm.p[wctx*33+ai+1];
        p=p0+(((p1-p0)*af)>>7); }
    if(p<1)p=1; if(p>4095)p=4095;
    if(enc){
        uint32_t bound=(enc->range>>12)*(uint32_t)p;
        if(*bit){ enc->low+=enc->range-bound; enc->range=bound; }
        else enc->range-=bound;
        while(enc->range<0x1000000u){ enc->range<<=8; enc_shift(enc); }
    } else {
        uint32_t bound=(dec->range>>12)*(uint32_t)p;
        if(dec->code>=dec->range-bound){
            *bit=1; dec->code-=dec->range-bound; dec->range=bound;
        } else { *bit=0; dec->range-=bound; }
        while(dec->range<0x1000000u){
            dec->range<<=8; dec->code=(dec->code<<8)|dec_byte(dec); }
    }
    int err=(*bit<<12)-p_mix;
    for(int i=0;i<m->nm;i++){
        if(!(m->mask&(1<<i))) continue;
        if(i==0&&m->freeze0&&ext_logit!=ESC_NOEXT) continue;
        int dw=(int)(((int64_t)err*logits[i])>>m->lr);
        int w=W[i]+dw;
        if(w<-512)w=-512; if(w>1024)w=1024;
        W[i]=(int16_t)w;
        if(!(i==0&&ext_logit!=ESC_NOEXT))
            esc_tab_update(&m->tab[i],keys[i],*bit); }
    if(m->apm_on){
        esc_tab_update(&m->apm,wctx*33+ai,*bit);
        esc_tab_update(&m->apm,wctx*33+ai+1,*bit); } }

/* ---------- A) bit mixer (adaptive-binary hosts) ---------- */
/* prob-array registry: host init registers its adaptive prob arrays
   so the mixer can recover exact ctx/node from the prob pointer
   offset (spatial context the bit history cannot see). kind:
   1 cath residual probs, 6 cj residual probs (ctx layout
   ((ch*729+grad)*eb+errb)*pb+prevb, node=idx%24),
   2/3 casc esc layers, 4/5 casc tree layers, 7 generic small. */
typedef struct { uint16_t*base; size_t size; int kind,eb,pb; } EscBase;
static EscBase esc_bases[24]; static int esc_nbases=0;
static const EscBase* esc_last_base=NULL;
/* timeoutfix: registry entries outlive the trials that registered
   them (freed heap, dead stack frames). An unregistered prob array
   in a later esc trial can fall inside a stale range and get a
   kind/idx the decoder (fresh registry) never sees -> undecodable
   hdr22. Clear before every esc host trial/decode; hosts
   re-register their own bases during the trial. */
static void esc_bases_clear(void){
    esc_nbases=0; esc_last_base=NULL; }
static void esc_register_base(uint16_t*base,size_t size,int kind,int eb,int pb){
    if(!base||!size) return;
    /* overlap eviction: a reused allocation evicts stale
       other-kind entries intersecting the new range */
    for(int i=0;i<esc_nbases;){
        EscBase*b=&esc_bases[i];
        if(b->kind!=kind&&base<b->base+b->size&&b->base<base+size){
            esc_bases[i]=esc_bases[--esc_nbases];
            esc_last_base=NULL;
        } else i++; }
    for(int i=0;i<esc_nbases;i++)
        if(esc_bases[i].kind==kind){
            esc_bases[i].base=base; esc_bases[i].size=size;
            esc_bases[i].eb=eb; esc_bases[i].pb=pb;
            esc_last_base=NULL; return; }
    if(esc_nbases<24){
        esc_bases[esc_nbases].base=base; esc_bases[esc_nbases].size=size;
        esc_bases[esc_nbases].kind=kind; esc_bases[esc_nbases].eb=eb;
        esc_bases[esc_nbases].pb=pb; esc_nbases++; } }
/* spatial context set by host pass per pixel/sample (v3 models):
   sp1 = hash of neighbor values all channels, sp_ch_hash[ch] =
   hash of this channel's neighbors/predictor/prev-channel state,
   sp_ch = current channel (4 = joint/pixel-level bits). */
static uint32_t g_esc_sp1=0, g_esc_sp_ch_hash[5]={0,0,0,0,0};
static int g_esc_sp_ch=4;
static const EscBase* esc_lookup_base(uint16_t*prob,size_t*idx_out){
    if(esc_last_base&&prob>=esc_last_base->base&&
       (size_t)(prob-esc_last_base->base)<esc_last_base->size){
        *idx_out=(size_t)(prob-esc_last_base->base);
        return esc_last_base; }
    for(int i=0;i<esc_nbases;i++){
        EscBase*b=&esc_bases[i];
        if(prob>=b->base&&(size_t)(prob-b->base)<b->size){
            *idx_out=(size_t)(prob-b->base);
            esc_last_base=b; return b; } }
    *idx_out=0; return NULL; }
#define ESC_BIT_NM 14
typedef struct {
    EscMixer mx; int ready;
    uint32_t hist;      /* last 32 bits, newest in LSB */
    int run;            /* same-bit run length */
    int last_bit;
    int since1;         /* bits since last 1 */
    int density;        /* EMA of bit <<8 */
    long nbits;
} EscBitState;
static EscBitState g_esc_bit;
static void esc_bit_reset(void){
    if(g_esc_bit.ready) esc_mixer_free(&g_esc_bit.mx);
    memset(&g_esc_bit,0,sizeof(g_esc_bit));
    const EscProfile*pr=esc_profile();
    static const int sizes_v1[ESC_BIT_NM]={
        1,256*4,65536,262144,8*4,8*4,16*8,32768,8*4,262144,1,1,1,1};
    static const int sizes_v2[ESC_BIT_NM]={
        1,          /* 0 host prob logit (external) */
        524288,     /* 1 hash(kind,exact idx) clone */
        729*24,     /* 2 grad729 x node */
        4*8*16*3,   /* 3 ch x errb x prevb x nodegrp */
        4*81*3,     /* 4 ch x (q1,q2) x nodegrp */
        9*8*3,      /* 5 q3 x errb x nodegrp */
        256*4,      /* 6 prev8 x p_bk4 */
        65536,      /* 7 hash(prev16,p_bk2) */
        262144,     /* 8 hash(prev24) */
        16*24*4,    /* 9 kind x node x p_bk4 */
        262144,     /* 10 hash(ctx,prev8,nodegrp) */
        125*24,     /* 11 grad125 x node */
        4*729*3,    /* 12 ch x grad729 x nodegrp */
        262144};    /* 13 hash(prev32,p_bk2) */
    static const int sizes_v3[ESC_BIT_NM]={
        1,524288,729*24,4*8*16*3,4*81*3,9*8*3,
        524288,     /* 6 hash(sp1,nodegrp,ch) */
        262144,     /* 7 hash(sp_ch,nodegrp) */
        262144,     /* 8 hash(sp1,prev8) */
        16*24*4,262144,125*24,4*729*3,
        131072};    /* 13 hash(sp_ch,prev4) */
    const int*sizes=pr->v2==2?sizes_v3:pr->v2?sizes_v2:sizes_v1;
    int s0s[ESC_BIT_NM],smaxs[ESC_BIT_NM],prior[ESC_BIT_NM];
    static const int prior_v1[ESC_BIT_NM]={96,32,48,48,16,16,24,40,16,40,0,0,0,0};
    static const int prior_v2[ESC_BIT_NM]={256,48,40,32,24,16,16,24,24,16,24,24,32,16};
    const int*prior0=pr->v2?prior_v2:prior_v1;
    for(int i=0;i<ESC_BIT_NM;i++){
        s0s[i]=pr->bit_s0; smaxs[i]=pr->bit_s0+3;
        prior[i]=i==0?pr->bit_hostw:prior0[i]/pr->bit_prior_div; }
    esc_mixer_init(&g_esc_bit.mx,ESC_BIT_NM,sizes,s0s,smaxs,prior,
                   pr->v2?24:16,pr->bit_lr);
    g_esc_bit.mx.mask=pr->bit_mask; g_esc_bit.mx.apm_on=pr->apm;
    g_esc_bit.mx.freeze0=pr->freeze0;
    g_esc_bit.last_bit=-1;
    g_esc_bit.ready=1;
    g_esc_sp1=0; g_esc_sp_ch=4;
    for(int i=0;i<5;i++)g_esc_sp_ch_hash[i]=0; }
static int esc_bk8run(int v){ return v<=0?0:v==1?1:v==2?2:v<=4?3:
                                  v<=8?4:v<=16?5:v<=32?6:7; }
static int esc_bit_wctx(EscBitState*s,int host_p,uint16_t*prob){
    (void)s;
    if(!esc_profile()->v2)
        return ((host_p>>10)<<2)+((s->density>>6)&3);
    size_t idx; const EscBase*b=esc_lookup_base(prob,&idx);
    int kind=b?b->kind:0;
    int node=(kind==2||kind==3)?0:(int)(idx%24);
    int ng=node==0?0:node<12?1:2;
    int resid=(kind==1||kind==6)?0:1;
    return resid*12+ng*4+(host_p>>10); }
static void esc_bit_keys(EscBitState*s,int host_p,uint16_t*prob,
                         int keys[ESC_BIT_NM]){
    int pbk4=host_p>>10;            /* 0..3 */
    int pbk8=host_p>>9; if(pbk8>7)pbk8=7;
    int dbk=s->density>>5; if(dbk>7)dbk=7;   /* density 0..256 */
    keys[0]=0;
    if(!esc_profile()->v2){
        keys[1]=((int)(s->hist&0xFF))*4+pbk4;
        keys[2]=(int)(esc_hash32((s->hist&0xFFFF)^((uint32_t)(pbk4>>1)*0x9E3779B1u))&65535u);
        keys[3]=(int)(esc_hash32(s->hist&0xFFFFFFu)&262143u);
        keys[4]=esc_bk8run(s->run)*4+pbk4;
        keys[5]=dbk*4+pbk4;
        keys[6]=((int)(s->hist&0xF))*8+pbk8;
        keys[7]=(int)(esc_hash32((s->hist&0xFFF)^((uint32_t)dbk*0x85EBCA6Bu))&32767u);
        keys[8]=esc_bk8run(s->since1)*4+pbk4;
        keys[9]=(int)(esc_hash32(s->hist^((uint32_t)(pbk4>>1)*0xC2B2AE35u))&262143u);
        keys[10]=keys[11]=keys[12]=keys[13]=0;
        return; }
    size_t idx; const EscBase*b=esc_lookup_base(prob,&idx);
    int kind=b?b->kind:0, eb=b&&b->eb>0?b->eb:1, pb=b&&b->pb>0?b->pb:1;
    int node=(kind==2||kind==3)?0:(int)(idx%24);
    int ctx=(kind==2||kind==3)?(int)idx:(int)(idx/24);
    int ng=node==0?0:node<12?1:2;
    int prevb=0,errb=0,grad=0,ch=0;
    if(kind==1||kind==6){
        prevb=ctx%pb; errb=(ctx/pb)%eb;
        grad=(ctx/(pb*eb))%729; ch=(ctx/(pb*eb*729))&3;
    } else { grad=ctx%729; ch=(ctx/729)&3; errb=(ctx>>3)&7; prevb=ctx&15; }
    int q1=grad/81-4, q2=(grad/9)%9-4, q3=grad%9-4;
    int c1=q1<-2?-2:q1>2?2:q1, c2=q2<-2?-2:q2>2?2:q2,
        c3=q3<-2?-2:q3>2?2:q3;
    int grad125=((c1+2)*5+(c2+2))*5+(c3+2);
    if(errb>7)errb=7; if(prevb>15)prevb=15;
    keys[1]=(int)(esc_hash32((uint32_t)idx*0x9E3779B1u^
        (uint32_t)kind*0x85EBCA6Bu)&524287u);
    keys[2]=grad*24+node;
    keys[3]=((ch*8+errb)*16+prevb)*3+ng;
    keys[4]=(ch*81+(q1+4)*9+(q2+4))*3+ng;
    keys[5]=((q3+4)*8+errb)*3+ng;
    keys[6]=((int)(s->hist&0xFF))*4+pbk4;
    keys[7]=(int)(esc_hash32((s->hist&0xFFFF)^((uint32_t)(pbk4>>1)*0x9E3779B1u))&65535u);
    keys[8]=(int)(esc_hash32(s->hist&0xFFFFFFu)&262143u);
    keys[9]=((kind&15)*24+node)*4+pbk4;
    keys[10]=(int)(esc_hash32((uint32_t)ctx*0x9E3779B1u^
        (s->hist&0xFF)*0x85EBCA6Bu^(uint32_t)ng*0x27D4EB2Fu)&262143u);
    keys[11]=grad125*24+node;
    keys[12]=(ch*729+grad)*3+ng;
    keys[13]=(int)(esc_hash32(s->hist^((uint32_t)(pbk4>>1)*0xC2B2AE35u))&262143u);
    if(esc_profile()->v2==2){
        int spch=g_esc_sp_ch<0?4:g_esc_sp_ch>4?4:g_esc_sp_ch;
        uint32_t sph=g_esc_sp_ch_hash[spch];
        keys[6]=(int)(esc_hash32(g_esc_sp1^(uint32_t)ng*0x9E3779B1u^
            (uint32_t)spch*0x85EBCA6Bu)&524287u);
        keys[7]=(int)(esc_hash32(sph^(uint32_t)ng*0xC2B2AE35u)&262143u);
        keys[8]=(int)(esc_hash32(g_esc_sp1^(s->hist&0xFF)*0x27D4EB2Fu)&262143u);
        keys[13]=(int)(esc_hash32(sph^(s->hist&0xF)*0x165667B1u)&131071u);
    } }
static void esc_bit_observe(EscBitState*s,int bit){
    s->hist=(s->hist<<1)|(uint32_t)bit;
    if(bit==s->last_bit){ if(s->run<1024)s->run++; }
    else { s->run=1; s->last_bit=bit; }
    s->since1=bit?0:(s->since1<1024?s->since1+1:1024);
    s->density+=( ((bit<<8)-s->density) >> 5 );
    s->nbits++; }
/* adapt params replicate the host prob update exactly:
   *prob += ((bit<<12)-*prob)*num>>shift, clamp [floor,4096-floor] */
static void esc_bit_enc(Enc*e,uint16_t*prob,int bit,int shift,int num,int floor_){
    if(!g_esc_bit.ready) esc_bit_reset();
    int keys[ESC_BIT_NM]; esc_bit_keys(&g_esc_bit,*prob,prob,keys);
    int wctx=esc_bit_wctx(&g_esc_bit,*prob,prob);
    int b=bit;
    esc_mix_bit(&g_esc_bit.mx,wctx,keys,esc_stretch(*prob),e,NULL,&b);
    esc_bit_observe(&g_esc_bit,bit);
    *prob+=(int)((((bit<<12)-*prob)*num)>>shift);
    if(*prob<floor_)*prob=(uint16_t)floor_;
    if(*prob>4096-floor_)*prob=(uint16_t)(4096-floor_); }
static int esc_bit_dec(Dec*d,uint16_t*prob,int shift,int num,int floor_){
    if(!g_esc_bit.ready) esc_bit_reset();
    int keys[ESC_BIT_NM]; esc_bit_keys(&g_esc_bit,*prob,prob,keys);
    int wctx=esc_bit_wctx(&g_esc_bit,*prob,prob);
    int bit=0;
    esc_mix_bit(&g_esc_bit.mx,wctx,keys,esc_stretch(*prob),NULL,d,&bit);
    esc_bit_observe(&g_esc_bit,bit);
    *prob+=(int)((((bit<<12)-*prob)*num)>>shift);
    if(*prob<floor_)*prob=(uint16_t)floor_;
    if(*prob>4096-floor_)*prob=(uint16_t)(4096-floor_);
    return bit; }

/* ---------- B) symbol mixer (ans_build hosts) ---------- */
#define ESC_SYM_NM 12
typedef struct {
    EscMixer mx; int ready; int nctx;
    int prev_v, prev2_v, prev_ctx, prev2_ctx;
    int zero_run, same_run;
    int ema;            /* magnitude EMA <<4 */
    long nsym;
    Dec dec; int dec_ready;
    int err;
} EscSymState;
static EscSymState g_esc_sym;
static int esc_vbk(int v){ return v<=0?0:v==1?1:v==2?2:v<=4?3:v<=8?4:
                               v<=16?5:v<=32?6:v<=64?7:v<=128?8:
                               v<=512?9:10; }
static void esc_sym_init_state(EscSymState*s,int nctx){
    memset(s,0,sizeof(*s)); s->nctx=nctx;
    int sizes[ESC_SYM_NM];
    sizes[0]=5;                 /* bias nodegrp */
    sizes[1]=nctx*24;           /* exact ctx x node */
    sizes[2]=(nctx/4+1)*64;     /* ctx>>2 x node */
    sizes[3]=16*64;             /* ctx>>7 family x node */
    sizes[4]=11*2*64;           /* prev_v bk x prev parity x node */
    sizes[5]=262144;            /* hash(ctx,prev_v bk,prefix) */
    sizes[6]=131072;            /* hash(prev_v,prev2_v,prefix) */
    sizes[7]=16*11*5;           /* family x prev_v bk x nodegrp */
    sizes[8]=8*5;               /* zero/same run bk x nodegrp */
    sizes[9]=8*64;              /* ema bk x node */
    sizes[10]=262144;           /* hash(ctx,prev_v exact,prefix) */
    sizes[11]=(nctx)*5;         /* prev ctx x nodegrp */
    const EscProfile*pr=esc_profile();
    int s0s[ESC_SYM_NM],smaxs[ESC_SYM_NM],prior[ESC_SYM_NM];
    static const int smax0[ESC_SYM_NM]={7,6,7,7,7,5,5,6,7,7,5,6};
    static const int prior0[ESC_SYM_NM]={16,64,48,32,48,56,40,32,24,32,48,40};
    for(int i=0;i<ESC_SYM_NM;i++){
        s0s[i]=pr->sym_s0; smaxs[i]=pr->sym_s0+(smax0[i]-3);
        prior[i]=prior0[i]/pr->sym_prior_div; }
    esc_mixer_init(&s->mx,ESC_SYM_NM,sizes,s0s,smaxs,prior,20,pr->sym_lr);
    s->mx.mask=pr->sym_mask; s->mx.apm_on=pr->apm;
    s->prev_v=s->prev2_v=0; s->prev_ctx=s->prev2_ctx=0;
    s->ema=16; s->ready=1; }
static void esc_sym_free_state(EscSymState*s){
    if(s->ready) esc_mixer_free(&s->mx);
    s->ready=0; }
static void esc_sym_keys(EscSymState*s,int ctx,int node,int nodegrp,
                         int prefix,int keys[ESC_SYM_NM]){
    int fam=(ctx>>7)&15;
    int pvbk=esc_vbk(s->prev_v);
    int runbk=esc_bk8run(s->zero_run>s->same_run?s->zero_run:s->same_run);
    int emabk=esc_vbk(s->ema>>4); if(emabk>7)emabk=7;
    keys[0]=nodegrp;
    keys[1]=ctx*24+(node<24?node:23);
    int node64=node<63?node:63;
    keys[2]=(ctx>>2)*64+node64;
    keys[3]=fam*64+node64;
    keys[4]=(pvbk*2+(s->prev_v&1))*64+node64;
    keys[5]=(int)(esc_hash32((uint32_t)ctx*0x9E3779B1u^
        (uint32_t)pvbk*0x85EBCA6Bu^(uint32_t)prefix*0x27D4EB2Fu^
        (uint32_t)nodegrp*0xC2B2AE35u)&262143u);
    keys[6]=(int)(esc_hash32((uint32_t)(s->prev_v+1)*0x9E3779B1u^
        (uint32_t)(s->prev2_v+1)*0x85EBCA6Bu^
        (uint32_t)prefix*0x27D4EB2Fu^(uint32_t)nodegrp*0x165667B1u)&131071u);
    keys[7]=(fam*11+pvbk)*5+nodegrp;
    keys[8]=runbk*5+nodegrp;
    keys[9]=emabk*64+node64;
    keys[10]=(int)(esc_hash32((uint32_t)ctx*0xC2B2AE35u^
        (uint32_t)(s->prev_v+1)*0x9E3779B1u^
        (uint32_t)prefix*0x85EBCA6Bu^(uint32_t)nodegrp*0x27D4EB2Fu)&262143u);
    keys[11]=s->prev_ctx*5+nodegrp; }
/* code one merged value v>=0; enc!=NULL encodes, else decodes.
   Decomposition: nonzero / lsb / w=v>>1 nonzero+exponent+mantissa. */
static void esc_sym_value(EscSymState*s,int ctx,Enc*enc,Dec*dec,int*v){
    int prefix=1;
    int emabk=esc_vbk(s->ema>>4); if(emabk>3)emabk=3;
    #define ESC_BIT(node_,ng_,bit_) do{ \
        int keys_[ESC_SYM_NM]; \
        esc_sym_keys(s,ctx,node_,ng_,prefix,keys_); \
        int b_=(bit_); \
        esc_mix_bit(&s->mx,(ng_)*4+emabk,keys_,ESC_NOEXT,enc,dec,&b_); \
        prefix=(prefix<<1)|b_; (bit_)=b_; }while(0)
    int bit=enc?(*v!=0):0;
    ESC_BIT(0,0,bit);
    if(!bit){ if(!enc)*v=0; goto done; }
    bit=enc?(*v&1):0;
    ESC_BIT(1,1,bit);
    { int lsb=bit;
      int w=enc?(*v>>1):0;
      bit=enc?(w!=0):0;
      ESC_BIT(2,1,bit);
      if(!bit){ if(!enc)*v=lsb; goto done; }
      int e=0;
      if(enc){ while((1<<(e+1))<=w)e++; }
      for(int k=1;k<=24;k++){
          bit=enc?(e>=k):0;
          ESC_BIT(2+k,2,bit);
          if(!enc){ if(bit)e=k; else break; }
          else if(e<k) break; }
      if(e>24){ s->err=1; if(!enc)*v=0; goto done; }
      if(!enc) w=1<<e;
      for(int pos=0,j=e-1;j>=0;j--,pos++){
          bit=enc?((w>>j)&1):0;
          ESC_BIT(32+(e<<2)+(pos<3?pos:3),pos<2?3:4,bit);
          if(!enc&&bit) w|=1<<j; }
      if(!enc) *v=(w<<1)|lsb;
    }
done:
    #undef ESC_BIT
    if(!s->err){
        int vv=*v;
        s->zero_run=vv==0?(s->zero_run<1024?s->zero_run+1:1024):0;
        s->same_run=vv==s->prev_v?(s->same_run<1024?s->same_run+1:1024):0;
        int mag=vv>4096?4096:vv;
        s->ema+=(((mag<<4)-s->ema)>>5);
        s->prev2_v=s->prev_v; s->prev_v=vv;
        s->prev2_ctx=s->prev_ctx; s->prev_ctx=ctx;
        s->nsym++; } }

/* decomposition bit sequence of merged value v (must mirror
   esc_sym_value node order); returns bit count. */
static int esc_value_bits(int v,int*nodes,int*bits){
    int n=0;
    nodes[n]=0; bits[n++]=v!=0;
    if(!v) return n;
    nodes[n]=1; bits[n++]=v&1;
    int w=v>>1;
    nodes[n]=2; bits[n++]=w!=0;
    if(!w) return n;
    int e=0; while((1<<(e+1))<=w)e++;
    for(int k=1;k<=e;k++){ nodes[n]=2+k; bits[n++]=1; }
    if(e<24){ nodes[n]=3+e; bits[n++]=0; }
    for(int pos=0,j=e-1;j>=0;j--,pos++){
        nodes[n]=32+(e<<2)+(pos<3?pos:3); bits[n++]=(w>>j)&1; }
    return n; }
/* ESCM payload: 'E','S','C','M', ver, hyb_split, ctx4/palette byte,
   cache_bits, mtf, pred, xform, alpha u16, nctx u16, nsym u32,
   stream_len u32, cache_len u32, stream, cache_stream.
   Globals byte packing mirrors ans_build blob bytes 4..9 so host
   decoders see identical global state. */
static uint8_t *esc_ans_build(ASym*syms,size_t nsym,int nctx,int alpha_res,
                              Extra*extras,size_t nextra,
                              const uint8_t*cache_stream,size_t cache_len,
                              size_t*out_len){
    /* cache: K-sweep / seed-sweep ans_build calls repeat the same
       symbol sequence; escmix stream is K-independent. Key on
       buffer identity + content hash. */
    static ASym* c_syms; static size_t c_nsym; static Extra* c_extras;
    static size_t c_nextra; static uint64_t c_hash;
    static uint8_t* c_out; static size_t c_len; static int c_split;
    uint64_t hh=1469598103934665603ull;
    for(size_t i=0;i<nsym;i++){
        hh^=(uint64_t)(syms[i].sym|(syms[i].ctx<<16)|((uint64_t)(uint8_t)syms[i].prop<<40));
        hh*=1099511628211ull; }
    for(size_t i=0;i<nextra;i++){
        hh^=(uint64_t)extras[i].val|((uint64_t)extras[i].nbits<<32);
        hh*=1099511628211ull; }
    hh^=(uint64_t)cache_len*0x9E3779B1u^(uint64_t)(g_palette?128:0)^
        ((uint64_t)g_ctx4<<8)^((uint64_t)g_cache_bits<<16)^
        ((uint64_t)g_mtf_size<<24)^((uint64_t)g_pred<<32)^
        ((uint64_t)g_xform<<40)^((uint64_t)nctx<<48)^
        ((uint64_t)alpha_res<<56);
    if(cache_len) for(size_t i=0;i<cache_len;i++){
        hh^=cache_stream[i]; hh*=1099511628211ull; }
    if(c_out&&c_syms==syms&&c_nsym==nsym&&c_extras==extras&&
       c_nextra==nextra&&c_hash==hh&&c_split==g_hyb_split){
        uint8_t*out=malloc(c_len); memcpy(out,c_out,c_len);
        *out_len=c_len; return out; }
    EscSymState s; esc_sym_init_state(&s,nctx);
    /* warm-start: empirical per-(ctx,node) bit probs for models
       1 (exact) and 2 (ctx>>2), transmitted zstd-compressed */
    uint8_t*init_z=NULL; size_t init_zlen=0,init_raw_len=0;
    int warm=esc_profile()->sym_warm;
    if(warm){
        int n1=nctx*24, n2=(nctx/4+1)*64;
        int*ones1=calloc(n1,4),*tot1=calloc(n1,4);
        int*ones2=calloc(n2,4),*tot2=calloc(n2,4);
        size_t ei2=0;
        for(size_t i=0;i<nsym;i++){
            int v;
            if(syms[i].prop==1){
                int t=syms[i].sym,sp=g_hyb_split,direct=1<<sp;
                if(t<direct)v=t;
                else{ int u=t-direct,e=sp+(u>>sp),top=u&(direct-1);
                      uint32_t extra=0;
                      if(e>sp&&ei2<nextra)extra=extras[ei2++].val;
                      v=(int)(((uint32_t)(direct+top)<<(e-sp))|extra); }
            } else v=syms[i].sym;
            int nodes[64],bits[64];
            int nb=esc_value_bits(v,nodes,bits);
            for(int q=0;q<nb;q++){
                int nd=nodes[q]<23?nodes[q]:23;
                int k1=syms[i].ctx*24+nd;
                tot1[k1]++; ones1[k1]+=bits[q];
                int nd64=nodes[q]<63?nodes[q]:63;
                int k2=(syms[i].ctx>>2)*64+nd64;
                tot2[k2]++; ones2[k2]+=bits[q];
            }
        }
        init_raw_len=(size_t)n1+n2;
        uint8_t*init_raw=calloc(init_raw_len,1);
        for(int i=0;i<n1;i++) if(tot1[i]){
            int p=(int)(((long)(ones1[i]+1)*4096)/(tot1[i]+2));
            if(p<16)p=16; if(p>4080)p=4080;
            init_raw[i]=(uint8_t)(p>>4);
            s.mx.tab[1].p[i]=(uint16_t)((init_raw[i]<<4)|8);
            s.mx.tab[1].n[i]=64;
        }
        for(int i=0;i<n2;i++) if(tot2[i]){
            int p=(int)(((long)(ones2[i]+1)*4096)/(tot2[i]+2));
            if(p<16)p=16; if(p>4080)p=4080;
            init_raw[n1+i]=(uint8_t)(p>>4);
            s.mx.tab[2].p[i]=(uint16_t)((init_raw[n1+i]<<4)|8);
            s.mx.tab[2].n[i]=64;
        }
        size_t zcap=ZSTD_compressBound(init_raw_len);
        init_z=malloc(zcap);
        init_zlen=ZSTD_compress(init_z,zcap,init_raw,init_raw_len,19);
        free(init_raw); free(ones1); free(tot1); free(ones2); free(tot2);
    }
    Enc enc={0}; enc.range=0xFFFFFFFFu; enc.cache=0; enc.cache_len=1;
    size_t ei=0;
    for(size_t i=0;i<nsym;i++){
        int v;
        if(syms[i].prop==1){
            /* hybrid sym: recombine token + extra into merged value */
            int t=syms[i].sym, sp=g_hyb_split, direct=1<<sp;
            if(t<direct) v=t;
            else {
                int u=t-direct, e=sp+(u>>sp), top=u&(direct-1);
                uint32_t extra=0;
                if(e>sp){
                    if(ei>=nextra){ v=0; }
                    else { extra=extras[ei].val; ei++; }
                }
                v=(int)(((uint32_t)(direct+top)<<(e-sp))|extra);
            }
        } else v=syms[i].sym;
        esc_sym_value(&s,syms[i].ctx,&enc,NULL,&v);
    }
    for(int k=0;k<5;k++) enc_shift(&enc);
    esc_sym_free_state(&s);
    size_t hdr=4+1+6+2+2+4+4+4+(warm?8+init_zlen:0);
    size_t total=hdr+enc.out_len+cache_len;
    uint8_t*out=malloc(total); size_t op=0;
    out[op++]='E'; out[op++]='S'; out[op++]='C'; out[op++]='M';
    out[op++]=(uint8_t)(warm?2:1);
    out[op++]=(uint8_t)g_hyb_split;
    out[op++]=(uint8_t)(g_ctx4|(g_palette?128:0));
    out[op++]=(uint8_t)g_cache_bits;
    out[op++]=(uint8_t)g_mtf_size;
    out[op++]=(uint8_t)g_pred;
    out[op++]=(uint8_t)g_xform;
    out[op++]=alpha_res&0xFF; out[op++]=(alpha_res>>8)&0xFF;
    out[op++]=nctx&0xFF; out[op++]=(nctx>>8)&0xFF;
    uint32_t v32=(uint32_t)nsym; memcpy(out+op,&v32,4); op+=4;
    v32=(uint32_t)enc.out_len; memcpy(out+op,&v32,4); op+=4;
    v32=(uint32_t)cache_len; memcpy(out+op,&v32,4); op+=4;
    if(warm){
        v32=(uint32_t)init_zlen; memcpy(out+op,&v32,4); op+=4;
        v32=(uint32_t)init_raw_len; memcpy(out+op,&v32,4); op+=4;
        memcpy(out+op,init_z,init_zlen); op+=init_zlen;
        free(init_z);
    }
    memcpy(out+op,enc.out,enc.out_len); op+=enc.out_len;
    if(cache_len) memcpy(out+op,cache_stream,cache_len);
    free(enc.out);
    free(c_out); c_out=malloc(total); memcpy(c_out,out,total);
    c_len=total; c_syms=syms; c_nsym=nsym; c_extras=extras;
    c_nextra=nextra; c_hash=hh; c_split=g_hyb_split;
    if(getenv("HP_ESCMIX_DEBUG"))
        fprintf(stderr,"escmix ans nsym=%zu stream=%zu total=%zu\n",
                nsym,enc.out_len,total);
    *out_len=total;
    return out; }
typedef struct { int nctx,alpha; const uint8_t*stream; size_t stream_len;
                 const uint8_t*cache; size_t cache_len; } EscHdr;
static int esc_ans_parse(const uint8_t*data,size_t len,EscHdr*eh){
    if(len<27||memcmp(data,"ESCM",4)||(data[4]!=1&&data[4]!=2)) return 0;
    g_hyb_split=data[5]&7;
    g_ctx4=data[6]&1; g_palette=(data[6]>>7)&1;
    g_cache_bits=data[7]; g_mtf_size=data[8];
    g_pred=data[9]; g_xform=data[10];
    eh->alpha=data[11]|(data[12]<<8);
    eh->nctx=data[13]|(data[14]<<8);
    uint32_t nsym,sl,cl;
    memcpy(&nsym,data+15,4); memcpy(&sl,data+19,4); memcpy(&cl,data+23,4);
    (void)nsym;
    if(eh->nctx<1||eh->nctx>8192||eh->alpha<1||eh->alpha>8192) return 0;
    size_t off=27;
    uint32_t izl=0,irl=0;
    if(data[4]==2){
        if(len<35) return 0;
        memcpy(&izl,data+27,4); memcpy(&irl,data+31,4);
        off=35+(size_t)izl;
    }
    if(off+(size_t)sl+cl>len) return 0;
    eh->stream=data+off; eh->stream_len=sl;
    eh->cache=data+off+sl; eh->cache_len=cl;
    /* arm symbol decoder; rans_dec_init consumes ap.ans next */
    esc_sym_free_state(&g_esc_sym);
    esc_sym_init_state(&g_esc_sym,eh->nctx);
    if(data[4]==2){
        int n1=eh->nctx*24, n2=(eh->nctx/4+1)*64;
        if(irl!=(uint32_t)(n1+n2)) return 0;
        uint8_t*init_raw=malloc(irl?irl:1);
        if(ZSTD_isError(ZSTD_decompress(init_raw,irl,data+35,izl))){
            free(init_raw); return 0; }
        for(int i=0;i<n1;i++) if(init_raw[i]){
            g_esc_sym.mx.tab[1].p[i]=(uint16_t)((init_raw[i]<<4)|8);
            g_esc_sym.mx.tab[1].n[i]=64; }
        for(int i=0;i<n2;i++) if(init_raw[n1+i]){
            g_esc_sym.mx.tab[2].p[i]=(uint16_t)((init_raw[n1+i]<<4)|8);
            g_esc_sym.mx.tab[2].n[i]=64; }
        free(init_raw);
    }
    g_esc_sym.dec_ready=0; g_esc_sym.err=0;
    g_esc_stash_valid=0;
    return 1; }
static void esc_sym_dec_init(const uint8_t*data,size_t len){
    dec_init(&g_esc_sym.dec,data,len);
    g_esc_sym.dec_ready=1; }
/* extra-only mode: rANS tokens unchanged, mixer codes the raw
   extra (mantissa) bits with exact-ctx / prev-sym contexts. */
/* g_esc_extra_mode defined in holopress6.c fwd block */
static void esc_extra_observe(EscSymState*s,int ctx,int v){
    s->zero_run=v==0?(s->zero_run<1024?s->zero_run+1:1024):0;
    s->same_run=v==s->prev_v?(s->same_run<1024?s->same_run+1:1024):0;
    int mag=v>4096?4096:v;
    s->ema+=(((mag<<4)-s->ema)>>5);
    s->prev2_v=s->prev_v; s->prev_v=v;
    s->prev2_ctx=s->prev_ctx; s->prev_ctx=ctx;
    s->nsym++; }
static void esc_extra_bit(EscSymState*s,int ctx,int t,int nb,int pos,
                          Enc*enc,Dec*dec,int*bit){
    int node=40+pos+(nb<<2); if(node>63)node=63;
    int keys[ESC_SYM_NM];
    esc_sym_keys(s,ctx,node,4,t+1,keys);
    int emabk=esc_vbk(s->ema>>4); if(emabk>3)emabk=3;
    esc_mix_bit(&s->mx,16+emabk,keys,ESC_NOEXT,enc,dec,bit); }
static uint8_t* esc_extra_encode(ASym*syms,size_t nsym,int nctx,
                                 Extra*extras,size_t nextra,
                                 size_t*out_len){
    EscSymState s; esc_sym_init_state(&s,nctx);
    Enc enc={0}; enc.range=0xFFFFFFFFu; enc.cache=0; enc.cache_len=1;
    size_t ei=0;
    for(size_t i=0;i<nsym;i++){
        int v;
        if(syms[i].prop==1){
            int t=syms[i].sym,sp=g_hyb_split,direct=1<<sp;
            if(t<direct)v=t;
            else{ int u=t-direct,e=sp+(u>>sp),top=u&(direct-1);
                  int nb=e-sp; uint32_t extra=0;
                  if(nb>0&&ei<nextra)extra=extras[ei++].val;
                  v=(int)(((uint32_t)(direct+top)<<nb)|extra);
                  for(int pos=0,j=nb-1;j>=0;j--,pos++){
                      int bit=(extra>>j)&1;
                      esc_extra_bit(&s,syms[i].ctx,t,nb,pos,
                                    &enc,NULL,&bit); } }
        } else v=syms[i].sym;
        esc_extra_observe(&s,syms[i].ctx,v);
    }
    for(int k=0;k<5;k++)enc_shift(&enc);
    esc_sym_free_state(&s);
    *out_len=enc.out_len;
    return enc.out; }
static void esc_extra_observe_plain(int ctx,int v){
    esc_extra_observe(&g_esc_sym,ctx,v); }
static void esc_extra_arm(int nctx,const uint8_t*stream,size_t len){
    esc_sym_free_state(&g_esc_sym);
    esc_sym_init_state(&g_esc_sym,nctx);
    dec_init(&g_esc_sym.dec,stream,len);
    g_esc_sym.dec_ready=1; g_esc_sym.err=0;
    g_esc_extra_mode=1; g_esc_stash_valid=0; }
static int esc_extra_hyb_decode(int t){
    int sp=g_hyb_split,direct=1<<sp;
    if(t<direct){ esc_extra_observe(&g_esc_sym,g_esc_ctx,t); return t; }
    int u=t-direct,e=sp+(u>>sp),top=u&(direct-1),nb=e-sp;
    uint32_t extra=0;
    for(int pos=0,j=nb-1;j>=0;j--,pos++){
        int bit=0;
        esc_extra_bit(&g_esc_sym,g_esc_ctx,t,nb,pos,
                      NULL,&g_esc_sym.dec,&bit);
        if(bit)extra|=1u<<j; }
    int v=(int)(((uint32_t)(direct+top)<<nb)|extra);
    esc_extra_observe(&g_esc_sym,g_esc_ctx,v);
    return v; }
static int esc_dec_sym(void){
    /* decode one merged value at g_esc_ctx. Hybrid sym (g_esc_hyb,
       set by host decode site): return hybrid token, stash merged
       value for hyb_decode. Plain sym: return value itself. */
    if(!g_esc_sym.ready||g_esc_sym.err) return 0;
    int ctx=g_esc_ctx;
    if(ctx<0)ctx=0; if(ctx>=g_esc_sym.nctx)ctx=g_esc_sym.nctx-1;
    int v=0;
    esc_sym_value(&g_esc_sym,ctx,NULL,&g_esc_sym.dec,&v);
    if(g_esc_sym.err) return 0;
    if(!g_esc_hyb){ g_esc_stash_valid=0; return v; }
    g_esc_stash_v=v; g_esc_stash_valid=1;
    uint32_t ex; int nb;
    return hyb_token(v,&ex,&nb); }
