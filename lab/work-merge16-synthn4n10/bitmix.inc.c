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
   HP_BITMIX_ONLY=1 = isolation, HP_BITMIX_CFG forces one trial.
   work-bitmix2 levers (cfg6 bits2-7, cfg5 bit7; all zero in old
   payloads): palmode cap/hashcache/transpose palette, olsx +6
   OLS taps, mixx +8 models, rich 4-way activity weight ctx +
   richer APM2, copyx +6 copy candidates. See patch_bitmix2.py.
   work-bitmixlite (hdr33, fast tier): same payload layout as
   hdr31 (cfg9 carrier, no cfg10 byte) but lite semantics --
   candidate set capped at the base 12 (no copyx/slots47),
   work-fastdec/merge13+merge14: exact decode-cost trim (rounds
   1+2, patch_merge14.py), byte-identical for every config,
   model tables capped at 2^18, successor maps 2^18/2^17,
   active-model-only table/hash/vote work. Old decoders clean-
   reject hdr33. Non-lite paths output-identical to merge11:
   every skip removes only work no active model reads (masked
   idx, unused hbase, vote with models 16/62/83 off, OLS taps
   6-11 when olsx off, lazy Mv/Sv/WWW/NNN, fused updates). */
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
#define BM_NM 104 /* +12 copy, +8 cfg9, +16 cfg10, +12 cfg11, +4 cfg14 */
#define BM_NSTAGE 160
#define BM_NWCTX 1024 /* >=640 copyctx wctx */
static const int bm_sizes[BM_NM]={
    1<<16,1<<15,1<<17,1<<15,1<<20,1<<19,1<<19,1<<18,
    1<<19,1<<18,1<<18,1<<16,1<<12,1<<13,1<<13,1<<13,
    1<<14,1<<15,1<<15,1<<18,1<<14,1<<18,1<<19,1<<18,
    1<<18,1<<15,1<<20,1<<18,1<<18,1<<16,1<<19,1<<15,
    1<<19,1<<18,1<<18,1<<15,1<<15,1<<19,1<<18,1<<16,
    1<<19,1<<18,1<<13,1<<16,1<<16,1<<14,
    1<<12,1<<12,1<<14,1<<12,1<<18,1<<18,
    1<<13,1<<14,1<<13,1<<19,1<<18,1<<12,
    1<<18,1<<12,1<<12,1<<18,1<<12,1<<18,
    1<<12,1<<12,1<<11,1<<18,1<<11,1<<11,1<<11,1<<19,
    1<<12,1<<18,1<<11,1<<19,1<<19,1<<12,1<<18,1<<10,
    1<<9,1<<12,1<<18,1<<13,1<<13,1<<12,1<<12,1<<18,
    1<<13,1<<18,1<<13,1<<19,1<<18,1<<12,1<<18,1<<11,
    1<<19,1<<10,1<<18,1<<10,
    1<<11,1<<12,1<<11,1<<12}; /* cfg11 88-99, cfg14 100-103 */
typedef struct { uint32_t *e; } BmTab; /* (p^8192)|(n<<16) */
#if defined(__linux__)
#include <sys/mman.h>
#endif
typedef struct { uint64_t key; uint32_t val[4]; uint32_t pos; } BmSEnt;
typedef struct { uint32_t *e; int mask; const uint8_t *sh; int m; } BmAct;
typedef struct {
    BmTab tab[BM_NM]; BmTab apm1, apm2;
    int cfg10, cfg11, cfg12, cfg13, cfg14, cur_model; int fc;
    int16_t *medresrow[3]; /* synthfeat: actual-MED rows */
    int lite, sbits[6], tabmask[BM_NM], need_hbase, need_vote;
    int idmapalloc, colmask;
    void *arena; size_t arena_len, arena_off;
    int16_t *stretch_xor; uint16_t *squash_full;
    uint8_t sh_norm[256], sh_hash[256], sh_hashm1[256], sh_apm[2][256];
    const uint8_t *sh_of[BM_NM]; uint32_t *tab_e[BM_NM];
    BmAct act_copy[BM_NM], act_lit[BM_NM], act_non[BM_NM];
    int nact_copy, nact_lit, nact_non;
    int16_t *valrow[4]; int plo_ch[4], phi_ch[4];
    int16_t bias729[4][729]; int type_ema[32];
    int cand_freqfine, cand_agefine;
    int16_t wgt[BM_NWCTX][BM_NM]; /* fp64: 512 = weight 8 */
    BmSEnt *smap[6]; uint8_t *smap_valid[6]; uint32_t *smapx[6]; /* 0:(W,N) 1:W 2:N 3:(W,NW) 4:(NW,N) 5:(N,NE) */
    uint32_t *mtf; int mtfsz, mtfn, mtfmaxpos;
    int xf, rate, wshift, olsshift, actsplit, copyon;
    int olsinit, biasfast, predbase;
    int copymask, baserule, cprof;
    int mtflimit, runext, pend, pend_ci;
    int copyorder, possrc, transpose, noslots, idcode;
    int iddelta, actall;
    int palmode, olsx, mixx, rich, copyx;
    int predsel, apmrate;
    int predema[4][16][7];
    /* work-copybit */
    int copyctx, prev_hit, prev2_hit;
    int extctx, adaptprof, cur_copystage, apmrate2;
    size_t enc_limit;
    int runfine, segremfine, cand_agebk2;
    uint32_t *col_c; int32_t *col_pos, *col_cnt;
    uint32_t cand_px;
    int cand_type, cand_triedmask, cand_distinct, cand_eqpat;
    int cand_age_bk, cand_freq_bk, cand_distW_bk, cand_distN_bk;
    int cand_runbk, vrunbk, succage1bk, succage2bk;
    uint8_t *hitrow_prev, *hitrow_cur;
    int hitabove, seglenbk, segoffbk, segrembk, streakbk;
    int since_lit, lit_streak, signpat;
    uint64_t mask64; uint8_t *palvalid;
    int idmapsz, idmapmask, ringptr, ringn;
    uint64_t *idmap_e; /* c | (id+1)<<32, calloc = empty */
    long pend_off;
    int constch[4], constval[4];
    unsigned mask;
    Enc *enc; Dec *dec;
    /* predictor state */
    int16_t olsw[4][16][12];
    int16_t bias[4][27];
    int ema[4];
    int16_t *resrow[3];
    int32_t *indres; uint8_t *vrun8; /* indirect: last residual under hash(W,N,ch) */
    /* match state */
    long match_off; int match_len;
    /* per-pixel context */
    uint32_t cW,cN,cNW,cNE,cWW,cNN,cWWW,cNNN,succ[3],matchpx;
    int succ_hit[3], eqbits, runbk, gradbk, actbk;
    uint32_t hbase[16];
    int x, y, w;
    /* per-channel context (set before literal bits) */
    int ch, sc, node, pred, med, spreadbk, prevres, prevchv;
    int wv,nv,nwv,nev,wwv,nnv;
    int wres,nres,nwres,neres,wwres,nnres,fdres;
    int normpos, hgt; /* cfg14: 4x4 normalized position */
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
/* zeroed arena for tabs/smaps: one mmap, MADV_HUGEPAGE where
   available (random access over ~40MB of tables; TLB reach).
   Allocation strategy only -- no format semantics. Fallback:
   calloc per object (arena NULL) when mmap unavailable. */
static void *bm_arena_alloc(BmState*s,size_t bytes){
    bytes=(bytes+63)&~(size_t)63;
    if(s->arena){ void *p=(char*)s->arena+s->arena_off;
        s->arena_off+=bytes; return p; }
    return calloc(1,bytes); }
static void bm_arena_open(BmState*s,size_t total){
    s->arena=NULL; s->arena_len=0; s->arena_off=0;
#if defined(__linux__)
    total=(total+(2u<<20)-1)&~((size_t)(2u<<20)-1);
    void *p=mmap(NULL,total,PROT_READ|PROT_WRITE,
                 MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(p!=MAP_FAILED){ s->arena=p; s->arena_len=total;
#ifdef MADV_HUGEPAGE
        madvise(p,total,MADV_HUGEPAGE);
#endif
    }
#else
    (void)total;
#endif
}
static void bm_tab_init(BmTab*t,int size){
    t->e=calloc((size_t)size,4); } /* p=8192,n=0 */
static inline int bm_ishash(int m){
    static const uint8_t h[104]={
      0,0,0,0,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,
      0,0,1,1,1,0,1,0,1,1,0,0,0,1,0,0,1,1,0,0,1,0,0,0,
      0,0,1,1,0,0,0,1,1,0,0,1,0,1,0,0,0,0,0,0,0,1,0,1,
      0,1,1,0,1,0,0,0,1,0,0,0,0,0,0,1,
      0,1,0,1,1,0,1,0,1,0,1,0,0,0,0,0};
    return m>=0&&m<104?h[m]:0; }
static inline void bm_tab_upd_sh(BmTab*t,int idx,int bit,
                                 const uint8_t*sh_tab){
    uint32_t en=t->e[idx];
    int p=(int)(en&0xFFFF)^8192, sh=sh_tab[en>>16];
    int diff=(bit<<14)-p, ad=diff>=0?diff:-diff;
    int d=(ad+(1<<(sh-1)))>>sh; if(diff<0)d=-d;
    p+=d; if(p<2)p=2; if(p>16382)p=16382;
    int n=(int)(en>>16); if(n<255)n++;
    t->e[idx]=(uint32_t)(p^8192)|((uint32_t)n<<16); }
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
/* synthfeat correction (cfg13); see patch_synthfeat.py header */
static inline int bm_synth_corr(int mode,int ch,int eW,int eN,int gW,
    int gN,int gNE,int dWW,int dNN,int prevmedres,int westres){
    if(ch==3) return 0;
    int hand=(mode==4||mode==5);
    if(ch==0){
        if(mode==7) return 0;
        if(hand) return bm_med3(eW+dWW,eN+dNN,0);
        return bm_med3(bm_med3(bm_med3(eN,dWW,gNE),
                               bm_med3(gW,gN,-westres),eN),
                       eN+dNN,eW);
    }
    if(mode==6) return 0;
    if(ch==1) return (prevmedres+(prevmedres>>1))>>1;
    return (prevmedres-(prevmedres>>2))>>1;
}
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
static int bm_state_init(BmState*s,int w,int cfg10,int lite,int cfg11,int cfg12,int cfg13,int cfg14){
    memset(s,0,sizeof(*s));
    s->cfg10=cfg10; s->cur_model=-1; s->lite=lite;
    s->cfg11=lite?0:cfg11; s->cfg12=lite?0:cfg12;
    s->cfg13=lite?0:cfg13; s->cfg14=lite?0:cfg14;
    s->fc=lite?0:(cfg12>>4)&15;
    { static const int sb_full[6]={19,18,18,18,18,18};
      static const int sb_lite[6]={18,17,17,17,17,17};
      for(int m=0;m<6;m++) s->sbits[m]=lite?sb_lite[m]:sb_full[m];
      if(cfg10&64) for(int m=0;m<6;m++) s->sbits[m]++;
      if(s->cfg11&2) for(int m=0;m<6;m++) s->sbits[m]++;
      if(s->fc&4) for(int m=0;m<6;m++) s->sbits[m]--; }
    for(int i=0;i<32;i++) s->type_ema[i]=64;
    s->stretch_xor=malloc(sizeof(int16_t)*16384);
    for(int i=0;i<16384;i++)
        s->stretch_xor[i]=(int16_t)bm_stretch(i^8192);
    s->squash_full=malloc(sizeof(uint16_t)*4096);
    for(int i=0;i<4096;i++)
        s->squash_full[i]=(uint16_t)bm_squash(i-2048);
    bm_tab_init(&s->apm1,BM_NWCTX*33);
    bm_tab_init(&s->apm2,768*33);
    { uint32_t pat[33]; int16_t wrow[BM_NM];
      for(int j=0;j<33;j++)
          pat[j]=(uint32_t)(bm_squash((j-16)*128)^8192);
      for(int m=0;m<BM_NM;m++)
          wrow[m]=(m==4||m==26)?768:(m>=12&&m<=16)?640:
                  (m==0||m==31)?384:(m>=32&&m<40)?384:512;
      for(int i=0;i<BM_NWCTX;i++){
          memcpy(s->apm1.e+i*33,pat,sizeof(pat));
          memcpy(s->wgt[i],wrow,sizeof(wrow)); }
      for(int i=0;i<768;i++) memcpy(s->apm2.e+i*33,pat,sizeof(pat)); }
    for(int r=0;r<4;r++) s->valrow[r]=malloc((size_t)w*8);
    s->mtf=malloc(sizeof(uint32_t)*65536);
    s->palvalid=calloc(65536,1);
    s->idmapsz=8192; s->idmapmask=8191;
    for(int c=0;c<4;c++)for(int a=0;a<16;a++)for(int k=0;k<7;k++)
        s->predema[c][a][k]=256;
    s->vrun8=calloc(w,1);
    s->hitrow_prev=calloc(w,1); s->hitrow_cur=calloc(w,1);
    for(int i=0;i<w;i++) s->hitrow_prev[i]=24;
    for(int r=0;r<3;r++) s->resrow[r]=calloc((size_t)w*4,2);
    if(s->cfg13) for(int r=0;r<3;r++)
        s->medresrow[r]=calloc((size_t)w*4,2);
    return 1; }
/* allocate only what cfg+mask can touch; after bm_apply_cfg
   and mask/mask64 set, encode+decode. Lite caps tables 2^18. */
static void bm_tabs_init(BmState*s){
    int act[BM_NM]={0};
    for(int m=0;m<32;m++) act[m]=(s->mask>>m)&1u;
    if(s->mixx) for(int m=32;m<40;m++) act[m]=1;
    if(s->copyctx&1) for(int m=40;m<46;m++) act[m]=1;
    if(s->copyctx&2) for(int m=46;m<52;m++) act[m]=1;
    if(s->copyctx&8) for(int m=52;m<64;m++) act[m]=1;
    if(s->extctx&4) for(int m=64;m<68;m++) act[m]=1;
    if(s->extctx&8) for(int m=68;m<72;m++) act[m]=1;
    if(s->cfg10&4) for(int m=72;m<76;m++) act[m]=1;
    if(s->cfg10&8) for(int m=80;m<84;m++) act[m]=1;
    if(s->cfg10&16) for(int m=84;m<88;m++) act[m]=1;
    if(s->cfg11&4) for(int m=88;m<92;m++) act[m]=1;
    if(s->cfg11&8) for(int m=92;m<96;m++) act[m]=1;
    if(s->cfg11&16) for(int m=96;m<100;m++) act[m]=1;
    if(s->cfg14&1){ act[100]=1; act[101]=1; }
    if(s->cfg14&2){ act[102]=1; act[103]=1; }
    { size_t total=0;
      for(int m=0;m<BM_NM;m++) if(act[m]){
          int sz=bm_sizes[m]<<((bm_ishash(m)?((s->cfg10&2)?1:0)+((s->cfg11&1)?1:0):0));
          if(s->lite&&sz>(1<<18)) sz=1<<18;
          total+=(size_t)sz*4+64; }
      for(int m=0;m<6;m++){
          if(m>=3&&!(s->copyctx&16)) continue;
          total+=((size_t)1<<s->sbits[m])*sizeof(BmSEnt)+64;
          total+=((size_t)1<<(s->sbits[m]-3))+64;
          if(s->cfg10&32) total+=((size_t)1<<s->sbits[m])*16+64; }
      if(s->copyctx&2){ int cb=s->lite?17:19;
          total+=(size_t)(1<<cb)*12+192; }
      total+=(size_t)(s->lite?s->idmapsz:262144)*8+64;
      if(act[29]) total+=(size_t)(1<<18)*4+64;
      bm_arena_open(s,total); }
    for(int m=0;m<BM_NM;m++){
        if(!act[m]){ s->tab[m].e=NULL; s->tab_e[m]=NULL;
                      s->tabmask[m]=0; continue; }
        int sz=bm_sizes[m]<<((bm_ishash(m)?((s->cfg10&2)?1:0)+((s->cfg11&1)?1:0):0));
        if(s->lite&&sz>(1<<18)) sz=1<<18;
        s->tab[m].e=bm_arena_alloc(s,(size_t)sz*4);
        s->tab_e[m]=s->tab[m].e;
        s->tabmask[m]=sz-1; }
    { int nc=0,nl=0,nn=0;
#define BM_ACT(dst,cnt,m) dst[cnt++]=(BmAct){s->tab_e[m],s->tabmask[m],0,m}
      for(int m=0;m<40;m++) if(act[m]){
          BM_ACT(s->act_copy,nc,m); BM_ACT(s->act_lit,nl,m);
          BM_ACT(s->act_non,nn,m); }
      for(int m=40;m<64;m++) if(act[m]) BM_ACT(s->act_copy,nc,m);
      if(s->extctx&4) for(int m=64;m<68;m++) BM_ACT(s->act_copy,nc,m);
      if(s->extctx&8) for(int m=68;m<72;m++){
          BM_ACT(s->act_lit,nl,m); BM_ACT(s->act_non,nn,m); }
      if(s->cfg10&4) for(int m=72;m<76;m++) BM_ACT(s->act_lit,nl,m);
      if(s->cfg10&8) for(int m=80;m<84;m++) BM_ACT(s->act_copy,nc,m);
      if(s->cfg10&16) for(int m=84;m<88;m++) BM_ACT(s->act_copy,nc,m);
      if(s->cfg11&4) for(int m=88;m<92;m++) BM_ACT(s->act_lit,nl,m);
      if(s->cfg11&8) for(int m=92;m<96;m++) BM_ACT(s->act_copy,nc,m);
      if(s->cfg11&16) for(int m=96;m<100;m++) BM_ACT(s->act_non,nn,m);
      if(s->cfg14&1){ BM_ACT(s->act_copy,nc,100); BM_ACT(s->act_lit,nl,100); BM_ACT(s->act_non,nn,100); BM_ACT(s->act_lit,nl,101); }
      if(s->cfg14&2){ BM_ACT(s->act_lit,nl,102); BM_ACT(s->act_lit,nl,103); }
#undef BM_ACT
      s->nact_copy=nc; s->nact_lit=nl; s->nact_non=nn; }
    { static const uint8_t thr[4][5]={
          {0,0,0,0,0},{2,8,32,128,224},{3,12,48,160,0},
          {4,12,32,96,192}};
      uint8_t *dst[5]={s->sh_norm,s->sh_hash,s->sh_hashm1,
                       s->sh_apm[0],s->sh_apm[1]};
      int rates[5]={s->rate,s->rate,s->rate,s->apmrate,s->apmrate2};
      for(int t=0;t<5;t++) for(int n=0;n<256;n++){
          int sh=2+rates[t]+(t==1);
          if(t==2&&sh>1)sh--; /* cfg12 hash-rate-1, pre-increment */
          if(s->adaptprof){
              for(int k=0;k<5;k++){ int th=thr[s->adaptprof][k];
                  if(th&&n>=th)sh++; } }
          else if(s->cprof==1){ if(n>=8)sh++; if(n>=32)sh++;
              if(n>=128)sh++; }
          else if(s->cprof==2){ if(n>=2)sh++; if(n>=6)sh++;
              if(n>=16)sh++; if(n>=48)sh++; if(n>=128)sh++; }
          else if(s->cprof==0){ if(n>=4)sh++; if(n>=16)sh++;
              if(n>=64)sh++; if(n>=192)sh++; }
          dst[t][n]=(uint8_t)sh; }
      for(int m=0;m<BM_NM;m++)
          s->sh_of[m]=bm_ishash(m)?
              ((s->cfg10&128)&&!(s->cfg12&4)?s->sh_hash:
               !(s->cfg10&128)&&(s->cfg12&4)?s->sh_hashm1:
               s->sh_norm):s->sh_norm;
      { BmAct *lists[3]={s->act_copy,s->act_lit,s->act_non};
        int ns[3]={s->nact_copy,s->nact_lit,s->nact_non};
        for(int l=0;l<3;l++) for(int k=0;k<ns[l];k++)
            lists[l][k].sh=s->sh_of[lists[l][k].m]; } }
    static const int8_t hb_of[BM_NM]={
        -1,-1,-1,-1,0,1,2,3,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,4,5,-1,-1,6,7,8,-1,9,-1,
        10,11,-1,-1,-1,-1,12,-1,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,0,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,13,-1,-1,-1,14,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,15,-1,-1,-1,-1,0,-1,-1,-1,-1,-1,-1,-1};
    s->need_hbase=0;
    for(int m=0;m<BM_NM;m++)
        if(act[m]&&hb_of[m]>=0) s->need_hbase|=1<<hb_of[m];
    if(act[29]) s->need_hbase|=1; /* indres hash: hbase[0] */
    s->need_vote=act[16]||act[62]||act[83]||act[95];
    for(int m=0;m<6;m++){
        if(m>=3&&!(s->copyctx&16)){ s->smap[m]=NULL; continue; }
        s->smap[m]=bm_arena_alloc(s,
            ((size_t)1<<(s->sbits[m]))*sizeof(BmSEnt));
        s->smap_valid[m]=bm_arena_alloc(s,
            (size_t)1<<(s->sbits[m]-3));
        s->smapx[m]=(s->cfg10&32)?bm_arena_alloc(s,
            ((size_t)1<<(s->sbits[m]))*16):NULL;
        } /* calloc + valid bitmap = sentinel miss, any key */
    if(s->copyctx&2){
        int cb=s->lite?17:19; s->colmask=(1<<cb)-1;
        s->col_c=bm_arena_alloc(s,sizeof(uint32_t)*(1<<cb));
        s->col_pos=bm_arena_alloc(s,sizeof(int32_t)*(1<<cb));
        s->col_cnt=bm_arena_alloc(s,sizeof(int32_t)*(1<<cb));
        memset(s->col_pos,0xFF,sizeof(int32_t)*(1<<cb)); }
    s->idmapalloc=s->lite?s->idmapsz:262144;
    s->idmap_e=bm_arena_alloc(s,(size_t)s->idmapalloc*8);
    if(act[29]){
        s->indres=bm_arena_alloc(s,sizeof(int32_t)*(1<<18));
        for(int i=0;i<(1<<18);i++) s->indres[i]=0x7FFFFFFF; } }
static void bm_state_free(BmState*s){
    if(s->arena){
#if defined(__linux__)
        munmap(s->arena,s->arena_len);
#endif
        s->arena=NULL;
    } else {
        for(int m=0;m<BM_NM;m++) free(s->tab[m].e);
        for(int m=0;m<6;m++){ free(s->smap[m]); free(s->smapx[m]);
            free(s->smap_valid[m]); }
        free(s->col_c); free(s->col_pos); free(s->col_cnt);
        free(s->idmap_e); free(s->indres);
    }
    free(s->apm1.e); free(s->apm2.e);
    free(s->stretch_xor); free(s->squash_full);
    for(int r=0;r<4;r++) free(s->valrow[r]);
    free(s->mtf); free(s->palvalid); free(s->vrun8);
    free(s->hitrow_prev); free(s->hitrow_cur);
    for(int r=0;r<3;r++) free(s->resrow[r]);
    for(int r=0;r<3;r++) free(s->medresrow[r]); }
static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key,
                                   uint32_t*slot){
    uint32_t h=bm_hash32((uint32_t)key^(uint32_t)(key>>32)*0x85EBCA6Bu);
    *slot=h&((1u<<s->sbits[m])-1);
    return &s->smap[m][*slot]; }
/* entry from precomputed hash32(key) (single-pixel keys W/N) */
static inline BmSEnt* bm_smap_ent_h(BmState*s,int m,uint32_t h,
                                    uint32_t*slot){
    *slot=h&((1u<<s->sbits[m])-1);
    return &s->smap[m][*slot]; }
/* 0 miss, 1 valid hit, 2 sentinel false-hit: original memset
   0xFF entry has key=~0,val/pos=0xFFFFFFFF, so an empty slot
   "hits" key ~0 (white/white neighbor pair) -- format semantics,
   emulated exactly */
static inline int bm_smap_hit(BmState*s,int m,uint32_t slot,
                              BmSEnt*e,uint64_t key){
    if((s->smap_valid[m][slot>>3]>>(slot&7))&1)
        return e->key==key?1:0;
    return key==~0ull?2:0; }
static inline uint32_t bm_smap_get(BmState*s,int m,uint64_t key,
                                   int*hit,uint32_t*pos){
    uint32_t slot; BmSEnt*e=bm_smap_ent(s,m,key,&slot);
    int st=bm_smap_hit(s,m,slot,e,key);
    *hit=st!=0;
    *pos=st==1?e->pos:0xFFFFFFFFu;
    return st==1?e->val[0]:0xFFFFFFFFu; }
/* st = hit status from pixel start (no smap writes between
   then and put, per map); val[4..7] live in smapx (cfg10&32) */
static inline void bm_smap_put_ent(BmState*s,int m,BmSEnt*e,
                                   uint32_t slot,int st,
                                   uint64_t key,uint32_t val,
                                   uint32_t pos){
    if(st==1&&e->val[0]==val){ e->pos=pos; return; }
    uint32_t *vx=s->smapx[m]?s->smapx[m]+(size_t)slot*4:NULL;
    if(!st){ e->key=key;
        s->smap_valid[m][slot>>3]|=(uint8_t)(1u<<(slot&7));
        for(int k=0;k<4;k++) e->val[k]=val;
        if(vx) for(int k=0;k<4;k++) vx[k]=val; }
    else { if(st==2){ e->key=key;
            for(int k=0;k<4;k++) e->val[k]=0xFFFFFFFFu;
            if(vx) for(int k=0;k<4;k++) vx[k]=0xFFFFFFFFu;
            s->smap_valid[m][slot>>3]|=(uint8_t)(1u<<(slot&7)); }
        if(vx){ int k=0;
            while(k<8&&(k<4?e->val[k]:vx[k-4])!=val)k++;
            if(k==8)k=7;
            for(int j=k;j>0;j--){
                uint32_t pv=j-1<4?e->val[j-1]:vx[j-5];
                if(j<4)e->val[j]=pv; else vx[j-4]=pv; }
            e->val[0]=val; }
        else { int k=0; while(k<4&&e->val[k]!=val)k++;
            if(k==4)k=3;
            for(int j=k;j>0;j--) e->val[j]=e->val[j-1];
            e->val[0]=val; } }
    e->pos=pos; }
static inline void bm_smap_put(BmState*s,int m,uint64_t key,
                               uint32_t val,uint32_t pos){
    uint32_t slot; BmSEnt*e=bm_smap_ent(s,m,key,&slot);
    bm_smap_put_ent(s,m,e,slot,bm_smap_hit(s,m,slot,e,key),
                    key,val,pos); }
/* one mixer bit; encode: *bit in, decode: *bit out.
   stage 0..15 copy, 16 mtf-hit, 17..28 mtf-exp, 29..39 mtf-mant,
   40/41 runext, 48+ch*20+sc literal. */
static double bm_stat_cost[128]; static long bm_stat_cnt[128],
    bm_stat_one[128]; static int bm_stat_on=-1;
static void bm_bit(BmState*s,int stage,int*bit){
    int lit=stage>=48&&stage<128;
    int copystage=stage<16||(stage>=144&&stage<160);
    int cstage=stage<16?stage:12+(stage-144);
    uint64_t actmask=s->mask64;
    if(!copystage||!(s->copyctx&1)) actmask&=~(0x3Full<<40);
    if(!copystage||!(s->copyctx&2)) actmask&=~(0x3Full<<46);
    if(!copystage||!(s->copyctx&8)) actmask&=~(0xFFFull<<52);
    s->cur_copystage=copystage;
    unsigned extmask=0;
    if(copystage&&(s->extctx&4)) extmask|=0xF;
    if(!copystage&&(s->extctx&8)) extmask|=0xF0;
    int wctx=stage;
    if(copystage&&(s->copyctx&4)){
        int phc=s->prev_hit==s->cand_type?0:s->prev_hit==0?1:
                s->prev_hit>=21?2:3;
        wctx=640+cstage*16+((s->actbk>>1)<<2)+phc; }
    else if(s->rich) wctx=stage+BM_NSTAGE*(s->actbk>>1);
    else if(s->actsplit&&(lit||s->actall))
        wctx=stage+(s->actbk>=4?BM_NSTAGE:0);
    if((s->fc&8)&&copystage) wctx=896+cstage*8+s->actbk;
    if(wctx>=BM_NWCTX)wctx=BM_NSTAGE-1;
    int node=s->node, ch=s->ch;
    int sc=s->sc<=10?s->sc:11+((19-s->sc)>4?4:(19-s->sc));
    int idx[BM_NM];
    if((actmask>>0u)&1u) idx[0]=(stage<<8)|(node&255);
    if((actmask>>1u)&1u) idx[1]=(stage<<7)|(((s->wv>s->pred)<<5)|((s->nv>s->pred)<<4)|
           ((s->nwv>s->pred)<<3)|((s->nev>s->pred)<<2)|
           ((s->pred==s->wv)<<1)|(s->prevres>0))<<1|(node&1);
    if((actmask>>2u)&1u) idx[2]=((s->grad729*4+ch)<<5)|(sc<<1)|(node&1);
    if((actmask>>3u)&1u) idx[3]=((s->actbk*16+bm_resbk(s->prevres))<<7)|(ch<<5)|(sc<<1)|(node&1);
    if((actmask>>4u)&1u) idx[4]=(int)(((s->hbase[0]^(uint32_t)(stage<<8)^(uint32_t)node*2654435761u)
                  *0x9E3779B1u)>>(32-20));
    if((actmask>>5u)&1u) idx[5]=(int)(((s->hbase[1]^(uint32_t)(stage<<16)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-19));
    if((actmask>>6u)&1u) idx[6]=(int)(((s->hbase[2]^(uint32_t)(stage<<16)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-19));
    if((actmask>>7u)&1u) idx[7]=(int)(((s->hbase[3]^(uint32_t)(stage<<8)^(uint32_t)node*97u)
                  *0x9E3779B1u)>>(32-18));
    if((actmask>>8u)&1u) idx[8]=(int)(((bm_hash32((uint32_t)(s->wres*512+s->nres+262144)
                    ^(uint32_t)(ch<<4)^(uint32_t)sc^(uint32_t)node*40503u))
                    *0x9E3779B1u)>>(32-19));
    if((actmask>>9u)&1u) idx[9]=(int)(((bm_hash32((uint32_t)(s->wres*131+s->nwres*17+s->neres
                    +65536)^(uint32_t)(ch<<4)^(uint32_t)sc
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-18));
    if((actmask>>10u)&1u) idx[10]=(int)(((bm_hash32((uint32_t)(s->wres*512+s->wwres+262144)
                    ^(uint32_t)(ch<<4)^(uint32_t)sc^(uint32_t)node*40503u))
                    *0x9E3779B1u)>>(32-18));
    if((actmask>>11u)&1u) idx[11]=(int)(((bm_hash32((uint32_t)(s->prevres+512)
                    ^(uint32_t)(ch<<8)^(uint32_t)(sc<<4)^(uint32_t)node))
                  *0x9E3779B1u)>>(32-16));
    if((actmask>>12u)&1u) idx[12]=(sc<<8)|(s->matchlenbk<<5)|((s->src_match>0)<<4)|
            (ch<<2)|((s->src_match>=0)<<1)|(node&1);
    if((actmask>>13u)&1u) idx[13]=(sc<<8)|(s->succagebk<<6)|((s->src_succ>0)<<5)|
            (ch<<3)|((s->src_succ>=0)<<2)|(s->succ_hit[0]<<1)|(node&1);
    if((actmask>>14u)&1u) idx[14]=(sc<<9)|((s->src_wres>0)<<8)|(ch<<6)|
            ((s->wres==0)<<5)|((s->src_wres>=0)<<4)|((s->actbk&7)<<1)|(node&1);
    if((actmask>>15u)&1u) idx[15]=(sc<<9)|((s->src_nres>0)<<8)|(ch<<6)|
            ((s->nres==0)<<5)|((s->src_nres>=0)<<4)|((s->actbk&7)<<1)|(node&1);
    if((actmask>>16u)&1u) idx[16]=(sc<<10)|((s->vote1&15)<<6)|(ch<<4)|((s->nvotes&7)<<1)|(node&1);
    if((actmask>>17u)&1u) idx[17]=(sc<<11)|(s->spreadbk<<8)|(bm_magbk(s->pred-s->med)<<5)|
            (ch<<3)|((s->actbk&3)<<1)|(node&1);
    if((actmask>>18u)&1u) idx[18]=((bm_magbk(s->ema[ch]>>4)<<11)|(sc<<7)|(ch<<5)|
            ((s->gradbk&15)<<1)|(node&1));
    if((actmask>>19u)&1u) idx[19]=(stage<<10)|(s->runbk<<7)|(s->eqbits<<1)|(node&1);
    if((actmask>>20u)&1u) idx[20]=(((s->x&127)<<7)|(sc<<3)|(ch<<1)|(node&1));
    if((actmask>>21u)&1u) idx[21]=(int)(((bm_hash32((uint32_t)(((s->wv>>4)+16)*33+((s->nv>>4)+16))
                    *33u+(uint32_t)((s->nwv>>4)+16)
                    ^(uint32_t)(stage<<8)^(uint32_t)node))
                  *0x9E3779B1u)>>(32-18));
    if((actmask>>22u)&1u) idx[22]=(int)(((s->hbase[4]^(uint32_t)(stage<<8)^(uint32_t)node*131u)
                  *0x9E3779B1u)>>(32-19));
    if((actmask>>23u)&1u) idx[23]=(int)(((s->hbase[5]^(uint32_t)(stage<<8)^(uint32_t)node*97u)
                  *0x9E3779B1u)>>(32-18));
    if((actmask>>24u)&1u) idx[24]=(int)(((bm_hash32((uint32_t)(s->nnres*131+s->wwres*17+s->neres
                    +65536)^(uint32_t)(ch<<4)^(uint32_t)sc
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-18));
    if((actmask>>25u)&1u) idx[25]=(((s->prevchv&255)<<7)|(sc<<3)|(ch<<1)|(node&1));
    if((actmask>>26u)&1u) idx[26]=(int)(((s->hbase[6]^(uint32_t)(stage<<8)^(uint32_t)node*2654435761u)
                  *0x9E3779B1u)>>(32-20));
    if((actmask>>27u)&1u) idx[27]=(int)(((s->hbase[7]^(uint32_t)(sc<<8)^(uint32_t)ch
                    ^(uint32_t)node*40503u)*0x9E3779B1u)>>(32-18));
    if((actmask>>28u)&1u) idx[28]=(int)(((s->hbase[8]^(uint32_t)(sc<<8)^(uint32_t)ch
                    ^(uint32_t)node*40503u)*0x9E3779B1u)>>(32-18));
    if((actmask>>29u)&1u) idx[29]=(int)(((bm_hash32((uint32_t)(s->src_ind+512)
                    ^(uint32_t)(ch<<8)^(uint32_t)(sc<<4)
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-16));
    if((actmask>>30u)&1u) idx[30]=(int)(((s->hbase[9]^(uint32_t)(stage<<8)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-19));
    if((actmask>>31u)&1u) idx[31]=(stage<<7)|(s->actbk<<4)|(s->gradbk<<1)|(node&1);
    if(s->mixx){
    idx[32]=(int)(((s->hbase[10]^(uint32_t)(stage<<8)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-19));
    idx[33]=(int)(((s->hbase[11]^(uint32_t)(stage<<8)^(uint32_t)node*131u)
                  *0x9E3779B1u)>>(32-18));
    idx[34]=(int)(((bm_hash32((uint32_t)((s->prevchv&255)*512+s->wres+512)
                    ^(uint32_t)(ch<<4)^(uint32_t)sc
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-18));
    idx[35]=((s->grad729*16+(sc&15))<<1)|(node&1);
    idx[36]=(stage<<7)|((s->actbk&7)<<4)|((s->eqbits>>1)&7);
    idx[37]=(int)(((s->hbase[12]^(uint32_t)(stage<<8)^(uint32_t)node*97u)
                  *0x9E3779B1u)>>(32-19));
    idx[38]=(int)(((bm_hash32((uint32_t)(s->nwres*131+s->neres*17
                    +s->wwres*7+s->nnres+65536)^(uint32_t)(ch<<4)
                    ^(uint32_t)sc^(uint32_t)node*40503u))
                    *0x9E3779B1u)>>(32-18));
    idx[39]=(((s->x&63)<<7)|((s->y&63)<<1)|(node&1));
    } else for(int m=32;m<40;m++) idx[m]=0;
    if(copystage&&(s->copyctx&27)){
    if(s->copyctx&1) idx[40]=(int)(((bm_hash32(s->cand_px^(uint32_t)(cstage*2654435761u)))
                  *0x9E3779B1u)>>(32-19));
    if(s->copyctx&1) idx[41]=(int)(((bm_hash32(s->cand_px*0x9E3779B1u^s->cW
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-18));
    if(s->copyctx&1) idx[42]=((s->cand_type*24+(s->prev_hit<24?s->prev_hit:23))<<3)
            |s->runbk;
    if(s->copyctx&1) idx[43]=(cstage<<11)|(s->cand_eqpat<<3)|(s->actbk&7);
    if(s->copyctx&1) idx[44]=(int)(((bm_hash32((uint32_t)s->cand_triedmask
                    ^(uint32_t)(s->eqbits<<18)^(uint32_t)(cstage<<24)
                    ^((uint32_t)s->cand_distinct<<28)))
                  *0x9E3779B1u)>>(32-16));
    if(s->copyctx&1) idx[45]=(cstage<<9)|(s->runbk<<6)|(s->vrunbk<<3)|s->cand_runbk;
    if(s->copyctx&2) idx[46]=(cstage<<7)|(s->cand_age_bk<<4)|(s->cand_freq_bk<<1)
            |(s->prev_hit==s->cand_type);
    if(s->copyctx&2) idx[47]=(cstage<<6)|(s->cand_distW_bk<<3)|s->cand_distN_bk;
    if(s->copyctx&2) idx[48]=(cstage<<9)|(s->succagebk<<6)|(s->matchlenbk<<3)
            |(s->actbk&7);
    if(s->copyctx&2) idx[49]=((s->x&7)<<7)|((s->y&7)<<4)|cstage;
    if(s->copyctx&2) idx[50]=(int)(((bm_hash32(s->cand_px
                    ^(uint32_t)(s->prev_hit*40503u)
                    ^(uint32_t)(cstage<<16)))*0x9E3779B1u)>>(32-18));
    if(s->copyctx&2) idx[51]=(int)(((bm_hash32((s->cand_px^s->cW)*0x9E3779B1u
                    ^(s->cand_px^s->cN)^(uint32_t)(cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    if(s->copyctx&8) idx[52]=((s->cand_type*24+(s->hitabove<24?s->hitabove:23))<<3)
            |(s->actbk&7);
    if(s->copyctx&8) idx[53]=(cstage<<9)|(s->seglenbk<<6)|(s->segoffbk<<3)
            |s->segrembk;
    if(s->copyctx&8) idx[54]=((s->cand_type*24+(s->prev_hit<24?s->prev_hit:23))<<3)
            |s->streakbk;
    if(s->copyctx&8) idx[55]=(int)(((bm_hash32(s->hbase[0]^s->cand_px*0x85EBCA6Bu
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-19));
    if(s->copyctx&8) idx[56]=(int)(((bm_hash32((s->cand_px^s->cNW)*0x9E3779B1u
                    ^(s->cand_px^s->cNE)^(uint32_t)(cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    { int p2=s->prev2_hit==0?0:s->prev2_hit==2?1:s->prev2_hit==3?2:
             s->prev2_hit==7?3:s->prev2_hit==8?4:s->prev2_hit==18?5:
             s->prev2_hit==21?6:7;
      if(s->copyctx&8) idx[57]=((s->cand_type*24+(s->prev_hit<24?s->prev_hit:23))<<3)
              |p2; }
    if(s->copyctx&8) idx[58]=(int)(((bm_hash32(s->cand_px
                    ^(uint32_t)(s->hitabove*2654435761u)
                    ^(uint32_t)(s->prev_hit*40503u)
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-18));
    if(s->copyctx&8) idx[59]=((s->cand_type*8+(s->segoffbk==0)*4+(s->segrembk==0)*2
              +(s->runbk>=4))<<3)|s->vrunbk;
    if(s->copyctx&8) idx[60]=((s->signpat*18+cstage)<<3)|(s->actbk&7);
    if(s->copyctx&8) idx[61]=(int)(((bm_hash32((s->cand_px^s->matchpx)*0x9E3779B1u
                    ^(s->cand_px^(s->succ_hit[0]?s->succ[0]:0))
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-18));
    if(s->copyctx&8) idx[62]=((s->vote1&15)<<7)|((s->nvotes&7)<<4)|cstage;
    if(s->copyctx&8) idx[63]=(int)(((bm_hash32((s->cand_px^s->cWW)*0x9E3779B1u
                    ^(s->cand_px^s->cNN)^(uint32_t)(cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    } else for(int m=40;m<64;m++) idx[m]=0;
    if(extmask){
    int pc=s->prev_hit==0?0:s->prev_hit==2?1:
           s->prev_hit>=3&&s->prev_hit<=6?2:s->prev_hit==1?3:
           s->prev_hit==7||s->prev_hit==8?4:s->prev_hit==21?6:
           s->prev_hit>=22?7:5;
    int hc=s->hitabove==0?0:s->hitabove==2?1:
           s->hitabove>=3&&s->hitabove<=6?2:s->hitabove==1?3:
           s->hitabove==7||s->hitabove==8?4:s->hitabove==21?6:
           s->hitabove>=22?7:5;
    if(extmask&0xF) idx[64]=((s->cand_type*16+s->runfine)<<3)|(s->actbk&7);
    if(extmask&0xF) idx[65]=((s->cand_type*16+s->segremfine)<<2)|(pc&3);
    if(extmask&0xF) idx[66]=((s->cand_type*8+pc)<<3)|hc;
    if(extmask&0xF) idx[67]=(int)(((bm_hash32(s->cand_px
                    ^(uint32_t)(((s->x-s->y)&15)|(((s->x+s->y)&15)<<4))
                      *2654435761u
                    ^((uint32_t)cstage<<8) /* merge11: cstage<0 on lit stages, UB fix, value-identical */
                    ^(uint32_t)(s->cand_agebk2<<20)))
                  *0x9E3779B1u)>>(32-18));
    if(extmask&0xF0) idx[68]=(((pc*16+sc)<<2)|ch)<<2|(s->actbk&3);
    if(extmask&0xF0) idx[69]=(((hc*16+sc)<<2)|ch)<<2|(s->streakbk&3);
    { int sp=0; int rv[4]={s->wres,s->nres,s->nwres,s->neres};
      for(int k=0;k<4;k++) sp=sp*3+(rv[k]>0?2:rv[k]<0?0:1);
      if(extmask&0xF0) idx[70]=(sp*16+sc); }
    if(extmask&0xF0) idx[71]=(int)(((s->hbase[13]^(uint32_t)(stage<<8)
                    ^(uint32_t)node*40503u)*0x9E3779B1u)>>(32-19));
    } else for(int m=64;m<72;m++) idx[m]=0;
    if(s->cfg10&28){
    int pc2=s->prev_hit==0?0:s->prev_hit==2?1:
           s->prev_hit>=3&&s->prev_hit<=6?2:s->prev_hit==1?3:
           s->prev_hit==7||s->prev_hit==8?4:s->prev_hit==21?6:
           s->prev_hit>=22?7:5;
    int hc2=s->hitabove==0?0:s->hitabove==2?1:
           s->hitabove>=3&&s->hitabove<=6?2:s->hitabove==1?3:
           s->hitabove==7||s->hitabove==8?4:s->hitabove==21?6:
           s->hitabove>=22?7:5;
    if(s->cfg10&4) idx[72]=((bm_magbk(s->wres)*8+bm_magbk(s->nres))*16+sc)*4+ch;
    if(s->cfg10&4) idx[73]=(int)(((bm_hash32((uint32_t)(s->wres*512+s->nres+262144)
                    ^(uint32_t)(s->prevres*131+65536)
                    ^(uint32_t)(ch<<4)^(uint32_t)sc
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-18));
    { int d1=s->wv>s->nwv?s->wv-s->nwv:s->nwv-s->wv;
      int d2=s->nv>s->nwv?s->nv-s->nwv:s->nwv-s->nv;
      int dir=d1*2<d2?0:d2*2<d1?1:2;
      if(s->cfg10&4) idx[74]=((dir*8+(s->actbk&7))*16+sc)*4+ch; }
    if(s->cfg10&4) idx[75]=(int)(((s->hbase[14]^(uint32_t)(stage<<8)
                    ^(uint32_t)node*40503u)*0x9E3779B1u)>>(32-19));
    if(s->cfg10&8) idx[80]=(s->cand_type&31)*8+((s->type_ema[s->cand_type&31]>>5)>7?7:
            (s->type_ema[s->cand_type&31]>>5));
    if(s->cfg10&8) idx[81]=(((s->cand_type&31)*8+pc2)*8+hc2);
    if(s->cfg10&8) idx[82]=(int)(((bm_hash32(s->cand_px^(s->cNW*0x9E3779B1u)
                    ^(s->cNE*0x85EBCA6Bu)^((uint32_t)cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    if(s->cfg10&8) idx[83]=(((s->vote1&15)*8+(s->nvotes&7))<<5)|(s->cand_type&31);
    if(s->cfg10&16) idx[84]=((s->runfine*16+s->segremfine)<<5)|(s->cand_type&31);
    if(s->cfg10&16) idx[85]=(((s->cand_type&31)*16+s->cand_freqfine)<<3)|(s->actbk&7);
    if(s->cfg10&16) idx[86]=(((s->cand_type&31)*16+s->cand_agefine)<<3)|(s->actbk&7);
    if(s->cfg10&16) idx[87]=(int)(((bm_hash32((s->cand_px^s->matchpx)*0x9E3779B1u
                    ^(s->cand_px^(s->succ_hit[0]?s->succ[0]:0))
                    ^(uint32_t)(s->prev_hit*40503u)
                    ^((uint32_t)cstage<<8)))*0x9E3779B1u)>>(32-18));
    } else for(int m=72;m<BM_NM;m++) idx[m]=0;
    if(s->cfg11&28){
    if(s->cfg11&4) idx[88]=((bm_magbk(s->wres)*8+bm_magbk(s->nwres))*16+sc)*4+ch;
    if(s->cfg11&4) idx[89]=(int)(((bm_hash32((uint32_t)(((s->wv>>2)+64)*131
                    +((s->nv>>2)+64))^(uint32_t)(s->prevres*131+65536)
                    ^(uint32_t)(ch<<4)^(uint32_t)sc
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-18));
    if(s->cfg11&4){ int d1=s->wv>s->nwv?s->wv-s->nwv:s->nwv-s->wv;
      int d2=s->nv>s->nwv?s->nv-s->nwv:s->nwv-s->nv;
      int dir=d1*2<d2?0:d2*2<d1?1:2;
      idx[90]=((dir*8+(s->spreadbk&7))*16+sc)*4+ch; }
    if(s->cfg11&4) idx[91]=(int)(((s->hbase[15]^(uint32_t)(stage<<8)
                    ^(uint32_t)node*40503u)*0x9E3779B1u)>>(32-19));
    if(s->cfg11&8) idx[92]=(int)(((bm_hash32(s->cand_px^(s->cW*0x9E3779B1u)
                    ^(s->cN*0x85EBCA6Bu)^((uint32_t)cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    if(s->cfg11&8) idx[93]=(((s->cand_type&31)*16+s->runfine)<<3)|(s->vrunbk&7);
    if(s->cfg11&8) idx[94]=(int)(((bm_hash32(s->cand_px
                    ^(s->succ_hit[0]?s->succ[0]:0)*0x85EBCA6Bu
                    ^s->matchpx^((uint32_t)cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    if(s->cfg11&8) idx[95]=((s->vote1&15)<<7)|((s->segremfine&15)<<3)
                    |(s->cand_type&7);
    if(s->cfg11&16) idx[96]=(int)(((s->hbase[0]^(uint32_t)(stage<<8)
                    ^(uint32_t)node*2654435761u)*0x9E3779B1u)>>(32-19));
    if(s->cfg11&16) idx[97]=(((sc&15)*8+(s->actbk&7))<<3)
                    |(s->prev_hit>=21?7:s->prev_hit&7);
    if(s->cfg11&16) idx[98]=(int)(((bm_hash32((s->succ_hit[0]?s->succ[0]:0)
                    ^(s->cW*0x9E3779B1u)^(uint32_t)node*40503u))
                  *0x9E3779B1u)>>(32-18));
    if(s->cfg11&16) idx[99]=(((sc&15)<<6)|((s->actbk&7)<<3)|((s->eqbits>>3)&7));
    }
    if(s->cfg14&1){ /* N4 normalized position 4x4 */
    idx[100]=((s->normpos*16+sc)*4+ch)*2+(node&1);
    { int d1=s->wv>s->nwv?s->wv-s->nwv:s->nwv-s->wv;
      int d2=s->nv>s->nwv?s->nv-s->nwv:s->nwv-s->nv;
      int dir=d1*2<d2?0:d2*2<d1?1:2;
      idx[101]=((s->normpos*3+dir)*16+sc)*4+ch; } }
    if(s->cfg14&2){ /* N10 far-diagonal residual (x+2,y-1) */
    idx[102]=((bm_resbk(s->fdres)*16+sc)*4+ch)*2+(node&1);
    idx[103]=((bm_magbk(s->fdres)*8+bm_magbk(s->neres))*16+sc)*4+ch; }
    { int hs=((s->cfg10&2)?1:0)+((s->cfg11&1)?1:0);
    if(hs){ /* hash-wide subset, +hs index bits */
    if((actmask>>4u)&1u) idx[4]=(int)(((s->hbase[0]^(uint32_t)(stage<<8)^(uint32_t)node*2654435761u)
                  *0x9E3779B1u)>>(32-(20+hs)));
    if((actmask>>5u)&1u) idx[5]=(int)(((s->hbase[1]^(uint32_t)(stage<<16)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-(19+hs)));
    if((actmask>>6u)&1u) idx[6]=(int)(((s->hbase[2]^(uint32_t)(stage<<16)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-(19+hs)));
    if((actmask>>26u)&1u) idx[26]=(int)(((s->hbase[6]^(uint32_t)(stage<<8)^(uint32_t)node*2654435761u)
                  *0x9E3779B1u)>>(32-(20+hs)));
    if((actmask>>30u)&1u) idx[30]=(int)(((s->hbase[9]^(uint32_t)(stage<<8)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-(19+hs)));
    idx[32]=(int)(((s->hbase[10]^(uint32_t)(stage<<8)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-(19+hs)));
    idx[37]=(int)(((s->hbase[12]^(uint32_t)(stage<<8)^(uint32_t)node*97u)
                  *0x9E3779B1u)>>(32-(19+hs)));
    if(copystage&&(s->copyctx&27)){
    if(s->copyctx&1) idx[40]=(int)(((bm_hash32(s->cand_px^(uint32_t)(cstage*2654435761u)))
                  *0x9E3779B1u)>>(32-(19+hs)));
    if(s->copyctx&8) idx[55]=(int)(((bm_hash32(s->hbase[0]^s->cand_px*0x85EBCA6Bu
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-(19+hs)));
    } } }
    int logits[BM_NM]; uint32_t *eptr[BM_NM]; uint32_t eval_[BM_NM];
    int sum=0;
    int16_t *W=s->wgt[wctx];
    const BmAct *actlist=copystage?s->act_copy:lit?s->act_lit:s->act_non;
    int nact=copystage?s->nact_copy:lit?s->nact_lit:s->nact_non;
    for(int k=0;k<nact;k++){ const BmAct*a=&actlist[k];
        eptr[k]=a->e+(idx[a->m]&a->mask); }
    for(int k=0;k<nact;k++) __builtin_prefetch(eptr[k],1,1);
    { const int16_t *stretch=s->stretch_xor;
      for(int k=0;k<nact;k++){ uint32_t en=*eptr[k]; eval_[k]=en;
          int lg=stretch[en&0xFFFF]; logits[k]=lg;
          sum+=W[actlist[k].m]*lg; } }
    int logit=sum>>14;
    if(s->fc&1) logit=logit*38>>6; /* flatclose temperature */
    int pmix=s->squash_full[logit<-2048?0:logit>2047?4095:logit+2048];
    /* APM1: per weight-context; APM2: stageclass x activity */
    int xx=logit+2048; if(xx<0)xx=0; if(xx>4095)xx=4095;
    int ap1=wctx*33+(xx>>7); if(ap1>wctx*33+31)ap1=wctx*33+31;
    uint32_t a1e0=s->apm1.e[ap1], a1e1=s->apm1.e[ap1+1];
    int ap1a=(int)(a1e0&0xFFFF)^8192;
    int ap1b=(int)(a1e1&0xFFFF)^8192;
    int p=(s->cfg12&1)?pmix:ap1a+((ap1b-ap1a)*(xx&127)>>7);
    int lg2=s->stretch_xor[(p<2?2:p>16382?16382:p)^8192];
    int yy=lg2+2048; if(yy<0)yy=0; if(yy>4095)yy=4095;
    int ap2ctx=(copystage&&(s->copyctx&4)&&!s->rich)?
        256+cstage*16+(s->actbk<<1)+(s->prev_hit==s->cand_type)
        :s->rich?
        ((((stage<16?0:stage<48?1:2)*16+(sc&15))*8+(s->actbk&7))<<1)
            |(node&1)
        :((sc*8+(s->actbk&7))<<1)|(node&1);
    int ap2=ap2ctx*33+(yy>>7); if(ap2>ap2ctx*33+31)ap2=ap2ctx*33+31;
    uint32_t a2e0=s->apm2.e[ap2], a2e1=s->apm2.e[ap2+1];
    int ap2a=(int)(a2e0&0xFFFF)^8192;
    int ap2b=(int)(a2e1&0xFFFF)^8192;
    if(!(s->cfg12&2)) p=ap2a+((ap2b-ap2a)*(yy&127)>>7);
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
    int bitv=*bit;
    int err=(bitv<<14)-pmix;
    int wsh=s->wshift+((copystage&&(s->cfg10&128))?1:0);
    int cl=(s->cfg12&8)?8192:4096;
    /* tab update sign is known from bit (p in [2,16382]);
       weight update is identity when logit==0 (W already
       clamped to [-2048,4096] by init/updates) */
    if(bitv){
      for(int k=0;k<nact;k++){ uint32_t en=eval_[k];
        int pp=(int)(en&0xFFFF)^8192;
        int sh=actlist[k].sh[en>>16];
        pp+=(16384-pp+(1<<(sh-1)))>>sh; if(pp>16382)pp=16382;
        int n=(int)(en>>16); if(n<255)n++;
        *eptr[k]=(uint32_t)(pp^8192)|((uint32_t)n<<16);
        int lg=logits[k];
        if(lg){ int m=actlist[k].m;
          int nw=W[m]+((err*lg)>>wsh);
          if(nw>cl)nw=cl; if(nw<-cl/2)nw=-cl/2;
          W[m]=(int16_t)nw; } }
    } else {
      for(int k=0;k<nact;k++){ uint32_t en=eval_[k];
        int pp=(int)(en&0xFFFF)^8192;
        int sh=actlist[k].sh[en>>16];
        pp-=(pp+(1<<(sh-1)))>>sh; if(pp<2)pp=2;
        int n=(int)(en>>16); if(n<255)n++;
        *eptr[k]=(uint32_t)(pp^8192)|((uint32_t)n<<16);
        int lg=logits[k];
        if(lg){ int m=actlist[k].m;
          int nw=W[m]+((err*lg)>>wsh);
          if(nw>cl)nw=cl; if(nw<-cl/2)nw=-cl/2;
          W[m]=(int16_t)nw; } }
    }
    { const uint8_t *ash=s->sh_apm[lit?0:1];
      uint32_t *aptr[4]={&s->apm1.e[ap1],&s->apm1.e[ap1+1],
                         &s->apm2.e[ap2],&s->apm2.e[ap2+1]};
      uint32_t aen[4]={a1e0,a1e1,a2e0,a2e1};
      if(bitv) for(int k=0;k<4;k++){
          if(k<2?(s->cfg12&1):(s->cfg12&2)) continue;
          uint32_t en=aen[k];
          int pp=(int)(en&0xFFFF)^8192, sh=ash[en>>16];
          pp+=(16384-pp+(1<<(sh-1)))>>sh; if(pp>16382)pp=16382;
          int n=(int)(en>>16); if(n<255)n++;
          *aptr[k]=(uint32_t)(pp^8192)|((uint32_t)n<<16); }
      else for(int k=0;k<4;k++){
          if(k<2?(s->cfg12&1):(s->cfg12&2)) continue;
          uint32_t en=aen[k];
          int pp=(int)(en&0xFFFF)^8192, sh=ash[en>>16];
          pp-=(pp+(1<<(sh-1)))>>sh; if(pp<2)pp=2;
          int n=(int)(en>>16); if(n<255)n++;
          *aptr[k]=(uint32_t)(pp^8192)|((uint32_t)n<<16); } }
    if(copystage&&(s->cfg10&8)){
        int t=s->cand_type&31;
        s->type_ema[t]+=((bitv<<8)-s->type_ema[t])>>4; }
}
/* precomputed candidate residual predbit parts: a,e,rc>0 */
static inline int bm_predbit_pre(int a,int e,int pos,int sc){
    if(sc==0) return a!=0;
    if(sc==1) return pos;
    if(sc<=10) return e>sc-2;
    return (a>>(19-sc))&1; }
static void bm_set_src_pre(BmState*s,int sc,int pre[8][3],int ncand,
                           int indr,int wres,int nres){
    s->src_match=s->match_len>0?
        bm_predbit_pre(pre[0][0],pre[0][1],pre[0][2],sc):-1;
    s->src_succ=s->succ_hit[0]?
        bm_predbit_pre(pre[1][0],pre[1][1],pre[1][2],sc):-1;
    s->src_wres=bm_predbit_res(wres,sc);
    s->src_nres=bm_predbit_res(nres,sc);
    s->src_ind=indr;
    int v1=0,nv=0;
    if(s->need_vote) for(int i=0;i<ncand;i++){
        if(i==0&&s->match_len==0) continue;
        if(i==1&&!s->succ_hit[0]) continue;
        int b=bm_predbit_pre(pre[i][0],pre[i][1],pre[i][2],sc);
        nv++; v1+=b; }
    s->vote1=v1; s->nvotes=nv>7?7:nv;
}
/* set source-model fields for a literal bit from candidate residuals */
static void bm_set_src(BmState*s,int sc,int candres[8],int ncand){
    s->src_match=s->match_len>0?bm_predbit_res(candres[0],sc):-1;
    s->src_succ=s->succ_hit[0]?bm_predbit_res(candres[1],sc):-1;
    s->src_wres=bm_predbit_res(s->wres,sc);
    s->src_nres=bm_predbit_res(s->nres,sc);
    s->src_ind=candres[7]; /* indirect residual value itself */
    int v1=0,nv=0;
    if(s->need_vote) for(int i=0;i<ncand;i++){
        if(i==0&&s->match_len==0) continue;
        if(i==1&&!s->succ_hit[0]) continue;
        int b=bm_predbit_res(candres[i],sc);
        if(b>=0){ nv++; v1+=b; } }
    s->vote1=v1; s->nvotes=nv>7?7:nv;
}
static int bm_hashcache(BmState*s){ return s->palmode==6; }
static int bm_ring(BmState*s){ return s->palmode==3||s->palmode==4; }
static int bm_id_lookup_h(BmState*s,uint32_t c,uint32_t hc){
    if(bm_hashcache(s)){
        int slot=(int)(hc&(uint32_t)(s->mtfsz-1));
        return (s->palvalid[slot]&&s->mtf[slot]==c)?slot:-1; }
    uint32_t h=hc&(uint32_t)s->idmapmask;
    for(;;){ uint64_t e=s->idmap_e[h];
        if(!(e>>32)) return -1;
        if((uint32_t)e==c){ int id=(int)(e>>32)-1;
            return (id<s->mtfn&&s->mtf[id]==c)?id:-1; }
        h=(h+1)&(uint32_t)s->idmapmask; } }
static int bm_id_lookup(BmState*s,uint32_t c){
    return bm_id_lookup_h(s,c,bm_hash32(c)); }
static void bm_id_insert(BmState*s,uint32_t c,int id){
    uint32_t h=bm_hash32(c)&(uint32_t)s->idmapmask;
    for(;;){ uint64_t e=s->idmap_e[h];
        if(!(e>>32)||(uint32_t)e==c){
            s->idmap_e[h]=(uint64_t)c|((uint64_t)(id+1)<<32); return; }
        h=(h+1)&(uint32_t)s->idmapmask; } }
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
    if(s->need_vote)
        for(int i=0;i<4;i++) if(pb[i]>=0){ nv++; v1+=pb[i]; }
    s->vote1=v1; s->nvotes=nv; }
/* work-copybit helpers */
static inline int bm_runbk_of(int v){
    return v==0?0:v==1?1:v<=3?2:v<=7?3:v<=15?4:v<=31?5:v<=63?6:7; }
static inline int bm_coldist_bk(uint32_t a,uint32_t b){
    int d=abs((int)(a&255)-(int)(b&255))+
          abs((int)((a>>8)&255)-(int)((b>>8)&255))+
          abs((int)((a>>16)&255)-(int)((b>>16)&255));
    return d==0?0:d<=4?1:d<=16?2:d<=64?3:d<=192?4:d<=384?5:6; }
static inline int bm_age_bk(long age){
    return age<0?0:age<=2?1:age<=8?2:age<=32?3:age<=128?4:
           age<=512?5:age<=4096?6:7; }
static inline int bm_finebk(int v){
    return v<0?0:v<=4?v:v<=6?5:v<=8?6:v<=12?7:v<=16?8:v<=24?9:v<=32?10:
           v<=48?11:v<=64?12:v<=96?13:v<=128?14:15; }
static inline int bm_agebk2(long age){
    return age<=1?0:age<=2?1:age<=4?2:age<=8?3:age<=16?4:
           age<=32?5:age<=64?6:age<=128?7:age<=256?8:age<=512?9:
           age<=1024?10:age<=2048?11:age<=4096?12:age<=16384?13:
           age<=65536?14:15; }
static inline int bm_freq_bk(int c){
    return c==0?0:c==1?1:c==2?2:c<=4?3:c<=8?4:c<=16?5:c<=64?6:7; }
/* color map: last pos + count, probe-capped, deterministic */
static void bm_col_lookup(BmState*s,uint32_t c,long i,
                          int*age_bk,int*freq_bk){
    s->cand_freqfine=0; s->cand_agefine=0;
    uint32_t h=bm_hash32(c)&(uint32_t)s->colmask;
    for(int k=0;k<64;k++){
        if(s->col_pos[h]<0){ *age_bk=0; *freq_bk=0; return; }
        if(s->col_c[h]==c){
            *age_bk=bm_age_bk(i-(long)s->col_pos[h]);
            *freq_bk=bm_freq_bk(s->col_cnt[h]);
            s->cand_agefine=bm_agebk2(i-(long)s->col_pos[h]);
            { int cc=s->col_cnt[h],f=0; while(cc>1&&f<15){cc>>=1;f++;}
              s->cand_freqfine=f; }
            return; }
        h=(h+1)&(uint32_t)s->colmask; }
    *age_bk=0; *freq_bk=0; }
static void bm_col_update(BmState*s,uint32_t c,long i){
    uint32_t h0=bm_hash32(c)&(uint32_t)s->colmask, h=h0;
    for(int k=0;k<64;k++){
        if(s->col_pos[h]<0||s->col_c[h]==c){
            if(s->col_pos[h]<0){ s->col_c[h]=c; s->col_cnt[h]=0; }
            s->col_pos[h]=(int32_t)i;
            if(s->col_cnt[h]<1000000) s->col_cnt[h]++;
            return; }
        h=(h+1)&(uint32_t)s->colmask; }
    s->col_c[h0]=c; s->col_pos[h0]=(int32_t)i; s->col_cnt[h0]=1; }
/* shared per-pixel walk; encode reads px[], decode writes px[] */
static int bm_walk(BmState*s,uint32_t*px,int w,int h){
    int run=0;
    s->prev_hit=24; s->prev2_hit=24;
    s->since_lit=0; s->lit_streak=0;
    if(s->olsinit) for(int c=0;c<4;c++) for(int a=0;a<8;a++){
        s->olsw[c][a][1]=128; s->olsw[c][a][2]=-128; }
    s->w=w; s->hgt=h;
    int16_t zero_vals[4];
    { int zv[4]; bm_vals(s,0,zv);
      for(int c=0;c<4;c++) zero_vals[c]=(int16_t)zv[c]; }
    int need_seg=(s->copyctx&9)||(s->extctx&12)||(s->cfg10&16)||(s->cfg11&8);
    uint32_t prev_hash=0; /* hash32(prev cur) */
    for(int y=0;y<h;y++){
        /* prev-row equal-run [ps,pe] containing x, monotonic;
           seglen=pe-ps, segoff=x-ps, segrem=pe-x-1,
           hrun_prev[x]=x-ps (exact vs old seg/hrun arrays) */
        int ps=0,pe=0,ps_prev=0;
        const uint32_t *prow=y?px+(size_t)(y-1)*w:NULL;
        if(y&&need_seg){ while(pe+1<w&&prow[pe+1]==prow[0])pe++; }
        int16_t *valcur=s->valrow[y&3];
        int16_t *valprev=s->valrow[(y+3)&3];
        int16_t *valprev2=s->valrow[(y+2)&3];
        int16_t *valprev3=s->valrow[(y+1)&3];
        if(s->enc&&s->enc_limit&&s->enc->out_len>=s->enc_limit) return 2; /* exact abort: payload only grows */
        s->y=y;
        int16_t *rcur=s->resrow[y%3];
        int16_t *rprev=s->resrow[(y+2)%3];
        int16_t *rprev2=s->resrow[(y+1)%3];
        int16_t *mrcur=s->cfg13?s->medresrow[y%3]:NULL;
        for(int x=0;x<w;x++){
            s->x=x;
            if(s->cfg14&1){ int qx=w>1?(x*4)/w:0; if(qx>3)qx=3;
                int qy=h>1?(y*4)/h:0; if(qy>3)qy=3;
                s->normpos=qy*4+qx; }
            if(y&&need_seg) while(x>pe){ ps_prev=ps; ps=pe+1; pe=ps;
                while(pe+1<w&&prow[pe+1]==prow[ps])pe++; }
            size_t i=(size_t)y*w+x;
            uint32_t cur=s->enc?px[i]:0;
            s->cW=x?px[i-1]:0; s->cN=y?px[i-w]:0;
            s->cNW=(x&&y)?px[i-w-1]:0;
            s->cNE=(y&&x+1<w)?px[i-w+1]:s->cN;
            s->cWW=x>1?px[i-2]:s->cW; s->cNN=y>1?px[i-2*w]:s->cN;
            s->cWWW=x>2?px[i-3]:s->cWW;
            s->cNNN=y>2?px[i-3*w]:s->cNN;
            uint32_t spos[6]={0,0,0,0,0,0};
            uint64_t key0=((uint64_t)s->cW<<32)|s->cN;
            uint32_t sl0,sl1,sl2,sl3=0,sl4=0,sl5=0;
            int st3=0,st4=0,st5=0;
            uint32_t hashW=x?prev_hash:0; /* hash32(cW), cW=0 at x=0 */
            uint32_t hashN=y?bm_hash32(s->cN):0;
            BmSEnt *se0=bm_smap_ent(s,0,key0,&sl0);
            BmSEnt *se1=bm_smap_ent_h(s,1,hashW,&sl1);
            BmSEnt *se2=bm_smap_ent_h(s,2,hashN,&sl2);
            BmSEnt *se3=NULL,*se4=NULL,*se5=NULL;
            uint64_t key3=0,key4=0,key5=0;
            int st0=bm_smap_hit(s,0,sl0,se0,key0);
            int st1=bm_smap_hit(s,1,sl1,se1,s->cW);
            int st2=bm_smap_hit(s,2,sl2,se2,s->cN);
            s->succ_hit[0]=st0!=0;
            s->succ_hit[1]=st1!=0;
            s->succ_hit[2]=st2!=0;
            s->succ[0]=st0==1?se0->val[0]:0xFFFFFFFFu;
            s->succ[1]=st1==1?se1->val[0]:0xFFFFFFFFu;
            s->succ[2]=st2==1?se2->val[0]:0xFFFFFFFFu;
            spos[0]=st0==1?se0->pos:0xFFFFFFFFu;
            spos[1]=st1==1?se1->pos:0xFFFFFFFFu;
            spos[2]=st2==1?se2->pos:0xFFFFFFFFu;
            uint32_t succslot[4],succw1;
            for(int k=0;k<4;k++)
                succslot[k]=st0==1?se0->val[k]:0xFFFFFFFFu;
            succw1=st1==1?se1->val[1]:0xFFFFFFFFu;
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
            if((s->extctx&4)||(s->cfg10&16)||(s->cfg11&8)){
                s->runfine=bm_finebk(run);
                s->segremfine=bm_finebk(y&&pe>ps?pe-x-1:0); }
            s->vrunbk=bm_runbk_of(s->vrun8[x]);
            s->hitabove=y?s->hitrow_prev[x]:24;
            if((s->copyctx&8)||(s->extctx&12)){
              s->seglenbk=bm_runbk_of(y?pe-ps:0);
              s->segoffbk=bm_runbk_of(y?x-ps:0);
              s->segrembk=bm_runbk_of(y&&pe>ps?pe-x-1:0);
              s->streakbk=bm_runbk_of(s->prev_hit>=21?s->lit_streak
                                                      :s->since_lit); }
            if(s->copyctx&8){ int sp=0;
              for(int c=0;c<3;c++){
                  int d=(int)((s->cW>>(8*c))&255)
                       -(int)((s->cN>>(8*c))&255);
                  sp=sp*3+(d>0?2:d<0?0:1); }
              s->signpat=sp; }
            if(s->need_hbase&(1<<0)) s->hbase[0]=bm_hash32(s->cW*0x9E3779B1u^s->cN);
            if(s->need_hbase&(1<<1)) s->hbase[1]=hashW;
            if(s->need_hbase&(1<<2)) s->hbase[2]=hashN;
            if(s->need_hbase&(1<<3)) s->hbase[3]=bm_hash32(s->cNW^s->cNE*3u^s->cWW*5u^s->cNN*7u);
            if(s->need_hbase&(1<<4)) s->hbase[4]=bm_hash32(((s->cW>>2)&0x3F3F3F3Fu)*0x9E3779B1u^
                                  ((s->cN>>2)&0x3F3F3F3Fu));
            if(s->need_hbase&(1<<5)) s->hbase[5]=bm_hash32(s->cWW^s->cNN*3u);
            if(s->need_hbase&(1<<6)) s->hbase[6]=bm_hash32(s->cW*0x9E3779B1u^s->cN*0x85EBCA6Bu^
                                  s->cNW*0xC2B2AE35u);
            if(s->need_hbase&(1<<7)) s->hbase[7]=bm_hash32(s->matchpx^(uint32_t)s->matchlenbk);
            if(s->need_hbase&(1<<8)) s->hbase[8]=bm_hash32(s->succ_hit[0]?s->succ[0]:0);
            if(s->need_hbase&(1<<9)) s->hbase[9]=bm_hash32((s->cW^s->cN)*0x9E3779B1u^
                                  (s->cNW^s->cNE));
            if(s->need_hbase&(1<<10)) s->hbase[10]=bm_hash32(((s->cW>>4)&0x0F0F0F0Fu)*0x9E3779B1u^
                                   ((s->cN>>4)&0x0F0F0F0Fu)^s->cNW);
            if(s->need_hbase&(1<<11)) s->hbase[11]=bm_hash32(s->cNW^s->cNE*0x85EBCA6Bu^
                                   s->cWW*3u^s->cNN*5u);
            if(s->need_hbase&(1<<12)) s->hbase[12]=bm_hash32(s->cW^s->cNW*0x85EBCA6Bu^
                                   s->cN*3u^s->cNE*7u);
            if(s->need_hbase&(1<<13)) s->hbase[13]=bm_hash32(s->cWWW^s->cNNN*3u^s->cW*5u);
            if(s->need_hbase&(1<<14)) s->hbase[14]=bm_hash32(s->cW*0x9E3779B1u^s->cNW);
            if(s->need_hbase&(1<<15)) s->hbase[15]=bm_hash32(s->cN*0x9E3779B1u^s->cNE);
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
                uint32_t succw23[2]={0xFFFFFFFFu,0xFFFFFFFFu};
                uint32_t succn12[2]={0xFFFFFFFFu,0xFFFFFFFFu};
                if(s->copyx){
                  if(st1==1){ succw23[0]=se1->val[2];
                              succw23[1]=se1->val[3]; }
                  if(st2==1){ succn12[0]=se2->val[1];
                              succn12[1]=se2->val[2]; } }
                uint32_t succx[3]={0,0,0}; int succx_hit[3]={0,0,0};
                if(s->copyctx&16){
                    key3=((uint64_t)s->cW<<32)|s->cNW;
                    key4=((uint64_t)s->cNW<<32)|s->cN;
                    key5=((uint64_t)s->cN<<32)|s->cNE;
                    se3=bm_smap_ent(s,3,key3,&sl3);
                    se4=bm_smap_ent(s,4,key4,&sl4);
                    se5=bm_smap_ent(s,5,key5,&sl5);
                    st3=bm_smap_hit(s,3,sl3,se3,key3);
                    st4=bm_smap_hit(s,4,sl4,se4,key4);
                    st5=bm_smap_hit(s,5,sl5,se5,key5);
                    succx_hit[0]=st3!=0;
                    succx_hit[1]=st4!=0;
                    succx_hit[2]=st5!=0;
                    succx[0]=st3==1?se3->val[0]:0xFFFFFFFFu;
                    succx[1]=st4==1?se4->val[0]:0xFFFFFFFFu;
                    succx[2]=st5==1?se5->val[0]:0xFFFFFFFFu;
                    spos[3]=st3==1?se3->pos:0xFFFFFFFFu;
                    spos[4]=st4==1?se4->pos:0xFFFFFFFFu;
                    spos[5]=st5==1?se5->pos:0xFFFFFFFFu; }
                uint32_t succslot47[4]={0xFFFFFFFFu,0xFFFFFFFFu,
                                        0xFFFFFFFFu,0xFFFFFFFFu};
                if((s->cfg10&32)&&st0==1)
                  for(int k=0;k<4;k++)
                      succslot47[k]=s->smapx[0][(size_t)sl0*4+k];
                uint32_t call_[25]={s->cW,s->matchpx,s->cN,succslot[0],
                    succslot[1],succslot[2],succslot[3],s->cNW,s->cNE,
                    s->succ[1],s->succ[2],succw1,
                    succw23[0],succw23[1],succn12[0],succn12[1],
                    s->cWW,s->cNN,succx[0],succx[1],succx[2],
                    succslot47[0],succslot47[1],succslot47[2],succslot47[3]};
                int slotok=!s->noslots;
                int chall[25]={x>0,s->match_len>0&&(long)i>=s->match_off,
                    y>0,s->succ_hit[0],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,x&&y,y>0,
                    s->succ_hit[1],s->succ_hit[2],
                    s->succ_hit[1]&&slotok,
                    s->succ_hit[1]&&slotok,s->succ_hit[1]&&slotok,
                    s->succ_hit[2]&&slotok,s->succ_hit[2]&&slotok,
                    x>1,y>1,succx_hit[0],succx_hit[1],succx_hit[2],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok};
                static const int ords[8][12]={
                    {0,1,2,3,4,5,6,7,8,9,10,11},
                    {0,2,3,4,5,6,1,7,8,9,10,11},
                    {0,3,4,5,6,2,1,7,8,9,10,11},
                    {1,0,2,3,4,5,6,7,8,9,10,11},
                    {0,2,7,8,3,4,5,6,1,9,10,11},
                    {0,2,3,4,5,6,1,8,7,9,10,11},
                    {0,2,3,4,5,6,1,8,10,11,7,9},
                    {0,2,8,3,4,5,6,1,7,10,11,9}};
                const int *ord0=ords[s->copyorder<8?s->copyorder:0];
                int ord[25]; int no=0;
                for(int k=0;k<12;k++){ ord[no++]=ord0[k];
                    if((s->copyctx&16)&&ord0[k]==1){
                        ord[no++]=18; ord[no++]=19; ord[no++]=20; } }
                if(s->copyx) for(int k=12;k<18;k++)ord[no++]=k;
                if(s->cfg10&32) for(int k=21;k<25;k++)ord[no++]=k;
                if(s->lite){ /* compact: W,match,N,succ0,NW,NE,
                                succW,succN (stage = position) */
                    int no2=0;
                    for(int k=0;k<no;k++){
                        int t=ord[k];
                        if(t<12) ord[no2++]=t; }
                    no=no2; }
                int ncand=no;
                uint32_t cands[25]; int chit[25];
                for(int k=0;k<ncand;k++){ cands[k]=call_[ord[k]];
                    chit[k]=chall[ord[k]]&&
                        (ord[k]>=8||(s->copymask&(1<<ord[k]))); }
                /* distinct candidates + vote freq, once per pixel */
                int triedmask=0, ndistinct=0;
                int dist_ci[25], dist_freq[25], ndist=0, nchit=0;
                for(int ci=0;ci<ncand;ci++) if(chit[ci]){
                    nchit++;
                    int f=-1;
                    for(int k=0;k<ndist;k++)
                        if(cands[dist_ci[k]]==cands[ci]){ f=k; break; }
                    if(f<0){ dist_ci[ndist]=ci; dist_freq[ndist++]=1; }
                    else dist_freq[f]++; }
                for(int di=0;di<ndist&&!done;di++){
                    int ci=dist_ci[di];
                    s->vote1=s->need_vote?dist_freq[di]-1:0;
                    s->nvotes=s->need_vote?
                        (nchit-1>7?7:nchit-1):0;
                    s->src_match=(s->match_len>0&&cands[ci]==s->matchpx);
                    s->src_succ=(s->succ_hit[0]&&cands[ci]==s->succ[0]);
                    if(s->copyctx){
                        s->cand_px=cands[ci];
                        s->cand_type=ord[ci]>=21?ord[ci]-9:ord[ci];
                        s->cand_triedmask=triedmask;
                        s->cand_distinct=ndistinct;
                        if(s->copyctx&1) s->cand_eqpat=
                            ((cands[ci]==s->cW)<<7)|
                            ((cands[ci]==s->cN)<<6)|
                            ((cands[ci]==s->cNW)<<5)|
                            ((cands[ci]==s->cNE)<<4)|
                            ((cands[ci]==s->cWW)<<3)|
                            ((cands[ci]==s->cNN)<<2)|
                            ((s->succ_hit[0]&&
                              cands[ci]==s->succ[0])<<1)|
                            (s->match_len>0&&cands[ci]==s->matchpx);
                        if(s->copyctx&2){
                            s->cand_distW_bk=bm_coldist_bk(cands[ci],s->cW);
                            s->cand_distN_bk=bm_coldist_bk(cands[ci],s->cN); }
                        if(s->copyctx&1) s->cand_runbk=
                            ord[ci]==0||ord[ci]==16?s->runbk:
                            ord[ci]==2?bm_runbk_of(y?x-ps:0):
                            ord[ci]==7?bm_runbk_of((x&&y)?
                                (x>ps?x-1-ps:(x-1)-ps_prev):0):
                            ord[ci]==8?bm_runbk_of(y?
                                (x+1<w?(x+1<=pe?x+1-ps:0):x-ps):0):
                            ord[ci]==17?s->vrunbk:0;
                        if(s->copyctx&2)
                            bm_col_lookup(s,cands[ci],(long)i,
                                          &s->cand_age_bk,
                                          &s->cand_freq_bk);
                        else { s->cand_age_bk=0; s->cand_freq_bk=0; }
                        if(s->extctx&4){ int t=ord[ci]; long age;
                          if(t==0)age=1; else if(t==1)age=s->match_off;
                          else if(t==2)age=w;
                          else if(t>=3&&t<=6)age=(long)i-spos[0];
                          else if(t==7)age=w+1; else if(t==8)age=w-1;
                          else if(t==9||t==11||t==12||t==13)
                              age=(long)i-spos[1];
                          else if(t==10||t==14||t==15)
                              age=(long)i-spos[2];
                          else if(t==16)age=2; else if(t==17)age=2L*w;
                          else if(t>=21)age=(long)i-spos[0];
                          else if(t>=18)age=(long)i-spos[t-15];
                          else age=1<<20;
                          if(age<0)age=1<<20;
                          s->cand_agebk2=bm_agebk2(age); }
                    }
                    triedmask|=1<<ord[ci]; ndistinct++;
                    int bit=s->enc?(cur==cands[ci]):0;
                    bm_bit(s,ci<12?ci:144+(ci-12),&bit);
                    if(bit){ done=1; cur=cands[ci];
                        hit_ci=ord[ci]>=21?ord[ci]-9:ord[ci]; }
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
                    int idbits=31-__builtin_clz((unsigned)s->mtfsz);
                    int cid[4];
                    cid[0]=s->match_len>0?bm_id_lookup(s,s->matchpx):-1;
                    cid[1]=s->succ_hit[0]?bm_id_lookup(s,s->succ[0]):-1;
                    cid[2]=y?bm_id_lookup_h(s,s->cN,hashN):-1;
                    cid[3]=x?bm_id_lookup_h(s,s->cW,hashW):-1;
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
                            if(bm_hashcache(s)&&!s->palvalid[id])
                                return 1;
                            cur=s->mtf[id]; }
                        done=1;
                    }
                    else { int pred_id=0;
                      if(s->palmode==5)
                        pred_id=cid[1]>=0?cid[1]:cid[2]>=0?cid[2]:
                                cid[3]>=0?cid[3]:0;
                      int codev=s->enc?(id^pred_id):0;
                      for(int bp=idbits-1;bp>=0;bp--){
                        int bb=s->enc?((codev>>bp)&1):0;
                        s->sc=bp; s->node=node;
                        { int pb[4],v1=0,nv=0;
                          for(int k=0;k<4;k++){
                              pb[k]=cid[k]>=0?
                                  (((cid[k]^pred_id)>>bp)&1):-1;
                              if(s->need_vote&&pb[k]>=0){
                                  nv++; v1+=pb[k]; } }
                          s->src_match=pb[0]; s->src_succ=pb[1];
                          s->src_wres=pb[2]; s->src_nres=pb[3];
                          s->vote1=v1; s->nvotes=nv; }
                        bm_bit(s,s->palmode?128+bp:27-bp,&bb);
                        if(!s->enc&&bb) codev|=1<<bp;
                        node=(node<<1)|bb; }
                      if(!s->enc) id=codev^pred_id; }
                    s->sc=0; s->node=1;
                    if(!s->enc){
                        if(id>=s->mtfn) return 1;
                        if(bm_hashcache(s)&&!s->palvalid[id])
                            return 1;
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
            const int16_t *Wv=x?&valcur[(x-1)*4]:zero_vals;
            const int16_t *Nv=y?&valprev[x*4]:zero_vals;
            const int16_t *NWv=(x&&y)?&valprev[(x-1)*4]:zero_vals;
            const int16_t *NEv=(y&&x+1<w)?&valprev[(x+1)*4]:Nv;
            const int16_t *WWv=x>1?&valcur[(x-2)*4]:Wv;
            const int16_t *NNv=y>1?&valprev2[x*4]:Nv;
            const int16_t *WWWv=x>2?&valcur[(x-3)*4]:WWv;
            const int16_t *NNNv=y>2?&valprev3[x*4]:NNv;
            int Mv[4]={0,0,0,0},Sv[4]={0,0,0,0};
            if(!done||s->baserule||s->predsel||s->olsx){
                bm_vals(s,s->matchpx,Mv);
                bm_vals(s,s->succ_hit[0]?s->succ[0]:s->cW,Sv); }
            int vals[4]; int prevres=0, prevchv=0, prevmedres=0;
            if(done||s->enc){ bm_vals(s,cur,vals);
                for(int c=0;c<4;c++) valcur[x*4+c]=(int16_t)vals[c]; }
            static const int chorder[4]={0,1,2,3};
            static const int chorder2[4]={1,2,0,3};
            const int *cho=(s->cfg10&128)?chorder2:chorder;
            if(done&&!s->predsel&&!s->olsx&&
               s->baserule!=1&&s->baserule!=2&&s->baserule!=3&&
               s->baserule!=4&&s->baserule!=7&&
               cur==s->cW&&cur==s->cN&&cur==s->cNW&&cur==s->cNE&&
               cur==s->cWW&&cur==s->cNN){
                /* taps/act/grad all zero: med=vals, grad729=0,
                   OLS weights unchanged; replicate bias/ema/
                   resrow and every s field the channel loop sets */
                for(int chi=0;chi<4;chi++){ int ch=cho[chi];
                    s->ch=ch;
                    s->wv=s->nv=s->nwv=s->nev=s->wwv=s->nnv=vals[ch];
                    s->wres=x?rcur[(x-1)*4+ch]:0;
                    s->nres=y?rprev[x*4+ch]:0;
                    s->nwres=(x&&y)?rprev[(x-1)*4+ch]:0;
                    s->neres=(y&&x+1<w)?rprev[(x+1)*4+ch]:s->nres;
                    s->fdres=(y&&x+2<w)?rprev[(x+2)*4+ch]:s->neres;
                    s->wwres=x>1?rcur[(x-2)*4+ch]:s->wres;
                    s->nnres=y>1?rprev2[x*4+ch]:s->nres;
                    s->med=vals[ch]; s->actclass=0; s->grad729=0;
                    int pred=vals[ch]+((s->cfg10&1)?
                        s->bias729[ch][0]:s->bias[ch][0]);
                    if(pred<s->plo_ch[ch])pred=s->plo_ch[ch];
                    if(pred>s->phi_ch[ch])pred=s->phi_ch[ch];
                    s->pred=pred; s->spreadbk=0;
                    s->prevres=prevres; s->prevchv=prevchv;
                    int vv=s->constch[ch]?s->constval[ch]:vals[ch];
                    if(s->constch[ch]) vals[ch]=s->constval[ch];
                    int err=vv-pred;
                    if(!s->constch[ch]){
                        int bsh=(s->cfg10&1)?8:s->biasfast?3:4;
                        int bcur=(s->cfg10&1)?s->bias729[ch][0]
                                             :s->bias[ch][0];
                        int ae=err>=0?err:-err;
                        int nb=bcur+((err>=0?1:-1)*
                            ((ae+(1<<(bsh-1)))>>bsh));
                        if(nb>64)nb=64; if(nb<-64)nb=-64;
                        if(s->cfg10&1) s->bias729[ch][0]=(int16_t)nb;
                        else s->bias[ch][0]=(int16_t)nb;
                        s->ema[ch]+=((ae<<4)-s->ema[ch])>>5; }
                    rcur[x*4+ch]=(int16_t)err;
                    if(mrcur) mrcur[x*4+ch]=0;
                    prevmedres=0;
                    prevres=err; prevchv=vv&255;
                }
            } else
            for(int chi=0;chi<4;chi++){ int ch=cho[chi];
                s->ch=ch;
                s->wv=Wv[ch]; s->nv=Nv[ch]; s->nwv=NWv[ch];
                s->nev=NEv[ch]; s->wwv=WWv[ch]; s->nnv=NNv[ch];
                s->wres=x?rcur[(x-1)*4+ch]:0;
                s->nres=y?rprev[x*4+ch]:0;
                s->nwres=(x&&y)?rprev[(x-1)*4+ch]:0;
                s->neres=(y&&x+1<w)?rprev[(x+1)*4+ch]:s->nres;
                    s->fdres=(y&&x+2<w)?rprev[(x+2)*4+ch]:s->neres;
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
                { int pm=(s->cfg11>>5)&7;
                  if(pm==1) med=(Wv[ch]+Nv[ch]+NWv[ch])/3;
                  else if(pm==2) med=(Wv[ch]+Nv[ch]+NEv[ch])/3;
                  else if(pm==3) med=(3*Wv[ch]+3*Nv[ch]-2*NWv[ch])>>2;
                  else if(pm==4){ int dd=Wv[ch]-Nv[ch]; if(dd<0)dd=-dd;
                      if(dd<=16) med=(Wv[ch]+Nv[ch])>>1; }
                  else if(pm==5) med=(2*Wv[ch]+Nv[ch])/3;
                  else if(pm==6) med=(Wv[ch]+2*Nv[ch])/3;
                  else if(pm==7) med=(Wv[ch]+Nv[ch]+NWv[ch]+NEv[ch])>>2; }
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
                int med0=med, synthcorr=0;
                if(s->cfg13&&x>=2&&y>=2&&x+1<w){
                    synthcorr=bm_synth_corr(s->cfg13,ch,
                        Wv[ch]-med0,Nv[ch]-med0,Wv[ch]-NWv[ch],
                        Nv[ch]-NWv[ch],NEv[ch]-Nv[ch],Wv[ch]-WWv[ch],
                        Nv[ch]-NNv[ch],prevmedres,
                        x?mrcur[(x-1)*4+ch]:0);
                    if(s->cfg13==1||s->cfg13==4||s->cfg13==6
                       ||s->cfg13==7){ med=med0+synthcorr; s->med=med; }
                }
                int taps[12]={Wv[ch]-med,Nv[ch]-med,NWv[ch]-med,
                             NEv[ch]-med,WWv[ch]-med,NNv[ch]-med,
                             0,0,0,0,0,0};
                if(s->olsx){
                    taps[6]=WWWv[ch]-med; taps[7]=NNNv[ch]-med;
                    taps[8]=prevres;
                    taps[9]=s->succ_hit[0]?Sv[ch]-med:0;
                    taps[10]=s->match_len>0?Mv[ch]-med:0;
                    taps[11]=s->wres; }
                int act=0;
                for(int k=0;k<6;k++) act+=taps[k]<0?-taps[k]:taps[k];
                s->actclass=act==0?0:act<=4?1:act<=16?2:act<=48?3:
                            act<=128?4:act<=320?5:act<=768?6:7;
                int predcand[7]={med,Wv[ch],Nv[ch],NWv[ch],NEv[ch],
                                 Sv[ch],Mv[ch]};
                int predavail[7]={1,x>0,y>0,x&&y,y>0,
                                  s->succ_hit[0],s->match_len>0};
                if(s->predsel){
                    int bk=0,be=1<<30;
                    for(int k=0;k<7;k++) if(predavail[k]){
                        int e=s->predema[ch][s->actclass][k];
                        if(e<be){ be=e; bk=k; } }
                    med=predcand[bk]; s->med=med;
                    taps[0]=Wv[ch]-med; taps[1]=Nv[ch]-med;
                    taps[2]=NWv[ch]-med; taps[3]=NEv[ch]-med;
                    taps[4]=WWv[ch]-med; taps[5]=NNv[ch]-med;
                    if(s->olsx){ taps[6]=WWWv[ch]-med;
                        taps[7]=NNNv[ch]-med;
                        taps[9]=s->succ_hit[0]?Sv[ch]-med:0;
                        taps[10]=s->match_len>0?Mv[ch]-med:0; } }
                int g1=bm_qgrad(Wv[ch]-NWv[ch]);
                int g2=bm_qgrad(Nv[ch]-NWv[ch]);
                int g3=bm_qgrad(NEv[ch]-Nv[ch]);
                if(!done||(s->cfg10&1)) s->grad729=(g1*9+g2)*9+g3;
                int bctx=((g1/3)*3+(g2/3))*3+(g3/3);
                int16_t *ow=s->olsw[ch][s->actclass];
                long acc=0;
                for(int k=0;k<(s->olsx?12:6);k++)
                    acc+=(long)ow[k]*taps[k];
                int pred=med+((s->cfg10&1)?s->bias729[ch][s->grad729]
                              :s->bias[ch][bctx])+(int)(acc>>((s->fc&2)?10:8));
                if(s->cfg13==2||s->cfg13==5) pred=med0+synthcorr;
                else if(s->cfg13==3) pred+=synthcorr;
                else if(s->cfg13==9) pred=(pred+med0+synthcorr)>>1;
                if(pred<s->plo_ch[ch])pred=s->plo_ch[ch];
                if(pred>s->phi_ch[ch])pred=s->phi_ch[ch];
                s->pred=pred;
                int spread=0;
                if(!done){ int mn=Wv[ch],mx=Wv[ch];
                  int all[6]={Wv[ch],Nv[ch],NWv[ch],NEv[ch],WWv[ch],NNv[ch]};
                  for(int k=1;k<6;k++){ if(all[k]<mn)mn=all[k];
                                        if(all[k]>mx)mx=all[k]; }
                  spread=mx-mn; }
                s->spreadbk=bm_magbk(spread);
                s->prevres=prevres; s->prevchv=prevchv;
                if(s->constch[ch]){ vals[ch]=s->constval[ch]; }
                else if(!done){
                    /* candidate residuals for source/vote models */
                    uint32_t indh=s->indres?
                        bm_hash32(s->hbase[0]^(uint32_t)(ch*2654435761u))
                                  &((1u<<18)-1):0;
                    int indr=s->indres?s->indres[indh]:0x7FFFFFFF;
                    int candres[8]={Mv[ch]-pred,Sv[ch]-pred,
                        Wv[ch]-pred,Nv[ch]-pred,NWv[ch]-pred,NEv[ch]-pred,
                        s->wres,s->cfg13==11?(med0+synthcorr-pred)
                            :(indr==0x7FFFFFFF?0:indr)};
                    int pre[8][3];
                    for(int k=0;k<7;k++){ int rc=candres[k];
                        int a=rc<0?-rc:rc; pre[k][0]=a;
                        pre[k][1]=a?31-__builtin_clz((unsigned)a):-1;
                        pre[k][2]=rc>0; }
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
                            bm_set_src_pre(s,sc,pre,7,candres[7],s->wres,s->nres);
                            int b=sbits[si];
                            bm_bit(s,48+ch*20+sc,&b);
                            if(sc>=11) node=(node<<1)|b;
                        }
                    } else {
                        int b=0; s->sc=0; s->node=1;
                        bm_set_src_pre(s,0,pre,7,candres[7],s->wres,s->nres);
                        bm_bit(s,48+ch*20,&b);
                        if(b){
                            int sign=0; s->sc=1;
                            bm_set_src_pre(s,1,pre,7,candres[7],s->wres,s->nres);
                            bm_bit(s,48+ch*20+1,&sign);
                            int e=0;
                            for(;;){ int bb=0; s->sc=2+e; s->node=1;
                                bm_set_src_pre(s,2+e,pre,7,candres[7],s->wres,s->nres);
                                bm_bit(s,48+ch*20+2+e,&bb);
                                if(!bb) break;
                                if(++e>8) return 1; }
                            int ares=1<<e,node=1;
                            for(int k=e-1;k>=0;k--){ int bb=0;
                                s->sc=19-k; s->node=node;
                                bm_set_src_pre(s,19-k,pre,7,candres[7],s->wres,s->nres);
                                bm_bit(s,48+ch*20+19-k,&bb);
                                if(bb) ares|=1<<k;
                                node=(node<<1)|bb; }
                            res=sign?ares:-ares;
                        }
                    }
                    vals[ch]=pred+res;
                    if(s->indres) s->indres[indh]=res;
                }
                if(!done||1){
                    /* OLS + bias + EMA update (both sides, always) */
                    int err=vals[ch]-pred;
                    if(!s->constch[ch]){
                        int ohalf=1<<(s->olsshift-1);
                        for(int k=0;k<(s->olsx?12:6);k++){
                            int pr=err*taps[k];
                            int apr=pr>=0?pr:-pr;
                            int dw=(apr+ohalf)>>s->olsshift;
                            if(pr<0)dw=-dw;
                            int nw=ow[k]+dw;
                            if(nw>512)nw=512; if(nw<-512)nw=-512;
                            ow[k]=(int16_t)nw; }
                        int bsh=(s->cfg10&1)?8:s->biasfast?3:4;
                        int bcur=(s->cfg10&1)?s->bias729[ch][s->grad729]
                                             :s->bias[ch][bctx];
                        int aerr=err>=0?err:-err;
                        int nb=bcur+((err>=0?1:-1)*
                            ((aerr+(1<<(bsh-1)))>>bsh));
                        if(nb>64)nb=64; if(nb<-64)nb=-64;
                        if(s->cfg10&1) s->bias729[ch][s->grad729]=(int16_t)nb;
                        else s->bias[ch][bctx]=(int16_t)nb;
                        int ae=err<0?-err:err;
                        s->ema[ch]+=((ae<<4)-s->ema[ch])>>5;
                    }
                    if(s->predsel) for(int k=0;k<7;k++)
                        if(predavail[k]){
                            int e=vals[ch]-predcand[k];
                            if(e<0)e=-e;
                            int *em=&s->predema[ch][s->actclass][k];
                            *em+=((e<<4)-*em)>>5; }
                    rcur[x*4+ch]=(int16_t)err;
                    if(mrcur) mrcur[x*4+ch]=(int16_t)(vals[ch]-med0);
                    prevmedres=vals[ch]-med0;
                    prevres=err; prevchv=vals[ch]&255;
                }
            }
            if(!done){ cur=bm_px_from_vals(s,vals);
                if(!s->enc){ int cv[4]; bm_vals(s,cur,cv);
                    for(int c=0;c<4;c++) valcur[x*4+c]=(int16_t)cv[c]; } }
            px[i]=cur;
            s->vrun8[x]=(y&&cur==s->cN)?
                (s->vrun8[x]<64?s->vrun8[x]+1:64):0;
            if(x&&cur==s->cW) run++; else run=0;
            s->prev2_hit=s->prev_hit;
            s->prev_hit=ispend?23:hit_ci>=0?hit_ci:done?22:21;
            if(s->copyctx&2) bm_col_update(s,cur,(long)i);
            s->hitrow_cur[x]=s->prev_hit;
            if(s->prev_hit>=21&&s->prev_hit!=23){
                s->lit_streak++; s->since_lit=0; }
            else { s->since_lit++; s->lit_streak=0; }
            prev_hash=bm_hash32(cur);
            if(s->mtfsz>0&&s->idcode){
                if(s->palmode==0&&done&&s->mtfn<s->mtfsz){
                    /* cur is a prior pixel value: already in
                       palette (every prior cur inserted while
                       not full), lookup would be a no-op */ }
                else if(bm_hashcache(s)){
                    int slot=(int)(prev_hash&
                                   (uint32_t)(s->mtfsz-1));
                    s->mtf[slot]=cur; s->palvalid[slot]=1; }
                else if(bm_ring(s)){
                    if(bm_id_lookup_h(s,cur,prev_hash)<0){
                        int slot;
                        if(s->mtfn<s->mtfsz) slot=s->mtfn++;
                        else { slot=s->ringptr;
                            s->ringptr=(s->ringptr+1)%s->mtfsz; }
                        s->mtf[slot]=cur;
                        bm_id_insert(s,cur,slot);
                        if(++s->ringn>200000){
                            memset(s->idmap_e,0,
                                   (size_t)s->idmapalloc*8);
                            for(int k=0;k<s->mtfn;k++)
                                bm_id_insert(s,s->mtf[k],k);
                            s->ringn=0; } } }
                else if(bm_id_lookup_h(s,cur,prev_hash)<0&&s->mtfn<s->mtfsz){
                    bm_id_insert(s,cur,s->mtfn);
                    s->mtf[s->mtfn++]=cur; }
                else if(s->palmode==7){
                    int pos=bm_id_lookup_h(s,cur,prev_hash);
                    if(pos>0){ uint32_t other=s->mtf[pos-1];
                        s->mtf[pos-1]=cur; s->mtf[pos]=other;
                        bm_id_insert(s,cur,pos-1);
                        bm_id_insert(s,other,pos); } }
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
            bm_smap_put_ent(s,0,se0,sl0,st0,key0,cur,(uint32_t)i);
            bm_smap_put_ent(s,1,se1,sl1,st1,s->cW,cur,(uint32_t)i);
            bm_smap_put_ent(s,2,se2,sl2,st2,s->cN,cur,(uint32_t)i);
            if(s->copyctx&16){
                if(se3){
                    bm_smap_put_ent(s,3,se3,sl3,st3,key3,cur,(uint32_t)i);
                    bm_smap_put_ent(s,4,se4,sl4,st4,key4,cur,(uint32_t)i);
                    bm_smap_put_ent(s,5,se5,sl5,st5,key5,cur,(uint32_t)i);
                } else {
                    bm_smap_put(s,3,((uint64_t)s->cW<<32)|s->cNW,cur,
                                (uint32_t)i);
                    bm_smap_put(s,4,((uint64_t)s->cNW<<32)|s->cN,cur,
                                (uint32_t)i);
                    bm_smap_put(s,5,((uint64_t)s->cN<<32)|s->cNE,cur,
                                (uint32_t)i); } }
        }
        { uint8_t *t=s->hitrow_prev; s->hitrow_prev=s->hitrow_cur;
          s->hitrow_cur=t; }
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
static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,
                         int cfg5,int cfg6,int cfg7,int cfg8,int cfg9,
                         int cfg10){
    s->cfg10=cfg10;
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
    s->copyctx=cfg8&31;
    s->copyorder=cfg8?(cfg8>>5)&7:cfg7?(cfg7>>5)&7:cfg5&7;
    s->possrc=(cfg5>>3)&1;
    s->predsel=cfg7&1;
    s->wshift-=((cfg7>>1)&3);
    s->rate-=((cfg7>>3)&3); if(s->rate<-1)s->rate=-1;
    s->extctx=cfg9; s->adaptprof=cfg9&3;
    { static const int apml[4]={1,2,3,4};
      static const int apmn[4]={1,2,6,10};
      s->apmrate=apml[(cfg9>>4)&3];
      s->apmrate2=apmn[(cfg9>>6)&3]; }
    s->transpose=(cfg5>>4)&1; s->noslots=(cfg5>>5)&1;
    s->idcode=(cfg5>>6)&1; s->copyx=(cfg5>>7)&1;
    s->iddelta=cfg6&1; s->actall=(cfg6>>1)&1;
    /* work-bitmix2 levers */
    s->palmode=(cfg6>>2)&7; s->olsx=(cfg6>>5)&1;
    s->mixx=(cfg6>>6)&1; s->rich=(cfg6>>7)&1;
    if(s->palmode==1||s->palmode==2)
        s->mtfsz=s->palmode==1?8192:16384;
    else if(s->palmode==3||s->palmode==4)
        s->mtfsz=s->palmode==3?8192:2048;
    else if(s->palmode==6){ s->mtfsz=8192; s->mtfn=s->mtfsz; }
    if(s->palmode>=1&&s->palmode<=6){
        s->mtfmaxpos=s->mtfsz-1; s->mtflimit=s->mtfsz-1; }
    s->idmapsz=(s->palmode==3||s->palmode==4)?262144:s->mtfsz*4;
    if(s->idmapsz<8192)s->idmapsz=8192;
    if(s->idmapsz>262144)s->idmapsz=262144;
    s->idmapmask=s->idmapsz-1;
    { static const int plo[4][4]={{0,-255,-255,0},
          {0,-255,-255,0},{0,0,0,0},{0,-255,-255,0}};
      for(int c=0;c<4;c++){ s->plo_ch[c]=plo[s->xf][c];
                            s->phi_ch[c]=255; } }
}
static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,int cfg8,int cfg9,int cfg10,
                                  int cfg11,int cfg12,unsigned mask,
                                  size_t limit,size_t*out_len,int lite,
                                  int cfg13,int cfg14){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,lite,cfg11,cfg12,cfg13,cfg14);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);
    s->mask=mask; if(!s->mask)s->mask=0xFFFFFFFFu;
    s->mask64=s->mask|(s->mixx?0xFF00000000ull:0)
             |(s->copyctx?0xFFFFFF0000000000ull:0);
    bm_tabs_init(s);
    size_t n=(size_t)w*h;
    int v0[4]; bm_vals(s,px[0],v0);
    for(int c=0;c<4;c++){ s->constch[c]=1; s->constval[c]=v0[c]; }
    for(size_t i=1;i<n;i++){ int v[4]; bm_vals(s,px[i],v);
        for(int c=0;c<4;c++) if(v[c]!=s->constval[c]) s->constch[c]=0; }
    Enc enc; memset(&enc,0,sizeof(enc));
    enc.range=0xFFFFFFFFu; enc.cache=0; enc.cache_len=1;
    s->enc=&enc; s->enc_limit=limit;
    uint32_t *copy=malloc(n*4); memcpy(copy,px,n*4);
    int rc=bm_walk(s,copy,w,h); free(copy);
    for(int i=0;i<5;i++) enc_shift(&enc);
    int nconst=0; for(int c=0;c<4;c++) nconst+=s->constch[c];
    if((cfg9||cfg10||cfg11||cfg12||cfg13||cfg14)&&!cfg8) cfg8=32;
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)
                  +((cfg9||cfg10||cfg11||cfg12||cfg13||cfg14)?1:0)
                  +((cfg10||cfg11||cfg12||cfg13||cfg14)?1:0)
                  +((cfg11||cfg12||cfg13||cfg14)?1:0)
                  +((cfg12||cfg13||cfg14)?1:0)
                  +((cfg13||cfg14)?1:0)+(cfg14?1:0)+(size_t)nconst*2;
    uint8_t *out=malloc(hdrlen+enc.out_len);
    out[0]=(uint8_t)cfg; out[1]=(uint8_t)cfg2;
    out[2]=(uint8_t)cfg3; out[3]=(uint8_t)cfg4;
    out[4]=(uint8_t)(cfg7?((cfg5&~7)|5):cfg5);
    out[5]=(uint8_t)cfg6;
    size_t mb=6;
    if(cfg7) out[mb++]=(uint8_t)(cfg8?((cfg7&31)|0xE0):cfg7);
    if(cfg8) out[mb++]=(uint8_t)cfg8;
    if(cfg9||cfg10||cfg11||cfg12||cfg13||cfg14) out[mb++]=(uint8_t)cfg9;
    if(cfg10||cfg11||cfg12||cfg13||cfg14) out[mb++]=(uint8_t)cfg10;
    if(cfg11||cfg12||cfg13||cfg14) out[mb++]=(uint8_t)cfg11;
    if(cfg12||cfg13||cfg14) out[mb++]=(uint8_t)cfg12;
    if(cfg13||cfg14) out[mb++]=(uint8_t)cfg13;
    if(cfg14) out[mb++]=(uint8_t)cfg14;
    memcpy(out+mb,&s->mask,4);
    int cm=0; for(int c=0;c<4;c++) if(s->constch[c]) cm|=1<<c;
    out[mb+4]=(uint8_t)cm;
    size_t o=mb+5;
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
static int bitmix_decode2(const uint8_t*data,size_t len,uint32_t*px,int w,int h,int ext){
    if(len<11) return 1;
    int cfg=data[0], cfg2=data[1], cfg3=data[2], cfg4=data[3],
        cfg5=data[4], cfg6=data[5];
    int cfg7=0, cfg8=0, cfg9=0, cfg10=0, cfg11=0, cfg12=0, cfg13=0, cfg14=0; size_t mb=6;
    if((cfg5&7)==5){ if(len<12) return 1; cfg7=data[6]; mb=7;
        if(((cfg7>>5)&7)==7){ if(len<13) return 1;
            cfg8=data[7]; mb=8;
            if(ext>=1){ if(len<14) return 1; cfg9=data[8]; mb=9; }
            if(ext==2||ext>=4){ if(len<15) return 1; cfg10=data[9]; mb=10; }
            if(ext>=4){ if(len<16) return 1; cfg11=data[10]; mb=11; }
            if(ext>=5){ if(len<17) return 1; cfg12=data[11]; mb=12; }
            if(ext>=7){ if(len<18) return 1; cfg13=data[12]; mb=13; }
            if(ext>=8){ if(len<19) return 1; cfg14=data[13]; mb=14; } }
        else if(ext) return 1; }
        else if(ext) return 1;
    if(ext==5&&(cfg12&0xF0)) return 1; /* flatclose bits need hdr36 */
    if(ext==6&&!(cfg12&0xF0)) return 1;
    if(ext==7&&!(cfg13>=1&&cfg13<=11)) return 1;
    if(ext==8&&(!(cfg14>=1&&cfg14<=3)||!(cfg13==0||(cfg13>=1&&cfg13<=11)))) return 1;
    if(ext>8) return 1;
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12,cfg13,cfg14);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);
    memcpy(&s->mask,data+mb,4);
    if(!s->mask){ bm_state_free(s); free(s); return 1; }
    s->mask64=s->mask|(s->mixx?0xFF00000000ull:0)
             |(s->copyctx?0xFFFFFF0000000000ull:0);
    bm_tabs_init(s);
    int cm=data[mb+4]&15;
    size_t o=mb+5;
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
static int bitmix_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    return bitmix_decode2(data,len,px,w,h,0); }
static uint8_t *bitmix_encode3(uint32_t*px,int w,int h,size_t*out_len,int*hdr3,size_t host_limit){
    if(hdr3)*hdr3=30;
    unsigned mask=getenv("HP_BITMIX_MASK")?
        (unsigned)strtoul(getenv("HP_BITMIX_MASK"),0,0):0xFFFFFFFFu;
    if(getenv("HP_BITMIX_CFG")){
        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0,cfg10=0,cfg11=0,cfg12=0,cfg13=0,cfg14=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10,&cfg11,&cfg12,&cfg13,&cfg14);
        int lite=getenv("HP_BITMIX_LITE")&&atoi(getenv("HP_BITMIX_LITE"));
        if(hdr3&&lite)*hdr3=33;
        else if(hdr3&&cfg14)*hdr3=38;
        else if(hdr3&&cfg13)*hdr3=37;
        else if(hdr3&&(cfg12&0xF0))*hdr3=36;
        else if(hdr3&&cfg12)*hdr3=35;
        else if(hdr3&&cfg11)*hdr3=34;
        else if(hdr3&&cfg10)*hdr3=32;
        else if(hdr3&&cfg9)*hdr3=31;
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,cfg9,lite?0:cfg10,
                                 lite?0:cfg11,lite?0:cfg12,mask,
                                 getenv("HP_BITMIX_LIMIT")?
                                   (size_t)atol(getenv("HP_BITMIX_LIMIT")):0,
                                 out_len,lite,lite?0:cfg13,lite?0:cfg14); }
    /* cfg: xf | mtf2<<2 | rate1<<4 | wshift1<<6 ; cfg2: ols1|act|copy */
    /* cfg,cfg2,cfg3,cfg4,cfg5,cfg6: idcode rate0 actall,
       idcode rate0, idcode rate1 actall, literal xf0 noslots,
       literal xf1 noslots, idcode xf1 rate0 actall */
    /* work-bitmix2 trial set (measured, sweep-trials1.log):
       lit mixx+wsh1 / lit olsx+mixx+wsh1+tab1 / idcode
       mixx+wsh1+tab1 / idcode copyx / lit xf0 mixx+wsh1 /
       old lit / old idcode / lit olsx+wsh1 */
    static const int trials[][10]={
        {1,15,255,32,9,64,34,0,0,0},
        {1,15,255,32,9,96,42,0,0,0},
        {13,15,255,32,73,66,42,0,0,0},
        {13,15,255,32,201,66,42,0,0,0},
        {0,15,255,32,9,64,34,0,0,0},
        {81,13,255,0,41,0,0,0,0,0},
        {76,13,255,0,73,0,0,0,0,0},
        {1,15,255,32,9,32,34,0,0,0},
        {1,15,255,32,9,64,34,255,0,0},
        {1,15,255,32,9,96,42,239,0,0},
        {13,15,255,32,73,66,42,255,0,0},
        {13,15,255,32,201,66,42,239,0,0},
    };
    /* work-bitmix3 set (HP_BITMIX3=1): 4 retuned trials + flathost
       cfg10=255 trial (hdr32), exact abort; legacy trials pruned
       corpus-exact (never won 32), risk in RESULTS */
    static const int trials3[][10]={
        {1,15,255,0,9,64,36,255,104,0},
        {1,15,255,0,9,224,42,239,40,0},
        {13,15,255,64,73,194,42,255,241,0},
        {13,15,255,0,201,66,42,239,241,0},
        {1,11,253,0,9,64,36,255,104,255},
        /* merge12 added trials (HP_MERGE12=1 only; deduped
           holes2 level2 + flatart2 fh-xf2 last, see
           patch_merge12.py): screenshot/helix/flat13/mirror-ui
           cfg10 stacks, then fh-xf2 raw-transform flat trial */
        {1,15,255,0,9,224,42,239,40,18},
        {13,15,255,64,73,194,42,255,241,27},
        {1,15,255,0,9,224,42,239,40,19},
        {13,15,255,0,201,66,42,239,241,27},
        {2,11,253,0,9,64,36,255,104,255},
    };
    int use3=getenv("HP_BITMIX3")&&atoi(getenv("HP_BITMIX3"));
    const int (*tr)[10]=use3?trials3:trials;
    int merge12=getenv("HP_MERGE12")&&atoi(getenv("HP_MERGE12"));
    int ntr=use3?(merge12?(int)(sizeof(trials3)/sizeof(trials3[0])):5)
                :(int)(sizeof(trials)/sizeof(trials[0]));
    int nt=hp_env_int("HP_BITMIX_TRIALS",ntr);
    if(nt>ntr)nt=ntr; if(nt<1)nt=1;
    uint8_t *best=NULL; size_t best_len=0; int best_hdr=30;
    for(int t=0;t<nt;t++){
        /* merge12 CPU gate (holes2): added trials only refine a
           competitive bitmix host -- if trials 0-4 all exact-
           aborted vs the host limit, skip 5+ (photo/alpha/
           footage classes; every measured added-trial win had
           a completed trial 0-4). Never-worse unaffected. */
        if(t==5&&use3&&merge12&&!best) break;
        size_t len=0;
        uint8_t *p=bitmix_encode_cfg(px,w,h,tr[t][0],tr[t][1],
                                     tr[t][2],tr[t][3],
                                     tr[t][4],tr[t][5],
                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],0,0,mask,
                                     use3?(best&&(!host_limit||
                                           best_len<host_limit)?best_len
                                           :host_limit):0,&len,0,0,0);
        fprintf(stderr,"cand bitmix trial%d cfg%d,%d,%d,%d,%d,%d,%d,%d,%d,%d "
                "size=%zu\n",t,tr[t][0],tr[t][1],
                tr[t][2],tr[t][3],tr[t][4],tr[t][5],
                tr[t][6],tr[t][7],tr[t][8],tr[t][9],p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            best_hdr=tr[t][9]?32:tr[t][8]?31:30; }
        else free(p);
    }
    /* holes3 added trials (HP_HOLES3=1 only; merge12 trials
       unchanged, exact abort vs incumbent/host limit, min-
       selection never-worse; gate: only refine a completed
       merge12 best). cfg = cfg..cfg10,cfg11,cfg12 (hdr35):
       screenshot pred3/ord4/mixxoff/hash-x4/apm2-off/clamp-x2,
       helix copyord4/ctx27/predmode1/ext28/apm-both-off/clamp,
       flat xf2/actsplit/ord4/napm10/ext28/apm-both-off/
       hash-rate-1 last (catastrophic on gray/photo classes). */
    if(use3&&merge12&&best&&getenv("HP_HOLES3")
       &&atoi(getenv("HP_HOLES3"))){
        static const int trials_h3[][12]={
            {0,207,255,0,9,160,42,143,40,18,1,10},
            {13,15,191,64,73,226,42,155,241,31,61,11},
            {2,15,253,0,9,64,36,159,248,191,29,7},
        };
        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_h3[t][0],trials_h3[t][1],trials_h3[t][2],
                trials_h3[t][3],trials_h3[t][4],trials_h3[t][5],
                trials_h3[t][6],trials_h3[t][7],trials_h3[t][8],
                trials_h3[t][9],trials_h3[t][10],trials_h3[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,0,0);
            fprintf(stderr,"cand bitmix holes3 trial%d size=%zu\n",
                    t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=35; }
            else free(p);
        }
    }
    /* flatclose added trials (HP_FLATCLOSE=1 only; hdr36 cfg12
       bits4-7, exact abort, min-selection never-worse; gate:
       only refine a completed merge12/holes3 best). Screenshot
       + helix cfg with temperature bit, then flat cfg with all
       bits last (catastrophic off-class, abort-bounded). */
    if(use3&&merge12&&best&&getenv("HP_FLATCLOSE")
       &&atoi(getenv("HP_FLATCLOSE"))){
        static const int trials_fc[][12]={
            {0,207,255,0,9,160,42,143,40,18,1,26},
            {13,15,191,64,73,226,42,155,241,31,61,27},
            {2,15,253,0,9,64,36,159,248,191,29,255},
        };
        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_fc[t][0],trials_fc[t][1],trials_fc[t][2],
                trials_fc[t][3],trials_fc[t][4],trials_fc[t][5],
                trials_fc[t][6],trials_fc[t][7],trials_fc[t][8],
                trials_fc[t][9],trials_fc[t][10],trials_fc[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,0,0);
            fprintf(stderr,"cand bitmix flatclose trial%d size=%zu\n",
                    t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=36; }
            else free(p);
        }
    }
    /* tempgen added trials (HP_TEMPGEN=1 only; hdr36 cfg12=27
       = temperature + APM-both-off + clamp x2 (+OLS bit on
       T8) on T8/T7/T6 winner cfgs, exact abort, min-selection
       never-worse; gate: completed best not already hdr36).
       Temperature alone (cfg12=16) lost on every screened
       class; the combo wins cathedral deco/coffer/crypt/
       mirror, flat-ui-12, flat-art-13, flat-logo-11
       (work-tempgen screen-*.jsonl). Merge15 wires these
       trials onto the merge14 engine unchanged. */
    if(use3&&merge12&&best&&best_hdr!=36
       &&getenv("HP_TEMPGEN")&&atoi(getenv("HP_TEMPGEN"))){
        static const int trials_tg[][12]={
            {13,15,255,0,201,66,42,239,241,27,0,59},
            {1,15,255,0,9,224,42,239,40,19,0,27},
            {13,15,255,64,73,194,42,255,241,27,0,59},
        };
        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_tg[t][0],trials_tg[t][1],trials_tg[t][2],
                trials_tg[t][3],trials_tg[t][4],trials_tg[t][5],
                trials_tg[t][6],trials_tg[t][7],trials_tg[t][8],
                trials_tg[t][9],trials_tg[t][10],trials_tg[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,0,0);
            fprintf(stderr,"cand bitmix tempgen trial%d size=%zu\n",
                    t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=36; }
            else free(p);
        }
    }
    /* synthfeat added trials (HP_SYNTHFEAT=1 only; hdr37 cfg13,
       cathedral med3+prevres feature, exact abort, min-selection
       never-worse; gate: completed best hdr>=35 and
       0.30<=best_len/n<=0.60 B/px shader band). */
    if(use3&&merge12&&best&&best_hdr>=35
       &&best_len*100>=(size_t)w*h*30&&best_len*100<=(size_t)w*h*60
       &&((getenv("HP_SYNTHFEAT")&&atoi(getenv("HP_SYNTHFEAT")))
          ||(getenv("HP_MERGE16SN")&&atoi(getenv("HP_MERGE16SN"))))){
        static const int trials_sf[][13]={
            {13,15,255,0,201,66,42,239,241,27,0,59,9},
            {13,15,191,64,73,226,42,155,241,31,61,27,9},
            {13,15,255,0,201,66,42,239,241,27,0,59,7},
        };
        for(int t=0;t<(int)(sizeof(trials_sf)/sizeof(trials_sf[0]));t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_sf[t][0],trials_sf[t][1],trials_sf[t][2],
                trials_sf[t][3],trials_sf[t][4],trials_sf[t][5],
                trials_sf[t][6],trials_sf[t][7],trials_sf[t][8],
                trials_sf[t][9],trials_sf[t][10],trials_sf[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,trials_sf[t][12],0);
            fprintf(stderr,"cand bitmix synthfeat trial%d size=%zu\n",
                    t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=37; }
            else free(p);
        }
    }
    /* merge16sn N4/N10 trials (HP_N4N10=1|2|3 or HP_MERGE16SN=1
       => bits3; hdr38 cfg14 renumbered from lane hdr37/cfg13;
       exact abort, min-selection; gate: completed best). */
    { int n4n10=getenv("HP_N4N10")?atoi(getenv("HP_N4N10")):0;
      if(getenv("HP_MERGE16SN")&&atoi(getenv("HP_MERGE16SN")))
          n4n10=3;
      if(use3&&merge12&&best&&n4n10>=1&&n4n10<=3){
        static const int trials_nn[][12]={
            {13,15,255,0,201,66,42,239,241,27,0,59},
            {0,207,255,0,9,160,42,143,40,18,1,26},
            {13,15,191,64,73,226,42,155,241,31,61,27},
            {2,15,253,0,9,64,36,159,248,191,29,255},
        };
        for(int t=0;t<4;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_nn[t][0],trials_nn[t][1],trials_nn[t][2],
                trials_nn[t][3],trials_nn[t][4],trials_nn[t][5],
                trials_nn[t][6],trials_nn[t][7],trials_nn[t][8],
                trials_nn[t][9],trials_nn[t][10],trials_nn[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,0,n4n10);
            fprintf(stderr,"cand bitmix n4n10-%d trial%d size=%zu\n",
                    n4n10,t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=38; }
            else free(p);
        }
      } }
    /* merge16sn combined synth+N4N10 trials (HP_MERGE16SN=1;
       hdr38 cfg13=synth mode + cfg14=3; synth gate band). */
    if(use3&&merge12&&best&&best_hdr>=35
       &&best_len*100>=(size_t)w*h*30&&best_len*100<=(size_t)w*h*60
       &&getenv("HP_MERGE16SN")&&atoi(getenv("HP_MERGE16SN"))){
        static const int trials_sn[][13]={
            {13,15,255,0,201,66,42,239,241,27,0,59,9},
            {13,15,191,64,73,226,42,155,241,31,61,27,9},
            {13,15,255,0,201,66,42,239,241,27,0,59,7},
        };
        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_sn[t][0],trials_sn[t][1],trials_sn[t][2],
                trials_sn[t][3],trials_sn[t][4],trials_sn[t][5],
                trials_sn[t][6],trials_sn[t][7],trials_sn[t][8],
                trials_sn[t][9],trials_sn[t][10],trials_sn[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,trials_sn[t][12],3);
            fprintf(stderr,"cand bitmix synthn4 trial%d size=%zu\n",
                    t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=38; }
            else free(p);
        }
    }
    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}
/* work-bitmixlite trials (hdr33): id + lit, mask15, copyctx9.
   mode 0 = id only; mode 2 = id, then lit exact-abort vs
   min(limit,id_len) only when id result is 0.03..0.30 B/px
   (lit wins screenshot/flat-art class, loses logos/cathedral
   where id is already tiny or dominant). Returns payload or
   NULL when aborted/losing; *out_len set on success. */
static uint8_t *bitmix_encode_lite(uint32_t*px,int w,int h,
                                   size_t limit,size_t*out_len,
                                   int mode){
    static const int tr_id[10]={13,15,255,64,73,66,42,233,241,0};
    static const int tr_lit[10]={1,15,255,0,9,0,36,233,96,0};
    const unsigned mask=0x800f70fdu;
    size_t len=0;
    uint8_t *best=bitmix_encode_cfg(px,w,h,tr_id[0],tr_id[1],
        tr_id[2],tr_id[3],tr_id[4],tr_id[5],tr_id[6],tr_id[7],
        tr_id[8],0,0,0,mask,limit,&len,1,0,0);
    size_t best_len=best?len:0;
    fprintf(stderr,"cand bitmixlite id size=%zu\n",best?len+9:0);
    size_t n=(size_t)w*h;
    if(mode==2&&(!best||(best_len*100>=n*3&&best_len*10<=n*3))){
        size_t lim=best?(limit&&limit<best_len?limit:best_len):limit;
        size_t len2=0;
        uint8_t *p=bitmix_encode_cfg(px,w,h,tr_lit[0],tr_lit[1],
            tr_lit[2],tr_lit[3],tr_lit[4],tr_lit[5],tr_lit[6],
            tr_lit[7],tr_lit[8],0,0,0,mask,lim,&len2,1,0,0);
        fprintf(stderr,"cand bitmixlite lit size=%zu\n",p?len2+9:0);
        if(p&&(!best||len2<best_len)){ free(best); best=p; best_len=len2; }
        else free(p);
    }
    if(!best) return NULL;
    *out_len=best_len;
    return best;
}
static uint8_t *bitmix_encode2(uint32_t*px,int w,int h,size_t*out_len,int*hdr3){
    return bitmix_encode3(px,w,h,out_len,hdr3,0); }
static uint8_t *bitmix_encode(uint32_t*px,int w,int h,size_t*out_len){
    return bitmix_encode2(px,w,h,out_len,NULL); }
