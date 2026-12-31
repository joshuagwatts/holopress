/* ---------- bitmix: full context-mixing bit engine (work-bitmix,
   hdr[3]=28, archive tier only) ----------
   Creator: Joshua Garrett Watts / Holowatts. Clean-room integer
   reimplementation of PAQ/fm4-CLASS ideas only (logistic context
   mixing, APM/SSE calibration, match + successor models, indirect
   contexts, LMS/OLS predictor); no PAQ/fm4/libjxl/AGPL/GPL code
   read or copied, no Grok code run. Decode is integer/fixed-point
   only (stretch/squash tables generated offline by gen_tables.py;
   no float/libm in decode path; HP_BITMIX_STATS encode-only meter
   is the sole log2 user).

   Per pixel: candidate-copy bits (12 candidates, deduped: W / N /
   4-entry MRU successor slots of hash(W,N) / match continuation /
   NW / NE / successor-of-W / successor-of-N / succW slot1, order
   cfg5), palette bit + palette-id bits MSB->LSB (static
   first-appearance palette cap 2048, id-bit source models from
   succ/match/N/W ids; cfg5 bit6 off = MTF gamma position instead),
   then per-channel residual bits (nonzero/sign/exp-unary/mantissa)
   vs MED + adaptive OLS taps (W,N,NW,NE,WW,NN deviations, per
   channel x activity, slow LMS) + gradient-class bias. Every bit
   through one logistic mixer of 32 adaptive probability models
   (stage/node, neighbor bits, grad729, activity x prev-residual,
   exact neighbor-color hashes, neighbor-residual hashes,
   prev-channel, match/successor/W-res/N-res source models,
   candidate vote, predictor disagreement, error-EMA, equality/
   run, column, indirect residual, prev-channel value), fp64
   weights per stage x activity split, gradient update on pre-APM
   probability, two APM/SSE stages, 14-bit probs into the existing
   binary range coder. Table adaptation sh=2+rate + count bonus.
   Payload: [cfg][cfg2][cfg3][cfg4][cfg5][cfg6][mask32]
   [constmask][const int16s][stream]; hdr[8]=1 guard. Tournament
   candidate only under HP_BITMIX=1 at archive tier; min-selection
   vs merge8 winner => never-worse by construction.
   HP_BITMIX_ONLY=1 = isolation, HP_BITMIX_CFG forces one trial. */
static const int16_t bm_stretch_tab[1025]={
-1708,-1220,-1098,-1026,-975,-936,-904,-876,-853,-832,-813,-796,-781,-766,-753,-741,
-729,-718,-708,-698,-689,-680,-672,-664,-656,-649,-642,-635,-629,-622,-616,-610,
-604,-599,-593,-588,-583,-578,-573,-568,-564,-559,-555,-550,-546,-542,-538,-534,
-530,-526,-523,-519,-515,-512,-508,-505,-502,-498,-495,-492,-489,-486,-483,-480,
-477,-474,-471,-468,-465,-462,-460,-457,-454,-452,-449,-447,-444,-442,-439,-437,
-434,-432,-430,-427,-425,-423,-421,-418,-416,-414,-412,-410,-408,-405,-403,-401,
-399,-397,-395,-393,-391,-389,-387,-386,-384,-382,-380,-378,-376,-374,-373,-371,
-369,-367,-366,-364,-362,-360,-359,-357,-355,-354,-352,-350,-349,-347,-346,-344,
-342,-341,-339,-338,-336,-335,-333,-332,-330,-329,-327,-326,-324,-323,-321,-320,
-319,-317,-316,-314,-313,-312,-310,-309,-307,-306,-305,-303,-302,-301,-299,-298,
-297,-296,-294,-293,-292,-290,-289,-288,-287,-285,-284,-283,-282,-280,-279,-278,
-277,-276,-274,-273,-272,-271,-270,-268,-267,-266,-265,-264,-263,-261,-260,-259,
-258,-257,-256,-255,-254,-252,-251,-250,-249,-248,-247,-246,-245,-244,-243,-242,
-241,-240,-238,-237,-236,-235,-234,-233,-232,-231,-230,-229,-228,-227,-226,-225,
-224,-223,-222,-221,-220,-219,-218,-217,-216,-215,-214,-213,-212,-211,-210,-209,
-208,-207,-206,-205,-205,-204,-203,-202,-201,-200,-199,-198,-197,-196,-195,-194,
-193,-192,-192,-191,-190,-189,-188,-187,-186,-185,-184,-183,-183,-182,-181,-180,
-179,-178,-177,-176,-175,-175,-174,-173,-172,-171,-170,-169,-169,-168,-167,-166,
-165,-164,-163,-163,-162,-161,-160,-159,-158,-158,-157,-156,-155,-154,-153,-153,
-152,-151,-150,-149,-148,-148,-147,-146,-145,-144,-144,-143,-142,-141,-140,-140,
-139,-138,-137,-136,-136,-135,-134,-133,-132,-132,-131,-130,-129,-128,-128,-127,
-126,-125,-125,-124,-123,-122,-121,-121,-120,-119,-118,-118,-117,-116,-115,-115,
-114,-113,-112,-112,-111,-110,-109,-108,-108,-107,-106,-105,-105,-104,-103,-102,
-102,-101,-100,-100,-99,-98,-97,-97,-96,-95,-94,-94,-93,-92,-91,-91,
-90,-89,-88,-88,-87,-86,-86,-85,-84,-83,-83,-82,-81,-80,-80,-79,
-78,-78,-77,-76,-75,-75,-74,-73,-73,-72,-71,-70,-70,-69,-68,-68,
-67,-66,-65,-65,-64,-63,-63,-62,-61,-60,-60,-59,-58,-58,-57,-56,
-55,-55,-54,-53,-53,-52,-51,-51,-50,-49,-48,-48,-47,-46,-46,-45,
-44,-44,-43,-42,-41,-41,-40,-39,-39,-38,-37,-37,-36,-35,-34,-34,
-33,-32,-32,-31,-30,-30,-29,-28,-28,-27,-26,-25,-25,-24,-23,-23,
-22,-21,-21,-20,-19,-19,-18,-17,-17,-16,-15,-14,-14,-13,-12,-12,
-11,-10,-10,-9,-8,-8,-7,-6,-6,-5,-4,-3,-3,-2,-1,-1,
0,1,1,2,3,3,4,5,6,6,7,8,8,9,10,10,
11,12,12,13,14,14,15,16,17,17,18,19,19,20,21,21,
22,23,23,24,25,25,26,27,28,28,29,30,30,31,32,32,
33,34,34,35,36,37,37,38,39,39,40,41,41,42,43,44,
44,45,46,46,47,48,48,49,50,51,51,52,53,53,54,55,
55,56,57,58,58,59,60,60,61,62,63,63,64,65,65,66,
67,68,68,69,70,70,71,72,73,73,74,75,75,76,77,78,
78,79,80,80,81,82,83,83,84,85,86,86,87,88,88,89,
90,91,91,92,93,94,94,95,96,97,97,98,99,100,100,101,
102,102,103,104,105,105,106,107,108,108,109,110,111,112,112,113,
114,115,115,116,117,118,118,119,120,121,121,122,123,124,125,125,
126,127,128,128,129,130,131,132,132,133,134,135,136,136,137,138,
139,140,140,141,142,143,144,144,145,146,147,148,148,149,150,151,
152,153,153,154,155,156,157,158,158,159,160,161,162,163,163,164,
165,166,167,168,169,169,170,171,172,173,174,175,175,176,177,178,
179,180,181,182,183,183,184,185,186,187,188,189,190,191,192,192,
193,194,195,196,197,198,199,200,201,202,203,204,205,205,206,207,
208,209,210,211,212,213,214,215,216,217,218,219,220,221,222,223,
224,225,226,227,228,229,230,231,232,233,234,235,236,237,238,240,
241,242,243,244,245,246,247,248,249,250,251,252,254,255,256,257,
258,259,260,261,263,264,265,266,267,268,270,271,272,273,274,276,
277,278,279,280,282,283,284,285,287,288,289,290,292,293,294,296,
297,298,299,301,302,303,305,306,307,309,310,312,313,314,316,317,
319,320,321,323,324,326,327,329,330,332,333,335,336,338,339,341,
342,344,346,347,349,350,352,354,355,357,359,360,362,364,366,367,
369,371,373,374,376,378,380,382,384,386,387,389,391,393,395,397,
399,401,403,405,408,410,412,414,416,418,421,423,425,427,430,432,
434,437,439,442,444,447,449,452,454,457,460,462,465,468,471,474,
477,480,483,486,489,492,495,498,502,505,508,512,515,519,523,526,
530,534,538,542,546,550,555,559,564,568,573,578,583,588,593,599,
604,610,616,622,629,635,642,649,656,664,672,680,689,698,708,718,
729,741,753,766,781,796,813,832,853,876,904,936,975,1026,1098,1220,
1708,
};
static const uint16_t bm_squash_tab[1025]={
2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,
2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,
2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,
2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,
2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,
2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,
2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,
2,2,2,2,2,2,2,2,2,2,2,2,2,2,3,3,
3,3,3,3,3,3,3,3,3,3,3,3,3,4,4,4,
4,4,4,4,4,4,4,4,5,5,5,5,5,5,5,5,
5,6,6,6,6,6,6,6,7,7,7,7,7,7,8,8,
8,8,8,8,9,9,9,9,9,10,10,10,10,11,11,11,
11,12,12,12,12,13,13,13,14,14,14,15,15,15,16,16,
16,17,17,17,18,18,19,19,20,20,21,21,21,22,22,23,
24,24,25,25,26,26,27,28,28,29,29,30,31,32,32,33,
34,35,35,36,37,38,39,40,41,41,42,43,44,45,46,47,
49,50,51,52,53,54,56,57,58,60,61,62,64,65,67,68,
70,71,73,75,76,78,80,82,84,86,87,89,92,94,96,98,
100,102,105,107,110,112,115,117,120,123,126,128,131,134,137,141,
144,147,150,154,157,161,165,168,172,176,180,184,188,193,197,201,
206,211,215,220,225,230,236,241,246,252,258,264,269,276,282,288,
295,301,308,315,322,329,337,344,352,360,368,376,385,394,402,411,
421,430,440,449,460,470,480,491,502,513,524,536,548,560,573,585,
598,612,625,639,653,667,682,697,712,728,744,760,777,794,811,829,
847,866,884,904,923,943,964,984,1006,1027,1049,1072,1095,1118,1142,1167,
1192,1217,1243,1269,1296,1323,1351,1380,1409,1438,1468,1499,1530,1562,1595,1628,
1661,1695,1730,1766,1802,1839,1876,1914,1953,1992,2033,2073,2115,2157,2200,2244,
2288,2333,2379,2426,2473,2521,2570,2620,2670,2721,2773,2826,2879,2934,2989,3045,
3102,3159,3217,3277,3337,3397,3459,3521,3585,3649,3714,3779,3846,3913,3981,4050,
4120,4190,4261,4334,4406,4480,4554,4629,4705,4782,4859,4937,5016,5095,5176,5256,
5338,5420,5503,5586,5670,5755,5840,5925,6012,6098,6186,6273,6362,6450,6539,6629,
6719,6809,6900,6991,7082,7173,7265,7357,7449,7542,7634,7727,7820,7913,8006,8099,
8192,8285,8378,8471,8564,8657,8750,8842,8935,9027,9119,9211,9302,9393,9484,9575,
9665,9755,9845,9934,10022,10111,10198,10286,10372,10459,10544,10629,10714,10798,10881,10964,
11046,11128,11208,11289,11368,11447,11525,11602,11679,11755,11830,11904,11978,12050,12123,12194,
12264,12334,12403,12471,12538,12605,12670,12735,12799,12863,12925,12987,13047,13107,13167,13225,
13282,13339,13395,13450,13505,13558,13611,13663,13714,13764,13814,13863,13911,13958,14005,14051,
14096,14140,14184,14227,14269,14311,14351,14392,14431,14470,14508,14545,14582,14618,14654,14689,
14723,14756,14789,14822,14854,14885,14916,14946,14975,15004,15033,15061,15088,15115,15141,15167,
15192,15217,15242,15266,15289,15312,15335,15357,15378,15400,15420,15441,15461,15480,15500,15518,
15537,15555,15573,15590,15607,15624,15640,15656,15672,15687,15702,15717,15731,15745,15759,15772,
15786,15799,15811,15824,15836,15848,15860,15871,15882,15893,15904,15914,15924,15935,15944,15954,
15963,15973,15982,15990,15999,16008,16016,16024,16032,16040,16047,16055,16062,16069,16076,16083,
16089,16096,16102,16108,16115,16120,16126,16132,16138,16143,16148,16154,16159,16164,16169,16173,
16178,16183,16187,16191,16196,16200,16204,16208,16212,16216,16219,16223,16227,16230,16234,16237,
16240,16243,16247,16250,16253,16256,16258,16261,16264,16267,16269,16272,16274,16277,16279,16282,
16284,16286,16288,16290,16292,16295,16297,16298,16300,16302,16304,16306,16308,16309,16311,16313,
16314,16316,16317,16319,16320,16322,16323,16324,16326,16327,16328,16330,16331,16332,16333,16334,
16335,16337,16338,16339,16340,16341,16342,16343,16343,16344,16345,16346,16347,16348,16349,16349,
16350,16351,16352,16352,16353,16354,16355,16355,16356,16356,16357,16358,16358,16359,16359,16360,
16360,16361,16362,16362,16363,16363,16363,16364,16364,16365,16365,16366,16366,16367,16367,16367,
16368,16368,16368,16369,16369,16369,16370,16370,16370,16371,16371,16371,16372,16372,16372,16372,
16373,16373,16373,16373,16374,16374,16374,16374,16375,16375,16375,16375,16375,16376,16376,16376,
16376,16376,16376,16377,16377,16377,16377,16377,16377,16378,16378,16378,16378,16378,16378,16378,
16379,16379,16379,16379,16379,16379,16379,16379,16379,16380,16380,16380,16380,16380,16380,16380,
16380,16380,16380,16380,16381,16381,16381,16381,16381,16381,16381,16381,16381,16381,16381,16381,
16381,16381,16381,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,
16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,
16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,
16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,
16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,
16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,
16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,
16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,16382,
16382,
};
#define BM_NM 32
#define BM_NSTAGE 128
#define BM_NWCTX 256
static const int bm_sizes[BM_NM]={
    1<<16,1<<15,1<<17,1<<15,1<<20,1<<19,1<<19,1<<18,
    1<<19,1<<18,1<<18,1<<16,1<<12,1<<13,1<<13,1<<13,
    1<<14,1<<15,1<<15,1<<17,1<<14,1<<18,1<<19,1<<18,
    1<<18,1<<15,1<<20,1<<18,1<<18,1<<16,1<<19,1<<14};
typedef struct { uint16_t *p; uint8_t *n; } BmTab;
typedef struct { uint64_t key; uint32_t val[4]; uint32_t pos; } BmSEnt;
typedef struct {
    BmTab tab[BM_NM]; BmTab apm1, apm2;
    int16_t wgt[BM_NWCTX][BM_NM]; /* fp64: 512 = weight 8 */
    BmSEnt *smap[3]; /* 0:(W,N) 1:W 2:N */
    uint32_t *mtf; int mtfsz, mtfn, mtfmaxpos;
    int xf, rate, wshift, olsshift, actsplit, copyon;
    int olsinit, biasfast, predbase;
    int copymask, baserule, cprof;
    int mtflimit, runext, pend, pend_ci;
    int copyorder, possrc, transpose, noslots, idcode;
    int iddelta, actall;
    uint32_t *idmap_c; int *idmap_v;
    long pend_off;
    int constch[4], constval[4];
    unsigned mask;
    Enc *enc; Dec *dec;
    /* predictor state */
    int16_t olsw[4][8][6];
    int16_t bias[4][27];
    int ema[4];
    int16_t *resrow[3];
    int *vrun;
    int32_t *indres; /* indirect: last residual under hash(W,N,ch) */
    /* match state */
    long match_off; int match_len;
    /* per-pixel context */
    uint32_t cW,cN,cNW,cNE,cWW,cNN,succ[3],matchpx;
    int succ_hit[3], eqbits, runbk, gradbk, actbk;
    uint32_t hbase[10];
    int x, y, w;
    /* per-channel context (set before literal bits) */
    int ch, sc, node, pred, med, spreadbk, prevres, prevchv;
    int wv,nv,nwv,nev,wwv,nnv;
    int wres,nres,nwres,neres,wwres,nnres;
    int grad729, actclass;
    int src_match, src_succ, src_wres, src_nres, src_ind, vote1, nvotes;
    int matchlenbk, succagebk;
} BmState;
static inline uint32_t bm_hash32(uint32_t x){
    x*=0x9E3779B1u; x^=x>>13; x*=0xC2B2AE35u; x^=x>>16; return x; }
static inline int bm_stretch(int p14){
    int i=p14>>4; if(i>1023)i=1023; int f=p14&15;
    return bm_stretch_tab[i]+((bm_stretch_tab[i+1]-bm_stretch_tab[i])*f>>4); }
static inline int bm_squash(int logit){
    int x=(logit>>2)+512; if(x<0)x=0; if(x>1023)x=1023; int f=logit&3;
    return bm_squash_tab[x]+(((int)bm_squash_tab[x+1]-bm_squash_tab[x])*f>>2); }
static void bm_tab_init(BmTab*t,int size){
    t->p=malloc(sizeof(uint16_t)*(size_t)size);
    t->n=calloc((size_t)size,1);
    for(int i=0;i<size;i++)t->p[i]=8192; }
static inline void bm_tab_upd(BmState*s,BmTab*t,int idx,int bit){
    int sh=2+s->rate; uint8_t n=t->n[idx];
    if(s->cprof==1){ if(n>=8)sh++; if(n>=32)sh++; if(n>=128)sh++; }
    else if(s->cprof==2){ if(n>=2)sh++; if(n>=6)sh++;
        if(n>=16)sh++; if(n>=48)sh++; if(n>=128)sh++; }
    else if(s->cprof==0){ if(n>=4)sh++; if(n>=16)sh++;
        if(n>=64)sh++; if(n>=192)sh++; }
    int diff=(bit<<14)-(int)t->p[idx];
    int d=diff>=0?(diff+(1<<(sh-1)))>>sh:-((-diff+(1<<(sh-1)))>>sh);
    int p=(int)t->p[idx]+d; if(p<2)p=2; if(p>16382)p=16382;
    t->p[idx]=(uint16_t)p; if(n<255)t->n[idx]=n+1; }
static int bm_fdiv2(int v){ return v>=0?v>>1:-((-v+1)>>1); }
static void bm_vals(BmState*s,uint32_t px,int v[4]){
    int r=px&255,g=(px>>8)&255,b=(px>>16)&255,a=(int)(px>>24);
    v[3]=a;
    if(s->xf==0){ v[0]=g; v[1]=r-g; v[2]=b-g; }
    else if(s->xf==1){ int co=r-b,t=b+bm_fdiv2(co),cg=g-t;
        v[0]=t+bm_fdiv2(cg); v[1]=co; v[2]=cg; }
    else if(s->xf==3){ v[0]=g; v[1]=b-g; v[2]=r-g; }
    else { v[0]=g; v[1]=r; v[2]=b; } }
static uint32_t bm_px_from_vals(BmState*s,int v[4]){
    int r,g,b,a=v[3];
    if(s->xf==0){ g=v[0]; r=v[1]+g; b=v[2]+g; }
    else if(s->xf==1){ int t=v[0]-bm_fdiv2(v[2]); g=v[2]+t;
        b=t-bm_fdiv2(v[1]); r=b+v[1]; }
    else if(s->xf==3){ g=v[0]; b=v[1]+g; r=v[2]+g; }
    else { g=v[0]; r=v[1]; b=v[2]; }
    return (uint32_t)(r&255)|((uint32_t)(g&255)<<8)|
           ((uint32_t)(b&255)<<16)|((uint32_t)(a&255)<<24); }
static inline int bm_med3(int a,int b,int c){
    int mn=a<b?a:b,mx=a>b?a:b;
    if(c>=mx)return mn; if(c<=mn)return mx; return a+b-c; }
static inline int bm_magbk(int m){ m=m<0?-m:m;
    return m==0?0:m==1?1:m<=3?2:m<=7?3:m<=15?4:m<=31?5:m<=63?6:7; }
static inline int bm_resbk(int r){
    return r==0?0:r>0?1+bm_magbk(r):8+bm_magbk(r); }
static inline int bm_qgrad(int d){ /* JPEG-LS-ish quantizer -> 0..8 */
    int a=d<0?-d:d;
    int q=a==0?0:a<=2?1:a<=6?2:a<=14?3:a<=30?4:a<=62?5:a<=126?6:a<=254?7:8;
    return d<0?8-q:q; }
/* predicted bit of residual rc at literal stage class sc
   (0 nz,1 sign,2..10 exp k=sc-2, 11..19 mantissa p=19-sc);
   -1 = not applicable */
static inline int bm_predbit_res(int rc,int sc){
    int a=rc<0?-rc:rc;
    if(sc==0) return a!=0;
    if(sc==1) return rc>0;
    if(sc<=10){ int e=a?31-__builtin_clz((unsigned)a):-1;
        return e>sc-2; }
    int p=19-sc;
    if(a==0) return 0;
    return (a>>p)&1; }
static int bm_state_init(BmState*s,int w){
    memset(s,0,sizeof(*s));
    for(int m=0;m<BM_NM;m++) bm_tab_init(&s->tab[m],bm_sizes[m]);
    bm_tab_init(&s->apm1,BM_NWCTX*33);
    bm_tab_init(&s->apm2,16*8*2*33);
    for(int i=0;i<BM_NWCTX;i++){
        for(int j=0;j<33;j++)
            s->apm1.p[i*33+j]=(uint16_t)bm_squash((j-16)*128);
        for(int m=0;m<BM_NM;m++)
            s->wgt[i][m]=(m==4||m==26)?768:(m>=12&&m<=16)?640:
                         (m==0||m==31)?384:512; } /* sum=17280, 1.05x */
    for(int i=0;i<16*8*2;i++)
        for(int j=0;j<33;j++)
            s->apm2.p[i*33+j]=(uint16_t)bm_squash((j-16)*128);
    static const int sbits[3]={19,18,18};
    for(int m=0;m<3;m++){
        s->smap[m]=malloc(sizeof(BmSEnt)<<(sbits[m]));
        memset(s->smap[m],0xFF,sizeof(BmSEnt)<<(sbits[m])); }
    s->mtf=malloc(sizeof(uint32_t)*2048);
    s->idmap_c=malloc(sizeof(uint32_t)*8192);
    s->idmap_v=malloc(sizeof(int)*8192);
    for(int i=0;i<8192;i++) s->idmap_v[i]=-1;
    s->vrun=calloc(w,4);
    for(int r=0;r<3;r++) s->resrow[r]=calloc((size_t)w*4,2);
    s->indres=malloc(sizeof(int32_t)*(1<<18));
    for(int i=0;i<(1<<18);i++) s->indres[i]=0x7FFFFFFF;
    return 1; }
static void bm_state_free(BmState*s){
    for(int m=0;m<BM_NM;m++){ free(s->tab[m].p); free(s->tab[m].n); }
    free(s->apm1.p); free(s->apm1.n); free(s->apm2.p); free(s->apm2.n);
    for(int m=0;m<3;m++) free(s->smap[m]);
    free(s->mtf); free(s->vrun); free(s->indres);
    free(s->idmap_c); free(s->idmap_v);
    for(int r=0;r<3;r++) free(s->resrow[r]); }
static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key){
    static const int sbits[3]={19,18,18};
    uint32_t h=bm_hash32((uint32_t)key^(uint32_t)(key>>32)*0x85EBCA6Bu);
    return &s->smap[m][h&((1u<<sbits[m])-1)]; }
static inline uint32_t bm_smap_get(BmState*s,int m,uint64_t key,
                                   int*hit,uint32_t*pos){
    BmSEnt*e=bm_smap_ent(s,m,key);
    *hit=(e->key==key); *pos=e->pos; return e->val[0]; }
static inline void bm_smap_put(BmState*s,int m,uint64_t key,
                               uint32_t val,uint32_t pos){
    BmSEnt*e=bm_smap_ent(s,m,key);
    if(e->key!=key){ e->key=key;
        e->val[0]=e->val[1]=e->val[2]=e->val[3]=val; }
    else { int k=0; while(k<4&&e->val[k]!=val)k++;
        if(k==4)k=3;
        for(int j=k;j>0;j--) e->val[j]=e->val[j-1];
        e->val[0]=val; }
    e->pos=pos; }
/* one mixer bit; encode: *bit in, decode: *bit out.
   stage 0..15 copy, 16 mtf-hit, 17..28 mtf-exp, 29..39 mtf-mant,
   40/41 runext, 48+ch*20+sc literal. */
static double bm_stat_cost[128]; static long bm_stat_cnt[128],
    bm_stat_one[128]; static int bm_stat_on=-1;
static void bm_bit(BmState*s,int stage,int*bit){
    int lit=stage>=48;
    int wctx=stage;
    if(s->actsplit&&(lit||s->actall))
        wctx=stage+(s->actbk>=4?BM_NSTAGE:0);
    if(wctx>=BM_NWCTX)wctx=BM_NSTAGE-1;
    int node=s->node, ch=s->ch;
    int sc=s->sc<=10?s->sc:11+((19-s->sc)>4?4:(19-s->sc));
    int idx[BM_NM];
    idx[0]=(stage<<8)|(node&255);
    idx[1]=(stage<<7)|(((s->wv>s->pred)<<5)|((s->nv>s->pred)<<4)|
           ((s->nwv>s->pred)<<3)|((s->nev>s->pred)<<2)|
           ((s->pred==s->wv)<<1)|(s->prevres>0))<<1|(node&1);
    idx[2]=((s->grad729*4+ch)<<5)|(sc<<1)|(node&1);
    idx[3]=((s->actbk*16+bm_resbk(s->prevres))<<7)|(ch<<5)|(sc<<1)|(node&1);
    idx[4]=(int)(((s->hbase[0]^(uint32_t)(stage<<8)^(uint32_t)node*2654435761u)
                  *0x9E3779B1u)>>(32-20));
    idx[5]=(int)(((s->hbase[1]^(uint32_t)(stage<<16)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-19));
    idx[6]=(int)(((s->hbase[2]^(uint32_t)(stage<<16)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-19));
    idx[7]=(int)(((s->hbase[3]^(uint32_t)(stage<<8)^(uint32_t)node*97u)
                  *0x9E3779B1u)>>(32-18));
    idx[8]=(int)(((bm_hash32((uint32_t)(s->wres*512+s->nres+262144)
                    ^(uint32_t)(ch<<4)^(uint32_t)sc^(uint32_t)node*40503u))
                    *0x9E3779B1u)>>(32-19));
    idx[9]=(int)(((bm_hash32((uint32_t)(s->wres*131+s->nwres*17+s->neres
                    +65536)^(uint32_t)(ch<<4)^(uint32_t)sc
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-18));
    idx[10]=(int)(((bm_hash32((uint32_t)(s->wres*512+s->wwres+262144)
                    ^(uint32_t)(ch<<4)^(uint32_t)sc^(uint32_t)node*40503u))
                    *0x9E3779B1u)>>(32-18));
    idx[11]=(int)(((bm_hash32((uint32_t)(s->prevres+512)
                    ^(uint32_t)(ch<<8)^(uint32_t)(sc<<4)^(uint32_t)node))
                  *0x9E3779B1u)>>(32-16));
    idx[12]=(sc<<8)|(s->matchlenbk<<5)|((s->src_match>0)<<4)|
            (ch<<2)|((s->src_match>=0)<<1)|(node&1);
    idx[13]=(sc<<8)|(s->succagebk<<6)|((s->src_succ>0)<<5)|
            (ch<<3)|((s->src_succ>=0)<<2)|(s->succ_hit[0]<<1)|(node&1);
    idx[14]=(sc<<9)|((s->src_wres>0)<<8)|(ch<<6)|
            ((s->wres==0)<<5)|((s->src_wres>=0)<<4)|((s->actbk&7)<<1)|(node&1);
    idx[15]=(sc<<9)|((s->src_nres>0)<<8)|(ch<<6)|
            ((s->nres==0)<<5)|((s->src_nres>=0)<<4)|((s->actbk&7)<<1)|(node&1);
    idx[16]=(sc<<10)|((s->vote1&15)<<6)|(ch<<4)|((s->nvotes&7)<<1)|(node&1);
    idx[17]=(sc<<11)|(s->spreadbk<<8)|(bm_magbk(s->pred-s->med)<<5)|
            (ch<<3)|((s->actbk&3)<<1)|(node&1);
    idx[18]=((bm_magbk(s->ema[ch]>>4)<<11)|(sc<<7)|(ch<<5)|
            ((s->gradbk&15)<<1)|(node&1));
    idx[19]=(stage<<10)|(s->runbk<<7)|(s->eqbits<<1)|(node&1);
    idx[20]=(((s->x&127)<<7)|(sc<<3)|(ch<<1)|(node&1));
    idx[21]=(int)(((bm_hash32((uint32_t)(((s->wv>>4)+16)*33+((s->nv>>4)+16))
                    *33u+(uint32_t)((s->nwv>>4)+16)
                    ^(uint32_t)(stage<<8)^(uint32_t)node))
                  *0x9E3779B1u)>>(32-18));
    idx[22]=(int)(((s->hbase[4]^(uint32_t)(stage<<8)^(uint32_t)node*131u)
                  *0x9E3779B1u)>>(32-19));
    idx[23]=(int)(((s->hbase[5]^(uint32_t)(stage<<8)^(uint32_t)node*97u)
                  *0x9E3779B1u)>>(32-18));
    idx[24]=(int)(((bm_hash32((uint32_t)(s->nnres*131+s->wwres*17+s->neres
                    +65536)^(uint32_t)(ch<<4)^(uint32_t)sc
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-18));
    idx[25]=(((s->prevchv&255)<<7)|(sc<<3)|(ch<<1)|(node&1));
    idx[26]=(int)(((s->hbase[6]^(uint32_t)(stage<<8)^(uint32_t)node*2654435761u)
                  *0x9E3779B1u)>>(32-20));
    idx[27]=(int)(((s->hbase[7]^(uint32_t)(sc<<8)^(uint32_t)ch
                    ^(uint32_t)node*40503u)*0x9E3779B1u)>>(32-18));
    idx[28]=(int)(((s->hbase[8]^(uint32_t)(sc<<8)^(uint32_t)ch
                    ^(uint32_t)node*40503u)*0x9E3779B1u)>>(32-18));
    idx[29]=(int)(((bm_hash32((uint32_t)(s->src_ind+512)
                    ^(uint32_t)(ch<<8)^(uint32_t)(sc<<4)
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-16));
    idx[30]=(int)(((s->hbase[9]^(uint32_t)(stage<<8)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-19));
    idx[31]=(stage<<7)|(s->actbk<<4)|(s->gradbk<<1)|(node&1);
    int logits[BM_NM]; long sum=0;
    int16_t *W=s->wgt[wctx];
    for(int m=0;m<BM_NM;m++){
        if(!(s->mask&(1u<<m))){ logits[m]=0; continue; }
        logits[m]=bm_stretch(s->tab[m].p[idx[m]]);
        sum+=(long)W[m]*logits[m]; }
    int logit=(int)(sum>>14);
    int pmix=bm_squash(logit);
    /* APM1: per weight-context; APM2: stageclass x activity */
    int xx=logit+2048; if(xx<0)xx=0; if(xx>4095)xx=4095;
    int ap1=wctx*33+(xx>>7); if(ap1>wctx*33+31)ap1=wctx*33+31;
    int p=s->apm1.p[ap1]+(((int)s->apm1.p[ap1+1]-s->apm1.p[ap1])*(xx&127)>>7);
    int lg2=bm_stretch(p<2?2:p>16382?16382:p);
    int yy=lg2+2048; if(yy<0)yy=0; if(yy>4095)yy=4095;
    int ap2ctx=((sc*8+(s->actbk&7))<<1)|(node&1);
    int ap2=ap2ctx*33+(yy>>7); if(ap2>ap2ctx*33+31)ap2=ap2ctx*33+31;
    p=s->apm2.p[ap2]+(((int)s->apm2.p[ap2+1]-s->apm2.p[ap2])*(yy&127)>>7);
    if(p<2)p=2; if(p>16382)p=16382;
    if(s->enc){
        if(bm_stat_on<0) bm_stat_on=getenv("HP_BITMIX_STATS")?1:0;
        if(bm_stat_on&&stage<128){ double q=p/16384.0;
            bm_stat_cost[stage]+=-log2(*bit?q:1.0-q);
            bm_stat_cnt[stage]++; bm_stat_one[stage]+=*bit; }
        Enc*e=s->enc;
        uint32_t bound=(e->range>>14)*(uint32_t)p;
        if(*bit){ e->low+=e->range-bound; e->range=bound; }
        else e->range-=bound;
        while(e->range<0x1000000u){ e->range<<=8; enc_shift(e); }
    } else {
        Dec*d=s->dec;
        uint32_t bound=(d->range>>14)*(uint32_t)p;
        if(d->code>=d->range-bound){
            *bit=1; d->code-=d->range-bound; d->range=bound;
        } else { *bit=0; d->range-=bound; }
        while(d->range<0x1000000u){
            d->range<<=8; d->code=(d->code<<8)|dec_byte(d); }
    }
    for(int m=0;m<BM_NM;m++)
        if(s->mask&(1u<<m)) bm_tab_upd(s,&s->tab[m],idx[m],*bit);
    { int sv=s->rate; s->rate=1; /* APM sh=3: dense contexts */
      bm_tab_upd(s,&s->apm1,ap1,*bit);
      bm_tab_upd(s,&s->apm1,ap1+1,*bit);
      bm_tab_upd(s,&s->apm2,ap2,*bit);
      bm_tab_upd(s,&s->apm2,ap2+1,*bit);
      s->rate=sv; }
    int err=((*bit)<<14)-pmix;
    for(int m=0;m<BM_NM;m++){
        if(!(s->mask&(1u<<m))) continue;
        int dw=(int)(((long)err*logits[m])>>s->wshift);
        int nw=W[m]+dw; if(nw>4096)nw=4096; if(nw<-2048)nw=-2048;
        W[m]=(int16_t)nw; }
}
/* set source-model fields for a literal bit from candidate residuals */
static void bm_set_src(BmState*s,int sc,int candres[8],int ncand){
    s->src_match=s->match_len>0?bm_predbit_res(candres[0],sc):-1;
    s->src_succ=s->succ_hit[0]?bm_predbit_res(candres[1],sc):-1;
    s->src_wres=bm_predbit_res(s->wres,sc);
    s->src_nres=bm_predbit_res(s->nres,sc);
    s->src_ind=candres[7]; /* indirect residual value itself */
    int v1=0,nv=0;
    for(int i=0;i<ncand;i++){
        if(i==0&&s->match_len==0) continue;
        if(i==1&&!s->succ_hit[0]) continue;
        int b=bm_predbit_res(candres[i],sc);
        if(b>=0){ nv++; v1+=b; } }
    s->vote1=v1; s->nvotes=nv>7?7:nv;
}
static int bm_id_lookup(BmState*s,uint32_t c){
    uint32_t h=bm_hash32(c)&8191;
    while(s->idmap_v[h]>=0){
        if(s->idmap_c[h]==c) return s->idmap_v[h];
        h=(h+1)&8191; }
    return -1; }
static void bm_id_insert(BmState*s,uint32_t c,int id){
    uint32_t h=bm_hash32(c)&8191;
    while(s->idmap_v[h]>=0){
        if(s->idmap_c[h]==c) return;
        h=(h+1)&8191; }
    s->idmap_c[h]=c; s->idmap_v[h]=id; }
static int bm_mtf_pos(BmState*s,uint32_t c,int cap){
    int lim=s->mtfn<cap?s->mtfn:cap;
    for(int k=0;k<lim;k++) if(s->mtf[k]==c) return k;
    return -1; }
/* set src/vote fields for an mtf pos bit: kind 0 exp bit k
   (bit = e_cand>k), kind 1 mantissa absolute bit k */
static void bm_set_pos_src(BmState*s,int candpos[4],int kind,int k){
    int pb[4];
    for(int i=0;i<4;i++){
        if(candpos[i]<0){ pb[i]=-1; continue; }
        int v=candpos[i]+1;
        if(kind==0){ int e=31-__builtin_clz((unsigned)v);
            pb[i]=e>k; }
        else pb[i]=(v>>k)&1; }
    s->src_match=pb[0]; s->src_succ=pb[1];
    s->src_wres=pb[2]; s->src_nres=pb[3];
    int v1=0,nv=0;
    for(int i=0;i<4;i++) if(pb[i]>=0){ nv++; v1+=pb[i]; }
    s->vote1=v1; s->nvotes=nv; }
/* shared per-pixel walk; encode reads px[], decode writes px[] */
static int bm_walk(BmState*s,uint32_t*px,int w,int h){
    int run=0;
    if(s->olsinit) for(int c=0;c<4;c++) for(int a=0;a<8;a++){
        s->olsw[c][a][1]=128; s->olsw[c][a][2]=-128; }
    s->w=w;
    for(int y=0;y<h;y++){
        s->y=y;
        int16_t *rcur=s->resrow[y%3];
        int16_t *rprev=s->resrow[(y+2)%3];
        int16_t *rprev2=s->resrow[(y+1)%3];
        for(int x=0;x<w;x++){
            s->x=x;
            size_t i=(size_t)y*w+x;
            uint32_t cur=s->enc?px[i]:0;
            s->cW=x?px[i-1]:0; s->cN=y?px[i-w]:0;
            s->cNW=(x&&y)?px[i-w-1]:0;
            s->cNE=(y&&x+1<w)?px[i-w+1]:s->cN;
            s->cWW=x>1?px[i-2]:s->cW; s->cNN=y>1?px[i-2*w]:s->cN;
            uint32_t spos[3];
            s->succ[0]=bm_smap_get(s,0,((uint64_t)s->cW<<32)|s->cN,
                                   &s->succ_hit[0],&spos[0]);
            s->succ[1]=bm_smap_get(s,1,s->cW,&s->succ_hit[1],&spos[1]);
            s->succ[2]=bm_smap_get(s,2,s->cN,&s->succ_hit[2],&spos[2]);
            uint32_t succslot[4],succw1=0;
            { BmSEnt*e0=bm_smap_ent(s,0,((uint64_t)s->cW<<32)|s->cN);
              for(int k=0;k<4;k++) succslot[k]=e0->val[k];
              BmSEnt*e1=bm_smap_ent(s,1,s->cW);
              succw1=e1->val[1]; }
            s->matchpx=(s->match_len>0&&(long)i>=s->match_off&&s->match_off>0)
                       ?px[i-s->match_off]:0;
            int age=s->succ_hit[0]?(int)(i-spos[0]):0x7FFFFFFF;
            s->succagebk=!s->succ_hit[0]?0:age<=8?1:age<=64?2:age<=512?3:4;
            s->matchlenbk=s->match_len==0?0:s->match_len==1?1:
                s->match_len<=3?2:s->match_len<=7?3:s->match_len<=15?4:
                s->match_len<=31?5:s->match_len<=63?6:7;
            s->eqbits=((s->cW==s->cN)<<5)|((s->cW==s->cNW)<<4)|
                ((s->cN==s->cNE)<<3)|((s->cW==s->cWW)<<2)|
                ((s->cN==s->cNN)<<1)|(s->succ_hit[0]&&s->succ[0]==s->cW);
            { int g=abs((int)(s->cW&255)-(int)(s->cN&255))+
                    abs((int)((s->cW>>8)&255)-(int)((s->cN>>8)&255))+
                    abs((int)((s->cW>>16)&255)-(int)((s->cN>>16)&255));
              s->gradbk=g==0?0:g<=4?1:g<=16?2:g<=64?3:g<=192?4:5;
              s->actbk=g==0?0:g<=2?1:g<=6?2:g<=16?3:g<=40?4:g<=96?5:
                       g<=224?6:7; }
            s->runbk=run==0?0:run==1?1:run<=3?2:run<=7?3:run<=15?4:
                     run<=31?5:run<=63?6:7;
            s->hbase[0]=bm_hash32(s->cW*0x9E3779B1u^s->cN);
            s->hbase[1]=bm_hash32(s->cW);
            s->hbase[2]=bm_hash32(s->cN);
            s->hbase[3]=bm_hash32(s->cNW^s->cNE*3u^s->cWW*5u^s->cNN*7u);
            s->hbase[4]=bm_hash32(((s->cW>>2)&0x3F3F3F3Fu)*0x9E3779B1u^
                                  ((s->cN>>2)&0x3F3F3F3Fu));
            s->hbase[5]=bm_hash32(s->cWW^s->cNN*3u);
            s->hbase[6]=bm_hash32(s->cW*0x9E3779B1u^s->cN*0x85EBCA6Bu^
                                  s->cNW*0xC2B2AE35u);
            s->hbase[7]=bm_hash32(s->matchpx^(uint32_t)s->matchlenbk);
            s->hbase[8]=bm_hash32(s->succ_hit[0]?s->succ[0]:0);
            s->hbase[9]=bm_hash32((s->cW^s->cN)*0x9E3779B1u^
                                  (s->cNW^s->cNE));
            /* default per-channel ctx for copy/mtf stages */
            s->ch=0; s->sc=0; s->node=1; s->pred=0; s->med=0;
            s->spreadbk=0; s->prevres=0; s->prevchv=0;
            s->wv=s->nv=s->nwv=0;
            s->wres=s->nres=s->nwres=s->neres=s->wwres=s->nnres=0;
            s->grad729=364; s->src_match=s->match_len>0;
            s->src_succ=s->succ_hit[0]; s->src_wres=0; s->src_nres=0;
            s->src_ind=0; s->vote1=0; s->nvotes=0;
            int done=0, ispend=0, hit_ci=-1;
            if(s->pend>0){ s->pend--; ispend=1; done=1;
                cur=s->pend_ci==0?px[i-1]:px[i-s->pend_off]; }
            if(!ispend&&s->copyon){
                uint32_t call_[12]={s->cW,s->matchpx,s->cN,succslot[0],
                    succslot[1],succslot[2],succslot[3],s->cNW,s->cNE,
                    s->succ[1],s->succ[2],succw1};
                int slotok=!s->noslots;
                int chall[12]={x>0,s->match_len>0&&(long)i>=s->match_off,
                    y>0,s->succ_hit[0],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,x&&y,y>0,
                    s->succ_hit[1],s->succ_hit[2],
                    s->succ_hit[1]&&slotok};
                static const int ords[5][12]={
                    {0,1,2,3,4,5,6,7,8,9,10,11},
                    {0,2,3,4,5,6,1,7,8,9,10,11},
                    {0,3,4,5,6,2,1,7,8,9,10,11},
                    {1,0,2,3,4,5,6,7,8,9,10,11},
                    {0,2,7,8,3,4,5,6,1,9,10,11}};
                const int *ord=ords[s->copyorder<5?s->copyorder:0];
                uint32_t cands[12]; int chit[12];
                for(int k=0;k<12;k++){ cands[k]=call_[ord[k]];
                    chit[k]=chall[ord[k]]&&
                        (ord[k]>=8||(s->copymask&(1<<ord[k]))); }
                /* vote: how many candidates equal each candidate */
                for(int ci=0;ci<12&&!done;ci++){
                    if(!chit[ci]) continue;
                    int dup=0;
                    for(int k=0;k<ci;k++)
                        if(chit[k]&&cands[k]==cands[ci]) dup=1;
                    if(dup) continue;
                    int v1=0,nv=0;
                    for(int k=0;k<12;k++) if(chit[k]&&k!=ci){
                        nv++; if(cands[k]==cands[ci]) v1++; }
                    s->vote1=v1; s->nvotes=nv>7?7:nv;
                    s->src_match=(s->match_len>0&&cands[ci]==s->matchpx);
                    s->src_succ=(s->succ_hit[0]&&cands[ci]==s->succ[0]);
                    int bit=s->enc?(cur==cands[ci]):0;
                    bm_bit(s,ci,&bit);
                    if(bit){ done=1; cur=cands[ci]; hit_ci=ord[ci]; }
                }
            }
            if(!done&&!ispend&&s->mtfsz>0){
                int pos=-1;
                if(s->enc){
                    if(s->idcode){ pos=bm_id_lookup(s,cur);
                        if(pos>s->mtflimit) pos=-1; }
                    else {
                    int lim=s->mtfn<s->mtfmaxpos+1?s->mtfn:s->mtfmaxpos+1;
                    for(int k=0;k<lim;k++)
                        if(s->mtf[k]==cur){ pos=k; break; }
                    if(pos>s->mtflimit) pos=-1; }
                }
                int bit=s->enc?(pos>=0):0;
                bm_bit(s,16,&bit);
                if(bit&&s->idcode){
                    int idbits=s->mtfsz<=128?7:s->mtfsz<=512?9:11;
                    int cid[4];
                    cid[0]=s->match_len>0?bm_id_lookup(s,s->matchpx):-1;
                    cid[1]=s->succ_hit[0]?bm_id_lookup(s,s->succ[0]):-1;
                    cid[2]=y?bm_id_lookup(s,s->cN):-1;
                    cid[3]=x?bm_id_lookup(s,s->cW):-1;
                    int id=s->enc?pos:0,node=1;
                    if(s->iddelta){
                        int pred_id=cid[1]>=0?cid[1]:
                            cid[2]>=0?cid[2]:cid[3]>=0?cid[3]:0;
                        int candres[8];
                        for(int k=0;k<4;k++)
                            candres[k]=cid[k]>=0?cid[k]-pred_id:0;
                        candres[4]=candres[5]=candres[6]=0;
                        candres[7]=0;
                        s->wres=candres[2]; s->nres=candres[3];
                        int delta=s->enc?id-pred_id:0;
                        int ad=delta<0?-delta:delta;
                        int stages[24],sbits[24],ns=0;
                        if(s->enc){
                            int e=ad?31-__builtin_clz((unsigned)ad):0;
                            stages[ns]=0; sbits[ns++]=ad!=0;
                            if(ad){ stages[ns]=1; sbits[ns++]=delta>0;
                                for(int k=0;k<e;k++){
                                    stages[ns]=2+k; sbits[ns++]=1; }
                                stages[ns]=2+e; sbits[ns++]=0;
                                for(int k=e-1;k>=0;k--){
                                    stages[ns]=19-k;
                                    sbits[ns++]=(ad>>k)&1; } }
                            int nd=1;
                            for(int si=0;si<ns;si++){
                                int sc=stages[si];
                                s->sc=sc; s->node=nd;
                                bm_set_src(s,sc,candres,4);
                                int b=sbits[si];
                                int mant=ad&&si>e+2;
                                bm_bit(s,mant?19+sc:17+sc,&b);
                                if(mant) nd=(nd<<1)|b; }
                        } else {
                            int b=0; s->sc=0; s->node=1;
                            bm_set_src(s,0,candres,4);
                            bm_bit(s,17,&b);
                            if(b){
                                int sign=0; s->sc=1;
                                bm_set_src(s,1,candres,4);
                                bm_bit(s,18,&sign);
                                int e=0;
                                for(;;){ int bb=0; s->sc=2+e; s->node=1;
                                    bm_set_src(s,2+e,candres,4);
                                    bm_bit(s,19+e,&bb);
                                    if(!bb) break;
                                    if(++e>10) return 1; }
                                ad=1<<e; int nd=1;
                                for(int k=e-1;k>=0;k--){ int mb=0;
                                    s->sc=19-k; s->node=nd;
                                    bm_set_src(s,19-k,candres,4);
                                    bm_bit(s,30+(8-k),&mb);
                                    if(mb) ad|=1<<k;
                                    nd=(nd<<1)|mb; }
                                delta=sign?ad:-ad;
                            }
                            id=pred_id+delta;
                        }
                        s->sc=0; s->node=1;
                        if(!s->enc){
                            if(id<0||id>=s->mtfn) return 1;
                            cur=s->mtf[id]; }
                        done=1;
                    }
                    else for(int bp=idbits-1;bp>=0;bp--){
                        int bb=s->enc?((id>>bp)&1):0;
                        s->sc=bp; s->node=node;
                        { int pb[4],v1=0,nv=0;
                          for(int k=0;k<4;k++){
                              pb[k]=cid[k]>=0?((cid[k]>>bp)&1):-1;
                              if(pb[k]>=0){ nv++; v1+=pb[k]; } }
                          s->src_match=pb[0]; s->src_succ=pb[1];
                          s->src_wres=pb[2]; s->src_nres=pb[3];
                          s->vote1=v1; s->nvotes=nv; }
                        bm_bit(s,27-bp,&bb);
                        if(!s->enc&&bb) id|=1<<bp;
                        node=(node<<1)|bb; }
                    s->sc=0; s->node=1;
                    if(!s->enc){
                        if(id>=s->mtfn) return 1;
                        cur=s->mtf[id]; }
                    done=1;
                }
                else if(bit){
                    int candpos[4]={-1,-1,-1,-1};
                    if(s->possrc){
                        candpos[0]=s->match_len>0?
                            bm_mtf_pos(s,s->matchpx,512):-1;
                        candpos[1]=s->succ_hit[0]?
                            bm_mtf_pos(s,s->succ[0],512):-1;
                        candpos[2]=y?bm_mtf_pos(s,s->cN,512):-1;
                        candpos[3]=(x&&y)?bm_mtf_pos(s,s->cNW,512):-1;
                    }
                    int e=0;
                    if(s->enc){ int v=pos+1;
                        e=31-__builtin_clz((unsigned)v);
                        for(int k=0;k<e;k++){ int b=1;
                            s->sc=2+k;
                            if(s->possrc) bm_set_pos_src(s,candpos,0,k);
                            bm_bit(s,17+k,&b); }
                        int b=0; s->sc=2+e;
                        if(s->possrc) bm_set_pos_src(s,candpos,0,e);
                        bm_bit(s,17+e,&b);
                        int node=1;
                        for(int k=e-1;k>=0;k--){ int bb=(v>>k)&1;
                            s->sc=11+(e-1-k); s->node=node;
                            if(s->possrc) bm_set_pos_src(s,candpos,1,k);
                            bm_bit(s,29+(e-1-k),&bb);
                            node=(node<<1)|bb; }
                    } else {
                        for(;;){ int b=0; s->sc=2+e;
                            if(s->possrc) bm_set_pos_src(s,candpos,0,e);
                            bm_bit(s,17+e,&b);
                            if(!b) break;
                            if(++e>11) return 1; }
                        int v=1<<e,node=1;
                        for(int k=e-1;k>=0;k--){ int bb=0;
                            s->sc=11+(e-1-k); s->node=node;
                            if(s->possrc) bm_set_pos_src(s,candpos,1,k);
                            bm_bit(s,29+(e-1-k),&bb);
                            if(bb) v|=1<<k;
                            node=(node<<1)|bb; }
                        pos=v-1;
                        if(pos>=s->mtfn||pos>s->mtfmaxpos) return 1;
                        cur=s->mtf[pos];
                    }
                    s->sc=0; s->node=1;
                    done=1;
                }
            }
            if(s->runext&&hit_ci>=0&&hit_ci<=1&&!ispend){
                int extra=0;
                if(s->enc){
                    size_t nn=(size_t)w*h;
                    while(extra<511&&i+1+extra<nn){
                        uint32_t nv=hit_ci==0?cur
                            :px[i+1+extra-s->match_off];
                        if(px[i+1+extra]!=nv) break;
                        extra++; }
                }
                int b=s->enc?(extra!=0):0;
                s->sc=0; s->node=1; bm_bit(s,40,&b);
                if(b){
                    int e=0;
                    if(s->enc){
                        e=31-__builtin_clz((unsigned)extra);
                        for(int k=0;k<e;k++){ int bb=1;
                            s->sc=2+k; bm_bit(s,40,&bb); }
                        int bb=0; s->sc=2+e; bm_bit(s,40,&bb);
                        int node=1;
                        for(int k=e-1;k>=0;k--){ int mb=(extra>>k)&1;
                            s->sc=19-k; s->node=node;
                            bm_bit(s,41,&mb); node=(node<<1)|mb; }
                    } else {
                        for(;;){ int bb=0; s->sc=2+e;
                            bm_bit(s,40,&bb);
                            if(!bb) break;
                            if(++e>8) return 1; }
                        extra=1<<e; int node=1;
                        for(int k=e-1;k>=0;k--){ int mb=0;
                            s->sc=19-k; s->node=node;
                            bm_bit(s,41,&mb);
                            if(mb) extra|=1<<k;
                            node=(node<<1)|mb; }
                    }
                    s->sc=0; s->node=1;
                }
                s->pend=extra; s->pend_ci=hit_ci;
                s->pend_off=s->match_off;
            }
            /* neighbor channel values + residuals (always, for
               predictor/OLS update even on copy/mtf hits) */
            int Wv[4],Nv[4],NWv[4],NEv[4],WWv[4],NNv[4];
            bm_vals(s,s->cW,Wv); bm_vals(s,s->cN,Nv);
            bm_vals(s,s->cNW,NWv); bm_vals(s,s->cNE,NEv);
            bm_vals(s,s->cWW,WWv); bm_vals(s,s->cNN,NNv);
            int Mv[4],Sv[4];
            bm_vals(s,s->matchpx,Mv);
            bm_vals(s,s->succ_hit[0]?s->succ[0]:s->cW,Sv);
            int vals[4]; int prevres=0, prevchv=0;
            if(done||s->enc) bm_vals(s,cur,vals);
            for(int ch=0;ch<4;ch++){
                s->ch=ch;
                s->wv=Wv[ch]; s->nv=Nv[ch]; s->nwv=NWv[ch];
                s->nev=NEv[ch]; s->wwv=WWv[ch]; s->nnv=NNv[ch];
                s->wres=x?rcur[(x-1)*4+ch]:0;
                s->nres=y?rprev[x*4+ch]:0;
                s->nwres=(x&&y)?rprev[(x-1)*4+ch]:0;
                s->neres=(y&&x+1<w)?rprev[(x+1)*4+ch]:s->nres;
                s->wwres=x>1?rcur[(x-2)*4+ch]:s->wres;
                s->nnres=y>1?rprev2[x*4+ch]:s->nres;
                int med;
                if(s->predbase==1){ int pp=Wv[ch]+Nv[ch]-NWv[ch];
                    int pa=abs(pp-Wv[ch]),pb=abs(pp-Nv[ch]),
                        pc=abs(pp-NWv[ch]);
                    med=(pa<=pb&&pa<=pc)?Wv[ch]:pb<=pc?Nv[ch]:NWv[ch]; }
                else if(s->predbase==2) med=Wv[ch]+Nv[ch]-NWv[ch];
                else if(s->predbase==3) med=(Wv[ch]+Nv[ch])>>1;
                else med=bm_med3(Wv[ch],Nv[ch],NWv[ch]);
                if(s->baserule==1){
                    if(s->match_len>0) med=Mv[ch];
                    else if(s->succ_hit[0]) med=Sv[ch]; }
                else if(s->baserule==2){
                    if(s->succ_hit[0]) med=Sv[ch];
                    else if(s->match_len>0) med=Mv[ch]; }
                else if(s->baserule==3){ if(s->match_len>0) med=Mv[ch]; }
                else if(s->baserule==4){ if(s->succ_hit[0]) med=Sv[ch]; }
                else if(s->baserule==5) med=Wv[ch];
                else if(s->baserule==6) med=Nv[ch];
                else if(s->baserule==7){
                    int bv=med,bd=1<<30;
                    int cv[4]={Mv[ch],Sv[ch],Wv[ch],Nv[ch]};
                    int ca[4]={s->match_len>0,s->succ_hit[0],x>0,y>0};
                    for(int k=0;k<4;k++) if(ca[k]){
                        int d=cv[k]-med; if(d<0)d=-d;
                        if(d<bd){ bd=d; bv=cv[k]; } }
                    med=bv; }
                s->med=med;
                int taps[6]={Wv[ch]-med,Nv[ch]-med,NWv[ch]-med,
                             NEv[ch]-med,WWv[ch]-med,NNv[ch]-med};
                int act=0;
                for(int k=0;k<6;k++) act+=taps[k]<0?-taps[k]:taps[k];
                s->actclass=act==0?0:act<=4?1:act<=16?2:act<=48?3:
                            act<=128?4:act<=320?5:act<=768?6:7;
                int g1=bm_qgrad(Wv[ch]-NWv[ch]);
                int g2=bm_qgrad(Nv[ch]-NWv[ch]);
                int g3=bm_qgrad(NEv[ch]-Nv[ch]);
                s->grad729=(g1*9+g2)*9+g3;
                int bctx=((g1/3)*3+(g2/3))*3+(g3/3);
                int16_t *ow=s->olsw[ch][s->actclass];
                long acc=0;
                for(int k=0;k<6;k++) acc+=(long)ow[k]*taps[k];
                int pred=med+s->bias[ch][bctx]+(int)(acc>>8);
                { static const int plo[4][4]={{0,-255,-255,0},
                      {0,-255,-255,0},{0,0,0,0},{0,-255,-255,0}};
                  static const int phi[4][4]={{255,255,255,255},
                      {255,255,255,255},{255,255,255,255},
                      {255,255,255,255}};
                  int lo=plo[s->xf][ch],hi=phi[s->xf][ch];
                  if(pred<lo)pred=lo; if(pred>hi)pred=hi; }
                s->pred=pred;
                int spread=0;
                { int mn=Wv[ch],mx=Wv[ch];
                  int all[6]={Wv[ch],Nv[ch],NWv[ch],NEv[ch],WWv[ch],NNv[ch]};
                  for(int k=1;k<6;k++){ if(all[k]<mn)mn=all[k];
                                        if(all[k]>mx)mx=all[k]; }
                  spread=mx-mn; }
                s->spreadbk=bm_magbk(spread);
                s->prevres=prevres; s->prevchv=prevchv;
                if(s->constch[ch]){ vals[ch]=s->constval[ch]; }
                else if(!done){
                    /* candidate residuals for source/vote models */
                    uint32_t indh=bm_hash32(s->hbase[0]^(uint32_t)(ch*2654435761u))
                                  &((1u<<18)-1);
                    int indr=s->indres[indh];
                    int candres[8]={Mv[ch]-pred,Sv[ch]-pred,
                        Wv[ch]-pred,Nv[ch]-pred,NWv[ch]-pred,NEv[ch]-pred,
                        s->wres,indr==0x7FFFFFFF?0:indr};
                    int res=0;
                    if(s->enc){
                        res=vals[ch]-pred;
                        int ares=res<0?-res:res;
                        int e=ares?31-__builtin_clz((unsigned)ares):0;
                        int stages[24],sbits[24],ns=0;
                        stages[ns]=0; sbits[ns++]=ares!=0;
                        if(ares){ stages[ns]=1; sbits[ns++]=res>0;
                            for(int k=0;k<e;k++){
                                stages[ns]=2+k; sbits[ns++]=1; }
                            stages[ns]=2+e; sbits[ns++]=0;
                            for(int k=e-1;k>=0;k--){
                                stages[ns]=19-k; sbits[ns++]=(ares>>k)&1; } }
                        int node=1;
                        for(int si=0;si<ns;si++){
                            int sc=stages[si];
                            s->sc=sc; s->node=node;
                            bm_set_src(s,sc,candres,7);
                            int b=sbits[si];
                            bm_bit(s,48+ch*20+sc,&b);
                            if(sc>=11) node=(node<<1)|b;
                        }
                    } else {
                        int b=0; s->sc=0; s->node=1;
                        bm_set_src(s,0,candres,7);
                        bm_bit(s,48+ch*20,&b);
                        if(b){
                            int sign=0; s->sc=1;
                            bm_set_src(s,1,candres,7);
                            bm_bit(s,48+ch*20+1,&sign);
                            int e=0;
                            for(;;){ int bb=0; s->sc=2+e; s->node=1;
                                bm_set_src(s,2+e,candres,7);
                                bm_bit(s,48+ch*20+2+e,&bb);
                                if(!bb) break;
                                if(++e>8) return 1; }
                            int ares=1<<e,node=1;
                            for(int k=e-1;k>=0;k--){ int bb=0;
                                s->sc=19-k; s->node=node;
                                bm_set_src(s,19-k,candres,7);
                                bm_bit(s,48+ch*20+19-k,&bb);
                                if(bb) ares|=1<<k;
                                node=(node<<1)|bb; }
                            res=sign?ares:-ares;
                        }
                    }
                    vals[ch]=pred+res;
                    s->indres[indh]=res;
                }
                if(!done||1){
                    /* OLS + bias + EMA update (both sides, always) */
                    int err=vals[ch]-pred;
                    if(!s->constch[ch]){
                        for(int k=0;k<6;k++){
                            int pr=err*taps[k];
                            int dw=pr>=0?(pr+(1<<(s->olsshift-1)))>>s->olsshift
                                        :-((-pr+(1<<(s->olsshift-1)))>>s->olsshift);
                            int nw=ow[k]+dw;
                            if(nw>512)nw=512; if(nw<-512)nw=-512;
                            ow[k]=(int16_t)nw; }
                        int bsh=s->biasfast?3:4;
                        int nb=s->bias[ch][bctx]+(err>=0?(err+(1<<(bsh-1)))>>bsh
                                                         :-((-err+(1<<(bsh-1)))>>bsh));
                        if(nb>64)nb=64; if(nb<-64)nb=-64;
                        s->bias[ch][bctx]=(int16_t)nb;
                        int ae=err<0?-err:err;
                        s->ema[ch]+=((ae<<4)-s->ema[ch])>>5;
                    }
                    rcur[x*4+ch]=(int16_t)err;
                    prevres=err; prevchv=vals[ch]&255;
                }
            }
            if(!done) cur=bm_px_from_vals(s,vals);
            px[i]=cur;
            s->vrun[x]=(y&&cur==s->cN)?s->vrun[x]+1:0;
            if(x&&cur==s->cW) run++; else run=0;
            if(s->mtfsz>0&&s->idcode){
                if(bm_id_lookup(s,cur)<0&&s->mtfn<s->mtfsz){
                    bm_id_insert(s,cur,s->mtfn);
                    s->mtf[s->mtfn++]=cur; }
            }
            else if(s->mtfsz>0){
                int pos=-1;
                for(int k=0;k<s->mtfn;k++)
                    if(s->mtf[k]==cur){ pos=k; break; }
                if(pos<0){ if(s->mtfn<s->mtfsz)s->mtfn++; pos=s->mtfn-1;
                    if(s->transpose) s->mtf[pos]=cur;
                    else { memmove(s->mtf+1,s->mtf,(size_t)pos*4);
                        s->mtf[0]=cur; } }
                else if(s->transpose){
                    if(pos>0){ s->mtf[pos]=s->mtf[pos-1];
                        s->mtf[pos-1]=cur; } }
                else { memmove(s->mtf+1,s->mtf,(size_t)pos*4);
                    s->mtf[0]=cur; } }
            /* match state update */
            if(s->match_len>0&&(long)i>=s->match_off&&cur==s->matchpx){
                if(s->match_len<1000000) s->match_len++;
            } else if(s->succ_hit[0]&&spos[0]<i&&px[spos[0]]==cur){
                s->match_off=(long)i-(long)spos[0]; s->match_len=1;
            } else s->match_len=0;
            bm_smap_put(s,0,((uint64_t)s->cW<<32)|s->cN,cur,(uint32_t)i);
            bm_smap_put(s,1,s->cW,cur,(uint32_t)i);
            bm_smap_put(s,2,s->cN,cur,(uint32_t)i);
        }
    }
    return 0;
}
/* cfg:  xf(2) | mtfcode(2)<<2 | rate(2)<<4 | wshiftcode(2)<<6
   cfg2: olsshiftcode(2) | actsplit<<2 | copyon<<3
   mtfcode: 0=off 1=128 2=512 3=2048 (maxpos=size-1)
   rate: tab shift base 4+rate (APM 3); wshift=17+code (fp64
   weights, dw=err*logit>>wshift); olsshift=2+code;
   cfg2 bit4 olsinit-grad, bit5 biasfast, bits6-7 predbase
   (0 MED 1 Paeth 2 grad 3 avg); tab sh=2+rate, ols=5+2code;
   cfg3 copy mask, cfg4 baserule/cprof */
static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  unsigned mask,size_t*out_len){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w);
    s->xf=cfg&3;
    static const int mtfsz_[4]={0,128,512,2048};
    static const int mtfpos_[4]={0,127,511,2047};
    s->mtfsz=mtfsz_[(cfg>>2)&3]; s->mtfmaxpos=mtfpos_[(cfg>>2)&3];
    s->rate=(cfg>>4)&3; s->wshift=17+((cfg>>6)&3);
    s->olsshift=5+2*(cfg2&3); s->actsplit=(cfg2>>2)&1;
    s->copyon=(cfg2>>3)&1; s->olsinit=(cfg2>>4)&1;
    s->biasfast=(cfg2>>5)&1; s->predbase=(cfg2>>6)&3;
    s->copymask=cfg3&255; s->baserule=cfg4&7;
    s->cprof=(cfg4>>5)&3; s->runext=(cfg4>>7)&1;
    { static const int ml[4]={2047,15,63,255};
      s->mtflimit=ml[(cfg4>>3)&3]; }
    s->copyorder=cfg5&7; s->possrc=(cfg5>>3)&1;
    s->transpose=(cfg5>>4)&1; s->noslots=(cfg5>>5)&1;
    s->idcode=(cfg5>>6)&1;
    s->iddelta=cfg6&1; s->actall=(cfg6>>1)&1;
    s->mask=mask; if(!s->mask)s->mask=0xFFFFFFFFu;
    size_t n=(size_t)w*h;
    int v0[4]; bm_vals(s,px[0],v0);
    for(int c=0;c<4;c++){ s->constch[c]=1; s->constval[c]=v0[c]; }
    for(size_t i=1;i<n;i++){ int v[4]; bm_vals(s,px[i],v);
        for(int c=0;c<4;c++) if(v[c]!=s->constval[c]) s->constch[c]=0; }
    Enc enc; memset(&enc,0,sizeof(enc));
    enc.range=0xFFFFFFFFu; enc.cache=0; enc.cache_len=1;
    s->enc=&enc;
    uint32_t *copy=malloc(n*4); memcpy(copy,px,n*4);
    int rc=bm_walk(s,copy,w,h); free(copy);
    for(int i=0;i<5;i++) enc_shift(&enc);
    int nconst=0; for(int c=0;c<4;c++) nconst+=s->constch[c];
    size_t hdrlen=11+(size_t)nconst*2;
    uint8_t *out=malloc(hdrlen+enc.out_len);
    out[0]=(uint8_t)cfg; out[1]=(uint8_t)cfg2;
    out[2]=(uint8_t)cfg3; out[3]=(uint8_t)cfg4;
    out[4]=(uint8_t)cfg5; out[5]=(uint8_t)cfg6;
    memcpy(out+6,&s->mask,4);
    int cm=0; for(int c=0;c<4;c++) if(s->constch[c]) cm|=1<<c;
    out[10]=(uint8_t)cm;
    size_t o=11;
    for(int c=0;c<4;c++) if(s->constch[c]){
        int16_t v=(int16_t)s->constval[c];
        memcpy(out+o,&v,2); o+=2; }
    memcpy(out+hdrlen,enc.out,enc.out_len);
    *out_len=hdrlen+enc.out_len;
    if(bm_stat_on>0){ double tot=0;
        for(int i=0;i<128;i++) if(bm_stat_cnt[i]){
            fprintf(stderr,"stat stage%d cnt%ld one%ld bits%.0f\n",
                    i,bm_stat_cnt[i],bm_stat_one[i],bm_stat_cost[i]);
            tot+=bm_stat_cost[i]; }
        fprintf(stderr,"stat total bits%.0f bytes%.0f\n",tot,tot/8); }
    free(enc.out); bm_state_free(s); free(s);
    if(rc){ free(out); return NULL; }
    return out;
}
static int bitmix_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    if(len<11) return 1;
    int cfg=data[0], cfg2=data[1], cfg3=data[2], cfg4=data[3],
        cfg5=data[4], cfg6=data[5];
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w);
    s->xf=cfg&3;
    static const int mtfsz_[4]={0,128,512,2048};
    static const int mtfpos_[4]={0,127,511,2047};
    s->mtfsz=mtfsz_[(cfg>>2)&3]; s->mtfmaxpos=mtfpos_[(cfg>>2)&3];
    s->rate=(cfg>>4)&3; s->wshift=17+((cfg>>6)&3);
    s->olsshift=5+2*(cfg2&3); s->actsplit=(cfg2>>2)&1;
    s->copyon=(cfg2>>3)&1; s->olsinit=(cfg2>>4)&1;
    s->biasfast=(cfg2>>5)&1; s->predbase=(cfg2>>6)&3;
    s->copymask=cfg3&255; s->baserule=cfg4&7;
    s->cprof=(cfg4>>5)&3; s->runext=(cfg4>>7)&1;
    { static const int ml[4]={2047,15,63,255};
      s->mtflimit=ml[(cfg4>>3)&3]; }
    s->copyorder=cfg5&7; s->possrc=(cfg5>>3)&1;
    s->transpose=(cfg5>>4)&1; s->noslots=(cfg5>>5)&1;
    s->idcode=(cfg5>>6)&1;
    s->iddelta=cfg6&1; s->actall=(cfg6>>1)&1;
    memcpy(&s->mask,data+6,4);
    if(!s->mask){ bm_state_free(s); free(s); return 1; }
    int cm=data[10]&15;
    size_t o=11;
    for(int c=0;c<4;c++){ s->constch[c]=(cm>>c)&1; s->constval[c]=0;
        if(s->constch[c]){
            if(o+2>len){ bm_state_free(s); free(s); return 1; }
            int16_t v; memcpy(&v,data+o,2); o+=2; s->constval[c]=v; } }
    Dec dec; dec_init(&dec,data+o,len-o);
    s->dec=&dec;
    int rc=bm_walk(s,px,w,h);
    bm_state_free(s); free(s);
    return rc;
}
/* trial set: returns best payload; env HP_BITMIX_CFG="cfg,cfg2"
   forces one, HP_BITMIX_MASK ablation mask. */
static uint8_t *bitmix_encode(uint32_t*px,int w,int h,size_t*out_len){
    unsigned mask=getenv("HP_BITMIX_MASK")?
        (unsigned)strtoul(getenv("HP_BITMIX_MASK"),0,0):0xFFFFFFFFu;
    if(getenv("HP_BITMIX_CFG")){
        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6);
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,mask,out_len); }
    /* cfg: xf | mtf2<<2 | rate1<<4 | wshift1<<6 ; cfg2: ols1|act|copy */
    /* cfg,cfg2,cfg3,cfg4,cfg5,cfg6: idcode rate0 actall,
       idcode rate0, idcode rate1 actall, literal xf0 noslots,
       literal xf1 noslots, idcode xf1 rate0 actall */
    static const int trials[][6]={
        {76,13,255,0,73,2},
        {76,13,255,0,73,0},
        {92,13,255,0,73,2},
        {80,13,255,0,41,0},
        {81,13,255,0,41,0},
        {77,13,255,0,73,2},
    };
    int nt=hp_env_int("HP_BITMIX_TRIALS",6);
    if(nt>6)nt=6; if(nt<1)nt=1;
    uint8_t *best=NULL; size_t best_len=0;
    for(int t=0;t<nt;t++){
        size_t len=0;
        uint8_t *p=bitmix_encode_cfg(px,w,h,trials[t][0],trials[t][1],
                                     trials[t][2],trials[t][3],
                                     trials[t][4],trials[t][5],
                                     mask,&len);
        fprintf(stderr,"cand bitmix trial%d cfg%d,%d,%d,%d,%d,%d "
                "size=%zu\n",t,trials[t][0],trials[t][1],
                trials[t][2],trials[t][3],trials[t][4],trials[t][5],
                p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
