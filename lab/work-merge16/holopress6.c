/* HoloPress v5 — v4 modes + rANS entropy coding with symbol clustering (Modes E/F).
   Single raster pass, per-position token choice:
     MATCH  : back-reference to earlier exact RGBA pixel sequence
     CACHE  : pixel found in hash color cache (WebP-style)
     LITERAL: v2 per-channel YCoCg-R+A MED residuals, gradient contexts
   Stored fallback so noise never expands. Alpha exact; --visual zeroes
   RGB under alpha=0 (labeled, FAILs exact hash by design).
   Mode D+ (merged 2026-12-30 from work-cjxl): subtract-green tile-
   predictor arithmetic coding with alpha/N-err/mode/cross-err contexts
   and a fine gradient quantizer; two built-in configs (alpha, footage)
   are trial-encoded alongside original Mode D and every other mode,
   smallest wins (hdr[3]=1 + 16-byte cfg in payload when D+ wins;
   original D payloads stay byte-identical, hdr[3]=0). HP_DPLUS=0
   disables the D+ trials; HP_DXF/HP_DADAPT/HP_DCTX/HP_DSCORE/
   HP_DBONUS2/HP_DQ/HP_DCTX2 trial one extra env config.
   Usage: holopress6 e W H [--tier=archive|fast|edit] < raw.rgba > out.hp
          holopress6 d < in.hp > raw.rgba
   Merged candidate (work-merge2-img, 2026-12-30): work-speed exact
   opts + tiers, work-img3 value sets (hdr[3]=9 mask1) + delta/large
   palette (hdr[3]=9 mask8, uniq<=16384), work-flat flat/logo mode
   (hdr[3]=3). Candidates tournament against all mainline modes;
   archive tier is never-worse vs mainline by construction. Old
   HP6 files (hdr[3]=0/1) decode unchanged. See RESULTS.md there.
   cjxl-borrows round (work-cjxl2): Mode J hdr[3]=10 (weighted self-
   correcting predictor, max_error + previous-channel MA properties,
   per-group scout-scored RCT subset, leaf offset/multiplier, histogram
   clustering; ideas only, clean-room integer, no libjxl code) and
   delta/>256 palette with local re-compaction (hdr[3]=9 data[1]=1).
   Both tournament candidates (HP_CAND=cjxl,recomp), env-gated
   HP_CJXL mask / HP_CJPAL mask, never-worse by mode selection.
   Scout-gated search: fast tier estimates Mode J from a sample and
   only trial-encodes it when the estimate can win.
   gctx round (work-gctx): max_error + previous-channel residual/value
   properties integrated into Mode G literal residual contexts (product
   contexts + MA-tree props 8/9/10), env HP_GCTX=0..7 enum, optional
   HP_GCTX_FOLD (drop legacy err bucket), HP_GCTX_K cluster K. Factored
   contexts: assign stays base-size, prop combo selects sub-histogram
   within the cluster family (Kc_total=K_base*P). Header carries enum+fold.
   Tournament candidate HP_CAND=gctx (default archive/fast, gated on G
   competitiveness), never-worse vs base tiers by mode selection.
   merge3 round (work-merge3): combine + exact-G cascade in D+/J host
   (work-cascade, hdr[3]=12) + flat2 eq6 palette tokens (work-flat2,
   hdr[3]=13; both branches used 12, flat2 renumbered) in ONE
   tournament. HP_MERGE3=1 enables every candidate (gctx+VS2 fused+
   cascade+flat2+base set); individual env gates unchanged otherwise.
   Scout gates: fused VS2 trials run only when plain VS2 is within
   HP_VS2_FUSED_GATE% of tournament best; cascade gate
   HP_CASC_GATE% on vs/VS2 size vs best; flat2 var44 (pal16384)
   skipped when uniq<=4096. cand_hdr8 reset on every candidate win.
   cascgctx round (work-cascgctx, hdr[3]=15): gctx max_error /
   prev-residual contexts in cascade D host (see cascade.inc.c);
   HP_CASCGCTX=1 adds D-host trials after cascade, scout-gated
   (D host hint only; J-winning items measured losing), never-worse.
   Ideas only, clean-room integer; no libjxl/fm4/AGPL/GPL code.
   Value-sets-deeper round (work-vs2): Mode VS2 hdr[3]=11, membership/
   escape value sets hosted in Mode G literal path (DP parse + rANS,
   binary membership stream, channel-order/key variants, neighbor set,
   per-tile trial bitmap >=0.5% saving). Env-gated candidate
   (HP_VS2=1 or HP_CAND=vs2; HP_VS2_CFG list; scout gate G within 10% of best + fast-tier <=1MP, HP_VS2_NOGATE overrides), tournament never-worse,
   integer decode, header params in payload. --only-vs2 isolation.
   jcasc round (work-jcasc): exact-G cascade (work-cascade core)
   hosted inside FULL Mode J -- tile/weighted predictors, grad729 x
   max_error x prev-channel contexts, per-group RCT, leaf
   offset/multiplier, histogram-cluster prob-init -- as hdr[3]=14
   (8B cascade cfg prefix + Mode J payload). Tournament candidate
   HP_JCASC=1 after cascade, gated, never-worse vs merge3 by
   construction. --only-jcasc isolation, HP_JCASC=key,setmax,
   casc_adapt,asplit,warm,xfsplit.
   photopred round (work-photopred): Mode P hdr[3]=17 in merge4,
   per-channel x activity-regime fitted predictor (MED + LS
   correction, neighbor-residual + previous-channel cross
   features, RCT variants scouted), clustered-rANS residuals.
   Tournament candidate HP_MERGE4/HP_PHOTO/HP_CAND=photo
   (archive/fast, edit excluded), --only-photo isolation,
   HP_PHOTO_CFG forces one config. Ideas only, clean-room
   integer; no AGPL/GPL/libjxl code.
   merge4 round (work-merge4): five 2026-12-30g lanes in ONE
   tournament on merge3. hdr[3]: 12 cascade (8B cfg), 13 flat2
   (flatdp DP tokens format-free, same hdr13 stream), 14 jcasc
   (8B cfg + Mode J), 15 cascgctx (9B cfg, byte8=gctx enum,
   D host only), 16 tilegate (12B cfg, hdr[8]=32), 17 photo
   Mode P. HP_MERGE4=1 + HP_TIER enables merge3 candidates +
   all five lanes; HP_MERGE3=1 plus a lane gate
   (HP_JCASC/HP_CASCGCTX/HP_TILEGATE/HP_PHOTO/HP_FLATDP=1)
   enables that lane alone. Tournament order: merge3 order
   through cascade, tilegate inside the cascade gate,
   cascgctx after it, then jcasc, then photo; min wins,
   never-worse vs merge3 by construction. Plain and
   HP_MERGE3-only encode byte-identical to merge3.
   search round (work-search): weighted predictor inside Mode G
   as pred 18/19 (own clean-room integer design: sub-predictor
   blend, weights from neighbor sub-predictor errors, decoder-
   reproducible, no transmitted params) + scout-scored trial
   ordering / archive deep search (HP_SEARCH=1, extra G trials
   after the merge5 tournament, gap-gated, min wins so never-
   worse vs merge5 by construction; HP_SEARCH_PRUNE=1 scout-
   prunes the archive G sweep rank phase, measured separately).
   Default off = merge5 byte-identical. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <time.h>
#include <pthread.h>
static int hp_speed(void){ static int v=-1; if(v<0)v=getenv("HP_SPEED")?1:0; return v; }
static int hp_mode(char c){ const char*e=getenv("HP_MODES");
    return !e||strchr(e,c)!=NULL; }
static int hp_env_int(const char*n,int dflt){ const char*e=getenv(n); return e?atoi(e):dflt; }
static double now_s(void){ struct timespec ts; clock_gettime(CLOCK_MONOTONIC,&ts); return ts.tv_sec+ts.tv_nsec*1e-9; }
/* scout2 profile: process CPU checkpoints, HP_PROFILE=1 only */
static double hp_prof_last=-1;
static void hp_prof(const char*label){
    if(!getenv("HP_PROFILE")) return;
    struct timespec ts; clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&ts);
    double now=ts.tv_sec+ts.tv_nsec*1e-9;
    if(hp_prof_last>=0)
        fprintf(stderr,"prof %s %.3f\n",label,now-hp_prof_last);
    hp_prof_last=now;
}
/* ---- scout2 gates (work-scout2) ---- */
static int hp_scout2(void){ const char*e=getenv("HP_SCOUT2");
    if(e) return atoi(e);
    /* merge5: HP_MERGE5=1 enables scout level 2 (fast gates +
       archive gates); HP_SCOUT2=0/1/3 overrides (3=turbo, measured
       size tradeoff, never default). Plain/HP_MERGE4: scout off. */
    return (getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5")))?2:0; }
static int hp_tier_env(void){ const char*t=getenv("HP_TIER");
    return (t&&!strcmp(t,"fast"))?1:(t&&!strcmp(t,"edit"))?2:0; }
static int hp_search(void){ const char*e=getenv("HP_SEARCH");
    if(e) return atoi(e)!=0;
    e=getenv("HP_MERGE6"); return e&&atoi(e)!=0; }
static int hp_search_prune(void){ const char*e=getenv("HP_SEARCH_PRUNE");
    return e&&atoi(e)!=0; }
static _Thread_local int g_wp_tile=0;
/* ---- long-match lane (work-longmatch, hdr23 in merge7;
   lane hdr22 collided with escmix hdr22) ----
   g_lm: encoder candidate generation + DP offers upgraded.
   g_lm_dict: frequent far distances coded by index (mixg-lm).
   g_lm_mtfpx: flat2-lm decoder MTF updates every covered pixel. */
static _Thread_local int g_lm=0;
static _Thread_local int g_lm_mtfpx=0;
static _Thread_local int g_lm_dict[16];
static _Thread_local int g_lm_ndict=0;
static _Thread_local float g_lm_match_pen=0;
static _Thread_local float g_lm_dpen=0;
typedef struct { int i,rw,hh,dist; uint8_t delta[4];
                 int8_t shear; uint8_t mirror; } LmPatch;
static _Thread_local LmPatch *g_lm_patches=NULL;
static _Thread_local int g_lm_npatches=0;
static _Thread_local uint8_t *g_lm_patch_blob=NULL;
static _Thread_local size_t g_lm_patch_blob_len=0;
static _Thread_local int g_lm_patch_on=0;
static _Thread_local int g_holes_patch=0;
static _Thread_local uint8_t *g_patch_covered=NULL;
static uint8_t *holes_extract_patches(uint32_t*px,uint16_t*idx,int w,int h);
static int holes_enabled(void);
static uint8_t *holes_wrap_flat2(uint8_t*p,size_t len,const uint8_t*blob,size_t blob_len,size_t*out_len);
static int holes_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h);
static _Thread_local int g_mix_best_xf=-1;
static _Thread_local size_t g_mix_len=0;
/* kodak4: per-trial mixg record (xf/flags/payload len) for the
   archive extra-xf scout gate; written by mix_encode, read only
   by the HP_KODAK4 path, size-neutral otherwise. */
static _Thread_local int g_mix_best_flags=96;
static _Thread_local int g_mix_ntrial=0;
static _Thread_local int g_mix_trial_xf[4]={0,0,0,0};
static _Thread_local int g_mix_trial_flags[4]={0,0,0,0};
static _Thread_local size_t g_mix_trial_len[4]={0,0,0,0};
/* merge9: hdr of winning k3 trial (27 kodak3/kodak4, 28 pattern-ctx),
   ext of winning mix_encode trial (only-mixg hdr), decode hdr for
   ext256 reconstruction (hdr29 pattern-basis). */
static _Thread_local int g_k3_hdr3=27;
static _Thread_local int g_mix_last_ext=0;
static _Thread_local int g_mix_hdr3=0;
static uint8_t *k3_encode(uint32_t*px,int w,int h,size_t*out_len);
static uint8_t *pb_encode(uint32_t*px,int w,int h,size_t*out_len);
static uint8_t *lm_wrap_flat2(uint8_t*p,size_t len,size_t*out_len);
static int lm_enabled(void){
    const char*e=getenv("HP_LONGMATCH");
    if(e) return atoi(e)!=0;
    const char*c=getenv("HP_CAND");
    return c&&strstr(c,"longmatch")!=NULL; }
static int lm_dict_idx(int dist){
    for(int i=0;i<g_lm_ndict;i++) if(g_lm_dict[i]==dist) return i;
    return -1; }
/* ---- work-jlm: long-match inside Mode J (hdr24, HP_JLM=1) ----
   Copy tokens interleaved in Mode J's pixel-major arith stream:
   per uncovered pixel a copy-flag bit (context from decoded
   neighbors / prev-covered / suffix-seen), then length (adaptive
   exp) + distance (repeat-last / dictionary index / vertical /
   general 2D dy,dx adaptive exp). Covered pixels skip residual
   coding but still update predictor error state exactly as
   literals, so contexts/probs evolve identically enc/dec.
   Plan: DP over literal-cost proxy vs token cost, hash-chain
   exact RGBA matches. Tournament candidate only, never-worse. */
static int g_jlm_trial=0;          /* encode: plan active */
static int g_jlm_decode=0;         /* decode: hdr24 payload */
static int g_jlm_fctx=1;           /* flag ctx mode (in J hdr) */
static int g_jlm_elide=0;          /* jlm2 fctx7: elide depth 2/3 */
static int32_t *g_jlm_cover=NULL;  /* plan: source idx or -1 */
static int32_t *g_jlm_tokdist=NULL,*g_jlm_toklen=NULL;
static int32_t *g_jlm_tokdelta=NULL; /* packed int8 dr,dg,db,da */
static int32_t *g_jlm_coverdelta=NULL;
static int g_jlm_dict[16]; static int g_jlm_ndict=0;
static double *g_jlm_meter=NULL;
/* work-hostcost: slow-adapt trials in cluster-init Mode J host */
static int g_hc_adapt_ovr=-1, g_hc_k_ovr=-1;
static int hostcost_enabled(void){
    const char*e=getenv("HP_HOSTCOST");
    if(e) return atoi(e)!=0;
    const char*c=getenv("HP_CAND");
    return c&&strstr(c,"hostcost")!=NULL; }
static int hostcost_trials(int ad[4],int kk[4]){
    const char*e=getenv("HP_HOSTCOST_CFG");
    if(!e||!*e) e="6:16,5:16,6:32";
    int k=0; const char*p=e;
    while(k<4&&*p){ int a=(int)strtol(p,(char**)&p,10);
        int K=64; if(*p==':'){ p++; K=(int)strtol(p,(char**)&p,10); }
        if(a>=1&&a<=8&&K>=2&&K<=128){ ad[k]=a; kk[k]=K; k++; }
        if(*p==',') p++; }
    if(!k){ ad[0]=6; kk[0]=16; k=1; }
    return k; }
static double g_jlm_m_flag,g_jlm_m_tok,g_jlm_m_lit,g_jlm_m_covlit,
              g_jlm_m_tile;
static double g_jlm_m_flag0,g_jlm_m_flag1,g_jlm_m_toklen,
              g_jlm_m_tokdist;
static long g_jlm_n_flag0,g_jlm_n_flag1,g_jlm_n_elide,
            g_jlm_n_seen2,g_jlm_n_seen3,g_jlm_n_feats;
static int g_jlm_meter_class=0;
static int g_jlm_meter_on=0;
static double *g_jlm_litbits=NULL; /* true per-pixel lit bits */
static int jlm_enabled(void){
    const char*e=getenv("HP_JLM");
    if(e) return atoi(e)!=0;
    const char*c=getenv("HP_CAND");
    return c&&strstr(c,"jlm")!=NULL; }
static float lm_dist_cost_est(int dist,int w){
    if(lm_dict_idx(dist)>=0) return 6.0f;
    int dy=dist/w, dx=dist%w; if(dx>w/2){dx-=w;dy+=1;}
    float c=8.0f;
    if(dy) c+=2.0f*(31-__builtin_clz((unsigned)dy));
    if(dx) c+=2.0f*(31-__builtin_clz((unsigned)(dx<0?-2*dx-1:2*dx)));
    return c; }
/* gate on if scout level >= level for this tier: fast needs >=1,
   archive >=2, turbo-only gates pass level=3 (fast only).
   HP_SCOUT2_<name>=0|1 overrides. Edit: off unless override. */
static int hp_scout_gate(const char*name,int level){
    char buf[64]; snprintf(buf,sizeof(buf),"HP_SCOUT2_%s",name);
    const char*e=getenv(buf); if(e) return atoi(e)!=0;
    int sc=hp_scout2(); if(!sc) return 0;
    int tier=hp_tier_env();
    if(tier==2) return 0;
    if(level>=3) return tier==1&&sc>=3;
    return sc>=(tier==1?1:2);
}
/* ---- cpugate gates (work-cpugate): HP_CPUGATE=1 master opt-in,
   HP_CPUGATE_<NAME>=0 disables one gate. Encoder-only trial spend;
   no format change. g_cpugate_cur = tournament cur_best hint for
   sequential trial stops (0 = unknown, no stop). ---- */
static int hp_cpugate(const char*name){
    const char*e=getenv("HP_CPUGATE"); if(!e||!atoi(e)) return 0;
    char buf[64]; snprintf(buf,sizeof(buf),"HP_CPUGATE_%s",name);
    e=getenv(buf); return !e||atoi(e)!=0; }
static size_t g_cpugate_cur=0;
/* ---- timeoutfix (work-timeoutfix): HP_TIMEOUTFIX=1 opt-in.
   Projected-rate abort + process-CPU budget; encoder-only,
   min-selection never-worse vs incumbent. ---- */
static int hp_timeoutfix(void){ const char*e=getenv("HP_TIMEOUTFIX");
    return e&&atoi(e)!=0; }
static double hp_cpu_now(void){ struct timespec ts;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&ts);
    return ts.tv_sec+ts.tv_nsec*1e-9; }
static double g_budget_deadline=-1,g_budget_total=0;
static void hp_budget_init(size_t n){
    if(!hp_timeoutfix()) return;
    const char*e=getenv("HP_BUDGET_CPU");
    double b=e?atof(e):(hp_tier_env()==1?1.5+(double)n*6e-5
                        :hp_tier_env()==2?0:4.0+(double)n*1.4e-4);
    if(!e&&b>0&&getenv("HP_MERGE16")&&atoi(getenv("HP_MERGE16")))
        b+=hp_tier_env()==1?3.0+(double)n*3e-5:8.0+(double)n*8e-5;
    if(!getenv("HP_SEARCH_PRUNE")) setenv("HP_SEARCH_PRUNE","1",1);
    if(b<=0) return;
    g_budget_total=b;
    g_budget_deadline=hp_cpu_now()+b;
    fprintf(stderr,"timeoutfix budget_cpu=%.2f n=%zu\n",b,n); }
/* reserve_frac: keep that fraction of the total budget for later
   families (bitmix runs last and wins archive photo/flat). */
static int hp_budget_exceeded(const char*where,double reserve_frac){
    if(g_budget_deadline<0) return 0;
    double now=hp_cpu_now();
    if(now>g_budget_deadline-g_budget_total*reserve_frac){
        fprintf(stderr,"timeoutfix budget skip %s cpu=%.2f "
                "deadline=%.2f reserve=%.2f\n",where,now,
                g_budget_deadline,g_budget_total*reserve_frac);
        return 1; }
    return 0; }
static long g_proj_aborts=0;
/* rate curve: cumulative gradient-energy fraction in 64 row
   blocks. Heterogeneous images (alpha: dense top, flat rest)
   emit most bytes early; row-fraction projection false-aborts
   winners there. Expected fraction = curve(done/total). */
static double g_rate_cum[65]; static int g_rate_on=0;
static void hp_rate_curve(const uint32_t*px,int w,int h){
    g_rate_on=0;
    if(!hp_timeoutfix()||w<8||h<16) return;
    double blk[64]={0};
    for(int y=0;y<h;y++){
        double s=0;
        const uint32_t*row=px+(size_t)y*w;
        const uint32_t*up=y?px+(size_t)(y-1)*w:row;
        for(int x=0;x<w;x++){
            uint32_t c=row[x],l=x?row[x-1]:c,u=up[x];
            int d=abs((int)(c&255)-(int)(l&255))
                 +abs((int)((c>>8)&255)-(int)((l>>8)&255))
                 +abs((int)((c>>16)&255)-(int)((l>>16)&255))
                 +abs((int)(c>>24)-(int)(l>>24))
                 +abs((int)(c&255)-(int)(u&255))
                 +abs((int)((c>>8)&255)-(int)((u>>8)&255))
                 +abs((int)((c>>16)&255)-(int)((u>>16)&255))
                 +abs((int)(c>>24)-(int)(u>>24));
            s+=2+(d>256?256:d); }
        blk[(y*64)/h]+=s; }
    double tot=0; for(int i=0;i<64;i++)tot+=blk[i];
    if(tot<=0) return;
    g_rate_cum[0]=0;
    for(int i=0;i<64;i++)g_rate_cum[i+1]=g_rate_cum[i]+blk[i]/tot;
    g_rate_on=1; }
static int hp_proj_abort(size_t out_len,size_t done,size_t total,
                         size_t limit){
    if(!hp_timeoutfix()||limit<8192||!total||done<total/16) return 0;
    double f=(double)done/(double)total;
    double ef=f;
    if(g_rate_on){
        double x=f*64; int i=(int)x; if(i>63)i=63;
        ef=g_rate_cum[i]+(g_rate_cum[i+1]-g_rate_cum[i])*(x-i);
        if(ef<f*0.5)ef=f*0.5;
        if(ef>1)ef=1; }
    const char*ea=getenv("HP_PROJ_A"),*eb=getenv("HP_PROJ_B");
    double margin=1.0+(ea?atof(ea):0.6)*(1.0-f)+(eb?atof(eb):0.02);
    if(getenv("HP_PROJ_TRACE"))
        fprintf(stderr,"proj f=%.3f ef=%.3f out=%zu limit=%zu "
                "ratio=%.4f margin=%.4f\n",f,ef,out_len,limit,
                (double)out_len/((double)limit*ef),margin);
    if((double)out_len>(double)limit*ef*margin+64){
        g_proj_aborts++;
        if(getenv("HP_PROJ_TRACE"))
            fprintf(stderr,"proj ABORT f=%.3f out=%zu limit=%zu\n",
                    f,out_len,limit);
        return 1; }
    return 0; }
/* band sample for scout trials: 4 horizontal bands, ~h/8 rows total.
   Returns malloc'd px (w x *sh) or NULL if image too small. */
static uint32_t *hp_sample_bands(uint32_t*px,int w,int h,int*sh){
    if(h<256||w<32) return NULL;
    int band=h/32; if(band<8)band=8;
    int total=band*4;
    uint32_t *out=malloc((size_t)w*total*4);
    int op=0;
    for(int b=0;b<4;b++){
        int y0=(h-band)*b/3;
        memcpy(out+(size_t)op*w,px+(size_t)y0*w,(size_t)band*w*4);
        op+=band;
    }
    *sh=total; return out;
}
static size_t g_photo_cur_best=0; /* scout photo est gate hint */
static size_t g_g_sweep_hint=0; /* best non-G mode len, archive G scout */
static size_t g_flat2_cur_hint=0; /* scout flat2 DP gate hint */


/* libzstd (runtime present; prototypes declared, link -l:libzstd.so.1) */
size_t ZSTD_compress(void*,size_t,const void*,size_t,int);
size_t ZSTD_decompress(void*,size_t,const void*,size_t);
size_t ZSTD_compressBound(size_t);
unsigned long long ZSTD_getFrameContentSize(const void*,size_t);
unsigned ZSTD_isError(size_t);

/* ---------- adaptive binary range coder (from v2) ---------- */
typedef struct { uint64_t low; uint32_t range; uint8_t cache; int cache_len;
                 uint8_t *out; size_t out_len, out_cap; } Enc;
static void enc_byte(Enc*e, uint8_t b){
    if(e->out_len>=e->out_cap){ e->out_cap=e->out_cap?e->out_cap*2:65536;
        e->out=realloc(e->out,e->out_cap); }
    e->out[e->out_len++]=b;
}
static void enc_shift(Enc*e){
    if(e->low < 0xFF000000ull || (e->low>>32)){
        uint8_t carry = (e->low>>32)?1:0;
        enc_byte(e,(e->cache+carry)&0xFF);
        for(int i=0;i<e->cache_len-1;i++) enc_byte(e,(0xFF+carry)&0xFF);
        e->cache=(e->low>>24)&0xFF; e->cache_len=1;
    } else e->cache_len++;
    e->low=(e->low<<8)&0xFFFFFFFFull;
}
/* work-decode2: adapt params plain (not TLS) -- binary coder is
   single-threaded by design; G band workers use rANS only. */
static int g_adapt_shift=5; /* Mode D+ sets 4/5 during its encode/decode, restores 5 */
static int g_prob_floor=16; /* alpha2 hdr20: host prob floor */
static int g_adapt_num=1;   /* alpha2 hdr20: adapt = num>>shift */
#define HP_INLINE static inline __attribute__((always_inline))
/* escmix (work-esc-mix): mixer entropy coder state, escmix.inc.c */
static int g_esc_on=0, g_esc_ctx=0, g_esc_hyb=0, g_esc_extra_mode=0;
static int g_esc_stash_v=0, g_esc_stash_valid=0;
static size_t g_host_len[32];
static int g_cath_best_cfg=-1, g_cj_best_ci=-1, g_flat2_best_var=-1;
static void esc_bit_enc(Enc*e,uint16_t*prob,int bit,int shift,int num,int floor_);
static void esc_bit_reset(void);
static void esc_bases_clear(void);
static void esc_sym_dec_init(const uint8_t*data,size_t len);
static int esc_dec_sym(void);
static void esc_extra_observe_plain(int ctx,int v);
static uint8_t*g_esc_pending_stream=NULL;
static size_t g_esc_pending_len=0,g_esc_pending_nsym=0;
static int g_esc_pending_nctx=0,g_esc_pending_alpha=0;
HP_INLINE void enc_bit(Enc*e, uint16_t *prob, int bit){
    if(g_jlm_meter){ double p=*prob/4096.0;
        *g_jlm_meter+=-log2(bit?p:1.0-p); }
    if(g_esc_on){ esc_bit_enc(e,prob,bit,g_adapt_shift,g_adapt_num,g_prob_floor); return; }
    uint32_t bound = (e->range>>12) * (*prob);
    if(bit){ e->low += e->range - bound; e->range = bound; }
    else   { e->range -= bound; }
    *prob += (int)((((bit<<12) - *prob)*g_adapt_num) >> g_adapt_shift);
    if(*prob<g_prob_floor) *prob=(uint16_t)g_prob_floor;
    if(*prob>4096-g_prob_floor) *prob=(uint16_t)(4096-g_prob_floor);
    while(e->range < 0x1000000u){ e->range<<=8; enc_shift(e); }
}
typedef struct { uint32_t code, range; const uint8_t *data; size_t len, pos; } Dec;
HP_INLINE uint8_t dec_byte(Dec*d){ return d->pos<d->len ? d->data[d->pos++] : 0; }
static void dec_init(Dec*d, const uint8_t*data, size_t len){
    d->data=data; d->len=len; d->pos=0; d->code=0; d->range=0xFFFFFFFFu;
    for(int i=0;i<5;i++) d->code=(d->code<<8)|dec_byte(d);
}
static int esc_bit_dec(Dec*d,uint16_t*prob,int shift,int num,int floor_);
HP_INLINE int dec_bit(Dec*d, uint16_t *prob){
    if(g_esc_on) return esc_bit_dec(d,prob,g_adapt_shift,g_adapt_num,g_prob_floor);
    int p=*prob;
    uint32_t bound = (d->range>>12) * (uint32_t)p;
    int bit;
    if(d->code >= d->range - bound){ bit=1; d->code -= d->range-bound; d->range=bound; }
    else { bit=0; d->range -= bound; }
    p += (int)((((bit<<12) - p)*g_adapt_num) >> g_adapt_shift);
    if(p<g_prob_floor) p=g_prob_floor;
    if(p>4096-g_prob_floor) p=4096-g_prob_floor;
    *prob=(uint16_t)p;
    if(__builtin_expect(d->range < 0x1000000u,0))
        do{ d->range<<=8; d->code=(d->code<<8)|dec_byte(d); }
        while(d->range < 0x1000000u);
    return bit;
}

/* ---------- probability models ---------- */
#define NCH 4
#define NCTX 729
#define NBIT 24
static uint16_t probs[NCH][NCTX][NBIT];      /* residual bits */
static uint16_t tok_prob[3][2];              /* [prev token][is_match / is_cache] */
static uint16_t len_prob[NBIT];              /* match length exp coding */
static uint16_t dist_prob[8];                /* distance class tree */
static uint16_t dist_extra[24];              /* distance slot/extra bits */
static uint16_t cache_prob[16];              /* cache index bits */
static void probs_init(void){
    for(int i=0;i<NCH;i++)for(int j=0;j<NCTX;j++)for(int k=0;k<NBIT;k++)
        probs[i][j][k]=2048;
    for(int i=0;i<3;i++)for(int j=0;j<2;j++) tok_prob[i][j]=2048;
    for(int i=0;i<NBIT;i++) len_prob[i]=2048;
    for(int i=0;i<8;i++) dist_prob[i]=2048;
    for(int i=0;i<24;i++) dist_extra[i]=2048;
    for(int i=0;i<16;i++) cache_prob[i]=2048;
}
HP_INLINE int quant_grad(int g){
    /* LUT over clamped grad; identical thresholds */
    static int8_t lut[1021]; static int lut_init=0;
    if(__builtin_expect(!lut_init,0)){ lut_init=1;
        for(int i=-510;i<=510;i++){ int a=i<0?-i:i,q;
            q=a<=2?0:a<=6?1:a<=20?2:a<=60?3:4;
            lut[i+510]=(int8_t)(i<0?-q:q); } }
    if(g<-510)g=-510; if(g>510)g=510;
    return lut[g+510];
}
HP_INLINE int context_of(int a,int b,int c,int d,int *sign){
    *sign=1;
    int q1=quant_grad(d-b), q2=quant_grad(b-c), q3=quant_grad(c-a);
    int first = q1?q1:(q2?q2:q3);
    if(first<0){ q1=-q1;q2=-q2;q3=-q3; *sign=-1; }
    return ((q1+4)*9+(q2+4))*9+(q3+4);
}
HP_INLINE int quant_grad_q(int g,int qmode){
    static const int th[8][4]={{2,6,20,60},{0,1,3,8},{1,3,8,24},{0,2,6,18},{0,1,2,3},{0,1,2,5},{0,1,4,10},{0,2,4,9}};
    static int8_t lut[8][1021]; static int lut_init=0;
    if(__builtin_expect(!lut_init,0)){ lut_init=1;
        for(int m=0;m<8;m++)for(int i=-510;i<=510;i++){
            int a=i<0?-i:i; const int*t=th[m];
            int q=a<=t[0]?0:a<=t[1]?1:a<=t[2]?2:a<=t[3]?3:4;
            lut[m][i+510]=(int8_t)(i<0?-q:q); } }
    if(g<-510)g=-510; if(g>510)g=510;
    return lut[qmode&7][g+510];
}
HP_INLINE int context_of_q(int a,int b,int c,int d,int*sign,int qmode){
    if(!qmode) return context_of(a,b,c,d,sign);
    *sign=1;
    int q1=quant_grad_q(d-b,qmode),q2=quant_grad_q(b-c,qmode),
        q3=quant_grad_q(c-a,qmode);
    int first=q1?q1:(q2?q2:q3);
    if(first<0){q1=-q1;q2=-q2;q3=-q3;*sign=-1;}
    return ((q1+4)*9+(q2+4))*9+(q3+4);
}
HP_INLINE int alpha_bucket(int a){ return a==0?0:a==255?3:(a<128?1:2); }
HP_INLINE int med(int a,int b,int c){
    int mn=a<b?a:b, mx=a>b?a:b;
    if(c>=mx) return mn; if(c<=mn) return mx; return a+b-c;
}
static void enc_residual(Enc*e,int ch,int ctx,int m){
    uint16_t *P = probs[ch][ctx];
    if(m==0){ enc_bit(e,&P[0],0); return; }
    enc_bit(e,&P[0],1);
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) enc_bit(e,&P[1+(i<10?i:10)],1);
    enc_bit(e,&P[1+(exp<10?exp:10)],0);
    for(int i=exp-1;i>=0;i--)
        enc_bit(e,&P[12+(i<11?i:11)], (m>>i)&1);
}
static int dec_residual(Dec*d,int ch,int ctx){
    uint16_t *P = probs[ch][ctx];
    if(!dec_bit(d,&P[0])) return 0;
    int exp=0;
    while(dec_bit(d,&P[1+(exp<10?exp:10)])) exp++;
    int m=1<<exp;
    for(int i=exp-1;i>=0;i--)
        if(dec_bit(d,&P[12+(i<11?i:11)])) m|=1<<i;
    return m;
}
/* generic exp coding for lengths / distance slots */
static void enc_exp(Enc*e,uint16_t*P,int m){ /* m>=1 */
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) enc_bit(e,&P[i<10?i:10],1);
    enc_bit(e,&P[exp<10?exp:10],0);
    for(int i=exp-1;i>=0;i--) enc_bit(e,&P[12+(i<11?i:11)],(m>>i)&1);
}
static int dec_exp(Dec*d,uint16_t*P){
    int exp=0;
    while(dec_bit(d,&P[exp<10?exp:10])) exp++;
    int m=1<<exp;
    for(int i=exp-1;i>=0;i--) if(dec_bit(d,&P[12+(i<11?i:11)])) m|=1<<i;
    return m;
}

/* ---------- color cache ---------- */
#define CACHE_BITS 10
#define CACHE_SIZE 4096
static _Thread_local int g_cache_bits=10;
static _Thread_local int g_mtf_size=64;
static _Thread_local uint32_t color_cache[CACHE_SIZE];
HP_INLINE int cache_idx_of(uint32_t px){
    return (int)((px * 0x9E3779B1u) >> (32-g_cache_bits));
}

/* ---------- planes ---------- */
static _Thread_local int g_pred=0, g_xform=0;
static _Thread_local int g_copy_sep=0; /* copy residuals own context set */
static _Thread_local int g_allow_copy=-1; /* -1 unset: env HP_COPY */
static _Thread_local int g_bands=0, g_g_banded=0;
static _Thread_local int g_nbucket=4;
static _Thread_local int g_tilepred=0, g_tilepred_want=0, g_tilepred_ch=0, g_palette=0;
static _Thread_local int g_tree=0, g_tree_want=0, g_nleaf=0; static _Thread_local uint8_t *g_tilemap=NULL; static _Thread_local size_t g_tilemap_len=0;
static _Thread_local int g_tilesz=32;
#define TILEP g_tilesz
HP_INLINE int err_bucket_g(int e){ return g_nbucket==8 ? (e==0?0:e==1?1:e<=3?2:e<=7?3:e<=15?4:e<=31?5:e<=63?6:7) : (e==0?0:e<=2?1:e<=8?2:3); } /* G-mode variant selectors, stored in blob */
/* gctx: Mode G literal-context properties (work-gctx). Enum:
   0 off, 1 maxerr4, 2 prevres4, 3 prevval4, 4 maxerr+prevres,
   5 maxerr+prevval, 6 prevres+prevval, 7 maxerr4+prevres2+prevval2.
   maxerr = bucket of max |predictor residual| over W/N/NW/NE same ch;
   prevres = bucket of |residual| of previous channel, same pixel
   (ch0: 0); prevval = bucket of previous channel value (ch0: W alpha).
   All decoder-computable for literal/copy/sym tokens. Packed prop byte:
   maxerr bk4 | prevres bk4<<2 | prevval bk4<<4. Integer-only decode. */
static _Thread_local int g_gctx=0, g_gctx_fold=0, g_gctx_k=0, g_gctx_shrink=0;
static _Thread_local int g_cluster_alpha_res=0, g_cluster_seed=-1, g_gctx_restarts_cap=4;
static int g_gctx_has(int bit){ /* 0 maxerr 1 prevres 2 prevval */
    static const int masks[8]={0,1,2,4,3,5,6,7};
    return (masks[g_gctx&7]>>bit)&1; }
static int g_gctx_bkcount(int bit){
    if(!g_gctx_has(bit)) return 1;
    if(g_gctx==7&&bit>0) return 2;
    return 4; }
static int g_gctx_mult(void){
    return g_gctx_bkcount(0)*g_gctx_bkcount(1)*g_gctx_bkcount(2); }
static int g_gctx_base_nctx(void){
    return NCH*NCTX*(g_gctx_fold?1:g_nbucket); }
static int g_gctx_p(void){ return (g_gctx&&!g_tree)?g_gctx_mult():1; }
HP_INLINE int gctx_bk4(int e){ return e==0?0:e<=2?1:e<=8?2:3; }
HP_INLINE int gctx_prevval_bk(int ch,int v,int xf){
    if(ch==3&&xf!=2) return v<-16?0:v<0?1:v<16?2:3;
    if(v<0)v=0; if(v>255)v=255; return v>>6; }
HP_INLINE int gctx_combine(int ch,int grad,int bucket,int packed){
    (void)packed; /* factored: prop selects sub-hist, not ctx index */
    return (ch*NCTX+grad)*(g_gctx_fold?1:g_nbucket)
           +(g_gctx_fold?0:bucket); }
HP_INLINE int gctx_propcombo(int packed){
    int combo=0;
    if(g_gctx_has(0)) combo=combo*4+(packed&3);
    if(g_gctx_has(1)){ int b=(packed>>2)&3; if(g_gctx==7)b=b?1:0;
                       combo=combo*g_gctx_bkcount(1)+b; }
    if(g_gctx_has(2)){ int b=(packed>>4)&3; if(g_gctx==7)b=b>=2?1:0;
                       combo=combo*g_gctx_bkcount(2)+b; }
    return combo; }
static int g_ans_mixer=0;      /* decode: blob mixer flag */
static int g_mixer_encode=1;   /* encode: 0 inside VS2 build */
static int hp_gmix(void){ static int v=-1;
    if(v<0)v=getenv("HP_GMIX")&&atoi(getenv("HP_GMIX"))?1:0; return v; }
static const int16_t gmix_w[14]={0,2,1,-2,-1,3,6,4,11,8,4,7,1,-1};
static const int16_t gmix_thr[3]={0,16,32};
HP_INLINE int gmix_lb(int mag){
    if(mag<=0)return 0;
    int b=32-__builtin_clz((unsigned)mag);
    return b>8?8:b;
}
HP_INLINE int gmix_bucket(int ch,int maxerr,int ew,int en,int prevres,
                          int g1,int g2,int g3,int pvb,int abk){
    int s=gmix_w[0]+gmix_w[1+ch]
        +gmix_w[5]*gmix_lb(maxerr)+gmix_w[6]*gmix_lb(ew)
        +gmix_w[7]*gmix_lb(en)+gmix_w[8]*gmix_lb(prevres)
        +gmix_w[9]*gmix_lb(g1)+gmix_w[10]*gmix_lb(g2)
        +gmix_w[11]*gmix_lb(g3)+gmix_w[12]*pvb+gmix_w[13]*abk;
    return s>=gmix_thr[2]?3:s>=gmix_thr[1]?2:s>=gmix_thr[0]?1:0;
}
HP_INLINE int gmix_abk(int av){
    return av==0?0:av==255?3:(av<128?1:2);
}
HP_INLINE void px_to_planes_x(uint32_t px,int16_t*planes[NCH],size_t i,int xf){
    int r=px&0xFF,g=(px>>8)&0xFF,b=(px>>16)&0xFF,a=(px>>24)&0xFF;
    if(xf==1){ planes[0][i]=a; planes[1][i]=g; planes[2][i]=r-g; planes[3][i]=b-g; }
    else if(xf==2){ planes[0][i]=a; planes[1][i]=r; planes[2][i]=g; planes[3][i]=b; }
    else { int co=r-b, t=b+(co>>1), cg=g-t, y=t+(cg>>1);
           planes[0][i]=a; planes[1][i]=y; planes[2][i]=co; planes[3][i]=cg; }
}
HP_INLINE uint32_t planes_to_px_x(int16_t*planes[NCH],size_t i,int xf){
    int r,g,b;
    if(xf==1){ g=planes[1][i]; r=planes[2][i]+g; b=planes[3][i]+g; }
    else if(xf==2){ r=planes[1][i]; g=planes[2][i]; b=planes[3][i]; }
    else { int y=planes[1][i],co=planes[2][i],cg=planes[3][i];
           int t=y-(cg>>1); g=cg+t; b=t-(co>>1); r=b+co; }
    return (uint32_t)(r&0xFF)|((uint32_t)(g&0xFF)<<8)|
           ((uint32_t)(b&0xFF)<<16)|((uint32_t)(planes[0][i]&0xFF)<<24);
}
static void px_to_planes(uint32_t px,int16_t*planes[NCH],size_t i){
    px_to_planes_x(px,planes,i,0);
}
static uint32_t planes_to_px(int16_t*planes[NCH],size_t i){
    return planes_to_px_x(planes,i,0);
}
/* predictor variants: a=W b=N c=NW d=NE e=NN f=WW */
static _Thread_local int g_adapter_w[4][7]; static _Thread_local int g_adapter=0, g_adapter_want=0, g_adapter_used=0;
/* kodak3 regime adapter (pred20): per ch x activity-regime linear
   weights Q6, fitted offline, transmitted in hdr27 payload. */
static _Thread_local int g_rap_w[4][8][7];
static _Thread_local int g_rap_want=0, g_wp21_want=0, g_tilech_want=0, g_tilesz_lock=0;
HP_INLINE int rap_regime(int a,int b,int c,int d){
    int act=abs(a-c)+abs(b-c)+abs(d-b);
    return act<=2?0:act<=5?1:act<=10?2:act<=18?3:act<=32?4:
           act<=56?5:act<=100?6:7; }
static _Thread_local int g_fast=-1;
static _Thread_local int g_matchcap=0, g_chain=-1; /* per-g_prep env */
HP_INLINE int predict_var_ch(int pred,int ch,int a,int b,int c,int d,int e,int f){
    if(pred==17){
        const int *w=g_adapter_w[ch];
        return (w[0]*a+w[1]*b+w[2]*c+w[3]*d+w[4]*e+w[5]*f+w[6])>>6;
    }
    if(pred==20){
        const int *w=g_rap_w[ch][rap_regime(a,b,c,d)];
        int p=(w[0]*a+w[1]*b+w[2]*c+w[3]*d+w[4]*e+w[5]*f+w[6])>>6;
        return p<-256?-256:p>511?511:p;
    }
    switch(pred){
        case 1: { /* GAP */
            int dh=abs(a-c)+abs(b-d)+abs(b-e);
            int dv=abs(a-f)+abs(c-b)+abs(d-b);
            if(dv-dh>80) return a;
            if(dh-dv>80) return b;
            return (a+b)/2+(d-c)/4;
        }
        case 2: { /* Paeth */
            int p=a+b-c, pa=abs(p-a), pb=abs(p-b), pc=abs(p-c);
            return (pa<=pb&&pa<=pc)?a:(pb<=pc?b:c);
        }
        case 3: return (a+b)>>1;
        case 4: return (a+b+d)/3;
        case 5: return (2*a+2*b+d-c)>>2;
        case 6: return a;
        case 7: return b;
        case 8: return (3*a+b)>>2;
        case 9: return (a+3*b)>>2;
        case 10: return (2*a+b+d)>>2;
        case 11: return (a+2*b+d)>>2;
        case 12: { int mn=a<d?a:d, mx=a>d?a:d;
                   if(b>=mx) return mn; if(b<=mn) return mx; return a+d-b; }
        case 13: return (5*a+5*b+2*d-2*c)/10;
        case 14: return 2*a-f;
        case 15: return 2*b-e;
        case 16: return a+b-c;
        default: { int mn=a<b?a:b, mx=a>b?a:b;
                   if(c>=mx) return mn; if(c<=mn) return mx; return a+b-c; }
    }
}

/* ---- weighted predictor in G (work-search, own design) ----
   pred 18: 9 sub-predictors {MED,planar,abd,GAP,W,N,lin5,3W,3N},
     weights 2^24/(E+1)^3, E = sum |sub error| at W and N.
   pred 19: 6 sub-predictors {MED,planar,abd,GAP,W,N},
     weights 2^20/(E+4)^2, E over W,N,NW,NE.
   All inputs are already-decoded plane values (neighbor sub errors
   need only rows above / same row left), integer-only, no params
   transmitted; pred id rides the existing G blob / tilemap byte. */
static void wp_neigh(const int16_t*pl,int w,int x,int y,int v[6]){
    size_t i=(size_t)y*w+x;
    v[0]=x?pl[i-1]:0; v[1]=y?pl[i-w]:0;
    v[2]=(x&&y)?pl[i-w-1]:0; v[3]=(y&&x+1<w)?pl[i-w+1]:v[1];
    v[4]=y>1?pl[i-2*w]:v[1]; v[5]=x>1?pl[i-2]:v[0];
}
static _Thread_local int g_pb_want,g_pb_k,g_pb_dir;
static int pb_predict(int id,int ch,int16_t**planes,const int16_t*pl,
                      int w,int h,int x,int y);
static int predict_at(int pred,int ch,const int16_t*pl,int w,int x,int y){
    if(pred>=22) return pb_predict(pred,ch,NULL,pl,w,0,x,y);
    int v[6]; wp_neigh(pl,w,x,y,v);
    if(pred<18||pred==20) return predict_var_ch(pred,ch,v[0],v[1],v[2],v[3],v[4],v[5]);
    if(pred==21) return predict_at(19,ch,pl,w,x,y); /* stateful WP proxy for parse/score */
    static const int subs18[9]={0,16,4,1,6,7,5,8,9};
    static const int subs19[6]={0,16,4,1,6,7};
    const int *subs=pred==18?subs18:subs19;
    int ns=pred==18?9:6;
    int P[9], E[9]={0};
    for(int k=0;k<ns;k++)
        P[k]=predict_var_ch(subs[k],ch,v[0],v[1],v[2],v[3],v[4],v[5]);
    /* neighbor positions whose true value + sub errors are known */
    int qx[4],qy[4],nq=0;
    if(x>0){ qx[nq]=x-1; qy[nq]=y; nq++; }
    if(y>0){ qx[nq]=x; qy[nq]=y-1; nq++; }
    if(pred==19&&x>0&&y>0){ qx[nq]=x-1; qy[nq]=y-1; nq++; }
    if(pred==19&&y>0&&x+1<w){ qx[nq]=x+1; qy[nq]=y-1; nq++; }
    for(int q=0;q<nq;q++){
        int u[6]; wp_neigh(pl,w,qx[q],qy[q],u);
        int truth=pl[(size_t)qy[q]*w+qx[q]];
        for(int k=0;k<ns;k++){
            int e=truth-predict_var_ch(subs[k],ch,u[0],u[1],u[2],u[3],u[4],u[5]);
            E[k]+=e<0?-e:e;
        }
    }
    long long num=0, den=0;
    for(int k=0;k<ns;k++){
        long long wt;
        if(pred==18){ long long d=E[k]+1; wt=(1LL<<24)/(d*d*d); }
        else { long long d=E[k]+4; wt=(1LL<<20)/(d*d); }
        if(wt<1)wt=1;
        num+=wt*P[k]; den+=wt;
    }
    if(num>=0) return (int)((num+den/2)/den);
    return -(int)((-num+den/2)/den);
}

#include "pattern.inc.c"

/* distance classes: 0:1 1:w-1 2:w 3:w+1 4:other(slot+extra) */
static int dist_class(int dist,int w){
    if(dist==1) return 0;
    if(dist==w-1) return 1;
    if(dist==w) return 2;
    if(dist==w+1) return 3;
    return 4;
}
static void enc_dist(Enc*e,int dist,int w){
    int cls=dist_class(dist,w);
    /* bit tree: other? / near-class bits */
    enc_bit(e,&dist_prob[0],cls==4);
    if(cls==4){
        enc_exp(e,dist_extra,dist); /* full distance, exp coded */
    } else {
        enc_bit(e,&dist_prob[1],cls>=2);
        enc_bit(e,&dist_prob[2+(cls>=2)],cls&1);
    }
}
static int dec_dist(Dec*d,int w){
    if(dec_bit(d,&dist_prob[0])) return dec_exp(d,dist_extra);
    int hi=dec_bit(d,&dist_prob[1]);
    int lo=dec_bit(d,&dist_prob[2+hi]);
    int cls=hi*2+lo;
    return cls==0?1:cls==1?w-1:cls==2?w:w+1;
}


/* ---------- Mode D: per-tile spatial predictors + finer contexts ---------- */
#define TILE 16
HP_INLINE int predict_mode(int mode,int a,int b,int c,int d){
    switch(mode){
        case 0: return med(a,b,c);
        case 1: return a;
        case 2: return b;
        case 3: return (a+b)>>1;
        case 4: return a+b-c;
        case 5: { int p=a+b-c, pa=abs(p-a), pb=abs(p-b), pc=abs(p-c);
                  return (pa<=pb&&pa<=pc)?a:(pb<=pc?b:c); }
        case 6: return d;
        default: return (a+2*b)/3;
    }
}
HP_INLINE int err_bucket(int e){ return e==0?0:e<=2?1:e<=8?2:3; }
/* ---------- v5: rANS entropy coding + symbol clustering ----------
   Residual contexts (4ch x 729 gradient contexts) are clustered into K
   shared histograms (agglomerative assignment by cross-entropy, JXL-style);
   symbols are hybrid-integer tokens (token + raw extra bits). Small
   alphabets (token type, match length, distance) get their own histograms.
   Cache indices stay on a small adaptive-binary substream (histogram
   overhead would swamp them). Mode E = ANS over the v4 token stream,
   Mode F = ANS plane-order. Both mode-selected against A/B/C/D. */
#define NCTX_ALL (NCH*NCTX)
#define NCTX_MAX (NCH*NCTX*4)
#define HYB_ALPHA 112
static _Thread_local int g_hyb_split=2;
static _Thread_local int g_ctx4=1;
static int hyb_alpha_for(int max_e){ return (1<<g_hyb_split)*(max_e-g_hyb_split+2); }
typedef struct { uint16_t sym; int32_t ctx; int8_t small; int8_t prop; } ASym; /* small=-1: residual ctx, prop=gctx combo */
typedef struct { uint32_t val; uint8_t nbits; } Extra;
typedef struct { int alpha; int *counts; uint16_t *freq; int *cum; uint16_t *slot; } Hist; /* slot: sym, lazy build */

HP_INLINE int hyb_token(int v, uint32_t *extra, int *nbits){
    int sp=g_hyb_split, direct=1<<sp;
    if(v<direct){ *extra=0; *nbits=0; return v; }
    int e=31-__builtin_clz((unsigned)v);
    *nbits=e-sp;
    *extra = e>sp ? (uint32_t)(v & ((1<<(e-sp))-1)) : 0;
    return direct+(e-sp)*direct+((v>>(e-sp))&(direct-1));
}
static void hist_build_freq(Hist *hh){
    hh->freq=malloc(sizeof(uint16_t)*(hh->alpha>0?hh->alpha:1));
    hh->cum=malloc(sizeof(int)*((hh->alpha>0?hh->alpha:1)+1));
    long total=0; for(int i=0;i<hh->alpha;i++) total+=hh->counts[i];
    if(total==0){ if(hh->alpha<1)hh->alpha=1; hh->freq[0]=4096;
        for(int i=1;i<hh->alpha;i++)hh->freq[i]=0; }
    else{
        long sum=0;
        for(int i=0;i<hh->alpha;i++){
            if(hh->counts[i]==0){ hh->freq[i]=0; continue; }
            long f=( (long)hh->counts[i]*4096 + total/2)/total;
            if(f<1)f=1; if(f>4096)f=4096;
            hh->freq[i]=(uint16_t)f; sum+=f;
        }
        while(sum>4096){ int bi=-1; for(int i=0;i<hh->alpha;i++)
            if(hh->freq[i]>1&&(bi<0||hh->freq[i]>hh->freq[bi]))bi=i;
            hh->freq[bi]--; sum--; }
        while(sum<4096){ int bi=0; for(int i=0;i<hh->alpha;i++)
            if(hh->counts[i]>hh->counts[bi])bi=i;
            hh->freq[bi]++; sum++; }
    }
    hh->cum[0]=0;
    for(int i=0;i<hh->alpha;i++) hh->cum[i+1]=hh->cum[i]+hh->freq[i];
}

/* cluster residual contexts into K histograms; returns compacted Kc,
   fills assign[NCTX_ALL] and cluster hists (counts allocated) */
static _Thread_local double *g_ctx_mean;
static int cmp_ctx_mean(const void *a,const void *b){
    double d=g_ctx_mean[*(const int*)a]-g_ctx_mean[*(const int*)b];
    return d<0?-1:d>0?1:0;
}
static int cluster_contexts(int *cnt, int K, uint8_t *assign, Hist *clusters, int nctx, int alpha){
    /* sparse per-context token lists */
    int *ids=malloc(sizeof(int)*nctx), nids=0;
    int *ctot=calloc(nctx,sizeof(int));
    int **stok=malloc(sizeof(int*)*nctx), **scnt=malloc(sizeof(int*)*nctx);
    int *snz=calloc(nctx,sizeof(int));
    g_ctx_mean=calloc(nctx,sizeof(double));
    for(int c=0;c<nctx;c++){
        long t=0,sum=0; int nz=0;
        for(int tkn=0;tkn<alpha;tkn++){ int v=cnt[c*alpha+tkn]; if(v){t+=v;sum+=(long)v*(g_cluster_alpha_res?tkn%g_cluster_alpha_res:tkn);nz++;} }
        ctot[c]=(int)t;
        if(t>0){
            ids[nids++]=c; g_ctx_mean[c]=(double)sum/t; snz[c]=nz;
            stok[c]=malloc(sizeof(int)*nz); scnt[c]=malloc(sizeof(int)*nz);
            int j=0;
            for(int tkn=0;tkn<alpha;tkn++){ int v=cnt[c*alpha+tkn];
                if(v){ stok[c][j]=tkn; scnt[c][j]=v; j++; } }
        } else { stok[c]=NULL; scnt[c]=NULL; }
    }
    if(K>nids) K=nids>0?nids:1;
    qsort(ids,nids,sizeof(int),cmp_ctx_mean);
    for(int c=0;c<nctx;c++) assign[c]=0;
    { int seed=g_cluster_seed>=0?g_cluster_seed:hp_env_int("HP_CLUSTER_SEED",0);
      for(int i=0;i<nids;i++) assign[ids[i]]=seed?(uint8_t)(((unsigned)ids[i]*2654435761u>>(seed&15))%K):(uint8_t)((long)i*K/nids); }
    int *clcnt=calloc((size_t)K*alpha,sizeof(int));
    int *cltot=calloc(K,sizeof(int));
    float *nll=malloc(sizeof(float)*K*alpha);
    for(int iter=0;iter<hp_env_int("HP_CLUSTER_ITER",10);iter++){
        memset(clcnt,0,(size_t)K*alpha*sizeof(int));
        memset(cltot,0,K*sizeof(int));
        for(int i=0;i<nids;i++){ int c=ids[i],k=assign[c];
            cltot[k]+=ctot[c];
            for(int j=0;j<snz[c];j++) clcnt[k*alpha+stok[c][j]]+=scnt[c][j]; }
        for(int k=0;k<K;k++) for(int tkn=0;tkn<alpha;tkn++)
            nll[k*alpha+tkn]= cltot[k]?
                (float)-log2((clcnt[k*alpha+tkn]+0.25)/(cltot[k]+0.25*alpha)) : 1e9f;
        int changed=0;
        for(int i=0;i<nids;i++){ int c=ids[i],bk=assign[c]; double bc=1e300;
            for(int k=0;k<K;k++){ if(!cltot[k])continue; double cost=0;
                for(int j=0;j<snz[c];j++) cost+=scnt[c][j]*nll[k*alpha+stok[c][j]];
                if(cost<bc){bc=cost;bk=k;} }
            if(bk!=assign[c]){assign[c]=(uint8_t)bk;changed=1;} }
        if(!changed) break;
    }
    memset(clcnt,0,(size_t)K*alpha*sizeof(int));
    memset(cltot,0,K*sizeof(int));
    for(int i=0;i<nids;i++){ int c=ids[i],k=assign[c];
        cltot[k]+=ctot[c];
        for(int j=0;j<snz[c];j++) clcnt[k*alpha+stok[c][j]]+=scnt[c][j]; }
    int remap[256], Kc=0, modal=0, modal_n=-1;
    for(int k=0;k<K;k++){ remap[k]= cltot[k]? Kc++ : -1;
        if(cltot[k]>modal_n){modal_n=cltot[k];modal=k;} }
    if(Kc==0){ Kc=1; remap[0]=0; modal=0; }
    for(int c=0;c<nctx;c++)
        assign[c]= ctot[c]? (uint8_t)remap[assign[c]] : (uint8_t)remap[modal];
    for(int k=0;k<K;k++) if(remap[k]>=0){
        Hist *hh=&clusters[remap[k]];
        hh->alpha=alpha;
        hh->counts=malloc(sizeof(int)*alpha);
        memcpy(hh->counts,&clcnt[k*alpha],sizeof(int)*alpha);
        hh->freq=NULL; hh->cum=NULL;
    }
    for(int c=0;c<nctx;c++){ free(stok[c]); free(scnt[c]); }
    free(stok); free(scnt); free(snz);
    free(ids); free(ctot); free(g_ctx_mean); free(clcnt); free(cltot); free(nll);
    return Kc;
}

#define RANS_L (1u<<23)
static int g_ans_last_lanes=1;
static int hp_lanes(void){ static int v=-1;
    if(v<0){ v=1; const char*e=getenv("HP_LANES");
        if(e){ int n=atoi(e); if(n==2||n==4||n==8)v=n; } }
    return v; }
/* one lane: syms[start], syms[start+step], ... encoded reverse */
static uint8_t *rans_encode_lane(ASym *syms, size_t nsym, size_t start,
                            int step, Hist *hists,
                            const uint8_t *assign, int Kc, int P, size_t *out_len){
    size_t cap=nsym/step+64, sp=0;
    uint8_t *stack=malloc(cap);
    uint32_t x=RANS_L;
    /* last index in this lane */
    size_t last=start;
    if(nsym>start) last=start+((nsym-1-start)/step)*step;
    for(size_t ii=last;;ii-=step){
        ASym *s=&syms[ii];
        Hist *hh=&hists[s->small>=0 ? Kc+s->small : (P>1?assign[s->ctx]*P+s->prop:assign[s->ctx])];
        uint32_t f=hh->freq[s->sym], c=(uint32_t)hh->cum[s->sym];
        uint32_t x_max=(uint32_t)((RANS_L>>12)<<8)*f;
        while(x>=x_max){
            if(sp>=cap){cap*=2;stack=realloc(stack,cap);}
            stack[sp++]=(uint8_t)(x&0xFF); x>>=8;
        }
        x=((x/f)<<12)+(x%f)+c;
        if(ii==start) break;
    }
    uint8_t *out=malloc(sp+4);
    out[0]=(x>>24)&0xFF; out[1]=(x>>16)&0xFF; out[2]=(x>>8)&0xFF; out[3]=x&0xFF;
    for(size_t i=0;i<sp;i++) out[4+i]=stack[sp-1-i];
    free(stack);
    *out_len=sp+4;
    return out;
}
static uint8_t *rans_encode(ASym *syms, size_t nsym, Hist *hists,
                            const uint8_t *assign, int Kc, int P, size_t *out_len){
    int lanes=hp_lanes();
    /* gate: lane overhead ~8B/lane; skip tiny streams */
    if(nsym<16384||g_cache_bits>15) lanes=1;
    g_ans_last_lanes=lanes;
    if(lanes==1)
        return rans_encode_lane(syms,nsym,0,1,hists,assign,Kc,P,out_len);
    uint8_t *parts[8]; size_t plens[8], total=(size_t)(lanes-1)*4;
    for(int l=0;l<lanes;l++){
        parts[l]=rans_encode_lane(syms,nsym,(size_t)l,lanes,hists,assign,Kc,P,&plens[l]);
        total+=plens[l];
    }
    uint8_t *out=malloc(total); size_t op=0;
    for(int l=0;l<lanes-1;l++){
        uint32_t v=(uint32_t)plens[l]; memcpy(out+op,&v,4); op+=4; }
    for(int l=0;l<lanes;l++){ memcpy(out+op,parts[l],plens[l]); op+=plens[l]; free(parts[l]); }
    *out_len=total;
    return out;
}
typedef struct { uint32_t x[8]; const uint8_t *data[8];
                 size_t len[8],pos[8]; int lanes; unsigned ctr; } RDec;
static int rans_dec_init(RDec *d,const uint8_t*data,size_t len,int lanes){
    if(g_esc_on&&!g_esc_extra_mode){ esc_sym_dec_init(data,len); d->lanes=1; d->ctr=0; return 1; }
    d->lanes=lanes; d->ctr=0;
    if(lanes<1||lanes>8||(lanes&(lanes-1))) return 0;
    size_t off=(size_t)(lanes-1)*4;
    if(len<off+4*(size_t)lanes) return 0;
    size_t acc=off;
    for(int l=0;l<lanes;l++){
        size_t ll;
        if(l<lanes-1){ uint32_t v; memcpy(&v,data+l*4,4); ll=v; }
        else ll=len-acc;
        if(ll<4||acc+ll>len) return 0;
        const uint8_t *p=data+acc;
        d->data[l]=p; d->len[l]=ll; d->pos[l]=4;
        d->x[l]=((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];
        acc+=ll;
    }
    return acc==len;
}
static long g_dsym_n=0;
/* build packed slot table for one hist on first use (decode2):
   ans_parse no longer builds 4096-entry tables for every hist. */
static void hist_slot_build(Hist *hh){
    hh->slot=malloc(sizeof(uint16_t)*4096);
    for(int j=0;j<hh->alpha;j++)
        for(int q=hh->cum[j];q<hh->cum[j+1]&&q<4096;q++) hh->slot[q]=(uint16_t)j;
}
HP_INLINE int rans_dec_sym(RDec *d, Hist *hh){
    if(g_esc_on&&!g_esc_extra_mode) return esc_dec_sym();
    int lane=d->lanes>1?(int)(d->ctr++&(unsigned)(d->lanes-1)):0;
    uint32_t slot=d->x[lane]&4095;
    int lo; uint32_t c;
    if(__builtin_expect(hh->slot!=NULL,1)){
        lo=hh->slot[slot]; c=(uint32_t)hh->cum[lo];
    } else if(hh->alpha<=8192&&hh->cum[hh->alpha]==4096){
        hist_slot_build(hh);
        lo=hh->slot[slot]; c=(uint32_t)hh->cum[lo];
    } else { int hi=hh->alpha-1; lo=0;
        while(lo<hi){ int mid=(lo+hi+1)/2;
            if((uint32_t)hh->cum[mid]<=slot) lo=mid; else hi=mid-1; }
        c=(uint32_t)hh->cum[lo]; }
    uint32_t f=hh->freq[lo];
    { static int _ts=-1; if(__builtin_expect(_ts<0,0))_ts=getenv("HP_TRACE_SYM")?1:0;
      if(__builtin_expect(_ts!=0,0)&&g_dsym_n<24)
        fprintf(stderr,"DSYM %ld alpha%d sym%d freq%u cum%u\n",g_dsym_n,hh->alpha,lo,f,c);
      if(__builtin_expect(_ts!=0,0)) g_dsym_n++; }
    uint32_t x=f*(d->x[lane]>>12)+slot-c;
    if(__builtin_expect(x<RANS_L,0)){
        const uint8_t *data=d->data[lane]; size_t pos=d->pos[lane], len=d->len[lane];
        do{ x=(x<<8)|(pos<len?data[pos++]:0); } while(x<RANS_L);
        d->pos[lane]=pos;
    }
    d->x[lane]=x;
    if(g_esc_on&&g_esc_extra_mode&&!g_esc_hyb)
        esc_extra_observe_plain(g_esc_ctx,lo);
    return lo;
}
#include "escmix.inc.c"
#include "pixbit.inc.c" /* work-pixbit hdr25 */
#include "bitmix.inc.c" /* work-bitmix2, hdr30 in merge10 */
/* merge8 pixbit spend gate: measured winners are tiny-palette
   very-low-bpp flat/logo/art; lane losers are excluded by uniq
   or bpp (see patch_merge8.py). Early-exit unique count. */
static int hp_pixbit_gate(uint32_t*px,size_t n,size_t cur_best){
    int den=hp_env_int("HP_PIXBIT_DEN",16);
    int maxuniq=hp_env_int("HP_PIXBIT_MAXUNIQ",1024);
    size_t maxn=(size_t)hp_env_int("HP_PIXBIT_MAXN",4000000);
    if(n>maxn||cur_best*(size_t)den>n) return 0;
    static uint32_t tab[4096]; static uint8_t used[4096];
    memset(used,0,sizeof(used));
    int uniq=0;
    for(size_t i=0;i<n;i++){
        uint32_t v=px[i];
        size_t s=(size_t)((v^(v>>18))*0x9E3779B1u)&4095;
        while(used[s]&&tab[s]!=v) s=(s+1)&4095;
        if(!used[s]){ used[s]=1; tab[s]=v;
            if(++uniq>maxuniq) return 0; }
    }
    return 1;
}
typedef struct { const uint8_t *data; size_t bitpos; size_t len; } BitRd;
HP_INLINE uint32_t bitrd(BitRd *b,int nbits){
    size_t p=b->bitpos; b->bitpos=p+(size_t)nbits;
    size_t byte=p>>3; int sh=(int)(p&7);
    if(__builtin_expect(byte+4<=b->len,1)){
        uint32_t w; memcpy(&w,b->data+byte,4);
        return (w>>sh)&((1u<<nbits)-1);
    }
    uint32_t v=0;
    for(int i=0;i<nbits;i++){
        size_t q=p+(size_t)i;
        if(q>>3<b->len&&((b->data[q>>3]>>(q&7))&1)) v|=1u<<i;
    }
    return v;
}
HP_INLINE int hyb_decode(int t, BitRd *br){
    if(g_esc_on&&g_esc_extra_mode) return esc_extra_hyb_decode(t);
    if(g_esc_on&&g_esc_stash_valid){ g_esc_stash_valid=0; return g_esc_stash_v; }
    int sp=g_hyb_split, direct=1<<sp;
    if(t<direct) return t;
    int u=t-direct, e=sp+(u>>sp), top=u&(direct-1);
    uint32_t extra = e>sp ? bitrd(br,e-sp) : 0;
    { static int _th=-1; if(__builtin_expect(_th<0,0))_th=getenv("HP_TRACE")?1:0;
      if(__builtin_expect(_th!=0,0)) fprintf(stderr,"  hyb t%d e%d extra%u nb%d\n",t,e,extra,e-sp); }
    return (int)(((uint32_t)(direct+top)<<(e-sp))|extra);
}


static void ans_stats(ASym *syms,size_t nsym,Hist *hists,const uint8_t *assign,int Kc,Extra *extras,size_t nextra){
    double bits[8]={0}; long cnt[8]={0};
    for(size_t i=0;i<nsym;i++){
        ASym *s=&syms[i];
        Hist *hh=&hists[s->small>=0?Kc+s->small:assign[s->ctx]];
        int comp = s->small<0?7:(s->small<3?0:s->small-2);
        bits[comp]+=-log2(hh->freq[s->sym]/4096.0); cnt[comp]++;
    }
    long xb=0; for(size_t i=0;i<nextra;i++) xb+=extras[i].nbits;
    const char *names[8]={"toktype","len","distcls","distval","cacheidx","?","?","residual"};
    fprintf(stderr,"STATS nsym=%zu extra_bits=%ld (%.0fB)\n",nsym,xb,xb/8.0);
    for(int i=0;i<8;i++) if(cnt[i]) fprintf(stderr,"  %-9s cnt=%7ld bits=%9.0f (%.0fB) avg=%.2f\n",names[i],cnt[i],bits[i],bits[i]/8,cnt[i]?bits[i]/cnt[i]:0);
}
/* assemble ANS payload for a given K; small hists counts pre-filled */
typedef struct { int Kc; uint8_t *assign; float *res_cost; int alpha_res;
                 float **small_cost; int *small_alpha; int nsmall; } AnsCosts;
static uint8_t *ans_build_c(ASym *syms,size_t nsym,int *res_cnt,int nctx,int alpha_res,
                          Hist *small,int nsmall,Extra *extras,size_t nextra,
                          const uint8_t *cache_stream,size_t cache_len,
                          int K,size_t *out_len,AnsCosts *costs_out){
    uint8_t *assign=NULL;
    Hist *clusters=NULL;
    int P=(nsmall==35&&g_gctx&&!g_tree)?g_gctx_mult():1;
    int R=P>1?hp_env_int("HP_GCTX_RESTARTS",4):1;
    if(R>g_gctx_restarts_cap)R=g_gctx_restarts_cap;
    if(R<1)R=1; if(R>8)R=8;
    int Kb=0; double best_score=1e300;
    g_cluster_alpha_res=P>1?alpha_res:0;
    for(int rr=0;rr<R;rr++){
        uint8_t *as=malloc(nctx);
        Hist *cl=calloc(256,sizeof(Hist));
        g_cluster_seed=P>1?rr+1:-1;
        int kb=cluster_contexts(res_cnt,K,as,cl,nctx,alpha_res*P);
        double score=0;
        if(P>1){
            long *tot=calloc((size_t)kb*P,sizeof(long));
            for(int k2=0;k2<kb;k2++) for(int p=0;p<P;p++)
                for(int j=0;j<alpha_res;j++)
                    tot[k2*P+p]+=cl[k2].counts[p*alpha_res+j];
            for(int c=0;c<nctx;c++){
                int k2=as[c]; const int *rc=&res_cnt[(size_t)c*alpha_res*P];
                for(int idx=0;idx<alpha_res*P;idx++) if(rc[idx])
                    score+=rc[idx]*-log2((cl[k2].counts[idx]+0.25)
                        /(tot[k2*P+idx/alpha_res]+0.25*alpha_res));
            }
            free(tot);
        }
        if(rr==0||score<best_score){
            if(assign){ free(assign);
                for(int i=0;i<Kb;i++) free(clusters[i].counts);
                free(clusters); }
            assign=as; clusters=cl; Kb=kb; best_score=score;
        } else {
            free(as);
            for(int i=0;i<kb;i++) free(cl[i].counts);
            free(cl);
        }
    }
    g_cluster_seed=-1;
    g_cluster_alpha_res=0;
    int Kc=Kb*P;
    int nhist=Kc+nsmall;
    Hist *hists=calloc(nhist,sizeof(Hist));
    for(int kb=0;kb<Kb;kb++) for(int p=0;p<P;p++){
        hists[kb*P+p].alpha=alpha_res;
        hists[kb*P+p].counts=clusters[kb].counts+p*alpha_res;
    }
    int shrink=(P>1)?hp_env_int("HP_GCTX_SHRINK",g_gctx_shrink):0;
    if(shrink>0) for(int kb=0;kb<Kb;kb++){
        long ptot=0; int parent[512]={0};
        for(int p=0;p<P;p++) for(int j=0;j<alpha_res;j++){
            parent[j]+=hists[kb*P+p].counts[j]; ptot+=hists[kb*P+p].counts[j]; }
        if(!ptot) continue;
        for(int p=0;p<P;p++){
            int *sc=malloc(sizeof(int)*alpha_res);
            for(int j=0;j<alpha_res;j++)
                sc[j]=hists[kb*P+p].counts[j]*64
                      +(int)((double)shrink*64.0*parent[j]/ptot);
            hists[kb*P+p].counts=sc;
        }
    }
    for(int i=0;i<nsmall;i++){ hists[Kc+i]=small[i];
        /* trim alpha to max used symbol */
        int a=small[i].alpha;
        while(a>1 && small[i].counts[a-1]==0) a--;
        hists[Kc+i].alpha=a;
    }
    for(int i=0;i<nhist;i++) hist_build_freq(&hists[i]);
    if(getenv("HP_TRACE_HIST")&&nsmall>=27)
        fprintf(stderr,"EHIST Kc=%d lennear alpha%d f47=%d f31=%d f3=%d cum47=%d cnt47=%d cnt31=%d\n",
            Kc,hists[Kc+20].alpha,hists[Kc+20].freq[47],hists[Kc+20].freq[31],
            hists[Kc+20].freq[3],hists[Kc+20].cum[47],small[20].counts[47],small[20].counts[31]);
    if(costs_out){
        costs_out->Kc=Kc; costs_out->alpha_res=alpha_res; costs_out->nsmall=nsmall;
        costs_out->assign=malloc(nctx); memcpy(costs_out->assign,assign,nctx);
        costs_out->res_cost=malloc(sizeof(float)*Kc*alpha_res);
        for(int k2=0;k2<Kc;k2++){
            long tot=0; for(int j=0;j<alpha_res;j++) tot+=hists[k2].counts[j];
            for(int j=0;j<alpha_res;j++)
                costs_out->res_cost[k2*alpha_res+j]=
                    (float)-log2((hists[k2].counts[j]+0.25)/(tot+0.25*alpha_res));
        }
        costs_out->small_cost=malloc(sizeof(float*)*(nsmall?nsmall:1));
        costs_out->small_alpha=malloc(sizeof(int)*(nsmall?nsmall:1));
        for(int i2=0;i2<nsmall;i2++){
            int a=small[i2].alpha; costs_out->small_alpha[i2]=a;
            costs_out->small_cost[i2]=malloc(sizeof(float)*a);
            long tot=0; for(int j=0;j<a;j++) tot+=small[i2].counts[j];
            for(int j=0;j<a;j++)
                costs_out->small_cost[i2][j]=
                    (float)-log2((small[i2].counts[j]+0.25)/(tot+0.25*a));
        }
    }
    if(g_esc_on&&nsmall==0&&esc_profile()->sym_warm==2){
        /* extra-only: mixer-code extra bits, fall through to normal
           rANS assembly with extras elided, wrap at return */
        g_esc_pending_stream=esc_extra_encode(syms,nsym,nctx,extras,
                                              nextra,
                                              &g_esc_pending_len);
        g_esc_pending_nsym=nsym; g_esc_pending_nctx=nctx;
        g_esc_pending_alpha=alpha_res;
        extras=NULL; nextra=0;
    } else if(g_esc_on&&nsmall==0){
        uint8_t *out=esc_ans_build(syms,nsym,nctx,alpha_res,extras,nextra,
                                   cache_stream,cache_len,out_len);
        for(int i=0;i<nhist;i++){ free(hists[i].freq); free(hists[i].cum); }
        if(shrink>0) for(int i=0;i<Kc;i++) free(hists[i].counts);
        for(int i=0;i<Kb;i++) free(clusters[i].counts);
        free(hists); free(clusters); free(assign);
        return out;
    }
    /* blob: u16 nhist, u16 Kc, per hist u8 alpha + alpha*u16 freq, assign */
    size_t blob_cap=20+nctx;
    for(int i=0;i<nhist;i++) blob_cap+=2+2*(size_t)hists[i].alpha;
    uint8_t *blob=malloc(blob_cap); size_t bp=0;
    blob[bp++]=nhist&0xFF; blob[bp++]=(nhist>>8)&0xFF;
    blob[bp++]=Kc&0xFF; blob[bp++]=(Kc>>8)&0xFF;
    blob[bp++]=(uint8_t)(g_hyb_split|(nsmall==35&&g_tree?128:0)|(nsmall==35&&g_adapter_used?64:0)|(nsmall==35?(g_gctx&7)<<3:0)); blob[bp++]=(uint8_t)(g_ctx4|(nsmall==35&&g_copy_sep?2:0)|(nsmall==35&&g_nbucket==8?4:0)|(nsmall==35&&g_tilepred?8:0)|(nsmall==35&&g_tilepred?(g_tilesz==16?16:g_tilesz==64?32:g_tilesz==8?48:0):0)|(nsmall==35&&g_tilepred&&g_tilepred_ch?64:0)|(g_palette?128:0));
    int ans_mixer=(nsmall==35&&hp_gmix()&&g_mixer_encode&&g_gctx)?1:0;
    int ans_lanes_pre=hp_lanes();
    int ans_v2=(ans_mixer||ans_lanes_pre>1)?1:0;
    blob[bp++]=(uint8_t)(ans_v2?((g_cache_bits&15)|16|((ans_lanes_pre==2?1:ans_lanes_pre==4?2:ans_lanes_pre==8?3:0)<<5)|(nsmall==35&&g_gctx_fold?128:0))
                               :(g_cache_bits|(nsmall==35&&g_gctx_fold?128:0)));
    blob[bp++]=(uint8_t)g_mtf_size;
    blob[bp++]=(uint8_t)(g_pred|(ans_mixer?128:0)); blob[bp++]=(uint8_t)g_xform;
    blob[bp++]=nctx&0xFF; blob[bp++]=(nctx>>8)&0xFF;
    for(int i=0;i<nhist;i++){
        blob[bp++]=hists[i].alpha&0xFF; blob[bp++]=(hists[i].alpha>>8)&0xFF;
        for(int j=0;j<hists[i].alpha;j++){
            blob[bp++]=hists[i].freq[j]&0xFF;
            blob[bp++]=(hists[i].freq[j]>>8)&0xFF;
        }
    }
    memcpy(blob+bp,assign,nctx); bp+=nctx;
    if(getenv("HP_TRACE_BLOB")){
        unsigned long long hh=1469598103934665603ull;
        for(size_t q=0;q<bp;q++){ hh^=blob[q]; hh*=1099511628211ull; }
        fprintf(stderr,"EBLOB bp=%zu hash=%llx nhist=%d Kc=%d alphas=",bp,hh,nhist,Kc);
        for(int i=0;i<nhist;i++) fprintf(stderr,"%d,",hists[i].alpha);
        fprintf(stderr,"\n");
    }
    size_t zcap=ZSTD_compressBound(bp);
    uint8_t *zblob=malloc(zcap);
    size_t zlen=ZSTD_compress(zblob,zcap,blob,bp,hp_env_int("HP_BLOBLEVEL",19));
    if(getenv("HP_STATS")&&K==8) ans_stats(syms,nsym,hists,assign,Kc,extras,nextra);
    size_t ans_len; uint8_t *ans=rans_encode(syms,nsym,hists,assign,Kc,P,&ans_len);
    if(ans_v2&&g_ans_last_lanes!=ans_lanes_pre){
        /* lane gate fired: rewrite blob cb byte (offset 6) + re-zstd */
        int ll=g_ans_last_lanes;
        blob[6]=(uint8_t)((g_cache_bits&15)|16|((ll==2?1:ll==4?2:ll==8?3:0)<<5)|(nsmall==35&&g_gctx_fold?128:0));
        zlen=ZSTD_compress(zblob,zcap,blob,bp,hp_env_int("HP_BLOBLEVEL",19));
    }
    if(getenv("HP_ANS_CHECK")){
        RDec rd; rans_dec_init(&rd,ans,ans_len,g_ans_last_lanes);
        for(size_t q=0;q<nsym;q++){
            Hist *hh=&hists[syms[q].small>=0?Kc+syms[q].small:(P>1?assign[syms[q].ctx]*P+syms[q].prop:assign[syms[q].ctx])];
            if(getenv("HP_TRACE_SYM")&&q<12)
                fprintf(stderr,"CSYM %zu small%d ctx%d sym%d alpha%d freq%d cum%d x%u\n",
                    q,syms[q].small,syms[q].ctx,syms[q].sym,hh->alpha,
                    hh->freq[syms[q].sym],hh->cum[syms[q].sym],rd.x[0]);
            int got=rans_dec_sym(&rd,hh);
            if(got!=syms[q].sym){
                fprintf(stderr,"ANS MISMATCH q=%zu want%d got%d small%d ctx%d alpha%d freq%d cum%d\n",
                    q,syms[q].sym,got,syms[q].small,syms[q].ctx,hh->alpha,
                    hh->freq[syms[q].sym],hh->cum[syms[q].sym]);
                break;
            }
        }
    }
    /* pack extra bits LSB-first */
    size_t total_bits=0;
    for(size_t i=0;i<nextra;i++) total_bits+=extras[i].nbits;
    size_t extra_len=(total_bits+7)/8;
    uint8_t *extra_buf=calloc(extra_len?extra_len:1,1);
    size_t bitpos=0;
    for(size_t i=0;i<nextra;i++)
        for(int b=0;b<extras[i].nbits;b++){
            if((extras[i].val>>b)&1) extra_buf[bitpos>>3]|=1<<(bitpos&7);
            bitpos++;
        }
    size_t total=20+zlen+ans_len+extra_len+cache_len;
    if(getenv("HP_TRACE_BLOB")){
        unsigned long long hh=1469598103934665603ull;
        for(size_t q=0;q<ans_len;q++){ hh^=ans[q]; hh*=1099511628211ull; }
        unsigned long long he=1469598103934665603ull;
        for(size_t q=0;q<extra_len;q++){ he^=extra_buf[q]; he*=1099511628211ull; }
        fprintf(stderr,"EANS len=%zu hash=%llx extra_len=%zu ehash=%llx total=%zu\n",ans_len,hh,extra_len,he,total);
    }
    if(getenv("HP_DEBUG")) fprintf(stderr,"  ans nhist=%d split=%d ctx4=%d nctx=%d K=%d Kc=%d blob_raw=%zu blob_z=%zu ans=%zu extra=%zu cache=%zu total=%zu\n",
        nhist,g_hyb_split,g_ctx4,nctx,K,Kc,bp,zlen,ans_len,extra_len,cache_len,total);
    uint8_t *out=malloc(total); size_t op=0;
    uint32_t lens[5]={(uint32_t)bp,(uint32_t)zlen,
                      (uint32_t)ans_len|(ans_v2?0x80000000u:0),
                      (uint32_t)extra_len,(uint32_t)cache_len};
    for(int i=0;i<5;i++){ memcpy(out+op,&lens[i],4); op+=4; }
    memcpy(out+op,zblob,zlen); op+=zlen;
    memcpy(out+op,ans,ans_len); op+=ans_len;
    memcpy(out+op,extra_buf,extra_len); op+=extra_len;
    if(cache_len) memcpy(out+op,cache_stream,cache_len);
    for(int i=0;i<nhist;i++){ free(hists[i].freq); free(hists[i].cum); }
    if(shrink>0) for(int i=0;i<Kc;i++) free(hists[i].counts);
    for(int i=0;i<Kb;i++) free(clusters[i].counts);
    free(hists); free(clusters); free(assign); free(blob); free(zblob);
    free(ans); free(extra_buf);
    if(g_esc_pending_stream){
        size_t wtotal=27+total+g_esc_pending_len;
        uint8_t*wout=malloc(wtotal); size_t op=0;
        wout[op++]='E'; wout[op++]='S'; wout[op++]='C'; wout[op++]='M';
        wout[op++]=3;
        wout[op++]=(uint8_t)g_hyb_split;
        wout[op++]=(uint8_t)(g_ctx4|(g_palette?128:0));
        wout[op++]=(uint8_t)g_cache_bits;
        wout[op++]=(uint8_t)g_mtf_size;
        wout[op++]=(uint8_t)g_pred;
        wout[op++]=(uint8_t)g_xform;
        wout[op++]=g_esc_pending_alpha&0xFF;
        wout[op++]=(g_esc_pending_alpha>>8)&0xFF;
        wout[op++]=g_esc_pending_nctx&0xFF;
        wout[op++]=(g_esc_pending_nctx>>8)&0xFF;
        uint32_t v32=(uint32_t)g_esc_pending_nsym;
        memcpy(wout+op,&v32,4); op+=4;
        v32=(uint32_t)g_esc_pending_len; memcpy(wout+op,&v32,4); op+=4;
        v32=(uint32_t)total; memcpy(wout+op,&v32,4); op+=4;
        memcpy(wout+op,out,total); op+=total;
        memcpy(wout+op,g_esc_pending_stream,g_esc_pending_len);
        free(out); free(g_esc_pending_stream);
        g_esc_pending_stream=NULL; g_esc_pending_len=0;
        *out_len=wtotal;
        return wout;
    }
    *out_len=total;
    return out;
}
static uint8_t *ans_build(ASym *syms,size_t nsym,int *res_cnt,int nctx,int alpha_res,
                          Hist *small,int nsmall,Extra *extras,size_t nextra,
                          const uint8_t *cache_stream,size_t cache_len,
                          int K,size_t *out_len){
    return ans_build_c(syms,nsym,res_cnt,nctx,alpha_res,small,nsmall,extras,nextra,
                       cache_stream,cache_len,K,out_len,NULL);
}
static uint8_t *ans_build_sweep(ASym *syms,size_t nsym,int *res_cnt,int nctx,int alpha_res,
                                Hist *small,int nsmall,Extra *extras,size_t nextra,
                                const uint8_t *cache_stream,size_t cache_len,
                                size_t *out_len,int *best_k){
    static const int Ks[]={4,6,8,10,12,16,24,32,64};
    static const int Ks_p4[]={2,3,4,6,8,12,16,24,32};
    static const int Ks_p16[]={1,2,3,4,6,8,10,12,16};
    const int *Klist=Ks;
    if(nsmall==35&&g_gctx&&!g_tree)
        Klist=g_gctx_mult()>=16?Ks_p16:Ks_p4;
    uint8_t *best=NULL; size_t best_len=0;
    int _k1=hp_env_int("HP_KSINGLE",0);
    for(int i=0;i<(_k1?1:9);i++){ int _K=_k1?_k1:Klist[i];
        size_t len;
        uint8_t *p=ans_build(syms,nsym,res_cnt,nctx,alpha_res,small,nsmall,extras,nextra,
                             cache_stream,cache_len,_K,&len);
        if(!best||len<best_len){ free(best); best=p; best_len=len; *best_k=_K; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
/* parse ANS payload (decoder side) */
typedef struct {
    Hist *hists; int nhist, Kc, nctx, lanes, mixer; uint8_t *assign;
    const uint8_t *ans; size_t ans_len;
    const uint8_t *extra; size_t extra_len;
    const uint8_t *cache; size_t cache_len;
    uint8_t *blob_raw;
} AnsPayload;
static int ans_parse(const uint8_t *data,size_t len,AnsPayload *ap){
    if(len>=4&&!memcmp(data,"ESCM",4)&&len>=27&&data[4]==3){
        uint32_t sl,il; memcpy(&sl,data+19,4); memcpy(&il,data+23,4);
        int nctx=data[13]|(data[14]<<8);
        if(27+(size_t)il+sl>len||nctx<1||nctx>8192) return 0;
        if(!ans_parse(data+27,il,ap)) return 0;
        esc_extra_arm(nctx,data+27+il,sl);
        return 1;
    }
    if(len>=4&&!memcmp(data,"ESCM",4)){
        EscHdr eh; if(!esc_ans_parse(data,len,&eh)) return 0;
        ap->nhist=1; ap->Kc=1; ap->nctx=eh.nctx; ap->lanes=1; ap->mixer=0;
        ap->hists=calloc(1,sizeof(Hist)); ap->hists[0].alpha=eh.alpha;
        ap->hists[0].freq=calloc(eh.alpha?eh.alpha:1,2);
        ap->hists[0].cum=calloc(eh.alpha+1,4);
        ap->assign=calloc(eh.nctx,1); ap->blob_raw=NULL;
        ap->ans=eh.stream; ap->ans_len=eh.stream_len;
        ap->extra=NULL; ap->extra_len=0;
        ap->cache=eh.cache; ap->cache_len=eh.cache_len;
        return 1;
    }
    if(len<20) return 0;
    uint32_t lens[5]; memcpy(lens,data,20);
    int v2=(lens[2]>>31)!=0;
    lens[2]&=0x7FFFFFFFu;
    ap->lanes=1; ap->mixer=0;
    if(20+(size_t)lens[1]+lens[2]+lens[3]+lens[4]>len) return 0;
    if(lens[0]<12) return 0;
    ap->blob_raw=malloc(lens[0]);
    if(ZSTD_isError(ZSTD_decompress(ap->blob_raw,lens[0],data+20,lens[1])))
        return 0;
    const uint8_t *b=ap->blob_raw; size_t bp=0;
    ap->nhist=b[bp]|(b[bp+1]<<8); bp+=2;
    ap->Kc=b[bp]|(b[bp+1]<<8); bp+=2;
    {int rs=b[bp++]; g_hyb_split=rs&7; g_gctx=(rs>>3)&7; g_tree=(rs>>7)&1; g_adapter=(rs>>6)&1;} {int raw=b[bp++]; g_ctx4=raw&1; g_copy_sep=(raw>>1)&1; g_nbucket=(raw&4)?8:4; g_tilepred=(raw>>3)&1; {int tc=(raw>>4)&3; g_tilesz=tc==1?16:tc==2?64:tc==3?8:32;} g_tilepred_ch=(raw>>6)&1; g_palette=(raw>>7)&1;} {int cb=b[bp++]; g_gctx_fold=(cb>>7)&1;
      if(v2){ if(!(cb&16)) return 0;
              ap->lanes=1<<((cb>>5)&3); g_cache_bits=cb&15; }
      else { if(cb&0x60) return 0; g_cache_bits=cb&31; } }
    g_mtf_size=b[bp++];
    {int pr=b[bp++]; ap->mixer=v2?(pr>>7)&1:0; g_pred=pr&127;
     if(!v2&&pr&128) return 0; }
    g_ans_mixer=ap->mixer;
    g_xform=b[bp++];
    int nctx=b[bp]|(b[bp+1]<<8); bp+=2; ap->nctx=nctx;
    if(ap->nhist<1||ap->nhist>512||ap->Kc<1||ap->Kc>ap->nhist||nctx<1
       ||g_cache_bits<1||g_cache_bits>12) return 0;
    ap->hists=calloc(ap->nhist,sizeof(Hist));
    for(int i=0;i<ap->nhist;i++){
        if(bp+2>lens[0]) return 0;
        int alpha=b[bp]|(b[bp+1]<<8); bp+=2;
        if(alpha<0||alpha>8192||bp+2*(size_t)alpha>lens[0]) return 0;
        ap->hists[i].alpha=alpha;
        ap->hists[i].freq=malloc(sizeof(uint16_t)*(alpha?alpha:1));
        ap->hists[i].cum=malloc(sizeof(int)*(alpha+1));
        ap->hists[i].cum[0]=0;
        for(int j=0;j<alpha;j++){
            ap->hists[i].freq[j]=b[bp]|(b[bp+1]<<8); bp+=2;
            ap->hists[i].cum[j+1]=ap->hists[i].cum[j]+ap->hists[i].freq[j];
        }
    }
    if(bp+(size_t)nctx>lens[0]) return 0;
    ap->assign=malloc(nctx);
    memcpy(ap->assign,b+bp,nctx);
    for(int i=0;i<nctx;i++) if(ap->assign[i]>=ap->Kc) return 0;
    /* decode2: slot tables built lazily in rans_dec_sym */
    if(getenv("HP_TRACE_BLOB")){
        unsigned long long hh=1469598103934665603ull;
        for(size_t q=0;q<lens[0];q++){ hh^=ap->blob_raw[q]; hh*=1099511628211ull; }
        fprintf(stderr,"DBLOB bp=%u hash=%llx nhist=%d Kc=%d alphas=",lens[0],hh,ap->nhist,ap->Kc);
        for(int i=0;i<ap->nhist;i++) fprintf(stderr,"%d,",ap->hists[i].alpha);
        fprintf(stderr,"\n");
    }
    if(getenv("HP_DEBUG")) fprintf(stderr,"parse nhist=%d Kc=%d split=%d ctx4=%d nctx=%d blobraw=%u\n",ap->nhist,ap->Kc,g_hyb_split,g_ctx4,nctx,lens[0]);
    const uint8_t *p=data+20+lens[1];
    ap->ans=p; ap->ans_len=lens[2]; p+=lens[2];
    ap->extra=p; ap->extra_len=lens[3]; p+=lens[3];
    ap->cache=p; ap->cache_len=lens[4];
    return 1;
}


/* ---------- v6 Mode G: DP optimal parse with true ANS costs ----------
   Token types: 0 match, 1 hash-cache, 2 literal, 3 MTF recent-color.
   Token-type contexts: prev_type x gradient bucket (decoder-known).
   Distance: 10 near classes + far coded as (dy, zigzag dx) hybrid tokens.
   Residual bucket: prev-pixel error (ch<2) / same-pixel Y error (ch>=2),
   both decoder-computable regardless of tokenization. Cache/MTF state is
   a deterministic function of the pixel sequence (updated every pixel),
   so per-position hit/index are precomputable and DP is exact given costs.
   Costs come from clustered histograms of the previous parse; iterate. */
#define G_NSMALL 35
#define G_NTOK 7
/* small hist layout: 0..19 toktype(prev*4+gb), 20 len_near, 21 len_far,
   22 distcls, 23 distdy, 24 distdx, 25 cacheidx, 26 mtfidx.
   Token types: 0 match 1 cache 2 literal 3 mtf 4 copy-predict */
#define MTF_SIZE 64
typedef struct { uint8_t type; int len,dist,cidx; } GEvent;
static _Thread_local int g_near_dists[10];
HP_INLINE int g_dist_class(int dist,int w){
    for(int i=0;i<10;i++) if(dist==g_near_dists[i]) return i;
    return 10;
}
static void g_init_near(int w){
    g_near_dists[0]=1; g_near_dists[1]=2; g_near_dists[2]=w-2; g_near_dists[3]=w-1;
    g_near_dists[4]=w; g_near_dists[5]=w+1; g_near_dists[6]=w+2;
    g_near_dists[7]=2*w-1; g_near_dists[8]=2*w; g_near_dists[9]=2*w+1;
}

typedef struct {
    int w,h; size_t n;
    uint32_t *px; int16_t *planes[NCH];
    int16_t *m;        /* n*4 zigzag residuals */
    uint16_t *ctx;     /* n*4 gradient contexts 0..728 */
    uint8_t *gb;   /* gradient bucket 0..3 */
    int16_t *cidx;     /* cache index if hit else -1 */
    int16_t *mtf;      /* mtf index if hit else -1 */
    uint16_t *cand_len; /* n*cand_stride */
    int *cand_dist;/* n*cand_stride */
    int cand_stride;
    uint16_t *dcand_len; int *dcand_dist; /* n*2 delta-match */
    float *lit_cost; /* residual bits per pixel (excl toktype) */
    int16_t *m_copy;     /* n*4slots*4ch zigzag copy residuals */
    int copy_dist[4]; /* slots 2,3 fixed 1,w; slots 0,1 per-pixel cand */
    float *copy_prefix; /* 4*(n+1) */
    int *leaf;       /* n*4 tree leaf ctx, if g_tree */
    int16_t *m_sym;      /* n*2slots*4ch symmetry residuals (LR,UD) */
    uint8_t *prop;       /* n*4 packed gctx props, if g_gctx */
    float *sym_prefix; /* 2*(n+1) */
} GPrep;

static _Thread_local int16_t *g_shared_cidx=NULL,*g_shared_mtf=NULL;
static _Thread_local uint16_t *g_shared_cl=NULL;
static _Thread_local int *g_shared_cd=NULL;
static _Thread_local int g_shared_stride=3;
static _Thread_local int16_t *g_shared_cidx11=NULL;
/* scout2: G-prep shared caches are sized by n; sample encodes must
   reset them before a different-sized encode reuses the buffers */
static void hp_g_shared_reset(void){
    free(g_shared_cidx); free(g_shared_cidx11); free(g_shared_mtf);
    free(g_shared_cl); free(g_shared_cd);
    g_shared_cidx=NULL; g_shared_cidx11=NULL; g_shared_mtf=NULL;
    g_shared_cl=NULL; g_shared_cd=NULL; g_shared_stride=3;
}

static void adapter_fit(int16_t *planes[NCH],int w,int h){
    size_t n=(size_t)w*h;
    for(int ch=0;ch<NCH;ch++){
        double A[7][7]={0}, v[7]={0};
        int16_t *pl=planes[ch];
        for(size_t i=0;i<n;i++){
            int x=(int)(i%w), y=(int)(i/w);
            double f[7];
            f[0]=x?pl[i-1]:0; f[1]=y?pl[i-w]:0;
            f[2]=(x&&y)?pl[i-w-1]:0; f[3]=(y&&x+1<w)?pl[i-w+1]:f[1];
            f[4]=y>1?pl[i-2*w]:f[1]; f[5]=x>1?pl[i-2]:f[0]; f[6]=1;
            double t=pl[i];
            for(int r=0;r<7;r++){ v[r]+=f[r]*t;
                for(int c=0;c<7;c++) A[r][c]+=f[r]*f[c]; }
        }
        for(int r=0;r<7;r++) A[r][r]+= n*0.01;
        /* gaussian elimination */
        double M[7][8];
        for(int r=0;r<7;r++){ for(int c=0;c<7;c++) M[r][c]=A[r][c]; M[r][7]=v[r]; }
        for(int c=0;c<7;c++){
            int piv=c; for(int r=c+1;r<7;r++)
                if(fabs(M[r][c])>fabs(M[piv][c])) piv=r;
            for(int k=0;k<8;k++){ double t=M[c][k];M[c][k]=M[piv][k];M[piv][k]=t; }
            for(int r=0;r<7;r++){ if(r==c) continue;
                double f=M[r][c]/M[c][c];
                for(int k=c;k<8;k++) M[r][k]-=f*M[c][k];
            }
        }
        for(int r=0;r<7;r++){
            double coef=M[r][7]/M[r][r];
            long q=lround(coef*64);
            if(r<6){ if(q>127)q=127; if(q<-128)q=-128; }
            else { if(q>32767)q=32767; if(q<-32768)q=-32768; }
            g_adapter_w[ch][r]=(int)q;
        }
    }
    g_adapter=1;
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
static size_t match_len(const uint32_t *px,size_t a,size_t b,size_t maxlen){
    size_t len=0;
    while(len+8<=maxlen){
        if(memcmp(px+a+len,px+b+len,32)) break;
        len+=8;
    }
    while(len+2<=maxlen){
        uint64_t x,y; memcpy(&x,px+a+len,8); memcpy(&y,px+b+len,8);
        if(x!=y) break;
        len+=2;
    }
    while(len<maxlen&&px[a+len]==px[b+len]) len++;
    return len;
}
static void g_prep(GPrep *g, uint32_t *px, int w, int h){
    g_matchcap=hp_env_int("HP_MATCHCAP",0);
    g_chain=hp_env_int("HP_CHAIN",-1);
    size_t n=(size_t)w*h;
    g->w=w; g->h=h; g->n=n; g->px=px;
    for(int c=0;c<NCH;c++){ g->planes[c]=malloc(n*2); }
    for(size_t i=0;i<n;i++) px_to_planes_x(px[i],g->planes,i,g_xform);
    g_adapter=0;
    if(g_fast<0) g_fast=getenv("HP_FAST")?1:0;
    if(!g_fast&&(g_adapter_want||g_tilepred_want||g_pred==17||getenv("HP_ADAPTER")))
        adapter_fit(g->planes,w,h);
    if(g_rap_want) rap_fit(g->planes,w,h);
    int shared = g_shared_cidx!=NULL;
    g->m=malloc(sizeof(int16_t)*n*4); g->ctx=malloc(sizeof(uint16_t)*n*4);
    g->gb=malloc(n);
    if(shared){ g->cidx=g_shared_cidx; g->mtf=g_shared_mtf;
                g->cand_len=g_shared_cl; g->cand_dist=g_shared_cd;
                if(g_cache_bits==11){
                    if(!g_shared_cidx11){
                        g_shared_cidx11=malloc(sizeof(int16_t)*n);
                        memset(color_cache,0,sizeof(color_cache));
                        for(size_t i=0;i<n;i++){
                            int ci=cache_idx_of(px[i]);
                            g_shared_cidx11[i]= color_cache[ci]==px[i] ? ci : -1;
                            color_cache[ci]=px[i];
                        }
                    }
                    g->cidx=g_shared_cidx11;
                }
    }
    else { g->cidx=malloc(sizeof(int16_t)*n); g->mtf=malloc(sizeof(int16_t)*n);
           g->cand_stride=g_lm?8:3;
           g->cand_len=calloc(n*g->cand_stride,sizeof(uint16_t));
           g->cand_dist=calloc(n*g->cand_stride,sizeof(int)); }
    if(shared) g->cand_stride=g_shared_stride;
    g->lit_cost=malloc(sizeof(float)*n);
    g->dcand_len=calloc(n*2,sizeof(uint16_t));
    g->dcand_dist=calloc(n*2,sizeof(int));
    g_init_near(w);
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
        for(int ch=0;ch<NCH;ch++){
            int16_t *pl=g->planes[ch];
            int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int sign,ctx=context_of(a,b,c,d,&sign);
            int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
            int res=(pl[i]-predict_at(g_pred,ch,pl,w,x,y))*sign;
            g->m[i*4+ch]=res>=0?res*2:-res*2-1;
            g->ctx[i*4+ch]=ctx;
            if(ch==1){
                int g1=abs(d-b),g2=abs(b-c),g3=abs(c-a);
                int gm=g1>g2?(g1>g3?g1:g3):(g2>g3?g2:g3);
                g->gb[i]= gm<=2?0:gm<=8?1:gm<=32?2:3;
            }
        }
    }
    g_tilepred=0;
    if(getenv("HP_TILESZ")&&!g_tilesz_lock) g_tilesz=atoi(getenv("HP_TILESZ"));
    g_tilepred_ch=(getenv("HP_TILEPRED_CH")||g_tilech_want)?1:0;
    if(g_tilepred_want||getenv("HP_TILEPRED")){
        g_tilepred=1;
        int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
        free(g_tilemap); g_tilemap=malloc((size_t)tw*th*4); g_tilemap_len=(size_t)tw*th*(g_tilepred_ch?4:1);
        /* score each pred per tile by heuristic residual cost, all channels */
        double *score=calloc((size_t)tw*th*4*64,sizeof(double));
        static _Thread_local double stab[2048]; static _Thread_local int stab_init=0;
        if(!stab_init){ stab_init=1; for(int q=0;q<2048;q++)
            stab[q]= q==0?0.3:1.0+1.2*(31-__builtin_clz((unsigned)q)); }
        int tp_n=hp_env_int("HP_TILEPRED_N",g_fast?14:15);
        if(g_wp_tile&&tp_n<17)tp_n=17;
        if(g_rap_want&&tp_n<18)tp_n=18;
        if(g_wp21_want&&tp_n<19)tp_n=19;
        if(tp_n>19)tp_n=19;
        int cand[64],ncand=0;
        double pb_pen=hp_env_int("HP_PB_PEN",0)/1000.0;
        for(int p=0;p<tp_n;p++){
            if((p==15||p==16)&&!g_wp_tile) continue;
            if(p==17&&!g_rap_want) continue;
            if(p==18&&!g_wp21_want) continue;
            cand[ncand++]=p==14?17:p==15?18:p==16?19:p==17?20:p==18?21:p;
        }
        if(g_pb_want){
            for(int k=0;k<g_pb_k;k++) cand[ncand++]=22+k;
            if(g_pb_dir) for(int d=54;d<=61;d++) cand[ncand++]=d;
        }
        for(size_t i=0;i<n;i+=g_fast?4:1){
            int x=(int)(i%w), y=(int)(i/w);
            int t=(y/TILEP)*tw+(x/TILEP);
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=g->planes[ch];
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                    d=(y&&x+1<w)?pl[i-w+1]:b;
                int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
                for(int ci=0;ci<ncand;ci++){
                    int pid=cand[ci];
                    int res=pl[i]-(pid>=22?pb_predict(pid,ch,g->planes,pl,w,h,x,y)
                                          :predict_at(pid,ch,pl,w,x,y));
                    int mm=res>=0?res*2:-res*2-1;
                    score[(t*4+(g_tilepred_ch?ch:0))*64+pid]+= (mm<2048?stab[mm]:1.0+1.2*(31-__builtin_clz((unsigned)mm)))
                        +(pid>=22?pb_pen:0);
                }
            }
        }
        for(int t=0;t<tw*th;t++){
            int nch2=g_tilepred_ch?4:1;
            for(int cc=0;cc<nch2;cc++){
                int bp=cand[0]; for(int ci=1;ci<ncand;ci++){
                    if(score[(t*4+cc)*64+cand[ci]]<score[(t*4+cc)*64+bp])
                        bp=cand[ci]; }
                g_tilemap[t*nch2+cc]=(uint8_t)bp;
            }
        }
        free(score);
        /* refill m with tile pred residuals */
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
            int tt=(y/TILEP)*tw+(x/TILEP);
            for(int ch=0;ch<NCH;ch++){
                int p=g_tilemap[g_tilepred_ch?tt*4+ch:tt];
                int16_t *pl=g->planes[ch];
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                    d=(y&&x+1<w)?pl[i-w+1]:b;
                int sign; context_of(a,b,c,d,&sign);
                int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
                int res=(pl[i]-(p>=22?pb_predict(p,ch,g->planes,pl,w,h,x,y)
                                     :predict_at(p,ch,pl,w,x,y)))*sign;
                g->m[i*4+ch]=res>=0?res*2:-res*2-1;
            }
        }
    }
    g->prop=NULL;
    if(g_gctx){
        g->prop=malloc(n*4);
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
            for(int ch=0;ch<NCH;ch++){
                #define GMAG(j) ((g->m[(j)*4+ch]+1)>>1)
                int en=y?GMAG(i-w):0;
                int ew=x?GMAG(i-1):en;
                int enw=(x&&y)?GMAG(i-w-1):en;
                int ene=(y&&x+1<w)?GMAG(i-w+1):en;
                int mx=ew; if(en>mx)mx=en; if(enw>mx)mx=enw;
                if(ene>mx)mx=ene;
                int prevres=ch?((g->m[i*4+ch-1]+1)>>1):0;
                int v=ch==0?(x?g->planes[0][i-1]:0):g->planes[ch-1][i];
                int bk0;
                if(hp_gmix()&&g_mixer_encode){
                    int16_t *pl=g->planes[ch];
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0,
                        cc=(x&&y)?pl[i-w-1]:0, d=(y&&x+1<w)?pl[i-w+1]:b;
                    int av=ch==0?(x?g->planes[0][i-1]:0):g->planes[0][i];
                    bk0=gmix_bucket(ch,mx,ew,en,prevres,
                        abs(d-b),abs(b-cc),abs(cc-a),
                        gctx_prevval_bk(ch,v,g_xform),gmix_abk(av));
                } else bk0=gctx_bk4(mx);
                g->prop[i*4+ch]=(uint8_t)(bk0
                    |(gctx_bk4(prevres)<<2)
                    |(gctx_prevval_bk(ch,v,g_xform)<<4));
                #undef GMAG
            }
        }
    }
    if(!shared){
    /* cache + MTF state (deterministic over pixel sequence) */
    memset(color_cache,0,sizeof(color_cache));
    uint32_t mtf[256]; int mtf_n=0;
    if(getenv("HP_MTFFAST")){
        /* hash set of the <=128 distinct colors in a ring buffer;
           miss = O(1) instead of 128-scan + 512B memmove */
        static _Thread_local uint32_t hkey[1024];
        static _Thread_local uint8_t hst[1024];
        memset(hst,0,sizeof(hst)); int tomb=0;
        uint32_t buf[128]; int head=0, sz=0;
        for(size_t i=0;i<n;i++){
            int ci=cache_idx_of(px[i]);
            g->cidx[i]= color_cache[ci]==px[i] ? ci : -1;
            color_cache[ci]=px[i];
            uint32_t col=px[i];
            unsigned hh=(col*0x9E3779B1u)>>22; int found=0;
            for(unsigned q=0;q<1024;q++){ unsigned sl=(hh+q)&1023;
                if(hst[sl]==0) break;
                if(hst[sl]==1&&hkey[sl]==col){ found=1; break; } }
            if(!found){
                g->mtf[i]=-1;
                if(sz==128){ uint32_t ev=buf[(head+127)&127];
                    unsigned eh=(ev*0x9E3779B1u)>>22;
                    for(unsigned q=0;q<1024;q++){ unsigned sl=(eh+q)&1023;
                        if(hst[sl]==1&&hkey[sl]==ev){ hst[sl]=2; tomb++; break; }
                        if(hst[sl]==0) break; } }
                else sz++;
                head=(head+127)&127; buf[head]=col;
                if(tomb>256){ memset(hst,0,sizeof(hst)); tomb=0;
                    for(int j=0;j<sz;j++){ uint32_t c2=buf[(head+j)&127];
                        unsigned h2=(c2*0x9E3779B1u)>>22;
                        while(hst[h2&1023]==1) h2++;
                        hst[h2&1023]=1; hkey[h2&1023]=c2; } }
                else { unsigned h2=hh;
                    while(hst[h2&1023]==1) h2++;
                    if(hst[h2&1023]==2) tomb--;
                    hst[h2&1023]=1; hkey[h2&1023]=col; }
            } else {
                int mi=-1;
                for(int j=0;j<sz;j++) if(buf[(head+j)&127]==col){ mi=j; break; }
                g->mtf[i]=mi;
                for(int j=mi;j>0;j--) buf[(head+j)&127]=buf[(head+j-1)&127];
                buf[head]=col;
            }
        }
    } else
    for(size_t i=0;i<n;i++){
        int ci=cache_idx_of(px[i]);
        g->cidx[i]= color_cache[ci]==px[i] ? ci : -1;
        color_cache[ci]=px[i];
        int mi=-1;
        for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){ mi=j; break; }
        g->mtf[i]=mi;
        if(mi>=0){ memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi); mtf[0]=px[i]; }
        else{
            int mv=mtf_n<128?mtf_n:127;
            memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);
            mtf[0]=px[i]; if(mtf_n<128)mtf_n++;
        }
    }
    if(g_lm){
    /* long-match candidates: 4px hash, full window, adaptive chain,
       up to 8 Pareto (len, dist-cost) slots; slot0=near best,
       slot1=far best score (copy-predict slots keep meaning).
       Dict distances checked explicitly. */
    int HB=n>262144?20:18;
    int32_t *head=malloc((size_t)(1<<HB)*4), *prev=malloc(n*4);
    for(int i=0;i<(1<<HB);i++) head[i]=-1;
    int chain_lim=hp_env_int("HP_LM_CHAIN",hp_tier_env()==0?(n>1048576?128:512):64);
    for(size_t i=0;i<n;i++){
        int cl[40],cd[40],nc=0;
        if(i+3<n){
            size_t maxlen=n-i; if(maxlen>8192)maxlen=8192;
            for(int k=0;k<10;k++){
                int dist=g_near_dists[k];
                if(dist<1||(size_t)dist>i) continue;
                if(px[i-dist]!=px[i]||px[i-dist+1]!=px[i+1]) continue;
                size_t len=match_len(px,i-dist,i,maxlen);
                if(len>=2&&nc<40){ cl[nc]=(int)len; cd[nc]=dist; nc++; }
            }
            for(int k=0;k<g_lm_ndict;k++){
                int dist=g_lm_dict[k];
                if(dist<1||(size_t)dist>i) continue;
                if(px[i-dist]!=px[i]||px[i-dist+1]!=px[i+1]||
                   px[i-dist+2]!=px[i+2]||px[i-dist+3]!=px[i+3]) continue;
                size_t len=match_len(px,i-dist,i,maxlen);
                if(len>=4&&nc<40){ cl[nc]=(int)len; cd[nc]=dist; nc++; }
            }
            uint32_t hh=(px[i]*0x9E3779B1u^px[i+1]*0x85EBCA6Bu^
                         px[i+2]*0xC2B2AE35u^px[i+3]*0x27D4EB2Fu)>>(32-HB);
            int best=0; for(int k=0;k<nc;k++) if(cl[k]>best)best=cl[k];
            int32_t cand=best>=512?-1:head[hh]; int steps=0;
            while(cand>=0){
                int lim=chain_lim;
                if(best>=64)lim>>=3; else if(best>=32)lim>>=2;
                else if(best>=16)lim>>=1;
                if(steps>=lim)break;
                if(px[cand]==px[i]&&px[cand+1]==px[i+1]&&
                   px[cand+2]==px[i+2]&&px[cand+3]==px[i+3]&&
                   (best>=(int)maxlen||px[cand+best]==px[i+best])){
                    size_t len=match_len(px,cand,i,maxlen);
                    if(len>=4){
                        if((int)len>best)best=(int)len;
                        if(nc<40){ cl[nc]=(int)len; cd[nc]=(int)(i-cand); nc++; }
                        if(len>=512)break;
                    }
                }
                cand=prev[cand]; steps++;
            }
            prev[i]=head[hh]; head[hh]=(int32_t)i;
        }
        /* select slots: dedupe dist (keep max len), Pareto prune,
           rank by len - distcost/4 (lit ~4b/px prior) */
        int ul[40],ud[40],nu=0; float uc[40];
        for(int a=0;a<nc;a++){
            int f=-1; for(int b=0;b<nu;b++) if(ud[b]==cd[a]){f=b;break;}
            if(f>=0){ if(cl[a]>ul[f])ul[f]=cl[a]; }
            else { ul[nu]=cl[a]; ud[nu]=cd[a]; nu++; }
        }
        float sc[40];
        for(int a=0;a<nu;a++){ uc[a]=lm_dist_cost_est(ud[a],w);
            sc[a]=ul[a]-uc[a]*0.25f; }
        int kept[40],nk=0;
        for(int a=0;a<nu;a++){
            int dom=0;
            for(int b=0;b<nu;b++) if(b!=a&&ul[b]>=ul[a]&&
                uc[b]<=uc[a]&&(ul[b]>ul[a]||uc[b]<uc[a]))
                dom=1;
            if(!dom)kept[nk++]=a;
        }
        /* sort kept by score desc (insertion, nk small) */
        for(int a=1;a<nk;a++){ int t=kept[a],b=a-1;
            while(b>=0&&sc[kept[b]]<sc[t]){kept[b+1]=kept[b];b--;}
            kept[b+1]=t; }
        int S=g->cand_stride;
        for(int s2=0;s2<S;s2++){
            g->cand_len[i*S+s2]=0; g->cand_dist[i*S+s2]=0; }
        /* slot0: best near; slot1: best far score; rest: Pareto order */
        int used[40]={0};
        int bnear=-1,bfar=-1;
        for(int a=0;a<nk;a++){ int q=kept[a];
            if(g_dist_class(ud[q],w)<10){
                if(bnear<0||ul[q]>ul[bnear])bnear=q; }
            else if(bfar<0)bfar=q; }
        int slot=0;
        if(bnear>=0){ g->cand_len[i*S]=ul[bnear];
                      g->cand_dist[i*S]=ud[bnear]; used[bnear]=1; }
        slot=1;
        if(bfar>=0){ g->cand_len[i*S+1]=ul[bfar];
                     g->cand_dist[i*S+1]=ud[bfar]; used[bfar]=1; }
        slot=2;
        for(int a=0;a<nk&&slot<S;a++){ int q=kept[a];
            if(used[q])continue;
            g->cand_len[i*S+slot]=ul[q]; g->cand_dist[i*S+slot]=ud[q];
            slot++; }
    }
    free(head); free(prev);
    /* delta matches: diff-sequence hash; px[i+k]-px[cand+k] const
       vector => copy-delta token exact after first pixel.
       Only xf1/xf2 (linear transforms): xf0 YCoCg shifts make a
       constant RGB delta non-constant in planes (fast helix FAIL). */
    if(g_xform!=0){
    int HB2=n>262144?20:18;
    int32_t *head2=malloc((size_t)(1<<HB2)*4), *prev2=malloc(n*4);
    for(int i=0;i<(1<<HB2);i++)head2[i]=-1;
    int chain2=hp_env_int("HP_LM_DCHAIN",hp_tier_env()==0?(n>1048576?64:256):32);
    #define LM_DIFFHASH(i) ((((uint32_t)(px[i+1]-px[i])*0x9E3779B1u)^ \
        ((uint32_t)(px[i+2]-px[i+1])*0x85EBCA6Bu)^ \
        ((uint32_t)(px[i+3]-px[i+2])*0xC2B2AE35u))>>(32-HB2))
    for(size_t i=0;i+3<n;i++){
        uint32_t hh=LM_DIFFHASH(i);
        int bl2[2]={0,0},bd2[2]={0,0};
        int32_t cand=head2[hh]; int steps=0;
        while(cand>=0&&steps<chain2){
            if(px[cand+1]-px[cand]==px[i+1]-px[i]&&
               px[cand+2]-px[cand+1]==px[i+2]-px[i+1]&&
               px[cand+3]-px[cand+2]==px[i+3]-px[i+2]){
                int dch[4];
                for(int ch=0;ch<4;ch++)
                    dch[ch]=(int)((px[i]>>(8*ch))&255)-
                           (int)((px[cand]>>(8*ch))&255);
                if(dch[0]||dch[1]||dch[2]||dch[3]){
                    size_t maxl=n-i; if(maxl>8192)maxl=8192;
                    size_t L=4;
                    while(L<maxl){
                        int ok=1;
                        for(int ch=0;ch<4;ch++)
                            if((int)((px[i+L]>>(8*ch))&255)-
                               (int)((px[cand+L]>>(8*ch))&255)!=dch[ch])
                                { ok=0; break; }
                        if(!ok)break;
                        L++;
                    }
                    int dist=(int)(i-cand);
                    if((int)L>bl2[0]){ bl2[1]=bl2[0];bd2[1]=bd2[0];
                                       bl2[0]=(int)L;bd2[0]=dist; }
                    else if((int)L>bl2[1]&&dist!=bd2[0]){
                        bl2[1]=(int)L;bd2[1]=dist; }
                    if(L>=256)break;
                }
            }
            cand=prev2[cand]; steps++;
        }
        prev2[i]=head2[hh]; head2[hh]=(int32_t)i;
        g->dcand_len[i*2]=bl2[0]; g->dcand_dist[i*2]=bd2[0];
        g->dcand_len[i*2+1]=bl2[1]; g->dcand_dist[i*2+1]=bd2[1];
    }
    #undef LM_DIFFHASH
    free(head2); free(prev2);
    }
    } else {
    /* match candidates: hash chains + explicit near checks */
    #define GHBITS 16
    int32_t *head=malloc((1<<GHBITS)*4), *prev=malloc(n*4);
    for(int i=0;i<(1<<GHBITS);i++) head[i]=-1;
    for(size_t i=0;i<n;i++){
        int bl[3]={0,0,0}, bd[3]={0,0,0};
        if(i+1<n){
            /* explicit near distances */
            for(int k=0;k<10;k++){
                if(g_fast&&k!=0&&k!=3&&k!=4&&k!=5) continue;
                int dist=g_near_dists[k];
                if(dist<1||(size_t)dist>i) continue;
                if(px[i-dist]!=px[i]||px[i-dist+1]!=px[i+1]) continue;
                size_t maxlen=n-i; if(maxlen>8192)maxlen=8192;
                if(g_matchcap>0&&(size_t)g_matchcap<maxlen)maxlen=g_matchcap;
                size_t len=match_len(px,i-dist,i,maxlen);
                if((int)len>bl[0]){ bl[0]=(int)len; bd[0]=dist; }
            }
            uint32_t hh=(((px[i]*0x9E3779B1u)^(px[i+1]*0x85EBCA6Bu))>>(32-GHBITS))&((1<<GHBITS)-1);
            int32_t cand=(g_fast&&bl[0]>=64)?-1:head[hh]; int steps=0;
            { int chain_lim=g_chain>=0?g_chain:(g_fast?32:256);
            while(cand>=0&&steps<chain_lim){
                size_t dist=i-(size_t)cand;
                if(dist>(size_t)1<<20) break;
                if(px[cand]==px[i]&&px[cand+1]==px[i+1]){
                    size_t maxlen=n-i; if(maxlen>8192)maxlen=8192;
                    if(g_matchcap>0&&(size_t)g_matchcap<maxlen)maxlen=g_matchcap;
                    size_t len=match_len(px,cand,i,maxlen);
                    int slot = g_dist_class((int)dist,w)<10?0:1;
                    if(slot==0){ if((int)len>bl[0]){ bl[0]=(int)len; bd[0]=(int)dist; } }
                    else if((int)len>bl[1]){ bl[2]=bl[1]; bd[2]=bd[1];
                        bl[1]=(int)len; bd[1]=(int)dist; }
                    else if((int)len>bl[2]&&(int)dist!=bd[1]){
                        bl[2]=(int)len; bd[2]=(int)dist; }
                    if(len>=128) break;
                }
                cand=prev[cand]; steps++;
            } }
            prev[i]=head[hh]; head[hh]=(int32_t)i;
        }
        g->cand_len[i*3]=bl[0]; g->cand_dist[i*3]=bd[0];
        g->cand_len[i*3+1]=bl[1]; g->cand_dist[i*3+1]=bd[1];
        g->cand_len[i*3+2]=bl[2]; g->cand_dist[i*3+2]=bd[2];
    }
    free(head); free(prev);
    } /* end non-lm candidates */
    g_shared_cidx=g->cidx; g_shared_mtf=g->mtf;
    g_shared_cl=g->cand_len; g_shared_cd=g->cand_dist;
    g_shared_stride=g->cand_stride;
    }
    g->m_sym=malloc(sizeof(int16_t)*n*8);
    g->sym_prefix=malloc(sizeof(float)*2*(n+1));
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
        size_t src[2]={(size_t)y*w+(w-1-x),(size_t)(h-1-y)*w+x};
        for(int k=0;k<2;k++) for(int ch=0;ch<NCH;ch++){
            int res=g->planes[ch][i]-g->planes[ch][src[k]];
            g->m_sym[(i*2+k)*4+ch]=res>=0?res*2:-res*2-1;
        }
    }
    g->copy_dist[2]=1; g->copy_dist[3]=w;
    if(g_allow_copy){ g->m_copy=malloc(sizeof(int16_t)*n*16);
        g->copy_prefix=malloc(sizeof(float)*4*(n+1)); }
    else { g->m_copy=NULL; g->copy_prefix=NULL; }
    if(g_allow_copy) for(size_t i=0;i<n;i++){
        for(int k=0;k<4;k++){
            int dist=k<2?g->cand_dist[i*g->cand_stride+k]:g->copy_dist[k];
            for(int ch=0;ch<NCH;ch++){
                int pred=(dist>0&&(size_t)dist<=i)?g->planes[ch][i-dist]:0;
                int res=g->planes[ch][i]-pred;
                g->m_copy[(i*4+k)*4+ch]=res>=0?res*2:-res*2-1;
            }
        }
    }
}
/* ---------- MA-style learned context tree ----------
   Per-image decision tree over neighborhood properties; leaf = entropy
   context for literal residuals (replaces gradient ctx x bucket).
   Properties (decoder-computable): ch, q1,q2,q3 (sign-canonical gradient
   quantizers), err bucket, gradient bucket, predictor id, alpha bucket.
   Greedy splits by residual-token entropy gain minus penalty; tree is
   serialized into the cache stream and counted in file size. */
#define TREE_NPROP 11
typedef struct { int prop, thresh, left, right, ctx; } TreeNode;
static _Thread_local TreeNode *g_tnodes=NULL; static _Thread_local int g_ntnode=0;
static _Thread_local uint8_t *g_tree_ser=NULL; static _Thread_local size_t g_tree_ser_len=0;

static void tree_props_enc(GPrep *g,size_t i,int ch,int out[TREE_NPROP]){
    int ctx=g->ctx[i*4+ch];
    int bucket = ch<2 ? err_bucket_g(i?g->m[(i-1)*4+ch]/2:0)
                      : err_bucket_g(g->m[i*4+1]/2);
    int x=(int)(i%g->w), y=(int)(i/g->w);
    int predid=g_pred;
    if(g_tilepred){
        int tw=(g->w+TILEP-1)/TILEP;
        int tt=(y/TILEP)*tw+(x/TILEP);
        predid=g_tilemap[g_tilepred_ch?tt*4+ch:tt];
    }
    int ab = ch==0 ? ((x?g->planes[0][i-1]:0)>>6) : (g->planes[0][i]>>6);
    out[0]=ch; out[1]=ctx/81; out[2]=(ctx/9)%9; out[3]=ctx%9;
    out[4]=bucket; out[5]=g->gb[i]; out[6]=predid; out[7]=ab&3;
    int packed=g->prop?g->prop[i*4+ch]:0;
    out[8]=packed&3; out[9]=(packed>>2)&3; out[10]=(packed>>4)&3;
}
static double tree_entropy(const int *cnt,long tot,double nb_sum){
    if(!tot) return 0;
    double e=nb_sum;
    for(int t=0;t<36;t++) if(cnt[t])
        e -= cnt[t]*log2((double)cnt[t]/tot);
    return e;
}
typedef struct { int *idx; int n; int cnt[36]; double nb; double ent;
                 int best_prop,best_thresh; double best_gain; } TLeaf;
static void tree_eval_leaf(GPrep *g,uint8_t *props,uint8_t *tok,uint8_t *nbb,
                           TLeaf *lf){
    memset(lf->cnt,0,sizeof(lf->cnt)); lf->nb=0;
    for(int s2=0;s2<lf->n;s2++){
        int id=lf->idx[s2]; lf->cnt[tok[id]]++; lf->nb+=nbb[id];
    }
    lf->ent=tree_entropy(lf->cnt,lf->n,lf->nb);
    lf->best_gain=0; lf->best_prop=-1;
    /* prop value ranges */
    static const int pmax[TREE_NPROP]={4,9,9,9,8,4,17,4,4,4,4};
    for(int p=0;p<TREE_NPROP;p++){
        if(p>=8&&!g_gctx_has(p-8)) continue;
        /* cumulative counts per value */
        int vc[17][36]; long vt[17]; double vnb[17];
        memset(vc,0,sizeof(vc)); memset(vt,0,sizeof(vt)); memset(vnb,0,sizeof(vnb));
        for(int s2=0;s2<lf->n;s2++){
            int id=lf->idx[s2]; int v=props[(size_t)id*TREE_NPROP+p];
            if(v>=pmax[p]) v=pmax[p]-1;
            vc[v][tok[id]]++; vt[v]++; vnb[v]+=nbb[id];
        }
        int lc[36]={0}; long lt=0; double lnb=0;
        for(int th=0;th<pmax[p]-1;th++){
            for(int t=0;t<36;t++) lc[t]+=vc[th][t];
            lt+=vt[th]; lnb+=vnb[th];
            if(!lt||lt==lf->n) continue;
            int rc[36]; for(int t=0;t<36;t++) rc[t]=lf->cnt[t]-lc[t];
            double gain=lf->ent - tree_entropy(lc,lt,lnb)
                        - tree_entropy(rc,lf->n-lt,lf->nb-lnb);
            if(gain>lf->best_gain){ lf->best_gain=gain;
                lf->best_prop=p; lf->best_thresh=th; }
        }
    }
}
static void g_tree_learn(GPrep *g){
    size_t ns=g->n*4;
    uint8_t *props=malloc(ns*TREE_NPROP);
    uint8_t *tok=malloc(ns); uint8_t *nbb=malloc(ns);
    for(size_t i=0;i<g->n;i++) for(int ch=0;ch<NCH;ch++){
        size_t id=i*4+ch; int pr[TREE_NPROP];
        tree_props_enc(g,i,ch,pr);
        for(int p=0;p<TREE_NPROP;p++) props[id*TREE_NPROP+p]=(uint8_t)pr[p];
        uint32_t ex; int nb; int t=hyb_token(g->m[id],&ex,&nb);
        tok[id]=(uint8_t)t; nbb[id]=(uint8_t)nb;
    }
    int maxleaf=getenv("HP_LEAVES")?atoi(getenv("HP_LEAVES")):256;
    double penalty=getenv("HP_TREEPEN")?atof(getenv("HP_TREEPEN")):1000.0;
    int cap=2*maxleaf;
    TLeaf *leaves=malloc(sizeof(TLeaf)*cap);
    int *node_of=malloc(sizeof(int)*cap);
    /* tree nodes built alongside: node index per leaf slot */
    free(g_tnodes); g_tnodes=malloc(sizeof(TreeNode)*cap); g_ntnode=1;
    g_tnodes[0].prop=-1; g_tnodes[0].ctx=0;
    int nleaf=1;
    leaves[0].idx=malloc(sizeof(int)*ns); leaves[0].n=(int)ns;
    for(size_t s2=0;s2<ns;s2++) leaves[0].idx[s2]=(int)s2;
    node_of[0]=0;
    tree_eval_leaf(g,props,tok,nbb,&leaves[0]);
    while(nleaf<maxleaf){
        int bi=-1; double bg=penalty;
        for(int i=0;i<nleaf;i++)
            if(leaves[i].best_gain>bg){ bg=leaves[i].best_gain; bi=i; }
        if(bi<0) break;
        TLeaf *lf=&leaves[bi];
        int p=lf->best_prop, th=lf->best_thresh;
        int *lidx=malloc(sizeof(int)*lf->n), *ridx=malloc(sizeof(int)*lf->n);
        int ln=0,rn=0;
        for(int s2=0;s2<lf->n;s2++){
            int id=lf->idx[s2];
            if(props[(size_t)id*TREE_NPROP+p]<=th) lidx[ln++]=id;
            else ridx[rn++]=id;
        }
        int node=node_of[bi];
        int lnode=g_ntnode++, rnode=g_ntnode++;
        g_tnodes[node].prop=p; g_tnodes[node].thresh=th;
        g_tnodes[node].left=lnode; g_tnodes[node].right=rnode;
        g_tnodes[lnode].prop=-1; g_tnodes[rnode].prop=-1;
        free(lf->idx);
        lf->idx=lidx; lf->n=ln; node_of[bi]=lnode;
        leaves[nleaf].idx=ridx; leaves[nleaf].n=rn; node_of[nleaf]=rnode;
        tree_eval_leaf(g,props,tok,nbb,&leaves[bi]);
        tree_eval_leaf(g,props,tok,nbb,&leaves[nleaf]);
        nleaf++;
    }
    /* assign ctx ids to leaf nodes, fill g->leaf */
    g->leaf=malloc(sizeof(int)*ns);
    g_nleaf=nleaf;
    for(int i=0;i<nleaf;i++){
        g_tnodes[node_of[i]].ctx=i;
        for(int s2=0;s2<leaves[i].n;s2++) g->leaf[leaves[i].idx[s2]]=i;
        free(leaves[i].idx);
    }
    free(leaves); free(node_of); free(props); free(tok); free(nbb);
    /* serialize: u16 nnodes, per node prop i8,thresh u8,left u16,right u16,ctx u16 */
    free(g_tree_ser);
    g_tree_ser=malloc(2+(size_t)g_ntnode*8);
    g_tree_ser[0]=g_ntnode&0xFF; g_tree_ser[1]=(g_ntnode>>8)&0xFF;
    for(int i=0;i<g_ntnode;i++){
        uint8_t *q=g_tree_ser+2+(size_t)i*8;
        q[0]=(uint8_t)(int8_t)g_tnodes[i].prop; q[1]=(uint8_t)g_tnodes[i].thresh;
        q[2]=g_tnodes[i].left&0xFF; q[3]=(g_tnodes[i].left>>8)&0xFF;
        q[4]=g_tnodes[i].right&0xFF; q[5]=(g_tnodes[i].right>>8)&0xFF;
        q[6]=g_tnodes[i].ctx&0xFF; q[7]=(g_tnodes[i].ctx>>8)&0xFF;
    }
    g_tree_ser_len=2+(size_t)g_ntnode*8;
    if(getenv("HP_DEBUG"))
        fprintf(stderr,"  tree leaves=%d nodes=%d ser=%zu\n",g_nleaf,g_ntnode,g_tree_ser_len);
}
static int tree_leaf_dec(const uint8_t *ser,int pr[TREE_NPROP]){
    int nn=ser[0]|(ser[1]<<8);
    int node=0;
    for(int step=0;step<=nn;step++){
        if(node<0||node>=nn) return -1;
        const uint8_t *q=ser+2+(size_t)node*8;
        int prop=(int8_t)q[0];
        if(prop<0) return q[6]|(q[7]<<8);
        if(prop>=TREE_NPROP) return -1;
        node = pr[prop]<=q[1] ? (q[2]|(q[3]<<8)) : (q[4]|(q[5]<<8));
    }
    return -1;
}
static int g_ctxe(GPrep *g,size_t i,int ch){
    if(g_tree) return g->leaf[i*4+ch];
    int bucket = ch<2 ? err_bucket_g(i?g->m[(i-1)*4+ch]/2:0)
                      : err_bucket_g(g->m[i*4+1]/2);
    return gctx_combine(ch,g->ctx[i*4+ch],bucket,
                        g->prop?g->prop[i*4+ch]:0);
}

/* re-choose tile predictors using real ANS residual costs */
static void g_tile_rechoose(GPrep *g, AnsCosts *ac){
    int w=g->w,h=g->h; size_t n=g->n;
    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    double *score=calloc((size_t)tw*th*17,sizeof(double));
    for(size_t i=0;i<n;i++){
        int x=(int)(i%w), y=(int)(i/w);
        int t=(y/TILEP)*tw+(x/TILEP);
        for(int ch=0;ch<NCH;ch++){
            int16_t *pl=g->planes[ch];
            int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int sign; context_of(a,b,c,d,&sign);
            int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
            int ctxe=g_ctxe(g,i,ch);
            float *rc=&ac->res_cost[ac->assign[ctxe]*ac->alpha_res];
            for(int p=0;p<14;p++){
                int res=(pl[i]-predict_at(p,ch,pl,w,x,y))*sign;
                int mm=res>=0?res*2:-res*2-1;
                uint32_t ex; int nb; int t2=hyb_token(mm,&ex,&nb);
                score[t*17+p]+=rc[t2]+nb;
            }
        }
    }
    for(int t=0;t<tw*th;t++){
        int bp=0; for(int p=1;p<14;p++) if(score[t*17+p]<score[t*17+bp]) bp=p;
        g_tilemap[t]=(uint8_t)bp;
    }
    free(score);
    for(size_t i=0;i<n;i++){
        int x=(int)(i%w), y=(int)(i/w);
        int p=g_tilemap[(y/TILEP)*tw+(x/TILEP)];
        for(int ch=0;ch<NCH;ch++){
            int16_t *pl=g->planes[ch];
            int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                d=(y&&x+1<w)?pl[i-w+1]:b;
            int sign; context_of(a,b,c,d,&sign);
            int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
            int res=(pl[i]-predict_at(p,ch,pl,w,x,y))*sign;
            g->m[i*4+ch]=res>=0?res*2:-res*2-1;
        }
    }
}
/* build ANS payload from G events; optionally extract costs */
static uint8_t *g_build(GPrep *g,GEvent *ev,size_t nev,int K,size_t *out_len,AnsCosts *costs){
    int alpha_res=hyb_alpha_for(9);
    int nctx=g_tree?g_nleaf:g_gctx_base_nctx()*(g_copy_sep?2:1);
    ASym *syms=malloc(sizeof(ASym)*(g->n*6+16)); size_t nsym=0;
    Extra *extras=malloc(sizeof(Extra)*(g->n*5+16)); size_t nextra=0;
    int P=g_gctx_p();
    int *res_cnt=calloc((size_t)nctx*P*alpha_res,sizeof(int));
    Hist small[G_NSMALL]; memset(small,0,sizeof(small));
    int alphas[G_NSMALL];
    for(int i=0;i<28;i++) alphas[i]=G_NTOK;
    alphas[28]=hyb_alpha_for(13); alphas[29]=hyb_alpha_for(13);
    alphas[30]=11; alphas[31]=hyb_alpha_for(16); alphas[32]=hyb_alpha_for(16);
    alphas[33]=1<<g_cache_bits; alphas[34]=g_mtf_size;
    for(int i=0;i<G_NSMALL;i++){ small[i].alpha=alphas[i];
        small[i].counts=calloc(alphas[i],sizeof(int)); }
    int pt=2; size_t pos=0;
    for(size_t e2=0;e2<nev;e2++){
        { static int _tr=-1; if(_tr<0)_tr=getenv("HP_TRACE")?1:0;
          if(_tr&&e2<400) fprintf(stderr,"ENC %zu pos%zu type%d len%d dist%d cidx%d\n",e2,pos,ev[e2].type,ev[e2].len,ev[e2].dist,ev[e2].cidx); }
        GEvent *E=&ev[e2];
        int tctx=pt*4+g->gb[pos];
        syms[nsym].sym=E->type; syms[nsym].small=tctx; syms[nsym].ctx=0; nsym++;
        small[tctx].counts[E->type]++;
        if(E->type==0){
            uint32_t ex; int nb;
            int cls=g_dist_class(E->dist,g->w);
            syms[nsym].sym=cls; syms[nsym].small=30; nsym++;
            small[30].counts[cls]++;
            int t=hyb_token(E->len-1,&ex,&nb);
            int lh=cls<10?28:29;
            syms[nsym].sym=t; syms[nsym].small=lh; nsym++;
            small[lh].counts[t]++;
            if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            if(cls==10){
                int dy=E->dist/g->w, dx=E->dist%g->w;
                if(dx>g->w/2){ dx-=g->w; dy+=1; }
                t=hyb_token(dy,&ex,&nb);
                syms[nsym].sym=t; syms[nsym].small=31; nsym++;
                small[31].counts[t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                int zz=dx>=0?dx*2:-dx*2-1;
                t=hyb_token(zz,&ex,&nb);
                syms[nsym].sym=t; syms[nsym].small=32; nsym++;
                small[32].counts[t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            }
            pos+=E->len;
        } else if(E->type==1){
            syms[nsym].sym=E->cidx; syms[nsym].small=33; nsym++;
            small[33].counts[E->cidx]++;
            pos++;
        } else if(E->type==3){
            syms[nsym].sym=E->cidx; syms[nsym].small=34; nsym++;
            small[34].counts[E->cidx]++;
            pos++;
        } else if(E->type==4){
            uint32_t ex; int nb;
            int cls=g_dist_class(E->dist,g->w);
            syms[nsym].sym=cls; syms[nsym].small=30; nsym++;
            small[30].counts[cls]++;
            int t=hyb_token(E->len-1,&ex,&nb);
            int lh=cls<10?28:29;
            syms[nsym].sym=t; syms[nsym].small=lh; nsym++;
            small[lh].counts[t]++;
            if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            if(cls==10){
                int dy=E->dist/g->w, dx=E->dist%g->w;
                if(dx>g->w/2){ dx-=g->w; dy+=1; }
                t=hyb_token(dy,&ex,&nb);
                syms[nsym].sym=t; syms[nsym].small=31; nsym++;
                small[31].counts[t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                int zz=dx>=0?dx*2:-dx*2-1;
                t=hyb_token(zz,&ex,&nb);
                syms[nsym].sym=t; syms[nsym].small=32; nsym++;
                small[32].counts[t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            }
            for(int k=0;k<E->len;k++){
                for(int ch=0;ch<NCH;ch++){
                    int res=g->planes[ch][pos+k]-g->planes[ch][pos+k-E->dist];
                    int mm=res>=0?res*2:-res*2-1;
                    int tt=hyb_token(mm,&ex,&nb);
                    int ctxe=g_ctxe(g,pos+k,ch)+(g_copy_sep?g_gctx_base_nctx():0);
                    int prp=(P>1&&g->prop)?gctx_propcombo(g->prop[(pos+k)*4+ch]):0;
                    syms[nsym].sym=tt; syms[nsym].small=-1; syms[nsym].ctx=ctxe; syms[nsym].prop=(int8_t)prp; nsym++;
                    res_cnt[(ctxe*P+prp)*alpha_res+tt]++;
                    if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                }
            }
            pos+=E->len;
        } else if(E->type==5||E->type==6){
            uint32_t ex; int nb;
            int t=hyb_token(E->len-1,&ex,&nb);
            syms[nsym].sym=t; syms[nsym].small=28; nsym++;
            small[28].counts[t]++;
            if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            int k=E->type-5;
            for(int j=0;j<E->len;j++) for(int ch=0;ch<NCH;ch++){
                int mm=g->m_sym[((pos+j)*2+k)*4+ch];
                int tt=hyb_token(mm,&ex,&nb);
                int ctxe=g_ctxe(g,pos+j,ch);
                int prp=(P>1&&g->prop)?gctx_propcombo(g->prop[(pos+j)*4+ch]):0;
                syms[nsym].sym=tt; syms[nsym].small=-1; syms[nsym].ctx=ctxe; syms[nsym].prop=(int8_t)prp; nsym++;
                res_cnt[(ctxe*P+prp)*alpha_res+tt]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            }
            pos+=E->len;
        } else {
            for(int ch=0;ch<NCH;ch++){
                uint32_t ex; int nb;
                int t=hyb_token(g->m[pos*4+ch],&ex,&nb);
                int ctxe=g_ctxe(g,pos,ch);
                int prp=(P>1&&g->prop)?gctx_propcombo(g->prop[pos*4+ch]):0;
                syms[nsym].sym=t; syms[nsym].small=-1; syms[nsym].ctx=ctxe; syms[nsym].prop=(int8_t)prp; nsym++;
                res_cnt[(ctxe*P+prp)*alpha_res+t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            }
            pos++;
        }
        pt=E->type;
    }
    if(getenv("HP_TRACE_SYM")) for(size_t q=0;q<nsym&&q<24;q++)
        fprintf(stderr,"ESYM %zu small%d ctx%d sym%d\n",q,syms[q].small,syms[q].ctx,syms[q].sym);
    uint8_t *out;
    static _Thread_local uint8_t *csbuf=NULL;
    const uint8_t *cs=NULL; size_t cslen=0;
    {
        g_adapter_used=0;
        if(g_adapter){
            if(g_pred==17) g_adapter_used=1;
            else if(g_tilepred) for(size_t q=0;q<g_tilemap_len;q++)
                if(g_tilemap[q]==17){ g_adapter_used=1; break; }
        }
        size_t need=(g_tree?g_tree_ser_len:0)+(g_tilepred?g_tilemap_len:0)
                   +(g_adapter_used?32:0);
        if(need){
            csbuf=realloc(csbuf,need); size_t op=0;
            if(g_tree){ memcpy(csbuf+op,g_tree_ser,g_tree_ser_len); op+=g_tree_ser_len; }
            if(g_tilepred){ memcpy(csbuf+op,g_tilemap,g_tilemap_len); op+=g_tilemap_len; }
            if(g_adapter_used){
                for(int ch=0;ch<4;ch++){
                    for(int r=0;r<6;r++) csbuf[op++]=(uint8_t)(int8_t)g_adapter_w[ch][r];
                    csbuf[op++]=g_adapter_w[ch][6]&0xFF;
                    csbuf[op++]=(g_adapter_w[ch][6]>>8)&0xFF;
                }
            }
            cs=csbuf; cslen=op;
        }
    }
    if(K>0&&g_gctx&&g_gctx_k>0) K=g_gctx_k;
    if(K>0) out=ans_build_c(syms,nsym,res_cnt,nctx,alpha_res,small,G_NSMALL,
                            extras,nextra,cs,cslen,K,out_len,costs);
    else { int bk; out=ans_build_sweep(syms,nsym,res_cnt,nctx,alpha_res,small,
                            G_NSMALL,extras,nextra,cs,cslen,out_len,&bk);
           if(getenv("HP_DEBUG")) fprintf(stderr,"  G best K=%d\n",bk); }
    for(int i=0;i<G_NSMALL;i++) free(small[i].counts);
    free(syms); free(extras); free(res_cnt);
    return out;
}
/* cost tables for DP, from AnsCosts (or heuristic if NULL) */
typedef struct {
    float tok[28][7];
    float *len_near,*len_far,*distcls,*distdy,*distdx,*cacheidx,*mtfidx;
    int a_len,a_dy,a_dx;
} GCosts;
static float hyb_cost(float *tab,int alpha,int v){
    uint32_t ex; int nb; int t=hyb_token(v,&ex,&nb);
    if(t>=alpha) t=alpha-1;
    return tab[t]+nb;
}
static void g_costs_from(GPrep *g,AnsCosts *ac,GCosts *gc){
    memset(gc,0,sizeof(*gc));
    if(!ac){
        for(int i=0;i<28;i++){ gc->tok[i][0]=2; gc->tok[i][1]=3;
                               gc->tok[i][2]=1.5f; gc->tok[i][3]=3; gc->tok[i][4]=3;
                               gc->tok[i][5]=3; gc->tok[i][6]=3; }
        static _Thread_local float dummy[4096];
        for(int i=0;i<4096;i++) dummy[i]=4;
        gc->len_near=gc->len_far=gc->distdy=gc->distdx=dummy;
        gc->a_len=gc->a_dy=gc->a_dx=4096;
        static _Thread_local float dc[11]; for(int i=0;i<11;i++)dc[i]=i<10?3:4;
        gc->distcls=dc;
        static _Thread_local float ci[CACHE_SIZE]; for(int i=0;i<CACHE_SIZE;i++)ci[i]=9;
        gc->cacheidx=ci;
        static _Thread_local float mi[256]; for(int i=0;i<256;i++)mi[i]=2+0.08f*i;
        gc->mtfidx=mi;
        for(size_t i=0;i<g->n;i++){
            float c=0;
            for(int ch=0;ch<NCH;ch++){ int m=g->m[i*4+ch];
                c+= m==0?0.3f:1.0f+1.2f*(31-__builtin_clz((unsigned)m)); }
            g->lit_cost[i]=c;
        }
        for(int k=0;k<(g_allow_copy?4:0);k++){
            float run=0; g->copy_prefix[k*(g->n+1)]=0;
            for(size_t i=0;i<g->n;i++){
                float c=0;
                for(int ch=0;ch<NCH;ch++){ int m=g->m_copy[(i*4+k)*4+ch];
                    c+= m==0?0.3f:1.0f+1.2f*(31-__builtin_clz((unsigned)m)); }
                run+=c; g->copy_prefix[k*(g->n+1)+i+1]=run;
            }
        }
        for(int k=0;k<2;k++){
            float run=0; g->sym_prefix[k*(g->n+1)]=0;
            for(size_t i=0;i<g->n;i++){
                float c=0;
                for(int ch=0;ch<NCH;ch++){ int m=g->m_sym[(i*2+k)*4+ch];
                    c+= m==0?0.3f:1.0f+1.2f*(31-__builtin_clz((unsigned)m)); }
                run+=c; g->sym_prefix[k*(g->n+1)+i+1]=run;
            }
        }
        return;
    }
    for(int i=0;i<28;i++) for(int t=0;t<7;t++) gc->tok[i][t]=ac->small_cost[i][t];
    gc->len_near=ac->small_cost[28]; gc->len_far=ac->small_cost[29];
    gc->a_len=ac->small_alpha[28];
    gc->distcls=ac->small_cost[30];
    gc->distdy=ac->small_cost[31]; gc->a_dy=ac->small_alpha[31];
    gc->distdx=ac->small_cost[32]; gc->a_dx=ac->small_alpha[32];
    gc->cacheidx=ac->small_cost[33];
    gc->mtfidx=ac->small_cost[34];
    int tok_tab[2048], nb_tab[2048];
    for(int q=0;q<2048;q++){ uint32_t ex; hyb_token(q,&ex,&nb_tab[q]);
        tok_tab[q]=hyb_token(q,&ex,&nb_tab[q]); }
    for(size_t i=0;i<g->n;i++){
        float c=0;
        for(int ch=0;ch<NCH;ch++){
            int ctxe=g_ctxe(g,i,ch);
            int mm=g->m[i*4+ch];
            int t,nb;
            if(mm<2048){ t=tok_tab[mm]; nb=nb_tab[mm]; }
            else { uint32_t ex; t=hyb_token(mm,&ex,&nb); }
            c+=ac->res_cost[(ac->assign[ctxe]*g_gctx_p()+((g_gctx_p()>1&&g->prop)?gctx_propcombo(g->prop[i*4+ch]):0))*ac->alpha_res+t]+nb;
        }
        g->lit_cost[i]=c;
    }
    for(int k=0;k<(g_allow_copy?4:0);k++){
        float run=0; g->copy_prefix[k*(g->n+1)]=0;
        for(size_t i=0;i<g->n;i++){
            float c=0;
            for(int ch=0;ch<NCH;ch++){
                int ctxe=g_ctxe(g,i,ch);
                uint32_t ex; int nb;
                int t=hyb_token(g->m_copy[(i*4+k)*4+ch],&ex,&nb);
                ctxe+=g_copy_sep?g_gctx_base_nctx():0;
                c+=ac->res_cost[(ac->assign[ctxe]*g_gctx_p()+((g_gctx_p()>1&&g->prop)?gctx_propcombo(g->prop[i*4+ch]):0))*ac->alpha_res+t]+nb;
            }
            run+=c; g->copy_prefix[k*(g->n+1)+i+1]=run;
        }
    }
    for(int k=0;k<2;k++){
        float run=0; g->sym_prefix[k*(g->n+1)]=0;
        for(size_t i=0;i<g->n;i++){
            float c=0;
            for(int ch=0;ch<NCH;ch++){
                int ctxe=g_ctxe(g,i,ch);
                uint32_t ex; int nb;
                int t=hyb_token(g->m_sym[(i*2+k)*4+ch],&ex,&nb);
                c+=ac->res_cost[(ac->assign[ctxe]*g_gctx_p()+((g_gctx_p()>1&&g->prop)?gctx_propcombo(g->prop[i*4+ch]):0))*ac->alpha_res+t]+nb;
            }
            run+=c; g->sym_prefix[k*(g->n+1)+i+1]=run;
        }
    }
}
static float g_dist_cost(GCosts *gc,int dist,int w){
    if(g_lm&&lm_dict_idx(dist)>=0) return 6.0f;
    int cls=g_dist_class(dist,w);
    float c=gc->distcls[cls];
    if(cls==10){
        int dy=dist/w, dx=dist%w;
        if(dx>w/2){ dx-=w; dy+=1; }
        int zz=dx>=0?dx*2:-dx*2-1;
        c+=hyb_cost(gc->distdy,gc->a_dy,dy)+hyb_cost(gc->distdx,gc->a_dx,zz);
    }
    return c;
}
/* DP optimal parse; returns events */
static GEvent *g_parse(GPrep *g,GCosts *gc,size_t *nev_out){
    size_t n=g->n;
    /* dp only reaches 8192 ahead (max match) -> ring, not (n+1)*7 */
    #define DPRING 16384
    float *dp=malloc(sizeof(float)*DPRING*7);
    int32_t *choice=malloc(sizeof(int32_t)*n*7); /* type | len<<3 | cand<<24 */
    for(int p=0;p<7;p++) dp[(n&(DPRING-1))*7+p]=0;
    static _Thread_local float lenc_near[8193], lenc_far[8193];
    for(int L=1;L<=8192;L++){ lenc_near[L]=hyb_cost(gc->len_near,gc->a_len,L-1);
                              lenc_far[L]=hyb_cost(gc->len_far,gc->a_len,L-1); }
    int symprune=hp_env_int("HP_SYMPRUNE",0), matchstep=hp_env_int("HP_MATCHSTEP",0);
    int px_=(int)((n-1)%(size_t)g->w), py_=(int)((n-1)/(size_t)g->w);
    for(size_t ii=n;ii-- >0;){
        int curx=px_, cury=py_;
        if(--px_<0){ px_=g->w-1; py_--; }
        int gb=g->gb[ii];
        /* best transition per token type, excluding toktype cost */
        float tc[7]; int32_t tbc[7];
        tc[2]=g->lit_cost[ii]+dp[((ii+1)&(DPRING-1))*7+2]; tbc[2]=2;
        tc[1]=1e30f; tbc[1]=1;
        if(g->cidx[ii]>=0) tc[1]=gc->cacheidx[g->cidx[ii]]+dp[((ii+1)&(DPRING-1))*7+1];
        tc[3]=1e30f; tbc[3]=3;
        if(g->mtf[ii]>=0&&g->mtf[ii]<g_mtf_size)
            tc[3]=gc->mtfidx[g->mtf[ii]]+dp[((ii+1)&(DPRING-1))*7+3];
        tc[0]=1e30f; tbc[0]=0;
        for(int k=0;k<g->cand_stride;k++){
            int ml=g->cand_len[ii*g->cand_stride+k],
                dist=g->cand_dist[ii*g->cand_stride+k];
            if(ml<2) continue;
            int cls=g_dist_class(dist,g->w);
            float base=g_dist_cost(gc,dist,g->w)+(g_lm?g_lm_match_pen:0);
            float *ltab=cls<10?gc->len_near:gc->len_far;
            int lim=ml<48?ml:48;
            if(g_lm) lim=ml<64?ml:64;
            if(matchstep&&ml>24) lim=24;
            for(int L=2;L<=lim;L++){
                float c=base+(cls<10?lenc_near:lenc_far)[L]+dp[((ii+L)&(DPRING-1))*7+0];
                if(c<tc[0]){tc[0]=c;tbc[0]=0|(L<<3)|(k<<24);}
            }
            if(ml>48||(matchstep&&ml>24)){
                static const int steps[]={28,32,40,48,56,64,80,96,128,160,192,256,320,384,512,640,768,1024,1536,2048,3072,4096,6144};
                for(int q=matchstep?0:4;q<23;q++){ int L=steps[q]; if(L>=ml) break;
                    float c=base+(cls<10?lenc_near:lenc_far)[L]+dp[((ii+L)&(DPRING-1))*7+0];
                    if(c<tc[0]){tc[0]=c;tbc[0]=0|(L<<3)|(k<<24);}
                }
                int Ls[3]={ml,ml-1,ml-2};
                for(int q=0;q<3;q++){ int L=Ls[q];
                    float c=base+(cls<10?lenc_near:lenc_far)[L]+dp[((ii+L)&(DPRING-1))*7+0];
                    if(c<tc[0]){tc[0]=c;tbc[0]=0|(L<<3)|(k<<24);}
                }
            }
        }
        tc[4]=1e30f; tbc[4]=4;
        if(g_allow_copy) for(int k=0;k<4;k++){
            int dist=k<2?g->cand_dist[ii*g->cand_stride+k]:g->copy_dist[k];
            if(dist<1||(size_t)dist>ii) continue;
            int cls=g_dist_class(dist,g->w);
            float base=g_dist_cost(gc,dist,g->w);
            float *ltab=cls<10?gc->len_near:gc->len_far;
            float *pref=&g->copy_prefix[k*(n+1)];
            size_t maxL=n-ii; if(maxL>64)maxL=64;
            for(size_t L=1;L<=maxL;L++){
                float c=base+(cls<10?lenc_near:lenc_far)[L]
                        +(pref[ii+L]-pref[ii])+dp[((ii+L)&(DPRING-1))*7+4];
                if(c<tc[4]){tc[4]=c;tbc[4]=4|((int)L<<3)|(k<<24);}
            }
        }
        if(g_lm) for(int k=0;k<2;k++){
            int ml=g->dcand_len[ii*2+k], dist=g->dcand_dist[ii*2+k];
            if(ml<4||dist<1) continue;
            int cls=g_dist_class(dist,g->w);
            float fc=g->lit_cost[ii];
            if(g->planes[0]){
                fc=0;
                for(int ch=0;ch<4;ch++){
                    int d=g->planes[ch][ii]-g->planes[ch][ii-dist];
                    int ad=d<0?-d:d;
                    fc+=ad==0?0.3f:2.0f+(31-__builtin_clz((unsigned)ad));
                }
            }
            float base=g_dist_cost(gc,dist,g->w)+g_lm_match_pen
                      +fc+g_lm_dpen;
            int lim=ml<64?ml:64;
            for(int L=4;L<=lim;L++){
                float c=base+(cls<10?lenc_near:lenc_far)[L]
                        +dp[((ii+L)&(DPRING-1))*7+4];
                if(c<tc[4]){tc[4]=c;tbc[4]=4|(L<<3)|((8+k)<<24);}
            }
            if(ml>64){
                static const int dsteps[]={80,96,128,160,192,256,320,384,
                    512,640,768,1024,1536,2048,3072,4096,6144};
                for(int q=0;q<17;q++){ int L=dsteps[q]; if(L>=ml)break;
                    float c=base+(cls<10?lenc_near:lenc_far)[L]
                            +dp[((ii+L)&(DPRING-1))*7+4];
                    if(c<tc[4]){tc[4]=c;tbc[4]=4|(L<<3)|((8+k)<<24);}
                }
                int Ls[2]={ml,ml-1};
                for(int q=0;q<2;q++){ int L=Ls[q];
                    float c=base+(cls<10?lenc_near:lenc_far)[L]
                            +dp[((ii+L)&(DPRING-1))*7+4];
                    if(c<tc[4]){tc[4]=c;tbc[4]=4|(L<<3)|((8+k)<<24);}
                }
            }
        }
        tc[5]=1e30f; tbc[5]=5; tc[6]=1e30f; tbc[6]=6;
        {
            int x=curx, y=cury;
            int rowrem=g->w-x;
            for(int k=0;k<2;k++){
                int valid = k==0 ? (2*x>g->w-1) : (2*y>g->h-1);
                if(!valid) continue;
                float *pref=&g->sym_prefix[k*(n+1)];
                if(symprune && pref[ii+1]-pref[ii] > g->lit_cost[ii]+4.0f) continue;
                int maxL=rowrem<64?rowrem:64;
                static const int ssteps[]={1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,20,24,32,40,48,56,64};
                for(int q=0;q<(symprune?23:maxL);q++){ int L=symprune?ssteps[q]:q+1;
                    if(L>maxL) break;
                    float c=lenc_near[L]
                            +(pref[ii+L]-pref[ii])+dp[((ii+L)&(DPRING-1))*7+5+k];
                    if(c<tc[5+k]){tc[5+k]=c;tbc[5+k]=(5+k)|(L<<3);}
                }
            }
        }
        for(int prev=0;prev<7;prev++){
            float *tok=gc->tok[prev*4+gb];
            float best=tok[2]+tc[2]; int32_t bc=tbc[2];
            for(int t=0;t<7;t++){
                if(t==2) continue;
                float c=tok[t]+tc[t];
                if(c<best){best=c;bc=tbc[t];}
            }
            dp[(ii&(DPRING-1))*7+prev]=best;
            choice[ii*7+prev]=bc;
        }
    }
    GEvent *ev=malloc(sizeof(GEvent)*(n+1)); size_t nev=0;
    size_t i=0; int prev=2;
    while(i<n){
        int32_t bc=choice[i*7+prev];
        int type=bc&7;
        ev[nev].type=(uint8_t)type; ev[nev].len=1; ev[nev].dist=0; ev[nev].cidx=0;
        if(type==0){
            int L=(bc>>3)&0x1FFFFF, k=(bc>>24)&7;
            ev[nev].len=L; ev[nev].dist=g->cand_dist[i*g->cand_stride+k];
            i+=L;
        } else if(type==4){
            int L=(bc>>3)&0x1FFFFF, k=(bc>>24)&15;
            ev[nev].len=L; ev[nev].cidx=k;
            ev[nev].dist=k>=8?g->dcand_dist[i*2+(k-8)]:
                         k<2?g->cand_dist[i*g->cand_stride+k]:g->copy_dist[k];
            i+=L;
        } else if(type==5||type==6){
            int L=(bc>>3)&0x1FFFFF;
            ev[nev].len=L; i+=L;
        } else if(type==1){ ev[nev].cidx=g->cidx[i]; i++; }
        else if(type==3){ ev[nev].cidx=g->mtf[i]; i++; }
        else i++;
        nev++; prev=type;
    }
    free(dp); free(choice);
    *nev_out=nev;
    return ev;
}
static void g_free_costs(AnsCosts *ac){
    if(!ac) return;
    free(ac->assign); free(ac->res_cost);
    for(int i=0;i<ac->nsmall;i++) free(ac->small_cost[i]);
    free(ac->small_cost); free(ac->small_alpha);
}
static uint8_t *g_encode_variant(uint32_t *px,int w,int h,int max_iter,size_t *out_len){
    g_gctx_restarts_cap=max_iter<=1?1:4;
    if(getenv("HP_COPYSEP")) g_copy_sep=atoi(getenv("HP_COPYSEP"));
    if(getenv("HP_BUCKET8")) g_nbucket=8;
    if(g_allow_copy<0) g_allow_copy=getenv("HP_COPY")?1:0;
    double t0=now_s();
    GPrep g; g_prep(&g,px,w,h);
    if(getenv("HP_TIMING")) fprintf(stderr,"prep %.2f\n",now_s()-t0);
    g.leaf=NULL;
    g_tree=(g_tree_want||getenv("HP_TREE"))?1:0;
    if(g_tree) g_tree_learn(&g);
    if(hp_speed()&&!g_allow_copy&&!g_tree)
        for(int c=0;c<NCH;c++){ free(g.planes[c]); g.planes[c]=NULL; }
    uint8_t *best=NULL; size_t best_len=0;
    AnsCosts ac; int have_ac=0;
    size_t prev_len=0;
    for(int iter=0;iter<max_iter;iter++){
        GCosts gc;
        g_costs_from(&g,have_ac?&ac:NULL,&gc);
        double tp=now_s();
        size_t nev; GEvent *ev=g_parse(&g,&gc,&nev);
        if(getenv("HP_TIMING")) fprintf(stderr,"parse %.2f\n",now_s()-tp);
        if(have_ac){ g_free_costs(&ac); have_ac=0; }
        size_t len;
        uint8_t *payload=g_build(&g,ev,nev,8,&len,&ac); have_ac=1;
        if(getenv("HP_DEBUG")){
            long tc[7]={0};
            for(size_t e2=0;e2<nev;e2++) tc[ev[e2].type]++;
            fprintf(stderr,"  G xf=%d pred=%d mtf=%d gctx=%d fold=%d iter%d nev=%zu match=%ld cache=%ld lit=%ld mtf=%ld copy=%ld sym=%ld+%ld len=%zu\n",
                    g_xform,g_pred,g_mtf_size,g_gctx,g_gctx_fold,iter,nev,tc[0],tc[1],tc[2],tc[3],tc[4],tc[5],tc[6],len);
        }
        if(!best||len<best_len){ free(best); best=payload; best_len=len;
            if(getenv("HP_TRACE_EVENTS")){
                size_t p2=0;
                for(size_t e2=0;e2<nev;e2++){
                    fprintf(stderr,"EV xf%d pred%d mtf%d len%zu %zu pos%zu type%d elen%d dist%d cidx%d\n",
                        g_xform,g_pred,g_mtf_size,len,e2,p2,ev[e2].type,ev[e2].len,ev[e2].dist,ev[e2].cidx);
                    p2+= ev[e2].type==0||ev[e2].type==4?ev[e2].len:1;
                }
            }
        }
        else free(payload);
        free(ev);
        if(prev_len && len>prev_len*0.9995) { prev_len=len; break; }
        prev_len=len;
    }
    if(max_iter>1&&!getenv("HP_NOSWEEP")){
        GCosts gc; g_costs_from(&g,&ac,&gc);
        size_t nev; GEvent *ev=g_parse(&g,&gc,&nev);
        size_t len; uint8_t *payload=g_build(&g,ev,nev,0,&len,NULL);
        if(getenv("HP_TRACE_EVENTS")){
            size_t p2=0;
            for(size_t e2=0;e2<nev;e2++){
                fprintf(stderr,"EVSWEEP xf%d pred%d mtf%d len%zu %zu pos%zu type%d elen%d dist%d cidx%d\n",
                    g_xform,g_pred,g_mtf_size,len,e2,p2,ev[e2].type,ev[e2].len,ev[e2].dist,ev[e2].cidx);
                p2+= ev[e2].type==0||ev[e2].type==4?ev[e2].len:1;
            }
        }
        if(len<best_len){ free(best); best=payload; best_len=len; }
        else free(payload);
        free(ev);
    }
    if(have_ac) g_free_costs(&ac);
    for(int c=0;c<NCH;c++) free(g.planes[c]);
    free(g.m); free(g.ctx); free(g.gb); free(g.lit_cost); free(g.m_copy); free(g.copy_prefix); free(g.leaf); free(g.m_sym); free(g.sym_prefix); free(g.prop);
    free(g.dcand_len); free(g.dcand_dist);
    *out_len=best_len;
    return best;
}

/* ---- scout scorer (work-search): sampled residual heuristic cost
   for (xf,pred) combos, used to order/prune G trials. Sampled rows
   (<=32) x strided columns (~24k px), band planes per xf. Encoder
   only; float ok. Returns count, fills xf/pred/score sorted asc. */
typedef struct { int xf,pred; double score; } ScoutVar;
static int search_scout(uint32_t*px,int w,int h,ScoutVar*out,int maxout){
    static const int preds[4]={0,18,19,1};
    int nrows=h<32?h:32;
    int xstep=1; while((long)(w/xstep)*nrows>24576&&xstep<w) xstep++;
    int nv=0;
    for(int xf=0;xf<3;xf++) for(int pi=0;pi<4;pi++){
        out[nv].xf=xf; out[nv].pred=preds[pi]; out[nv].score=0; nv++;
    }
    int16_t *band[4];
    for(int c=0;c<4;c++) band[c]=malloc(sizeof(int16_t)*(size_t)w*3);
    for(int xf=0;xf<3;xf++){
        for(int r=0;r<nrows;r++){
            int y=nrows==1?0:(int)((long)r*(h-1)/(nrows-1));
            int y0=y>2?y-2:0; int yy=y-y0;
            for(int rr=0;rr<3;rr++){
                int sy=y0+rr; if(sy>=h)sy=h-1;
                int16_t *tmp[4];
                for(int c=0;c<4;c++) tmp[c]=band[c]+(size_t)rr*w;
                for(int x=0;x<w;x++)
                    px_to_planes_x(px[(size_t)sy*w+x],tmp,x,xf);
            }
            for(int x=0;x<w;x+=xstep){
                for(int ch=0;ch<4;ch++){
                    int16_t*pl=band[ch];
                    int a=x?pl[yy*w+x-1]:0, b=yy?pl[(yy-1)*w+x]:0,
                        c=(x&&yy)?pl[(yy-1)*w+x-1]:0,
                        d=(yy&&x+1<w)?pl[(yy-1)*w+x+1]:b;
                    int sign; context_of(a,b,c,d,&sign);
                    int truth=pl[yy*w+x];
                    for(int pi=0;pi<4;pi++){
                        int res=(truth-predict_at(preds[pi],ch,pl,w,x,yy))*sign;
                        int m=res>=0?res*2:-res*2-1;
                        double cost=m==0?0.3:
                            1.0+1.2*(31-__builtin_clz((unsigned)m));
                        out[xf*4+pi].score+=cost;
                    }
                }
            }
        }
    }
    for(int c=0;c<4;c++) free(band[c]);
    if(nv>maxout)nv=maxout;
    for(int i=0;i<nv;i++) for(int j=i+1;j<nv;j++)
        if(out[j].score<out[i].score){ ScoutVar t=out[i]; out[i]=out[j]; out[j]=t; }
    return nv;
}
static uint8_t *g_encode_inner(uint32_t *px,int w,int h,size_t *out_len){
    g_shared_cidx=NULL; g_shared_mtf=NULL; g_shared_cl=NULL; g_shared_cd=NULL;
    if(getenv("HP_GONLY")){
        g_xform=0; g_pred=0; g_mtf_size=128;
        uint8_t *p=g_encode_variant(px,w,h,getenv("HP_ITER")?atoi(getenv("HP_ITER")):8,out_len);
        hp_g_shared_reset(); g_pred=0; g_xform=0;
        return p;
    }
    /* scout2 archive: G sweep is ~64% of archive CPU on <=0.5MP.
       Run fast G (iter2) first; full sweep only if fast G already
       beats every other mode (sweep wins final only then, corpus;
       ansG gate effects permissive-checked in RESULTS). */
    uint8_t *scout_gfast=NULL; size_t scout_gfast_len=0;
    if((hp_scout_gate("GSWEEP",3)||hp_cpugate("GSWEEP"))&&g_g_sweep_hint){
        /* merge5 fix: save/restore g_mtf_size -- sweep captures
           saved_mtf after this branch, so leaking 128 changed
           downstream flat2 bytes (flat-shapes archive +1B) */
        int scout_saved_mtf=g_mtf_size;
        g_xform=0; g_pred=0; g_mtf_size=128;
        scout_gfast=g_encode_variant(px,w,h,2,&scout_gfast_len);
        hp_g_shared_reset(); g_pred=0; g_xform=0;
        g_mtf_size=scout_saved_mtf;
        fprintf(stderr,"scout2 G fast=%zu hint=%zu sweep=%d\n",
                scout_gfast_len,g_g_sweep_hint,
                scout_gfast_len<g_g_sweep_hint);
        if(scout_gfast_len>=g_g_sweep_hint||
           (hp_timeoutfix()&&
            scout_gfast_len*100>=g_g_sweep_hint*97)){
            if(hp_timeoutfix())
                fprintf(stderr,"timeoutfix G sweep skip fast=%zu "
                        "hint=%zu\n",scout_gfast_len,g_g_sweep_hint);
            *out_len=scout_gfast_len; return scout_gfast; }
    }
    /* rank xform x pred variants with 1 DP iteration, refine top 3 */
    typedef struct { int xf,pred; size_t len; } Var;
    Var vars[21]; int nv=0;
    int saved_mtf=g_mtf_size;
    static const int rank_preds[7]={0,1,2,3,4,5,17};
    if(hp_search_prune()){
        /* scout-scored ordering: rank only scout top-6 (incl WP
           preds) with a real 1-iter encode, refine top-3 as usual.
           Skips 15 of 21 rank encodes; size effect measured. */
        ScoutVar sv[12]; int nsv=search_scout(px,w,h,sv,12);
        int take=hp_env_int("HP_SEARCH_PRUNE_N",6); if(take>nsv)take=nsv;
        for(int i=0;i<take;i++){
            g_xform=sv[i].xf; g_pred=sv[i].pred; g_mtf_size=64;
            size_t len; uint8_t *p=g_encode_variant(px,w,h,1,&len); free(p);
            vars[nv].xf=sv[i].xf; vars[nv].pred=sv[i].pred;
            vars[nv].len=len; nv++;
            fprintf(stderr,"search prune rank xf=%d pred=%d scout=%.0f 1iter=%zu\n",
                    sv[i].xf,sv[i].pred,sv[i].score,len);
        }
    } else
    for(int xf=0;xf<3;xf++) for(int pi=0;pi<7;pi++){ int pred=rank_preds[pi];
        g_xform=xf; g_pred=pred; g_mtf_size=64;
        size_t len; uint8_t *p=g_encode_variant(px,w,h,1,&len); free(p);
        vars[nv].xf=xf; vars[nv].pred=pred; vars[nv].len=len; nv++;
        if(getenv("HP_DEBUG")) fprintf(stderr,"  G variant xf=%d pred=%d 1iter=%zu\n",xf,pred,len);
    }
    for(int i=0;i<nv;i++) for(int j=i+1;j<nv;j++)
        if(vars[j].len<vars[i].len){ Var t=vars[i]; vars[i]=vars[j]; vars[j]=t; }
    uint8_t *best=NULL; size_t best_len=0;
    int tf=hp_timeoutfix();
    for(int i=0;i<(tf?2:3)&&i<nv;i++){
        for(int mt=0;mt<2;mt++) for(int tp=0;tp<2;tp++)
        for(int cb=0;cb<(tf?1:(tp?2:1));cb++)
        for(int tr=0;tr<((tp&&mt&&!tf)?2:1);tr++){
            g_xform=vars[i].xf; g_pred=vars[i].pred;
            g_mtf_size=mt?128:64;
            g_tilepred_want=tp;
            g_cache_bits=cb?11:10;
            g_tree_want=tr;
            size_t len; uint8_t *p=g_encode_variant(px,w,h,tf?8:16,&len);
            if(!best||len<best_len){ free(best); best=p; best_len=len; }
            else free(p);
        }
    }
    g_tilepred_want=0; g_cache_bits=10; g_tree_want=0;
    g_mtf_size=saved_mtf; g_pred=0; g_xform=0;
    hp_g_shared_reset();
    if(scout_gfast&&scout_gfast_len<best_len){
        free(best); *out_len=scout_gfast_len; return scout_gfast; }
    free(scout_gfast);
    *out_len=best_len;
    return best;
}
typedef struct { uint32_t *px; int w,h,nb,rows[256],y0[256];
    uint8_t *out[256]; size_t len[256]; volatile int next;
    int tilepred_want,tree_want,cache_bits,mtf_size,hyb_split,ctx4,tilesz,
        fast,allow_copy,copy_sep,nbucket,adapter_want,gctx,gctx_fold,gctx_k; } BandJob;
static void *band_worker(void *arg){
    BandJob *J=arg;
    g_tilepred_want=J->tilepred_want; g_tree_want=J->tree_want;
    g_cache_bits=J->cache_bits; g_mtf_size=J->mtf_size;
    g_hyb_split=J->hyb_split; g_ctx4=J->ctx4; g_tilesz=J->tilesz;
    g_fast=J->fast; g_allow_copy=J->allow_copy; g_copy_sep=J->copy_sep;
    g_nbucket=J->nbucket; g_adapter_want=J->adapter_want;
    g_gctx=J->gctx; g_gctx_fold=J->gctx_fold; g_gctx_k=J->gctx_k;
    for(;;){ int b=__sync_fetch_and_add(&J->next,1);
        if(b>=J->nb) break;
        J->out[b]=g_encode_inner(J->px+(size_t)J->y0[b]*J->w,J->w,J->rows[b],&J->len[b]);
    }
    return NULL;
}
static uint8_t *g_encode(uint32_t *px,int w,int h,size_t *out_len){
    static int bands_env_read=0;
    if(!bands_env_read){ bands_env_read=1;
        if(getenv("HP_BANDS")) g_bands=atoi(getenv("HP_BANDS")); }
    int nb=g_bands;
    int bandrows=hp_env_int("HP_BANDROWS",0);
    if(bandrows>0&&h>bandrows){ int want=(h+bandrows-1)/bandrows;
        if(want>nb) nb=want; }
    if(nb>1){
        if(nb>255) nb=255;
        g_g_banded=1;
        BandJob J; memset(&J,0,sizeof(J));
        J.px=px; J.w=w; J.h=h; J.nb=nb;
        J.tilepred_want=g_tilepred_want; J.tree_want=g_tree_want;
        J.cache_bits=g_cache_bits; J.mtf_size=g_mtf_size;
        J.hyb_split=g_hyb_split; J.ctx4=g_ctx4; J.tilesz=g_tilesz;
        J.fast=g_fast; J.allow_copy=g_allow_copy; J.copy_sep=g_copy_sep;
        J.nbucket=g_nbucket; J.adapter_want=g_adapter_want;
        J.gctx=g_gctx; J.gctx_fold=g_gctx_fold; J.gctx_k=g_gctx_k;
        int y0=0;
        for(int b=0;b<nb;b++){ J.rows[b]=(h-y0)/(nb-b); J.y0[b]=y0; y0+=J.rows[b]; }
        int nthreads=hp_env_int("HP_THREADS",1);
        if(nthreads>1){
            if(nthreads>nb)nthreads=nb;
            pthread_t th[64]; int created=0;
            for(int t=0;t<nthreads&&t<64;t++)
                if(pthread_create(&th[t],NULL,band_worker,&J)==0) created++;
            if(!created) band_worker(&J);
            for(int t=0;t<created;t++) pthread_join(th[t],NULL);
        } else band_worker(&J);
        size_t cap=1+(size_t)nb*6+(size_t)w*h, op=0;
        uint8_t *out=malloc(cap);
        out[op++]=(uint8_t)nb;
        for(int b=0;b<nb;b++){
            if(op+6+J.len[b]>cap){ cap=(op+6+J.len[b])*2; out=realloc(out,cap); }
            out[op++]=J.rows[b]&0xFF; out[op++]=(J.rows[b]>>8)&0xFF;
            uint32_t bl32=(uint32_t)J.len[b]; memcpy(out+op,&bl32,4); op+=4;
            memcpy(out+op,J.out[b],J.len[b]); op+=J.len[b]; free(J.out[b]);
        }
        *out_len=op;
        return out;
    }
    return g_encode_inner(px,w,h,out_len);
}



/* ---- archive deep search / fast extra trial (work-search) ----
   Runs AFTER the merge5 tournament: extra Mode G trials (WP preds,
   xf variants, gctx, tree) that merge5 never tries in this tier,
   ordered by scout score, budget allocated by how close G already
   is to the tournament best (gap) and by size. Min-only vs the
   merge5 result => never-worse by construction. Sequential stop:
   archive keeps going while trials improve; fast caps at 2. */
static uint8_t *search_deep(uint32_t*px,int w,int h,size_t cur_best,
                            size_t ansG_len,size_t *out_len){
    int tier=hp_tier_env();
    if(tier==2) return NULL;
    size_t n=(size_t)w*h;
    if(n>12582912) return NULL;
    double gap=cur_best?(double)ansG_len/(double)cur_best:99;
    if(gap>(tier==0?1.03:1.005)) return NULL; /* v2: no scout spend */
    ScoutVar sv[12]; int nsv=search_scout(px,w,h,sv,12);
    double base=0; for(int i=0;i<nsv;i++)
        if(sv[i].xf==0&&sv[i].pred==0) base=sv[i].score;
    double gain=base>0?1.0-sv[0].score/base:0;
    int budget;
    if(tier==0){ /* archive deep */
        budget=gap<=1.005?6:gap<=1.03?2:0; /* v2: measured v1 waste */
    } else {     /* fast: one, two only if G nearly winning */
        budget=gap<=1.005?2:0; /* v2 */
        if(n>4194304&&budget>1)budget=1;
    }
    budget=hp_env_int("HP_SEARCH_BUDGET",budget);
    fprintf(stderr,"search scout top xf=%d pred=%d gain=%.3f gap=%.3f budget=%d\n",
            sv[0].xf,sv[0].pred,gain,gap,budget);
    if(budget<=0) return NULL;
    /* menu: (xf,pred,tilepred,gctx,tree) scout-ordered families */
    typedef struct { int xf,pred,tp,gctx,tree; } Trial;
    Trial menu[8]; int nm=0;
    menu[nm++]=(Trial){sv[0].xf,sv[0].pred,1,0,0};
    if(getenv("HP_SEARCH_FORCE_PRED"))
        menu[0]=(Trial){0,atoi(getenv("HP_SEARCH_FORCE_PRED")),0,0,0};
    if(tier==0) menu[nm++]=(Trial){sv[0].xf,sv[0].pred,1,4,0};
    for(int i=1;i<nsv&&nm<3;i++) if(sv[i].xf!=sv[0].xf){
        menu[nm++]=(Trial){sv[i].xf,sv[i].pred,1,0,0}; break; }
    menu[nm++]=(Trial){sv[0].xf,sv[0].pred,0,0,0};
    if(tier==0){
        menu[nm++]=(Trial){sv[0].xf,sv[0].pred,1,0,1};
        menu[nm++]=(Trial){sv[0].xf,sv[0].pred,1,2,0};
        for(int i=1;i<nsv&&nm<8;i++) if(sv[i].pred!=sv[0].pred){
            menu[nm++]=(Trial){sv[i].xf,sv[i].pred,1,4,0}; break; }
    }
    int sv_xf=g_xform,sv_pred=g_pred,sv_mtf=g_mtf_size,
        sv_tp=g_tilepred_want,sv_tree=g_tree_want,sv_cb=g_cache_bits,
        sv_g=g_gctx,sv_f=g_gctx_fold,sv_k=g_gctx_k,sv_band=g_g_banded;
    hp_g_shared_reset(); g_wp_tile=1;
    uint8_t *best=NULL; size_t best_len=0;
    int done=0;
    for(int i=0;i<nm&&done<budget;i++){
        Trial t=menu[i];
        /* fast merge5 G is already xf0/pred0/tilepred: skip dup */
        if(tier==1&&t.xf==0&&t.pred==0&&t.tp&&!t.gctx&&!t.tree) continue;
        g_xform=t.xf; g_pred=t.pred; g_mtf_size=128;
        g_tilepred_want=t.tp; g_tree_want=t.tree; g_cache_bits=10;
        g_gctx=t.gctx; g_gctx_fold=0; g_gctx_k=0; g_g_banded=0;
        size_t len=0;
        uint8_t *p=g_encode_variant(px,w,h,tier==0?8:2,&len);
        done++;
        fprintf(stderr,"search trial xf=%d pred=%d tp=%d gctx=%d tree=%d size=%zu cur=%zu\n",
                t.xf,t.pred,t.tp,t.gctx,t.tree,p?len+9:0,cur_best+9);
        int improved=p&&(!best||len<best_len);
        if(improved){ free(best); best=p; best_len=len; }
        else free(p);
        /* allocation: stop spending once clearly winning and the
           last family added nothing (archive), or winning big */
        if(best&&best_len<cur_best*0.99&&done>=2&&!improved) break;
        if(tier==1&&best&&best_len<cur_best*0.99) break;
        if(tier==0&&best&&best_len<cur_best*0.97&&done>=3) break;
        if(done>=3&&best&&best_len>ansG_len&&best_len>cur_best) break;
    }
    hp_g_shared_reset(); g_wp_tile=0;
    g_xform=sv_xf; g_pred=sv_pred; g_mtf_size=sv_mtf;
    g_tilepred_want=sv_tp; g_tree_want=sv_tree; g_cache_bits=sv_cb;
    g_gctx=sv_g; g_gctx_fold=sv_f; g_gctx_k=sv_k; g_g_banded=sv_band;
    if(!best) return NULL;
    *out_len=best_len;
    return best;
}

/* ---------- flat/logo mode (work-flat, hdr[3]=3) ----------
   Palette to 4096 exact RGBA entries (partial palette + literal escape
   when >4096 uniques), neighbor value-set membership, delta-palette
   vs left predictor, run+neighbor, per-channel value-set. All variants
   trial-encoded, smallest wins (never-worse within flat set; caller
   tournaments vs G when size permits). Dynamic sym/extra buffers:
   memory ~ px + idx16 + actual symbols, no per-pixel DP tables. */
#define FLAT_NCTX 176
typedef struct { ASym *s; size_t n,cap; Extra *e; size_t ne,cape; } SymBuf;
static void sb_sym(SymBuf*b,int sym,int ctx,int *res_cnt,int alpha){
    if(sym>=alpha||ctx>=FLAT_NCTX){ fprintf(stderr,"flat sym/ctx overflow %d %d\n",sym,ctx); exit(2); }
    if(b->n>=b->cap){ b->cap=b->cap?b->cap*2:1<<20;
        b->s=realloc(b->s,sizeof(ASym)*b->cap); }
    b->s[b->n].sym=(uint16_t)sym; b->s[b->n].small=-1; b->s[b->n].ctx=ctx; b->n++;
    res_cnt[ctx*alpha+sym]++;
}
static void sb_hyb(SymBuf*b,int v,int ctx,int *res_cnt,int alpha){
    uint32_t ex; int nb; int t=hyb_token(v,&ex,&nb);
    sb_sym(b,t,ctx,res_cnt,alpha);
    if(nb){ if(b->ne>=b->cape){ b->cape=b->cape?b->cape*2:1<<20;
                b->e=realloc(b->e,sizeof(Extra)*b->cape); }
            b->e[b->ne].val=ex; b->e[b->ne].nbits=(uint8_t)nb; b->ne++; }
}
static int zz_enc(int r){ return r>=0?r*2:-r*2-1; }
HP_INLINE int zz_dec(int m){ return (m&1)?-(m>>1)-1:m>>1; }

typedef struct { uint32_t col; int cnt; } PalEnt;
typedef struct{uint64_t k;int cnt;} DEnt;
static int cmp_dent(const void*A,const void*B){return ((const DEnt*)B)->cnt-((const DEnt*)A)->cnt;}
static int cmp_freq(const void*A,const void*B){
    const PalEnt*a=A,*b=B; return b->cnt-a->cnt; }
static int cmp_alpha(const void*A,const void*B){
    const PalEnt*a=A,*b=B;
    uint32_t ka=((a->col>>24)<<24)|((a->col&0xFF)<<16)|(((a->col>>8)&0xFF)<<8)|((a->col>>16)&0xFF);
    uint32_t kb=((b->col>>24)<<24)|((b->col&0xFF)<<16)|(((b->col>>8)&0xFF)<<8)|((b->col>>16)&0xFF);
    return ka<kb?-1:ka>kb?1:0; }

/* count uniques; returns entries (all, unsorted) or NULL if >capuniq */
static PalEnt *flat_uniques(uint32_t*px,size_t n,int capuniq,int *np_out){
    int cap=1; while(cap<capuniq*4) cap*=2;
    uint32_t *keys=malloc(cap*4); int *cnt=calloc(cap,4);
    uint8_t *used=calloc(cap,1); int np=0; int shift=32-__builtin_ctz(cap);
    for(size_t i=0;i<n;i++){
        uint32_t k=px[i]; int s=(int)((uint32_t)((k^(k>>18))*0x9E3779B1u)>>shift);
        while(used[s]&&keys[s]!=k) s=(s+1)&(cap-1);
        if(!used[s]){ used[s]=1; keys[s]=k; np++;
            if(np>capuniq){ free(keys);free(cnt);free(used); return NULL; } }
        cnt[s]++;
    }
    PalEnt *pal=malloc(sizeof(PalEnt)*np); int j=0;
    for(int i=0;i<cap;i++) if(used[i]){ pal[j].col=keys[i]; pal[j].cnt=cnt[i]; j++; }
    free(keys);free(cnt);free(used); *np_out=np; return pal;
}
/* idx16 per pixel for ordered palette (np<=4096); 0xFFFF = not in palette */
static uint16_t *flat_idx(uint32_t*px,size_t n,PalEnt*pal,int np){
    int cap=16384, shift=32-14;
    uint32_t *keys=malloc(cap*4); int *pos=malloc(cap*4);
    uint8_t *used=calloc(cap,1);
    for(int i=0;i<np;i++){ uint32_t k=pal[i].col; int s=(int)((uint32_t)((k^(k>>18))*0x9E3779B1u)>>shift);
        while(used[s]) s=(s+1)&(cap-1);
        used[s]=1; keys[s]=k; pos[s]=i; }
    uint16_t *idx=malloc(n*2);
    for(size_t i=0;i<n;i++){ uint32_t k=px[i]; int s=(int)((uint32_t)((k^(k>>18))*0x9E3779B1u)>>shift);
        while(used[s]&&keys[s]!=k) s=(s+1)&(cap-1);
        idx[i]=used[s]?(uint16_t)pos[s]:0xFFFF; }
    free(keys);free(pos);free(used); return idx;
}
/* variant ids: 0 palresid-freq 1 palresid-alpha 2 neigh-alpha 3 neigh-freq
   4 delta-pal 5 run-neigh-alpha 6 chan-valueset 7 run-neigh-freq */
static uint8_t *flat_encode_var(uint32_t*px,int w,int h,int var,size_t*out_len){
    size_t n=(size_t)w*h;
    int saved_split=g_hyb_split;
    if(var==12){ var=8; g_hyb_split=4; }
    else if(var==13){ var=8; g_hyb_split=3; }
    else if(var==14){ var=11; g_hyb_split=4; }
    else if(var==15){ var=2; g_hyb_split=4; }
    else if(var==17){ var=16; g_hyb_split=4; }
    else if(var==19){ var=18; g_hyb_split=4; }
    int order_freq = (var==0||var==3||var==7);
    PalEnt *pal=NULL; int np=0, partial=0;
    uint16_t *idx=NULL;
    int64_t deltas[128]; int ndelta=0;
    if(var!=6){
        pal=flat_uniques(px,n,1<<20,&np);
        if(!pal){ g_hyb_split=saved_split; return NULL; }
        if(np>4096){ partial=1;
            qsort(pal,np,sizeof(PalEnt),cmp_freq); np=4096;
            if(!order_freq) qsort(pal,np,sizeof(PalEnt),cmp_alpha);
        } else qsort(pal,np,sizeof(PalEnt),order_freq?cmp_freq:cmp_alpha);
        idx=flat_idx(px,n,pal,np);
    }
    if(var==4||var==10){
        /* frequent exact deltas vs left predictor (nonzero), top 127 */
        int cap=1<<16, shift=32-16;
        uint64_t *keys=malloc(cap*8); int *cnt=calloc(cap,4);
        uint8_t *used=calloc(cap,1); int nd=0, overflow=0;
        for(int y=0;y<h&&!overflow;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            uint32_t pred=x?px[i-1]:(y?px[i-w]:0);
            if(var==10){ uint32_t pb=y?px[i-w]:pred, pc=(x&&y)?px[i-w-1]:pb;
                uint32_t mp=0; for(int c=0;c<4;c++)
                    mp|=(uint32_t)(med((pred>>(8*c))&0xFF,(pb>>(8*c))&0xFF,(pc>>(8*c))&0xFF)&0xFF)<<(8*c);
                pred=mp; }
            int d[4]; int any=0;
            for(int c=0;c<4;c++){ d[c]=(int)((px[i]>>(8*c))&0xFF)-(int)((pred>>(8*c))&0xFF);
                if(d[c])any=1; }
            if(!any) continue;
            uint64_t k=(uint64_t)(d[0]&0x1FF)|((uint64_t)(d[1]&0x1FF)<<9)|
                       ((uint64_t)(d[2]&0x1FF)<<18)|((uint64_t)(d[3]&0x1FF)<<27);
            int s=(int)((uint32_t)((k^(k>>18))*0x9E3779B1u)>>shift);
            while(used[s]&&keys[s]!=k) s=(s+1)&(cap-1);
            if(!used[s]){ used[s]=1; keys[s]=k; nd++;
                if(nd>cap*3/4){ overflow=1; break; } }
            cnt[s]++;
        }
        if(overflow){ free(keys);free(cnt);free(used); free(pal);free(idx); g_hyb_split=saved_split; return NULL; }
        DEnt *de=malloc(sizeof(DEnt)*(nd?nd:1)); int j=0;
        for(int i=0;i<cap;i++) if(used[i]){ de[j].k=keys[i]; de[j].cnt=cnt[i]; j++; }
        qsort(de,nd,sizeof(DEnt),cmp_dent);
        ndelta=nd<127?nd:127;
        for(int i=0;i<ndelta;i++) deltas[i]=(int64_t)de[i].k;
        free(de); free(keys);free(cnt);free(used);
    }
    uint32_t _ex; int _nb; int FALPHA=hyb_token(16383,&_ex,&_nb)+1; if(FALPHA<64)FALPHA=64; if((var==4||var==10)&&FALPHA<160)FALPHA=160;
    SymBuf b={0}; int *res_cnt=calloc((size_t)FLAT_NCTX*FALPHA,4);
    int prevclass=3;
    if(var==0||var==1){ /* palette index residual vs left, ctx32 like orig */
        int prev_m=0;
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            if(idx[i]==0xFFFF){ /* literal escape: sym ctx 32, then 4 resid */
                sb_sym(&b,0,32,res_cnt,FALPHA);
                uint32_t pred=x?px[i-1]:(y?px[i-w]:0);
                for(int c=0;c<4;c++)
                    sb_hyb(&b,zz_enc((int)((px[i]>>(8*c))&0xFF)-(int)((pred>>(8*c))&0xFF)),
                           33+c,res_cnt,FALPHA);
                prev_m=0; continue;
            }
            int a=x?(idx[i-1]==0xFFFF?0:idx[i-1]):0;
            int bb=y?(idx[i-w]==0xFFFF?0:idx[i-w]):0;
            int c=(x&&y)?(idx[i-w-1]==0xFFFF?0:idx[i-w-1]):0;
            int ctx=(a==bb?16:0)+(a==c?8:0)+err_bucket(prev_m/2)*2+(bb==c?1:0);
            int m=zz_enc((int)idx[i]-a); prev_m=m;
            sb_hyb(&b,m,ctx,res_cnt,FALPHA);
        }
        /* NOTE: literal marker shares ctx32 sym0 with nothing else; decoder
           distinguishes via ctx (resid ctx are 0..31, literal ctx 32).
           But rANS stream is sequential: decoder must know whether next
           sym is literal or resid -- it cannot from ctx alone!
           FIX: this variant requires partial==0. Guarded by caller. */
    } else if(var==2||var==3||var==5||var==7||var==8||var==9||var==11||var==16||var==18){
        /* LZ over idx (var16): hash chains on idx triples */
        int32_t *lzhead=NULL,*lzprev=NULL; int *ffff_pref=NULL;
        if(var==16){
            lzhead=malloc(sizeof(int32_t)*65536);
            for(int k=0;k<65536;k++) lzhead[k]=-1;
            lzprev=malloc(sizeof(int32_t)*n);
            ffff_pref=malloc(sizeof(int)*(n+1)); ffff_pref[0]=0;
            for(size_t k=0;k<n;k++) ffff_pref[k+1]=ffff_pref[k]+(idx[k]==0xFFFF);
        }
        #define LZ_HASH(p) ((int)((((uint32_t)idx[p]*2654435761u)^((uint32_t)idx[p+1]*40503u)^((uint32_t)idx[p+2]*65599u))>>16)&65535)
        size_t i=0;
        while(i<n){
            int x=(int)(i%w), y=(int)(i/w);
            int a=x?idx[i-1]:(y?idx[i-w]:0);
            int bb=y?idx[i-w]:a;
            int c=(x&&y)?idx[i-w-1]:bb;
            int d=(y&&x+1<w)?idx[i-w+1]:bb;
            int eq=((a==bb)?1:0)|((a==c)?2:0)|((bb==c)?4:0);
            int aclass=(a==0xFFFF)?1:(((pal[a].col>>24)==0)?0:(((pal[a].col>>24)==255)?2:1));
            int grad=0; { int gd=abs((a==0xFFFF?0:a)-(bb==0xFFFF?0:bb));
                grad=gd==0?0:gd<=2?1:gd<=16?2:3; }
            int ctx=(var==18)?((((eq&1)+((eq>>2)<<1))*3+aclass)*2+(prevclass==0?1:0))*4+grad
                    :(var>=8)?((eq*3+aclass)*2+(prevclass==0?1:0)):(eq*4+prevclass);
            if(var==16&&idx[i]!=0xFFFF&&i+3<n){
                int hh=LZ_HASH(i);
                int32_t cand=lzhead[hh]; int bestlen=0,bestdist=0,steps=0;
                while(cand>=0&&steps<64){
                    size_t dist=i-(size_t)cand;
                    if(dist>(size_t)1<<20) break;
                    if(idx[cand]==idx[i]&&idx[cand+1]==idx[i+1]&&idx[cand+2]==idx[i+2]){
                        size_t maxl=n-i; if(maxl>4096)maxl=4096;
                        size_t L=3;
                        while(L<maxl&&idx[cand+L]==idx[i+L]) L++;
                        /* no literal-escape pixels inside match */
                        while(L>0&&ffff_pref[i+L]-ffff_pref[i]>0) L--;
                        if((int)L>bestlen){ bestlen=(int)L; bestdist=(int)dist;
                            if(L>=256) break; }
                    }
                    cand=lzprev[cand]; steps++;
                }
                int lzmin=getenv("HP_LZMIN")?atoi(getenv("HP_LZMIN")):32;
                int take = bestlen>=lzmin && idx[i]!=a;
                if(take){
                    sb_sym(&b,6,ctx,res_cnt,FALPHA);
                    sb_hyb(&b,bestlen-1,80+eq,res_cnt,FALPHA);
                    int dy=bestdist/w, dx=bestdist%w;
                    if(dx>w/2){ dx-=w; dy+=1; }
                    sb_hyb(&b,dy,88+eq,res_cnt,FALPHA);
                    sb_hyb(&b,zz_enc(dx),96+eq,res_cnt,FALPHA);
                    for(size_t k=i;k<i+(size_t)bestlen&&k+2<n;k++){
                        int h2=LZ_HASH(k); lzprev[k]=lzhead[h2]; lzhead[h2]=(int32_t)k;
                    }
                    prevclass=1; i+=bestlen; continue;
                }
                lzprev[i]=lzhead[hh]; lzhead[hh]=(int32_t)i;
            }
            if(idx[i]==0xFFFF){
                sb_sym(&b,var==11?7:5,ctx,res_cnt,FALPHA);
                uint32_t pred=x?px[i-1]:(y?px[i-w]:0);
                for(int ch=0;ch<4;ch++)
                    sb_hyb(&b,zz_enc((int)((px[i]>>(8*ch))&0xFF)-(int)((pred>>(8*ch))&0xFF)),
                           (var==18?112:64)+ch,res_cnt,FALPHA);
                prevclass=2; i++; continue;
            }
            if((var==5||var==7||var==9)&&idx[i]==a&&a!=0xFFFF){
                size_t r=1; while(i+r<n&&r<4096&&idx[i+r]==idx[i]) r++;
                if(r<3) goto neigh_single;
                sb_sym(&b,6,ctx,res_cnt,FALPHA);
                sb_hyb(&b,(int)(r-1),56+eq,res_cnt,FALPHA);
                prevclass=0; i+=r; continue;
            }
            neigh_single:;
            int cand[6]={a,bb,c,d,x>1?idx[i-2]:a,y>1?idx[i-2*w]:bb};
            int hit=-1;
            for(int k=0;k<(var==11?6:4);k++) if(cand[k]==idx[i]){ hit=k; break; }
            if(hit>=0){ sb_sym(&b,hit,ctx,res_cnt,FALPHA);
                        prevclass=hit==0?0:1; }
            else { sb_sym(&b,var==11?6:4,ctx,res_cnt,FALPHA);
                   int ep=(var==8||var==9||var==18)?med(a==0xFFFF?0:a,bb==0xFFFF?0:bb,c==0xFFFF?0:c):(a==0xFFFF?0:a);
                   sb_hyb(&b,zz_enc((int)idx[i]-ep),(var==18?96:48)+eq,res_cnt,FALPHA);
                   prevclass=2; }
            i++;
        }
        free(lzhead); free(lzprev); free(ffff_pref);
    } else if(var==4||var==10){ /* delta palette */
        int dcap=512; uint64_t *dkeys=malloc(dcap*8); int *dpos=malloc(dcap*4);
        uint8_t *dused=calloc(dcap,1);
        for(int k=0;k<ndelta;k++){ int s2=((uint32_t)deltas[k]*0x9E3779B1u)>>(32-9);
            while(dused[s2]) s2=(s2+1)&(dcap-1);
            dused[s2]=1; dkeys[s2]=(uint64_t)deltas[k]; dpos[s2]=k; }
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            uint32_t pred=x?px[i-1]:(y?px[i-w]:0);
            uint32_t up=y?px[i-w]:pred;
            if(var==10){ uint32_t pc=(x&&y)?px[i-w-1]:up; uint32_t mp=0;
                for(int c=0;c<4;c++) mp|=(uint32_t)(med((pred>>(8*c))&0xFF,(up>>(8*c))&0xFF,(pc>>(8*c))&0xFF)&0xFF)<<(8*c);
                pred=mp; }
            int eq=((pred==up)?1:0);
            int ctx=eq*4+prevclass;
            int d[4]; int any=0;
            for(int c=0;c<4;c++){ d[c]=(int)((px[i]>>(8*c))&0xFF)-(int)((pred>>(8*c))&0xFF);
                if(d[c])any=1; }
            if(!any){ sb_sym(&b,0,ctx,res_cnt,FALPHA); prevclass=0; continue; }
            uint64_t dk=(uint64_t)(d[0]&0x1FF)|((uint64_t)(d[1]&0x1FF)<<9)|((uint64_t)(d[2]&0x1FF)<<18)|((uint64_t)(d[3]&0x1FF)<<27);
            int hit=-1; { int s2=((uint32_t)dk*0x9E3779B1u)>>(32-9);
                while(dused[s2]&&dkeys[s2]!=dk) s2=(s2+1)&(dcap-1);
                if(dused[s2]) hit=dpos[s2]; }
            if(hit>=0){ sb_sym(&b,1+hit,ctx,res_cnt,FALPHA); prevclass=1; }
            else if(idx[i]!=0xFFFF){
                sb_sym(&b,128,ctx,res_cnt,FALPHA);
                int a=x?(idx[i-1]==0xFFFF?0:idx[i-1]):0;
                sb_hyb(&b,zz_enc((int)idx[i]-a),48+eq,res_cnt,FALPHA);
                prevclass=2;
            } else {
                sb_sym(&b,129,ctx,res_cnt,FALPHA);
                for(int c=0;c<4;c++) sb_hyb(&b,zz_enc(d[c]),64+c,res_cnt,FALPHA);
                prevclass=2;
            }
        }
        free(dkeys);free(dpos);free(dused);
    } else if(var==6){ /* per-channel neighbor value set */
        int prevch[4]={3,3,3,3};
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            uint32_t pa=x?px[i-1]:(y?px[i-w]:0);
            uint32_t pb=y?px[i-w]:pa;
            uint32_t pc=(x&&y)?px[i-w-1]:pb;
            uint32_t pd=(y&&x+1<w)?px[i-w+1]:pb;
            for(int ch=0;ch<4;ch++){
                int v=(px[i]>>(8*ch))&0xFF;
                int cand[4]={(int)((pa>>(8*ch))&0xFF),(int)((pb>>(8*ch))&0xFF),
                             (int)((pc>>(8*ch))&0xFF),(int)((pd>>(8*ch))&0xFF)};
                int eq=((cand[0]==cand[1])?1:0)|((cand[0]==cand[2])?2:0)|((cand[1]==cand[2])?4:0);
                int ctx=ch*8+eq; /* prevclass folded out: ctx budget */
                (void)prevch;
                int hit=-1; for(int k=0;k<4;k++) if(cand[k]==v){ hit=k; break; }
                if(hit>=0) sb_sym(&b,hit,ctx,res_cnt,FALPHA);
                else { sb_sym(&b,4,ctx,res_cnt,FALPHA);
                       sb_hyb(&b,zz_enc(v-med(cand[0],cand[1],cand[2])),
                              32+ch*8+eq,res_cnt,FALPHA); }
            }
        }
    }
    /* cache stream: var,np,palette,ndelta,deltas */
    size_t cslen=1+2+(size_t)np*4+1+(size_t)ndelta*8;
    uint8_t *cs=malloc(cslen); size_t op=0;
    cs[op++]=(uint8_t)var; cs[op++]=np&0xFF; cs[op++]=(np>>8)&0xFF;
    for(int i=0;i<np;i++){ memcpy(cs+op,&pal[i].col,4); op+=4; }
    cs[op++]=(uint8_t)ndelta;
    for(int i=0;i<ndelta;i++){ memcpy(cs+op,&deltas[i],8); op+=8; }
    /* compress cache stream (palette) with zstd if it wins: var|128 */
    { size_t zcap=ZSTD_compressBound(cslen); uint8_t *zb=malloc(zcap+5);
      size_t zl=ZSTD_compress(zb+5,zcap,cs+1,cslen-1,19);
      if(!ZSTD_isError(zl)&&zl+5<cslen){
          zb[0]=cs[0]|128; uint32_t ol=(uint32_t)(cslen-1);
          memcpy(zb+1,&ol,4); free(cs); cs=zb; cslen=zl+5;
      } else free(zb); }
    g_palette=1;
    static const int Ks_big[]={8,16};
    static const int Ks_small[]={4,8,16,32};
    static const int Ks_mid[]={8,16,32};
    const int *Ks=n>8000000?Ks_big:(n>2000000?Ks_mid:Ks_small);
    int nk=n>8000000?2:(n>2000000?3:4);
    if(getenv("HP_FLAT_K")){ static int one[1]; one[0]=atoi(getenv("HP_FLAT_K")); Ks=one; nk=1; }
    uint8_t *best=NULL; size_t best_len=0;
    for(int k=0;k<nk;k++){
        size_t len; uint8_t *p=ans_build(b.s,b.n,res_cnt,FLAT_NCTX,FALPHA,
                                          NULL,0,b.e,b.ne,cs,cslen,Ks[k],&len);
        if(!best||len<best_len){ free(best); best=p; best_len=len; } else free(p);
    }
    g_palette=0;
    if(getenv("HP_DEBUG")) fprintf(stderr,"  flat var%d np=%d partial=%d nsym=%zu len=%zu\n",
                                   var,np,partial,b.n,best_len);
    free(cs); free(b.s); free(b.e); free(res_cnt); free(pal); free(idx);
    *out_len=best_len; g_hyb_split=saved_split; return best;
}
static uint8_t *flat_encode(uint32_t*px,int w,int h,size_t*out_len,int*var_out){
    size_t n=(size_t)w*h;
    int sv_cb=g_cache_bits, sv_mtf=g_mtf_size; g_cache_bits=10; g_mtf_size=64;
    int only=getenv("HP_FLAT_ONLY")?atoi(getenv("HP_FLAT_ONLY")):-1;
    /* partial palette breaks var0/1 literal signaling; check uniques first */
    int np=0; PalEnt *probe=flat_uniques(px,n,4096,&np);
    int full = probe!=NULL; free(probe);
    uint8_t *best=NULL; size_t best_len=0; int best_var=-1;
    static const int defvars[]={2,4,5,6,8,10,11,12,13,14,18,19};
    static const int bigvars[]={2,5,8,12}; /* n>8MP full palette: bounded time/RSS */
    int use_big = ((n>8000000 || getenv("HP_FLAT_SUBSET")) && full && only<0 && !getenv("HP_FLAT_ALL"));
    int allvars=(getenv("HP_FLAT_ALL")||only>=0)?1:0;
    for(int vi=0;vi<(allvars?20:(use_big?4:12));vi++){
        int var=allvars?vi:(use_big?bigvars[vi]:defvars[vi]);
        if(only>=0&&var!=only) continue;
        if((var==0||var==1)&&!full) continue;
        size_t len; uint8_t *p=flat_encode_var(px,w,h,var,&len);
        { char lb[32]; snprintf(lb,sizeof(lb),"flat-var%d",var); hp_prof(lb); }
        if(!p) continue;
        fprintf(stderr," flat cand var%d %zu\n",var,len+9);
        if(!best||len<best_len){ free(best); best=p; best_len=len; best_var=var; }
        else free(p);
    }
    g_cache_bits=sv_cb; g_mtf_size=sv_mtf;
    *out_len=best_len; if(var_out)*var_out=best_var; return best;
}
static int flat_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    size_t n=(size_t)w*h;
    AnsPayload ap; if(!ans_parse(data,len,&ap)) return 1;
    const uint8_t *cs=ap.cache;
    if(ap.cache_len<4) return 1;
    int var=cs[0]; static uint8_t *csbuf=NULL;
    if(var&128){ uint32_t ol; memcpy(&ol,cs+1,4);
        csbuf=realloc(csbuf,ol+1); csbuf[0]=var&127;
        if(ZSTD_isError(ZSTD_decompress(csbuf+1,ol,cs+5,ap.cache_len-5))) return 1;
        cs=csbuf; var&=127; }
    int np=cs[1]|(cs[2]<<8);
    const uint32_t *pal=(const uint32_t*)(cs+3);
    int ndelta=cs[3+np*4];
    const int64_t *deltas=(const int64_t*)(cs+3+np*4+1);
    RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;
    BitRd br={ap.extra,0,ap.extra_len};
    #define DEC_SYM(ctx) rans_dec_sym(&rd,&ap.hists[ap.assign[ctx]])
    #define DEC_HYB(ctx) hyb_decode(DEC_SYM(ctx),&br)
    if(var==0||var==1){
        uint16_t *idx=malloc(n*2); int prev_m=0;
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int a=x?idx[i-1]:0, bb=y?idx[i-w]:0, c=(x&&y)?idx[i-w-1]:0;
            int ctx=(a==bb?16:0)+(a==c?8:0)+err_bucket(prev_m/2)*2+(bb==c?1:0);
            int m=DEC_HYB(ctx); prev_m=m;
            idx[i]=(uint16_t)(a+zz_dec(m));
            px[i]=pal[idx[i]];
        }
        free(idx); return 0;
    }
    if(var==2||var==3||var==5||var==7||var==8||var==9||var==11||var==16||var==18){
        uint16_t *idx=malloc(n*2); int prevclass=3; size_t i=0;
        while(i<n){
            int x=(int)(i%w), y=(int)(i/w);
            int a=x?idx[i-1]:(y?idx[i-w]:0);
            int bb=y?idx[i-w]:a;
            int c=(x&&y)?idx[i-w-1]:bb;
            int d=(y&&x+1<w)?idx[i-w+1]:bb;
            int eq=((a==bb)?1:0)|((a==c)?2:0)|((bb==c)?4:0);
            int aclass=(a==0xFFFF)?1:(((pal[a]>>24)==0)?0:(((pal[a]>>24)==255)?2:1));
            int grad=0; { int gd=abs((a==0xFFFF?0:a)-(bb==0xFFFF?0:bb));
                grad=gd==0?0:gd<=2?1:gd<=16?2:3; }
            int ctx=(var==18)?((((eq&1)+((eq>>2)<<1))*3+aclass)*2+(prevclass==0?1:0))*4+grad
                    :(var>=8)?((eq*3+aclass)*2+(prevclass==0?1:0)):(eq*4+prevclass);
            int sym=DEC_SYM(ctx);
            if(sym==(var==11?7:5)){
                uint32_t pred=x?px[i-1]:(y?px[i-w]:0); uint32_t v=0;
                for(int ch=0;ch<4;ch++){
                    int dv=((pred>>(8*ch))&0xFF)+zz_dec(DEC_HYB((var==18?112:64)+ch));
                    v|=(uint32_t)(dv&0xFF)<<(8*ch);
                }
                px[i]=v; idx[i]=0xFFFF; prevclass=2; i++;
            } else if(var==16&&sym==6){
                int L=1+DEC_HYB(80+eq);
                int dy=DEC_HYB(88+eq);
                int dx=zz_dec(DEC_HYB(96+eq));
                size_t dist=(size_t)dy*w+dx;
                if(dist<1||dist>i||i+L>n) return 1;
                for(int k=0;k<L;k++){ idx[i+k]=idx[i+k-dist]; px[i+k]=pal[idx[i+k]]; }
                prevclass=1; i+=L;
            } else if((var==5||var==7||var==9)&&sym==6){
                size_t r=1+(size_t)DEC_HYB(56+eq);
                if(i+r>n) return 1;
                for(size_t k=0;k<r;k++){ idx[i+k]=(uint16_t)a; px[i+k]=pal[a]; }
                prevclass=0; i+=r;
            } else if(sym<(var==11?6:4)){
                int cand[6]={a,bb,c,d,x>1?idx[i-2]:a,y>1?idx[i-2*w]:bb};
                idx[i]=(uint16_t)cand[sym]; px[i]=pal[idx[i]];
                prevclass=sym==0?0:1; i++;
            } else if(sym==(var==11?6:4)){
                int ep=(var==8||var==9||var==18)?med(a==0xFFFF?0:a,bb==0xFFFF?0:bb,c==0xFFFF?0:c):(a==0xFFFF?0:a);
                idx[i]=(uint16_t)(ep+zz_dec(DEC_HYB((var==18?96:48)+eq)));
                px[i]=pal[idx[i]]; prevclass=2; i++;
            } else return 1;
        }
        free(idx); return 0;
    }
    if(var==4||var==10){
        uint16_t *idx=malloc(n*2); int prevclass=3;
        int pcap=16384; uint32_t *pkeys=malloc(pcap*4); int *ppos=malloc(pcap*4);
        uint8_t *pused=calloc(pcap,1);
        for(int k=0;k<np;k++){ int s2=(pal[k]*0x9E3779B1u)>>(32-14);
            while(pused[s2]) s2=(s2+1)&(pcap-1);
            pused[s2]=1; pkeys[s2]=pal[k]; ppos[s2]=k; }
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            uint32_t pred=x?px[i-1]:(y?px[i-w]:0);
            uint32_t up=y?px[i-w]:pred;
            if(var==10){ uint32_t pc=(x&&y)?px[i-w-1]:up; uint32_t mp=0;
                for(int c=0;c<4;c++) mp|=(uint32_t)(med((pred>>(8*c))&0xFF,(up>>(8*c))&0xFF,(pc>>(8*c))&0xFF)&0xFF)<<(8*c);
                pred=mp; }
            int eq=(pred==up)?1:0;
            int ctx=eq*4+prevclass;
            int sym=DEC_SYM(ctx);
            if(sym==0){ px[i]=pred; idx[i]=(var==10)?0xFFFF:(x?idx[i-1]:(y?idx[i-w]:0xFFFF));
                        prevclass=0; }
            else if(sym>=1&&sym<=ndelta){
                int64_t dk=deltas[sym-1]; uint32_t v=0;
                for(int c=0;c<4;c++){
                    int dv=(dk>>(9*c))&0x1FF; if(dv>=256)dv-=512;
                    int nv=((pred>>(8*c))&0xFF)+dv;
                    v|=(uint32_t)(nv&0xFF)<<(8*c);
                }
                px[i]=v; idx[i]=0xFFFF; prevclass=1;
                /* idx unknown for later esc resid base: encoder used true
                   idx of neighbors; mismatch! handled below via pal lookup */
            }
            else if(sym==128){
                int a=x?(idx[i-1]==0xFFFF?0:idx[i-1]):0;
                idx[i]=(uint16_t)(a+zz_dec(DEC_HYB(48+eq)));
                px[i]=pal[idx[i]]; prevclass=2;
            } else if(sym==129){
                uint32_t v=0;
                for(int c=0;c<4;c++){
                    int nv=((pred>>(8*c))&0xFF)+zz_dec(DEC_HYB(64+c));
                    v|=(uint32_t)(nv&0xFF)<<(8*c);
                }
                px[i]=v; idx[i]=0xFFFF; prevclass=2;
            } else return 1;
            /* maintain exact idx when pixel is in palette (for esc base):
               encoder's a uses true idx or 0 if literal; replicate by
               lookup only when sym was delta/lit (idx set FFFF above) --
               but encoder idx for delta-coded in-palette pixel is its
               palette index, not FFFF. Lookup via hash: */
            if(idx[i]==0xFFFF){
                int s2=(px[i]*0x9E3779B1u)>>(32-14);
                while(pused[s2]&&pkeys[s2]!=px[i]) s2=(s2+1)&(pcap-1);
                if(pused[s2]) idx[i]=(uint16_t)ppos[s2];
            }
        }
        free(idx); free(pkeys);free(ppos);free(pused); return 0;
    }
    if(var==6){
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            uint32_t pa=x?px[i-1]:(y?px[i-w]:0);
            uint32_t pb=y?px[i-w]:pa;
            uint32_t pc=(x&&y)?px[i-w-1]:pb;
            uint32_t pd=(y&&x+1<w)?px[i-w+1]:pb;
            uint32_t v=0;
            for(int ch=0;ch<4;ch++){
                int cand[4]={(int)((pa>>(8*ch))&0xFF),(int)((pb>>(8*ch))&0xFF),
                             (int)((pc>>(8*ch))&0xFF),(int)((pd>>(8*ch))&0xFF)};
                int eq=((cand[0]==cand[1])?1:0)|((cand[0]==cand[2])?2:0)|((cand[1]==cand[2])?4:0);
                int ctx=ch*8+eq;
                int sym=DEC_SYM(ctx); int val;
                if(sym<4) val=cand[sym];
                else val=med(cand[0],cand[1],cand[2])+zz_dec(DEC_HYB(32+ch*8+eq));
                v|=(uint32_t)(val&0xFF)<<(8*ch);
            }
            px[i]=v;
        }
        return 0;
    }
    return 1;
    #undef DEC_SYM
    #undef DEC_HYB
}

static uint8_t *palette_encode(uint32_t *px,int w,int h,size_t *out_len){
    size_t n=(size_t)w*h;
    /* count uniques via open addressing */
    int cap=1024; uint32_t *keys=malloc(cap*4); int *cnt=calloc(cap,4);
    uint8_t *used=calloc(cap,1);
    int nuniq=0;
    for(size_t i=0;i<n;i++){
        uint32_t k=px[i]; int s2=(k*0x9E3779B1u)>>(32-10);
        while(used[s2]&&keys[s2]!=k) s2=(s2+1)&(cap-1);
        if(!used[s2]){ used[s2]=1; keys[s2]=k; nuniq++; if(nuniq>256){
            free(keys);free(cnt);free(used); return NULL; } }
        cnt[s2]++;
    }
    /* palette sorted by freq desc */
    uint32_t pal[256]; int pc[256]; int np=0;
    for(int i=0;i<cap;i++) if(used[i]){ pal[np]=keys[i]; pc[np]=cnt[i]; np++; }
    for(int i=0;i<np;i++) for(int j=i+1;j<np;j++)
        if(pc[j]>pc[i]){ int t=pc[i];pc[i]=pc[j];pc[j]=t;
                         uint32_t t2=pal[i];pal[i]=pal[j];pal[j]=t2; }
    uint8_t *idx=malloc(n);
    for(size_t i=0;i<n;i++){
        int s2=(px[i]*0x9E3779B1u)>>(32-10);
        while(keys[s2]!=px[i]) s2=(s2+1)&(cap-1);
        /* find palette position: linear (np small in practice) */
        int p=0; while(pal[p]!=px[i]) p++;
        idx[i]=(uint8_t)p;
    }
    free(keys);free(cnt);free(used);
    int nctx=32, alpha_res=36;
    int *res_cnt=calloc((size_t)nctx*alpha_res,sizeof(int));
    ASym *syms=malloc(sizeof(ASym)*(n+8)); size_t nsym=0;
    Extra *extras=malloc(sizeof(Extra)*(n+8)); size_t nextra=0;
    int prev_m=0;
    for(int y=0;y<h;y++) for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x;
        int a=x?idx[i-1]:0, b=y?idx[i-w]:0, c=(x&&y)?idx[i-w-1]:0;
        int ctx=(a==b?16:0)+(a==c?8:0)+err_bucket(prev_m/2)*2+(b==c?1:0);
        int res=(int)idx[i]-a;
        int m=res>=0?res*2:-res*2-1;
        prev_m=m;
        uint32_t ex; int nb; int t=hyb_token(m,&ex,&nb);
        syms[nsym].sym=t; syms[nsym].small=-1; syms[nsym].ctx=ctx; nsym++;
        res_cnt[ctx*alpha_res+t]++;
        if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
    }
    g_palette=1;
    int bk; uint8_t *out=ans_build_sweep(syms,nsym,res_cnt,nctx,alpha_res,NULL,0,
        extras,nextra,(uint8_t*)pal,(size_t)np*4,out_len,&bk);
    g_palette=0;
    free(idx); free(syms); free(extras); free(res_cnt);
    return out;
}
/* gctx decoder side: packed prop from residual-mag ring (2 rows) +
   current-pixel previous-channel residual mags + plane values. */
static int gctx_packed_dec(int16_t **planes,int w,int x,int y,int ch,
                           const uint8_t *resmag,const int *cur_mag){
    int mx=0, ew=0, en=0;
    if(resmag){
        const uint8_t *pr=resmag+(size_t)((y&1)^1)*w*4;
        const uint8_t *cr=resmag+(size_t)(y&1)*w*4;
        en=y?pr[x*4+ch]:0;
        ew=x?cr[(x-1)*4+ch]:en;
        int enw=(x&&y)?pr[(x-1)*4+ch]:en;
        int ene=(y&&x+1<w)?pr[(x+1)*4+ch]:en;
        mx=ew; if(en>mx)mx=en; if(enw>mx)mx=enw; if(ene>mx)mx=ene;
    }
    size_t i=(size_t)y*w+x;
    int prevres=ch?cur_mag[ch-1]:0;
    int v=ch==0?(x?planes[0][i-1]:0):planes[ch-1][i];
    int bk0;
    if(g_ans_mixer){
        int16_t *pl=planes[ch];
        int a=x?pl[i-1]:0, b=y?pl[i-w]:0,
            cc=(x&&y)?pl[i-w-1]:0, d=(y&&x+1<w)?pl[i-w+1]:b;
        int av=ch==0?(x?planes[0][i-1]:0):planes[0][i];
        bk0=gmix_bucket(ch,mx,ew,en,prevres,
            abs(d-b),abs(b-cc),abs(cc-a),
            gctx_prevval_bk(ch,v,g_xform),gmix_abk(av));
    } else bk0=gctx_bk4(mx);
    return bk0|(gctx_bk4(prevres)<<2)
           |(gctx_prevval_bk(ch,v,g_xform)<<4);
}
static void dec_store_resmag(int16_t **planes,int w,size_t i,
                             const int *predids,uint8_t *resmag,int *prev_m){
    int x=(int)(i%w), y=(int)(i/w);
    for(int ch=0;ch<NCH;ch++){
        int16_t *pl=planes[ch];
        int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
            dd=(y&&x+1<w)?pl[i-w+1]:b;
        int sign; context_of(a,b,c,dd,&sign);
        int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
        int res=(pl[i]-predict_at(predids[ch],ch,pl,w,x,y))*sign;
        if(prev_m) prev_m[ch]=res>=0?res*2:-res*2-1;
        if(resmag){ int mag=res<0?-res:res; if(mag>255)mag=255;
            resmag[((size_t)(y&1)*w+x)*4+ch]=(uint8_t)mag; }
    }
}
static int decode_g(const uint8_t *data,size_t len,uint32_t *px,int16_t **planes,int w,int h){
    size_t n=(size_t)w*h;
    AnsPayload ap;
    if(!ans_parse(data,len,&ap)) return 1;
    if(g_palette){
        RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;
        BitRd br={ap.extra,0,ap.extra_len};
        uint8_t *idx=malloc(n);
        int prev_m=0;
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int a=x?idx[i-1]:0, b=y?idx[i-w]:0, c=(x&&y)?idx[i-w-1]:0;
            int ctx=(a==b?16:0)+(a==c?8:0)+err_bucket(prev_m/2)*2+(b==c?1:0);
            int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctx]]);
            int m=hyb_decode(t,&br);
            prev_m=m;
            int res=(m%2==0)?m/2:-(m/2)-1;
            idx[i]=(uint8_t)(a+res);
            memcpy(&px[i],ap.cache+(size_t)idx[i]*4,4);
        }
        free(idx);
        return 0;
    }
    int twp=(w+TILEP-1)/TILEP;
    const uint8_t *tile_base=ap.cache+(g_tree?2+((ap.cache[0]|(ap.cache[1]<<8))*8):0);
    if(g_adapter){
        const uint8_t *q=ap.cache+ap.cache_len-32;
        for(int ch=0;ch<4;ch++){
            for(int r=0;r<6;r++) g_adapter_w[ch][r]=(int8_t)q[ch*8+r];
            g_adapter_w[ch][6]=(int16_t)(q[ch*8+6]|(q[ch*8+7]<<8));
        }
    }
    #define PRED_AT(xx,yy,cc) (g_tilepred?tile_base[g_tilepred_ch?(((yy)/TILEP)*twp+((xx)/TILEP))*4+(cc):((yy)/TILEP)*twp+((xx)/TILEP)]:g_pred)
    if(getenv("HP_TRACE_HIST"))
        fprintf(stderr,"DHIST Kc=%d lennear alpha%d f47=%d f31=%d f3=%d cum47=%d\n",
            ap.Kc,ap.hists[ap.Kc+20].alpha,ap.hists[ap.Kc+20].freq[47],
            ap.hists[ap.Kc+20].freq[31],ap.hists[ap.Kc+20].freq[3],ap.hists[ap.Kc+20].cum[47]);
    if(getenv("HP_TRACE_BLOB")){
        unsigned long long hh=1469598103934665603ull;
        for(size_t q=0;q<ap.ans_len;q++){ hh^=ap.ans[q]; hh*=1099511628211ull; }
        unsigned long long he=1469598103934665603ull;
        for(size_t q=0;q<ap.extra_len;q++){ he^=ap.extra[q]; he*=1099511628211ull; }
        fprintf(stderr,"DANS len=%zu hash=%llx extra_len=%zu ehash=%llx\n",ap.ans_len,hh,ap.extra_len,he);
    }
    RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;
    BitRd br={ap.extra,0,ap.extra_len};
    uint8_t *resmag=(g_gctx_has(0)||g_ans_mixer)?calloc((size_t)2*w*4,1):NULL;
    int gctx_p_dec=g_gctx_p();
    int cur_mag[4]={0,0,0,0};
    memset(color_cache,0,sizeof(color_cache));
    g_init_near(w);
    uint32_t mtf[256]; int mtf_n=0;
    int prev_tok=2, prev_m[4]={0,0,0,0};
    size_t i=0; long evn=0;
    while(i<n){
        int x=(int)(i%w), y=(int)(i/w);
        /* gradient bucket from Y neighbors */
        int16_t *ply=planes[1];
        int ay=x?ply[i-1]:0, by=y?ply[i-w]:0, cy=(x&&y)?ply[i-w-1]:0,
            dy2=(y&&x+1<w)?ply[i-w+1]:by;
        int g1=abs(dy2-by),g2=abs(by-cy),g3=abs(cy-ay);
        int gm=g1>g2?(g1>g3?g1:g3):(g2>g3?g2:g3);
        int gb=gm<=2?0:gm<=8?1:gm<=32?2:3;
        int tok=rans_dec_sym(&rd,&ap.hists[ap.Kc+prev_tok*4+gb]);
        if(getenv("HP_TRACE")&&evn<400) fprintf(stderr,"DEC %ld pos%zu tok%d\n",evn,i,tok);
        evn++;
        int step=1;
        if(tok==0){
            int cls=rans_dec_sym(&rd,&ap.hists[ap.Kc+30]);
            int lh=cls<10?28:29;
            int ltok=rans_dec_sym(&rd,&ap.hists[ap.Kc+lh]);
            int mlen=hyb_decode(ltok,&br)+1;
            int dist;
            if(getenv("HP_TRACE")&&evn<400) fprintf(stderr,"  match cls%d ltok%d len%d histalpha%d\n",cls,ltok,mlen,ap.hists[ap.Kc+lh].alpha);
            if(cls<10) dist=g_near_dists[cls];
            else{
                int dy=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+31]),&br);
                int zz=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+32]),&br);
                int dx=(zz%2==0)?zz/2:-(zz/2)-1;
                dist=dy*w+dx;
            }
            for(int k=0;k<mlen;k++){
                px[i]=px[i-dist];
                px_to_planes_x(px[i],planes,i,g_xform);
                if(resmag){ int jx=(int)(i%w),jy=(int)(i/w),pids[4];
                    for(int ch=0;ch<NCH;ch++) pids[ch]=PRED_AT(jx,jy,ch);
                    dec_store_resmag(planes,w,i,pids,resmag,NULL); }
                color_cache[cache_idx_of(px[i])]=px[i];
                int mi=-1;
                for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
                if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
                else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                     memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                     if(mtf_n<g_mtf_size)mtf_n++;}
                i++;
            }
            step=0;
        } else if(tok==1){
            int cidx=rans_dec_sym(&rd,&ap.hists[ap.Kc+33]);
            px[i]=color_cache[cidx];
            px_to_planes_x(px[i],planes,i,g_xform);
        } else if(tok==3){
            int mi=rans_dec_sym(&rd,&ap.hists[ap.Kc+34]);
            px[i]=mtf[mi];
            px_to_planes_x(px[i],planes,i,g_xform);
        } else if(tok==5||tok==6){
            int mlen=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+28]),&br)+1;
            for(int k=0;k<mlen;k++){
                int jx=(int)(i%w), jy=(int)(i/w);
                size_t src = tok==5 ? (size_t)jy*w+(w-1-jx)
                                    : (size_t)(h-1-jy)*w+jx;
                int16_t *tmp[NCH]; int16_t tmpbuf[4];
                for(int ch=0;ch<NCH;ch++) tmp[ch]=&tmpbuf[ch];
                px_to_planes_x(px[src],tmp,0,g_xform);
                int ms[4]; int lit_m1=0;
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=jx?pl[i-1]:0, b=jy?pl[i-w]:0, c=(jx&&jy)?pl[i-w-1]:0,
                        dd=(jy&&jx+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,dd,&sign);
                    int bucket=ch<2?err_bucket_g(prev_m[ch]/2):err_bucket_g(lit_m1/2);
                    int packed=g_gctx?gctx_packed_dec(planes,w,jx,jy,ch,resmag,cur_mag):0;
                    int ctxe;
                    if(g_tree){
                        int16_t *ply2=planes[1];
                        int ay2=jx?ply2[i-1]:0, by2=jy?ply2[i-w]:0,
                            cy2=(jx&&jy)?ply2[i-w-1]:0,
                            dy3=(jy&&jx+1<w)?ply2[i-w+1]:by2;
                        int gg1=abs(dy3-by2),gg2=abs(by2-cy2),gg3=abs(cy2-ay2);
                        int gmm=gg1>gg2?(gg1>gg3?gg1:gg3):(gg2>gg3?gg2:gg3);
                        int gb2=gmm<=2?0:gmm<=8?1:gmm<=32?2:3;
                        int pr[TREE_NPROP]={ch,ctx/81,(ctx/9)%9,ctx%9,bucket,gb2,
                            PRED_AT(jx,jy,ch),
                            ((ch==0?(jx?planes[0][i-1]:0):planes[0][i])>>6)&3};
                        pr[8]=packed&3; pr[9]=(packed>>2)&3; pr[10]=(packed>>4)&3;
                        ctxe=tree_leaf_dec(ap.cache,pr);
                    } else ctxe=gctx_combine(ch,ctx,bucket,packed);
                    if(ctxe<0||ctxe>=ap.nctx||ap.assign[ctxe]*gctx_p_dec>=ap.Kc){ free(resmag); return 1; }
                    int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]*gctx_p_dec+(gctx_p_dec>1?gctx_propcombo(packed):0)]);
                    int m=hyb_decode(t,&br);
                    ms[ch]=m;
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    pl[i]=tmpbuf[ch]+res;
                    if(ch==1||g_gctx){
                        int e2=jy>1?pl[i-2*w]:b, f2=jx>1?pl[i-2]:a;
                        int lres=(pl[i]-predict_at(PRED_AT(jx,jy,ch),ch,pl,w,jx,jy))*sign;
                        if(ch==1) lit_m1=lres>=0?lres*2:-lres*2-1;
                        cur_mag[ch]=lres<0?-lres:lres;
                    }
                }
                px[i]=planes_to_px_x(planes,i,g_xform);
                color_cache[cache_idx_of(px[i])]=px[i];
                int mi=-1;
                for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
                if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
                else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                     memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                     if(mtf_n<g_mtf_size)mtf_n++;}
                { int pids[4]; for(int ch=0;ch<NCH;ch++) pids[ch]=PRED_AT(jx,jy,ch);
                  dec_store_resmag(planes,w,i,pids,resmag,prev_m); }
                i++;
            }
            step=0;
        } else if(tok==4){
            int cls=rans_dec_sym(&rd,&ap.hists[ap.Kc+30]);
            int lh=cls<10?28:29;
            int mlen=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+lh]),&br)+1;
            int dist;
            if(cls<10) dist=g_near_dists[cls];
            else{
                int dy=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+31]),&br);
                int zz=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+32]),&br);
                int dx=(zz%2==0)?zz/2:-(zz/2)-1;
                dist=dy*w+dx;
            }
            for(int k=0;k<mlen;k++){
                int jx=(int)(i%w), jy=(int)(i/w);
                int16_t *tmp[NCH]; int16_t tmpbuf[4];
                for(int ch=0;ch<NCH;ch++) tmp[ch]=&tmpbuf[ch];
                px_to_planes_x(px[i-dist],tmp,0,g_xform);
                int ms[4]; int lit_m1=0;
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=jx?pl[i-1]:0, b=jy?pl[i-w]:0, c=(jx&&jy)?pl[i-w-1]:0,
                        dd=(jy&&jx+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,dd,&sign);
                    int bucket=ch<2?err_bucket_g(prev_m[ch]/2):err_bucket_g(lit_m1/2);
                    int packed=g_gctx?gctx_packed_dec(planes,w,jx,jy,ch,resmag,cur_mag):0;
                    int ctxe;
                    if(g_tree){
                        int16_t *ply2=planes[1];
                        int ay2=jx?ply2[i-1]:0, by2=jy?ply2[i-w]:0,
                            cy2=(jx&&jy)?ply2[i-w-1]:0,
                            dy3=(jy&&jx+1<w)?ply2[i-w+1]:by2;
                        int gg1=abs(dy3-by2),gg2=abs(by2-cy2),gg3=abs(cy2-ay2);
                        int gmm=gg1>gg2?(gg1>gg3?gg1:gg3):(gg2>gg3?gg2:gg3);
                        int gb2=gmm<=2?0:gmm<=8?1:gmm<=32?2:3;
                        int pr[TREE_NPROP]={ch,ctx/81,(ctx/9)%9,ctx%9,bucket,gb2,
                            PRED_AT(jx,jy,ch),
                            ((ch==0?(jx?planes[0][i-1]:0):planes[0][i])>>6)&3};
                        pr[8]=packed&3; pr[9]=(packed>>2)&3; pr[10]=(packed>>4)&3;
                        ctxe=tree_leaf_dec(ap.cache,pr);
                    } else ctxe=gctx_combine(ch,ctx,bucket,packed)+(g_copy_sep?ap.nctx/2:0);
                    if(ctxe<0||ctxe>=ap.nctx||ap.assign[ctxe]*gctx_p_dec>=ap.Kc){ free(resmag); return 1; }
                    int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]*gctx_p_dec+(gctx_p_dec>1?gctx_propcombo(packed):0)]);
                    int m=hyb_decode(t,&br);
                    ms[ch]=m;
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    pl[i]=tmpbuf[ch]+res;
                    if(ch==1||g_gctx){
                        int e2=jy>1?pl[i-2*w]:b, f2=jx>1?pl[i-2]:a;
                        int lres=(pl[i]-predict_at(PRED_AT(jx,jy,ch),ch,pl,w,jx,jy))*sign;
                        if(ch==1) lit_m1=lres>=0?lres*2:-lres*2-1;
                        cur_mag[ch]=lres<0?-lres:lres;
                    }
                }
                px[i]=planes_to_px_x(planes,i,g_xform);
                color_cache[cache_idx_of(px[i])]=px[i];
                int mi=-1;
                for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
                if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
                else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                     memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                     if(mtf_n<g_mtf_size)mtf_n++;}
                /* prev_m for next pixel */
                { int pids[4]; for(int ch=0;ch<NCH;ch++) pids[ch]=PRED_AT(jx,jy,ch);
                  dec_store_resmag(planes,w,i,pids,resmag,prev_m); }
                i++;
            }
            step=0;
        } else {
            int ms[4];
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                    dd=(y&&x+1<w)?pl[i-w+1]:b;
                int sign, ctx=context_of(a,b,c,dd,&sign);
                int bucket=ch<2?err_bucket_g(prev_m[ch]/2):err_bucket_g(ms[1]/2);
                int packed=g_gctx?gctx_packed_dec(planes,w,x,y,ch,resmag,cur_mag):0;
                int ctxe;
                if(g_tree){
                    int pr[TREE_NPROP]={ch,ctx/81,(ctx/9)%9,ctx%9,bucket,gb,
                        PRED_AT(x,y,ch),
                        ((ch==0?(x?planes[0][i-1]:0):planes[0][i])>>6)&3};
                    pr[8]=packed&3; pr[9]=(packed>>2)&3; pr[10]=(packed>>4)&3;
                    ctxe=tree_leaf_dec(ap.cache,pr);
                } else ctxe=gctx_combine(ch,ctx,bucket,packed);
                if(ctxe<0||ctxe>=ap.nctx||ap.assign[ctxe]*gctx_p_dec>=ap.Kc){ free(resmag); return 1; }
                int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]*gctx_p_dec+(gctx_p_dec>1?gctx_propcombo(packed):0)]);
                int m=hyb_decode(t,&br);
                ms[ch]=m; cur_mag[ch]=(m+1)>>1;
                int res=(m%2==0)?m/2:-(m/2)-1;
                int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
                pl[i]=predict_at(PRED_AT(x,y,ch),ch,pl,w,x,y)+res*sign;
            }
            px[i]=planes_to_px_x(planes,i,g_xform);
        }
        if(step){
            color_cache[cache_idx_of(px[i])]=px[i];
            int mi=-1;
            for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
            if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
            else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                 memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                 if(mtf_n<g_mtf_size)mtf_n++;}
            i++;
        }
        /* prev_m = residuals of last decoded pixel (+ resmag ring) */
        {
            size_t j=i-1; int jx=(int)(j%w), jy=(int)(j/w);
            int pids[4]; for(int ch=0;ch<NCH;ch++) pids[ch]=PRED_AT(jx,jy,ch);
            dec_store_resmag(planes,w,j,pids,resmag,prev_m);
        }
        prev_tok=tok;
    }
    free(resmag);
    return 0;
}

/* stored-RGB fallback: constant alpha, output <= n*3+10 */
static int const_alpha(const uint32_t*px,size_t n){
  uint32_t a=px[0]>>24;
  for(size_t i=1;i<n;i++) if((px[i]>>24)!=a) return -1;
  return (int)a;
}
static void write_stored_rgb(const uint32_t*px,size_t n,int w,int h,int alpha){
  uint8_t hdr[9]={'H','P','6',0,(uint8_t)w,(uint8_t)(w>>8),(uint8_t)h,(uint8_t)(h>>8),
                  (uint8_t)(1|(1<<3))};
  fwrite(hdr,1,9,stdout); fputc(alpha,stdout);
  const uint8_t*b=(const uint8_t*)px;
  for(size_t i=0;i<n;i++) fwrite(b+i*4,1,3,stdout);
}

#include "mixg.inc.c"

#include "vs2.inc.c"

/* ---------- Mode D / D+ : per-tile spatial predictors, adaptive binary
   arithmetic, gradient contexts. Original D (cfg all-default, no cfg
   header, hdr[3]=0) is byte-identical to pre-merge Mode D. D+ configs
   carry a 16-byte cfg at the payload head, signaled by hdr[3]=1, in the
   work-cjxl layout: xf,tile,predset,adapt,ctxmask,interleave,bias,score,
   bonus2,wgt,pbits,qmode,ctx2,0,0,0 (tile=16, predset=0, interleave=0,
   bias=0, pbits=12 are the only supported values; unsupported cfgs are
   rejected on decode, never misdecoded).
   ctxmask: 2 alpha-bucket, 4 N-err, 16 tile-mode, 32 cross-channel err,
            64 alpha-pattern (cur/W/N alpha==0)
   ctx2:    2 signed prev-residual bucket, 4 signed cross-channel bucket
   score:   tile-predictor scoring 0=log2(1+r), 1, 2 (see d_choose_modes)
   bonus2:  mode-continuity bonus (cost -= bonus2/2 if mode matches the
            left or top tile's mode)
   qmode:   gradient quantizer table (6 = {0,1,4,10} fine quantizer)
   Built-in D+ configs, trial-encoded on every encode and mode-selected
   against original D and all other modes, so output is never larger
   than pre-merge holopress6 (same candidate set plus D+; the fast-tier
   tilepred argmin fix above is the one deliberate G change):
     alpha   xf=1(SG) adapt=4 ctx=84  score=2 bonus2=32 q=6 ctx2=0
     footage xf=1(SG) adapt=5 ctx=52  score=0 bonus2=96 q=6 ctx2=4
   Measured exact (work-cjxl/RESULTS.md): alpha-1 242,074, alpha-3
   306,201, footage-3 4,483,503. */
typedef struct { int xf,adapt,ctxmask,score,bonus2,qmode,ctx2; } DCfg;
static DCfg d_cfg_orig(void){ DCfg c={0,5,0,0,0,0,0}; return c; }
static int d_cfg_valid(DCfg*c){
    return c->xf>=0&&c->xf<=2 && c->adapt>=1&&c->adapt<=8 &&
           !(c->ctxmask&~118) && c->score>=0&&c->score<=2 &&
           c->bonus2>=0&&c->bonus2<=255 && c->qmode>=0&&c->qmode<=7 &&
           !(c->ctx2&~6);
}
static DCfg d_cfg_from_env(int*present){
    DCfg c=d_cfg_orig(); *present=0;
    struct { const char *n; int *p; } f[]={
        {"HP_DXF",&c.xf},{"HP_DADAPT",&c.adapt},{"HP_DCTX",&c.ctxmask},
        {"HP_DSCORE",&c.score},{"HP_DBONUS2",&c.bonus2},
        {"HP_DQ",&c.qmode},{"HP_DCTX2",&c.ctx2}};
    for(size_t i=0;i<sizeof(f)/sizeof(f[0]);i++)
        if(getenv(f[i].n)){ *f[i].p=atoi(getenv(f[i].n)); *present=1; }
    return c;
}
typedef struct {
    DCfg cfg; int w,h; size_t n;
    int16_t *planes[NCH];
    uint8_t *modes; int tw,th;
    uint16_t *probs; int nctx; uint8_t *touched; int lazy;
    uint16_t mode_prob[8][3];
    uint8_t *errmap[NCH]; int8_t *serrmap[NCH];
    int prev_err[NCH]; int prev_sres[NCH];
} DState;
static int d_nctx(DCfg*c){
    int n=729*((c->ctx2&6)?7:4);
    if(c->ctxmask&64)n*=8; else if(c->ctxmask&2)n*=4;
    if(c->ctxmask&4)n*=4;
    if(c->ctxmask&16)n*=8;
    return n;
}
static int d_ctx_index(DState*s,int ch,size_t i,int x,int y,int grad,int mode){
    DCfg*c=&s->cfg;
    int EB=(c->ctx2&6)?7:4;
    int eb;
    if(c->ctx2&6){ /* signed residual bucket, 7 values */
        int sr=(c->ctx2&4)&&ch>0 ? s->serrmap[ch==1?0:1][i] : s->prev_sres[ch];
        int mb=sr==0?0:(abs(sr)<=2?1:abs(sr)<=8?2:3);
        eb=3+(sr>0?mb:-mb);
    } else {
        int esrc=s->prev_err[ch];
        if((c->ctxmask&32)&&ch>0) esrc=s->errmap[ch==1?0:1][i];
        eb=err_bucket(esrc);
    }
    int ctx=grad*EB+eb;
    if(c->ctxmask&64){
        int aw=x?s->planes[0][i-1]:0, an=y?s->planes[0][i-s->w]:0;
        int ac=ch==0?((x&&y)?s->planes[0][i-s->w-1]:0):s->planes[0][i];
        ctx=ctx*8+((ac==0)?4:0)+((aw==0)?2:0)+((an==0)?1:0);
    } else if(c->ctxmask&2){
        int av=ch==0?(x?s->planes[0][i-1]:0):s->planes[0][i];
        ctx=ctx*4+alpha_bucket(av);
    }
    if(c->ctxmask&4){
        int ne=y?s->errmap[ch][i-s->w]:0;
        ctx=ctx*4+err_bucket(ne);
    }
    if(c->ctxmask&16) ctx=ctx*8+mode;
    return ctx;
}
static void d_state_init(DState*s,DCfg*cfg,int w,int h){
    memset(s,0,sizeof(*s)); s->cfg=*cfg; s->w=w; s->h=h; s->n=(size_t)w*h;
    s->tw=(w+TILE-1)/TILE; s->th=(h+TILE-1)/TILE;
    s->modes=malloc((size_t)NCH*s->tw*s->th);
    s->lazy=hp_speed();
    for(int ch=0;ch<NCH;ch++){
        if(s->lazy){ s->planes[ch]=malloc(s->n*2);
            s->errmap[ch]=malloc(s->n); s->serrmap[ch]=malloc(s->n); }
        else { s->planes[ch]=calloc(s->n,2);
            s->errmap[ch]=calloc(s->n,1); s->serrmap[ch]=calloc(s->n,1); } }
    s->nctx=d_nctx(cfg);
    size_t nprob=(size_t)NCH*s->nctx*NBIT;
    /* lazy: calloc'd prob table (143MB for alpha cfg) only faults pages
       for contexts actually touched; each context inits to 2048 on use */
    s->probs=s->lazy?calloc(nprob,2):malloc(nprob*2);
    s->touched=s->lazy?calloc((size_t)NCH*s->nctx,1):NULL;
    if(!s->modes||!s->probs){ fprintf(stderr,"mode D alloc failed\n"); exit(1); }
    for(int ch=0;ch<NCH;ch++)
        if(!s->planes[ch]||!s->errmap[ch]||!s->serrmap[ch]){
            fprintf(stderr,"mode D alloc failed\n"); exit(1); }
    if(!s->lazy) for(size_t i=0;i<nprob;i++) s->probs[i]=2048;
    for(int i=0;i<8;i++) for(int j=0;j<3;j++) s->mode_prob[i][j]=2048;
}
static void d_state_free(DState*s){
    for(int ch=0;ch<NCH;ch++){ free(s->planes[ch]); free(s->errmap[ch]);
        free(s->serrmap[ch]); }
    free(s->modes); free(s->probs); free(s->touched);
}
HP_INLINE void enc_residualD2(Enc*e,uint16_t*P,int m){
    if(m==0){ enc_bit(e,&P[0],0); return; }
    enc_bit(e,&P[0],1);
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) enc_bit(e,&P[1+(i<10?i:10)],1);
    enc_bit(e,&P[1+(exp<10?exp:10)],0);
    for(int i=exp-1;i>=0;i--) enc_bit(e,&P[12+(i<11?i:11)],(m>>i)&1);
}
HP_INLINE int dec_residualD2(Dec*d,uint16_t*P){
    if(!dec_bit(d,&P[0])) return 0;
    int exp=0; while(dec_bit(d,&P[1+(exp<10?exp:10)])) exp++;
    int m=1<<exp;
    for(int i=exp-1;i>=0;i--) if(dec_bit(d,&P[12+(i<11?i:11)])) m|=1<<i;
    return m;
}
static void d_choose_modes(DState*s,Enc*ed,int ch){
    DCfg*c=&s->cfg;
    int16_t*pl=s->planes[ch];
    static double logtab[1024]; static int logtab_init=0;
    if(!logtab_init){ logtab_init=1;
        for(int q=0;q<1024;q++) logtab[q]=log2(1.0+q); }
    int dstride=hp_speed()?hp_env_int("HP_DSTRIDE",1):1;
    for(int ty=0;ty<s->th;ty++)for(int tx=0;tx<s->tw;tx++){
        double best=1e30; int bm=0;
        double costs[8]={0,0,0,0,0,0,0,0};
        for(int y=ty*TILE;y<s->h&&y<(ty+1)*TILE;y+=dstride)
        for(int x=tx*TILE;x<s->w&&x<(tx+1)*TILE;x+=dstride){
            size_t i=(size_t)y*s->w+x;
            int a=x?pl[i-1]:0,b=y?pl[i-s->w]:0,cc=(x&&y)?pl[i-s->w-1]:0,
                d=(y&&x+1<s->w)?pl[i-s->w+1]:b;
            int pr[8]; pr[0]=med(a,b,cc); pr[1]=a; pr[2]=b; pr[3]=(a+b)>>1;
            pr[4]=a+b-cc;
            { int p=a+b-cc,pa=abs(p-a),pb=abs(p-b),pc=abs(p-cc);
              pr[5]=(pa<=pb&&pa<=pc)?a:(pb<=pc?b:cc); }
            pr[6]=d; pr[7]=(a+2*b)/3;
            for(int mode=0;mode<8;mode++){
                int r=abs(pl[i]-pr[mode]);
                costs[mode]+= c->score==1 ? (r==0?0.25:1.0+logtab[r<511?2*r:1023])
                     : c->score==2 ? (r==0?0.0:0.5+logtab[r<1023?r:1023])
                                   : logtab[r<1023?r:1023];
            }
        }
        for(int mode=0;mode<8;mode++){
            double cost=costs[mode];
            if(c->bonus2){
                int lm=tx?s->modes[(ch*s->th+ty)*s->tw+tx-1]:-1;
                int tm=ty?s->modes[(ch*s->th+ty-1)*s->tw+tx]:-1;
                if(mode==lm||mode==tm) cost-=c->bonus2/2.0/(dstride*dstride);
            }
            if(cost<best){best=cost;bm=mode;}
        }
        s->modes[(ch*s->th+ty)*s->tw+tx]=(uint8_t)bm;
        int ctxm=tx?s->modes[(ch*s->th+ty)*s->tw+tx-1]
                   :(ty?s->modes[(ch*s->th+ty-1)*s->tw+tx]:0);
        for(int b=2;b>=0;b--)
            enc_bit(ed,&s->mode_prob[ctxm][b],(bm>>b)&1);
    }
}
static void d_read_modes(DState*s,Dec*dd,int ch){
    for(int ty=0;ty<s->th;ty++)for(int tx=0;tx<s->tw;tx++){
        int ctxm=tx?s->modes[(ch*s->th+ty)*s->tw+tx-1]
                   :(ty?s->modes[(ch*s->th+ty-1)*s->tw+tx]:0);
        int bm=0;
        for(int b=2;b>=0;b--)
            if(dec_bit(dd,&s->mode_prob[ctxm][b])) bm|=1<<b;
        s->modes[(ch*s->th+ty)*s->tw+tx]=(uint8_t)bm;
    }
}
static void d_enc_sample(DState*s,Enc*ed,int ch,size_t i,int x,int y){
    int16_t*pl=s->planes[ch]; int w=s->w;
    int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
        d=(y&&x+1<w)?pl[i-w+1]:b;
    int sign,grad=context_of_q(a,b,cc,d,&sign,s->cfg.qmode);
    int mode=s->modes[(ch*s->th+y/TILE)*s->tw+x/TILE];
    int res=(pl[i]-predict_mode(mode,a,b,cc,d))*sign;
    int m=res>=0?res*2:-res*2-1;
    int ctx=d_ctx_index(s,ch,i,x,y,grad,mode);
    if(s->lazy&&!s->touched[(size_t)ch*s->nctx+ctx]){
        s->touched[(size_t)ch*s->nctx+ctx]=1;
        uint16_t *P=&s->probs[((size_t)ch*s->nctx+ctx)*NBIT];
        for(int q=0;q<NBIT;q++)P[q]=2048; }
    enc_residualD2(ed,&s->probs[((size_t)ch*s->nctx+ctx)*NBIT],m);
    s->errmap[ch][i]=(uint8_t)(abs(res)>255?255:abs(res));
    s->serrmap[ch][i]=(int8_t)(res>127?127:res<-127?-127:res);
    s->prev_err[ch]=abs(res); s->prev_sres[ch]=res;
}
static void d_dec_sample(DState*s,Dec*dd,int ch,size_t i,int x,int y){
    int16_t*pl=s->planes[ch]; int w=s->w;
    int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
        d=(y&&x+1<w)?pl[i-w+1]:b;
    int sign,grad=context_of_q(a,b,cc,d,&sign,s->cfg.qmode);
    int mode=s->modes[(ch*s->th+y/TILE)*s->tw+x/TILE];
    int ctx=d_ctx_index(s,ch,i,x,y,grad,mode);
    if(s->lazy&&!s->touched[(size_t)ch*s->nctx+ctx]){
        s->touched[(size_t)ch*s->nctx+ctx]=1;
        uint16_t *P=&s->probs[((size_t)ch*s->nctx+ctx)*NBIT];
        for(int q=0;q<NBIT;q++)P[q]=2048; }
    int m=dec_residualD2(dd,&s->probs[((size_t)ch*s->nctx+ctx)*NBIT]);
    int res=(m%2==0)?m/2:-(m/2)-1;
    pl[i]=(int16_t)(predict_mode(mode,a,b,cc,d)+res*sign);
    s->errmap[ch][i]=(uint8_t)(abs(res)>255?255:abs(res));
    s->serrmap[ch][i]=(int8_t)(res>127?127:res<-127?-127:res);
    s->prev_err[ch]=abs(res); s->prev_sres[ch]=res;
}
static uint8_t *d_encode_cfg(uint32_t*px,int w,int h,DCfg*cfg,int with_cfg,
                             size_t*out_len){
    DState s; d_state_init(&s,cfg,w,h);
    for(size_t i=0;i<s.n;i++) px_to_planes_x(px[i],s.planes,i,cfg->xf);
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    g_adapt_shift=cfg->adapt;
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);
        for(int y=0;y<h;y++)for(int x=0;x<w;x++)
            d_enc_sample(&s,&ed,ch,(size_t)y*w+x,x,y);
    }
    for(int k=0;k<5;k++) enc_shift(&ed);
    g_adapt_shift=5;
    d_state_free(&s);
    if(!with_cfg){ *out_len=ed.out_len; return ed.out; }
    uint8_t *out=malloc(ed.out_len+16);
    uint8_t cb[16]={(uint8_t)cfg->xf,TILE,0,(uint8_t)cfg->adapt,
        (uint8_t)cfg->ctxmask,0,0,(uint8_t)cfg->score,
        (uint8_t)cfg->bonus2,4,12,(uint8_t)cfg->qmode,
        (uint8_t)cfg->ctx2,0,0,0};
    memcpy(out,cb,16); memcpy(out+16,ed.out,ed.out_len);
    free(ed.out); *out_len=ed.out_len+16; return out;
}
static int decode_d(const uint8_t*data,size_t len,uint32_t*px,int w,int h,
                    DCfg*cfg){
    if(!d_cfg_valid(cfg)) return -1;
    DState s; d_state_init(&s,cfg,w,h);
    Dec dd; dec_init(&dd,data,len);
    g_adapt_shift=cfg->adapt;
    for(int ch=0;ch<NCH;ch++){
        d_read_modes(&s,&dd,ch);
        for(int y=0;y<h;y++)for(int x=0;x<w;x++)
            d_dec_sample(&s,&dd,ch,(size_t)y*w+x,x,y);
    }
    g_adapt_shift=5;
    for(size_t i=0;i<s.n;i++) px[i]=planes_to_px_x(s.planes,i,cfg->xf);
    d_state_free(&s);
    return 0;
}

/* ---------- value sets + delta/large palette (work-img3, hdr[3]=9) ----
   Merged scope: value sets (mask 1, D/D+-hosted) and delta+large palette
   (mask 8, gated uniq<=16384) only. CALIC bias (mask 2) and online OLS
   (mask 4) dropped per work-img3/RESULTS.md KILL verdicts; decoder
   rejects those masks. Payload head [mask][cfg_id][param]: cfg_id
   0=D+ alpha, 1=D+ footage, 2=original D; param = cfg subset trialed
   (informational). All decode arithmetic integer. */
#define IMG3_VS 1
#define IMG3_PAL 8
static DCfg img3_cfgs[3]={{1,4,84,2,32,6,0},{1,5,52,0,96,6,4},{0,5,0,0,0,0,0}};

/* --- value sets: class = channel x alpha-class x prev-channel bucket --- */
#define VS_NCLASS (4*4*32)
#define VS_MAX 64
typedef struct {
    int16_t set[VS_NCLASS][VS_MAX];
    uint8_t sz[VS_NCLASS];
    uint16_t esc[VS_NCLASS];
    uint16_t tree[VS_NCLASS][127]; /* first 24: exp-coding probs for idx+1 */
    uint8_t active[VS_NCLASS];
    int32_t benefit[VS_NCLASS]; /* Q8 bits saved vs residual-only, per block */
    int32_t block[VS_NCLASS];
} VSState;
static int img3_bit_cost_q8(uint16_t prob,int bit){
    static int tab[4097]; static int init=0;
    if(!init){ init=1;
        for(int i=0;i<=4096;i++){
            double p=i/4096.0;
            tab[i]=(i==0||i==4096)?8192:(int)(-log2(p)*256+0.5);
        } }
    return bit?tab[prob]:tab[4096-prob];
}
static int img3_residual_cost_q8(uint16_t*P,int m){
    if(m==0) return img3_bit_cost_q8(P[0],0);
    int cost=img3_bit_cost_q8(P[0],1);
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) cost+=img3_bit_cost_q8(P[1+(i<10?i:10)],1);
    cost+=img3_bit_cost_q8(P[1+(exp<10?exp:10)],0);
    for(int i=exp-1;i>=0;i--)
        cost+=img3_bit_cost_q8(P[12+(i<11?i:11)],(m>>i)&1);
    return cost;
}
static int img3_exp_cost_q8(uint16_t*P,int m){
    int cost=0,exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) cost+=img3_bit_cost_q8(P[i<10?i:10],1);
    cost+=img3_bit_cost_q8(P[exp<10?exp:10],0);
    for(int i=exp-1;i>=0;i--)
        cost+=img3_bit_cost_q8(P[12+(i<11?i:11)],(m>>i)&1);
    return cost;
}
static VSState *vs_new(void){
    VSState *v=calloc(1,sizeof(VSState));
    for(int i=0;i<VS_NCLASS;i++){ v->esc[i]=2048; v->active[i]=0; /* start inactive: activate only on measured benefit */
        for(int j=0;j<127;j++) v->tree[i][j]=2048; }
    return v;
}
static int img3_alpha_class(DState*s,int ch,size_t i,int x,int y){
    int av;
    if(ch>0) av=s->planes[0][i];
    else av=x?s->planes[0][i-1]:(y?s->planes[0][i-s->w]:0);
    return alpha_bucket(av);
}
static int vs_class(DState*s,int ch,size_t i,int x,int y){
    int pb=0;
    if(ch>0){ pb=(s->planes[ch-1][i]>>4)+16; if(pb<0)pb=0; if(pb>31)pb=31; }
    return ((ch*4)+img3_alpha_class(s,ch,i,x,y))*32+pb;
}
static void vs_mtf(VSState*v,int cls,int idx){
    int16_t val=v->set[cls][idx];
    memmove(&v->set[cls][1],&v->set[cls][0],sizeof(int16_t)*idx);
    v->set[cls][0]=val;
}
static void vs_insert(VSState*v,int cls,int16_t val){
    int sz=v->sz[cls];
    int mv=sz<VS_MAX?sz:VS_MAX-1;
    memmove(&v->set[cls][1],&v->set[cls][0],sizeof(int16_t)*mv);
    v->set[cls][0]=val;
    if(sz<VS_MAX) v->sz[cls]=sz+1;
}

typedef struct { int mask,param; VSState *vs; } Img3State;
static void img3_state_init(Img3State*st,int mask,int param){
    memset(st,0,sizeof(*st)); st->mask=mask; st->param=param;
    if(mask&IMG3_VS) st->vs=vs_new();
}
static void img3_state_free(Img3State*st){ free(st->vs); }

HP_INLINE void img3_prob_adapt(uint16_t*prob,int bit){
    *prob+=(int)((((bit<<12)-*prob)*g_adapt_num)>>g_adapt_shift);
    if(*prob<g_prob_floor)*prob=(uint16_t)g_prob_floor;
    if(*prob>4096-g_prob_floor)*prob=(uint16_t)(4096-g_prob_floor);
}
HP_INLINE void img3_residual_adapt(uint16_t*P,int m){
    if(m==0){ img3_prob_adapt(&P[0],0); return; }
    img3_prob_adapt(&P[0],1);
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) img3_prob_adapt(&P[1+(i<10?i:10)],1);
    img3_prob_adapt(&P[1+(exp<10?exp:10)],0);
    for(int i=exp-1;i>=0;i--)
        img3_prob_adapt(&P[12+(i<11?i:11)],(m>>i)&1);
}
static void img3_exp_adapt(uint16_t*P,int m){
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) img3_prob_adapt(&P[i<10?i:10],1);
    img3_prob_adapt(&P[exp<10?exp:10],0);
    for(int i=exp-1;i>=0;i--)
        img3_prob_adapt(&P[12+(i<11?i:11)],(m>>i)&1);
}
static void vs_account(VSState*v,int cls,int hit,int idx,
                       uint16_t esc_prob,uint16_t*tree_probs,
                       uint16_t*res_probs,int m_res){
    int cost_base=img3_residual_cost_q8(res_probs,m_res);
    int cost_vs=img3_bit_cost_q8(esc_prob,hit)
              +(hit?img3_exp_cost_q8(tree_probs,idx+1):cost_base);
    v->benefit[cls]+=cost_base-cost_vs;
    if(++v->block[cls]>=256){
        v->active[cls]=v->benefit[cls]>v->block[cls]*16;
        v->benefit[cls]=0; v->block[cls]=0;
    }
}
static void img3_enc_sample(DState*s,Img3State*st,Enc*ed,int ch,size_t i,int x,int y){
    int16_t*pl=s->planes[ch]; int w=s->w;
    int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
        d=(y&&x+1<w)?pl[i-w+1]:b;
    int sign,grad=context_of_q(a,b,cc,d,&sign,s->cfg.qmode);
    int mode=s->modes[(ch*s->th+y/TILE)*s->tw+x/TILE];
    int pred=predict_mode(mode,a,b,cc,d);
    int val=pl[i];
    int res_canon=(val-pred)*sign;
    int r2=res_canon;
    int m=r2>=0?r2*2:-r2*2-1;
    int ctx=d_ctx_index(s,ch,i,x,y,grad,mode);
    if(s->lazy&&!s->touched[(size_t)ch*s->nctx+ctx]){
        s->touched[(size_t)ch*s->nctx+ctx]=1;
        uint16_t *P0=&s->probs[((size_t)ch*s->nctx+ctx)*NBIT];
        for(int q=0;q<NBIT;q++)P0[q]=2048; }
    uint16_t *P=&s->probs[((size_t)ch*s->nctx+ctx)*NBIT];
    int coded=0;
    if(st->vs){
        int cls=vs_class(s,ch,i,x,y);
        int idx=-1;
        for(int k=0;k<st->vs->sz[cls];k++)
            if(st->vs->set[cls][k]==val){ idx=k; break; }
        int active=st->vs->active[cls];
        vs_account(st->vs,cls,idx>=0,idx,st->vs->esc[cls],
                   st->vs->tree[cls],P,m);
        if(active){
            if(idx>=0){
                enc_bit(ed,&st->vs->esc[cls],1);
                enc_exp(ed,st->vs->tree[cls],idx+1);
                img3_residual_adapt(P,m); /* keep residual model warm */
                coded=1;
            } else {
                enc_bit(ed,&st->vs->esc[cls],0);
            }
        } else {
            /* warm esc/tree models as if coded, for reactivation */
            img3_prob_adapt(&st->vs->esc[cls],idx>=0);
            if(idx>=0) img3_exp_adapt(st->vs->tree[cls],idx+1);
        }
        if(idx>=0) vs_mtf(st->vs,cls,idx);
        else vs_insert(st->vs,cls,(int16_t)val);
    }
    if(!coded) enc_residualD2(ed,P,m);
    s->errmap[ch][i]=(uint8_t)(abs(res_canon)>255?255:abs(res_canon));
    s->serrmap[ch][i]=(int8_t)(res_canon>127?127:res_canon<-127?-127:res_canon);
    s->prev_err[ch]=abs(res_canon); s->prev_sres[ch]=res_canon;
}
static void img3_dec_sample(DState*s,Img3State*st,Dec*dd,int ch,size_t i,int x,int y){
    int16_t*pl=s->planes[ch]; int w=s->w;
    int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
        d=(y&&x+1<w)?pl[i-w+1]:b;
    int sign,grad=context_of_q(a,b,cc,d,&sign,s->cfg.qmode);
    int mode=s->modes[(ch*s->th+y/TILE)*s->tw+x/TILE];
    int pred=predict_mode(mode,a,b,cc,d);
    int ctx=d_ctx_index(s,ch,i,x,y,grad,mode);
    if(s->lazy&&!s->touched[(size_t)ch*s->nctx+ctx]){
        s->touched[(size_t)ch*s->nctx+ctx]=1;
        uint16_t *P0=&s->probs[((size_t)ch*s->nctx+ctx)*NBIT];
        for(int q=0;q<NBIT;q++)P0[q]=2048; }
    uint16_t *P=&s->probs[((size_t)ch*s->nctx+ctx)*NBIT];
    int val;
    if(st->vs){
        int cls=vs_class(s,ch,i,x,y);
        int active=st->vs->active[cls];
        /* snapshot probs for benefit accounting (pre-sample state) */
        uint16_t esc_snap=st->vs->esc[cls];
        uint16_t tree_snap[24], res_snap[NBIT];
        memcpy(tree_snap,st->vs->tree[cls],sizeof(tree_snap));
        memcpy(res_snap,P,sizeof(res_snap));
        int hit=0, idx=-1;
        if(active&&dec_bit(dd,&st->vs->esc[cls])){
            hit=1;
            idx=dec_exp(dd,st->vs->tree[cls])-1;
            val=st->vs->set[cls][idx];
        } else {
            int m=dec_residualD2(dd,P);
            int r2=(m%2==0)?m/2:-(m/2)-1;
            val=pred+r2*sign;
            for(int k=0;k<st->vs->sz[cls];k++)
                if(st->vs->set[cls][k]==val){ idx=k; hit=1; break; }
        }
        int res_canon0=(val-pred)*sign;
        int r20=res_canon0;
        int m0=r20>=0?r20*2:-r20*2-1;
        vs_account(st->vs,cls,hit,idx,esc_snap,tree_snap,res_snap,m0);
        if(active&&hit) img3_residual_adapt(P,m0);
        if(!active){
            img3_prob_adapt(&st->vs->esc[cls],hit);
            if(hit) img3_exp_adapt(st->vs->tree[cls],idx+1);
        }
        if(idx>=0) vs_mtf(st->vs,cls,idx);
        else vs_insert(st->vs,cls,(int16_t)val);
    } else {
        int m=dec_residualD2(dd,P);
        int r2=(m%2==0)?m/2:-(m/2)-1;
        val=pred+r2*sign;
    }
    pl[i]=(int16_t)val;
    int res_canon=(val-pred)*sign;
    s->errmap[ch][i]=(uint8_t)(abs(res_canon)>255?255:abs(res_canon));
    s->serrmap[ch][i]=(int8_t)(res_canon>127?127:res_canon<-127?-127:res_canon);
    s->prev_err[ch]=abs(res_canon); s->prev_sres[ch]=res_canon;
}

static uint8_t *img3_encode_d(uint32_t*px,int w,int h,int mask,int cfg_id,
                              int param,size_t*out_len){
    DCfg cfg=img3_cfgs[cfg_id];
    DState s; d_state_init(&s,&cfg,w,h);
    for(size_t i=0;i<s.n;i++) px_to_planes_x(px[i],s.planes,i,cfg.xf);
    Img3State st; img3_state_init(&st,mask,param);
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    g_adapt_shift=cfg.adapt;
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);
        for(int y=0;y<h;y++)for(int x=0;x<w;x++)
            img3_enc_sample(&s,&st,&ed,ch,(size_t)y*w+x,x,y);
    }
    for(int k=0;k<5;k++) enc_shift(&ed);
    g_adapt_shift=5;
    uint8_t *out=malloc(ed.out_len+3);
    out[0]=(uint8_t)mask; out[1]=(uint8_t)cfg_id; out[2]=(uint8_t)param;
    memcpy(out+3,ed.out,ed.out_len);
    free(ed.out); *out_len=ed.out_len+3;
    img3_state_free(&st); d_state_free(&s);
    return out;
}
static int img3_decode_d(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    if(len<3) return -1;
    int mask=data[0],cfg_id=data[1],param=data[2];
    if(cfg_id>2||mask!=IMG3_VS) return -1; /* merged: VS only */
    DCfg cfg=img3_cfgs[cfg_id];
    DState s; d_state_init(&s,&cfg,w,h);
    Img3State st; img3_state_init(&st,mask,param);
    Dec dd; dec_init(&dd,data+3,len-3);
    g_adapt_shift=cfg.adapt;
    for(int ch=0;ch<NCH;ch++){
        d_read_modes(&s,&dd,ch);
        for(int y=0;y<h;y++)for(int x=0;x<w;x++)
            img3_dec_sample(&s,&st,&dd,ch,(size_t)y*w+x,x,y);
    }
    g_adapt_shift=5;
    for(size_t i=0;i<s.n;i++) px[i]=planes_to_px_x(s.planes,i,cfg.xf);
    img3_state_free(&st); d_state_free(&s);
    return 0;
}

/* --- palette + delta palette (<=4096 exact RGBA entries) --- */
#define PAL_MAX 4096
static int8_t pal_deltas[128][4]; static int pal_ndelta=0;
static void pal_build_deltas(void){
    if(pal_ndelta) return;
    for(int dr=-1;dr<=1;dr++)for(int dg=-1;dg<=1;dg++)
    for(int db=-1;db<=1;db++)for(int da=-1;da<=1;da++){
        if(!dr&&!dg&&!db&&!da) continue;
        pal_deltas[pal_ndelta][0]=dr; pal_deltas[pal_ndelta][1]=dg;
        pal_deltas[pal_ndelta][2]=db; pal_deltas[pal_ndelta][3]=da;
        pal_ndelta++;
    }
    static const int mags[6]={2,3,4,8,16,32};
    for(int ch=0;ch<4;ch++)for(int sgn=-1;sgn<=1;sgn+=2)
        for(int m=0;m<6;m++){
            for(int k=0;k<4;k++) pal_deltas[pal_ndelta][k]=0;
            pal_deltas[pal_ndelta][ch]=(int8_t)(sgn*mags[m]);
            pal_ndelta++;
        }
}
static int pal_delta_index(const int*diff){ /* diff in R,G,B,A order */
    int small=1,any=0;
    for(int k=0;k<4;k++){ if(diff[k]<-1||diff[k]>1)small=0; if(diff[k])any=1; }
    if(!any) return -1;
    if(small){
        int idx=0;
        for(int k=0;k<4;k++) idx=idx*3+(diff[k]+1);
        /* enumerate order in pal_build_deltas: dr outer .. da inner,
           skipping (0,0,0,0) at base3 index 40 */
        return idx<40?idx:idx-1;
    }
    int nz=-1;
    for(int k=0;k<4;k++) if(diff[k]){ if(nz>=0)return -1; nz=k; }
    static const int mags[6]={2,3,4,8,16,32};
    for(int m=0;m<6;m++) if(abs(diff[nz])==mags[m])
        return 80+nz*12+(diff[nz]<0?0:6)+m;
    return -1;
}
typedef struct { uint32_t col; int cnt; } Img3PalEnt;
static int pal_cmp(const void*a,const void*b){
    int d=((const Img3PalEnt*)b)->cnt-((const Img3PalEnt*)a)->cnt;
    if(d) return d;
    return ((const Img3PalEnt*)a)->col<((const Img3PalEnt*)b)->col?-1:1;
}
static double tree_cost(uint16_t*tree,int idx,int nbits){
    double cost=0; int node=0;
    for(int bit=nbits-1;bit>=0;bit--){
        int bb=(idx>>bit)&1;
        double p=tree[node]/4096.0;
        cost+=-log2(bb?p:1.0-p);
        node=node*2+1+bb;
    }
    return cost;
}
static void tree_enc(Enc*e,uint16_t*tree,int idx,int nbits){
    int node=0;
    for(int bit=nbits-1;bit>=0;bit--){
        int bb=(idx>>bit)&1;
        enc_bit(e,&tree[node],bb);
        node=node*2+1+bb;
    }
}
static int tree_dec(Dec*d,uint16_t*tree,int nbits){
    int idx=0,node=0;
    for(int bit=0;bit<nbits;bit++){
        int bb=dec_bit(d,&tree[node]);
        idx=(idx<<1)|bb; node=node*2+1+bb;
    }
    return idx;
}
/* returns NULL if gated out. local=per-group palette re-compaction
   (rank remap to the subset used in each group, shipped zstd blob);
   big=palette cap 16384 + uniq gate 131072 (else 4096 / 16384). */
#define PAL_MAX_BIG 16384
static int pal_bits_for(int np){ int b=1; while((1<<b)<np)b++; return b; }
static uint8_t *img3_encode_pal(uint32_t*px,int w,int h,size_t*out_len,
                                int local,int big){
    pal_build_deltas();
    size_t n=(size_t)w*h;
    int gate=big?131072:16384;
    int cap=1; while(cap<gate*2)cap*=2;
    int hshift=32-__builtin_ctz((unsigned)cap);
    uint32_t *keys=malloc(cap*4); int *cnt=calloc(cap,4);
    uint8_t *used=calloc(cap,1);
    int nuniq=0;
    for(size_t i=0;i<n;i++){
        uint32_t k=px[i];
        int s2=(int)((k*0x9E3779B1u)>>hshift);
        while(used[s2]&&keys[s2]!=k) s2=(s2+1)&(cap-1);
        if(!used[s2]){ used[s2]=1; keys[s2]=k; nuniq++;
            if(nuniq>gate){ free(keys);free(cnt);free(used);
                fprintf(stderr,"img3 pal gated: uniq>%d\n",gate);
                return NULL; } }
        cnt[s2]++;
    }
    Img3PalEnt *ents=malloc(sizeof(Img3PalEnt)*(nuniq?nuniq:1));
    int ne=0;
    for(int i=0;i<cap;i++) if(used[i]){ ents[ne].col=keys[i];
        ents[ne].cnt=cnt[i]; ne++; }
    free(keys);free(cnt);free(used);
    qsort(ents,ne,sizeof(Img3PalEnt),pal_cmp);
    int npcap=big?PAL_MAX_BIG:PAL_MAX;
    int np=ne<npcap?ne:npcap;
    uint32_t *pal=malloc(np*4);
    for(int i=0;i<np;i++) pal[i]=ents[i].col;
    free(ents);
    /* color -> palette index hash */
    int cap2=8192; while(cap2<np*2)cap2*=2;
    int hshift2=32-__builtin_ctz((unsigned)cap2);
    uint32_t *k2=malloc(cap2*4); int *v2=malloc(cap2*4);
    uint8_t *u2=calloc(cap2,1);
    for(int i=0;i<np;i++){
        int s2=(int)((pal[i]*0x9E3779B1u)>>hshift2);
        while(u2[s2]) s2=(s2+1)&(cap2-1);
        u2[s2]=1; k2[s2]=pal[i]; v2[s2]=i;
    }
    /* local re-compaction: per-group used subset, rank by group freq */
    int lgshift=hp_env_int("HP_CJPAL_GSHIFT",7);
    if(lgshift<4)lgshift=4; if(lgshift>10)lgshift=10;
    int LG=1<<lgshift, lgw=(w+LG-1)/LG, lgh=(h+LG-1)/LG, lng=lgw*lgh;
    int32_t *lrank=NULL; int *lnp=NULL,*llist=NULL,*loff=NULL;
    int lreset=local&&hp_env_int("HP_CJPAL_RESET",0);
    uint16_t **ltrees=NULL;
    uint8_t *lblob=NULL; size_t lblob_len=0,lblob_raw=0;
    if(local&&(long)lng*np>8000000){ local=0;
        fprintf(stderr,"cjpal local off: groups*np too large\n"); }
    if(local){
        int *usage=calloc((size_t)lng*np,sizeof(int));
        size_t i2=0;
        while(i2<n){
            int x=(int)(i2%w),y=(int)(i2/w);
            size_t run=0,vm=0;
            if(i2>0&&px[i2]==px[i2-1]){ run=1;
                while(i2+run<n&&px[i2+run]==px[i2]&&run<65535)run++; }
            if(y>0){ while(i2+vm<n&&px[i2+vm]==px[i2+vm-w]&&vm<65535)vm++; }
            if((run>=2&&run>=vm)||vm>=2){ i2+=(run>=2&&run>=vm)?run:vm; continue; }
            int s2=(int)((px[i2]*0x9E3779B1u)>>hshift2);
            while(u2[s2]&&k2[s2]!=px[i2]) s2=(s2+1)&(cap2-1);
            if(u2[s2]) usage[(size_t)((y/LG)*lgw+(x/LG))*np+v2[s2]]++;
            i2++;
        }
        lrank=malloc((size_t)lng*np*4); lnp=calloc(lng,sizeof(int));
        loff=malloc((lng+1)*sizeof(int));
        int tot=0;
        for(int g2=0;g2<lng;g2++){
            int c2=0;
            for(int j=0;j<np;j++) if(usage[(size_t)g2*np+j])c2++;
            lnp[g2]=c2; loff[g2]=tot; tot+=c2;
        }
        loff[lng]=tot;
        llist=malloc((tot?tot:1)*sizeof(int));
        for(int g2=0;g2<lng;g2++){
            int *lst=&llist[loff[g2]]; int m2=0;
            for(int j=0;j<np;j++){
                lrank[(size_t)g2*np+j]=-1;
                if(usage[(size_t)g2*np+j])lst[m2++]=j;
            }
            /* insertion sort by usage desc (lnp modest), tie idx asc */
            for(int a2=1;a2<m2;a2++){ int v=lst[a2],b2=a2-1;
                while(b2>=0&&(usage[(size_t)g2*np+lst[b2]]<usage[(size_t)g2*np+v]||
                      (usage[(size_t)g2*np+lst[b2]]==usage[(size_t)g2*np+v]&&lst[b2]>v))){
                    lst[b2+1]=lst[b2]; b2--; }
                lst[b2+1]=v; }
            for(int r2=0;r2<m2;r2++) lrank[(size_t)g2*np+lst[r2]]=r2;
        }
        free(usage);
        if(lreset){
            ltrees=malloc(lng*sizeof(uint16_t*));
            for(int g2=0;g2<lng;g2++){
                int sz=(1<<(pal_bits_for(lnp[g2])+1))-1;
                ltrees[g2]=malloc(sz*2);
                for(int j=0;j<sz;j++)ltrees[g2][j]=2048;
            }
        }
        /* blob: per group varint lnp + varint global idx in rank order */
        size_t bcap=(size_t)(tot+lng)*3+16;
        uint8_t *braw=malloc(bcap); size_t bp2=0;
        for(int g2=0;g2<lng;g2++){
            int v=lnp[g2];
            do{ braw[bp2++]=(v&127)|((v>=128)?128:0); v>>=7; }while(v);
            for(int r2=0;r2<lnp[g2];r2++){
                v=llist[loff[g2]+r2];
                do{ braw[bp2++]=(v&127)|((v>=128)?128:0); v>>=7; }while(v);
            }
        }
        lblob_raw=bp2;
        size_t zc=ZSTD_compressBound(bp2);
        lblob=malloc(zc);
        lblob_len=ZSTD_compress(lblob,zc,braw,bp2,19);
        if(lblob_len>=bp2){ memcpy(lblob,braw,bp2); lblob_len=bp2; }
        free(braw);
        fprintf(stderr,"cjpal local G=%d groups=%d np=%d avg_lnp=%.1f blob=%zu raw=%zu\n",
                LG,lng,np,lng?(double)tot/lng:0,lblob_len,lblob_raw);
    }
    /* raw RGBA planes R,G,B,A for MED predictor / literal residuals */
    int16_t *rp[4];
    for(int c=0;c<4;c++){ rp[c]=malloc(n*2);
        for(size_t i=0;i<n;i++) rp[c][i]=(px[i]>>(8*c))&0xFF; }
    probs_init();
    uint16_t tok_tree[5][7]; uint16_t *pal_tree=malloc(32767*2); uint16_t dlt_tree[127];
    uint16_t lenp[2][NBIT];
    for(int i=0;i<5;i++)for(int j=0;j<7;j++)tok_tree[i][j]=2048;
    for(int i=0;i<32767;i++)pal_tree[i]=2048;
    for(int i=0;i<127;i++)dlt_tree[i]=2048;
    for(int i=0;i<2;i++)for(int j=0;j<NBIT;j++)lenp[i][j]=2048;
    Enc e={0}; e.range=0xFFFFFFFFu; e.cache=0; e.cache_len=1;
    g_adapt_shift=5;
    int prev_tok=4;
    size_t i=0;
    while(i<n){
        int x=(int)(i%w), y=(int)(i/w);
        size_t run=0;
        if(i>0&&px[i]==px[i-1]){
            run=1;
            while(i+run<n&&px[i+run]==px[i]&&run<65535) run++;
        }
        size_t vm=0;
        if(y>0){ while(i+vm<n&&px[i+vm]==px[i+vm-w]&&vm<65535) vm++; }
        int tok;
        if(run>=2&&run>=vm) tok=0;
        else if(vm>=2) tok=1;
        else {
            /* palette / delta / literal */
            int pidx=-1;
            { int s2=(int)((px[i]*0x9E3779B1u)>>hshift2);
              while(u2[s2]&&k2[s2]!=px[i]) s2=(s2+1)&(cap2-1);
              if(u2[s2]) pidx=v2[s2]; }
            int diff[4];
            for(int c=0;c<4;c++){
                int16_t*pl=rp[c];
                int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0;
                diff[c]=pl[i]-med(a,b,cc);
            }
            int didx=pal_delta_index(diff);
            int grp=(y/LG)*lgw+(x/LG);
            int code_idx=pidx, pal_bits=pal_bits_for(np);
            if(local&&pidx>=0){ code_idx=lrank[(size_t)grp*np+pidx];
                                pal_bits=pal_bits_for(lnp[grp]); }
            uint16_t *ptree=(local&&lreset)?ltrees[grp]:pal_tree;
            if(pidx>=0&&didx>=0)
                tok=tree_cost(ptree,code_idx,pal_bits)<=tree_cost(dlt_tree,didx,7)?2:3;
            else if(pidx>=0) tok=2;
            else if(didx>=0) tok=3;
            else tok=4;
            tree_enc(&e,tok_tree[prev_tok],tok,3);
            if(tok==2) tree_enc(&e,ptree,code_idx,pal_bits);
            else if(tok==3) tree_enc(&e,dlt_tree,didx,7);
            else {
                for(int c=0;c<4;c++){
                    int16_t*pl=rp[c];
                    int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
                        d=(y&&x+1<w)?pl[i-w+1]:b;
                    int sign,ctx=context_of(a,b,cc,d,&sign);
                    int res=(pl[i]-med(a,b,cc))*sign;
                    int m=res>=0?res*2:-res*2-1;
                    enc_residual(&e,c,ctx,m);
                }
            }
            prev_tok=tok; i++;
            continue;
        }
        tree_enc(&e,tok_tree[prev_tok],tok,3);
        size_t len=(tok==0?run:vm);
        enc_exp(&e,lenp[tok],(int)len-1);
        prev_tok=tok; i+=len;
    }
    for(int k=0;k<5;k++) enc_shift(&e);
    /* palette block zstd-compressed, counted in total */
    size_t zcap=ZSTD_compressBound(np*4);
    uint8_t *zpal=malloc(zcap);
    size_t zlen=ZSTD_compress(zpal,zcap,pal,np*4,19);
    int raw_pal=(size_t)np*4<=zlen;
    if(raw_pal){ memcpy(zpal,pal,np*4); zlen=np*4; }
    size_t lhead=local?8+lblob_len:0;
    size_t total=3+2+4+zlen+lhead+e.out_len;
    uint8_t *out=malloc(total);
    out[0]=IMG3_PAL;
    out[1]=local?(uint8_t)(1|(lreset?2:0)|(lgshift<<2)):0;
    out[2]=raw_pal?1:0;
    out[3]=np&0xFF; out[4]=(np>>8)&0xFF;
    uint32_t zl32=(uint32_t)zlen; memcpy(out+5,&zl32,4);
    memcpy(out+9,zpal,zlen);
    if(local){
        uint32_t a32=(uint32_t)lblob_len,b32=(uint32_t)lblob_raw;
        memcpy(out+9+zlen,&a32,4); memcpy(out+13+zlen,&b32,4);
        memcpy(out+17+zlen,lblob,lblob_len);
    }
    memcpy(out+9+zlen+lhead,e.out,e.out_len);
    fprintf(stderr,"img3 pal uniq=%d np=%d pal_z=%zu stream=%zu local=%d big=%d\n",
            nuniq,np,zlen,e.out_len,local,big);
    free(zpal); free(e.out); free(pal); free(k2); free(v2); free(u2);
    free(pal_tree); free(lrank); free(lnp); free(llist); free(loff);
    free(lblob);
    if(ltrees){ for(int g2=0;g2<lng;g2++)free(ltrees[g2]); free(ltrees); }
    for(int c=0;c<4;c++) free(rp[c]);
    *out_len=total;
    return out;
}
static int img3_decode_pal(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    pal_build_deltas();
    if(len<9) return -1;
    size_t n=(size_t)w*h;
    int np=data[3]|(data[4]<<8);
    uint32_t zlen; memcpy(&zlen,data+5,4);
    int local=data[1]&1, lreset=(data[1]>>1)&1, lgshift=data[1]>>2;
    if(np>PAL_MAX_BIG||9+(size_t)zlen>len) return -1;
    if(local&&(lgshift<4||lgshift>10)) return -1;
    uint32_t *pal=malloc((np?np:1)*4);
    if(data[2]==1){ if(zlen<(uint32_t)np*4){ free(pal); return -1; }
        memcpy(pal,data+9,np*4); }
    else if(ZSTD_isError(ZSTD_decompress(pal,np*4,data+9,zlen))){ free(pal); return -1; }
    int16_t *rp[4];
    for(int c=0;c<4;c++) rp[c]=calloc(n,2);
    /* local re-compaction lists */
    int LG=1<<lgshift, lgw=(w+LG-1)/LG, lgh=(h+LG-1)/LG, lng=lgw*lgh;
    int *lnp=NULL,*llist=NULL,*loff=NULL; size_t stream_off=9+zlen;
    if(local){
        if(len<stream_off+8){ free(pal); return -1; }
        uint32_t blen,braw;
        memcpy(&blen,data+stream_off,4); memcpy(&braw,data+stream_off+4,4);
        if(stream_off+8+blen>len||braw>64u*1024*1024){ free(pal); return -1; }
        uint8_t *bbuf=malloc(braw?braw:1);
        if(blen==braw) memcpy(bbuf,data+stream_off+8,braw);
        else if(ZSTD_isError(ZSTD_decompress(bbuf,braw,data+stream_off+8,blen))){
            free(bbuf); free(pal); return -1; }
        lnp=malloc(lng*sizeof(int)); loff=malloc((lng+1)*sizeof(int));
        size_t bp2=0; int tot=0,ok=1;
        for(int g2=0;g2<lng&&ok;g2++){
            int v=0,sh=0; uint8_t bb;
            do{ if(bp2>=braw){ok=0;break;} bb=bbuf[bp2++];
                v|=(bb&127)<<sh; sh+=7; }while(bb&128);
            if(v>np)ok=0;
            lnp[g2]=v; loff[g2]=tot; tot+=v;
            for(int r2=0;r2<v;r2++){
                int vv=0; sh=0;
                do{ if(bp2>=braw){ok=0;break;} bb=bbuf[bp2++];
                    vv|=(bb&127)<<sh; sh+=7; }while(bb&128);
                if(vv>=np)ok=0;
            }
        }
        if(!ok){ free(bbuf); free(pal); free(lnp); free(loff); return -1; }
        loff[lng]=tot;
        llist=malloc((tot?tot:1)*sizeof(int));
        bp2=0;
        for(int g2=0;g2<lng;g2++){
            int v=0,sh=0; uint8_t bb;
            do{ bb=bbuf[bp2++]; v|=(bb&127)<<sh; sh+=7; }while(bb&128);
            for(int r2=0;r2<v;r2++){
                int vv=0; sh=0;
                do{ bb=bbuf[bp2++]; vv|=(bb&127)<<sh; sh+=7; }while(bb&128);
                llist[loff[g2]+r2]=vv;
            }
        }
        free(bbuf);
        stream_off+=8+blen;
    }
    uint16_t **ltrees=NULL;
    if(local&&lreset){
        ltrees=malloc(lng*sizeof(uint16_t*));
        for(int g2=0;g2<lng;g2++){
            int sz=(1<<(pal_bits_for(lnp[g2])+1))-1;
            ltrees[g2]=malloc(sz*2);
            for(int j=0;j<sz;j++)ltrees[g2][j]=2048;
        }
    }
    probs_init();
    uint16_t tok_tree[5][7]; uint16_t *pal_tree=malloc(32767*2); uint16_t dlt_tree[127];
    uint16_t lenp[2][NBIT];
    for(int i=0;i<5;i++)for(int j=0;j<7;j++)tok_tree[i][j]=2048;
    for(int i=0;i<32767;i++)pal_tree[i]=2048;
    for(int i=0;i<127;i++)dlt_tree[i]=2048;
    for(int i=0;i<2;i++)for(int j=0;j<NBIT;j++)lenp[i][j]=2048;
    Dec d; dec_init(&d,data+stream_off,len-stream_off);
    g_adapt_shift=5;
    int prev_tok=4;
    size_t i=0;
    while(i<n){
        int tok=tree_dec(&d,tok_tree[prev_tok],3);
        if(tok>4){ free(pal); return -1; }
        if(tok==0||tok==1){
            int len2=dec_exp(&d,lenp[tok])+1;
            for(int k=0;k<len2&&i<n;k++){
                px[i]=(tok==0)?(k?px[i-1]:px[i]):px[i-w];
                /* tok0 first pixel: value set below via rp sync */
                if(tok==0&&k==0){
                    /* run token repeats current pixel value, which the
                       encoder chose as px[i]; decoder must already know
                       it: it equals previous pixel unless x==0 handled
                       by encoder never emitting run at row start with a
                       new color... see encoder: run is of px[i] itself.
                       To stay decodable, run value = px[i-1] (i>0). */
                    px[i]=i?px[i-1]:0;
                }
                for(int c=0;c<4;c++) rp[c][i]=(px[i]>>(8*c))&0xFF;
                i++;
            }
        } else if(tok==2){
            int pidx;
            if(local){
                int grp=((int)(i/w)/LG)*lgw+((int)(i%w)/LG);
                int rank=tree_dec(&d,lreset?ltrees[grp]:pal_tree,
                                  pal_bits_for(lnp[grp]));
                pidx=(rank<lnp[grp])?llist[loff[grp]+rank]:0;
            } else {
                pidx=tree_dec(&d,pal_tree,pal_bits_for(np));
            }
            px[i]=pal[pidx<np?pidx:0];
            for(int c=0;c<4;c++) rp[c][i]=(px[i]>>(8*c))&0xFF;
            i++;
        } else if(tok==3){
            int didx=tree_dec(&d,dlt_tree,7);
            int x=(int)(i%w), y=(int)(i/w);
            uint32_t v=0;
            for(int c=0;c<4;c++){
                int16_t*pl=rp[c];
                int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0;
                int val=med(a,b,cc)+pal_deltas[didx][c];
                pl[i]=(int16_t)val;
                v|=((uint32_t)(val&0xFF))<<(8*c);
            }
            px[i]=v; i++;
        } else {
            int x=(int)(i%w), y=(int)(i/w);
            uint32_t v=0;
            for(int c=0;c<4;c++){
                int16_t*pl=rp[c];
                int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0,
                    dd=(y&&x+1<w)?pl[i-w+1]:b;
                int sign,ctx=context_of(a,b,cc,dd,&sign);
                int m=dec_residual(&d,c,ctx);
                int res=(m%2==0)?m/2:-(m/2)-1;
                int val=med(a,b,cc)+res*sign;
                pl[i]=(int16_t)val;
                v|=((uint32_t)(val&0xFF))<<(8*c);
            }
            px[i]=v; i++;
        }
        prev_tok=tok;
    }
    free(pal); free(pal_tree); free(lnp); free(llist); free(loff);
    if(ltrees){ for(int g2=0;g2<lng;g2++)free(ltrees[g2]); free(ltrees); }
    for(int c=0;c<4;c++) free(rp[c]);
    return 0;
}
/* NOTE on RUN semantics: encoder emits run only when px[i]==px[i-1]
   (checked in img3_encode_pal2 wrapper logic below via run definition);
   see patch: run counted only if i>0 and px[i]==px[i-1], len includes
   current pixel. Decoder repeats px[i-1]. */

static uint8_t *img3_encode_variant(uint32_t*px,int w,int h,int mask,int param,
                                    size_t*out_len){
    if(mask&IMG3_PAL) return img3_encode_pal(px,w,h,out_len,0,0);
    static const int cfgs_all[3]={0,1,2};
    static const int cfgs_a[1]={0};
    static const int cfgs_af[2]={0,1};
    static const int cfgs_turbo[1]={1};
    const int *cfgs=param==1?cfgs_a:(param==2?cfgs_af:cfgs_all);
    int ncfg=param==1?1:(param==2?2:3);
    if(param==2&&hp_scout_gate("VSCFG1",3)){ cfgs=cfgs_turbo; ncfg=1; }
    uint8_t *best=NULL; size_t best_len=0;
    for(int k=0;k<ncfg;k++){
        size_t len; uint8_t *p=img3_encode_d(px,w,h,mask,cfgs[k],param,&len);
        { char lb[32]; snprintf(lb,sizeof(lb),"img3-m%d-cfg%d",mask,cfgs[k]); hp_prof(lb); }
        fprintf(stderr,"img3 mask=%d cfg=%d len=%zu\n",mask,cfgs[k],len+9);
        if(!best||len<best_len){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
static int img3_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    if(len<1) return -1;
    if(data[0]&IMG3_PAL) return img3_decode_pal(data,len,px,w,h);
    return img3_decode_d(data,len,px,w,h);
}


/* ---------- cjxl-borrows Mode J (work-cjxl2, hdr[3]=10) ----------
   Ideas only, clean-room integer reimplementation (libjxl is BSD-3;
   no libjxl code). Pixel-major interleaved channels (alpha first),
   adaptive binary arithmetic. Mask bits (HP_CJXL):
     1 weighted self-correcting predictor (4 sub-predictors, weights
       from neighbor sub-predictor error sums; offered as a tile/leaf
       predictor choice, not forced -- forced measured much worse)
     2 max_error MA property (bucket of max neighbor |pred error|)
     4 previous-channel MA property (value / residual / both)
     8 per-group local RCT subset, scout-scored per group
    16 leaf offset/multiplier (per-leaf offset + x2/x4 multiplier with
       escape flag, chosen from residual histograms, shipped counted)
    32 histogram clustering (contexts clustered by residual-token
       distribution; shared probs or clustered prob-init only)
   HP_CJXL_TREE=1: meta-adaptive tree over MA properties (channel,
   gradient quantizers, max_error, prev-channel value/residual,
   alpha, tile mode, local diffs, parity) learned on sampled pixels;
   leaf = entropy context, and with HP_CJXL_LEAFPRED=1 (default when
   tree on) leaf also chooses the predictor. HP_CJXL_TILE=1 (default):
   per-16x16-tile per-channel predictor choice (8 modes + weighted).
   Delta/>256 palette + local re-compaction is the separate recomp
   candidate (img3 palette path, hdr[3]=9 data[1]=1).
   All decode arithmetic integer/fixed-point; no float in decode.
   Payload: 20B header + zstd blob (rct map / tree / leaf modes /
   leaf table / cluster assign / prob init, counted) + arith stream
   (tile modes first when tile on, then pixel-major residuals). */
#define CJ_WGT 1
#define CJ_MAXERR 2
#define CJ_PREV 4
#define CJ_RCT 8
#define CJ_LEAF 16
#define CJ_CLUSTER 32
#define CJ_NPROP 12
typedef struct { int mask,adapt,xf,gshift,K,errbn,prevmode,sub,corr,
                 leafmode,clinit,onepass,wc,corrshift,wpower,emode,
                 tile,tree,leafpred,clmode,chmajor,
                 casc_key,casc_setmax,casc_adapt,casc_asplit,
                 casc_warm,casc_xfsplit,casc_escstats; } JCcfg;
/* work-jcasc tournament overrides (set only around jcasc trials,
   reset after; plain Mode J candidate never sees them) */
static int g_jcasc_ovr_on=0, g_jcasc_ovr[6]={0,64,4,0,2,1};
static int g_jcasc_mask_ovr=-1, g_jcasc_xf_ovr=-1, g_jcasc_hyst_ovr=-1;
static int g_jcasc_escstats_ovr=-1;
static void jcasc_parse_env(int v[6]){
    v[0]=2; v[1]=64; v[2]=4; v[3]=0; v[4]=2; v[5]=1;
    const char *e=getenv("HP_JCASC_CFG");
    if(e){ int k=0; const char *p=e;
        while(k<6&&*p){ v[k++]=strtol(p,(char**)&p,10);
                        if(*p==',') p++; } }
}
static JCcfg cj_cfg(int mask_dflt){
    JCcfg c; c.mask=hp_env_int("HP_CJXL",mask_dflt);
    c.adapt=hp_env_int("HP_CJXL_ADAPT",4);
    if(g_hc_adapt_ovr>0) c.adapt=g_hc_adapt_ovr; /* work-hostcost */
    if(g_hc_k_ovr>0) c.K=g_hc_k_ovr;
    c.xf=hp_env_int("HP_CJXL_XF",1);
    c.gshift=hp_env_int("HP_CJXL_GSHIFT",7);
    c.K=hp_env_int("HP_CJXL_K",64);
    c.errbn=hp_env_int("HP_CJXL_ERRBN",4);
    c.prevmode=hp_env_int("HP_CJXL_PREVMODE",0);
    c.sub=hp_env_int("HP_CJXL_SUB",0);
    c.corr=hp_env_int("HP_CJXL_CORR",0);
    c.leafmode=hp_env_int("HP_CJXL_LEAFMODE",0);
    c.clinit=hp_env_int("HP_CJXL_CLINIT",1);
    c.onepass=hp_env_int("HP_CJXL_1PASS",0);
    c.wc=hp_env_int("HP_CJXL_WC",8);
    c.corrshift=hp_env_int("HP_CJXL_CORRSHIFT",1);
    c.wpower=hp_env_int("HP_CJXL_WPOWER",2);
    c.emode=hp_env_int("HP_CJXL_EMODE",0);
    c.tile=hp_env_int("HP_CJXL_TILE",1);
    c.tree=hp_env_int("HP_CJXL_TREE",0);
    c.leafpred=hp_env_int("HP_CJXL_LEAFPRED",1);
    c.clmode=hp_env_int("HP_CJXL_CLMODE",1);
    c.chmajor=hp_env_int("HP_CJXL_CHMAJOR",0);
    c.casc_key=0; c.casc_setmax=64; c.casc_adapt=4;
    c.casc_asplit=0; c.casc_warm=2; c.casc_xfsplit=1;
    c.casc_escstats=hp_env_int("HP_JCASC_ESCSTATS",0);
    if(g_jcasc_escstats_ovr>=0) c.casc_escstats=g_jcasc_escstats_ovr;
    if(g_jcasc_ovr_on){
        c.casc_key=g_jcasc_ovr[0]; c.casc_setmax=g_jcasc_ovr[1];
        c.casc_adapt=g_jcasc_ovr[2]; c.casc_asplit=g_jcasc_ovr[3];
        c.casc_warm=g_jcasc_ovr[4]; c.casc_xfsplit=g_jcasc_ovr[5];
        if(g_jcasc_mask_ovr>=0) c.mask=g_jcasc_mask_ovr;
        if(g_jcasc_xf_ovr>=0) c.xf=g_jcasc_xf_ovr;
    } else if(getenv("HP_JCASC_CFG")){
        int v[6]; jcasc_parse_env(v);
        c.casc_key=v[0]; c.casc_setmax=v[1]; c.casc_adapt=v[2];
        c.casc_asplit=v[3]; c.casc_warm=v[4]; c.casc_xfsplit=v[5];
    }
    return c;
}
static int cj_eb(JCcfg*c){ return (c->mask&CJ_MAXERR)?c->errbn:1; }
static int cj_pb(JCcfg*c){ return (c->mask&CJ_PREV)?(c->prevmode==2?16:4):1; }
static int cj_nctx(JCcfg*c){ return 4*729*cj_eb(c)*cj_pb(c); }
static int cj_nleaf_prod(JCcfg*c){
    int n=4*cj_eb(c)*cj_pb(c);
    return c->leafmode?n*9:n;
}
/* RCT subset: 0 YCoCg-R, 1 subtract-green, 2 identity,
   3 subtract-R, 4 subtract-B. Channel 0 = alpha always. */
static void cj_xf_fwd(int xf,uint32_t px,int v[4]){
    int r=px&0xFF,g=(px>>8)&0xFF,b=(px>>16)&0xFF;
    v[0]=(px>>24)&0xFF;
    switch(xf){
        case 1: v[1]=g; v[2]=r-g; v[3]=b-g; break;
        case 2: v[1]=r; v[2]=g; v[3]=b; break;
        case 3: v[1]=r; v[2]=g-r; v[3]=b-r; break;
        case 4: v[1]=b; v[2]=r-b; v[3]=g-b; break;
        default:{ int co=r-b,t=b+(co>>1),cg=g-t,y=t+(cg>>1);
                  v[1]=y; v[2]=co; v[3]=cg; } break;
    }
}
static uint32_t cj_xf_inv(int xf,int v[4]){
    int r,g,b;
    switch(xf){
        case 1: g=v[1]; r=v[2]+g; b=v[3]+g; break;
        case 2: r=v[1]; g=v[2]; b=v[3]; break;
        case 3: r=v[1]; g=v[2]+r; b=v[3]+r; break;
        case 4: b=v[1]; r=v[2]+b; g=v[3]+b; break;
        default:{ int t=v[1]-(v[3]>>1); g=v[3]+t; b=t-(v[2]>>1); r=b+v[2]; } break;
    }
    return (uint32_t)(r&0xFF)|((uint32_t)(g&0xFF)<<8)|
           ((uint32_t)(b&0xFF)<<16)|((uint32_t)(v[0]&0xFF)<<24);
}
static int cj_paeth(int a,int b,int c){
    int p=a+b-c,pa=abs(p-a),pb=abs(p-b),pc=abs(p-c);
    return (pa<=pb&&pa<=pc)?a:(pb<=pc?b:c);
}
static void cj_subpreds(int sub,int a,int b,int c,int d,int s[4]){
    s[0]=med(a,b,c);
    s[1]=a+b-c;
    if(sub==1){ s[2]=(3*a+b)>>2; s[3]=a; }
    else if(sub==2){ s[2]=(a+b)>>1; s[3]=d; }
    else if(sub==3){ s[1]=(a+b)>>1; s[2]=(3*a+b)>>2; s[3]=(a+3*b)>>2; }
    else if(sub==4){ s[1]=(a+b)>>1; s[2]=a; s[3]=b; }
    else if(sub==5){ s[1]=(2*a+b+d)>>2; s[2]=(a+2*b+d)>>2; s[3]=(a+b)>>1; }
    else { s[2]=((a+b)>>1)+((d-c)/4); s[3]=cj_paeth(a,b,c); }
}
static int cj_errb(int e,int errbn){
    if(errbn==8) return e==0?0:e==1?1:e<=3?2:e<=7?3:e<=15?4:e<=31?5:e<=63?6:7;
    return e==0?0:e<=2?1:e<=8?2:3;
}
typedef struct { int prop,thresh,left,right,ctx; } JCNode;
typedef struct {
    JCcfg cfg; int w,h; size_t n;
    uint8_t *rct; int gw,gh;
    uint8_t *tmodes; int ttw,tth; double *tcost;
    JCNode *tnodes; int ntnode,nleaf_tree;
    uint8_t *leaf_modes;                 /* per tree leaf or NULL */
    int8_t *leaf_off; uint8_t *leaf_mult; int nleaf;
    uint8_t *assign; int Kc;
    uint16_t *probs; uint8_t *touched; int nprob_ctx,nctx_eff;
    uint16_t *flag_prob;
    int *leaf_hist;                      /* [nleaf][129] res clipped */
    int *tok_cnt,*bit_one,*bit_tot;      /* [nctx_eff][24] */
    int collect_leaf,collect_cluster;
    /* tree sample collection */
    uint8_t *samp_props; int16_t *samp_res; size_t nsamp,samp_cap;
    int samp_stride;
    int16_t *planes[4]; int16_t *resprev,*rescur;
    void *casc_state; /* work-jcasc, opaque CascState */
} JCState;
/* cascade core lives in cascade.inc.c (included after Mode J) */
static void *jcasc_new(int setmax,int xfsplit);
static void jcasc_free(void *st);
static int jcasc_enc_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,Enc *enc,uint16_t *P,uint16_t *flag_prob,
    int mult,int r,int val,int ch,int cur[4],int gb,int xf,
    int host_adapt);
static int jcasc_dec_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,Dec *dec,uint16_t *P,uint16_t *flag_prob,
    int mult,int pred,int sign,int off,int ch,int cur[4],int gb,
    int xf,int host_adapt,int *val_out,int *res_out);
static void jcasc_stats(void *st,int key);
static int jcasc_sim_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,uint16_t *P,uint16_t *flag_prob,int mult,
    int r,int val,int ch,int cur[4],int gb,int xf,int host_adapt);
static int cj_group_xf(JCState*s,int x,int y){
    if(!s->rct) return s->cfg.xf;
    int G=1<<s->cfg.gshift;
    return s->rct[(y/G)*s->gw+(x/G)];
}
static void cj_bit_stats(JCState*s,int ctx,int m){
    int *one=&s->bit_one[(size_t)ctx*24],*tot=&s->bit_tot[(size_t)ctx*24];
    tot[0]++; if(m)one[0]++;
    if(!m) return;
    int exp=0; while((1<<(exp+1))<=m)exp++;
    for(int i=0;i<exp;i++){ int p=1+(i<10?i:10); tot[p]++; one[p]++; }
    { int p=1+(exp<10?exp:10); tot[p]++; }
    for(int i=exp-1;i>=0;i--){ int p=12+(i<11?i:11); tot[p]++;
        if((m>>i)&1)one[p]++; }
}
static int cj_tok24(int m){
    if(!m) return 0;
    int e=0; while((1<<(e+1))<=m)e++;
    int t=1+e*2+(m&1); return t>23?23:t;
}
static int cj_tree_leaf(JCState*s,int pr[CJ_NPROP]){
    int node=0;
    for(;;){
        JCNode*nd=&s->tnodes[node];
        if(nd->prop<0) return nd->ctx;
        node=pr[nd->prop]<=nd->thresh?nd->left:nd->right;
    }
}

/* ---------- work-jlm plan + token coding (inside Mode J) ---------- */
typedef struct {
    uint16_t flagp[2048], lenp[24], dyp[24], dxp[24];
    uint16_t lenp2[8][24], p_rep2[2];
    int32_t mix2_w[48]; int lastlen;
    uint32_t *seenset; int since_cov; int32_t mix_w[16];
    uint16_t p_delta, delta_prob[4][24]; int32_t delta;
    uint16_t p_rep,p_dict,p_vert, dictp[15];
    int lastdist; long remain; int dist; int prev_cov;
    uint8_t *seen; /* suffix-pair seen counts, fctx modes 1/2 */
} JlmTok;
static JlmTok g_jlm_tok;
static void jlm_tok_reset(void){
    memset(&g_jlm_tok,0,sizeof(g_jlm_tok));
    { int ti=g_jlm_fctx>=6?40:2048; /* table init near token base rate */
      for(int i=0;i<2048;i++)g_jlm_tok.flagp[i]=(uint16_t)ti; }
    for(int i=0;i<8;i++)for(int j=0;j<24;j++)
        g_jlm_tok.lenp2[i][j]=2048;
    g_jlm_tok.p_rep2[0]=g_jlm_tok.p_rep2[1]=2048;
    g_jlm_tok.lastlen=0;
    { static const int32_t w2[48]={
        -2100,700,250,450,0,0,0,-100,300,-400,0,0,0,0,200,-100,
        0,0,0,-100,0,0,0,0,0,0,0,0,0,0,0,0,
        0,0,0,0,0,0,0,-300,0,0,0,0,0,0,0,0};
      memcpy(g_jlm_tok.mix2_w,w2,sizeof(w2)); }
    if(g_jlm_meter_on){
        g_jlm_m_flag=g_jlm_m_flag0=g_jlm_m_flag1=0;
        g_jlm_m_tok=g_jlm_m_toklen=g_jlm_m_tokdist=0;
        g_jlm_n_flag0=g_jlm_n_flag1=g_jlm_n_elide=0;
        g_jlm_n_seen2=g_jlm_n_seen3=g_jlm_n_feats=0;
    }
    g_jlm_tok.since_cov=999;
    { static const int32_t w0[16]={-1800,600,300,500,0,0,-200,200,
          400,-300,-200,-200,-400,0,0,0};
      memcpy(g_jlm_tok.mix_w,w0,sizeof(w0)); }
    if(g_jlm_fctx>=4)
        g_jlm_tok.seenset=calloc(1<<21,4);
    for(int i=0;i<24;i++)g_jlm_tok.lenp[i]=g_jlm_tok.dyp[i]=
        g_jlm_tok.dxp[i]=2048;
    for(int i=0;i<15;i++)g_jlm_tok.dictp[i]=2048;
    g_jlm_tok.p_rep=g_jlm_tok.p_dict=g_jlm_tok.p_vert=2048;
    g_jlm_tok.p_delta=1024; g_jlm_tok.delta=0;
    for(int i=0;i<4;i++)for(int j=0;j<24;j++)
        g_jlm_tok.delta_prob[i][j]=2048;
    if(g_jlm_fctx==1||g_jlm_fctx==2)
        g_jlm_tok.seen=calloc(1<<16,1);
}
static int jlm_flag_ctx(uint32_t pw,uint32_t pn,uint32_t pnw,
                        uint32_t ppw,int x){
    int seen=0;
    if(g_jlm_tok.seen&&x>=2){
        uint32_t hh=(ppw*0x9E3779B1u)^(pw*0x85EBCA6Bu);
        seen=g_jlm_tok.seen[(hh>>16)&0xFFFF]>0;
    }
    if(g_jlm_fctx==3) return 0;
    if(g_jlm_fctx==2)
        return g_jlm_tok.prev_cov*4+(pw==pn)*2+seen;
    if(g_jlm_fctx==1)
        return seen*16+g_jlm_tok.prev_cov*8+(pw==pn)*4+(pn==pnw)*2
               +(pw==pnw);
    return g_jlm_tok.prev_cov*8+(pw==pn)*4+(pn==pnw)*2+(pw==pnw);
}
static void jlm_seen_insert(uint32_t ppw,uint32_t pw,int x){
    if(g_jlm_tok.seen&&x>=2){
        uint32_t hh=(ppw*0x9E3779B1u)^(pw*0x85EBCA6Bu);
        uint8_t *c=&g_jlm_tok.seen[(hh>>16)&0xFFFF];
        if(*c<255)(*c)++;
    }
}
static uint32_t jlm_gram_hash(uint32_t a,uint32_t b,uint32_t c,int tag){
    uint32_t hh=(a*0x9E3779B1u)^(b*0x85EBCA6Bu)^(c*0xC2B2AE35u)
                ^(uint32_t)(tag*0x27D4EB2Fu);
    hh^=hh>>16; hh*=0x85EBCA6Bu; hh^=hh>>13;
    return hh?hh:1;
}
static int jlm_seenset_query(uint32_t key,int insert){
    if(!g_jlm_tok.seenset) return 0;
    int cap=1<<21, sl=(int)(key&(cap-1));
    while(g_jlm_tok.seenset[sl]&&g_jlm_tok.seenset[sl]!=key)
        sl=(sl+1)&(cap-1);
    int found=g_jlm_tok.seenset[sl]==key;
    if(insert&&!found)g_jlm_tok.seenset[sl]=key;
    return found;
}
/* flag features, decoder-computable; also inserts seen grams */
static void jlm_flag_feats(uint32_t pw,uint32_t pn,uint32_t pnw,
                           uint32_t ppw,uint32_t pppw,int x,int f[16]){
    int seen2=0,seen3=0;
    if(g_jlm_tok.seenset){
        if(x>=2)seen2=jlm_seenset_query(
            jlm_gram_hash(ppw,pw,0,2),1);
        if(x>=3)seen3=jlm_seenset_query(
            jlm_gram_hash(pppw,ppw,pw,3),1);
    }
    int ed=0;
    for(int ch=0;ch<4;ch++)
        ed+=abs((int)((pw>>(8*ch))&255)-(int)((pn>>(8*ch))&255));
    f[0]=1; f[1]=g_jlm_tok.prev_cov; f[2]=seen2; f[3]=seen3;
    f[4]=pw==pn; f[5]=pn==pnw; f[6]=pw==pnw; f[7]=pw!=ppw;
    f[8]=g_jlm_tok.since_cov<=2; f[9]=g_jlm_tok.since_cov>32;
    f[10]=x==0; f[11]=ed>64; f[12]=(pw==pn&&pn==pnw);
    f[13]=ed==0; f[14]=seen3&&pw!=pn; f[15]=g_jlm_tok.since_cov<=8;
    if(g_jlm_meter_on){ g_jlm_n_feats++;
        g_jlm_n_seen2+=seen2; g_jlm_n_seen3+=seen3; }
}
/* jlm2 fctx>=6 features; also inserts seen grams exactly once
   per pixel (same call sites as jlm_flag_feats). Returns table
   ctx via *ctx_out, seen flags via seen_out[2]. */
static void jlm_flag_feats2(uint32_t pw,uint32_t pn,uint32_t pnw,
                            uint32_t pne,uint32_t ppw,uint32_t pppw,
                            int x,int f[48],int*ctx_out,
                            int seen_out[2]){
    int seen2=0,seen3=0;
    if(g_jlm_tok.seenset){
        if(x>=2)seen2=jlm_seenset_query(
            jlm_gram_hash(ppw,pw,0,2),1);
        if(x>=3)seen3=jlm_seenset_query(
            jlm_gram_hash(pppw,ppw,pw,3),1);
    }
    int ed=0,edw=0;
    for(int ch=0;ch<4;ch++){
        ed+=abs((int)((pw>>(8*ch))&255)-(int)((pn>>(8*ch))&255));
        edw+=abs((int)((pw>>(8*ch))&255)-(int)((ppw>>(8*ch))&255));
    }
    int sc=g_jlm_tok.since_cov;
    memset(f,0,48*sizeof(int));
    f[0]=1; f[1]=g_jlm_tok.prev_cov; f[2]=seen2; f[3]=seen3;
    f[4]=pw==pn; f[5]=pn==pnw; f[6]=pw==pnw; f[7]=pw!=ppw;
    f[8]=sc<=2; f[9]=sc>32; f[10]=x==0; f[11]=ed>64;
    f[12]=(pw==pn&&pn==pnw); f[13]=ed==0;
    f[14]=seen3&&pw!=pn; f[15]=sc<=8;
    f[16]=seen2&&!seen3; f[17]=pw==ppw; f[18]=pn==pne;
    f[19]=ed>=1&&ed<=8; f[20]=ed>8&&ed<=32;
    f[21]=ed>32&&ed<=64; f[22]=pw!=ppw&&ppw!=pppw;
    f[23]=(pw>>24)!=255; f[24]=(pw>>24)!=(pn>>24);
    f[25]=sc==1; f[26]=sc==2; f[27]=sc>=3&&sc<=4;
    f[28]=sc>=5&&sc<=8; f[29]=sc>=9&&sc<=16;
    f[30]=sc>=17&&sc<=32; f[31]=sc>=33&&sc<=64; f[32]=sc>64;
    f[33]=g_jlm_tok.lastdist>0&&g_jlm_tok.lastlen>=32;
    f[34]=g_jlm_tok.lastdist>0&&g_jlm_tok.lastlen<8;
    f[35]=x<4; f[36]=pw==pn&&pw!=ppw;
    f[37]=seen3&&g_jlm_tok.prev_cov; f[38]=!seen2;
    f[39]=edw>64; f[40]=edw>=1&&edw<=8; f[41]=pn==ppw;
    f[42]=sc>8&&seen3; f[43]=g_jlm_tok.prev_cov&&pw==pn;
    f[44]=seen2&&sc<=2; f[45]=!seen2&&sc>8;
    f[46]=pw==pn&&pn==pne; f[47]=ed==0&&edw==0;
    int eq=f[4]*4+f[5]*2+f[6];
    int sb=sc==0?0:sc==1?1:sc==2?2:sc<=4?3:sc<=8?4:sc<=16?5:
           sc<=32?6:7;
    int eb=ed==0?0:ed<=8?1:ed<=64?2:3;
    *ctx_out=((((g_jlm_tok.prev_cov*2+seen3)*2+seen2)*8+eq)*8+sb)*4+eb;
    seen_out[0]=seen2; seen_out[1]=seen3;
    if(g_jlm_meter_on){ g_jlm_n_feats++;
        g_jlm_n_seen2+=seen2; g_jlm_n_seen3+=seen3; }
}
static uint16_t jlm_mix2_prob(int f[48],int ctx){
    int score=0;
    for(int k=0;k<48;k++) if(f[k])score+=g_jlm_tok.mix2_w[k];
    int p=2048+score;
    if(p<8)p=8; if(p>4088)p=4088;
    int pt=g_jlm_tok.flagp[ctx];
    p+=((pt-p)>>2);
    if(p<8)p=8; if(p>4088)p=4088;
    return (uint16_t)p;
}
static void jlm_mix2_update(int f[48],int ctx,int bit,uint16_t p){
    int err=(bit<<12)-(int)p;
    for(int k=0;k<48;k++) if(f[k])
        g_jlm_tok.mix2_w[k]+=(err>>6);
    int pt=g_jlm_tok.flagp[ctx];
    pt+=(((bit<<12)-pt)>>5);
    if(pt<8)pt=8; if(pt>4088)pt=4088;
    g_jlm_tok.flagp[ctx]=(uint16_t)pt;
}
static int jlm_flag_ctx4(int f[16]){
    int eq=f[4]*4+f[5]*2+f[6];
    int eb=f[13]?0:f[11]?3:f[4]?1:2;
    return ((f[1]*2+f[3])*8+eq)*4+eb;
}
static uint16_t jlm_mix_prob(int f[16]){
    int score=0;
    for(int k=0;k<16;k++) if(f[k])score+=g_jlm_tok.mix_w[k];
    int p=2048+score;
    if(p<16)p=16; if(p>4080)p=4080;
    return (uint16_t)p;
}
static void jlm_mix_update(int f[16],int bit,uint16_t p){
    int err=(bit<<12)-(int)p;
    static int lr=-1; if(lr<0)lr=hp_env_int("HP_JLM_MIXLR",6);
    for(int k=0;k<16;k++) if(f[k])
        g_jlm_tok.mix_w[k]+=(err>>lr);
}
static void jlm_enc_flag(Enc*enc,int bit,uint32_t pw,uint32_t pn,
                         uint32_t pnw,uint32_t pne,uint32_t ppw,
                         uint32_t pppw,int x){
    if(g_jlm_meter_on){
        if(bit)g_jlm_n_flag1++; else g_jlm_n_flag0++; }
    if(g_jlm_fctx>=6){
        int f[48],ctx,seen[2];
        jlm_flag_feats2(pw,pn,pnw,pne,ppw,pppw,x,f,&ctx,seen);
        if(g_jlm_elide&&!seen[g_jlm_elide-2]){
            /* no possible token (DP restriction): flag elided.
               bit must be 0; counted for meter verification. */
            if(g_jlm_meter_on)g_jlm_n_elide++;
            return;
        }
        uint16_t p=jlm_mix2_prob(f,ctx);
        if(g_jlm_meter_on)
            g_jlm_meter=bit?&g_jlm_m_flag1:&g_jlm_m_flag0;
        enc_bit(enc,&p,bit);
        g_jlm_meter=NULL;
        jlm_mix2_update(f,ctx,bit,p);
        return;
    }
    if(g_jlm_fctx>=4){
        int f[16]; jlm_flag_feats(pw,pn,pnw,ppw,pppw,x,f);
        if(g_jlm_fctx==4){
            if(g_jlm_meter_on)
                g_jlm_meter=bit?&g_jlm_m_flag1:&g_jlm_m_flag0;
            enc_bit(enc,&g_jlm_tok.flagp[jlm_flag_ctx4(f)],bit);
            g_jlm_meter=NULL;
        } else {
            uint16_t p=jlm_mix_prob(f);
            if(g_jlm_meter_on)
                g_jlm_meter=bit?&g_jlm_m_flag1:&g_jlm_m_flag0;
            enc_bit(enc,&p,bit);
            g_jlm_meter=NULL;
            jlm_mix_update(f,bit,p);
        }
    } else {
        if(g_jlm_meter_on)
            g_jlm_meter=bit?&g_jlm_m_flag1:&g_jlm_m_flag0;
        enc_bit(enc,&g_jlm_tok.flagp[
            jlm_flag_ctx(pw,pn,pnw,ppw,x)],bit);
        g_jlm_meter=NULL;
    }
}
static int jlm_dec_flag(Dec*dec,uint32_t pw,uint32_t pn,
                        uint32_t pnw,uint32_t pne,uint32_t ppw,
                        uint32_t pppw,int x){
    if(g_jlm_fctx>=6){
        int f[48],ctx,seen[2];
        jlm_flag_feats2(pw,pn,pnw,pne,ppw,pppw,x,f,&ctx,seen);
        if(g_jlm_elide&&!seen[g_jlm_elide-2]) return 0;
        uint16_t p=jlm_mix2_prob(f,ctx);
        int bit=dec_bit(dec,&p);
        jlm_mix2_update(f,ctx,bit,p);
        return bit;
    }
    if(g_jlm_fctx>=4){
        int f[16]; jlm_flag_feats(pw,pn,pnw,ppw,pppw,x,f);
        if(g_jlm_fctx==4)
            return dec_bit(dec,&g_jlm_tok.flagp[jlm_flag_ctx4(f)]);
        uint16_t p=jlm_mix_prob(f);
        int bit=dec_bit(dec,&p);
        jlm_mix_update(f,bit,p);
        return bit;
    }
    return dec_bit(dec,&g_jlm_tok.flagp[
        jlm_flag_ctx(pw,pn,pnw,ppw,x)]);
}
static int jlm_dict_idx(int dist){
    for(int i=0;i<g_jlm_ndict;i++) if(g_jlm_dict[i]==dist) return i;
    return -1;
}
static int32_t g_jlm_enc_delta=0; static int g_jlm_enc_isdelta=0;
/* jlm2 token v2: exact-only (no delta bit), distance first
   (rep/dict/vert/general as before), then length exp-coded
   with probs by distance class x last-len bucket. */
static void jlm_enc_token2(Enc*enc,int dist,int len,int w){
    int cls=-1;
    if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_tokdist;
    if(g_jlm_tok.lastdist>0){
        enc_bit(enc,&g_jlm_tok.p_rep2[g_jlm_tok.lastdist==w],
                dist==g_jlm_tok.lastdist);
        if(dist==g_jlm_tok.lastdist)cls=0;
    }
    if(cls<0){
        int di=jlm_dict_idx(dist);
        if(g_jlm_ndict>0){
            enc_bit(enc,&g_jlm_tok.p_dict,di>=0);
            if(di>=0){
                int node=0;
                for(int b=3;b>=0;b--){
                    int bit=(di>>b)&1;
                    enc_bit(enc,&g_jlm_tok.dictp[node],bit);
                    node=node*2+1+bit;
                }
                cls=1;
            }
        }
    }
    if(cls<0){
        enc_bit(enc,&g_jlm_tok.p_vert,dist==w);
        if(dist==w)cls=2;
    }
    if(cls<0){
            int dy=dist/w, dx=dist%w;
            if(dx>w/2){ dx-=w; dy+=1; }
            enc_exp(enc,g_jlm_tok.dyp,dy+1);
            int zz=dx>=0?2*dx:-2*dx-1;
        enc_exp(enc,g_jlm_tok.dxp,zz+1);
        cls=3;
    }
    if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_toklen;
    (void)cls; /* len by dist class measured worse, single lenp */
    enc_exp(enc,g_jlm_tok.lenp,len-3);
    g_jlm_meter=NULL;
    g_jlm_tok.lastdist=dist; g_jlm_tok.lastlen=len;
}
static int jlm_dec_token2(Dec*dec,int w,size_t i,size_t n,
                          int*dist_out,int*len_out){
    int dist,cls;
    if(g_jlm_tok.lastdist>0&&
       dec_bit(dec,&g_jlm_tok.p_rep2[g_jlm_tok.lastdist==w])){
        dist=g_jlm_tok.lastdist; cls=0;
    } else if(g_jlm_ndict>0&&dec_bit(dec,&g_jlm_tok.p_dict)){
        int node=0,di=0;
        for(int b=3;b>=0;b--){
            int bit=dec_bit(dec,&g_jlm_tok.dictp[node]);
            di=(di<<1)|bit; node=node*2+1+bit;
        }
        if(di>=g_jlm_ndict) return -1;
        dist=g_jlm_dict[di]; cls=1;
    } else if(dec_bit(dec,&g_jlm_tok.p_vert)){
        dist=w; cls=2;
    } else {
        int dy=dec_exp(dec,g_jlm_tok.dyp)-1;
        int zz=dec_exp(dec,g_jlm_tok.dxp)-1;
        if(dy<0||dy>100000||zz<0||zz>200000) return -1;
        int dx=(zz&1)?-((zz+1)/2):zz/2;
        dist=dy*w+dx; cls=3;
    }
    if(dist<1||(size_t)dist>i) return -1;
    (void)cls;
    int len=dec_exp(dec,g_jlm_tok.lenp)+3;
    if(len<4||(size_t)len>n-i) return -1;
    g_jlm_tok.lastdist=dist; g_jlm_tok.lastlen=len;
    g_jlm_tok.delta=0;
    *dist_out=dist; *len_out=len;
    return 0;
}
static void jlm_enc_token(Enc*enc,int dist,int len,int w){
    if(g_jlm_fctx>=6){ jlm_enc_token2(enc,dist,len,w); return; }
    if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_toklen;
    enc_exp(enc,g_jlm_tok.lenp,len-3);
    if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_tokdist;
    enc_bit(enc,&g_jlm_tok.p_delta,g_jlm_enc_isdelta);
    if(g_jlm_tok.lastdist>0){
        int rep=dist==g_jlm_tok.lastdist;
        enc_bit(enc,&g_jlm_tok.p_rep,rep);
        if(rep) goto jlm_delta_out;
    }
    int di=jlm_dict_idx(dist);
    if(g_jlm_ndict>0){
        enc_bit(enc,&g_jlm_tok.p_dict,di>=0);
        if(di>=0){
            int node=0;
            for(int b=3;b>=0;b--){
                int bit=(di>>b)&1;
                enc_bit(enc,&g_jlm_tok.dictp[node],bit);
                node=node*2+1+bit;
            }
            goto jlm_delta_out;
        }
    }
    int vert=dist==w;
    enc_bit(enc,&g_jlm_tok.p_vert,vert);
    if(!vert){
        int dy=dist/w, dx=dist%w;
        if(dx>w/2){ dx-=w; dy+=1; }
        enc_exp(enc,g_jlm_tok.dyp,dy+1);
        int zz=dx>=0?2*dx:-2*dx-1;
        enc_exp(enc,g_jlm_tok.dxp,zz+1);
    }
jlm_delta_out:
    g_jlm_tok.lastdist=dist; g_jlm_tok.lastlen=len;
    g_jlm_meter=NULL;
    if(g_jlm_enc_isdelta){
        for(int ch=0;ch<4;ch++){
            int d=(int8_t)((g_jlm_enc_delta>>(8*ch))&255);
            int zz=d>=0?2*d:-2*d-1;
            enc_exp(enc,g_jlm_tok.delta_prob[ch],zz+1);
        }
    }
}
static int jlm_dec_token(Dec*dec,int w,size_t i,size_t n,
                         int*dist_out,int*len_out){
    if(g_jlm_fctx>=6)
        return jlm_dec_token2(dec,w,i,n,dist_out,len_out);
    int len=dec_exp(dec,g_jlm_tok.lenp)+3;
    if(len<4||(size_t)len>n-i) return -1;
    int isdelta=dec_bit(dec,&g_jlm_tok.p_delta);
    int dist;
    if(g_jlm_tok.lastdist>0&&dec_bit(dec,&g_jlm_tok.p_rep)){
        dist=g_jlm_tok.lastdist;
    } else if(g_jlm_ndict>0&&dec_bit(dec,&g_jlm_tok.p_dict)){
        int node=0,di=0;
        for(int b=3;b>=0;b--){
            int bit=dec_bit(dec,&g_jlm_tok.dictp[node]);
            di=(di<<1)|bit; node=node*2+1+bit;
        }
        if(di>=g_jlm_ndict) return -1;
        dist=g_jlm_dict[di];
    } else if(dec_bit(dec,&g_jlm_tok.p_vert)){
        dist=w;
    } else {
        int dy=dec_exp(dec,g_jlm_tok.dyp)-1;
        int zz=dec_exp(dec,g_jlm_tok.dxp)-1;
        if(dy<0||dy>100000||zz<0||zz>200000) return -1;
        int dx=(zz&1)?-((zz+1)/2):zz/2;
        dist=dy*w+dx;
    }
    if(dist<1||(size_t)dist>i) return -1;
    g_jlm_tok.lastdist=dist; g_jlm_tok.lastlen=len;
    g_jlm_tok.delta=0;
    if(isdelta){
        int32_t pk=0;
        for(int ch=0;ch<4;ch++){
            int zz=dec_exp(dec,g_jlm_tok.delta_prob[ch])-1;
            if(zz<0||zz>510) return -1;
            int d=(zz&1)?-((zz+1)/2):zz/2;
            pk|=(int32_t)(d&255)<<(8*ch);
        }
        g_jlm_tok.delta=pk;
    }
    *dist_out=dist; *len_out=len;
    return 0;
}
static uint32_t jlm_recon(uint32_t src,int32_t delta){
    if(!delta) return src;
    uint32_t out=0;
    for(int ch=0;ch<4;ch++){
        int v=(int)((src>>(8*ch))&255)+(int8_t)((delta>>(8*ch))&255);
        out|=(uint32_t)(v&255)<<(8*ch);
    }
    return out;
}
/* virtual adaptation: covered pixels update residual probs
   exactly as if coded (decoder knows values, no bits emitted),
   so literal contexts evolve identically to plain Mode J */
static void jlm_sim_bit(uint16_t*prob,int bit){
    int p=*prob;
    if(g_jlm_meter){ double pp=p/4096.0;
        *g_jlm_meter+=-log2(bit?pp:1.0-pp); }
    p+=(int)((((bit<<12)-p)*g_adapt_num)>>g_adapt_shift);
    if(p<g_prob_floor)p=g_prob_floor;
    if(p>4096-g_prob_floor)p=4096-g_prob_floor;
    *prob=(uint16_t)p;
}
static void jlm_sim_residual(uint16_t*P,int m){
    if(m==0){ jlm_sim_bit(&P[0],0); return; }
    jlm_sim_bit(&P[0],1);
    int exp=0; while((1<<(exp+1))<=m)exp++;
    for(int i=0;i<exp;i++)jlm_sim_bit(&P[1+(i<10?i:10)],1);
    jlm_sim_bit(&P[1+(exp<10?exp:10)],0);
    for(int i=exp-1;i>=0;i--)
        jlm_sim_bit(&P[12+(i<11?i:11)],(m>>i)&1);
}
/* literal-cost proxy (bits): xf1 MED residuals, calibrated scale */
static float *jlm_lit_cost(uint32_t*px,int w,int h){
    size_t n=(size_t)w*h;
    float *lit=malloc(n*sizeof(float));
    double scale=hp_env_int("HP_JLM_LITSCALE",100)/100.0;
    double zc=hp_env_int("HP_JLM_ZCOST",35)/100.0;
    static double lg[1024]; static int lg_init=0;
    if(!lg_init){ lg_init=1; for(int i=0;i<1024;i++)lg[i]=log2(1.0+i); }
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x;
        uint32_t P[4]={px[i],x?px[i-1]:(y?px[i-w]:0),
                       y?px[i-w]:(x?px[i-1]:0),
                       (x&&y)?px[i-w-1]:(y?px[i-w]:0)};
        int V[4][4];
        for(int k=0;k<4;k++){ uint32_t p=P[k];
            int r=p&255,g=(p>>8)&255,b=(p>>16)&255;
            V[k][0]=(p>>24)&255; V[k][1]=g; V[k][2]=r-g; V[k][3]=b-g; }
        double c=0;
        for(int ch=0;ch<4;ch++){
            int r=abs(V[0][ch]-med(V[1][ch],V[2][ch],V[3][ch]));
            c+=r==0?(ch==0?0.02:zc):1.2+lg[r<1023?r:1023];
        }
        if(c>26)c=26;
        lit[i]=(float)(c*scale);
    }
    return lit;
}
static float jlm_dist_cost(int dist,int w,int lastdist){
    if(dist==lastdist&&dist>0) return 1.5f;
    if(jlm_dict_idx(dist)>=0) return 6.5f;
    if(dist==w) return 3.0f;
    int dy=dist/w, dx=dist%w;
    if(dx>w/2){ dx-=w; dy+=1; }
    int zz=dx>=0?2*dx:-2*dx-1;
    float c=4.0f;
    c+=dy?1.6f*(31-__builtin_clz((unsigned)dy))+1.0f:1.0f;
    c+=zz?1.6f*(31-__builtin_clz((unsigned)zz))+1.0f:1.0f;
    return c*hp_env_int("HP_JLM_DISTSCALE",100)/100.0f;
}
#define JLM_HASH(px,i) ((((px[i]*0x9E3779B1u)^(px[i+1]*0x85EBCA6Bu)^ \
    (px[i+2]*0xC2B2AE35u)^(px[i+3]*0x27D4EB2Fu))>>12)&((1<<20)-1))
/* start i, context k=g_jlm_elide: hash px[i-k..i+3] (i>=k) */
static int jlm_hash_el(uint32_t*px,size_t i){
    uint32_t hh=0x9E3779B1u;
    for(int t=-g_jlm_elide;t<4;t++){
        hh^=px[(size_t)((long)i+t)]*0x85EBCA6Bu;
        hh=(hh<<7)|(hh>>25);
    }
    return (int)((hh>>12)&((1<<20)-1));
}
#define JLM_HASH_AT(px,i) (g_jlm_elide&&(i)>=(size_t)g_jlm_elide? \
    jlm_hash_el(px,i):JLM_HASH(px,i))
static int32_t jlm_px_delta(uint32_t a,uint32_t b){
    int32_t pk=0;
    for(int ch=0;ch<4;ch++){
        int d=(int)((a>>(8*ch))&255)-(int)((b>>(8*ch))&255);
        if(d<-127||d>127) return 0; /* not representable: no match
                                       unless exact (d=0 all ch) */
        pk|=(int32_t)(d&255)<<(8*ch);
    }
    return pk;
}
static int jlm_diff_hash(uint32_t*px,size_t i){
    /* uint32-sub signature: cheap, collisions filtered by
       exact per-channel delta extension */
    uint32_t hh=((px[i+1]-px[i])*0x9E3779B1u)^
                ((px[i+2]-px[i+1])*0x85EBCA6Bu)^
                ((px[i+3]-px[i+2])*0xC2B2AE35u);
    return (int)((hh>>12)&((1<<20)-1));
}
/* Build plan into g_jlm_cover/tokdist/toklen + dict.
   Returns token count, or -1 on alloc failure. */
static long jlm_build_plan(uint32_t*px,int w,int h){
    size_t n=(size_t)w*h;
    int minlen=hp_env_int("HP_JLM_MINLEN",4);
    if(minlen<4)minlen=4; if(minlen>64)minlen=64;
    int maxlen=hp_env_int("HP_JLM_MAXLEN",4096);
    int chain=hp_env_int("HP_JLM_CHAIN",hp_tier_env()==0?128:48);
    int jlm2=hp_env_int("HP_JLM2",0);
    float flagtok=hp_env_int("HP_JLM_FLAGTOK",jlm2?400:400)/100.0f;
    float flaglit=hp_env_int("HP_JLM_FLAGLIT",jlm2?0:30)/100.0f;
    float pen=hp_env_int("HP_JLM_PEN",jlm2?350:700)/100.0f;
    float *lit;
    if(g_jlm_litbits){
        lit=malloc(n*sizeof(float));
        double sc=hp_env_int("HP_JLM_LITSCALE",100)/100.0;
        for(size_t i2=0;i2<n;i2++)lit[i2]=(float)(g_jlm_litbits[i2]*sc);
    } else lit=jlm_lit_cost(px,w,h);
    int32_t *head=malloc((1<<20)*4),*prev=malloc(n*4);
    int32_t *head2=malloc((1<<20)*4),*prev2=malloc(n*4);
    int use_delta=hp_env_int("HP_JLM_DELTA",0); /* merge8: exact-only default */
    if(g_jlm_fctx>=6)use_delta=0; /* jlm2 token v2 is exact-only */
    float dpen=hp_env_int("HP_JLM_DPEN",1600)/100.0f;
    float *dp=malloc((n+1)*sizeof(float));
    int32_t *pred=calloc(n+1,4),*pred_dist=calloc(n+1,4);
    int32_t *pred_delta=calloc(n+1,4);
    int32_t *lastd=calloc(n+1,4);
    if(!lit||!head||!prev||!head2||!prev2||!dp||!pred||!pred_dist||
       !pred_delta||!lastd) return -1;
    /* greedy pre-pass for dictionary distances */
    g_jlm_ndict=0;
    if(hp_env_int("HP_JLM_DICT",1)){
        for(int i=0;i<(1<<20);i++)head[i]=-1;
        /* freq via open addressing on dist */
        int fcap=1<<15; int *fkey=calloc(fcap,4),*fcnt=calloc(fcap,4);
        size_t ins=0,i=0;
        while(i<n){
            while(ins<i){ if(ins+3<n){ int hh=JLM_HASH_AT(px,ins);
                prev[ins]=head[hh]; head[hh]=(int32_t)ins; } ins++; }
            int bl=0,bd=0;
            if(i+3<n&&(!g_jlm_elide||i>=(size_t)g_jlm_elide)){
                int chn=0;
                for(int32_t j=head[JLM_HASH_AT(px,i)];j>=0&&chn<32;
                    j=prev[j],chn++){
                    if(memcmp(px+i,px+j,16))continue;
                    if(g_jlm_elide&&(j<g_jlm_elide||
                       (int)(i%(size_t)w)<g_jlm_elide||
                       memcmp(px+j-g_jlm_elide,px+i-g_jlm_elide,
                              g_jlm_elide*4)))continue;
                    size_t ml=n-i; if(ml>(size_t)maxlen)ml=maxlen;
                    size_t l=4; while(l<ml&&px[i+l]==px[j+l])l++;
                    if((int)l>bl){ bl=(int)l; bd=(int)(i-j); }
                } }
            if(bl>=minlen){
                int s=(bd*2654435761u>>17)&(fcap-1);
                while(fkey[s]&&fkey[s]!=bd)s=(s+1)&(fcap-1);
                fkey[s]=bd; fcnt[s]++;
                i+=bl;
            } else i++;
        }
        for(int k=0;k<16;k++){
            int best=-1,bc=2; /* need >=3 uses */
            for(int s=0;s<fcap;s++)
                if(fkey[s]&&fcnt[s]>bc){ bc=fcnt[s]; best=fkey[s]; }
            if(best<0)break;
            g_jlm_dict[g_jlm_ndict++]=best;
            int s=(best*2654435761u>>17)&(fcap-1);
            while(fkey[s]!=best)s=(s+1)&(fcap-1);
            fcnt[s]=0;
        }
        free(fkey); free(fcnt);
    }
    /* DP */
    for(int i=0;i<(1<<20);i++)head[i]=head2[i]=-1;
    for(size_t i=0;i<=n;i++)dp[i]=1e30f;
    dp[0]=0;
    size_t ins=0;
    int cand_d[12],cand_l[12]; int32_t cand_delta[12];
    for(size_t i=0;i<n;i++){
        while(ins<i){ if(ins+3<n){ int hh=JLM_HASH_AT(px,ins);
            prev[ins]=head[hh]; head[hh]=(int32_t)ins;
            if(use_delta){ int hh2=jlm_diff_hash(px,ins);
                prev2[ins]=head2[hh2]; head2[hh2]=(int32_t)ins; }
            } ins++; }
        if(dp[i]>=1e29f) continue;
        float litc=dp[i]+lit[i]+flaglit;
        if(litc<dp[i+1]){ dp[i+1]=litc; pred[i+1]=(int32_t)i;
                          pred_dist[i+1]=0; lastd[i+1]=lastd[i]; }
        if(i+3>=n) continue;
        int nc=0,chn=0;
        for(int32_t j=(!g_jlm_elide||i>=(size_t)g_jlm_elide)?
                head[JLM_HASH_AT(px,i)]:-1;j>=0&&chn<chain;
            j=prev[j],chn++){
            if(memcmp(px+i,px+j,16))continue;
            if(g_jlm_elide&&(j<g_jlm_elide||
               (int)(i%(size_t)w)<g_jlm_elide||
               memcmp(px+j-g_jlm_elide,px+i-g_jlm_elide,
                      g_jlm_elide*4)))continue;
            size_t ml=n-i; if(ml>(size_t)maxlen)ml=maxlen;
            size_t l=4; while(l<ml&&px[i+l]==px[j+l])l++;
            if((int)l<minlen)continue;
            int dist=(int)(i-j);
            float dc=jlm_dist_cost(dist,w,lastd[i]);
            int dom=0;
            for(int k=0;k<nc;k++)
                if(cand_l[k]>=(int)l&&
                   jlm_dist_cost(cand_d[k],w,lastd[i])+
                   (cand_delta[k]?dpen:0)<=dc){dom=1;break;}
            if(dom)continue;
            int m=0;
            for(int k=0;k<nc;k++)
                if(!((int)l>=cand_l[k]&&dc<=
                      jlm_dist_cost(cand_d[k],w,lastd[i])+
                      (cand_delta[k]?dpen:0))){
                    cand_d[m]=cand_d[k]; cand_l[m]=cand_l[k];
                    cand_delta[m]=cand_delta[k]; m++; }
            nc=m;
            if(nc<12){ cand_d[nc]=dist; cand_l[nc]=(int)l;
                       cand_delta[nc]=0; nc++; }
            if((int)l>=maxlen)break;
        }
        if(use_delta){
            int chn=0;
            for(int32_t j=head2[jlm_diff_hash(px,i)];j>=0&&
                chn<chain/2;j=prev2[j],chn++){
                int32_t delta=jlm_px_delta(px[i],px[j]);
                if(!delta) continue; /* exact handled above */
                if(g_jlm_elide&&(j<g_jlm_elide||
                   (int)(i%(size_t)w)<g_jlm_elide||
                   memcmp(px+j-g_jlm_elide,px+i-g_jlm_elide,
                          g_jlm_elide*4)))continue;
                size_t ml=n-i; if(ml>(size_t)maxlen)ml=maxlen;
                size_t l=1;
                while(l<ml&&jlm_px_delta(px[i+l],px[j+l])==delta)l++;
                if((int)l<minlen)continue;
                int dist=(int)(i-j);
                float dc=jlm_dist_cost(dist,w,lastd[i])+dpen;
                int dom=0;
                for(int k=0;k<nc;k++)
                    if(cand_l[k]>=(int)l&&
                       jlm_dist_cost(cand_d[k],w,lastd[i])+
                       (cand_delta[k]?dpen:0)<=dc){dom=1;break;}
                if(dom)continue;
                int m=0;
                for(int k=0;k<nc;k++)
                    if(!((int)l>=cand_l[k]&&dc<=
                          jlm_dist_cost(cand_d[k],w,lastd[i])+
                          (cand_delta[k]?dpen:0))){
                        cand_d[m]=cand_d[k]; cand_l[m]=cand_l[k];
                        cand_delta[m]=cand_delta[k]; m++; }
                nc=m;
                if(nc<12){ cand_d[nc]=dist; cand_l[nc]=(int)l;
                           cand_delta[nc]=delta; nc++; }
            }
        }
        for(int k=0;k<nc;k++){
            float dc=jlm_dist_cost(cand_d[k],w,lastd[i])+
                     (cand_delta[k]?dpen:0);
            int L=cand_l[k];
            int opts[8]={L,L*3/4,L/2,64,32,16,8,minlen};
            for(int o=0;o<8;o++){
                int l=opts[o];
                if(l<minlen||l>L)continue;
                int dup=0; for(int q=0;q<o;q++)if(opts[q]==l)dup=1;
                if(dup)continue;
                float lc=1.0f+1.6f*(31-__builtin_clz((unsigned)(l-3)));
                float c=dp[i]+flagtok+pen+dc+lc;
                if(c<dp[i+l]){
                    dp[i+l]=c; pred[i+l]=(int32_t)i;
                    pred_dist[i+l]=cand_d[k];
                    pred_delta[i+l]=cand_delta[k];
                    lastd[i+l]=cand_d[k];
                }
            }
        }
    }
    /* backtrack via predecessor arrays */
    free(g_jlm_cover); free(g_jlm_tokdist); free(g_jlm_toklen);
    g_jlm_cover=malloc(n*4); g_jlm_tokdist=calloc(n,4);
    g_jlm_toklen=calloc(n,4);
    free(g_jlm_tokdelta); free(g_jlm_coverdelta);
    g_jlm_tokdelta=calloc(n,4); g_jlm_coverdelta=calloc(n,4);
    for(size_t i=0;i<n;i++)g_jlm_cover[i]=-1;
    long ntok=0,cov=0;
    size_t i=n;
    while(i>0){
        size_t s=(size_t)pred[i];
        if(s>=i) s=i-1; /* safety, should not happen */
        if(pred_dist[i]>0){
            int l=(int)(i-s);
            g_jlm_tokdist[s]=pred_dist[i];
            g_jlm_toklen[s]=l;
            g_jlm_tokdelta[s]=pred_delta[i];
            for(int k=0;k<l;k++){
                g_jlm_cover[s+k]=(int32_t)(s+k-pred_dist[i]);
                g_jlm_coverdelta[s+k]=pred_delta[i];
            }
            ntok++; cov+=l;
        }
        i=s;
    }
    if(getenv("HP_JLM_DUMP")){
        FILE*df=fopen(getenv("HP_JLM_DUMP"),"wb");
        if(df){ fwrite(lit,4,n,df); fwrite(g_jlm_tokdist,4,n,df);
                fwrite(g_jlm_toklen,4,n,df); fclose(df); }
    }
    fprintf(stderr,"jlm plan tok=%ld cov=%.3f ndict=%d dpbytes=%.0f\n",
            ntok,(double)cov/n,g_jlm_ndict,dp[n]/8.0);
    free(lit); free(head); free(prev); free(head2); free(prev2);
    free(dp);
    free(pred); free(pred_dist); free(pred_delta); free(lastd);
    return ntok;
}
static void jlm_free_plan(void){
    free(g_jlm_cover); free(g_jlm_tokdist); free(g_jlm_toklen);
    free(g_jlm_tokdelta); free(g_jlm_coverdelta);
    g_jlm_cover=NULL; g_jlm_tokdist=NULL; g_jlm_toklen=NULL;
    g_jlm_tokdelta=NULL; g_jlm_coverdelta=NULL;
    free(g_jlm_tok.seen); g_jlm_tok.seen=NULL;
    free(g_jlm_tok.seenset); g_jlm_tok.seenset=NULL;
}

/* One pixel-major pass. mode 0=stats, 1=encode, 2=decode,
   3=tile scoring, 4=tree sample collection. */
static int cj_pass(JCState*s,uint32_t*px,Enc*enc,Dec*dec,int mode){
    JCcfg*c=&s->cfg; int w=s->w,h=s->h;
    int EB=cj_eb(c),PB=cj_pb(c);
    uint8_t *ae_cur=calloc((size_t)16*w,1),*ae_prev=calloc((size_t)16*w,1);
    int8_t *se_cur=calloc((size_t)16*w,1),*se_prev=calloc((size_t)16*w,1);
    uint8_t *we_cur=calloc((size_t)4*w,1),*we_prev=calloc((size_t)4*w,1);
    if(!ae_cur||!ae_prev||!se_cur||!se_prev||!we_cur||!we_prev) return -1;
    uint16_t *simP=NULL,*simFlag=NULL;
    if((mode==1||mode==2)&&c->casc_key>0)
        s->casc_state=jcasc_new(c->casc_setmax,c->casc_xfsplit);
    if(mode==0&&c->casc_key>0&&c->casc_escstats){
        /* simulate cascade cheaper-of with plain-init host probs;
           leaf/cluster stats then describe escaped residuals only */
        s->casc_state=jcasc_new(c->casc_setmax,c->casc_xfsplit);
        simP=malloc((size_t)s->nctx_eff*24*2);
        simFlag=malloc((size_t)s->nleaf*2);
        for(size_t q=0;q<(size_t)s->nctx_eff*24;q++)simP[q]=2048;
        for(int q=0;q<s->nleaf;q++)simFlag[q]=2048;
    }
    long dbg_abs[4]={0,0,0,0},dbg_zero[4]={0,0,0,0};
    static double logtab[1024]; static int lt_init=0;
    if(!lt_init){ lt_init=1; for(int q=0;q<1024;q++)logtab[q]=log2(1.0+q); }
    int jlm_on=(g_jlm_trial||g_jlm_decode)&&!c->chmajor;
    if(jlm_on&&(mode==1||mode==2)) jlm_tok_reset();
    int niter=c->chmajor?4:1;
    for(int iter=0;iter<niter;iter++){
      if(c->chmajor){
        memset(ae_cur,0,(size_t)16*w); memset(ae_prev,0,(size_t)16*w);
        memset(se_cur,0,(size_t)16*w); memset(se_prev,0,(size_t)16*w);
        memset(we_cur,0,(size_t)4*w); memset(we_prev,0,(size_t)4*w);
      }
    for(int y=0;y<h;y++){
        for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int xf=cj_group_xf(s,x,y);
            uint32_t pw=x?px[i-1]:(y?px[i-w]:0);
            uint32_t pn=y?px[i-w]:pw;
            uint32_t pnw=(x&&y)?px[i-w-1]:pn;
            uint32_t pne=(y&&x+1<w)?px[i-w+1]:pn;
            int vw[4],vn[4],vnw[4],vne[4],cur[4]={0,0,0,0};
            if(c->chmajor){
                for(int q=0;q<4;q++){
                    vw[q]=x?s->planes[q][i-1]:(y?s->planes[q][i-w]:0);
                    vn[q]=y?s->planes[q][i-w]:vw[q];
                    vnw[q]=(x&&y)?s->planes[q][i-w-1]:vn[q];
                    vne[q]=(y&&x+1<w)?s->planes[q][i-w+1]:vn[q];
                    cur[q]=s->planes[q][i];
                }
            } else {
                cj_xf_fwd(xf,pw,vw); cj_xf_fwd(xf,pn,vn);
                cj_xf_fwd(xf,pnw,vnw); cj_xf_fwd(xf,pne,vne);
                if(mode!=2) cj_xf_fwd(xf,px[i],cur);
            }
            int prev_res=0;
            int casc_gbv=0;
            int jlm_cov=0; int jlm_srcv[4]={0,0,0,0};
            if(!jlm_on&&g_jlm_meter_class&&mode==1)
                jlm_cov=g_jlm_cover&&g_jlm_cover[i]>=0;
            if(jlm_on){
                uint32_t ppw=x>=2?px[i-2]:pw;
                uint32_t pppw=x>=3?px[i-3]:ppw;
                if(mode==1){
                    if(g_jlm_tokdist&&g_jlm_tokdist[i]>0){
                        jlm_enc_flag(enc,1,pw,pn,pnw,pne,ppw,pppw,x);
                        g_jlm_enc_isdelta=g_jlm_tokdelta&&
                            g_jlm_tokdelta[i]!=0;
                        g_jlm_enc_delta=g_jlm_tokdelta?
                            g_jlm_tokdelta[i]:0;
                        g_jlm_meter=&g_jlm_m_tok;
                        jlm_enc_token(enc,g_jlm_tokdist[i],
                                      g_jlm_toklen[i],w);
                        g_jlm_meter=NULL;
                    } else if(!(g_jlm_cover&&g_jlm_cover[i]>=0)){
                        jlm_enc_flag(enc,0,pw,pn,pnw,pne,ppw,pppw,x);
                    }
                    jlm_cov=g_jlm_cover&&g_jlm_cover[i]>=0;
                    if(jlm_cov) cj_xf_fwd(xf,jlm_recon(
                        px[g_jlm_cover[i]],
                        g_jlm_coverdelta?g_jlm_coverdelta[i]:0),
                        jlm_srcv);
                } else if(mode==2){
                    if(g_jlm_tok.remain>0){
                        jlm_cov=1; g_jlm_tok.remain--;
                    } else if(jlm_dec_flag(dec,pw,pn,pnw,pne,ppw,pppw,x)){
                        int dd=0,ll=0;
                        if(jlm_dec_token(dec,w,i,s->n,&dd,&ll))
                            goto casc_fail;
                        g_jlm_tok.dist=dd;
                        g_jlm_tok.remain=ll-1;
                        jlm_cov=1;
                    }
                    if(jlm_cov)
                        cj_xf_fwd(xf,jlm_recon(px[i-g_jlm_tok.dist],
                                               g_jlm_tok.delta),
                                  jlm_srcv);
                } else {
                    jlm_cov=g_jlm_cover&&g_jlm_cover[i]>=0;
                    if(jlm_cov) cj_xf_fwd(xf,jlm_recon(
                        px[g_jlm_cover[i]],
                        g_jlm_coverdelta?g_jlm_coverdelta[i]:0),
                        jlm_srcv);
                }
                if(mode==1||mode==2){
                    jlm_seen_insert(ppw,pw,x);
                    if(g_jlm_fctx>=6&&jlm_cov){
                        int f[48],ctx,seen[2];
                        jlm_flag_feats2(pw,pn,pnw,pne,ppw,pppw,x,f,
                                        &ctx,seen);
                    } else if(g_jlm_fctx>=4&&jlm_cov){
                        int f[16];
                        jlm_flag_feats(pw,pn,pnw,ppw,pppw,x,f);
                    }
                    g_jlm_tok.prev_cov=jlm_cov;
                    g_jlm_tok.since_cov=jlm_cov?0:
                        g_jlm_tok.since_cov+1;
                }
            }
            if(s->casc_state){
                int aA=x?(int)(px[i-1]>>24):0,
                    bA=y?(int)(px[i-w]>>24):0,
                    cA=(x&&y)?(int)(px[i-w-1]>>24):0,
                    dA=(y&&x+1<w)?(int)(px[i-w+1]>>24):bA;
                int g1=abs(dA-bA),g2=abs(bA-cA),g3=abs(cA-aA);
                int gm=g1>g2?(g1>g3?g1:g3):(g2>g3?g2:g3);
                casc_gbv=gm<=2?0:gm<=8?1:gm<=32?2:3;
            }
            for(int chi=0;chi<(c->chmajor?1:4);chi++){
                int ch=c->chmajor?iter:chi;
                if(c->chmajor) prev_res=(ch&&s->resprev)?s->resprev[i]:0;
                int a=vw[ch],b=vn[ch],cc=vnw[ch],d=vne[ch];
                int sign,grad=context_of_q(a,b,cc,d,&sign,6);
                int sp[4]; cj_subpreds(c->sub,a,b,cc,d,sp);
                int cand[9];
                cand[0]=sp[0]; cand[1]=a; cand[2]=b; cand[3]=(a+b)>>1;
                cand[4]=a+b-cc; cand[5]=cj_paeth(a,b,cc); cand[6]=d;
                cand[7]=(a+2*b)/3; cand[8]=sp[0];
                /* max_error property */
                int maxerr=0;
                { size_t base=(size_t)ch*w;
                  int ew=x?we_cur[base+x-1]:we_prev[base+x];
                  int en=we_prev[base+x];
                  int enw=x?we_prev[base+x-1]:en;
                  int ene=(x+1<w)?we_prev[base+x+1]:en;
                  maxerr=ew; if(en>maxerr)maxerr=en;
                  if(enw>maxerr)maxerr=enw; if(ene>maxerr)maxerr=ene; }
                int errb_all=cj_errb(maxerr,4);
                int errb=(c->mask&CJ_MAXERR)?cj_errb(maxerr,c->errbn):0;
                int valb,resb=cj_errb(abs(prev_res),4);
                if(ch==0) valb=(vw[0]>>6)&3;
                else if(ch==1) valb=(cur[0]>>6)&3;
                else if(ch==2) valb=(cur[1]>>6)&3;
                else valb=cur[2]<-16?0:cur[2]<0?1:cur[2]<16?2:3;
                int prevb=0;
                if(c->mask&CJ_PREV)
                    prevb=c->prevmode==0?valb:c->prevmode==1?resb:valb*4+resb;
                int tmode=0,tt=0;
                if(s->tmodes){ tt=((ch*s->tth+y/16)*s->ttw+x/16);
                               tmode=s->tmodes[tt]; }
                int pr[CJ_NPROP];
                pr[0]=ch; pr[1]=grad/81; pr[2]=(grad/9)%9; pr[3]=grad%9;
                pr[4]=errb_all; pr[5]=valb; pr[6]=resb;
                pr[7]=ch==0?((vw[0]>>6)&3):((cur[0]>>6)&3);
                pr[8]=tmode;
                pr[9]=cj_errb(abs(a-b),4);
                pr[10]=(x&1)|((y&1)<<1);
                pr[11]=(a-b)<-8?0:(a-b)<0?1:(a-b)<8?2:3;
                int leaf_tree=-1;
                if(s->tnodes) leaf_tree=cj_tree_leaf(s,pr);
                /* chosen predictor mode */
                int pmode;
                if(mode==3||mode==4) pmode=s->tmodes?tmode:0;
                else if(s->leaf_modes&&leaf_tree>=0)
                    pmode=s->leaf_modes[leaf_tree];
                else if(s->tmodes) pmode=tmode;
                else if(c->mask&CJ_WGT) pmode=8;
                else pmode=0;
                /* weighted predictor, computed only when needed */
                if((c->mask&CJ_WGT)&&(pmode==8||mode==3||mode==4)){
                    int64_t num=0,den=0,cnum=0;
                    for(int k=0;k<4;k++){
                        size_t base=((size_t)k*4+ch)*w;
                        int ew=x?ae_cur[base+x-1]:ae_prev[base+x];
                        int en=ae_prev[base+x];
                        int enw=x?ae_prev[base+x-1]:en;
                        int ene=(x+1<w)?ae_prev[base+x+1]:en;
                        int E=c->emode==1?ew+en:c->emode==2?
                            (ew>en?ew:en):ew+en+enw+ene;
                        if(c->emode==2){ if(enw>E)E=enw; if(ene>E)E=ene; }
                        int64_t dd=E+c->wc,wt=(1LL<<42);
                        for(int q2=0;q2<c->wpower;q2++)wt/=dd;
                        if(wt<1)wt=1;
                        num+=wt*sp[k]; den+=wt;
                        if(c->corr){
                            int sw=x?se_cur[base+x-1]:se_prev[base+x];
                            int sn=se_prev[base+x];
                            cnum+=wt*(sw+sn);
                        }
                    }
                    int wp=(int)((num+(den>>1))/den);
                    if(c->corr){
                        int corr=(int)(cnum/(2*den));
                        corr>>=c->corrshift;
                        if(corr>16)corr=16; if(corr<-16)corr=-16;
                        wp+=corr;
                    }
                    cand[8]=wp;
                }
                int pred=cand[pmode];
                { /* escmix v3 spatial context */
                    uint32_t h1=0x811C9DC5u;
                    for(int q=0;q<4;q++){
                        h1^=(uint32_t)(vw[q]+512); h1*=0x01000193u;
                        h1^=(uint32_t)(vn[q]+512); h1*=0x01000193u; }
                    g_esc_sp1=h1; g_esc_sp_ch=ch;
                    g_esc_sp_ch_hash[ch]=esc_hash32(
                        (uint32_t)(a+512)*0x9E3779B1u^
                        (uint32_t)(b+512)*0x85EBCA6Bu^
                        (uint32_t)(cc+512)*0xC2B2AE35u^
                        (uint32_t)(d+512)*0x27D4EB2Fu^
                        (uint32_t)(pred+512)*0x165667B1u^
                        (uint32_t)(prev_res+512)*0x9E3779B1u^
                        (uint32_t)pmode*0x85EBCA6Bu^(uint32_t)ch);
                    g_esc_sp_ch_hash[4]=h1;
                }
                int ctx,leaf;
                if(leaf_tree>=0){ ctx=leaf_tree; leaf=leaf_tree; }
                else {
                    ctx=((ch*729+grad)*EB+errb)*PB+prevb;
                    leaf=((ch*EB+errb)*PB+prevb);
                    if(c->leafmode) leaf=leaf*9+(grad/81);
                }
                int off=0,mult=1;
                if((c->mask&CJ_LEAF)&&s->leaf_off){
                    off=s->leaf_off[leaf]; mult=1<<s->leaf_mult[leaf];
                }
                int res_coded;
                if(jlm_cov&&jlm_on&&(mode==1||mode==2)){
                    cur[ch]=jlm_srcv[ch];
                    res_coded=(cur[ch]-pred)*sign;
                    /* virtual prob adaptation (no bits) */
                    int pctx=s->assign&&!c->clmode?s->assign[ctx]:ctx;
                    if(s->touched&&!s->touched[pctx]){
                        s->touched[pctx]=1;
                        for(int q=0;q<24;q++)
                            s->probs[(size_t)pctx*24+q]=2048;
                    }
                    uint16_t*P=&s->probs[(size_t)pctx*24];
                    int r=res_coded-off;
                    if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_covlit;
                    if(mult>1){
                        int div=!(r%mult);
                        int q=div?r/mult:r;
                        jlm_sim_residual(P,q>=0?q*2:-q*2-1);
                        jlm_sim_bit(&s->flag_prob[leaf],div);
                    } else
                        jlm_sim_residual(P,r>=0?r*2:-r*2-1);
                    g_jlm_meter=NULL;
                } else if(mode==3){
                    int nmodes=(c->mask&CJ_WGT)?9:8;
                    int t2=((ch*s->tth+y/16)*s->ttw+x/16);
                    for(int m2=0;m2<nmodes;m2++){
                        int r=abs(cur[ch]-cand[m2]);
                        s->tcost[t2*9+m2]+=r==0?0.0:0.5+logtab[r<1023?r:1023];
                    }
                    res_coded=(cur[ch]-pred)*sign;
                } else if(mode==4){
                    if((i%(size_t)s->samp_stride)==0&&
                       s->nsamp<s->samp_cap){
                        memcpy(&s->samp_props[s->nsamp*CJ_NPROP],pr,CJ_NPROP);
                        for(int m2=0;m2<9;m2++){
                            int r=(cur[ch]-cand[m2])*sign;
                            if(r>32767)r=32767; if(r<-32767)r=-32767;
                            s->samp_res[s->nsamp*9+m2]=(int16_t)r;
                        }
                        s->nsamp++;
                    }
                    res_coded=(cur[ch]-pred)*sign;
                } else if(mode==2){
                    int pctx=s->assign&&!c->clmode?s->assign[ctx]:ctx;
                    if(s->touched&&!s->touched[pctx]){
                        s->touched[pctx]=1;
                        for(int q=0;q<24;q++)
                            s->probs[(size_t)pctx*24+q]=2048;
                    }
                    uint16_t*P=&s->probs[(size_t)pctx*24];
                    if(s->casc_state){
                        int val=0;
                        if(jcasc_dec_sample(s->casc_state,c->casc_key,
                               c->casc_adapt,c->casc_asplit,c->casc_warm,
                               c->casc_xfsplit,dec,P,&s->flag_prob[leaf],
                               mult,pred,sign,off,ch,cur,casc_gbv,xf,
                               c->adapt,&val,&res_coded))
                            goto casc_fail;
                        cur[ch]=val;
                    } else {
                    int m=dec_residualD2(dec,P);
                    int q=(m%2==0)?m/2:-(m/2)-1;
                    if(mult>1){
                        int div=dec_bit(dec,&s->flag_prob[leaf]);
                        res_coded=off+(div?q*mult:q);
                    } else res_coded=off+q;
                    cur[ch]=pred+res_coded*sign;
                    }
                    if(c->chmajor) s->planes[ch][i]=(int16_t)cur[ch];
                } else {
                    res_coded=(cur[ch]-pred)*sign;
                    int r=res_coded-off;
                    if(mode==0){
                        int collect=1;
                        if(simP){
                            int path=jcasc_sim_sample(s->casc_state,
                                c->casc_key,c->casc_adapt,c->casc_asplit,
                                c->casc_warm,c->casc_xfsplit,
                                &simP[(size_t)ctx*24],&simFlag[leaf],
                                mult,r,cur[ch],ch,cur,casc_gbv,xf,
                                c->adapt);
                            collect=(path==0);
                        }
                        if(collect&&s->collect_leaf){
                            int rr=res_coded;
                            if(rr>64)rr=64; if(rr<-64)rr=-64;
                            s->leaf_hist[(size_t)leaf*129+rr+64]++;
                        }
                        if(collect&&s->collect_cluster){
                            int rr=r,mm;
                            if(mult>1&&!(rr%mult)) rr/=mult;
                            mm=rr>=0?rr*2:-rr*2-1;
                            s->tok_cnt[(size_t)ctx*24+cj_tok24(mm)]++;
                            cj_bit_stats(s,ctx,mm);
                        }
                    } else {
                        int pctx=s->assign&&!c->clmode?s->assign[ctx]:ctx;
                        if(s->touched&&!s->touched[pctx]){
                            s->touched[pctx]=1;
                            for(int q=0;q<24;q++)
                                s->probs[(size_t)pctx*24+q]=2048;
                        }
                        uint16_t*P=&s->probs[(size_t)pctx*24];
                        if(s->casc_state){
                            jcasc_enc_sample(s->casc_state,c->casc_key,
                                c->casc_adapt,c->casc_asplit,c->casc_warm,
                                c->casc_xfsplit,enc,P,&s->flag_prob[leaf],
                                mult,r,cur[ch],ch,cur,casc_gbv,xf,
                                c->adapt);
                        } else if(mult>1){
                            int div=!(r%mult);
                            int q=div?r/mult:r;
                            if(g_jlm_litbits)
                                g_jlm_meter=&g_jlm_litbits[i];
                            else if(g_jlm_meter_on)
                                g_jlm_meter=jlm_cov?&g_jlm_m_covlit
                                                   :&g_jlm_m_lit;
                            enc_residualD2(enc,P,q>=0?q*2:-q*2-1);
                            enc_bit(enc,&s->flag_prob[leaf],div);
                            g_jlm_meter=NULL;
                        } else {
                            if(g_jlm_litbits)
                                g_jlm_meter=&g_jlm_litbits[i];
                            else if(g_jlm_meter_on)
                                g_jlm_meter=jlm_cov?&g_jlm_m_covlit
                                                   :&g_jlm_m_lit;
                            enc_residualD2(enc,P,r>=0?r*2:-r*2-1);
                            g_jlm_meter=NULL;
                        }
                    }
                }
                if(mode==1){ dbg_abs[ch]+=abs(res_coded);
                             if(!res_coded)dbg_zero[ch]++; }
                prev_res=res_coded;
                if(c->chmajor&&s->rescur) s->rescur[i]=(int16_t)res_coded;
                for(int k=0;k<4;k++){
                    int e=cur[ch]-sp[k];
                    size_t base=((size_t)k*4+ch)*w+x;
                    ae_cur[base]=(uint8_t)(abs(e)>255?255:abs(e));
                    se_cur[base]=(int8_t)(e>127?127:e<-127?-127:e);
                }
                { int e=abs(cur[ch]-pred);
                  we_cur[(size_t)ch*w+x]=(uint8_t)(e>255?255:e); }
            }
            if(mode==2&&!c->chmajor) px[i]=cj_xf_inv(xf,cur);
        }
        uint8_t*tu; int8_t*ti;
        tu=ae_prev;ae_prev=ae_cur;ae_cur=tu;
        ti=se_prev;se_prev=se_cur;se_cur=ti;
        tu=we_prev;we_prev=we_cur;we_cur=tu;
    }
      if(c->chmajor&&s->rescur){
          int16_t*tt=s->resprev; s->resprev=s->rescur; s->rescur=tt;
      }
    }
    if(mode==2&&c->chmajor){
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int v[4]; for(int q=0;q<4;q++)v[q]=s->planes[q][i];
            px[i]=cj_xf_inv(cj_group_xf(s,x,y),v);
        }
    }
    if(mode==1&&getenv("HP_CJXL_STATS"))
        for(int ch=0;ch<4;ch++)
            fprintf(stderr,"cjstats ch%d meanabs=%.3f zero=%.3f\n",ch,
                    (double)dbg_abs[ch]/s->n,(double)dbg_zero[ch]/s->n);
    if(s->casc_state){ if(mode==1)jcasc_stats(s->casc_state,c->casc_key);
                       jcasc_free(s->casc_state); s->casc_state=NULL; }
    free(simP); free(simFlag);
    free(ae_cur);free(ae_prev);free(se_cur);free(se_prev);
    free(we_cur);free(we_prev);
    return 0;
casc_fail:
    if(s->casc_state){ jcasc_free(s->casc_state); s->casc_state=NULL; }
    free(simP); free(simFlag);
    free(ae_cur);free(ae_prev);free(se_cur);free(se_prev);
    free(we_cur);free(we_prev);
    return -1;
}
/* scout score for one xf on sampled pixels (encoder-only, float ok) */
static double cj_scout_xf(uint32_t*px,int w,int h,int xf,int gx0,int gy0,
                          int gx1,int gy1){
    double score=0; long cnt=0;
    int step=1;
    long area=(long)(gx1-gx0)*(gy1-gy0);
    while(area/(step*step)>4096) step++;
    for(int y=gy0;y<gy1;y+=step)for(int x=gx0;x<gx1;x+=step){
        size_t i=(size_t)y*w+x;
        int cur[4],vw[4],vn[4],vnw[4];
        cj_xf_fwd(xf,px[i],cur);
        cj_xf_fwd(xf,x?px[i-1]:(y?px[i-w]:0),vw);
        cj_xf_fwd(xf,y?px[i-w]:(x?px[i-1]:0),vn);
        cj_xf_fwd(xf,(x&&y)?px[i-w-1]:(y?px[i-w]:0),vnw);
        for(int ch=1;ch<4;ch++){
            int r=abs(cur[ch]-med(vw[ch],vn[ch],vnw[ch]));
            score+=log2(1.0+r); cnt++;
        }
    }
    return cnt?score/cnt:1e30;
}
static int cj_choose_xf(uint32_t*px,int w,int h){
    int best=1; double bs=1e30;
    for(int xf=0;xf<5;xf++){
        double sc=cj_scout_xf(px,w,h,xf,0,0,w,h);
        if(getenv("HP_DEBUG"))fprintf(stderr,"  cj scout xf%d %.4f\n",xf,sc);
        if(sc<bs){bs=sc;best=xf;}
    }
    return best;
}
/* cheap size estimate (bytes) for scout gating (encoder-only) */
static double cj_scout_est_bytes(uint32_t*px,int w,int h){
    int step=1; long n=(long)w*h;
    while(n/(step*step)>65536) step++;
    static int cnt[4][729][24];
    memset(cnt,0,sizeof(cnt));
    long ns=0;
    for(int y=0;y<h;y+=step)for(int x=0;x<w;x+=step){
        size_t i=(size_t)y*w+x;
        int cur[4],vw[4],vn[4],vnw[4],vne[4];
        cj_xf_fwd(1,px[i],cur);
        cj_xf_fwd(1,x?px[i-1]:(y?px[i-w]:0),vw);
        cj_xf_fwd(1,y?px[i-w]:(x?px[i-1]:0),vn);
        cj_xf_fwd(1,(x&&y)?px[i-w-1]:(y?px[i-w]:0),vnw);
        cj_xf_fwd(1,(y&&x+1<w)?px[i-w+1]:(y?px[i-w]:0),vne);
        for(int ch=0;ch<4;ch++){
            int sign,grad=context_of_q(vw[ch],vn[ch],vnw[ch],vne[ch],&sign,6);
            int r=(cur[ch]-med(vw[ch],vn[ch],vnw[ch]))*sign;
            int m=r>=0?r*2:-r*2-1;
            cnt[ch][grad][cj_tok24(m)]++;
        }
        ns++;
    }
    double bits=0;
    for(int ch=0;ch<4;ch++)for(int g=0;g<729;g++){
        long tot=0; for(int t=0;t<24;t++)tot+=cnt[ch][g][t];
        if(!tot)continue;
        for(int t=0;t<24;t++) if(cnt[ch][g][t])
            bits+=cnt[ch][g][t]*-log2((cnt[ch][g][t]+0.25)/(tot+6.0));
    }
    double fudge=hp_env_int("HP_CJXL_SCOUT_FUDGE",92)/100.0;
    return (bits/ns+1.4)*n/8.0*fudge;
}
static void cj_tile_choose(JCState*s,uint32_t*px){
    s->ttw=(s->w+15)/16; s->tth=(s->h+15)/16;
    s->tcost=calloc((size_t)4*s->ttw*s->tth*9,sizeof(double));
    cj_pass(s,px,NULL,NULL,3);
    s->tmodes=malloc((size_t)4*s->ttw*s->tth);
    int nmodes=(s->cfg.mask&CJ_WGT)?9:8;
    double bonus=hp_env_int("HP_CJXL_TBONUS",16);
    int counts[9]={0};
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<s->tth;ty++)
    for(int tx=0;tx<s->ttw;tx++){
        int tt=(ch*s->tth+ty)*s->ttw+tx;
        int lm=tx?s->tmodes[tt-1]:-1;
        int tm=ty?s->tmodes[tt-s->ttw]:-1;
        int bm=0; double bc=1e300;
        for(int m2=0;m2<nmodes;m2++){
            double cost=s->tcost[tt*9+m2];
            if(m2==lm||m2==tm)cost-=bonus;
            if(cost<bc){bc=cost;bm=m2;}
        }
        s->tmodes[tt]=(uint8_t)bm; counts[bm]++;
    }
    free(s->tcost); s->tcost=NULL;
    fprintf(stderr,"cjxl tile modes med=%d W=%d N=%d avg=%d grad=%d paeth=%d NE=%d a2b=%d wgt=%d\n",
            counts[0],counts[1],counts[2],counts[3],counts[4],
            counts[5],counts[6],counts[7],counts[8]);
}
static void cj_modes_enc(JCState*s,Enc*enc,uint16_t mp[9][4]){
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<s->tth;ty++)
    for(int tx=0;tx<s->ttw;tx++){
        int tt=(ch*s->tth+ty)*s->ttw+tx;
        int ctxm=tx?s->tmodes[tt-1]:(ty?s->tmodes[tt-s->ttw]:0);
        int bm=s->tmodes[tt];
        for(int b=3;b>=0;b--) enc_bit(enc,&mp[ctxm][b],(bm>>b)&1);
    }
}
static int cj_modes_dec(JCState*s,Dec*dec,uint16_t mp[9][4]){
    s->ttw=(s->w+15)/16; s->tth=(s->h+15)/16;
    s->tmodes=malloc((size_t)4*s->ttw*s->tth);
    int nmodes=(s->cfg.mask&CJ_WGT)?9:8;
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<s->tth;ty++)
    for(int tx=0;tx<s->ttw;tx++){
        int tt=(ch*s->tth+ty)*s->ttw+tx;
        int ctxm=tx?s->tmodes[tt-1]:(ty?s->tmodes[tt-s->ttw]:0);
        int bm=0;
        for(int b=3;b>=0;b--) if(dec_bit(dec,&mp[ctxm][b]))bm|=1<<b;
        if(bm>=nmodes) return -1;
        s->tmodes[tt]=(uint8_t)bm;
    }
    return 0;
}
/* ---- MA tree learning on sampled pixels ---- */
static double cj_tree_entropy(const int*cnt,long tot,double nb_sum){
    if(!tot) return 0;
    double e=nb_sum;
    for(int t=0;t<24;t++) if(cnt[t])
        e-=cnt[t]*log2((double)cnt[t]/tot);
    return e;
}
typedef struct { int *idx; int n; int cnt[24]; double nb,ent;
                 int best_prop,best_thresh; double best_gain; } JLeaf;
static void cj_tree_eval(JCState*s,uint8_t*tok,uint8_t*nbb,JLeaf*lf){
    memset(lf->cnt,0,sizeof(lf->cnt)); lf->nb=0;
    for(int i=0;i<lf->n;i++){
        int id=lf->idx[i]; lf->cnt[tok[id]]++; lf->nb+=nbb[id];
    }
    lf->ent=cj_tree_entropy(lf->cnt,lf->n,lf->nb);
    lf->best_gain=0; lf->best_prop=-1;
    static const int pmax[CJ_NPROP]={4,9,9,9,4,4,4,4,9,4,4,4};
    for(int p=0;p<CJ_NPROP;p++){
        int vc[9][24]; long vt[9]; double vnb[9];
        memset(vc,0,sizeof(vc)); memset(vt,0,sizeof(vt));
        memset(vnb,0,sizeof(vnb));
        for(int i=0;i<lf->n;i++){
            int id=lf->idx[i];
            int v=s->samp_props[(size_t)id*CJ_NPROP+p];
            if(v>=pmax[p])v=pmax[p]-1;
            vc[v][tok[id]]++; vt[v]++; vnb[v]+=nbb[id];
        }
        int lc[24]={0}; long lt=0; double lnb=0;
        for(int th=0;th<pmax[p]-1;th++){
            for(int t=0;t<24;t++)lc[t]+=vc[th][t];
            lt+=vt[th]; lnb+=vnb[th];
            if(!lt||lt==lf->n)continue;
            int rc[24]; for(int t=0;t<24;t++)rc[t]=lf->cnt[t]-lc[t];
            double gain=lf->ent-cj_tree_entropy(lc,lt,lnb)
                        -cj_tree_entropy(rc,lf->n-lt,lf->nb-lnb);
            if(gain>lf->best_gain){ lf->best_gain=gain;
                lf->best_prop=p; lf->best_thresh=th; }
        }
    }
}
static void cj_tree_learn(JCState*s,uint32_t*px){
    size_t cap=hp_env_int("HP_CJXL_SAMPCAP",1<<20);
    s->samp_cap=cap;
    s->samp_stride=1;
    while(s->n*4/(size_t)s->samp_stride>cap) s->samp_stride++;
    s->samp_props=malloc(cap*CJ_NPROP);
    s->samp_res=malloc(cap*9*2);
    s->nsamp=0;
    cj_pass(s,px,NULL,NULL,4);
    size_t ns=s->nsamp;
    uint8_t *tok=malloc(ns),*nbb=malloc(ns);
    for(size_t i=0;i<ns;i++){
        int tm=s->samp_props[i*CJ_NPROP+8];
        int r=s->samp_res[i*9+tm];
        int m=r>=0?r*2:-r*2-1;
        tok[i]=(uint8_t)cj_tok24(m);
        int e=0; while((1<<(e+1))<=m)e++;
        nbb[i]=(uint8_t)(e>1?e-1:0);
    }
    int maxleaf=hp_env_int("HP_CJXL_LEAVES",512);
    double penalty=hp_env_int("HP_CJXL_TREEPEN",300);
    int capn=2*maxleaf;
    JLeaf *leaves=malloc(sizeof(JLeaf)*capn);
    int *node_of=malloc(sizeof(int)*capn);
    s->tnodes=malloc(sizeof(JCNode)*capn); s->ntnode=1;
    s->tnodes[0].prop=-1; s->tnodes[0].ctx=0;
    int nleaf=1;
    leaves[0].idx=malloc(sizeof(int)*ns); leaves[0].n=(int)ns;
    for(size_t i=0;i<ns;i++)leaves[0].idx[i]=(int)i;
    node_of[0]=0;
    cj_tree_eval(s,tok,nbb,&leaves[0]);
    while(nleaf<maxleaf){
        int bi=-1; double bg=penalty;
        for(int i=0;i<nleaf;i++)
            if(leaves[i].best_gain>bg){bg=leaves[i].best_gain;bi=i;}
        if(bi<0)break;
        JLeaf*lf=&leaves[bi];
        int p=lf->best_prop,th=lf->best_thresh;
        int *lidx=malloc(sizeof(int)*lf->n),*ridx=malloc(sizeof(int)*lf->n);
        int ln=0,rn=0;
        for(int i=0;i<lf->n;i++){
            int id=lf->idx[i];
            if(s->samp_props[(size_t)id*CJ_NPROP+p]<=th)lidx[ln++]=id;
            else ridx[rn++]=id;
        }
        int node=node_of[bi];
        int lnode=s->ntnode++,rnode=s->ntnode++;
        s->tnodes[node].prop=p; s->tnodes[node].thresh=th;
        s->tnodes[node].left=lnode; s->tnodes[node].right=rnode;
        s->tnodes[lnode].prop=-1; s->tnodes[rnode].prop=-1;
        free(lf->idx);
        lf->idx=lidx; lf->n=ln; node_of[bi]=lnode;
        leaves[nleaf].idx=ridx; leaves[nleaf].n=rn; node_of[nleaf]=rnode;
        cj_tree_eval(s,tok,nbb,&leaves[bi]);
        cj_tree_eval(s,tok,nbb,&leaves[nleaf]);
        nleaf++;
    }
    s->nleaf_tree=nleaf;
    for(int i=0;i<nleaf;i++) s->tnodes[node_of[i]].ctx=i;
    fprintf(stderr,"cjxl tree leaves=%d nodes=%d nsamp=%zu stride=%d\n",
            nleaf,s->ntnode,ns,s->samp_stride);
    if(s->cfg.leafpred){
        s->leaf_modes=malloc(nleaf);
        int nmodes=(s->cfg.mask&CJ_WGT)?9:8;
        double lppen=hp_env_int("HP_CJXL_LPPEN",0);
        int counts[9]={0};
        for(int i=0;i<nleaf;i++){
            double cost[9]={0};
            for(int j=0;j<leaves[i].n;j++){
                int id=leaves[i].idx[j];
                for(int m2=0;m2<nmodes;m2++){
                    int r=abs(s->samp_res[id*9+m2]);
                    cost[m2]+=log2(1.0+r);
                }
            }
            int bm=0; double bc=1e300;
            for(int m2=0;m2<nmodes;m2++){
                double cc=cost[m2]+(m2==0?0:lppen);
                if(cc<bc){bc=cc;bm=m2;}
            }
            s->leaf_modes[i]=(uint8_t)bm; counts[bm]++;
        }
        fprintf(stderr,"cjxl leaf modes med=%d W=%d N=%d avg=%d grad=%d paeth=%d NE=%d a2b=%d wgt=%d\n",
                counts[0],counts[1],counts[2],counts[3],counts[4],
                counts[5],counts[6],counts[7],counts[8]);
    }
    for(int i=0;i<nleaf;i++)free(leaves[i].idx);
    free(leaves); free(node_of); free(tok); free(nbb);
    free(s->samp_props); s->samp_props=NULL;
    free(s->samp_res); s->samp_res=NULL;
}

static void cj_planes_setup(JCState*s,uint32_t*px,int decode){
    for(int q=0;q<4;q++)
        s->planes[q]=decode?calloc(s->n,2):malloc(s->n*2);
    s->resprev=calloc(s->n,2); s->rescur=malloc(s->n*2);
    if(!decode){
        for(int y=0;y<s->h;y++)for(int x=0;x<s->w;x++){
            size_t i=(size_t)y*s->w+x;
            int v[4]; cj_xf_fwd(cj_group_xf(s,x,y),px[i],v);
            for(int q=0;q<4;q++)s->planes[q][i]=(int16_t)v[q];
        }
    }
}
static void cj_planes_free(JCState*s){
    for(int q=0;q<4;q++){ free(s->planes[q]); s->planes[q]=NULL; }
    free(s->resprev); free(s->rescur); s->resprev=s->rescur=NULL;
}
static uint8_t *cj_encode_cfg(uint32_t*px,int w,int h,int mask_dflt,
                              int prevmode_ovr,size_t*out_len){
    JCcfg cfg=cj_cfg(mask_dflt);
    if(prevmode_ovr>=0&&!getenv("HP_CJXL_PREVMODE"))
        cfg.prevmode=prevmode_ovr;
    if(cfg.mask&~63) cfg.mask&=63;
    if(cfg.adapt<1||cfg.adapt>8)cfg.adapt=4;
    if(cfg.gshift<4||cfg.gshift>10)cfg.gshift=7;
    if(cfg.errbn!=4&&cfg.errbn!=8)cfg.errbn=4;
    if(cfg.prevmode<0||cfg.prevmode>2)cfg.prevmode=0;
    if(cfg.K<2)cfg.K=2; if(cfg.K>128)cfg.K=128;
    if(cfg.xf<0) cfg.xf=cj_choose_xf(px,w,h);
    if(cfg.xf>4)cfg.xf=1;
    if(cfg.casc_key<0||cfg.casc_key>11||cfg.casc_key==9)cfg.casc_key=0;
    if(cfg.casc_setmax!=8&&cfg.casc_setmax!=16&&cfg.casc_setmax!=32&&
       cfg.casc_setmax!=64&&cfg.casc_setmax!=128)cfg.casc_setmax=64;
    if(cfg.casc_adapt<1||cfg.casc_adapt>8)cfg.casc_adapt=4;
    if(cfg.casc_asplit<0||cfg.casc_asplit>3)cfg.casc_asplit=0;
    if(cfg.casc_warm<0||cfg.casc_warm>3)cfg.casc_warm=2;
    cfg.casc_xfsplit=cfg.casc_xfsplit?1:0;
    if(cfg.casc_key>0)cfg.chmajor=0;
    cfg.wc=cfg.wc<=1?1:cfg.wc<=2?2:cfg.wc<=4?4:8;
    if(cfg.wpower<1)cfg.wpower=1; if(cfg.wpower>6)cfg.wpower=6;
    if(cfg.corrshift<0)cfg.corrshift=0; if(cfg.corrshift>3)cfg.corrshift=3;
    if(cfg.emode<0)cfg.emode=0; if(cfg.emode>2)cfg.emode=2;
    if(cfg.sub<0)cfg.sub=0; if(cfg.sub>5)cfg.sub=0;
    g_jlm_meter_on=getenv("HP_JLM_METER")!=NULL;
    if(g_jlm_meter_on&&!g_jlm_trial&&!g_jlm_litbits){
        g_jlm_meter_class=1;
        if(!g_jlm_cover) jlm_build_plan(px,w,h);
    }
    if(g_jlm_trial){
        cfg.chmajor=0; cfg.casc_key=0;
        if(getenv("HP_JLM_FCTX"))
            g_jlm_fctx=hp_env_int("HP_JLM_FCTX",5);
        else if(hp_env_int("HP_JLM2",0))
            g_jlm_fctx=hp_env_int("HP_JLM2_CFG",6);
        else g_jlm_fctx=5;
        if(g_jlm_fctx<0||g_jlm_fctx>7)g_jlm_fctx=5;
        g_jlm_elide=0;
        if(g_jlm_fctx==7){
            g_jlm_elide=hp_env_int("HP_JLM2_ELIDE",2);
            if(g_jlm_elide<2)g_jlm_elide=2;
            if(g_jlm_elide>3)g_jlm_elide=3;
        }
        if(!g_jlm_cover){
            if(hp_env_int("HP_JLM_TRUECOST",1)&&!g_esc_on){
                /* metered plain-J pass: exact per-pixel literal
                   bits (virtual adaptation makes them exact in
                   the final stream too) */
                g_jlm_trial=0;
                g_jlm_litbits=calloc((size_t)w*h,8);
                size_t l2=0;
                uint8_t *p2=cj_encode_cfg(px,w,h,mask_dflt,
                                          prevmode_ovr,&l2);
                free(p2);
                g_jlm_trial=1;
                fprintf(stderr,"jlm truecost plain size %zu\n",l2+9);
            }
            if(jlm_build_plan(px,w,h)<0) g_jlm_trial=0;
            free(g_jlm_litbits); g_jlm_litbits=NULL;
        }
    }
    JCState s; memset(&s,0,sizeof(s));
    s.cfg=cfg; s.w=w; s.h=h; s.n=(size_t)w*h;
    int G=1<<cfg.gshift;
    s.gw=(w+G-1)/G; s.gh=(h+G-1)/G;
    if(cfg.mask&CJ_RCT){
        s.rct=malloc((size_t)s.gw*s.gh);
        int nonbase=0;
        for(int gy=0;gy<s.gh;gy++)for(int gx=0;gx<s.gw;gx++){
            int x0=gx*G,y0=gy*G;
            int x1=x0+G<w?x0+G:w, y1=y0+G<h?y0+G:h;
            int best=cfg.xf; double bs=1e30;
            for(int xf=0;xf<5;xf++){
                double sc=cj_scout_xf(px,w,h,xf,x0,y0,x1,y1);
                if(xf!=cfg.xf) sc+=(g_jcasc_hyst_ovr>=0?g_jcasc_hyst_ovr
                    :hp_env_int("HP_CJXL_RCT_HYST",2))/1000.0;
                if(sc<bs){bs=sc;best=xf;}
            }
            s.rct[gy*s.gw+gx]=(uint8_t)best;
            if(best!=cfg.xf)nonbase++;
        }
        fprintf(stderr,"cjxl rct groups=%d nonbase=%d base_xf=%d\n",
                s.gw*s.gh,nonbase,cfg.xf);
        if(!nonbase&&!getenv("HP_CJXL_RCT_FORCE")){
            free(s.rct); s.rct=NULL; s.cfg.mask&=~CJ_RCT; cfg.mask=s.cfg.mask;
        }
    }
    if(cfg.chmajor) cj_planes_setup(&s,px,0);
    if(cfg.tile) cj_tile_choose(&s,px);
    if(cfg.tree) cj_tree_learn(&s,px);
    s.nleaf=s.tnodes?s.nleaf_tree:cj_nleaf_prod(&cfg);
    s.nctx_eff=s.tnodes?s.nleaf_tree:cj_nctx(&cfg);
    int nctx=s.nctx_eff;
    if(cfg.mask&(CJ_LEAF|CJ_CLUSTER)){
        if(cfg.mask&CJ_LEAF){
            s.leaf_hist=calloc((size_t)s.nleaf*129,sizeof(int));
            s.collect_leaf=1;
        }
        if(cfg.mask&CJ_CLUSTER){
            s.tok_cnt=calloc((size_t)nctx*24,sizeof(int));
            s.bit_one=calloc((size_t)nctx*24,sizeof(int));
            s.bit_tot=calloc((size_t)nctx*24,sizeof(int));
            s.collect_cluster=1;
        }
        cj_pass(&s,px,NULL,NULL,0);
        if(cfg.mask&CJ_LEAF){
            s.leaf_off=calloc(s.nleaf,1);
            s.leaf_mult=calloc(s.nleaf,1);
            int use_mult=hp_env_int("HP_CJXL_MULT",1);
            static double rcost[257]; static int rc_init=0;
            if(!rc_init){ rc_init=1;
                for(int i=0;i<257;i++)rcost[i]=log2(1.0+abs(i-128)); }
            for(int l=0;l<s.nleaf;l++){
                int *hist=&s.leaf_hist[(size_t)l*129];
                long cnt=0; for(int i=0;i<129;i++)cnt+=hist[i];
                if(cnt<128)continue;
                double base=0;
                for(int i=0;i<129;i++) if(hist[i])
                    base+=hist[i]*rcost[i-64+128];
                int boff=0; double bcost=base;
                for(int off=-16;off<=16;off++){
                    if(!off)continue;
                    double cc=0;
                    for(int i=0;i<129;i++) if(hist[i])
                        cc+=hist[i]*rcost[i-64-off+128];
                    if(cc<bcost){bcost=cc;boff=off;}
                }
                double thresh=cnt*0.005>20?cnt*0.005:20;
                if(base-bcost>thresh) s.leaf_off[l]=(int8_t)boff;
                else { boff=0; bcost=base; }
                if(use_mult&&cnt>=256){
                    for(int mi=1;mi<=2;mi++){
                        int m=1<<mi;
                        double cc=0; long div=0;
                        for(int i=0;i<129;i++) if(hist[i]){
                            int r=i-64-boff;
                            if(r%m==0){ cc+=hist[i]*rcost[r/m+128];
                                        div+=hist[i]; }
                            else cc+=hist[i]*rcost[r+128];
                        }
                        double f=(double)div/cnt;
                        double hf=f>0&&f<1?-f*log2(f)-(1-f)*log2(1-f):0;
                        cc+=hf*cnt;
                        if(bcost-cc>thresh){
                            s.leaf_mult[l]=(uint8_t)mi; bcost=cc;
                        }
                    }
                }
            }
            if(getenv("HP_CJXL_STATS")){
                int nz=0,nm=0;
                for(int l=0;l<s.nleaf;l++){ if(s.leaf_off[l])nz++;
                    if(s.leaf_mult[l])nm++; }
                fprintf(stderr,"cjleaf nleaf=%d nonzero_off=%d mult=%d\n",
                        s.nleaf,nz,nm);
            }
            s.collect_leaf=0;
            if((cfg.mask&CJ_CLUSTER)&&!cfg.onepass){
                memset(s.tok_cnt,0,(size_t)nctx*24*sizeof(int));
                memset(s.bit_one,0,(size_t)nctx*24*sizeof(int));
                memset(s.bit_tot,0,(size_t)nctx*24*sizeof(int));
                cj_pass(&s,px,NULL,NULL,0);
            }
        }
    }
    uint8_t *clinit_q=NULL;
    if(cfg.mask&CJ_CLUSTER){
        int Ks[4]={16,32,64,128}; int nk=0;
        if(getenv("HP_CJXL_K")||g_hc_k_ovr>0){ Ks[0]=cfg.K; nk=1; }
        else { for(int i=0;i<4;i++) if(Ks[i]<=cfg.K) Ks[nk++]=Ks[i];
               if(!nk)Ks[nk++]=cfg.K; }
        double best_est=1e300; uint8_t *best_assign=NULL; int best_Kc=0;
        for(int ki=0;ki<nk;ki++){
            uint8_t *assign=malloc(nctx);
            Hist *clusters=calloc(256,sizeof(Hist));
            int Kc=cluster_contexts(s.tok_cnt,Ks[ki],assign,clusters,nctx,24);
            long *cltot=calloc(Kc,sizeof(long));
            int *clcnt=calloc((size_t)Kc*24,sizeof(int));
            for(int ctx=0;ctx<nctx;ctx++){
                int k=assign[ctx];
                for(int t=0;t<24;t++){ clcnt[k*24+t]+=s.tok_cnt[ctx*24+t];
                                       cltot[k]+=s.tok_cnt[ctx*24+t]; }
            }
            double bits=0;
            for(int ctx=0;ctx<nctx;ctx++){
                int k=assign[ctx];
                for(int t=0;t<24;t++){
                    int cn=s.tok_cnt[ctx*24+t]; if(!cn)continue;
                    bits+=cn*-log2((clcnt[k*24+t]+0.25)/(cltot[k]+6.0));
                }
            }
            free(cltot); free(clcnt);
            for(int i=0;i<256;i++) free(clusters[i].counts);
            free(clusters);
            double est=bits/8.0+nctx*0.15;
            fprintf(stderr,"cjxl cluster K=%d Kc=%d est=%.0f\n",Ks[ki],Kc,est);
            if(est<best_est){ best_est=est; free(best_assign);
                              best_assign=assign; best_Kc=Kc; }
            else free(assign);
        }
        s.assign=best_assign; s.Kc=best_Kc;
        if(cfg.clinit){
            clinit_q=malloc((size_t)s.Kc*24);
            long *one=calloc((size_t)s.Kc*24,sizeof(long));
            long *tot=calloc((size_t)s.Kc*24,sizeof(long));
            for(int ctx=0;ctx<nctx;ctx++){
                int k=s.assign[ctx];
                for(int q=0;q<24;q++){
                    one[k*24+q]+=s.bit_one[ctx*24+q];
                    tot[k*24+q]+=s.bit_tot[ctx*24+q];
                }
            }
            for(int k=0;k<s.Kc;k++)for(int q=0;q<24;q++){
                long o=one[k*24+q],t=tot[k*24+q];
                long p=t?(4096*(o+2))/(t+4):2048;
                if(p<16)p=16; if(p>4080)p=4080;
                clinit_q[k*24+q]=(uint8_t)(p>>4);
            }
            free(one); free(tot);
        }
    }
    s.nprob_ctx=(s.assign&&!cfg.clmode)?s.Kc:nctx;
    s.probs=malloc((size_t)s.nprob_ctx*24*2);
    esc_register_base(s.probs,(size_t)s.nprob_ctx*24,6,cj_eb(&cfg),cj_pb(&cfg));
    if(s.assign&&clinit_q){
        if(cfg.clmode){
            for(int ctx=0;ctx<nctx;ctx++){
                int k=s.assign[ctx];
                for(int q=0;q<24;q++)
                    s.probs[(size_t)ctx*24+q]=
                        (uint16_t)((clinit_q[k*24+q]<<4)+8);
            }
        } else {
            for(int k=0;k<s.Kc;k++)for(int q=0;q<24;q++)
                s.probs[k*24+q]=(uint16_t)((clinit_q[k*24+q]<<4)+8);
        }
        s.touched=NULL;
    } else s.touched=calloc(s.nprob_ctx,1);
    s.flag_prob=malloc((size_t)s.nleaf*2);
    for(int i=0;i<s.nleaf;i++)s.flag_prob[i]=2048;
    Enc enc={0}; enc.range=0xFFFFFFFFu; enc.cache=0; enc.cache_len=1;
    if(g_esc_on) esc_bit_reset();
    g_adapt_shift=cfg.adapt;
    if(s.tmodes){ uint16_t mp[9][4];
        for(int i=0;i<9;i++)for(int j=0;j<4;j++)mp[i][j]=2048;
        if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_tile;
        cj_modes_enc(&s,&enc,mp); g_jlm_meter=NULL; }
    cj_pass(&s,px,&enc,NULL,1);
    for(int k=0;k<5;k++)enc_shift(&enc);
    g_adapt_shift=5;
    /* blob */
    size_t tree_ser_len=s.tnodes?2+(size_t)s.ntnode*8:0;
    size_t blob_raw_len=0;
    if(s.rct)blob_raw_len+=(size_t)s.gw*s.gh;
    if(s.tnodes)blob_raw_len+=tree_ser_len;
    if(s.leaf_modes)blob_raw_len+=s.nleaf_tree;
    if(cfg.mask&CJ_LEAF)blob_raw_len+=(size_t)s.nleaf*2;
    if(s.assign)blob_raw_len+=nctx;
    if(s.assign&&clinit_q)blob_raw_len+=(size_t)s.Kc*24;
    if(g_jlm_trial)blob_raw_len+=1+(size_t)g_jlm_ndict*4;
    uint8_t *blob_raw=malloc(blob_raw_len?blob_raw_len:1);
    size_t bp=0;
    if(s.rct){ memcpy(blob_raw+bp,s.rct,(size_t)s.gw*s.gh);
               bp+=(size_t)s.gw*s.gh; }
    if(s.tnodes){
        blob_raw[bp]=s.ntnode&0xFF; blob_raw[bp+1]=(s.ntnode>>8)&0xFF;
        for(int i=0;i<s.ntnode;i++){
            uint8_t*q=blob_raw+bp+2+(size_t)i*8;
            q[0]=(uint8_t)(int8_t)s.tnodes[i].prop;
            q[1]=(uint8_t)s.tnodes[i].thresh;
            q[2]=s.tnodes[i].left&0xFF; q[3]=(s.tnodes[i].left>>8)&0xFF;
            q[4]=s.tnodes[i].right&0xFF; q[5]=(s.tnodes[i].right>>8)&0xFF;
            q[6]=s.tnodes[i].ctx&0xFF; q[7]=(s.tnodes[i].ctx>>8)&0xFF;
        }
        bp+=tree_ser_len;
    }
    if(s.leaf_modes){ memcpy(blob_raw+bp,s.leaf_modes,s.nleaf_tree);
                      bp+=s.nleaf_tree; }
    if(cfg.mask&CJ_LEAF){
        memcpy(blob_raw+bp,s.leaf_off,s.nleaf); bp+=s.nleaf;
        memcpy(blob_raw+bp,s.leaf_mult,s.nleaf); bp+=s.nleaf;
    }
    if(s.assign){ memcpy(blob_raw+bp,s.assign,nctx); bp+=nctx; }
    if(s.assign&&clinit_q){ memcpy(blob_raw+bp,clinit_q,(size_t)s.Kc*24);
                            bp+=(size_t)s.Kc*24; }
    if(g_jlm_trial){
        blob_raw[bp++]=(uint8_t)g_jlm_ndict;
        for(int k=0;k<g_jlm_ndict;k++){
            uint32_t v=(uint32_t)g_jlm_dict[k];
            memcpy(blob_raw+bp,&v,4); bp+=4;
        }
    }
    size_t zcap=blob_raw_len?ZSTD_compressBound(blob_raw_len):0;
    uint8_t *zblob=malloc(zcap?zcap:1);
    size_t zlen=blob_raw_len?ZSTD_compress(zblob,zcap,blob_raw,blob_raw_len,19):0;
    if(blob_raw_len&&zlen>=blob_raw_len){ memcpy(zblob,blob_raw,blob_raw_len);
                                          zlen=blob_raw_len; }
    size_t total=20+zlen+enc.out_len;
    uint8_t *out=malloc(total);
    out[0]=(uint8_t)cfg.mask; out[1]=(uint8_t)cfg.adapt;
    out[2]=(uint8_t)cfg.xf; out[3]=(uint8_t)cfg.gshift;
    out[4]=s.Kc&0xFF; out[5]=(s.Kc>>8)&0xFF;
    out[6]=(uint8_t)cfg.errbn; out[7]=(uint8_t)cfg.prevmode;
    out[8]=(uint8_t)cfg.sub;
    out[9]=(uint8_t)(cfg.corr|(cfg.emode<<1)|(cfg.tile<<3)|
                     (cfg.leafpred<<4)|(cfg.tree<<5)|
                     (g_jlm_trial?64:0));
    out[10]=(uint8_t)(cfg.leafmode|(cfg.clmode<<1)|(cfg.chmajor<<2)|
                      (g_jlm_trial?(g_jlm_fctx<<3):0)|
                      (g_jlm_trial&&g_jlm_elide==3?64:0));
    { int ccode=cfg.wc<=1?0:cfg.wc<=2?1:cfg.wc<=4?2:3;
      out[11]=(uint8_t)(cfg.clinit|((cfg.corrshift&3)<<1)|
                       (((cfg.wpower-1)&7)<<3)|(ccode<<6)); }
    uint32_t zl32=(uint32_t)zlen; memcpy(out+12,&zl32,4);
    uint32_t zr32=(uint32_t)blob_raw_len; memcpy(out+16,&zr32,4);
    memcpy(out+20,zblob,zlen);
    memcpy(out+20+zlen,enc.out,enc.out_len);
    if(g_jlm_meter_on){
        fprintf(stderr,"jlm meter flag=%.0f tok=%.0f lit=%.0f "
                "covlit=%.0f tile=%.0f bytes\n",
                (g_jlm_m_flag0+g_jlm_m_flag1)/8,
                (g_jlm_m_toklen+g_jlm_m_tokdist)/8,g_jlm_m_lit/8,
                g_jlm_m_covlit/8,g_jlm_m_tile/8);
        fprintf(stderr,"jlm meter2 flag0=%.0f flag1=%.0f "
                "toklen=%.0f tokdist=%.0f nflag0=%ld nflag1=%ld "
                "nelide=%ld seen2=%.3f seen3=%.3f fctx=%d "
                "elide=%d bytes\n",
                g_jlm_m_flag0/8,g_jlm_m_flag1/8,g_jlm_m_toklen/8,
                g_jlm_m_tokdist/8,g_jlm_n_flag0,g_jlm_n_flag1,
                g_jlm_n_elide,
                g_jlm_n_feats?(double)g_jlm_n_seen2/g_jlm_n_feats:0,
                g_jlm_n_feats?(double)g_jlm_n_seen3/g_jlm_n_feats:0,
                g_jlm_fctx,g_jlm_elide);
    }
    fprintf(stderr,"cjxl mask=%d xf=%d adapt=%d tree=%d leaves=%d Kc=%d blob_raw=%zu blob=%zu stream=%zu total=%zu\n",
            cfg.mask,cfg.xf,cfg.adapt,cfg.tree,s.nleaf,s.Kc,
            blob_raw_len,zlen,enc.out_len,total+9);
    free(blob_raw); free(zblob); free(enc.out); free(clinit_q);
    free(s.rct); free(s.tmodes); free(s.tnodes); free(s.leaf_modes);
    free(s.leaf_off); free(s.leaf_mult); free(s.assign);
    free(s.probs); free(s.touched); free(s.flag_prob);
    free(s.leaf_hist); free(s.tok_cnt); free(s.bit_one); free(s.bit_tot);
    cj_planes_free(&s);
    *out_len=total;
    return out;
}
static int cj_decode_casc(const uint8_t*data,size_t len,uint32_t*px,
                          int w,int h,const int casc[6]){
    if(len<20) return -1;
    JCcfg cfg; memset(&cfg,0,sizeof(cfg));
    cfg.mask=data[0]; cfg.adapt=data[1]; cfg.xf=data[2];
    cfg.gshift=data[3]; int Kc=data[4]|(data[5]<<8);
    cfg.errbn=data[6]; cfg.prevmode=data[7]; cfg.sub=data[8];
    cfg.corr=data[9]&1; cfg.emode=(data[9]>>1)&3;
    cfg.tile=(data[9]>>3)&1; cfg.leafpred=(data[9]>>4)&1;
    cfg.tree=(data[9]>>5)&1;
    cfg.leafmode=data[10]&1; cfg.clmode=(data[10]>>1)&1;
    cfg.chmajor=(data[10]>>2)&1;
    int jlm_hdr=(data[9]>>6)&1;
    if(jlm_hdr){
        if(cfg.chmajor||cfg.casc_key>0) return -1;
        g_jlm_decode=1; g_jlm_fctx=(data[10]>>3)&7;
        g_jlm_elide=g_jlm_fctx==7?((data[10]>>6)&1?3:2):0;
        g_jlm_ndict=0;
    }
    cfg.clinit=data[11]&1;
    cfg.casc_key=casc?casc[0]:0; cfg.casc_setmax=casc?casc[1]:64;
    cfg.casc_adapt=casc?casc[2]:4; cfg.casc_asplit=casc?casc[3]:0;
    cfg.casc_warm=casc?casc[4]:2; cfg.casc_xfsplit=casc?casc[5]:1;
    if(cfg.casc_key<0||cfg.casc_key>11||cfg.casc_key==9||
       (cfg.casc_setmax!=8&&cfg.casc_setmax!=16&&cfg.casc_setmax!=32&&
        cfg.casc_setmax!=64&&cfg.casc_setmax!=128)||
       cfg.casc_adapt<1||cfg.casc_adapt>8||cfg.casc_asplit<0||
       cfg.casc_asplit>3||cfg.casc_warm<0||cfg.casc_warm>3||
       (cfg.casc_xfsplit!=0&&cfg.casc_xfsplit!=1)||
       (cfg.casc_key>0&&cfg.chmajor)) return -1;
    cfg.corrshift=(data[11]>>1)&3;
    cfg.wpower=((data[11]>>3)&7)+1;
    { static const int ctab[4]={1,2,4,8};
      cfg.wc=ctab[(data[11]>>6)&3]; }
    uint32_t zlen,blob_raw_len;
    memcpy(&zlen,data+12,4); memcpy(&blob_raw_len,data+16,4);
    if((cfg.mask&~63)||cfg.adapt<1||cfg.adapt>8||cfg.xf>4||
       cfg.gshift<4||cfg.gshift>10||(cfg.errbn!=4&&cfg.errbn!=8)||
       cfg.prevmode>2||cfg.sub>5||cfg.emode>2||Kc>128||
       20+(size_t)zlen>len||blob_raw_len>64u*1024*1024) return -1;
    if((cfg.mask&CJ_CLUSTER)&&Kc<1) return -1;
    JCState s; memset(&s,0,sizeof(s));
    s.cfg=cfg; s.w=w; s.h=h; s.n=(size_t)w*h; s.Kc=Kc;
    int G=1<<cfg.gshift;
    s.gw=(w+G-1)/G; s.gh=(h+G-1)/G;
    uint8_t *blob=malloc(blob_raw_len?blob_raw_len:1);
    if(blob_raw_len){
        if(zlen==blob_raw_len) memcpy(blob,data+20,blob_raw_len);
        else if(ZSTD_isError(ZSTD_decompress(blob,blob_raw_len,data+20,zlen))){
            free(blob); return -1; }
    }
    size_t bp=0;
    if(cfg.mask&CJ_RCT){
        if(bp+(size_t)s.gw*s.gh>blob_raw_len){ free(blob); return -1; }
        s.rct=malloc((size_t)s.gw*s.gh);
        memcpy(s.rct,blob+bp,(size_t)s.gw*s.gh); bp+=(size_t)s.gw*s.gh;
        for(int i=0;i<s.gw*s.gh;i++) if(s.rct[i]>4){ free(blob); return -1; }
    }
    if(cfg.tree){
        if(bp+2>blob_raw_len){ free(blob); return -1; }
        int nn=blob[bp]|(blob[bp+1]<<8);
        if(nn<1||nn>4096||bp+2+(size_t)nn*8>blob_raw_len){
            free(blob); return -1; }
        s.tnodes=malloc(sizeof(JCNode)*nn); s.ntnode=nn;
        int nleaf=0;
        for(int i=0;i<nn;i++){
            const uint8_t*q=blob+bp+2+(size_t)i*8;
            s.tnodes[i].prop=(int8_t)q[0];
            s.tnodes[i].thresh=q[1];
            s.tnodes[i].left=q[2]|(q[3]<<8);
            s.tnodes[i].right=q[4]|(q[5]<<8);
            s.tnodes[i].ctx=q[6]|(q[7]<<8);
            if(s.tnodes[i].prop>=CJ_NPROP){ free(blob); return -1; }
            if(s.tnodes[i].prop>=0&&
               (s.tnodes[i].left>=nn||s.tnodes[i].right>=nn)){
                free(blob); return -1; }
            if(s.tnodes[i].prop<0){
                if(s.tnodes[i].ctx>=4096){ free(blob); return -1; }
                if(s.tnodes[i].ctx+1>nleaf)nleaf=s.tnodes[i].ctx+1;
            }
        }
        s.nleaf_tree=nleaf;
        bp+=2+(size_t)nn*8;
        if(cfg.leafpred){
            if(bp+(size_t)nleaf>blob_raw_len){ free(blob); return -1; }
            s.leaf_modes=malloc(nleaf);
            memcpy(s.leaf_modes,blob+bp,nleaf); bp+=nleaf;
            int nmodes=(cfg.mask&CJ_WGT)?9:8;
            for(int i=0;i<nleaf;i++)
                if(s.leaf_modes[i]>=nmodes){ free(blob); return -1; }
        }
    }
    s.nleaf=s.tnodes?s.nleaf_tree:cj_nleaf_prod(&cfg);
    s.nctx_eff=s.tnodes?s.nleaf_tree:cj_nctx(&cfg);
    int nctx=s.nctx_eff;
    if(cfg.mask&CJ_LEAF){
        if(bp+(size_t)s.nleaf*2>blob_raw_len){ free(blob); return -1; }
        s.leaf_off=malloc(s.nleaf); s.leaf_mult=malloc(s.nleaf);
        memcpy(s.leaf_off,blob+bp,s.nleaf); bp+=s.nleaf;
        memcpy(s.leaf_mult,blob+bp,s.nleaf); bp+=s.nleaf;
        for(int i=0;i<s.nleaf;i++)
            if(s.leaf_mult[i]>2){ free(blob); return -1; }
    }
    uint8_t *clinit_q=NULL;
    if(cfg.mask&CJ_CLUSTER){
        if(bp+(size_t)nctx>blob_raw_len){ free(blob); return -1; }
        s.assign=malloc(nctx);
        memcpy(s.assign,blob+bp,nctx); bp+=nctx;
        for(int i=0;i<nctx;i++) if(s.assign[i]>=Kc){ free(blob); return -1; }
        if(cfg.clinit){
            if(bp+(size_t)Kc*24>blob_raw_len){ free(blob); return -1; }
            clinit_q=malloc((size_t)Kc*24);
            memcpy(clinit_q,blob+bp,(size_t)Kc*24);
            bp+=(size_t)Kc*24;
        }
    }
    if(jlm_hdr){
        if(bp>=blob_raw_len){ free(blob); return -1; }
        g_jlm_ndict=blob[bp++];
        if(g_jlm_ndict>16||bp+(size_t)g_jlm_ndict*4>blob_raw_len){
            free(blob); return -1; }
        for(int k=0;k<g_jlm_ndict;k++){
            uint32_t v; memcpy(&v,blob+bp,4); bp+=4;
            if(v<1||v>(uint32_t)s.n){ free(blob); return -1; }
            g_jlm_dict[k]=(int)v;
        }
    }
    free(blob);
    s.nprob_ctx=(s.assign&&!cfg.clmode)?Kc:nctx;
    s.probs=malloc((size_t)s.nprob_ctx*24*2);
    esc_register_base(s.probs,(size_t)s.nprob_ctx*24,6,cj_eb(&cfg),cj_pb(&cfg));
    if(s.assign&&clinit_q){
        if(cfg.clmode){
            for(int ctx=0;ctx<nctx;ctx++){
                int k=s.assign[ctx];
                for(int q=0;q<24;q++)
                    s.probs[(size_t)ctx*24+q]=
                        (uint16_t)((clinit_q[k*24+q]<<4)+8);
            }
        } else {
            for(int k=0;k<Kc;k++)for(int q=0;q<24;q++)
                s.probs[k*24+q]=(uint16_t)((clinit_q[k*24+q]<<4)+8);
        }
        s.touched=NULL;
    } else s.touched=calloc(s.nprob_ctx,1);
    s.flag_prob=malloc((size_t)s.nleaf*2);
    for(int i=0;i<s.nleaf;i++)s.flag_prob[i]=2048;
    if(cfg.chmajor) cj_planes_setup(&s,px,1);
    Dec dec; dec_init(&dec,data+20+zlen,len-20-zlen);
    g_adapt_shift=cfg.adapt;
    int rc=0;
    if(cfg.tile){ uint16_t mp[9][4];
        for(int i=0;i<9;i++)for(int j=0;j<4;j++)mp[i][j]=2048;
        rc=cj_modes_dec(&s,&dec,mp); }
    if(!rc) rc=cj_pass(&s,px,NULL,&dec,2);
    g_adapt_shift=5;
    free(clinit_q); free(s.rct); free(s.tmodes); free(s.tnodes);
    free(s.leaf_modes); free(s.leaf_off); free(s.leaf_mult);
    free(s.assign); free(s.probs); free(s.touched); free(s.flag_prob);
    cj_planes_free(&s);
    if(jlm_hdr){ g_jlm_decode=0;
        free(g_jlm_tok.seen); g_jlm_tok.seen=NULL;
        free(g_jlm_tok.seenset); g_jlm_tok.seenset=NULL; }
    return rc;
}

static uint8_t *cj_encode(uint32_t*px,int w,int h,int mask_dflt,
                          size_t*out_len){
    return cj_encode_cfg(px,w,h,mask_dflt,-1,out_len);
}
static int cj_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    return cj_decode_casc(data,len,px,w,h,NULL);
}
/* work-jcasc: hdr[3]=14 payload = 8B cascade cfg
   [key,setmax,casc_adapt,asplit,warm,xfsplit,0,0] + Mode J payload.
   mask_ovr/xf_ovr/hyst_ovr <0 = leave env/default. */
static uint8_t *jcasc_encode_cfg(uint32_t*px,int w,int h,int mask_dflt,
    int prevmode_ovr,const int casc[6],int mask_ovr,int xf_ovr,
    int hyst_ovr,int escstats_ovr,size_t*out_len){
    for(int i=0;i<6;i++) g_jcasc_ovr[i]=casc[i];
    g_jcasc_ovr_on=1; g_jcasc_mask_ovr=mask_ovr;
    g_jcasc_xf_ovr=xf_ovr; g_jcasc_hyst_ovr=hyst_ovr;
    g_jcasc_escstats_ovr=escstats_ovr;
    size_t len=0;
    uint8_t *p=cj_encode_cfg(px,w,h,mask_dflt,prevmode_ovr,&len);
    g_jcasc_ovr_on=0; g_jcasc_mask_ovr=-1;
    g_jcasc_xf_ovr=-1; g_jcasc_hyst_ovr=-1; g_jcasc_escstats_ovr=-1;
    if(!p){ *out_len=0; return NULL; }
    uint8_t *out=malloc(len+8);
    for(int i=0;i<6;i++) out[i]=(uint8_t)casc[i];
    out[6]=0; out[7]=0;
    memcpy(out+8,p,len); free(p);
    *out_len=len+8;
    return out;
}
static int jcasc_decode(const uint8_t*data,size_t len,uint32_t*px,
                        int w,int h){
    if(len<8||data[6]||data[7]) return -1;
    int casc[6]={data[0],data[1],data[2],data[3],data[4],data[5]};
    return cj_decode_casc(data+8,len-8,px,w,h,casc);
}
static size_t g_jcasc_casc_len=0; /* cascade trial size this encode */
static int jcasc_enabled(void){
    const char *e=getenv("HP_JCASC");
    if(e) return atoi(e)!=0;
    if(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))) return 1;
    const char *c=getenv("HP_CAND");
    return c&&strstr(c,"jcasc")!=NULL;
}

#include "cascade.inc.c"
#include "cath.inc.c"

/* ---------- merged tiers + candidate tournament (work-merge2-img) ----
   HP_TIER=archive (default) | fast | edit. Tier sets env defaults only
   where unset, so explicit HP_* knobs always override. archive = full
   mainline tournament (exact speed opts, byte-identical mode outputs)
   + value-set / delta-palette / flat candidates: never-worse vs
   mainline by construction. fast/edit = work-speed tiers + gated
   candidates (size deltas measured, see work-merge2-img/RESULTS.md).
   HP_CAND=vs,pal,flat|none overrides candidate set; HP_NOCAND=1 = none.
   Memory gates (archive): n>8MP drops A/B/C/E/F/d-orig (hazard modes,
   work-speed RESULTS sec.6) and pins G to the fast config; n>12MP
   bands G at 512 rows x up to 4 threads. */
static int g_tier=0; /* 0 archive 1 fast 2 edit */
static void hp_setenv_dflt(const char*n,const char*v){
    if(!getenv(n)) setenv(n,v,1); }
static void hp_tier_setup(size_t n){
    const char *t=getenv("HP_TIER");
    g_tier=(t&&!strcmp(t,"fast"))?1:(t&&!strcmp(t,"edit"))?2:0;
    hp_setenv_dflt("HP_SPEED","1");
    hp_setenv_dflt("HP_MTFFAST","1");
    if(g_tier==1){ /* fast: aGP prune cfg (work-speed sec.5) */
        hp_setenv_dflt("HP_GONLY","1"); hp_setenv_dflt("HP_TILEPRED","1");
        hp_setenv_dflt("HP_ITER","2"); hp_setenv_dflt("HP_NOSWEEP","1");
        hp_setenv_dflt("HP_FAST","1"); hp_setenv_dflt("HP_MODES","aGPCB");
        hp_setenv_dflt("HP_BGATE","16");
        hp_setenv_dflt("HP_MATCHCAP","1024"); hp_setenv_dflt("HP_CHAIN","8");
        hp_setenv_dflt("HP_SYMPRUNE","1"); hp_setenv_dflt("HP_MATCHSTEP","1");
        hp_setenv_dflt("HP_FLAT_SUBSET","1");
        if(n>4000000){ hp_setenv_dflt("HP_BANDROWS","512");
                       hp_setenv_dflt("HP_THREADS","4"); }
    } else if(g_tier==2){ /* edit: aP exact + gated candidates */
        hp_setenv_dflt("HP_GONLY","1"); hp_setenv_dflt("HP_TILEPRED","1");
        hp_setenv_dflt("HP_ITER","2"); hp_setenv_dflt("HP_NOSWEEP","1");
        hp_setenv_dflt("HP_FAST","1"); hp_setenv_dflt("HP_MODES","aPCB");
        hp_setenv_dflt("HP_BGATE","16");
        hp_setenv_dflt("HP_FLAT_SUBSET","1");
    } else if(n>524288){ /* archive: G sweep only <=0.5MP (measured
        alpha-1 sweep archive 225 cpu, VS won anyway; sweep wins are
        cathedral/synthetic class <=0.2MP). Above: G fast config,
        all modes + candidates = superset of mainline-fast. */
        hp_setenv_dflt("HP_GONLY","1"); hp_setenv_dflt("HP_TILEPRED","1");
        hp_setenv_dflt("HP_ITER","2"); hp_setenv_dflt("HP_NOSWEEP","1");
        hp_setenv_dflt("HP_FAST","1");
        if(n>8000000) hp_setenv_dflt("HP_MODES","afGP");
        if(n>12000000){ hp_setenv_dflt("HP_BANDROWS","512");
                        hp_setenv_dflt("HP_THREADS","4"); }
    } else if(n>8000000){ /* archive memory/time gate */
        hp_setenv_dflt("HP_MODES","afGP");
        hp_setenv_dflt("HP_GONLY","1"); hp_setenv_dflt("HP_TILEPRED","1");
        hp_setenv_dflt("HP_ITER","2"); hp_setenv_dflt("HP_NOSWEEP","1");
        hp_setenv_dflt("HP_FAST","1");
        if(n>12000000){ hp_setenv_dflt("HP_BANDROWS","512");
                        hp_setenv_dflt("HP_THREADS","4"); }
    }
    fprintf(stderr,"tier %s n=%zu modes=%s\n",
            g_tier==1?"fast":g_tier==2?"edit":"archive",n,
            getenv("HP_MODES")?getenv("HP_MODES"):"all");
}
/* ---------- flat2 mode (work-flat2, hdr[3]=12) ----------
   Ideas only, clean-room: palette (<=4096, variant <=16384, partial +
   literal escape) + neighbor value-set tokens (copy W/N/NW/NE/WW/NN)
   with eq6 neighbor-equality contexts (a==b,a==c,a==d,a==ww,b==c,b==nn)
   x alpha-class x prev-token, run / vertical-match tokens, MTF recent
   palette value set, learned frequent channel-delta palette, LZ over
   palette-index stream, palette-blob planar-delta re-compaction,
   NN-greedy palette ordering. Clustered rANS (ans_build), alphabet
   trimmed to max symbol used. All variants trial-encoded by caller
   tournament; never-worse by mode selection. */
#define F2_NCTX 2048
#define F2_CTX_IDXRES 1024
#define F2_CTX_LIT 1216
#define F2_CTX_LEN 1248
#define F2_CTX_MTF 1272
#define F2_CTX_DELTA 1280
#define F2_CTX_LZ 1288
typedef struct { ASym *s; size_t n,cap; Extra *e; size_t ne,cape; int maxsym; } F2Buf;
static void f2_sym(F2Buf*b,int sym,int ctx,int *res_cnt){
    if(sym>=256||ctx>=F2_NCTX){ fprintf(stderr,"flat2 sym/ctx overflow %d %d\n",sym,ctx); exit(2); }
    if(sym>b->maxsym)b->maxsym=sym;
    if(b->n>=b->cap){ b->cap=b->cap?b->cap*2:1<<20;
        b->s=realloc(b->s,sizeof(ASym)*b->cap); }
    b->s[b->n].sym=(uint16_t)sym; b->s[b->n].small=-1; b->s[b->n].ctx=ctx;
    b->s[b->n].prop=0; b->n++;
    res_cnt[ctx*256+sym]++;
}
static void f2_hyb(F2Buf*b,int v,int ctx,int *res_cnt){
    uint32_t ex; int nb; int t=hyb_token(v,&ex,&nb);
    f2_sym(b,t,ctx,res_cnt); b->s[b->n-1].prop=1; /* escmix hybrid mark */
    if(nb){ if(b->ne>=b->cape){ b->cape=b->cape?b->cape*2:1<<20;
                b->e=realloc(b->e,sizeof(Extra)*b->cape); }
            b->e[b->ne].val=ex; b->e[b->ne].nbits=(uint8_t)nb; b->ne++; }
}
/* idx16 per pixel for ordered palette (np<=16384); 0xFFFF = not in palette */
static uint16_t *f2_idx(uint32_t*px,size_t n,PalEnt*pal,int np){
    int cap=1024; while(cap<np*4)cap*=2;
    int shift=32-__builtin_ctz((unsigned)cap);
    uint32_t *keys=malloc(cap*4); int *pos=malloc(cap*4);
    uint8_t *used=calloc(cap,1);
    for(int i=0;i<np;i++){ uint32_t k=pal[i].col;
        int s=(int)((uint32_t)((k^(k>>18))*0x9E3779B1u)>>shift);
        while(used[s]) s=(s+1)&(cap-1);
        used[s]=1; keys[s]=k; pos[s]=i; }
    uint16_t *idx=malloc(n*2);
    for(size_t i=0;i<n;i++){ uint32_t k=px[i];
        int s=(int)((uint32_t)((k^(k>>18))*0x9E3779B1u)>>shift);
        while(used[s]&&keys[s]!=k) s=(s+1)&(cap-1);
        idx[i]=used[s]?(uint16_t)pos[s]:0xFFFF; }
    free(keys);free(pos);free(used); return idx;
}
static int f2_cmp_nn_start(const void*A,const void*B){ return cmp_freq(A,B); }
/* greedy nearest-neighbor palette order (np<=4096), start = most frequent */
static void f2_order_nn(PalEnt*pal,int np){
    if(np<=2)return;
    qsort(pal,np,sizeof(PalEnt),f2_cmp_nn_start);
    PalEnt *out=malloc(sizeof(PalEnt)*np); uint8_t *used=calloc(np,1);
    out[0]=pal[0]; used[0]=1;
    for(int i=1;i<np;i++){
        uint32_t cur=out[i-1].col; int best=-1; long bestd=1L<<60;
        for(int j=0;j<np;j++){ if(used[j])continue;
            long d=0;
            for(int c=0;c<3;c++){ int dd=(int)((pal[j].col>>(8*c))&0xFF)-(int)((cur>>(8*c))&0xFF); d+=dd<0?-dd:dd; }
            int da=(int)(pal[j].col>>24)-(int)(cur>>24); d+=2*(da<0?-da:da);
            if(d<bestd){bestd=d;best=j;}
        }
        out[i]=pal[best]; used[best]=1;
    }
    memcpy(pal,out,sizeof(PalEnt)*np); free(out); free(used);
}
/* ---------- flatdp: cost-aware DP token choice (work-flatdp) ----------
   Encoder-only: DP variants 111..120 map to a base flat2 var and the
   emitted stream is stored under the BASE var id, so the merge3 flat2
   decoder (hdr[3]=13) reads DP files unchanged -- every DP token
   (neighbor 0..5, idxres 6, literal 7, run 8, vm 9, MTF 10, LZ 11,
   delta 12) is already legal in the base var's decoder, with the same
   ctx formula. No format change.
   Why DP state is tiny: neighbor idx values, eq6, alpha-class and the
   per-pixel MTF list are all functions of the image alone (MTF updates
   once per token with the token's first pixel; for adv=1 tokens and
   for run tokens -- covered pixels share the first pixel's idx -- the
   MTF list before pixel i is the per-pixel simulation). So the only
   choice-dependent state is prev-token class (4, or 2 for prev0 ctx
   vars, or 1 for no-prev ctx vars). Forward DP over positions x
   prev-class, options = every legal token at i priced by estimated
   rANS symbol cost + hybrid extra bits. VM/LZ tokens (adv>1, covered
   idx differ) break MTF determinism, so MTF is not offered in
   VM/LZ DP variants (118/119 or HP_FLATDP_VM/LZ).
   Costs: pass 1 is the base var's greedy stream. Cost table from its
   res_cnt, three modes (HP_FLATDP_COST): 0 = per-ctx empirical with
   family-prior shrinkage M (HP_FLATDP_M, default 16); 1 = true
   clustered rANS costs (AnsCosts from ans_build_c at the winning K);
   2 = mean of both. Iterate (HP_FLATDP_ITER, default 2): DP stream
   recount -> new costs -> DP again. Every DP blob and the greedy blob
   are ans_build'ed for real and the min kept, so a DP var is never
   worse than its base var; the tournament keeps it never-worse
   overall. Env knobs are encoder-only. */
static int f2_ctx_of(int var,int eq6,int aclass,int prevtok,int x,int y,
                     int a,int bb,int c,int d,int ww,int nn,
                     const uint16_t*idx,size_t i,int w){
    int prev0=(prevtok==0||prevtok==8)?1:0;
    if(var==28) return eq6;
    if(var==31||var==74||var==98||var==99||var==100||var==101||var==102||var==105||var==107||var==110)
        return ((eq6*4)+prevtok)*3+aclass;
    if(var==96||var==109){ int gd=a==0xFFFF||bb==0xFFFF?99:abs(a-bb);
        int gb=gd==0?0:gd==1?1:gd<=4?2:3;
        return ((eq6*4)+prevtok)*4+gb; }
    if((var>=47&&var<=55)||var==60||var==61) return eq6*2+prev0;
    if(var==71||var==93) return (((eq6*3)+aclass)*2+prev0)*2+((x==0||y==0)?1:0);
    if(var==72||var==94||var==104||var==106||var==108){
        int lr=0; while(x>lr&&lr<8&&idx[i-1-lr]==a)lr++;
        int lb=lr==0?0:lr==1?1:lr<=3?2:lr<=7?3:4;
        return (eq6*3+aclass)*5+lb; }
    if(var==73||var==103){ int gd=a==0xFFFF||bb==0xFFFF?99:abs(a-bb);
        int gb=gd==0?0:gd==1?1:gd<=4?2:3;
        return (eq6*3+aclass)*4+gb; }
    if(var==75||var==95){ int eq8=eq6|((a==nn)?64:0)|((bb==ww)?128:0);
        return eq8*2+prev0; }
    if(var==76){ int cand6[6]={a,bb,c,d,ww,nn}; int distinct=0;
        for(int k=0;k<6;k++){ int seen=0;
            for(int j=0;j<k;j++) if(cand6[j]==cand6[k])seen=1;
            if(!seen)distinct++; }
        int db=distinct<=1?0:distinct==2?1:distinct==3?2:3;
        return (eq6*3+aclass)*4+db; }
    return ((eq6*3)+aclass)*2+prev0;
}
static int f2dp_states(int var){
    if(var==31||var==74||var==96||var==98||var==99||var==100||var==101||
       var==102||var==105||var==107||var==109||var==110) return 4;
    if(var==28||var==72||var==73||var==76||var==103||var==104||
       var==106||var==108) return 1;
    return 2;
}
static int f2dp_next_state(int tok,int S){
    int cl=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:
           (tok==10||tok==11)?2:3;
    return S==4?cl:S==2?(cl==0):0;
}
static void f2dp_free_ac(AnsCosts*ac){
    if(!ac)return;
    free(ac->assign); free(ac->res_cost);
    if(ac->small_cost){ for(int i=0;i<ac->nsmall;i++)free(ac->small_cost[i]);
        free(ac->small_cost); }
    free(ac->small_alpha); memset(ac,0,sizeof(*ac));
}
/* cost[ctx*256+sym] in bits */
static float *f2dp_costs(const int*res_cnt,AnsCosts*ac,int mode,double M){
    float *cost=malloc(sizeof(float)*F2_NCTX*256);
    /* family priors: main/idxres/lit/len/mtf/delta/lz ctx ranges */
    static const int fam_hi[7]={1024,1216,1248,1272,1280,1288,F2_NCTX};
    double famcnt[7][256]; double famtot[7];
    memset(famcnt,0,sizeof(famcnt)); memset(famtot,0,sizeof(famtot));
    for(int ctx=0;ctx<F2_NCTX;ctx++){
        int fam=0; while(ctx>=fam_hi[fam])fam++;
        const int*rc=res_cnt+(size_t)ctx*256;
        for(int s=0;s<256;s++) if(rc[s]){ famcnt[fam][s]+=rc[s]; famtot[fam]+=rc[s]; }
    }
    for(int ctx=0;ctx<F2_NCTX;ctx++){
        int fam=0; while(ctx>=fam_hi[fam])fam++;
        const int*rc=res_cnt+(size_t)ctx*256;
        long tot=0; for(int s=0;s<256;s++)tot+=rc[s];
        float *co=cost+(size_t)ctx*256;
        for(int s=0;s<256;s++){
            double prior=(famcnt[fam][s]+0.25)/(famtot[fam]+64.0);
            double cctx=-log2((rc[s]+M*prior)/(tot+M));
            double c=cctx;
            if(mode>0&&ac&&ac->res_cost){
                int alpha=ac->alpha_res;
                const float*rcost=&ac->res_cost[(size_t)ac->assign[ctx]*alpha];
                double ccl=s<alpha?rcost[s]
                                  :rcost[alpha-1]+1.5*(s-(alpha-1));
                c=mode==1?ccl:0.5*(cctx+ccl);
            }
            co[s]=(float)c;
        }
    }
    return cost;
}
typedef struct {
    int S; size_t n;
    uint16_t *ctxs;      /* n*S */
    uint8_t *eq6,*hits;  /* hits: neighbor-hit bitmask */
    int8_t *rank;        /* MTF rank 0..63 or -1 */
    int8_t *didx;        /* delta idx or -1 (NULL if no delta) */
    uint8_t *ires_tok,*ires_nb; uint16_t *ires_ctx;
    uint8_t *lit_tok;    /* 4*n */ uint8_t *lit_nb;
    uint16_t *runmax,*vmmax;
    uint8_t *lz_n; uint16_t *lz_len; uint32_t *lz_dist; /* lz_stride/px */
    int lz_stride;
    uint8_t *mask; uint16_t *maskrun;
} F2DP;
static void f2dp_free(F2DP*p){
    if(!p)return;
    free(p->ctxs);free(p->eq6);free(p->hits);free(p->rank);free(p->didx);
    free(p->ires_tok);free(p->ires_nb);free(p->ires_ctx);
    free(p->lit_tok);free(p->lit_nb);free(p->runmax);free(p->vmmax);
    free(p->lz_n);free(p->lz_len);free(p->lz_dist);
    free(p->mask);free(p->maskrun);free(p);
}
typedef struct { int i,rw,hh,dist,score; } LmPCand;
static int lm_pcand_cmp(const void*A,const void*B){
    return ((const LmPCand*)B)->score-((const LmPCand*)A)->score; }
/* Greedy exact rect patches (2D long match): source fully above
   dest (dy>=hh), weighted by expensive-pixel integral image.
   Sets g_lm_patches + returns mask (caller owns) or NULL. */
static uint8_t *lm_extract_patches(uint32_t*px,int w,int h){
    size_t n=(size_t)w*h;
    free(g_lm_patches); g_lm_patches=NULL; g_lm_npatches=0;
    if(getenv("HP_LM_PATCH")&&!atoi(getenv("HP_LM_PATCH"))) return NULL;
    /* integral image of expensive weight (px != W and px != N) */
    int32_t *integ=calloc((size_t)(w+1)*(h+1),4);
    for(int y=0;y<h;y++){
        int32_t rowsum=0;
        for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int exp8=(x&&y&&px[i]!=px[i-1]&&px[i]!=px[i-w])?8:1;
            rowsum+=exp8;
            integ[(size_t)(y+1)*(w+1)+x+1]=integ[(size_t)y*(w+1)+x+1]+rowsum;
        }
    }
    #define LM_RECTSUM(x,y,rw,hh) (integ[(size_t)((y)+(hh))*(w+1)+(x)+(rw)] \
        -integ[(size_t)(y)*(w+1)+(x)+(rw)] \
        -integ[(size_t)((y)+(hh))*(w+1)+(x)] \
        +integ[(size_t)(y)*(w+1)+(x)])
    int HB=n>262144?20:18;
    int32_t *head=malloc((size_t)(1<<HB)*4), *prev=malloc(n*4);
    for(int i=0;i<(1<<HB);i++)head[i]=-1;
    LmPCand *cs=NULL; size_t nc=0,cap=0;
    int thresh=hp_env_int("HP_LM_PATCH_THRESH",256);
    for(size_t i=0;i+3<n;i++){
        uint32_t hh=(px[i]*0x9E3779B1u^px[i+1]*0x85EBCA6Bu^
                     px[i+2]*0xC2B2AE35u^px[i+3]*0x27D4EB2Fu)>>(32-HB);
        int x=(int)(i%w), y=(int)(i/w);
        if(x>0&&px[i]==px[i-1]){ prev[i]=head[hh]; head[hh]=(int32_t)i;
                                 continue; }
        int32_t cand=head[hh]; int steps=0,bestscore=0;
        LmPCand best={0,0,0,0,0};
        while(cand>=0&&steps<128){
            if(px[cand]==px[i]&&px[cand+1]==px[i+1]&&
               px[cand+2]==px[i+2]&&px[cand+3]==px[i+3]){
                size_t maxl=n-i; if(maxl>512)maxl=512;
                size_t L=match_len(px,cand,i,maxl);
                int dist=(int)(i-cand);
                int dy=dist/w,dx=dist%w; if(dx>w/2){dx-=w;dy++;}
                if(dy>=2&&L>=8){
                    int rw=(int)L; if(rw>w-x)rw=w-x; if(rw>256)rw=256;
                    for(int trial=0;trial<2;trial++){
                        int r2=trial?rw/2:rw; if(r2<8)continue;
                        int hh2=1;
                        while(y+hh2<h&&hh2<dy&&hh2<128){
                            if(memcmp(px+i+(size_t)hh2*w,
                                      px+cand+(size_t)hh2*w,
                                      (size_t)r2*4))break;
                            hh2++;
                        }
                        if(hh2>=2){
                            int score=LM_RECTSUM(x,y,r2,hh2)/8;
                            if(score>bestscore){ bestscore=score;
                                best=(LmPCand){(int)i,r2,hh2,dist,score}; }
                        }
                    }
                }
                if(L>=256)break;
            }
            cand=prev[cand]; steps++;
        }
        prev[i]=head[hh]; head[hh]=(int32_t)i;
        if(bestscore>=thresh){
            if(nc>=cap){ cap=cap?cap*2:65536;
                         cs=realloc(cs,cap*sizeof(LmPCand)); }
            cs[nc++]=best;
        }
    }
    free(head); free(prev); free(integ);
    #undef LM_RECTSUM
    if(!nc){ free(cs); return NULL; }
    qsort(cs,nc,sizeof(LmPCand),lm_pcand_cmp);
    uint8_t *mask=calloc(n,1);
    LmPatch *patches=NULL; int np=0,pcap=0;
    long covered=0;
    for(size_t k=0;k<nc;k++){
        LmPCand c=cs[k]; int ok=1;
        for(int r=0;r<c.hh&&ok;r++)
            for(int q=0;q<c.rw;q++)
                if(mask[c.i+(size_t)r*w+q]){ ok=0; break; }
        if(!ok)continue;
        for(int r=0;r<c.hh;r++)
            memset(mask+c.i+(size_t)r*w,1,c.rw);
        if(np>=pcap){ pcap=pcap?pcap*2:256;
                      patches=realloc(patches,pcap*sizeof(LmPatch)); }
        patches[np++]=(LmPatch){c.i,c.rw,c.hh,c.dist};
        covered+=(long)c.rw*c.hh;
    }
    free(cs);
    if(!np){ free(mask); free(patches); return NULL; }
    /* sort patches by position for decoder/wrapper */
    for(int a=1;a<np;a++){ LmPatch t=patches[a]; int b=a-1;
        while(b>=0&&patches[b].i>t.i){ patches[b+1]=patches[b]; b--; }
        patches[b+1]=t; }
    g_lm_patches=patches; g_lm_npatches=np;
    fprintf(stderr,"cand longmatch patches np=%d covered=%ld (%.3f)\n",
            np,covered,(double)covered/(double)n);
    return mask;
}
static F2DP *f2dp_prep(uint32_t*px,uint16_t*idx,int w,int h,int var,
                       int use_delta,int ndelta,int8_t deltas[63][4],
                       int want_vm,int want_lz){
    size_t n=(size_t)w*h;
    F2DP*p=calloc(1,sizeof(F2DP)); p->n=n; p->S=f2dp_states(var);
    { int so=hp_env_int("HP_FLATDP_S",0);
      if(so>=1&&so<p->S)p->S=so; } /* approx: price ctx by rep prevtok */
    p->ctxs=malloc(sizeof(uint16_t)*n*p->S);
    p->eq6=malloc(n); p->hits=malloc(n); p->rank=malloc(n);
    p->ires_tok=malloc(n); p->ires_nb=malloc(n);
    p->ires_ctx=malloc(sizeof(uint16_t)*n);
    p->lit_tok=malloc(4*n); p->lit_nb=malloc(n);
    p->runmax=malloc(sizeof(uint16_t)*n);
    if(want_vm)p->vmmax=malloc(sizeof(uint16_t)*n);
    if(use_delta&&ndelta)p->didx=malloc(n);
    /* delta lookup hash */
    uint32_t dkeys[256]; int8_t dvals[256]; uint8_t dused[256];
    memset(dused,0,sizeof(dused));
    if(p->didx) for(int k=0;k<ndelta;k++){
        uint32_t key; memcpy(&key,deltas[k],4);
        int s=(int)((key*2654435761u)>>24);
        while(dused[s])s=(s+1)&255;
        dused[s]=1; dkeys[s]=key; dvals[s]=(int8_t)k;
    }
    int mtf[64]; int mtf_n=0; for(int k=0;k<64;k++)mtf[k]=-1;
    int x=0,y=0;
    for(size_t i=0;i<n;i++){
        if(x==w){x=0;y++;}
        int a=x?idx[i-1]:(y?idx[i-w]:0);
        int bb=y?idx[i-w]:a;
        int c=(x&&y)?idx[i-w-1]:bb;
        int d=(y&&x+1<w)?idx[i-w+1]:bb;
        int ww=x>1?idx[i-2]:a;
        int nn=y>1?idx[i-2*w]:bb;
        int eq6=((a==bb)?1:0)|((a==c)?2:0)|((a==d)?4:0)|((a==ww)?8:0)|
                ((bb==c)?16:0)|((bb==nn)?32:0);
        p->eq6[i]=(uint8_t)eq6;
        uint32_t leftpx=x?px[i-1]:(y?px[i-w]:0);
        int aclass=((leftpx>>24)==0)?0:(((leftpx>>24)==255)?2:1);
        for(int s=0;s<p->S;s++){
            int prevtok=p->S==4?s:p->S==2?(s?0:1):1;
            p->ctxs[i*p->S+s]=(uint16_t)f2_ctx_of(var,eq6,aclass,prevtok,
                                                  x,y,a,bb,c,d,ww,nn,idx,i,w);
        }
        int candpos[6];
        candpos[0]=x?(int)i-1:(y?(int)i-w:-1);
        candpos[1]=y?(int)i-w:candpos[0];
        candpos[2]=(x&&y)?(int)i-w-1:candpos[1];
        candpos[3]=(y&&x+1<w)?(int)i-w+1:candpos[1];
        candpos[4]=x>1?(int)i-2:candpos[0];
        candpos[5]=y>1?(int)i-2*w:candpos[1];
        int hits=0;
        for(int k=0;k<6;k++)
            if(candpos[k]>=0&&px[candpos[k]]==px[i])hits|=1<<k;
        p->hits[i]=(uint8_t)hits;
        int rank=-1;
        if(idx[i]!=0xFFFF){ /* rank + per-pixel MTF update, one scan */
            int v=idx[i],pos=-1;
            for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
            rank=pos;
            if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
            for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
            mtf[0]=v;
        }
        p->rank[i]=(int8_t)rank;
        if(idx[i]!=0xFFFF){
            int ep=var==86?(a==0xFFFF?0:a)
                   :var==87?((a==0xFFFF?0:a)+(bb==0xFFFF?0:bb)-(c==0xFFFF?0:c))
                   :med(a==0xFFFF?0:a,bb==0xFFFF?0:bb,c==0xFFFF?0:c);
            int ictx=F2_CTX_IDXRES+((var==54||var==55||var==62||var==63)
                                    ?eq6*3+aclass:eq6);
            if(ictx>=F2_CTX_LIT)ictx=F2_CTX_IDXRES+eq6;
            uint32_t ex; int nb;
            p->ires_tok[i]=(uint8_t)hyb_token(zz_enc((int)idx[i]-ep),&ex,&nb);
            p->ires_nb[i]=(uint8_t)nb; p->ires_ctx[i]=(uint16_t)ictx;
        } else { p->ires_tok[i]=0; p->ires_nb[i]=0; p->ires_ctx[i]=0; }
        uint32_t pa=x?px[i-1]:(y?px[i-w]:0);
        uint32_t pb=y?px[i-w]:pa;
        uint32_t pc=(x&&y)?px[i-w-1]:pb;
        int nbsum=0;
        int want_lit=(idx[i]==0xFFFF||hp_env_int("HP_FLATDP_LIT",1)>=2);
        for(int ch=0;want_lit&&ch<4;ch++){
            int va=(pa>>(8*ch))&0xFF, vb=(pb>>(8*ch))&0xFF,
                vc=(pc>>(8*ch))&0xFF, v=(px[i]>>(8*ch))&0xFF;
            uint32_t ex; int nb;
            p->lit_tok[i*4+ch]=(uint8_t)hyb_token(zz_enc(v-med(va,vb,vc)),&ex,&nb);
            nbsum+=nb;
        }
        p->lit_nb[i]=(uint8_t)nbsum;
        if(p->didx){
            int dd[4],ok=1;
            for(int ch=0;ch<4;ch++){
                dd[ch]=(int)((px[i]>>(8*ch))&0xFF)-(int)((leftpx>>(8*ch))&0xFF);
                if(dd[ch]<-128||dd[ch]>127)ok=0;
            }
            int didx=-1;
            if(ok){
                uint32_t key=(uint32_t)(dd[0]&0xFF)|((uint32_t)(dd[1]&0xFF)<<8)|
                             ((uint32_t)(dd[2]&0xFF)<<16)|((uint32_t)(dd[3]&0xFF)<<24);
                int s=(int)((key*2654435761u)>>24);
                while(dused[s]&&dkeys[s]!=key)s=(s+1)&255;
                if(dused[s])didx=dvals[s];
            }
            p->didx[i]=(int8_t)didx;
        }
        x++;
    }
    /* run/vm max lengths, backward */
    if(g_lm&&want_lz&&g_lm_patch_on){
        p->mask=g_holes_patch?holes_extract_patches(px,idx,w,h)
                               :lm_extract_patches(px,w,h);
        if(p->mask){
            p->maskrun=malloc(sizeof(uint16_t)*n);
            int run=0;
            for(size_t ii=n;ii-- >0;){
                if(p->mask[ii])run=0; else run++;
                p->maskrun[ii]=(uint16_t)(run>8192?8192:run);
            }
        }
    }
    int runlen=0,uprun=0;
    x=w-1; y=h-1;
    for(size_t ii=n;ii-- >0;){
        runlen=(ii+1<n&&px[ii+1]==px[ii])?(runlen<65535?runlen+1:65535):1;
        p->runmax[ii]=(x&&px[ii]==px[ii-1])?(uint16_t)runlen:0;
        if(p->vmmax){
            uprun=(y&&px[ii]==px[ii-w])?(uprun<65535?uprun+1:65535):0;
            p->vmmax[ii]=(uint16_t)uprun;
        }
        if(--x<0){x=w-1;y--;}
    }
    if(want_lz){
        p->lz_stride=g_lm?6:4;
        p->lz_n=calloc(n,1);
        p->lz_len=malloc(sizeof(uint16_t)*p->lz_stride*n);
        p->lz_dist=malloc(sizeof(uint32_t)*p->lz_stride*n);
        if(g_lm){
        /* long-match: 4px hash, full window, adaptive chain,
           Pareto by (len, dy/dx cost), up to 6, min len 3 */
        int HB=n>262144?20:18;
        int32_t *head=malloc((size_t)(1<<HB)*4);
        for(int k=0;k<(1<<HB);k++)head[k]=-1;
        int32_t *prev=malloc(sizeof(int32_t)*n);
        int chain_lim=hp_env_int("HP_LM_FCHAIN",hp_tier_env()==0?512:64);
        for(size_t i=0;i+3<n;i++){
            uint32_t hh=(px[i]*0x9E3779B1u^px[i+1]*0x85EBCA6Bu^
                         px[i+2]*0xC2B2AE35u^px[i+3]*0x27D4EB2Fu)>>(32-HB);
            int cl[40],cd[40],nc=0,best=0;
            int32_t cand=head[hh]; int steps=0;
            while(cand>=0){
                int lim=chain_lim;
                if(best>=64)lim>>=3; else if(best>=32)lim>>=2;
                else if(best>=16)lim>>=1;
                if(steps>=lim)break;
                if(px[cand]==px[i]&&px[cand+1]==px[i+1]&&
                   px[cand+2]==px[i+2]&&px[cand+3]==px[i+3]&&
                   (best>=(int)(n-i)||px[cand+best]==px[i+best])){
                    size_t maxl=n-i; if(maxl>8192)maxl=8192;
                    size_t L=match_len(px,cand,i,maxl);
                    if(L>=3){
                        if((int)L>best)best=(int)L;
                        if(nc<40){ cl[nc]=(int)L; cd[nc]=(int)(i-cand); nc++; }
                        if(L>=512)break;
                    }
                }
                cand=prev[cand]; steps++;
            }
            prev[i]=head[hh]; head[hh]=(int32_t)i;
            float uc[40];
            for(int a=0;a<nc;a++)uc[a]=lm_dist_cost_est(cd[a],w);
            int kept=0;
            for(int a=0;a<nc&&kept<p->lz_stride;a++){
                int dom=0;
                for(int b=0;b<nc;b++)
                    if(b!=a&&cl[b]>=cl[a]&&uc[b]<=uc[a]&&
                       (cl[b]>cl[a]||uc[b]<uc[a]))
                        dom=1;
                if(!dom){ p->lz_len[i*p->lz_stride+kept]=(uint16_t)cl[a];
                          p->lz_dist[i*p->lz_stride+kept]=(uint32_t)cd[a];
                          kept++; }
            }
            p->lz_n[i]=(uint8_t)kept;
        }
        free(head); free(prev);
        } else {
        int32_t *head=malloc(sizeof(int32_t)*65536);
        for(int k=0;k<65536;k++)head[k]=-1;
        int32_t *prev=malloc(sizeof(int32_t)*n);
        #define F2DP_HASH(q) ((int)((((uint32_t)idx[q]*2654435761u)^ \
            ((uint32_t)idx[q+1]*40503u)^((uint32_t)idx[q+2]*65599u))>>16)&65535)
        for(size_t i=0;i+2<n;i++){
            int hh=F2DP_HASH(i);
            int32_t cand=head[hh]; int steps=0;
            /* collect up to 4 Pareto (len,dist) candidates */
            int cl[8],cd[8],nc=0;
            while(cand>=0&&steps<16){
                size_t dist=i-(size_t)cand;
                if(dist>(size_t)1<<20)break;
                if(px[cand]==px[i]&&px[cand+1]==px[i+1]&&px[cand+2]==px[i+2]){
                    size_t maxl=n-i; if(maxl>4096)maxl=4096;
                    size_t L=3; while(L<maxl&&px[cand+L]==px[i+L])L++;
                    if(L>=4&&nc<8){ cl[nc]=(int)L; cd[nc]=(int)dist; nc++; }
                    if(L>=256)break;
                }
                cand=prev[cand]; steps++;
            }
            int kept=0;
            for(int a2=0;a2<nc&&kept<4;a2++){
                int dom=0;
                for(int b2=0;b2<nc;b2++)
                    if(b2!=a2&&cl[b2]>=cl[a2]&&cd[b2]<=cd[a2]&&
                       (cl[b2]>cl[a2]||cd[b2]<cd[a2]))dom=1;
                if(!dom){ p->lz_len[i*4+kept]=(uint16_t)cl[a2];
                          p->lz_dist[i*4+kept]=(uint32_t)cd[a2]; kept++; }
            }
            p->lz_n[i]=(uint8_t)kept;
            prev[i]=head[hh]; head[hh]=(int32_t)i;
        }
        #undef F2DP_HASH
        free(head); free(prev);
        } /* end non-lm lz prep */
    }
    return p;
}
/* one DP pass: fills out buf + res_cnt, returns est bits, tok counts,
   stream hash. offer flags from env/var. */
static uint64_t f2dp_run(F2DP*p,const float*cost,uint32_t*px,uint16_t*idx,
                         int w,int h,int var,int mtf_offer,int use_run,
                         int use_vm,int use_lz,int use_lit,
                         F2Buf*out,int*res_cnt,double*est_bits,long tokcnt[13]){
    size_t n=p->n; int S=p->S;
    float *dp=malloc(sizeof(float)*(n+1)*S);
    int32_t *back_from=malloc(sizeof(int32_t)*(n+1)*S);
    int8_t *back_tp=malloc((n+1)*S); /* tok*4+prev_state, -1 unset */
    int32_t *back_aux=use_lz?malloc(sizeof(int32_t)*(n+1)*S):NULL;
    for(size_t i=0;i<(n+1)*(size_t)S;i++){ dp[i]=1e30f; back_tp[i]=-1; }
    int ns_tab[13]; for(int t=0;t<13;t++)ns_tab[t]=f2dp_next_state(t,S);
    /* compact main-token costs: cost16[ctx*16+tok], L2-resident */
    float *cost16=malloc(sizeof(float)*F2_NCTX*16);
    for(int ctx=0;ctx<F2_NCTX;ctx++)
        memcpy(cost16+ctx*16,cost+(size_t)ctx*256,sizeof(float)*16);
    int init=p->S==4?3:0;
    dp[init]=0;
    /* hyb token/nb tables for lengths up to 65535 */
    static uint8_t len_tok[65536],len_nb[65536]; static int len_init=-1;
    if(len_init!=g_hyb_split){ len_init=g_hyb_split;
        for(int v=0;v<65536;v++){ uint32_t ex; int nb;
            len_tok[v]=(uint8_t)hyb_token(v,&ex,&nb); len_nb[v]=(uint8_t)nb; } }
    #define F2DP_RELAX(tgt,tok_,c_,aux_) do{ \
        float nc_=cur+(c_); \
        size_t ti_=(size_t)(tgt)*S+ns_tab[tok_]; \
        if(nc_<dp[ti_]-1e-6f){ dp[ti_]=nc_; back_from[ti_]=(int32_t)i; \
            back_tp[ti_]=(int8_t)((tok_)*4+s); \
            if(back_aux)back_aux[ti_]=(aux_); } }while(0)
    int dx_=0;
    for(size_t i=0;i<n;i++){
        if(dx_==w)dx_=0;
        if(p->mask&&p->mask[i]){
            for(int s=0;s<S;s++){
                float cur=dp[i*S+s];
                if(cur<dp[(i+1)*S+s]){
                    dp[(i+1)*S+s]=cur;
                    back_from[(i+1)*S+s]=(int32_t)i;
                    back_tp[(i+1)*S+s]=-2;
                    if(back_aux)back_aux[(i+1)*S+s]=0;
                }
            }
            dx_++; continue;
        }
        int eq6=p->eq6[i];
        int eq3=(eq6&1)|(((eq6>>1)&1)<<1)|(((eq6>>4)&1)<<2);
        /* secondary costs (state-independent) */
        float c_mtf=1e30f,c_delta=1e30f,c_ires=1e30f,c_lit=1e30f;
        int rank=p->rank[i];
        if(mtf_offer&&rank>=0&&rank<mtf_offer)
            c_mtf=cost[(size_t)(F2_CTX_MTF+eq3)*256+rank];
        if(p->didx&&p->didx[i]>=0)
            c_delta=cost[(size_t)(F2_CTX_DELTA+eq3)*256+p->didx[i]];
        if(idx[i]!=0xFFFF)
            c_ires=cost[(size_t)p->ires_ctx[i]*256+p->ires_tok[i]]+p->ires_nb[i];
        if(use_lit&&(idx[i]==0xFFFF||use_lit>=2)){
            c_lit=p->lit_nb[i];
            for(int ch=0;ch<4;ch++)
                c_lit+=cost[(size_t)(F2_CTX_LIT+ch*8+eq3)*256+p->lit_tok[i*4+ch]];
        }
        int hits=p->hits[i];
        /* run/vm edges only near a run/vm start: mid-run starts are
           dominated by starting earlier, and ungated edges in long
           flat runs cost ~100 relaxes/pixel for ~0.1% (measured) */
        int runmax=(use_run&&p->runmax[i]>=2&&
                    (dx_<=1||px[i-2]!=px[i]))?p->runmax[i]:0;
        int vmmax=(use_vm&&p->vmmax&&p->vmmax[i]>=2&&
                   (dx_==0||px[i-1]!=px[i-1-w]))?p->vmmax[i]:0;
        if(p->maskrun){
            if(runmax>p->maskrun[i])runmax=p->maskrun[i];
            if(vmmax>p->maskrun[i])vmmax=p->maskrun[i];
        }
        for(int s=0;s<S;s++){
            float cur=dp[i*S+s];
            if(cur>=1e29f)continue;
            const float*co=cost16+(size_t)p->ctxs[i*S+s]*16;
            for(int k=0;k<6;k++) if(hits&(1<<k))
                F2DP_RELAX(i+1,k,co[k],0);
            if(c_mtf<1e29f)   F2DP_RELAX(i+1,10,co[10]+c_mtf,0);
            if(c_delta<1e29f) F2DP_RELAX(i+1,12,co[12]+c_delta,0);
            if(c_ires<1e29f)  F2DP_RELAX(i+1,6,co[6]+c_ires,0);
            if(c_lit<1e29f)   F2DP_RELAX(i+1,7,co[7]+c_lit,0);
            if(runmax>=2){
                for(int L=2;;){
                    float cc=co[8]+cost[(size_t)(F2_CTX_LEN+eq3)*256+len_tok[L-1]]
                             +len_nb[L-1];
                    F2DP_RELAX(i+L,8,cc,0);
                    if(L>=runmax)break;
                    int nl=L<8?L+1:L+(L>>1);
                    if(nl>runmax)nl=runmax;
                    /* row-boundary lengths */
                    int rb=w-dx_; if(rb>L&&rb<nl&&rb<=runmax)nl=rb;
                    if(rb+w>L&&rb+w<nl&&rb+w<=runmax)nl=rb+w;
                    L=nl;
                }
            }
            if(vmmax>=2){
                for(int L=2;;){
                    float cc=co[9]+cost[(size_t)(F2_CTX_LEN+8+eq3)*256+len_tok[L-1]]
                             +len_nb[L-1];
                    F2DP_RELAX(i+L,9,cc,0);
                    if(L>=vmmax)break;
                    int nl=L<8?L+1:L+(L>>1);
                    if(nl>vmmax)nl=vmmax;
                    L=nl;
                }
            }
            if(use_lz&&p->lz_n&&p->lz_n[i]){
                for(int q=0;q<p->lz_n[i];q++){
                    int maxl=p->lz_len[i*p->lz_stride+q];
                    if(p->maskrun&&maxl>p->maskrun[i])maxl=p->maskrun[i];
                    int dist=(int)p->lz_dist[i*p->lz_stride+q];
                    int dy=dist/w, dx=dist%w;
                    if(dx>w/2){dx-=w;dy+=1;}
                    uint32_t ex; int nbdy,nbdx;
                    int tdy=hyb_token(dy,&ex,&nbdy);
                    int tdx=hyb_token(zz_enc(dx),&ex,&nbdx);
                    float cdist=cost[(size_t)(F2_CTX_LZ+eq3)*256+tdy]+nbdy
                               +cost[(size_t)(F2_CTX_LZ+8+eq3)*256+tdx]+nbdx;
                    for(int L=g_lm?3:4;;){
                        if(L>maxl)break;
                        float cc=co[11]+cdist
                            +cost[(size_t)(F2_CTX_LEN+16+eq3)*256+len_tok[L-1]]
                            +len_nb[L-1];
                        F2DP_RELAX(i+L,11,cc,dist);
                        if(L>=maxl)break;
                        int nl=(g_lm&&L<24)?L+1:L<8?L+1:L+(L>>1);
                        if(nl>maxl)nl=maxl;
                        if(g_lm){ int rb=w-dx_;
                            if(rb>L&&rb<nl&&rb<=maxl)nl=rb; }
                        L=nl;
                    }
                }
            }
        }
        dx_++;
    }
    #undef F2DP_RELAX
    int bs=0; for(int s=1;s<S;s++) if(dp[n*S+s]<dp[n*S+bs])bs=s;
    *est_bits=dp[n*S+bs];
    /* backtrack */
    size_t ntok=0;
    for(size_t pos=n;pos>0;){ int tp=back_tp[pos*S+bs];
        if(tp==-2){ pos=(size_t)back_from[pos*S+bs]; continue; }
        if(tp<0){ fprintf(stderr,"flatdp backtrack broken at %zu\n",pos); exit(2); }
        size_t from=(size_t)back_from[pos*S+bs];
        bs=tp&3; pos=from; ntok++; }
    size_t *tpos=malloc(sizeof(size_t)*ntok);
    int8_t *ttok=malloc(ntok); int32_t *tadv=malloc(sizeof(int32_t)*ntok);
    int32_t *taux=malloc(sizeof(int32_t)*ntok);
    uint16_t *tctx=malloc(sizeof(uint16_t)*ntok);
    bs=0; for(int s=1;s<S;s++) if(dp[n*S+s]<dp[n*S+bs])bs=s;
    size_t ti=ntok;
    for(size_t pos=n;pos>0;){
        int tp=back_tp[pos*S+bs];
        if(tp==-2){ pos=(size_t)back_from[pos*S+bs]; continue; }
        int t=tp>>2; int ps=tp&3;
        size_t from=(size_t)back_from[pos*S+bs];
        ti--; tpos[ti]=from; ttok[ti]=(int8_t)t;
        tadv[ti]=(int32_t)(pos-from);
        taux[ti]=back_aux?back_aux[pos*S+bs]:0;
        tctx[ti]=p->ctxs[from*S+ps];
        bs=ps; pos=from;
    }
    free(dp);free(back_from);free(back_tp);free(back_aux);free(cost16);
    memset(tokcnt,0,sizeof(long)*13);
    uint64_t hash=1469598103934665603ull;
    int prevtok=3;
    for(size_t q=0;q<ntok;q++){
        size_t i=tpos[q]; int tok=ttok[q];
        int x=(int)(i%w), y=(int)(i/w);
        int a=x?idx[i-1]:(y?idx[i-w]:0);
        int bb=y?idx[i-w]:a;
        int c=(x&&y)?idx[i-w-1]:bb;
        int d=(y&&x+1<w)?idx[i-w+1]:bb;
        int ww=x>1?idx[i-2]:a;
        int nn=y>1?idx[i-2*w]:bb;
        uint32_t leftpx=x?px[i-1]:(y?px[i-w]:0);
        int aclass=((leftpx>>24)==0)?0:(((leftpx>>24)==255)?2:1);
        int ctx=f2_ctx_of(var,p->eq6[i],aclass,prevtok,x,y,a,bb,c,d,ww,nn,
                          idx,i,w);
        (void)tctx;
        int eq6=p->eq6[i];
        int eq3=(eq6&1)|(((eq6>>1)&1)<<1)|(((eq6>>4)&1)<<2);
        tokcnt[tok]++;
        hash^=(uint64_t)(tok+1)*0x9E3779B97F4A7C15ull+(uint64_t)tadv[q];
        hash*=1099511628211ull;
        if(tok>=0&&tok<=5){ f2_sym(out,tok,ctx,res_cnt); }
        else if(tok==10){ f2_sym(out,10,ctx,res_cnt);
            f2_sym(out,p->rank[i],F2_CTX_MTF+eq3,res_cnt); }
        else if(tok==12){ f2_sym(out,12,ctx,res_cnt);
            f2_sym(out,p->didx[i],F2_CTX_DELTA+eq3,res_cnt); }
        else if(tok==6){
            int x=(int)(i%w), y=(int)(i/w);
            int a=x?idx[i-1]:(y?idx[i-w]:0);
            int bb=y?idx[i-w]:a;
            int c=(x&&y)?idx[i-w-1]:bb;
            int ep=var==86?(a==0xFFFF?0:a)
                   :var==87?((a==0xFFFF?0:a)+(bb==0xFFFF?0:bb)-(c==0xFFFF?0:c))
                   :med(a==0xFFFF?0:a,bb==0xFFFF?0:bb,c==0xFFFF?0:c);
            f2_sym(out,6,ctx,res_cnt);
            f2_hyb(out,zz_enc((int)idx[i]-ep),p->ires_ctx[i],res_cnt);
        } else if(tok==7){
            int x=(int)(i%w), y=(int)(i/w);
            uint32_t pa=x?px[i-1]:(y?px[i-w]:0);
            uint32_t pb=y?px[i-w]:pa;
            uint32_t pc=(x&&y)?px[i-w-1]:pb;
            f2_sym(out,7,ctx,res_cnt);
            for(int ch=0;ch<4;ch++){
                int va=(pa>>(8*ch))&0xFF, vb=(pb>>(8*ch))&0xFF,
                    vc=(pc>>(8*ch))&0xFF, v=(px[i]>>(8*ch))&0xFF;
                f2_hyb(out,zz_enc(v-med(va,vb,vc)),
                       F2_CTX_LIT+ch*8+eq3,res_cnt);
            }
        } else if(tok==8||tok==9){
            f2_sym(out,tok,ctx,res_cnt);
            f2_hyb(out,tadv[q]-1,F2_CTX_LEN+(tok==8?0:8)+eq3,res_cnt);
        } else if(tok==11){
            int dist=taux[q];
            f2_sym(out,11,ctx,res_cnt);
            f2_hyb(out,tadv[q]-1,F2_CTX_LEN+16+eq3,res_cnt);
            int dy=dist/w, dx=dist%w;
            if(dx>w/2){dx-=w;dy+=1;}
            f2_hyb(out,dy,F2_CTX_LZ+eq3,res_cnt);
            f2_hyb(out,zz_enc(dx),F2_CTX_LZ+8+eq3,res_cnt);
        }
        prevtok=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:
                (tok==10||tok==11)?2:3;
    }
    free(tpos);free(ttok);free(tadv);free(taux);free(tctx);
    return hash;
}

/* Tournament gates/hints (gctx limit, VS2 fused hint, cascade
   flat2-winner skip) must see the GREEDY flat2 length, not the DP
   length: a smaller DP flat2 could otherwise skip a cascade/VS2/gctx
   trial that would have won in merge3, breaking never-worse.
   g_flat2_gate_len = min greedy blob over the var pool (= merge3
   flat2 candidate length exactly: same greedy var pool, same K sweep
   for greedy streams). flat2_gate_adjust returns a cand_len as the
   gates should see it (>= true cand_len, permissive: extra trials
   only, never a skipped winner). */
static size_t g_flat2_gate_len=0;
static size_t flat2_gate_adjust(size_t cand_len,size_t best_len){
    /* merge4: DP inactive (plain/HP_MERGE3-only) -> identity, so
       tournament gates are exactly merge3's */
    if((getenv("HP_FLATDP_OFF")&&atoi(getenv("HP_FLATDP_OFF")))||
       !((getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))||
         (getenv("HP_FLATDP")&&atoi(getenv("HP_FLATDP")))))
        return cand_len;
    if(!g_flat2_gate_len||!cand_len)return cand_len;
    size_t g=g_flat2_gate_len<best_len?g_flat2_gate_len:best_len;
    return cand_len>g?cand_len:g;
}

/* variant ids:
   20 eq6 per-pixel pal4096 alpha-order split4
   21 =20 + run/vm thr2        32 run/vm thr8   33 run/vm thr4
   22 =21 + MTF                27 =21 + LZ      37 =22 + LZ
   23 =21 pal16384             36 =20 pal16384
   24 =21 freq order           34 =21 NN order (np<=4096)
   25 =21 split2               26 =21 split3
   28 =20 eq6-only ctx         31 =21 rich prevclass ctx
   29 =21 + learned delta      35 =21 + delta only for literal px
   30 =21 palette planar-delta blob transform
   38 =22 pal16384             39 =37 pal16384  40 =22+delta35
   41 =40 pal16384             42 =21 + MTF rank<8 only
   43 =20 + MTF (no run/vm)    44 =43 pal16384
   45 =22 run/vm thr4          46 =22 run/vm thr8
   47 =21 ctx eq6 x prev0 only (no aclass)  48 =22 ctx eq6 x prev0
   49 =48 pal16384             50 =48 + delta35  51 =50 pal16384
   52 =48 + LZ                 53 =52 pal16384
   54 =48 + idxres ctx eq6 x aclass  55 =54 pal16384
   56 =43 + LZ   57 =44 + LZ   58 =43 + delta35   59 =44 + delta35
   60 =43 ctx eq6 x prev0   61 =60 pal16384
   62 =43 + idxres ctx eq6 x aclass   63 =62 pal16384
   64 =43 freq order   65 =43 NN order   66 =43 palette planar-delta blob
   67 =43 split2   68 =43 split3   69 =20 split2   70 =20 split3
   71 =43 ctx +edge flag   72 =43 ctx eq6 x aclass x leftrun-bucket
   73 =43 ctx eq6 x aclass x grad-bucket   74 =43 ctx eq6 x prevclass x aclass
   75 =43 ctx eq8 x prev0   76 =43 ctx eq6 x aclass x distinct-bucket
   83 =43 MTF rank<8   84 =43 MTF rank<64
   86 =43 idxres pred=left   87 =43 idxres pred=grad
   88 =43 + delta-all   90 =20 + delta-all   91 =20 + delta-lit
   93 =71 pal16384   94 =72 pal16384   95 =75 pal16384
   96 =43 ctx eq6 x prevclass x grad   98 =74 MTF rank<64   99 =74 split3
   100 =74 palblob   101 =74 NN order   102 =74 no MTF   103 =73 no MTF
   104 =72 no MTF   105 =65+74ctx   106 =65+72ctx   107 =66+74ctx   108 =66+72ctx
   109 =96 pal16384   110 =74 pal16384
   111 =74+DP  112 =101+DP  113 =100+DP  114 =103+DP  115 =43+DP
   116 =20+DP  117 =44+DP   118 =103+DP+VM(no MTF offer)
   119 =20+DP+LZ(no MTF offer)  120 =74+DP+delta palette
   DP vars store the base var id in the stream (no format change). */
static uint8_t *flat2_encode_var(uint32_t*px,int w,int h,int var,size_t*out_len){
    size_t n=(size_t)w*h;
    int var_in=var, dp=0, dp_vm=0, dp_lz=0, dp_delta=0;
    if(var>=111){ /* flatdp: map to base var, stream keeps base id */
        static const int dpbase[]={74,101,100,103,43,20,44,103,20,74,
                                   101,100,103,101,101};
        if(var>125) return NULL;
        g_lm_patch_on=(var_in==124||var_in==125);
        g_holes_patch=(var_in==125);
        dp=1; var=dpbase[var-111];
        dp_vm=(var_in==118||var_in>=121);
        dp_lz=(var_in==119||var_in>=121);
        dp_delta=(var_in==120);
        if(getenv("HP_FLATDP_VM"))dp_vm=atoi(getenv("HP_FLATDP_VM"));
        if(getenv("HP_FLATDP_LZ"))dp_lz=atoi(getenv("HP_FLATDP_LZ"));
        if(getenv("HP_FLATDP_DELTA"))dp_delta=atoi(getenv("HP_FLATDP_DELTA"));
    }
    int saved_split=g_hyb_split;
    g_hyb_split=(var==25||var==67||var==69)?2:(var==26||var==68||var==70||var==99)?3:4;
    int palcap=(var==23||var==36||var==38||var==39||var==41||var==44||var==49||var==51||var==53||var==55||var==57||var==59||var==61||var==63||var==93||var==94||var==95||var==109||var==110)?16384:4096;
    int runthr=(var==20||var==28||var==36||var==43||var==44||var>=56)?1<<30:
               (var==32||var==46)?8:(var==33||var==45)?4:2;
    int use_mtf=(var==22||var==37||var==38||var==39||var==40||var==41||var==42||var==43||var==44||var==45||var==46||var==48||var==49||var==50||var==51||var==52||var==53||var==54||var==55||(var>=56&&var<=68)||(var>=71&&var<=76)||var==83||var==84||var==86||var==87||var==88||(var>=93&&var<=101)||(var>=105&&var<=110));
    int mtf_max=(var==42||var==83)?8:(var==84||var==98)?64:32;
    int use_lz=(var==27||var==37||var==39||var==52||var==53||var==56||var==57);
    int use_delta=(var==29||var==35||var==40||var==41||var==50||var==51||var==58||var==59||var==88||var==90||var==91)||dp_delta;
    int delta_lit_only=(var==35||var==40||var==41||var==50||var==51||var==58||var==59||var==91);
    int np=0; PalEnt *pal=flat_uniques(px,n,1<<20,&np);
    if(!pal){ g_hyb_split=saved_split; return NULL; }
    if(np>palcap){ qsort(pal,np,sizeof(PalEnt),cmp_freq); np=palcap; }
    if(var==24||var==64) qsort(pal,np,sizeof(PalEnt),cmp_freq);
    else if((var==34||var==65||var==101||var==105||var==106)&&np<=4096) f2_order_nn(pal,np);
    else qsort(pal,np,sizeof(PalEnt),cmp_alpha);
    uint16_t *idx=f2_idx(px,n,pal,np);
    /* learned frequent channel deltas vs left, each channel in [-128,127] */
    int8_t deltas[63][4]; int ndelta=0;
    if(use_delta){
        int cap=1<<16, shift=32-16;
        uint32_t *keys=malloc(cap*4); int *cnt=calloc(cap,4);
        uint8_t *used=calloc(cap,1); int nd=0, overflow=0;
        for(int y=0;y<h&&!overflow;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            uint32_t pred=x?px[i-1]:(y?px[i-w]:0);
            int d[4],any=0,ok=1;
            for(int c=0;c<4;c++){ d[c]=(int)((px[i]>>(8*c))&0xFF)-(int)((pred>>(8*c))&0xFF);
                if(d[c])any=1; if(d[c]<-128||d[c]>127)ok=0; }
            if(!any||!ok)continue;
            uint32_t k=(uint32_t)(d[0]&0xFF)|((uint32_t)(d[1]&0xFF)<<8)|
                       ((uint32_t)(d[2]&0xFF)<<16)|((uint32_t)(d[3]&0xFF)<<24);
            int s=(int)((uint32_t)((k^(k>>18))*0x9E3779B1u)>>shift);
            while(used[s]&&keys[s]!=k) s=(s+1)&(cap-1);
            if(!used[s]){ used[s]=1; keys[s]=k; nd++;
                if(nd>cap*3/4){ overflow=1; break; } }
            cnt[s]++;
        }
        if(!overflow){
            typedef struct{uint32_t k;int cnt;} DE;
            DE *de=malloc(sizeof(DE)*(nd?nd:1)); int j=0;
            for(int i=0;i<cap;i++) if(used[i]){ de[j].k=keys[i]; de[j].cnt=cnt[i]; j++; }
            int cmp_de(const void*A,const void*B){ return ((const DE*)B)->cnt-((const DE*)A)->cnt; }
            qsort(de,nd,sizeof(DE),cmp_de);
            ndelta=nd<63?nd:63;
            for(int k2=0;k2<ndelta;k2++) memcpy(deltas[k2],&de[k2].k,4);
            free(de);
        }
        free(keys);free(cnt);free(used);
    }
    /* LZ hash chains over idx triples */
    int32_t *lzhead=NULL,*lzprev=NULL;
    if(use_lz){
        lzhead=malloc(sizeof(int32_t)*65536);
        for(int k=0;k<65536;k++)lzhead[k]=-1;
        lzprev=malloc(sizeof(int32_t)*n);
    }
    #define F2_LZ_HASH(p) ((int)((((uint32_t)idx[p]*2654435761u)^((uint32_t)idx[p+1]*40503u)^((uint32_t)idx[p+2]*65599u))>>16)&65535)
    F2Buf b={0}; int *res_cnt=calloc((size_t)F2_NCTX*256,4);
    int mtf[64]; int mtf_n=0; for(int k=0;k<64;k++)mtf[k]=-1;
    int prevtok=3; /* prevclass init */
    size_t i=0;
    while(i<n){
        int x=(int)(i%w), y=(int)(i/w);
        int a=x?idx[i-1]:(y?idx[i-w]:0);
        int bb=y?idx[i-w]:a;
        int c=(x&&y)?idx[i-w-1]:bb;
        int d=(y&&x+1<w)?idx[i-w+1]:bb;
        int ww=x>1?idx[i-2]:a;
        int nn=y>1?idx[i-2*w]:bb;
        int eq6=((a==bb)?1:0)|((a==c)?2:0)|((a==d)?4:0)|((a==ww)?8:0)|((bb==c)?16:0)|((bb==nn)?32:0);
        int eq3=((a==bb)?1:0)|((a==c)?2:0)|((bb==c)?4:0);
        uint32_t leftpx=x?px[i-1]:(y?px[i-w]:0);
        int aclass=((leftpx>>24)==0)?0:(((leftpx>>24)==255)?2:1);
        int ctx=f2_ctx_of(var,eq6,aclass,prevtok,x,y,a,bb,c,d,ww,nn,idx,i,w);
        /* run / vm lengths */
        size_t run=0,vm=0;
        if(runthr<(1<<30)){
            if(x&&px[i]==px[i-1]){ run=1; while(i+run<n&&run<65535&&px[i+run]==px[i])run++; }
            if(y){ while(i+vm<n&&vm<65535&&px[i+vm]==px[i+vm-w])vm++; }
        }
        /* LZ match */
        int lzlen=0,lzdist=0;
        if(use_lz&&i+3<n){
            int hh=F2_LZ_HASH(i);
            int32_t cand=lzhead[hh]; int steps=0;
            while(cand>=0&&steps<32){
                size_t dist=i-(size_t)cand;
                if(dist>(size_t)1<<20)break;
                if(px[cand]==px[i]&&px[cand+1]==px[i+1]&&px[cand+2]==px[i+2]){
                    size_t maxl=n-i; if(maxl>4096)maxl=4096;
                    size_t L=3; while(L<maxl&&px[cand+L]==px[i+L])L++;
                    if((int)L>lzlen){lzlen=(int)L;lzdist=(int)dist; if(L>=256)break;}
                }
                cand=lzprev[cand]; steps++;
            }
        }
        int tok=-1; size_t adv=1;
        if(use_lz&&lzlen>=8&&(size_t)lzlen>run&&(size_t)lzlen>vm){
            tok=11; adv=lzlen;
            f2_sym(&b,11,ctx,res_cnt);
            f2_hyb(&b,lzlen-1,F2_CTX_LEN+2*8+eq3,res_cnt);
            int dy=lzdist/w, dx=lzdist%w;
            if(dx>w/2){dx-=w;dy+=1;}
            f2_hyb(&b,dy,F2_CTX_LZ+eq3,res_cnt);
            f2_hyb(&b,zz_enc(dx),F2_CTX_LZ+8+eq3,res_cnt);
        } else if(run>=(size_t)runthr&&run>=vm){
            tok=8; adv=run;
            f2_sym(&b,8,ctx,res_cnt);
            f2_hyb(&b,(int)run-1,F2_CTX_LEN+0*8+eq3,res_cnt);
        } else if(vm>=(size_t)runthr){
            tok=9; adv=vm;
            f2_sym(&b,9,ctx,res_cnt);
            f2_hyb(&b,(int)vm-1,F2_CTX_LEN+1*8+eq3,res_cnt);
        } else {
            /* neighbor copy by exact pixel */
            int candpos[6];
            candpos[0]=x?(int)i-1:(y?(int)i-w:-1);
            candpos[1]=y?(int)i-w:candpos[0];
            candpos[2]=(x&&y)?(int)i-w-1:candpos[1];
            candpos[3]=(y&&x+1<w)?(int)i-w+1:candpos[1];
            candpos[4]=x>1?(int)i-2:candpos[0];
            candpos[5]=y>1?(int)i-2*w:candpos[1];
            int hit=-1;
            for(int k=0;k<6;k++)
                if(candpos[k]>=0&&px[candpos[k]]==px[i]){hit=k;break;}
            if(hit>=0){ tok=hit; f2_sym(&b,hit,ctx,res_cnt); }
            else {
                int rank=-1;
                if(use_mtf&&idx[i]!=0xFFFF)
                    for(int k=0;k<mtf_n&&k<mtf_max;k++) if(mtf[k]==idx[i]){rank=k;break;}
                int didx=-1;
                if(use_delta&&!dp_delta&&ndelta&&(!delta_lit_only||idx[i]==0xFFFF)){
                    int dd[4],ok=1;
                    for(int ch=0;ch<4;ch++){ dd[ch]=(int)((px[i]>>(8*ch))&0xFF)-(int)((leftpx>>(8*ch))&0xFF);
                        if(dd[ch]<-128||dd[ch]>127)ok=0; }
                    if(ok) for(int k=0;k<ndelta;k++){
                        if(deltas[k][0]==dd[0]&&deltas[k][1]==dd[1]&&deltas[k][2]==dd[2]&&deltas[k][3]==dd[3]){didx=k;break;}
                    }
                }
                if(rank>=0){
                    tok=10; f2_sym(&b,10,ctx,res_cnt);
                    f2_sym(&b,rank,F2_CTX_MTF+eq3,res_cnt);
                } else if(didx>=0){
                    tok=12; f2_sym(&b,12,ctx,res_cnt);
                    f2_sym(&b,didx,F2_CTX_DELTA+eq3,res_cnt);
                } else if(idx[i]!=0xFFFF){
                    tok=6; f2_sym(&b,6,ctx,res_cnt);
                    int ep=var==86?(a==0xFFFF?0:a):var==87?((a==0xFFFF?0:a)+(bb==0xFFFF?0:bb)-(c==0xFFFF?0:c)):med(a==0xFFFF?0:a,bb==0xFFFF?0:bb,c==0xFFFF?0:c);
                    int ictx=F2_CTX_IDXRES+((var==54||var==55||var==62||var==63)?eq6*3+aclass:eq6);
                    if(ictx>=F2_CTX_LIT)ictx=F2_CTX_IDXRES+eq6;
                    f2_hyb(&b,zz_enc((int)idx[i]-ep),ictx,res_cnt);
                } else {
                    tok=7; f2_sym(&b,7,ctx,res_cnt);
                    uint32_t pa=x?px[i-1]:(y?px[i-w]:0);
                    uint32_t pb=y?px[i-w]:pa;
                    uint32_t pc=(x&&y)?px[i-w-1]:pb;
                    for(int ch=0;ch<4;ch++){
                        int va=(pa>>(8*ch))&0xFF, vb=(pb>>(8*ch))&0xFF, vc=(pc>>(8*ch))&0xFF;
                        int v=(px[i]>>(8*ch))&0xFF;
                        f2_hyb(&b,zz_enc(v-med(va,vb,vc)),F2_CTX_LIT+ch*8+eq3,res_cnt);
                    }
                }
            }
        }
        /* MTF update once per token, with first pixel's idx if in palette */
        if(idx[i]!=0xFFFF){
            int v=idx[i],pos=-1;
            for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
            if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
            for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
            mtf[0]=v;
        }
        prevtok=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:(tok==10||tok==11)?2:3;
        if(use_lz){
            for(size_t k=i;k<i+adv&&k+2<n;k++){
                int h2=F2_LZ_HASH(k); lzprev[k]=lzhead[h2]; lzhead[h2]=(int32_t)k;
            }
        }
        i+=adv;
    }
    free(lzhead); free(lzprev);
    /* cache stream: var,np,palette[,ndelta,deltas] */
    size_t cslen=1+2+(size_t)np*4+1+(size_t)ndelta*4;
    uint8_t *cs=malloc(cslen); size_t op=0;
    cs[op++]=(uint8_t)var; cs[op++]=np&0xFF; cs[op++]=(np>>8)&0xFF;
    if(var==30||var==66||var==100||var==107||var==108){ /* planar delta palette */
        for(int ch=0;ch<4;ch++){ int prev=0;
            for(int k=0;k<np;k++){ int v=(pal[k].col>>(8*ch))&0xFF;
                cs[op++]=(uint8_t)(v-prev); prev=v; } }
    } else for(int k=0;k<np;k++){ memcpy(cs+op,&pal[k].col,4); op+=4; }
    cs[op++]=(uint8_t)ndelta;
    for(int k=0;k<ndelta;k++){ memcpy(cs+op,deltas[k],4); op+=4; }
    { size_t zcap=ZSTD_compressBound(cslen); uint8_t *zb=malloc(zcap+5);
      size_t zl=ZSTD_compress(zb+5,zcap,cs+1,cslen-1,19);
      if(!ZSTD_isError(zl)&&zl+5<cslen){
          zb[0]=cs[0]|128; uint32_t ol=(uint32_t)(cslen-1);
          memcpy(zb+1,&ol,4); free(cs); cs=zb; cslen=zl+5;
      } else free(zb); }
    int alpha=b.maxsym+1; if(alpha<16)alpha=16; if(alpha>256)alpha=256;
    /* res_cnt is NCTX*256; ans_build expects NCTX*alpha_res packed:
       repack when alpha<256 */
    int *rc=res_cnt;
    if(alpha<256){
        rc=calloc((size_t)F2_NCTX*alpha,4);
        for(int c2=0;c2<F2_NCTX;c2++)
            memcpy(rc+(size_t)c2*alpha,res_cnt+(size_t)c2*256,sizeof(int)*alpha);
    }
    g_palette=1;
    static const int Ks_big[]={8,16};
    static const int Ks_all[]={4,8,16,32};
    const int *Ks=n>8000000?Ks_big:Ks_all;
    int nk=n>8000000?2:4;
    if(getenv("HP_FLAT2_K")){ static int one[1]; one[0]=atoi(getenv("HP_FLAT2_K")); Ks=one; nk=1; }
    uint8_t *best=NULL; size_t best_len=0;
    AnsCosts greedy_ac; memset(&greedy_ac,0,sizeof(greedy_ac));
    int have_gac=0;
    for(int k=0;k<nk;k++){
        size_t len; AnsCosts ac_tmp; memset(&ac_tmp,0,sizeof(ac_tmp));
        uint8_t *p=ans_build_c(b.s,b.n,rc,F2_NCTX,alpha,
                               NULL,0,b.e,b.ne,cs,cslen,Ks[k],&len,
                               dp?&ac_tmp:NULL);
        if(!best||len<best_len){ free(best); best=p; best_len=len;
            f2dp_free_ac(&greedy_ac); greedy_ac=ac_tmp; have_gac=dp;
        } else { free(p); f2dp_free_ac(&ac_tmp); }
    }
    if(!g_flat2_gate_len||best_len<g_flat2_gate_len)
        g_flat2_gate_len=best_len;
    if(dp&&var_in>=121){ free(best); best=NULL; best_len=(size_t)-1; }
    if(dp){
        const char *cseq=getenv("HP_FLATDP_COSTSEQ");
        if(!cseq||!cseq[0])cseq=(g_lm&&var_in>=121&&g_tier==0)?"010101":
                                g_tier==0?"0101":g_tier==1?"01":"0";
        int iter=hp_env_int("HP_FLATDP_ITER",(int)strlen(cseq));
        if(iter<1)iter=1; if(iter>8)iter=8;
        int cmode_fix=hp_env_int("HP_FLATDP_COST",-1);
        double t_dp0=now_s();
        double M=hp_env_int("HP_FLATDP_M",16);
        int use_run=hp_env_int("HP_FLATDP_RUN",1);
        int use_lit=hp_env_int("HP_FLATDP_LIT",1);
        /* lm vars: decoder MTF is per-pixel (hdr22), so MTF can be
           offered alongside LZ/VM; prep rank is per-pixel exact */
        int mtf_offer=(dp_vm||dp_lz)&&var_in<121?0:
                      hp_env_int("HP_FLATDP_MTF",64);
        F2DP *pre=f2dp_prep(px,idx,w,h,var,use_delta,ndelta,deltas,
                             dp_vm,dp_lz);
        double t_prep=now_s();
        int cmode0=cmode_fix>=0?cmode_fix:cseq[0]-'0';
        float *cost=f2dp_costs(res_cnt,have_gac?&greedy_ac:NULL,cmode0,M);
        double greedy_est=0;
        for(size_t q=0;q<b.n;q++)
            greedy_est+=cost[(size_t)b.s[q].ctx*256+b.s[q].sym];
        for(size_t q=0;q<b.ne;q++)greedy_est+=b.e[q].nbits;
        uint64_t prev_hash=0;
        for(int it=0;it<iter;it++){
            int cmode=cmode_fix>=0?cmode_fix
                      :cseq[it%(int)strlen(cseq)]-'0';
            double t_it0=now_s();
            F2Buf db={0}; int *drc=calloc((size_t)F2_NCTX*256,4);
            double est=0; long tc[13];
            uint64_t hh=f2dp_run(pre,cost,px,idx,w,h,var,mtf_offer,
                                 use_run,dp_vm,dp_lz,use_lit,
                                 &db,drc,&est,tc);
            int dalpha=db.maxsym+1;
            if(dalpha<16)dalpha=16; if(dalpha>256)dalpha=256;
            int *drcp=drc;
            if(dalpha<256){
                drcp=calloc((size_t)F2_NCTX*dalpha,4);
                for(int c2=0;c2<F2_NCTX;c2++)
                    memcpy(drcp+(size_t)c2*dalpha,drc+(size_t)c2*256,
                           sizeof(int)*dalpha);
            }
            double t_run=now_s();
            uint8_t *dbest=NULL; size_t dbest_len=0;
            AnsCosts dac; memset(&dac,0,sizeof(dac)); int have_dac=0;
            static const int Ks_mid_big[]={32,64};
            static const int Ks_mid_small[]={8,16};
            static const int Ks_fin_big[]={16,32,64};
            const int *dKs=Ks; int dnk=nk;
            if(!getenv("HP_FLAT2_K")){
                if(it+1<iter){ dKs=n>=500000?Ks_mid_big:Ks_mid_small; dnk=2; }
                else if(n>=500000&&n<=8000000){ dKs=Ks_fin_big; dnk=3; }
            }
            for(int k=0;k<dnk;k++){
                size_t len; AnsCosts ac_tmp; memset(&ac_tmp,0,sizeof(ac_tmp));
                uint8_t *p=ans_build_c(db.s,db.n,drcp,F2_NCTX,dalpha,
                                       NULL,0,db.e,db.ne,cs,cslen,dKs[k],
                                       &len,dp?&ac_tmp:NULL);
                if(!dbest||len<dbest_len){ free(dbest); dbest=p;
                    dbest_len=len; f2dp_free_ac(&dac); dac=ac_tmp;
                    have_dac=1;
                } else { free(p); f2dp_free_ac(&ac_tmp); }
            }
            fprintf(stderr," flatdp var%d base%d iter%d cost%d M%.0f "
                    "estB=%.0f greedyEstB=%.0f blob=%zu greedy=%zu "
                    "tok neigh%ld mtf%ld ires%ld lit%ld run%ld vm%ld "
                    "lz%ld delta%ld\n",
                    var_in,var,it,cmode,M,est/8,greedy_est/8,dbest_len,
                    best_len,tc[0]+tc[1]+tc[2]+tc[3]+tc[4]+tc[5],tc[10],
                    tc[6],tc[7],tc[8],tc[9],tc[11],tc[12]);
            if(dbest&&dbest_len<best_len){ free(best); best=dbest;
                best_len=dbest_len; } else free(dbest);
            free(db.s); free(db.e); if(drcp!=drc)free(drcp);
            if(hh==prev_hash){ f2dp_free_ac(&dac); free(drc); break; }
            prev_hash=hh;
            if(getenv("HP_FLATDP_TIME"))
                fprintf(stderr," flatdp-time var%d iter%d prep=%.2f "
                        "run=%.2f ans=%.2f\n",var_in,it,t_prep-t_dp0,
                        t_run-t_it0,now_s()-t_run);
            if(it+1<iter){ free(cost);
                int cmode_next=cmode_fix>=0?cmode_fix
                    :cseq[(it+1)%(int)strlen(cseq)]-'0';
                cost=f2dp_costs(drc,have_dac?&dac:NULL,cmode_next,M); }
            f2dp_free_ac(&dac); free(drc);
        }
        free(cost);
        if(var_in==125&&g_lm_npatches>0&&best){
            int exact=hp_env_int("HP_HOLES_EXACT",0);
            size_t mask_bytes=0;
            if(!exact) for(int k=0;k<g_lm_npatches;k++)
                mask_bytes+=(size_t)(g_lm_patches[k].rw*
                    g_lm_patches[k].hh+7)/8;
            size_t bl=3+(size_t)g_lm_npatches*20+mask_bytes;
            uint8_t *blob=malloc(bl);
            blob[0]=g_lm_npatches&0xFF; blob[1]=(g_lm_npatches>>8)&0xFF;
            blob[2]=exact?3:2;
            for(int k=0;k<g_lm_npatches;k++){
                LmPatch *P=&g_lm_patches[k];
                int x=P->i%w, y=P->i/w;
                int dy=P->dist/w, dx=P->dist%w;
                if(dx>w/2){dx-=w;dy++;}
                uint16_t v[6]={(uint16_t)x,(uint16_t)y,(uint16_t)P->rw,
                    (uint16_t)P->hh,(uint16_t)(int16_t)dx,(uint16_t)dy};
                uint8_t *rec=blob+3+(size_t)k*20;
                memcpy(rec,v,12);
                memcpy(rec+12,P->delta,4);
                rec[16]=(uint8_t)P->shear; rec[17]=P->mirror;
                rec[18]=0; rec[19]=0;
            }
            if(!exact){
                uint8_t *mb=blob+3+(size_t)g_lm_npatches*20;
                memset(mb,0,mask_bytes);
                size_t bitpos=0;
                for(int k=0;k<g_lm_npatches;k++){
                    LmPatch *P=&g_lm_patches[k];
                    for(int r=0;r<P->hh;r++)
                        for(int q=0;q<P->rw;q++){
                            if(pre->mask&&pre->mask[P->i+(size_t)r*w+q])
                                mb[bitpos>>3]|=1<<(bitpos&7);
                            bitpos++;
                        }
                    bitpos=(bitpos+7)&~(size_t)7;
                }
            }
            free(g_lm_patch_blob);
            g_lm_patch_blob=blob; g_lm_patch_blob_len=bl;
        }
        if(var_in==124&&g_lm_npatches>0&&best){
            size_t bl=2+(size_t)g_lm_npatches*12;
            uint8_t *blob=malloc(bl);
            blob[0]=g_lm_npatches&0xFF; blob[1]=(g_lm_npatches>>8)&0xFF;
            for(int k=0;k<g_lm_npatches;k++){
                LmPatch *P=&g_lm_patches[k];
                int x=P->i%w, y=P->i/w;
                int dy=P->dist/w, dx=P->dist%w;
                if(dx>w/2){dx-=w;dy++;}
                uint16_t v[6]={(uint16_t)x,(uint16_t)y,(uint16_t)P->rw,
                    (uint16_t)P->hh,(uint16_t)(int16_t)dx,(uint16_t)dy};
                memcpy(blob+2+k*12,v,12);
            }
            free(g_lm_patch_blob);
            g_lm_patch_blob=blob; g_lm_patch_blob_len=bl;
        }
        f2dp_free(pre);
    }
    f2dp_free_ac(&greedy_ac);
    g_palette=0;
    if(getenv("HP_DEBUG")) fprintf(stderr,"  flat2 var%d np=%d ndelta=%d nsym=%zu alpha=%d len=%zu\n",
                                   var,np,ndelta,b.n,alpha,best_len);
    free(cs); free(b.s); free(b.e); free(res_cnt); if(rc!=res_cnt)free(rc);
    free(pal); free(idx);
    *out_len=best_len; g_hyb_split=saved_split; return best;
    #undef F2_LZ_HASH
}
static int g_flat2_uniq_hint=-1; /* >0: exact uniq<=16384 from probe */
static int flat2_scout(uint32_t*px,int w,int h,double*hit_out){
    /* sampled neighbor-hit rate: trial flat2 when flat structure present */
    int rstep=h>256?h/256:1;
    long hit=0,tot=0;
    for(int y=0;y<h;y+=rstep) for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x; tot++;
        if((x&&px[i]==px[i-1])||(y&&px[i]==px[i-w]))hit++;
    }
    double rate=tot?(double)hit/tot:0;
    if(hit_out)*hit_out=rate;
    return rate>=(g_tier==0?0.70:0.85);
}
static uint8_t *flat2_encode(uint32_t*px,int w,int h,size_t*out_len,int*var_out){
    size_t n=(size_t)w*h;
    g_flat2_gate_len=0;
    int only=getenv("HP_FLAT2_ONLY")?atoi(getenv("HP_FLAT2_ONLY")):-1;
    static const int defvars[]={20,43,44,111,112,113,114};
    static const int fastvars[]={20,43,111,112,114};
    /* scout2: var43 never wins fast (greedy gate_len from var20,
       permissive-only downstream); archive drop 43/44/111 (113=100+DP
       covers 111=74+DP on corpus; gate_len from var20) */
    static const int scoutfastvars[]={20,111,112,114};
    static const int scoutdefvars[]={20,112,113,114};
    static const int lmdefvars[]={20,112,113,114,121,124};
    static const int lmfastvars[]={20,111,112,114,121};
    static const int editvars[]={43,111,114};
    static const int olddef[]={20,43,44,74,100,101,103};
    static const int oldfast[]={20,43,74,101,103};
    static const int oldedit[]={43,74,103};
    static const int bigvars[]={20,43};
    static const int allvars[]={20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75,76,83,84,86,87,88,90,91,93,94,95,96,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,116,117,118,119,120};
    int dp_off=(getenv("HP_FLATDP_OFF")&&atoi(getenv("HP_FLATDP_OFF")))||
        !((getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))||
          (getenv("HP_FLATDP")&&atoi(getenv("HP_FLATDP"))));
    const int *vars=dp_off?olddef:defvars; int nv=7;
    if(getenv("HP_FLAT2_ALL")){ vars=allvars; nv=91; }
    else if(n>8000000){ vars=bigvars; nv=2; }
    else if(g_tier==1){ vars=dp_off?oldfast:
        (hp_scout_gate("FLAT2VARS",1)?scoutfastvars:fastvars);
        nv=dp_off?5:(hp_scout_gate("FLAT2VARS",1)?4:5);
        if(lm_enabled()&&!dp_off){ vars=lmfastvars; nv=5; } }
    else if(g_tier==0&&!dp_off&&hp_scout_gate("FLAT2VARS",2)){
        vars=scoutdefvars; nv=4;
        if(lm_enabled()&&n<=3000000){ vars=lmdefvars; nv=6; } }
    else if(g_tier==0&&!dp_off&&lm_enabled()&&n<=3000000){
        vars=lmdefvars; nv=6; }
    else if(g_tier==2){ vars=dp_off?oldedit:editvars; nv=3; }
    static const int holesvars[]={125};
    if(only==125){ vars=holesvars; nv=1; }
    else if(only>=121){ vars=lmdefvars; nv=6; }
    else if(only>=0){ vars=allvars; nv=91; }
    uint8_t *best=NULL; size_t best_len=0; int best_var=-1;
    uint8_t *best_blob=NULL; size_t best_blob_len=0;
    size_t best_eff=(size_t)-1;
    int dp_pick=-1;
    if(only<0&&getenv("HP_FLAT2DPSAMPLE")){ /* dormant: measured bad, RESULTS */
        int ndp=0; for(int vi=0;vi<nv;vi++) if(vars[vi]>=111) ndp++;
        int sh=0; uint32_t *samp=ndp>1?hp_sample_bands(px,w,h,&sh):NULL;
        if(samp){
            size_t saved_gate=g_flat2_gate_len;
            size_t bl=0;
            for(int vi=0;vi<nv;vi++) if(vars[vi]>=111){
                size_t len=0;
                uint8_t *p=flat2_encode_var(samp,w,sh,vars[vi],&len);
                fprintf(stderr,"scout2 flat2 DP sample var%d=%zu\n",
                        vars[vi],p?len:0);
                { char lb[40]; snprintf(lb,sizeof(lb),"flat2-dpsample-var%d",vars[vi]); hp_prof(lb); }
                if(p&&(!bl||len<bl)){ bl=len; dp_pick=vars[vi]; }
                free(p);
            }
            g_flat2_gate_len=saved_gate;
            free(samp);
            fprintf(stderr,"scout2 flat2 DP pick var%d\n",dp_pick);
        }
    }
    for(int vi=0;vi<nv;vi++){
        int var=vars[vi];
        if(var>=111&&dp_pick>=0&&var!=dp_pick) continue;
        if(var>=111&&only<0&&hp_scout_gate("FLAT2DP",1)&&
           g_flat2_cur_hint&&g_flat2_gate_len&&
           g_flat2_gate_len>g_flat2_cur_hint*108/100){
            fprintf(stderr,"scout2 flat2 DP skip var%d greedy=%zu cur=%zu\n",
                    var,g_flat2_gate_len,g_flat2_cur_hint);
            continue; }
        if(only>=0&&var!=only)continue;
        if(only<0&&(var==44||var==117)&&g_flat2_uniq_hint>0&&g_flat2_uniq_hint<=4096
           &&!getenv("HP_FLAT2_ALL")){
            fprintf(stderr," flat2 skip var44 uniq=%d\n",g_flat2_uniq_hint);
            continue; }
        size_t len; int sv_lm=g_lm; if(var>=121)g_lm=1;
        free(g_lm_patch_blob); g_lm_patch_blob=NULL;
        g_lm_patch_blob_len=0;
        uint8_t *p=flat2_encode_var(px,w,h,var,&len); g_lm=sv_lm;
        uint8_t *blob=g_lm_patch_blob; size_t blob_len=g_lm_patch_blob_len;
        g_lm_patch_blob=NULL; g_lm_patch_blob_len=0;
        { char lb[32]; snprintf(lb,sizeof(lb),"flat2-var%d",var); hp_prof(lb); }
        if(!p)continue;
        fprintf(stderr," flat2 cand var%d %zu\n",var,len+9);
        size_t eff=len;
        if(var>=121){
            eff=len+2;
            if(blob&&blob_len){
                size_t zcap=ZSTD_compressBound(blob_len);
                uint8_t *zb=malloc(zcap);
                size_t zl=ZSTD_compress(zb,zcap,blob,blob_len,19);
                free(zb);
                eff=len+6+((!ZSTD_isError(zl)&&zl<blob_len)?zl:blob_len);
            }
        }
        if(!best||eff<best_eff){ free(best); best=p; best_len=len;
            best_eff=eff; best_var=var;
            free(best_blob); best_blob=blob; best_blob_len=blob_len; }
        else { free(p); free(blob); }
    }
    free(g_lm_patch_blob);
    g_lm_patch_blob=best_blob; g_lm_patch_blob_len=best_blob_len;
    *out_len=best_len; if(var_out)*var_out=best_var; return best;
}
static int flat2_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    size_t n=(size_t)w*h;
    AnsPayload ap; if(!ans_parse(data,len,&ap)) return 1;
    const uint8_t *cs=ap.cache;
    if(ap.cache_len<4) return 1;
    int var=cs[0]; static uint8_t *csbuf=NULL;
    if(var&128){ uint32_t ol; memcpy(&ol,cs+1,4);
        if(ol>64u*1024*1024||ap.cache_len<5) return 1;
        csbuf=realloc(csbuf,ol+1); csbuf[0]=var&127;
        if(ZSTD_isError(ZSTD_decompress(csbuf+1,ol,cs+5,ap.cache_len-5))) return 1;
        cs=csbuf; var&=127; }
    int np=cs[1]|(cs[2]<<8);
    if(np>16384) return 1;
    uint32_t *pal=malloc(sizeof(uint32_t)*(np?np:1));
    if(var==30||var==66||var==100||var==107||var==108){
        for(int k=0;k<np;k++)pal[k]=0;
        size_t op=3;
        for(int ch=0;ch<4;ch++){ int prev=0;
            for(int k=0;k<np;k++){ prev=(prev+cs[op++])&0xFF;
                pal[k]|=(uint32_t)prev<<(8*ch); } }
    } else memcpy(pal,cs+3,(size_t)np*4);
    int ndelta=cs[3+(size_t)np*4];
    const int8_t *deltas=(const int8_t*)(cs+3+(size_t)np*4+1);
    if(ndelta>63) return 1;
    /* color -> idx hash for MTF sync after delta/literal */
    int pcap=1024; while(pcap<np*4)pcap*=2;
    int pshift=32-__builtin_ctz((unsigned)pcap);
    uint32_t *pkeys=malloc(pcap*4); int *ppos=malloc(pcap*4);
    uint8_t *pused=calloc(pcap,1);
    for(int k=0;k<np;k++){ int s=(int)((uint32_t)((pal[k]^(pal[k]>>18))*0x9E3779B1u)>>pshift);
        while(pused[s])s=(s+1)&(pcap-1);
        pused[s]=1; pkeys[s]=pal[k]; ppos[s]=k; }
    uint16_t *idx=malloc(n*2);
    uint8_t *covered=NULL; int32_t *patch_start=NULL;
    int32_t *patch_of=NULL;
    if(g_lm_npatches>0){
        covered=calloc(n,1);
        if(g_patch_covered) memcpy(covered,g_patch_covered,n);
        patch_start=malloc(sizeof(int32_t)*n);
        patch_of=malloc(sizeof(int32_t)*n);
        for(size_t q=0;q<n;q++){ patch_start[q]=-1; patch_of[q]=-1; }
        for(int k=0;k<g_lm_npatches;k++){
            LmPatch *P=&g_lm_patches[k];
            if(P->i<0||(size_t)P->i>=n||P->rw<1||P->hh<1||
               P->dist<1||P->dist>P->i){ free(covered);free(patch_start);
                                         return 1; }
            patch_start[P->i]=k;
            for(int r=0;r<P->hh;r++){
                size_t base=(size_t)P->i+(size_t)r*w;
                if(base+P->rw>n){ free(covered);free(patch_start);
                                  return 1; }
                if(!g_patch_covered) memset(covered+base,1,P->rw);
                for(int q=0;q<P->rw;q++) patch_of[base+q]=k;
            }
        }
    }
    RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;
    BitRd br={ap.extra,0,ap.extra_len};
    #define F2_DEC(ctx) (g_esc_ctx=(ctx),g_esc_hyb=0,rans_dec_sym(&rd,&ap.hists[ap.assign[ctx]]))
    #define F2_HYB(ctx) (g_esc_ctx=(ctx),g_esc_hyb=1,hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.assign[ctx]]),&br))
    int mtf[64]; int mtf_n=0; for(int k=0;k<64;k++)mtf[k]=-1;
    int prevtok=3;
    size_t i=0; int x=0, y=0;
    while(i<n){
        if(covered&&covered[i]){
            int pk=patch_of?patch_of[i]:-1;
            if(pk>=0){
                LmPatch *P=&g_lm_patches[pk];
                int r=y-P->i/w, q=x-P->i%w;
                long src=(long)P->i-P->dist+(long)r*w+
                         (long)P->shear*r+(P->mirror?P->rw-1-q:q);
                if(src<0||src>=(long)i){
                    free(pal);free(idx); return 1; }
                uint32_t v=px[src];
                if(P->delta[0]|P->delta[1]|P->delta[2]|P->delta[3]){
                    uint32_t nv=0;
                    for(int ch=0;ch<4;ch++)
                        nv|=(uint32_t)((((v>>(8*ch))&0xFF)+
                             P->delta[ch])&0xFF)<<(8*ch);
                    v=nv;
                }
                px[i]=v;
                int s=(int)((uint32_t)((v^(v>>18))*0x9E3779B1u)>>pshift);
                while(pused[s]&&pkeys[s]!=v)s=(s+1)&(pcap-1);
                idx[i]=pused[s]?(uint16_t)ppos[s]:0xFFFF;
            }
            if(idx[i]!=0xFFFF){
                int v=idx[i],pos=-1;
                for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
                if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
                for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
                mtf[0]=v;
            }
            i++; x++; if(x>=w){x-=w;y++;}
            continue;
        }
        int a=x?idx[i-1]:(y?idx[i-w]:0);
        int bb=y?idx[i-w]:a;
        int c=(x&&y)?idx[i-w-1]:bb;
        int d=(y&&x+1<w)?idx[i-w+1]:bb;
        int ww=x>1?idx[i-2]:a;
        int nn=y>1?idx[i-2*w]:bb;
        int eq6=((a==bb)?1:0)|((a==c)?2:0)|((a==d)?4:0)|((a==ww)?8:0)|((bb==c)?16:0)|((bb==nn)?32:0);
        int eq3=((a==bb)?1:0)|((a==c)?2:0)|((bb==c)?4:0);
        uint32_t leftpx=x?px[i-1]:(y?px[i-w]:0);
        int aclass=((leftpx>>24)==0)?0:(((leftpx>>24)==255)?2:1);
        int ctx=f2_ctx_of(var,eq6,aclass,prevtok,x,y,a,bb,c,d,ww,nn,idx,i,w);
        int tok=F2_DEC(ctx);
        size_t adv=1;
        if(tok>=0&&tok<=5){
            int candpos[6];
            candpos[0]=x?(int)i-1:(y?(int)i-w:-1);
            candpos[1]=y?(int)i-w:candpos[0];
            candpos[2]=(x&&y)?(int)i-w-1:candpos[1];
            candpos[3]=(y&&x+1<w)?(int)i-w+1:candpos[1];
            candpos[4]=x>1?(int)i-2:candpos[0];
            candpos[5]=y>1?(int)i-2*w:candpos[1];
            if(candpos[tok]<0){ free(pal);free(idx); return 1; }
            px[i]=px[candpos[tok]]; idx[i]=idx[candpos[tok]];
        } else if(tok==6){
            int ep=var==86?(a==0xFFFF?0:a):var==87?((a==0xFFFF?0:a)+(bb==0xFFFF?0:bb)-(c==0xFFFF?0:c)):med(a==0xFFFF?0:a,bb==0xFFFF?0:bb,c==0xFFFF?0:c);
            int ictx=F2_CTX_IDXRES+((var==54||var==55||var==62||var==63)?eq6*3+aclass:eq6);
            if(ictx>=F2_CTX_LIT)ictx=F2_CTX_IDXRES+eq6;
            int v=ep+zz_dec(F2_HYB(ictx));
            if(v<0||v>=np){ free(pal);free(idx); return 1; }
            idx[i]=(uint16_t)v; px[i]=pal[v];
        } else if(tok==7){
            uint32_t pa=x?px[i-1]:(y?px[i-w]:0);
            uint32_t pb=y?px[i-w]:pa;
            uint32_t pc=(x&&y)?px[i-w-1]:pb;
            uint32_t v=0;
            for(int ch=0;ch<4;ch++){
                int va=(pa>>(8*ch))&0xFF, vb=(pb>>(8*ch))&0xFF, vc=(pc>>(8*ch))&0xFF;
                int nv=med(va,vb,vc)+zz_dec(F2_HYB(F2_CTX_LIT+ch*8+eq3));
                v|=(uint32_t)(nv&0xFF)<<(8*ch);
            }
            px[i]=v; idx[i]=0xFFFF;
            int s=(int)((uint32_t)((v^(v>>18))*0x9E3779B1u)>>pshift);
            while(pused[s]&&pkeys[s]!=v)s=(s+1)&(pcap-1);
            if(pused[s])idx[i]=(uint16_t)ppos[s];
        } else if(tok==8||tok==9){
            int L=1+F2_HYB(F2_CTX_LEN+(tok==8?0:8)+eq3);
            if(L<1||i+L>n){ free(pal);free(idx); return 1; }
            if(tok==8){ if(!x){ free(pal);free(idx); return 1; }
                for(int k=0;k<L;k++){ idx[i+k]=idx[i-1]; px[i+k]=px[i-1]; } }
            else { if(!y){ free(pal);free(idx); return 1; }
                for(int k=0;k<L;k++){ idx[i+k]=idx[i+k-w]; px[i+k]=px[i+k-w]; } }
            adv=L;
        } else if(tok==10){
            int rank=F2_DEC(F2_CTX_MTF+eq3);
            if(rank<0||rank>=mtf_n){ free(pal);free(idx); return 1; }
            idx[i]=(uint16_t)mtf[rank]; px[i]=pal[mtf[rank]];
        } else if(tok==11){
            int L=1+F2_HYB(F2_CTX_LEN+16+eq3);
            int dy=F2_HYB(F2_CTX_LZ+eq3);
            int dx=zz_dec(F2_HYB(F2_CTX_LZ+8+eq3));
            long dist=(long)dy*w+dx;
            if(L<1||dist<1||(size_t)dist>i||i+L>n){ free(pal);free(idx); return 1; }
            for(int k=0;k<L;k++){ idx[i+k]=idx[i+k-dist]; px[i+k]=px[i+k-dist]; }
            adv=L;
        } else if(tok==12){
            int didx=F2_DEC(F2_CTX_DELTA+eq3);
            if(didx<0||didx>=ndelta){ free(pal);free(idx); return 1; }
            uint32_t v=0;
            for(int ch=0;ch<4;ch++){
                int nv=((leftpx>>(8*ch))&0xFF)+deltas[didx*4+ch];
                v|=(uint32_t)(nv&0xFF)<<(8*ch);
            }
            px[i]=v; idx[i]=0xFFFF;
            int s=(int)((uint32_t)((v^(v>>18))*0x9E3779B1u)>>pshift);
            while(pused[s]&&pkeys[s]!=v)s=(s+1)&(pcap-1);
            if(pused[s])idx[i]=(uint16_t)ppos[s];
        } else { free(pal);free(idx); return 1; }
        if(g_lm_mtfpx){
            for(size_t q=0;q<adv;q++) if(idx[i+q]!=0xFFFF){
                int v=idx[i+q],pos=-1;
                for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
                if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
                for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
                mtf[0]=v;
            }
        } else if(idx[i]!=0xFFFF){
            int v=idx[i],pos=-1;
            for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
            if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
            for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
            mtf[0]=v;
        }
        prevtok=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:(tok==10||tok==11)?2:3;
        i+=adv; x+=(int)adv;
        while(x>=w){ x-=w; y++; }
    }
    free(pal); free(idx); free(pkeys); free(ppos); free(pused);
    return 0;
    #undef F2_DEC
    #undef F2_HYB
}

#include "holes.inc.c"
#include "photo.inc.c"
#include "fitpred.inc.c"
#include "gradfix.inc.c" /* work-gradfix hdr39 */

/* scout2 photo pre-scout: sampled MED residual entropy (subtract-
   green + alpha), bytes/px estimate. Photo prep is the expensive
   part; fitted predictor beats MED entropy by a bounded factor on
   photo-class content, while cascade/G-class content sits far
   below MED entropy. Gate factor from corpus separation. */
static double hp_photo_sample_bpp(uint32_t*px,int w,int h,int ca){
    int ystep=h>128?h/128:1;
    static long hist[4][511];
    memset(hist,0,sizeof(hist));
    long cnt=0;
    for(int y=0;y<h;y+=ystep)for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x;
        int cur[4],a[4],b[4],c[4];
        const size_t idx[4]={i,x?i-1:i,y?i-w:i,(x&&y)?i-w-1:(y?i-w:i)};
        int *dst[4]={cur,a,b,c};
        for(int k=0;k<4;k++){ uint32_t p=px[idx[k]];
            int G=(p>>8)&255;
            dst[k][0]=G; dst[k][1]=((int)(p&255))-G;
            dst[k][2]=((int)(p>>16)&255)-G; dst[k][3]=(p>>24)&255; }
        for(int ch=0;ch<4;ch++){
            if(ch==3&&ca>=0) continue;
            int r=cur[ch]-med(a[ch],b[ch],c[ch]);
            if(r<-255)r=-255; if(r>255)r=255;
            hist[ch][r+255]++;
        }
        cnt++;
    }
    double bits=0;
    for(int ch=0;ch<4;ch++){
        if(ch==3&&ca>=0) continue;
        for(int k=0;k<511;k++) if(hist[ch][k]){
            double p=(double)hist[ch][k]/cnt;
            bits-=p*log2(p);
        }
    }
    return bits/8.0;
}
/* hdr23 sub0 wrapper: [0]=0 [1]=patchflag(0 none,1 raw,2 zstd)
   [u32 blob_len][blob][flat2 payload] */
static uint8_t *lm_wrap_flat2(uint8_t*p,size_t len,size_t*out_len){
    if(!g_lm_patch_blob||!g_lm_patch_blob_len){
        uint8_t *out=malloc(len+2); out[0]=0; out[1]=0;
        memcpy(out+2,p,len); *out_len=len+2; return out;
    }
    size_t bl=g_lm_patch_blob_len;
    size_t zcap=ZSTD_compressBound(bl);
    uint8_t *zb=malloc(zcap);
    size_t zl=ZSTD_compress(zb,zcap,g_lm_patch_blob,bl,19);
    int flag=1; const uint8_t *blob=g_lm_patch_blob; size_t blob_len=bl;
    if(!ZSTD_isError(zl)&&zl<bl){ flag=2; blob=zb; blob_len=zl; }
    uint8_t *out=malloc(len+2+4+blob_len);
    out[0]=0; out[1]=(uint8_t)flag;
    uint32_t v=(uint32_t)blob_len; memcpy(out+2,&v,4);
    memcpy(out+6,blob,blob_len);
    memcpy(out+6+blob_len,p,len);
    free(zb);
    *out_len=len+6+blob_len;
    return out;
}
static int hp_cand(const char*name){
    if(getenv("HP_NOCAND")) return 0;
    const char *c=getenv("HP_CAND");
    if(c){ size_t nl=strlen(name); const char *p=c;
        while(*p){ const char *e=strchr(p,','); size_t l=e?(size_t)(e-p):strlen(p);
            if(l==nl&&!strncmp(p,name,nl)) return 1;
            if(!e)break; p=e+1; }
        return 0; }
    if((getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3")))||
       (getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))){
        if(g_tier==2) return strcmp(name,"vs")!=0&&strcmp(name,"cjxl")!=0
                            &&strcmp(name,"gctx")!=0
                            &&strcmp(name,"photo")!=0;
        return 1; }
    if(g_tier==2) return strcmp(name,"vs")!=0&&strcmp(name,"cjxl")!=0&&strcmp(name,"gctx")!=0&&strcmp(name,"photo")!=0; /* edit: pal+flat+recomp */
    return 1;
}


/* ---- work-photoalpha: alpha-route hdr40 (renumbered in merge16;
   gradfix owns hdr39) + photo extra trials ---- */
static int pa_enabled(void){ const char*e=getenv("HP_PHOTOALPHA");
    return e&&atoi(e)!=0; }
/* Alpha-route: find alpha values with a unique RGB (count>=64).
   Returns wrapped payload (hdr40) or NULL (gate closed / no win
   possible). Inner hosts mask HP_PA_HOSTS: 1 mixg 2 fitpred
   4 photo 8 alpha2 16 bitmix-archive 32 bitmixlite-id/lit
   64 bitmixlite-lit-cfg (default 96=32|64). Transform HP_PA_TMODE:
   0 RGB=0, 1 RGB=128 gray, 2 RGB=A gray. */
static uint8_t *pa_alpha_route(uint32_t*px,int w,int h,size_t cur_best,
                               size_t*out_len){
    size_t n=(size_t)w*h; *out_len=0;
    if(n<4096||n>16000000) return NULL;
    int cnt[256]={0}; uint32_t rgb1[256]={0}; int uniq[256];
    for(int i=0;i<256;i++)uniq[i]=1;
    for(size_t i=0;i<n;i++){ int a=(int)(px[i]>>24); cnt[a]++;
        uint32_t rgb=px[i]&0xFFFFFFu;
        if(cnt[a]==1)rgb1[a]=rgb; else if(rgb1[a]!=rgb)uniq[a]=0; }
    /* candidates sorted by count desc, cap K=32 */
    int cand_a[256],nc=0;
    for(int a=0;a<256;a++)if(uniq[a]&&cnt[a]>=64)cand_a[nc++]=a;
    for(int i=0;i<nc;i++)for(int j=i+1;j<nc;j++)
        if(cnt[cand_a[j]]>cnt[cand_a[i]]){
            int t=cand_a[i];cand_a[i]=cand_a[j];cand_a[j]=t; }
    int K=nc>32?32:nc; size_t cov=0;
    for(int i=0;i<K;i++)cov+=(size_t)cnt[cand_a[i]];
    int covmin=hp_env_int("HP_PA_COV",300); /* permille */
    fprintf(stderr,"cand photoalpha route K=%d cov=%zu/%zu gate=%d\n",
            K,cov,n,covmin);
    if(!K||cov*1000<(size_t)covmin*n){
        if(!getenv("HP_PA_FORCE"))return NULL; }
    int tmode=hp_env_int("HP_PA_TMODE",0);
    if(tmode<0||tmode>2)tmode=0;
    int inmap[256]={0};
    for(int i=0;i<K;i++)inmap[cand_a[i]]=1;
    uint32_t*tx=malloc(n*4); if(!tx)return NULL;
    for(size_t i=0;i<n;i++){ uint32_t p=px[i]; int a=(int)(p>>24);
        if(inmap[a]){ uint32_t g=tmode==0?0:tmode==1?128u:(uint32_t)a;
            p=(p&0xFF000000u)|(g<<16)|(g<<8)|g; }
        tx[i]=p; }
    int hosts=hp_env_int("HP_PA_HOSTS",g_tier==0?0:96);
    uint8_t*best=NULL; size_t best_len=0; int best_hdr=0;
    size_t saved_photo_best=g_photo_cur_best; g_photo_cur_best=0;
    for(int hi=0;hi<7;hi++){
        if(!(hosts&(1<<hi)))continue;
        size_t len=0; uint8_t*p=NULL; int ihdr=0;
        if(hi==0){ p=mix_encode(tx,w,h,&len); ihdr=21; }
        else if(hi==1){ p=fp_encode(tx,w,h,&len); ihdr=18; }
        else if(hi==2){ p=ph_encode(tx,w,h,&len); ihdr=17; }
        else if(hi==3){ p=alpha2_encode(tx,w,h,&len); ihdr=20; }
        else if(hi==4){ int bh=30;
            p=bitmix_encode3(tx,w,h,&len,&bh,cur_best); ihdr=bh; }
        else if(hi==5){ p=bitmix_encode_lite(tx,w,h,cur_best,&len,2);
            ihdr=33; }
        else { static const int tr_lit[10]={1,15,255,0,9,0,36,233,96,0};
            p=bitmix_encode_cfg(tx,w,h,tr_lit[0],tr_lit[1],tr_lit[2],
                tr_lit[3],tr_lit[4],tr_lit[5],tr_lit[6],tr_lit[7],
                tr_lit[8],0,0,0,0x800f70fdu,cur_best,&len,1);
            ihdr=33; }
        fprintf(stderr,"cand photoalpha inner hdr%d size=%zu\n",
                ihdr,p?len+9+4+(size_t)K*4:0);
        if(p&&(!best||len<best_len)){ free(best);best=p;best_len=len;
            best_hdr=ihdr; } else free(p);
        /* exact-ish early exit: cannot beat cur_best by much more
           after two hosts; keep simple, hosts are gated narrow */
        (void)cur_best;
    }
    g_photo_cur_best=saved_photo_best;
    free(tx);
    if(!best)return NULL;
    size_t total=4+(size_t)K*4+best_len;
    uint8_t*out=malloc(total); if(!out){free(best);return NULL;}
    out[0]=(uint8_t)K; out[1]=(uint8_t)tmode;
    out[2]=(uint8_t)best_hdr; out[3]=0;
    for(int i=0;i<K;i++){ int a=cand_a[i];
        out[4+i*4]=(uint8_t)a;
        out[5+i*4]=(uint8_t)(rgb1[a]&0xFF);
        out[6+i*4]=(uint8_t)((rgb1[a]>>8)&0xFF);
        out[7+i*4]=(uint8_t)((rgb1[a]>>16)&0xFF); }
    memcpy(out+4+(size_t)K*4,best,best_len); free(best);
    *out_len=total; return out;
}
static int pa_decode(const uint8_t*data,size_t len,uint32_t*px,
                     int w,int h){
    if(len<8)return 1;
    int K=data[0],tmode=data[1],ihdr=data[2];
    if(K<1||K>32||tmode>2||data[3]!=0)return 1;
    if(len<4+(size_t)K*4)return 1;
    int seen[256]={0}; uint32_t maprgb[256]={0};
    for(int i=0;i<K;i++){ int a=data[4+i*4];
        if(seen[a])return 1; seen[a]=1;
        maprgb[a]=(uint32_t)data[5+i*4]|((uint32_t)data[6+i*4]<<8)|
                  ((uint32_t)data[7+i*4]<<16); }
    const uint8_t*inner=data+4+(size_t)K*4;
    size_t ilen=len-4-(size_t)K*4; int rc=1;
    if(ihdr==21){ g_mix_hdr3=21; rc=mix_decode(inner,ilen,px,w,h); }
    else if(ihdr==18)rc=fp_decode(inner,ilen,px,w,h);
    else if(ihdr==17)rc=ph_decode(inner,ilen,px,w,h);
    else if(ihdr==20)rc=alpha2_decode(inner,ilen,px,w,h);
    else if(ihdr>=30&&ihdr<=36)
        rc=bitmix_decode2(inner,ilen,px,w,h,ihdr-30);
    else return 1;
    if(rc)return 1;
    size_t n=(size_t)w*h;
    for(size_t i=0;i<n;i++){ int a=(int)(px[i]>>24);
        if(seen[a])px[i]=(px[i]&0xFF000000u)|maprgb[a]; }
    return 0;
}
/* One extra Mode P prep+finish trial. Returns payload hdr17. */
static uint8_t *pa_photo_prep(uint32_t*px,int w,int h,int xf,
    int regimes,int feat2,int ctxmode,int irls,int ridge,
    size_t*out_len){
    PhCfg c=ph_cfg_default(); c.xf=xf; c.regimes=regimes;
    c.feat2=feat2; c.ctxmode=ctxmode; c.irls=irls; c.ridge=ridge;
    c.passes=3; c.K=0;
    PhPrep p; ph_prepare(px,w,h,&c,&p);
    double est=0; uint8_t*out=ph_finish(&p,&c,out_len,&est);
    fprintf(stderr,"cand photoalpha ph xf%d reg%d feat2=%d ctx%d "
            "irls%d ridge%d est=%.0f size=%zu\n",xf,regimes,feat2,
            ctxmode,irls,ridge,est,out?*out_len+9:0);
    ph_prep_free(&p); return out;
}
/* One extra mixg trial via env-cfg single-trial path (as k3). */
static uint8_t *pa_mix_trial2(uint32_t*px,int w,int h,int xf,int flags,
                             int ext,int passes,int lr,int adapt,
                             size_t*out_len){
    char buf[96];
    snprintf(buf,sizeof(buf),"%d,0,1,128,10,0,%d,65535,1,%d,1,%d,%d",
             xf,lr,adapt,flags,ext);
    const char*sv=getenv("HP_MIXG_CFG"); char svbuf[128]={0};
    if(sv)snprintf(svbuf,sizeof(svbuf),"%s",sv);
    const char*svp=getenv("HP_MIXG_PASSES"); char svpbuf[32]={0};
    if(svp)snprintf(svpbuf,sizeof(svpbuf),"%s",svp);
    setenv("HP_MIXG_CFG",buf,1);
    char pb[16]; snprintf(pb,sizeof(pb),"%d",passes);
    setenv("HP_MIXG_PASSES",pb,1);
    uint8_t*p=mix_encode(px,w,h,out_len);
    if(sv)setenv("HP_MIXG_CFG",svbuf,1); else unsetenv("HP_MIXG_CFG");
    if(svp)setenv("HP_MIXG_PASSES",svpbuf,1);
    else unsetenv("HP_MIXG_PASSES");
    fprintf(stderr,"cand photoalpha mix xf%d flags%d ext%d passes%d "
            "lr%d adapt%d size=%zu\n",xf,flags,ext,passes,lr,adapt,
            p?*out_len+9:0);
    return p;
}
static uint8_t *pa_mix_trial(uint32_t*px,int w,int h,int xf,int flags,
                             int ext,int passes,size_t*out_len){
    return pa_mix_trial2(px,w,h,xf,flags,ext,passes,16,0,out_len);
}

int main(int argc,char**argv){
    setvbuf(stdin,NULL,_IOFBF,1<<20);
    setvbuf(stdout,NULL,_IOFBF,1<<20);
    if(argc<2){ fprintf(stderr,"usage: holopress6 e W H [--tier=archive|fast|edit] | d\n"); return 1; }
    /* photoalpha: HP_PHOTOALPHA=1 = merge15 + alpha-route hdr40
       + photo extra trials. Explicit lane env wins. */
    if(getenv("HP_PHOTOALPHA")&&atoi(getenv("HP_PHOTOALPHA"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    /* merge10: HP_MERGE10=1 = merge9 + bitmix2 (hdr30, archive
       tournament). Explicit lane env values win. */
    /* merge11: HP_MERGE11=1 = merge10 + bitmix3 (hdr31 cfg9,
       archive tournament). Explicit lane env values win. */
    /* merge12: HP_MERGE12=1 = merge11 + deduped holes2/flatart2
       archive trials (bitmix.inc.c, CPU-gated) + bitmixlite
       hdr33 fast trial. Explicit lane env values win. */
    /* merge13: HP_MERGE13=1 = holes3 archive trials (hdr35)
       + merge12 (hdr33 fast); fastdec exact opts are always
       on in the engine and byte-identical. Explicit lane
       env values win. */
    /* merge15: HP_MERGE15=1 = tempgen gated archive trials
       (cfg12=27/59, temperature+APM-off+clamp on T8/T7/T6)
       + merge14. Explicit lane env values win. */
    /* merge16: HP_MERGE16=1 = gradfix hdr39 + photoalpha (route
       hdr40) + merge15. HP_TIMEOUTFIX (budget/scout) stays opt-in:
       merge16 alone is the size tournament, never-worse by
       construction modulo the always-on esc registry fix.
       Explicit lane env values win at every step. */
    if(getenv("HP_MERGE16")&&atoi(getenv("HP_MERGE16"))){
        if(!getenv("HP_GRADFIX")) setenv("HP_GRADFIX","1",1);
        if(!getenv("HP_PHOTOALPHA")) setenv("HP_PHOTOALPHA","1",1);
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    if(getenv("HP_TIMEOUTFIX")&&atoi(getenv("HP_TIMEOUTFIX"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    if(getenv("HP_GRADFIX")&&atoi(getenv("HP_GRADFIX"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    if(getenv("HP_MERGE15")&&atoi(getenv("HP_MERGE15"))){
        if(!getenv("HP_TEMPGEN")) setenv("HP_TEMPGEN","1",1);
        if(!getenv("HP_MERGE14")) setenv("HP_MERGE14","1",1);
    }
    /* tempgen: HP_TEMPGEN=1 = merge14/flatclose + cfg12=27
       archive trials. Explicit lane env wins. */
    if(getenv("HP_TEMPGEN")&&atoi(getenv("HP_TEMPGEN"))){
        if(!getenv("HP_MERGE14")) setenv("HP_MERGE14","1",1);
        if(!getenv("HP_FLATCLOSE")) setenv("HP_FLATCLOSE","1",1);
    }
    /* merge14: HP_MERGE14=1 = flatclose (hdr36 archive trials)
       + merge13 chain; fastdec round-2 exact trim is always on
       in the engine and byte-identical. Explicit lane env
       values win. */
    if(getenv("HP_MERGE14")&&atoi(getenv("HP_MERGE14"))){
        if(!getenv("HP_FLATCLOSE")) setenv("HP_FLATCLOSE","1",1);
    }
    /* flatclose: HP_FLATCLOSE=1 = merge13 + hdr36 archive
       trials (cfg12 bits4-7). Explicit lane env wins. */
    if(getenv("HP_FLATCLOSE")&&atoi(getenv("HP_FLATCLOSE"))){
        if(!getenv("HP_MERGE13")) setenv("HP_MERGE13","1",1);
    }
    if(getenv("HP_MERGE13")&&atoi(getenv("HP_MERGE13"))){
        if(!getenv("HP_HOLES3")) setenv("HP_HOLES3","1",1);
        if(!getenv("HP_MERGE12")) setenv("HP_MERGE12","1",1);
    }
    /* holes3: HP_HOLES3=1 = merge12 + 3 added archive
       bitmix trials (hdr35 cfg11/cfg12). Fast tier unchanged. */
    if(getenv("HP_HOLES3")&&atoi(getenv("HP_HOLES3"))){
        if(!getenv("HP_MERGE12")) setenv("HP_MERGE12","1",1);
    }
    if(getenv("HP_MERGE12")&&atoi(getenv("HP_MERGE12"))){
        if(!getenv("HP_MERGE11")) setenv("HP_MERGE11","1",1);
        if(!getenv("HP_BITMIXLITE")) setenv("HP_BITMIXLITE","1",1);
    }
    if(getenv("HP_MERGE11")&&atoi(getenv("HP_MERGE11"))){
        if(!getenv("HP_BITMIX3")) setenv("HP_BITMIX3","1",1);
        if(!getenv("HP_MERGE10")) setenv("HP_MERGE10","1",1);
    }
    if(getenv("HP_BITMIX3")&&atoi(getenv("HP_BITMIX3"))){
        if(!getenv("HP_MERGE10")) setenv("HP_MERGE10","1",1);
    }
    if(getenv("HP_MERGE10")&&atoi(getenv("HP_MERGE10"))){
        if(!getenv("HP_MERGE9")) setenv("HP_MERGE9","1",1);
        if(!getenv("HP_BITMIX")) setenv("HP_BITMIX","1",1);
    }
    /* merge9: HP_MERGE9=1 = merge8 + hostcost (J adapt/K trials) +
       kodak4 (archive extra-xf) + pixbit2 (cfg subset/abort) +
       jlm2 (fctx6) + pattern-ctx (hdr28, kodak3-trial replacement)
       + pattern-basis (hdr29, archive-only). Explicit lane env
       values win over HP_MERGE9. */
    if(getenv("HP_MERGE9")&&atoi(getenv("HP_MERGE9"))){
        if(!getenv("HP_MERGE8")) setenv("HP_MERGE8","1",1);
        if(!getenv("HP_HOSTCOST")) setenv("HP_HOSTCOST","1",1);
        if(!getenv("HP_KODAK4")) setenv("HP_KODAK4","1",1);
        if(!getenv("HP_PIXBIT2")) setenv("HP_PIXBIT2","1",1);
        if(!getenv("HP_JLM2")) setenv("HP_JLM2","1",1);
        if(!getenv("HP_PATTERN_CTX")) setenv("HP_PATTERN_CTX","1",1);
        if(!getenv("HP_PATTERN_BASIS")) setenv("HP_PATTERN_BASIS","1",1);
    }
    /* merge8: HP_MERGE8=1 = merge7 + jlm hdr24 + pixbit hdr25 +
       holes hdr26 + kodak3 hdr27. Explicit HP_MERGE7/HP_JLM/
       HP_PIXBIT/HP_HOLES/HP_KODAK3 values win over HP_MERGE8. */
    if(getenv("HP_MERGE8")&&atoi(getenv("HP_MERGE8"))){
        if(!getenv("HP_MERGE7")) setenv("HP_MERGE7","1",1);
        if(!getenv("HP_JLM")) setenv("HP_JLM","1",1);
        if(!getenv("HP_PIXBIT")) setenv("HP_PIXBIT","1",1);
        if(!getenv("HP_HOLES")) setenv("HP_HOLES","1",1);
        if(!getenv("HP_KODAK3")) setenv("HP_KODAK3","1",1);
    }
    /* merge7: HP_MERGE7=1 = merge6 + escmix hdr22 + longmatch
       hdr23 + kodak2 photo contexts + cpugate spend gates.
       Explicit HP_MERGE6/HP_ESCMIX/HP_LONGMATCH/HP_KODAK2/
       HP_CPUGATE values win over HP_MERGE7. */
    if(getenv("HP_MERGE7")&&atoi(getenv("HP_MERGE7"))){
        if(!getenv("HP_MERGE6")) setenv("HP_MERGE6","1",1);
        if(!getenv("HP_ESCMIX")) setenv("HP_ESCMIX","1",1);
        if(!getenv("HP_LONGMATCH")) setenv("HP_LONGMATCH","1",1);
        if(!getenv("HP_KODAK2")) setenv("HP_KODAK2","1",1);
        if(!getenv("HP_CPUGATE")) setenv("HP_CPUGATE","1",1);
    }
    /* merge6: HP_MERGE6=1 = merge5 + mixg hdr21 + search deep
       trials (decode2 opts always on, size-neutral). Explicit
       HP_MERGE5/HP_MIXG/HP_SEARCH values win over HP_MERGE6. */
    if(getenv("HP_MERGE6")&&atoi(getenv("HP_MERGE6"))&&
       !getenv("HP_MERGE5")) setenv("HP_MERGE5","1",1);
    /* merge5: HP_MERGE5=1 = merge4 lanes + fitpred/cath/alpha2 +
       scout level 2 (HP_SCOUT2 overrides). Explicit HP_MERGE4 wins. */
    if(getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5"))&&
       !getenv("HP_MERGE4")) setenv("HP_MERGE4","1",1);
    if(argv[1][0]=='e'){
        int w=atoi(argv[2]), h=atoi(argv[3]);
        int use_lz=1, use_cache=1, visual=0, force_d=0, force_e=0, force_f=0, force_g=0;
        int only_cjxl=0, only_cjpal=0, only_vs2=0, only_casc=0, only_flat2=0;
        int only_photo=0, only_fitpred=0, only_gradfix=0;
        int only_jcasc=0, only_cath=0, only_mixg=0, only_lm=0, only_holes=0;
        for(int i=4;i<argc;i++){
            if(!strcmp(argv[i],"--nolz"))use_lz=0;
            if(!strcmp(argv[i],"--nocache"))use_cache=0;
            if(!strcmp(argv[i],"--visual"))visual=1;
            if(!strcmp(argv[i],"--mode-d"))force_d=1;
            if(!strcmp(argv[i],"--force-ans-token"))force_e=1;
            if(!strcmp(argv[i],"--force-ans-plane"))force_f=1;
            if(!strcmp(argv[i],"--force-g"))force_g=1;
            if(!strcmp(argv[i],"--only-g"))force_g=2;
            if(!strcmp(argv[i],"--only-d"))force_d=2;
            if(!strcmp(argv[i],"--only-cjxl"))only_cjxl=1;
            if(!strcmp(argv[i],"--only-jcasc"))only_jcasc=1;
            if(!strcmp(argv[i],"--only-cath"))only_cath=1;
            if(!strcmp(argv[i],"--only-mixg"))only_mixg=1;
            if(!strcmp(argv[i],"--only-longmatch"))only_lm=1;
            if(!strcmp(argv[i],"--only-holes"))only_holes=1;
            if(!strcmp(argv[i],"--only-cjpal"))only_cjpal=1;
            if(!strcmp(argv[i],"--only-vs2"))only_vs2=1;
            if(!strcmp(argv[i],"--only-casc"))only_casc=1;
            if(!strcmp(argv[i],"--only-flat2"))only_flat2=1;
            if(!strcmp(argv[i],"--only-photo"))only_photo=1;
            if(!strcmp(argv[i],"--only-fitpred"))only_fitpred=1;
            if(!strcmp(argv[i],"--only-gradfix"))only_gradfix=1;
            if(!strncmp(argv[i],"--tier=",7)) setenv("HP_TIER",argv[i]+7,1);
        }
        hp_tier_setup((size_t)w*h);
        hp_budget_init((size_t)w*h);
        if(getenv("HP_SPLIT")) g_hyb_split=atoi(getenv("HP_SPLIT"));
        if(getenv("HP_CTX4")) g_ctx4=atoi(getenv("HP_CTX4"));
        if(getenv("HP_CACHE_BITS")) g_cache_bits=atoi(getenv("HP_CACHE_BITS"));
        if(getenv("HP_MTF")) g_mtf_size=atoi(getenv("HP_MTF"));
        if(getenv("HP_GCTX")){ g_gctx=atoi(getenv("HP_GCTX"));
            if(g_gctx<0||g_gctx>7){ fprintf(stderr,"ignoring invalid HP_GCTX\n"); g_gctx=0; } }
        if(hp_gmix()&&!getenv("HP_GCTX")) g_gctx=1;
        if(getenv("HP_GCTX_FOLD")) g_gctx_fold=atoi(getenv("HP_GCTX_FOLD"))?1:0;
        if(getenv("HP_GCTX_K")) g_gctx_k=atoi(getenv("HP_GCTX_K"));
        if(getenv("HP_GCTX_SHRINK")) g_gctx_shrink=atoi(getenv("HP_GCTX_SHRINK"));
        size_t n=(size_t)w*h;
        uint32_t *px=malloc(n*4);
        if(fread(px,4,n,stdin)!=n){ fprintf(stderr,"short input\n"); return 1; }
        hp_rate_curve(px,w,h);
        if(visual) for(size_t i=0;i<n;i++)
            if((px[i]>>24)==0) px[i]&=0xFF000000u;
        if(only_gradfix){
            size_t len=0; int gcfg=-1;
            uint8_t *p=gradfix_encode(px,w,h,0,&len,&gcfg);
            if(!p){ fprintf(stderr,"only-gradfix failed\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',39,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-gradfix cfg%d size %zu\n",gcfg,len+9);
            return 0;
        }
        if(getenv("HP_BITMIX_ONLY")&&atoi(getenv("HP_BITMIX_ONLY"))){
            size_t len=0; int bhdr=30;
            uint8_t *p=bitmix_encode2(px,w,h,&len,&bhdr);
            if(!p){ fprintf(stderr,"only-bitmix failed\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',(uint8_t)bhdr,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-bitmix size %zu\n",len+9);
            return 0;
        }
        if(only_photo){
            size_t len=0; uint8_t *p=ph_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-photo failed\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',17,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-photo size %zu\n",len+9);
            return 0;
        }
        if(only_fitpred){
            size_t len=0; uint8_t *p=fp_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-fitpred failed\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',18,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-fitpred size %zu\n",len+9);
            return 0;
        }
        if(only_casc){
            CascCfg cc=casc_cfg_env();
            size_t len=0; uint8_t *p;
            int hdr3=cc.gctx?15:12;
            if(alpha2_enabled()){
                A2Cfg a={4,3,0,32,5,6};
                p=alpha2_encode_cfg(px,w,h,&cc,&a,&len); hdr3=20;
            } else if(tilegate_enabled()){
                TgCfg tt=tg_cfg_env(cc.host);
                p=tilegate_encode_cfg(px,w,h,&cc,&tt,&len); hdr3=16;
            } else p=cascade_encode_cfg(px,w,h,&cc,&len);
            if(!p){ fprintf(stderr,"only-casc bad cfg\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',(uint8_t)hdr3,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),
                            (uint8_t)(hdr3==16?32:hdr3==20?1:0)};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-casc host%d key%d gctx%d size %zu\n",
                    cc.host,cc.key,cc.gctx,len+9);
            return 0;
        }
        if(only_flat2){
            size_t len=0; int fvar=-1;
            uint8_t *p=flat2_encode(px,w,h,&len,&fvar);
            if(!p){ fprintf(stderr,"only-flat2 failed\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',13,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-flat2 size %zu var%d\n",len+9,fvar);
            return 0;
        }
        if(only_vs2){
            size_t len; uint8_t *p=vs2_encode(px,w,h,&len);
            uint8_t hdr[9]={'H','P','6',11,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-vs2 size %zu\n",len+9);
            return 0;
        }
        if(only_lm){
            setenv("HP_LONGMATCH","1",1);
            size_t len=0; uint8_t *p=lm_encode(px,w,h,&len);
            /* also flat2-lm vars, keep min (subformat 0) */
            if(!getenv("HP_LM_NOF2")){
                int fvar=-1; size_t flen=0;
                uint8_t *fp=flat2_encode(px,w,h,&flen,&fvar);
                fprintf(stderr,"only-longmatch flat2 var%d size %zu\n",
                        fvar,fp?flen+10:0);
                if(fp&&fvar>=121){
                    size_t wlen=0;
                    uint8_t *wp=lm_wrap_flat2(fp,flen,&wlen); free(fp);
                    if(!p||wlen<len){ free(p); p=wp; len=wlen; }
                    else free(wp);
                } else free(fp);
            }
            if(!p){ fprintf(stderr,"only-longmatch failed\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',23,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-longmatch size %zu\n",len+9);
            return 0;
        }
        if(only_holes){
            g_lm=1;
            free(g_lm_patch_blob); g_lm_patch_blob=NULL;
            g_lm_patch_blob_len=0;
            size_t len=0;
            uint8_t *p=flat2_encode_var(px,w,h,125,&len);
            if(!p){ fprintf(stderr,"only-holes failed\n"); return 2; }
            size_t wlen=0;
            uint8_t *wp=holes_wrap_flat2(p,len,g_lm_patch_blob,
                                         g_lm_patch_blob_len,&wlen);
            free(p); free(g_lm_patch_blob); g_lm_patch_blob=NULL;
            g_lm_patch_blob_len=0; g_lm=0;
            uint8_t hdr[9]={'H','P','6',26,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(wp,1,wlen,stdout);
            fprintf(stderr,"only-holes size %zu\n",wlen+9);
            return 0;
        }
        if(only_mixg){
            size_t len=0; uint8_t *p=mix_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-mixg failed\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',(uint8_t)((g_mix_last_ext&256)?29:(g_mix_last_ext&128)?28:g_mix_last_ext?27:21),(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-mixg size %zu\n",len+9);
            return 0;
        }
        if(only_cath){
            CathCfg cc=cath_cfg_env();
            size_t len=0; uint8_t *p=cath_encode_cfg(px,w,h,&cc,&len);
            if(!p){ fprintf(stderr,"only-cath bad cfg\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',19,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),32};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-cath size %zu\n",len+9);
            return 0;
        }
        if(only_jcasc){
            int casc[6]; jcasc_parse_env(casc);
            size_t len=0;
            uint8_t *p=jcasc_encode_cfg(px,w,h,63,-1,casc,-1,-1,-1,-1,&len);
            if(!p){ fprintf(stderr,"only-jcasc failed\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',14,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-jcasc key%d size %zu\n",casc[0],len+9);
            return 0;
        }
        if(getenv("HP_ONLY_JLM")){
            int ci=hp_env_int("HP_JLM_CI",1);
            g_jlm_trial=1;
            size_t len=0;
            uint8_t *p=cj_encode_cfg(px,w,h,63,ci,&len);
            g_jlm_trial=0; jlm_free_plan();
            if(!p){ fprintf(stderr,"only-jlm failed\n"); return 2; }
            uint8_t *out=malloc(len+2); out[0]=1; out[1]=(uint8_t)ci;
            memcpy(out+2,p,len); free(p);
            uint8_t hdr[9]={'H','P','6',24,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(out,1,len+2,stdout);
            fprintf(stderr,"only-jlm ci%d size %zu\n",ci,len+11);
            return 0;
        }
        if(only_cjxl){
            size_t len; uint8_t *p=cj_encode(px,w,h,63,&len);
            uint8_t hdr[9]={'H','P','6',10,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-cjxl size %zu\n",len+9);
            return 0;
        }
        if(only_cjpal){
            int m=hp_env_int("HP_CJPAL",2);
            size_t len=0; uint8_t *p=img3_encode_pal(px,w,h,&len,m&1,(m>>1)&1);
            if(!p){ fprintf(stderr,"only-cjpal gated out\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',9,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-cjpal size %zu\n",len+9);
            return 0;
        }
        if(force_g==2){
            size_t glen; uint8_t *gp=g_encode(px,w,h,&glen);
            int ca=const_alpha(px,n);
            if(ca>=0 && glen+9>=n*3+10){ write_stored_rgb(px,n,w,h,ca);
                fprintf(stderr,"only-g stored-rgb size %zu\n",n*3+10); return 0; }
            int stored=glen+9>=n*4;
            uint8_t hdr[9]={'H','P','6',0,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),
                            (uint8_t)(stored?1:((1<<1)|(g_g_banded<<2)))};
            fwrite(hdr,1,9,stdout);
            if(stored) fwrite(px,4,n,stdout);
            else fwrite(gp,1,glen,stdout);
            fprintf(stderr,"only-g size %zu\n",stored?n*4+9:glen+9);
            return 0;
        }
        /* Mode D candidates: original D + both D+ configs (+ env cfg).
           Trial-encoded here, mode-selected below against A/B/C/E/F/G/P. */
        DCfg d_cfgs[4]={{0,5,0,0,0,0,0},      /* orig */
                        {1,4,84,2,32,6,0},    /* D+ alpha */
                        {1,5,52,0,96,6,4},    /* D+ footage */
                        {0,5,0,0,0,0,0}};     /* env (filled below) */
        const char *d_names[4]={"orig","dplus-alpha","dplus-footage","env"};
        uint8_t *d_buf[4]={NULL,NULL,NULL,NULL};
        size_t d_len[4]={0,0,0,0};
        int d_env_present=0;
        d_cfgs[3]=d_cfg_from_env(&d_env_present);
        int dplus_on=!getenv("HP_DPLUS")||atoi(getenv("HP_DPLUS"))!=0;
        hp_prof("start");
        if(hp_mode('d')){ d_buf[0]=d_encode_cfg(px,w,h,&d_cfgs[0],0,&d_len[0]); }
        hp_prof("D-orig");
        if(!hp_mode('d')) d_len[0]=(size_t)-1/2;
        if(dplus_on&&hp_mode('a')){ d_buf[1]=d_encode_cfg(px,w,h,&d_cfgs[1],1,&d_len[1]); }
        hp_prof("Dplus-alpha");
        if(!(dplus_on&&hp_mode('a'))) d_len[1]=(size_t)-1/2;
        if(dplus_on&&hp_mode('f')){ d_buf[2]=d_encode_cfg(px,w,h,&d_cfgs[2],1,&d_len[2]); }
        hp_prof("Dplus-footage");
        if(!(dplus_on&&hp_mode('f'))) d_len[2]=(size_t)-1/2;
        if(d_env_present){
            if(d_cfg_valid(&d_cfgs[3]))
                d_buf[3]=d_encode_cfg(px,w,h,&d_cfgs[3],1,&d_len[3]);
            else fprintf(stderr,"ignoring invalid HP_D* env cfg\n");
        }
        int d_best=0;
        for(int k=1;k<4;k++)
            if(d_buf[k]&&d_len[k]<d_len[d_best]) d_best=k;
        size_t d_best_len=d_len[d_best];
        fprintf(stderr,"d-candidates orig=%zu dplus-alpha=%zu dplus-footage=%zu env=%zu chosen-d=%s\n",
                d_len[0],d_len[1],d_len[2],d_len[3],d_names[d_best]);
        if(force_d==2){
            int ca=const_alpha(px,n);
            if(ca>=0 && d_best_len+9>=n*3+10){ write_stored_rgb(px,n,w,h,ca);
                fprintf(stderr,"only-d stored-rgb size %zu\n",n*3+10); return 0; }
            int stored=d_best_len+9>=n*4;
            uint8_t hdr[9]={'H','P','6',(uint8_t)((d_best>0&&!stored)?1:0),
                            (uint8_t)w,(uint8_t)(w>>8),(uint8_t)h,(uint8_t)(h>>8),
                            (uint8_t)(stored?1:32)};
            fwrite(hdr,1,9,stdout);
            if(stored) fwrite(px,4,n,stdout);
            else fwrite(d_buf[d_best],1,d_best_len,stdout);
            fprintf(stderr,"only-d size %zu\n",stored?n*4+9:d_best_len+9);
            return 0;
        }
        /* cpugate MODES: at D<1/8 B/px modes A/C/E/F never win or
           set best_len/hint on corpus (all > D); skip their encodes
           (and the A/E token parse). B (zstd19 residuals) only wins
           the smooth-gradient class D<n/16 (fast BGATE rule, now
           archive too). Forced modes exempt. */
        int cg_modes=hp_cpugate("MODES")&&!force_d&&!force_e&&!force_f
                     &&!force_g&&d_best_len*8<n;
        int cg_a=hp_mode('A')&&!cg_modes, cg_c=hp_mode('C')&&!cg_modes;
        int cg_e=hp_mode('E')&&!cg_modes, cg_f=hp_mode('F')&&!cg_modes;
        int cg_bgate=hp_cpugate("MODES")&&d_best_len>=n/16;
        if(cg_modes||cg_bgate)
            fprintf(stderr,"cpugate modes lowbpp=%d bgate=%d d=%zu n=%zu\n",
                    cg_modes,cg_bgate,d_best_len,n);
        int cg_run_b=hp_mode('B')&&!cg_bgate&&(!getenv("HP_BGATE")||
                    d_best_len<n/(size_t)atoi(getenv("HP_BGATE")));
        int cg_planes=cg_a||cg_c||cg_e||cg_f||cg_run_b;
        int16_t *planes[NCH];
        for(int c=0;c<NCH;c++) planes[c]=cg_planes?malloc(n*2):NULL;
        if(cg_planes) for(size_t i=0;i<n;i++) px_to_planes(px[i],planes,i);

        /* per-pixel literal cost estimate, bits*10, for token choice */
        int *litcost=malloc((cg_a||cg_e)?n*4:4);
        for(size_t i=0;(cg_a||cg_e)&&i<n;i++){
            int x=(int)(i%w), y=(int)(i/w), cost=20; /* token bits */
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0;
                int res=pl[i]-med(a,b,c); if(res<0)res=-res;
                int m=res*2;
                if(m==0) cost+=2;
                else { int lg=0; while((1<<(lg+1))<=m) lg++; cost+=10+15*lg; }
            }
            litcost[i]=cost;
        }
        /* hash chains for match finding: key = pixel pair hash */
        #define HBITS 16
        int32_t *head=malloc((1<<HBITS)*4),
                *prev=malloc((cg_a||cg_e)?n*4:4);
        for(int i=0;i<(1<<HBITS);i++) head[i]=-1;
        #define PHASH(i) ((((px[i]*0x9E3779B1u)^(px[(i)+1]*0x85EBCA6Bu))>>(32-HBITS))&((1<<HBITS)-1))

        /* record token events for ANS Mode E */
        typedef struct { uint8_t type; int len,dist,cidx; int m[4]; int ctx[4]; } Event;
        Event *events=malloc(sizeof(Event)*(cg_e?n+1:1)); size_t nev=0;
        probs_init();
        int saved_cache_bits=g_cache_bits; g_cache_bits=10;
        memset(color_cache,0,sizeof(color_cache));
        Enc e={0}; e.range=0xFFFFFFFFu; e.cache=0; e.cache_len=1;
        int prev_tok=2;
        size_t i=0;
        if(!cg_a&&!cg_e) e.out_len=(size_t)-1/2;
        while(i<n&&(cg_a||cg_e)){
            /* find best match */
            int best_len=0, best_dist=0;
            if(use_lz && i+1<n){
                int32_t cand=head[PHASH(i)];
                int steps=0;
                while(cand>=0 && steps<128){
                    size_t dist=i-(size_t)cand;
                    if(dist> (size_t)1<<20) break;
                    if(px[cand]==px[i] && px[cand+1]==px[i+1]){
                        size_t len=2, maxlen=n-i;
                        if(maxlen>8192) maxlen=8192;
                        while(len<maxlen && px[cand+len]==px[i+len]) len++;
                        int score=(int)len - (dist_class((int)dist,w)==4?1:0);
                        int bscore=best_len - (best_dist&&dist_class(best_dist,w)==4?1:0);
                        if(score>bscore){ best_len=(int)len; best_dist=(int)dist; }
                        if(len>=64) break;
                    }
                    cand=prev[cand]; steps++;
                }
            }
            int cidx=cache_idx_of(px[i]);
            int cache_hit = use_cache && color_cache[cidx]==px[i];
            if(cache_hit && litcost[i] < 130) cache_hit=0; /* index ~11 bits */
            int take_match=0;
            if(best_len>=2){
                int mcost=60+(dist_class(best_dist,w)==4?110:30);
                int lcost=0, lim=best_len<16?best_len:16;
                for(int k=0;k<lim;k++) lcost+=litcost[i+k];
                if(best_len>16) lcost+= (best_len-16)*40;
                take_match = lcost > mcost + 20;
            }
            if(take_match){
                enc_bit(&e,&tok_prob[prev_tok][0],1);
                enc_exp(&e,len_prob,best_len-1); /* >=1 */
                enc_dist(&e,best_dist,w);
                events[nev].type=0; events[nev].len=best_len;
                events[nev].dist=best_dist; nev++;
                for(int k=0;k<best_len;k++){
                    color_cache[cache_idx_of(px[i+k])]=px[i+k];
                    if(i+k+1<n){ int hh=PHASH(i+k); prev[i+k]=head[hh]; head[hh]=(int32_t)(i+k); }
                }
                i+=best_len; prev_tok=0;
            } else if(cache_hit){
                enc_bit(&e,&tok_prob[prev_tok][0],0);
                enc_bit(&e,&tok_prob[prev_tok][1],1);
                for(int b=CACHE_BITS-1;b>=0;b--)
                    enc_bit(&e,&cache_prob[b],(cidx>>b)&1);
                events[nev].type=1; events[nev].cidx=cidx; nev++;
                if(i+1<n){ int hh=PHASH(i); prev[i]=head[hh]; head[hh]=(int32_t)i; }
                i++; prev_tok=1;
            } else {
                enc_bit(&e,&tok_prob[prev_tok][0],0);
                enc_bit(&e,&tok_prob[prev_tok][1],0);
                int x=(int)(i%w), y=(int)(i/w);
                events[nev].type=2;
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                        d=(y&&x+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,d,&sign);
                    int res=(pl[i]-med(a,b,c))*sign;
                    int m=res>=0?res*2:-res*2-1;
                    enc_residual(&e,ch,ctx,m);
                    events[nev].m[ch]=m; events[nev].ctx[ch]=ch*NCTX+ctx;
                }
                nev++;
                color_cache[cidx]=px[i];
                if(i+1<n){ int hh=PHASH(i); prev[i]=head[hh]; head[hh]=(int32_t)i; }
                i++; prev_tok=2;
            }
        }
        if(cg_a||cg_e) for(int k=0;k<5;k++) enc_shift(&e);
        if(!cg_a) e.out_len=(size_t)-1/2;
        g_cache_bits=saved_cache_bits;
        /* Mode B: plane residual varint stream + zstd (dictionary over
           residuals; wins on gradient/flat where pixel-LZ cannot) */
        int run_b=hp_mode('B')&&!cg_bgate&&(!getenv("HP_BGATE")||
                    d_best_len<n/(size_t)atoi(getenv("HP_BGATE")));
        uint8_t *rstream=malloc(run_b?n*NCH*2:1); size_t rlen=0;
        if(run_b){
        for(int ch=0;ch<NCH;ch++){
            int16_t *pl=planes[ch];
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                size_t i=(size_t)y*w+x;
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0;
                int res=pl[i]-med(a,b,c);
                int m=res>=0?res*2:-res*2-1;
                while(m>=128){ rstream[rlen++]=(m&127)|128; m>>=7; }
                rstream[rlen++]=m;
            }
        }
        }
        size_t zcap=ZSTD_compressBound(rlen);
        uint8_t *zout=malloc(zcap);
        size_t zlen=run_b?ZSTD_compress(zout,zcap,rstream,rlen,hp_env_int("HP_BLEVEL",19)):(size_t)-1/2;
        /* Mode C: v2 plane-order context arithmetic (wins on photo) */
        probs_init();
        Enc ec={0}; ec.range=0xFFFFFFFFu; ec.cache=0; ec.cache_len=1;
        if(cg_c) for(int ch=0;ch<NCH;ch++){
            int16_t *pl=planes[ch];
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                size_t i=(size_t)y*w+x;
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                    d=(y&&x+1<w)?pl[i-w+1]:b;
                int sign, ctx=context_of(a,b,c,d,&sign);
                int res=(pl[i]-med(a,b,c))*sign;
                int m=res>=0?res*2:-res*2-1;
                enc_residual(&ec,ch,ctx,m);
            }
        }
        if(cg_c) for(int k=0;k<5;k++) enc_shift(&ec);
        else ec.out_len=(size_t)-1/2;

        /* Mode D/D+: trial-encoded above, selected below */

        /* Mode E: rANS over token events, clustered residual histograms */
        uint8_t *ansE=NULL; size_t ansE_len=cg_e?0:(size_t)-1/2; int ansE_k=0;
        if(cg_e) {
            int alpha_res=hyb_alpha_for(9);
            int nctx=g_ctx4?NCTX_MAX:NCTX_ALL;
            ASym *syms=malloc(sizeof(ASym)*(nev*5+8)); size_t nsym=0;
            Extra *extras=malloc(sizeof(Extra)*(nev*5+8)); size_t nextra=0;
            int *res_cnt=calloc((size_t)nctx*alpha_res,sizeof(int));
            Hist small[7]; memset(small,0,sizeof(small));
            int alphas[7]={3,3,3,hyb_alpha_for(12),5,hyb_alpha_for(19),CACHE_SIZE};
            for(int i2=0;i2<7;i2++){ small[i2].alpha=alphas[i2];
                small[i2].counts=calloc(alphas[i2],sizeof(int)); }
            int pt=2, prev_err[4]={0,0,0,0};
            for(size_t ev=0;ev<nev;ev++){
                if(getenv("HP_TRACE")&&ev<30) fprintf(stderr,"ENC ev%zu type%d len%d dist%d cidx%d\n",ev,events[ev].type,events[ev].len,events[ev].dist,events[ev].cidx);
                Event *E=&events[ev];
                syms[nsym].sym=E->type; syms[nsym].small=pt; syms[nsym].ctx=0; nsym++;
                small[pt].counts[E->type]++;
                if(E->type==0){
                    uint32_t ex; int nb;
                    int t=hyb_token(E->len-1,&ex,&nb);
                    syms[nsym].sym=t; syms[nsym].small=3; nsym++;
                    small[3].counts[t]++;
                    if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                    int cls=dist_class(E->dist,w);
                    syms[nsym].sym=cls; syms[nsym].small=4; nsym++;
                    small[4].counts[cls]++;
                    if(cls==4){
                        t=hyb_token(E->dist,&ex,&nb);
                        syms[nsym].sym=t; syms[nsym].small=5; nsym++;
                        small[5].counts[t]++;
                        if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                    }
                } else if(E->type==1){
                    syms[nsym].sym=E->cidx; syms[nsym].small=6; nsym++;
                    small[6].counts[E->cidx]++;
                } else {
                    for(int ch=0;ch<NCH;ch++){
                        uint32_t ex; int nb;
                        int t=hyb_token(E->m[ch],&ex,&nb);
                        int bucket = ch<2 ? err_bucket(prev_err[ch])
                                          : err_bucket(E->m[1]/2);
                        int ctxe = g_ctx4 ? E->ctx[ch]*4+bucket : E->ctx[ch];
                        syms[nsym].sym=t; syms[nsym].small=-1;
                        syms[nsym].ctx=ctxe; nsym++;
                        res_cnt[ctxe*alpha_res+t]++;
                        if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                    }
                    for(int ch=0;ch<NCH;ch++) prev_err[ch]=E->m[ch]/2;
                }
                pt=E->type;
            }
            ansE=ans_build_sweep(syms,nsym,res_cnt,nctx,alpha_res,small,7,extras,nextra,
                                 NULL,0,&ansE_len,&ansE_k);
            for(int i2=0;i2<7;i2++) free(small[i2].counts);
            free(syms); free(extras); free(res_cnt);
        }
        /* Mode F: rANS plane-order, clustered residual histograms */
        uint8_t *ansF=NULL; size_t ansF_len=cg_f?0:(size_t)-1/2; int ansF_k=0;
        if(cg_f) {
            int alpha_res=hyb_alpha_for(9);
            int nctx=g_ctx4?NCTX_MAX:NCTX_ALL;
            ASym *syms=malloc(sizeof(ASym)*(n*NCH+8)); size_t nsym=0;
            Extra *extras=malloc(sizeof(Extra)*(n*NCH+8)); size_t nextra=0;
            int *res_cnt=calloc((size_t)nctx*alpha_res,sizeof(int));
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                int prev_err=0;
                for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                    size_t i=(size_t)y*w+x;
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                        d=(y&&x+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,d,&sign);
                    int res=(pl[i]-med(a,b,c))*sign;
                    int m=res>=0?res*2:-res*2-1;
                    uint32_t ex; int nb;
                    int t=hyb_token(m,&ex,&nb);
                    int ctxe=g_ctx4 ? (ch*NCTX+ctx)*4+err_bucket(prev_err)
                                    : ch*NCTX+ctx;
                    syms[nsym].sym=t; syms[nsym].small=-1;
                    syms[nsym].ctx=ctxe; nsym++;
                    res_cnt[ctxe*alpha_res+t]++;
                    if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                    prev_err=m/2;
                }
            }
            ansF=ans_build_sweep(syms,nsym,res_cnt,nctx,alpha_res,NULL,0,extras,nextra,
                                 NULL,0,&ansF_len,&ansF_k);
            free(syms); free(extras); free(res_cnt);
        }
        hp_prof("modes-AE-B-C-EF");
        { size_t hint=d_best_len;
          if(e.out_len<hint)hint=e.out_len;
          if(!ZSTD_isError(zlen)&&zlen<hint)hint=zlen;
          if(ec.out_len<hint)hint=ec.out_len;
          if(ansE_len<hint)hint=ansE_len;
          if(ansF_len<hint)hint=ansF_len;
          g_g_sweep_hint=hint; }
        size_t ansG_len=0; uint8_t *ansG=NULL;
        /* scout2 GGATE: >1MP G usually loses (flat-ui class wins).
           Cheap scout: iter1 + matchcap64/chain2 full G; run real
           G only if scout already beats other modes (corpus ratio
           separation: winner 0.83, losers >=1.10). Band-sample and
           iter1-only scouts measured garbage/too dear. */
        int scout_ggate=hp_mode('G')&&(hp_scout_gate("GGATE",3)||
            hp_cpugate("GGATE"))&&
            n>1048576&&g_g_sweep_hint&&getenv("HP_GONLY")&&!force_g;
        if(scout_ggate){
            const char *sv[3]={getenv("HP_ITER"),getenv("HP_MATCHCAP"),
                               getenv("HP_CHAIN")};
            char svb[3][16];
            for(int i=0;i<3;i++) snprintf(svb[i],16,"%s",sv[i]?sv[i]:"");
            setenv("HP_ITER","1",1); setenv("HP_MATCHCAP","64",1);
            setenv("HP_CHAIN","2",1);
            size_t sl=0; uint8_t *sp=g_encode(px,w,h,&sl);
            free(sp);
            const char *names[3]={"HP_ITER","HP_MATCHCAP","HP_CHAIN"};
            for(int i=0;i<3;i++)
                if(sv[i]) setenv(names[i],svb[i],1);
                else unsetenv(names[i]);
            fprintf(stderr,"scout2 G cap64=%zu hint=%zu run=%d\n",
                    sl,g_g_sweep_hint,sl<g_g_sweep_hint);
            hp_prof("mode-G-cap64");
            if(sl>=g_g_sweep_hint*(size_t)hp_env_int("HP_CPUGATE_GGATE_PCT",100)/100)
                scout_ggate=2;
        }
        if(hp_mode('G')&&scout_ggate!=2)
            ansG=g_encode(px,w,h,&ansG_len);
        hp_prof("mode-G");
        if(!hp_mode('G')||scout_ggate==2) ansG_len=(size_t)-1/2;
        size_t ansP_len=0; uint8_t *ansP=hp_mode('P')?palette_encode(px,w,h,&ansP_len):NULL;
        hp_prof("mode-P");
        fprintf(stderr,"modes A=%zu B=%zu C=%zu D=%zu(%s) E(ans-tok K=%d)=%zu F(ans-plane K=%d)=%zu G(dp)=%zu P(pal)=%zu\n",
                e.out_len,(size_t)zlen,ec.out_len,d_best_len,d_names[d_best],ansE_k,ansE_len,ansF_k,ansF_len,ansG_len,ansP?ansP_len:0);
        size_t best_len = e.out_len; int which=0;
        if(!ZSTD_isError(zlen) && zlen<best_len){best_len=zlen;which=1;}
        if(ec.out_len<best_len){best_len=ec.out_len;which=2;}
        if(d_best_len<best_len){best_len=d_best_len;which=3;}
        if(ansE_len<best_len){best_len=ansE_len;which=4;}
        if(ansF_len<best_len){best_len=ansF_len;which=5;}
        if(ansG_len<best_len){best_len=ansG_len;which=6;}
        if(ansP&&ansP_len<best_len){best_len=ansP_len;which=7;}
        if(force_d){which=3;best_len=d_best_len;}
        if(force_e){which=4;best_len=ansE_len;}
        if(force_f){which=5;best_len=ansF_len;}
        if(force_g){which=6;best_len=ansG_len;}
        fprintf(stderr,"chosen mode %d size %zu\n",which,best_len+9);
        if(!force_d&&!force_e&&!force_f&&!force_g&&
            (hp_cand("vs")||hp_cand("pal")||hp_cand("flat")||
            hp_cand("flat2")||hp_cand("cjxl")||hp_cand("recomp")||
            hp_cand("photo")||
            vs2_enabled()||casc_enabled()||jcasc_enabled()||cath_enabled()||
            (getenv("HP_GRADFIX")&&atoi(getenv("HP_GRADFIX"))))){
            for(int c=0;c<NCH;c++) free(planes[c]);
            free(litcost); free(head); free(prev); free(events);
            free(rstream);
            uint8_t *cand=NULL; size_t cand_len=0; int cand_hdr3=0,cand_hdr8=0;
            memset(g_host_len,0,sizeof(g_host_len));
            g_cath_best_cfg=-1; g_cj_best_ci=-1; g_flat2_best_var=-1;
            const char *cand_name="";
            size_t vs_cand_len=0, vs2_cand_len=0, flat2_cand_len=0;
            if(hp_cand("vs")){
                size_t len=0; int param=g_tier==0?0:2; /* fast: alpha+footage cfgs */
                uint8_t *p=img3_encode_variant(px,w,h,IMG3_VS,param,&len);
                fprintf(stderr,"cand vs size=%zu\n",p?len+9:0);
                vs_cand_len=p?len:0; hp_prof("cand-vs");
                if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                    cand_len=len; cand_hdr3=9; cand_hdr8=0; cand_name="vs"; } else free(p);
            }
            /* unique-color gate shared by delta-palette + flat */
            int uniq_np=0; PalEnt *probe=NULL;
            if(hp_cand("pal")||hp_cand("flat")||hp_cand("flat2"))
                probe=flat_uniques(px,n,16384,&uniq_np);
            g_flat2_uniq_hint=probe?uniq_np:-1; hp_prof("uniq-probe");
            fprintf(stderr,"cand uniq gate: %s\n",
                    probe?"<=16384":"closed (>16384 or cand off)");
            int scout_palflat=hp_scout_gate("PALFLAT",1)&&hp_cand("flat2");
            if(scout_palflat)
                fprintf(stderr,"scout2 pal/flat skip (flat2 runs)\n");
            if(probe&&hp_cand("pal")&&!scout_palflat){
                size_t len=0;
                uint8_t *p=img3_encode_variant(px,w,h,IMG3_PAL,0,&len);
                fprintf(stderr,"cand pal size=%zu\n",p?len+9:0); hp_prof("cand-pal");
                if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                    cand_len=len; cand_hdr3=9; cand_hdr8=0; cand_name="pal"; } else free(p);
            }
            if(probe&&hp_cand("flat")&&!scout_palflat){
                size_t len=0; int fvar=-1;
                uint8_t *p=flat_encode(px,w,h,&len,&fvar);
                fprintf(stderr,"cand flat size=%zu var%d\n",p?len+9:0,fvar); hp_prof("cand-flat");
                if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                    cand_len=len; cand_hdr3=3; cand_hdr8=2; cand_name="flat"; } else free(p);
            }
            if(hp_cand("flat2")){
                g_flat2_cur_hint=best_len;
                if(cand&&cand_len<g_flat2_cur_hint)
                    g_flat2_cur_hint=cand_len;
                double hit=0; int go=probe!=NULL||flat2_scout(px,w,h,&hit);
                if(go&&!probe&&hp_cpugate("FLAT2")&&
                   !(getenv("HP_CAND")&&strstr(getenv("HP_CAND"),"flat2"))){
                    go=0;
                    fprintf(stderr,"cpugate flat2 skip probe-closed hit=%.3f\n",hit); }
                fprintf(stderr,"cand flat2 scout hit=%.3f go=%d\n",hit,go);
                if(go){
                    size_t len=0; int fvar=-1;
                    uint8_t *p=flat2_encode(px,w,h,&len,&fvar);
                    fprintf(stderr,"cand flat2 size=%zu var%d\n",p?len+9:0,fvar); hp_prof("cand-flat2");
                    flat2_cand_len=p?len:0;
                    if(p){ g_host_len[13]=len; g_flat2_best_var=fvar; }
                    if(p&&fvar>=121){
                        size_t wlen=0;
                        uint8_t *wp=lm_wrap_flat2(p,len,&wlen);
                        free(p); p=wp; len=wlen;
                        if(!cand||len<cand_len){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=23; cand_hdr8=1;
                            cand_name="longmatch-flat2"; } else free(p);
                    }
                    else if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=13; cand_hdr8=0;
                        cand_name="flat2"; } else free(p);
                }
            }
            if(hp_cand("recomp")&&
               !(hp_cpugate("RECOMP")&&!probe&&
                 !(getenv("HP_CAND")&&strstr(getenv("HP_CAND"),"recomp")))&&
               !(hp_scout_gate("RECOMP",1)&&(g_tier==1||probe))&&
               !(hp_scout2()&&g_tier==2&&probe&&uniq_np<=4096)){
                int m=hp_env_int("HP_CJPAL",2);
                /* big gate opens uniq up to 131072; probe only if needed */
                int go=probe!=NULL;
                if(!go&&((m>>1)&1)){
                    int np2=0; PalEnt *pr2=flat_uniques(px,n,131072,&np2);
                    go=pr2!=NULL; free(pr2);
                    fprintf(stderr,"cand recomp big gate: %s\n",go?"open":"closed");
                }
                if(go){
                    size_t len=0;
                    uint8_t *p=img3_encode_pal(px,w,h,&len,m&1,(m>>1)&1);
                    fprintf(stderr,"cand recomp size=%zu\n",p?len+9:0); hp_prof("cand-recomp");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=9; cand_hdr8=0; cand_name="recomp"; }
                    else free(p);
                }
            }
            if(hp_cand("cjxl")&&
               !(hp_scout_gate("CJXL",1)&&g_tier==1&&const_alpha(px,n)<0)){
                int scout=hp_env_int("HP_CJXL_SCOUT",0);
                int gate=(scout==1)||(scout==0&&g_tier==1)||
                         (scout==0&&hp_cpugate("CJXL"));
                double est=0; int go=1;
                if(gate){
                    est=cj_scout_est_bytes(px,w,h);
                    /* cpugate archive: scout est over-reads the cjxl
                       winner class by up to 1.65x (flat-art-1 est
                       592594, actual 359522); 1.02 skipped it (+3608 B
                       vs merge6 archive). Archive threshold 1.70,
                       fast keeps 1.02. */
                    go=est<best_len*((hp_cpugate("CJXL")&&g_tier==0)
                                     ?1.70:1.02);
                    fprintf(stderr,"cand cjxl scout est=%.0f best=%zu go=%d\n",
                            est,best_len+9,go);
                }
                if(go){
                  int ncfg=(g_tier==0&&!getenv("HP_CJXL_PREVMODE"))?2:1;
                  size_t cj_first=0;
                  for(int ci=0;ci<ncfg;ci++){
                    /* cpugate: cfg1 improves cfg0 by <=8.3% corpus;
                       skip when cfg0 cannot flip best_len */
                    if(ci&&hp_cpugate("CJXL")&&cj_first>best_len*110/100){
                        fprintf(stderr,"cpugate cjxl skip cfg1 first=%zu best=%zu\n",
                                cj_first,best_len+9); break; }
                    size_t len=0;
                    uint8_t *p=cj_encode_cfg(px,w,h,63,ci,&len);
                    if(!ci) cj_first=p?len+9:0;
                    fprintf(stderr,"cand cjxl size=%zu\n",p?len+9:0); hp_prof("cand-cjxl");
                    if(p&&(!g_host_len[10]||len<g_host_len[10])){
                        g_host_len[10]=len; g_cj_best_ci=ci; }
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=10; cand_hdr8=0; cand_name="cjxl"; }
                    else free(p);
                  }
                  /* work-hostcost: slow-adapt J trials, gated to
                     J host near/winning; skipped when jlm will run
                     on a J winner (jlm slot covers adapt there) */
                  if(hostcost_enabled()&&g_tier!=2&&g_host_len[10]){
                    size_t cur_hc=cand&&cand_len<best_len?cand_len:best_len;
                    int go_hc=getenv("HP_HOSTCOST_FORCE")||
                        g_host_len[10]<=cur_hc*103/100;
                    if(go_hc&&jlm_enabled()&&cand&&cand_hdr3==10&&
                       !getenv("HP_HOSTCOST_FORCE")) go_hc=0;
                    fprintf(stderr,"cand hostcost cjxl gate host=%zu cur=%zu go=%d\n",
                            g_host_len[10]+9,cur_hc+9,go_hc);
                    if(go_hc){
                        int ads[4],kks[4],na=hostcost_trials(ads,kks);
                        for(int ai=0;ai<na;ai++){
                            g_hc_adapt_ovr=ads[ai]; g_hc_k_ovr=kks[ai];
                            size_t len=0;
                            uint8_t *p=cj_encode_cfg(px,w,h,63,
                                                     g_cj_best_ci,&len);
                            g_hc_adapt_ovr=-1; g_hc_k_ovr=-1;
                            fprintf(stderr,"cand hostcost cjxl adapt%d K%d ci%d size=%zu\n",
                                    ads[ai],kks[ai],g_cj_best_ci,p?len+9:0);
                            hp_prof("cand-hostcost-cjxl");
                            if(p&&len<g_host_len[10]) g_host_len[10]=len;
                            if(p&&(!cand||len<cand_len)){ free(cand);
                                cand=p; cand_len=len; cand_hdr3=10;
                                cand_hdr8=0; cand_name="hostcost-cjxl"; }
                            else free(p);
                        }
                    }
                  }
                }
            }
            if(hp_cand("gctx")){
                size_t limit=best_len;
                if(cand){ size_t adj=flat2_gate_adjust(cand_len,best_len);
                    if(adj<limit) limit=adj; }
                int gatepct=hp_env_int("HP_GCTX_GATE",g_tier==0?2:6);
                int expl=getenv("HP_CAND")&&strstr(getenv("HP_CAND"),"gctx");
                int go=expl||((g_tier!=0||n>524288)&&ansG_len<=limit*2
                              &&ansG_len*100<=limit*(size_t)(100+gatepct));
                if(go&&!expl&&hp_scout_gate("GCTX",1)&&ansG_len>=limit){
                    go=0;
                    fprintf(stderr,"scout2 gctx skip ansG=%zu limit=%zu\n",
                            ansG_len,limit); }
                fprintf(stderr,"cand gctx gate ansG=%zu limit=%zu go=%d\n",
                        ansG_len,limit,go);
                if(go){
                    const char *cfgs=getenv("HP_GCTX_CAND");
                    if(!cfgs) cfgs=const_alpha(px,n)>=0?"2":"4";
                    char buf[96]; snprintf(buf,sizeof(buf),"%s",cfgs);
                    for(char *tok=strtok(buf,",");tok;tok=strtok(NULL,",")){
                        if(tok[0]<'1'||tok[0]>'7') continue;
                        int e2=tok[0]-'0',fold=0,kk=0; const char *q=tok+1;
                        if(*q=='f'){ fold=1; q++; }
                        if(*q) kk=atoi(q);
                        if(e2==g_gctx&&fold==g_gctx_fold&&kk==g_gctx_k)
                            continue;
                        int sv_g=g_gctx,sv_f=g_gctx_fold,sv_k=g_gctx_k,
                            sv_b=g_g_banded;
                        g_gctx=e2; g_gctx_fold=fold; g_gctx_k=kk;
                        g_g_banded=0;
                        size_t len=0;
                        uint8_t *p=g_encode(px,w,h,&len);
                        int banded=g_g_banded;
                        g_gctx=sv_g; g_gctx_fold=sv_f; g_gctx_k=sv_k;
                        g_g_banded=sv_b;
                        fprintf(stderr,"cand gctx cfg=%s size=%zu\n",
                                tok,p?len+9:0); hp_prof("cand-gctx");
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=0;
                            cand_hdr8=2|(banded<<2); cand_name="gctx";
                        } else free(p);
                    }
                }
            }
            free(probe);
            { size_t adj=cand?flat2_gate_adjust(cand_len,best_len):best_len;
              g_vs2_best_hint=adj<best_len?adj:best_len; }
            if(vs2_enabled()&&(getenv("HP_VS2_NOGATE")||
               (ansG_len<(hp_cpugate("VS2")?best_len*102/100:best_len*11/10)&&best_len*16>=n&&best_len<=2*n&&(g_tier==0||n<=1048576)))){
                size_t len=0;
                uint8_t *p=vs2_encode(px,w,h,&len);
                fprintf(stderr,"cand vs2 size=%zu\n",p?len+9:0); hp_prof("cand-vs2");
                vs2_cand_len=p?len:0;
                if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                    cand_len=len; cand_hdr3=11; cand_hdr8=0; cand_name="vs2"; }
                else free(p);
            }
            if(casc_enabled()&&g_tier!=2){
                int gate_pct=hp_env_int("HP_CASC_GATE",25);
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=getenv("HP_CASC_NOGATE")!=NULL||
                       (!vs_cand_len&&!vs2_cand_len)||
                       (vs_cand_len&&vs_cand_len<=best_len*(100+gate_pct)/100)||
                       (vs2_cand_len&&vs2_cand_len<=best_len*(100+gate_pct)/100);
                /* scout: flat2 already winning -> cascade lost every
                   such trial on bench corpus (9/9 fast); skip */
                if(go&&hp_scout_gate("FLAT2WIN",1)&&cand&&
                   cand_hdr3==13&&flat2_cand_len&&
                   flat2_cand_len<=best_len&&
                   !(const_alpha(px,n)<0&&vs_cand_len&&
                     vs_cand_len<=flat2_cand_len*11/10)&&
                   !(vs2_cand_len&&
                     vs2_cand_len<=flat2_cand_len*105/100)){
                    go=0;
                    fprintf(stderr,"scout2 casc family skip flat2-win flat2=%zu vs=%zu\n",
                            flat2_cand_len,vs_cand_len); }
                { int dp_active=
                      !(getenv("HP_FLATDP_OFF")&&
                        atoi(getenv("HP_FLATDP_OFF")))&&
                      ((getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))||
                       (getenv("HP_FLATDP")&&atoi(getenv("HP_FLATDP"))));
                  if(go&&!getenv("HP_CASC_NOGATE")&&g_flat2_gate_len&&
                     (!dp_active
                      ? (flat2_cand_len&&flat2_cand_len<=cur_best)
                      : (cand&&cand_hdr3==13&&
                         g_flat2_gate_len<=cand_len&&
                         g_flat2_gate_len<=best_len))) go=0; }
                /* host scout: J host when VS2 winning or alpha const
                   (cathedral/photo-phone/art13 J; alpha frames D --
                   vs2-gated + varying alpha). Bench-verified. */
                if(const_alpha(px,n)>=0) g_casc_host_hint=1;
                else if(cand&&cand_hdr3==13&&
                        g_flat2_gate_len>cand_len&&
                        vs2_cand_len>cand_len&&
                        vs2_cand_len<=g_flat2_gate_len&&
                        vs2_cand_len<=best_len)
                    g_casc_host_hint=-1; /* both hosts, see above */
                else g_casc_host_hint=
                    (vs2_cand_len&&vs2_cand_len<=cur_best)?1:0;
                fprintf(stderr,"cand casc gate vs=%zu vs2=%zu flat2=%zu best=%zu cur=%zu pct=%d go=%d\n",
                        vs_cand_len?vs_cand_len+9:0,
                        vs2_cand_len?vs2_cand_len+9:0,
                        flat2_cand_len?flat2_cand_len+9:0,best_len+9,
                        cur_best+9,gate_pct,go);
                if(go){
                    int tg_replace=tilegate_enabled()&&
                        getenv("HP_TG_REPLACE")&&atoi(getenv("HP_TG_REPLACE"));
                    g_jcasc_casc_len=0;
                    /* scout2: tilegate first + skip plain cascade
                       (never family-best when tilegate+cascgctx/jcasc
                       run, corpus; jcasc gated on tg length).
                       Merge5: reorder only when scout gate is on, so
                       scout-off tournament order/ties = merge4 exact. */
                    int scout_cascskip=hp_scout_gate("CASCSKIP",1)&&
                        tilegate_enabled()&&!tg_replace;
                    if(scout_cascskip){
                    if(tilegate_enabled()){
                        g_tg_flat2_len=flat2_cand_len;
                        g_tg_cur_best=cur_best;
                        size_t len=0;
                        uint8_t *p=tilegate_encode(px,w,h,&len);
                        fprintf(stderr,"cand tilegate size=%zu\n",p?len+9:0); hp_prof("cand-tilegate");
                        g_jcasc_casc_len=p?len:0;
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=16; cand_hdr8=32;
                            cand_name="tilegate"; }
                        else free(p);
                    }
                    } else {
                    if(!tg_replace){
                        size_t len=0;
                        uint8_t *p=cascade_encode(px,w,h,&len);
                        g_jcasc_casc_len=p?len:0;
                        fprintf(stderr,"cand casc size=%zu\n",p?len+9:0); hp_prof("cand-casc");
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=12; cand_hdr8=0;
                            cand_name="casc"; }
                        else free(p);
                    }
                    if(tilegate_enabled()){
                        g_tg_flat2_len=flat2_cand_len;
                        g_tg_cur_best=cur_best;
                        size_t len=0;
                        uint8_t *p=tilegate_encode(px,w,h,&len);
                        fprintf(stderr,"cand tilegate size=%zu\n",p?len+9:0); hp_prof("cand-tilegate");
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=16; cand_hdr8=32;
                            cand_name="tilegate"; }
                        else free(p);
                    }
                    }
                }
                /* cascgctx: D-host gctx trials. Scout: D host hint
                   only (alpha frames). Cascade-J-winning items
                   (alpha-photo/cathedral) measured D+gctx trials
                   losing by 25-38% -- pure CPU waste, gated out;
                   HP_CASCGCTX_NOGATE forces. Never-worse:
                   appended after cascade, min wins. */
                g_cpugate_cur=cand&&cand_len<best_len?cand_len:best_len;
                if(cascgctx_enabled()&&go&&
                   (getenv("HP_CASCGCTX_NOGATE")||
                    g_casc_host_hint<=0)&&
                   !(hp_scout_gate("CASCGCTXGATE",1)&&
                     !getenv("HP_CASCGCTX_NOGATE")&&g_jcasc_casc_len&&
                     g_jcasc_casc_len>
                       (cand&&cand_len<best_len?cand_len:best_len)*1025/1000)){
                    size_t len=0;
                    uint8_t *p=cascade_gctx_encode(px,w,h,&len);
                    fprintf(stderr,"cand cascgctx size=%zu\n",
                            p?len+9:0); hp_prof("cand-cascgctx");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=15; cand_hdr8=0;
                        cand_name="cascgctx"; }
                    else free(p);
                }
                /* alpha2: hdr20 host-retune trials, same scout gate
                   as cascgctx (D hint). Appended, min wins:
                   never-worse vs merge4 by construction. */
                g_cpugate_cur=cand&&cand_len<best_len?cand_len:best_len;
                if(alpha2_enabled()&&go&&
                   (getenv("HP_CASCGCTX_NOGATE")||
                    g_casc_host_hint<=0)){
                    size_t len=0;
                    uint8_t *p=alpha2_encode(px,w,h,&len);
                    fprintf(stderr,"cand alpha2 size=%zu\n",
                            p?len+9:0); hp_prof("cand-alpha2");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=20; cand_hdr8=1; /* guard: merge4 decoder reads stored, short -> rc1 (else unknown-hdr fallthrough can crash) */
                        cand_name="alpha2"; }
                    else free(p);
                }
            }
            if(jcasc_enabled()&&g_tier!=2){
                /* gate (bench-verified): J-host scout hint AND the
                   cascade trial itself within HP_JCASC_GATE% (2) of
                   current best. Alpha frames (D hint) and photo/
                   footage (cascade trial +5..9%) skip: jcasc lost
                   every such isolation. HP_JCASC_NOGATE overrides. */
                int gate_pct=hp_env_int("HP_JCASC_GATE",2);
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                size_t casc_len=g_jcasc_casc_len;
                int go=getenv("HP_JCASC_NOGATE")!=NULL||
                       (g_casc_host_hint!=0&&casc_len&&
                        casc_len<=cur_best*(100+gate_pct)/100);
                if(go&&hp_scout_gate("JCASCGATE",1)&&
                   !getenv("HP_JCASC_NOGATE")&&
                   !vs2_cand_len){
                    go=0;
                    fprintf(stderr,"scout2 jcasc skip vs2=%zu cur=%zu\n",
                            vs2_cand_len,cur_best); }
                /* cpugate: jcasc never beats cath on corpus; skip
                   jcasc when the cath gate will open anyway */
                if(go&&hp_cpugate("JCASC")&&!getenv("HP_JCASC_NOGATE")&&
                   cath_enabled()&&g_casc_host_hint!=0&&casc_len&&
                   casc_len<=cur_best*108/100){
                    go=0;
                    fprintf(stderr,"cpugate jcasc skip cath-runs casc=%zu cur=%zu\n",
                            casc_len+9,cur_best+9); }
                fprintf(stderr,"cand jcasc gate vs=%zu vs2=%zu casc=%zu flat2=%zu best=%zu cur=%zu go=%d\n",
                        vs_cand_len?vs_cand_len+9:0,
                        vs2_cand_len?vs2_cand_len+9:0,
                        casc_len?casc_len+9:0,
                        flat2_cand_len?flat2_cand_len+9:0,
                        best_len+9,cur_best+9,go);
                if(go){
                    /* {prevmode, mask_ovr, xf_ovr, hyst_ovr,
                        key,setmax,casc_adapt,asplit,warm,xfsplit,
                        escstats} */
                    static const int jtrials[][11]={
                        /* cathedral: maxerr+prev, warm1 floor16 */
                        {1,6,1,-1, 2,64,4,0,1,1, 0},
                        /* alpha-photo: grad729-only contexts, warm2 */
                        {0,0,1,-1, 2,64,4,0,2,1, 0},
                        /* archive middle: maxerr+prev, warm2 */
                        {1,6,1,-1, 2,64,4,0,2,1, 0},
                    };
                    int ntr=g_tier==0?3:2;
                    if(hp_scout_gate("JCASC1",1)) ntr=1;
                    if(getenv("HP_JCASC_TRIALS"))
                        ntr=atoi(getenv("HP_JCASC_TRIALS"));
                    if(ntr<0)ntr=0;
                    if(ntr>(int)(sizeof(jtrials)/sizeof(jtrials[0])))
                        ntr=sizeof(jtrials)/sizeof(jtrials[0]);
                    for(int ti=0;ti<ntr;ti++){
                        const int *t=jtrials[ti];
                        int casc[6]={t[4],t[5],t[6],t[7],t[8],t[9]};
                        size_t len=0;
                        uint8_t *p=jcasc_encode_cfg(px,w,h,63,t[0],
                            casc,t[1],t[2],t[3],t[10],&len);
                        fprintf(stderr,"cand jcasc trial%d prev%d mask%d xf%d hyst%d key%d adapt%d asplit%d warm%d xfs%d size=%zu\n",
                                ti,t[0],t[1],t[2],t[3],t[4],t[6],t[7],
                                t[8],t[9],p?len+9:0); hp_prof("cand-jcasc-trial");
                        if(p&&(!cand||len<cand_len)){ free(cand);
                            cand=p; cand_len=len; cand_hdr3=14;
                            cand_hdr8=0; cand_name="jcasc"; }
                        else free(p);
                    }
                }
            }
            if(cath_enabled()&&g_tier!=2){
                /* spatial/joint cascade (work-cathfm4): gate like
                   jcasc (J-host scout + cascade trial close);
                   HP_CATH_NOGATE overrides, HP_CATH_GATE pct. */
                int gate_pct=hp_env_int("HP_CATH_GATE",8);
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                size_t casc_len=g_jcasc_casc_len;
                int go=getenv("HP_CATH_NOGATE")!=NULL||
                       (g_casc_host_hint!=0&&casc_len&&
                        casc_len<=cur_best*(100+gate_pct)/100);
                fprintf(stderr,"cand cath gate casc=%zu cur=%zu go=%d\n",
                        casc_len?casc_len+9:0,cur_best+9,go);
                if(go){
                    /* {joint_mask,setmax,spatial_mask,spatial_setmax,
                        casc_adapt,warm,host_adapt,prevmode,flags,key,
                        joint_adapt,flags2}; joint bits WN=1,N=2,W=4,
                        NE=8,NW=16,(N,NE)=32,(W,NW)=64,NN=128 */
                    static const CathCfg ctrials[]={
                        {14,32,0,16,3,1,4,1,1,4,4,0},  /* N+W+NE */
                        {71,32,0,16,3,1,4,1,1,4,4,0},  /* WN+N+W+(W,NW) */
                        {135,32,0,16,3,1,4,1,1,4,4,0}, /* WN+N+W+NN */
                    };
                    int ntr=g_tier==0?3:2;
                    if(getenv("HP_CATH_TRIALS"))
                        ntr=atoi(getenv("HP_CATH_TRIALS"));
                    if(ntr<0)ntr=0;
                    if(ntr>(int)(sizeof(ctrials)/sizeof(ctrials[0])))
                        ntr=sizeof(ctrials)/sizeof(ctrials[0]);
                    size_t cath_best=0;
                    for(int ti=0;ti<ntr;ti++){
                        /* cpugate sequential: trial1 improves trial0
                           <=1.6% corpus, trial2 <=0.45%; skip a trial
                           that cannot flip cur_best */
                        if(ti==1&&hp_cpugate("CATH")&&cath_best&&
                           cath_best>cur_best*103/100){
                            fprintf(stderr,"cpugate cath skip trial1 best=%zu cur=%zu\n",
                                    cath_best+9,cur_best+9); continue; }
                        if(ti==2&&hp_cpugate("CATH")&&cath_best&&
                           cath_best>cur_best*1006/1000){
                            fprintf(stderr,"cpugate cath skip trial2 best=%zu cur=%zu\n",
                                    cath_best+9,cur_best+9); continue; }
                        size_t len=0;
                        uint8_t *p=cath_encode_cfg(px,w,h,
                                                   &ctrials[ti],&len);
                        if(p&&(!cath_best||len<cath_best)) cath_best=len;
                        fprintf(stderr,"cand cath trial%d size=%zu\n",
                                ti,p?len+9:0); hp_prof("cand-cath-trial");
                        if(p&&(!g_host_len[19]||len<g_host_len[19])){
                            g_host_len[19]=len; g_cath_best_cfg=ti; }
                        if(p&&(!cand||len<cand_len)){ free(cand);
                            cand=p; cand_len=len; cand_hdr3=19;
                            cand_hdr8=32; cand_name="cath"; }
                        else free(p);
                    }
                }
            }
            if(hp_cand("photo")&&g_tier!=2&&
               (!getenv("HP_PHOTO")||atoi(getenv("HP_PHOTO")))&&
               ((getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))||
                (getenv("HP_PHOTO")&&atoi(getenv("HP_PHOTO")))||
                (getenv("HP_CAND")&&strstr(getenv("HP_CAND"),"photo")))){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                /* gate: fitted predictor only pays on photo-class
                   content (best > 0.25 B/px archive, 0.5 fast);
                   HP_PHOTO_NOGATE overrides */
                int go=getenv("HP_PHOTO_NOGATE")!=NULL||
                       cur_best*(g_tier==0?4:2)>n;
                if(go&&hp_budget_exceeded("photo",0.45)) go=0;
                fprintf(stderr,"cand photo gate cur=%zu n=%zu go=%d\n",
                        cur_best+9,n,go);
                if(go&&hp_scout_gate("PHOTOSAMPLE",1)&&
                   !getenv("HP_PHOTO_NOGATE")){
                    double est=hp_photo_sample_bpp(px,w,h,
                                                   const_alpha(px,n));
                    double cur_bpp=(double)cur_best/n;
                    double f=hp_env_int("HP_SCOUT2_PHOTOSAMPLE_F",
                                        hp_cpugate("PHOTO")?135:190)/100.0;
                    fprintf(stderr,"scout2 photo sample est_bpp=%.3f cur_bpp=%.3f ratio=%.3f f=%.2f\n",
                            est,cur_bpp,est/cur_bpp,f);
                    hp_prof("photo-sample");
                    if(est>cur_bpp*f) go=0;
                }
                if(go){
                    g_photo_cur_best=cur_best;
                    size_t len=0;
                    uint8_t *p=ph_encode(px,w,h,&len);
                    fprintf(stderr,"cand photo size=%zu\n",p?len+9:0); hp_prof("cand-photo");
                    if(p) g_host_len[17]=len;
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=17; cand_hdr8=0;
                        cand_name="photo"; }
                    else free(p);
                }
            }
            if(fp_enabled()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                /* same B/px gate as photo (fitted fit cost);
                   HP_FP_NOGATE overrides */
                int go=getenv("HP_FP_NOGATE")!=NULL||
                       (hp_cpugate("FITPRED")?cur_best*4>n*3
                                             :cur_best*(g_tier==0?4:2)>n);
                /* merge5 scout gate: fitpred win class is varying-
                   alpha palette-ish RGB; const-alpha measured never
                   wins (footage/photo/cathedral). HP_FP_NOGATE
                   overrides. Skipping a new trial cannot regress
                   vs merge4 (its candidates remain). */
                if(go&&!getenv("HP_FP_NOGATE")&&const_alpha(px,n)>=0){
                    go=0;
                    fprintf(stderr,"scout2 fitpred skip const-alpha\n"); }
                fprintf(stderr,"cand fitpred gate cur=%zu n=%zu go=%d\n",
                        cur_best+9,n,go);
                if(go){
                    size_t len=0;
                    uint8_t *p=fp_encode(px,w,h,&len);
                    fprintf(stderr,"cand fitpred size=%zu\n",p?len+9:0); hp_prof("cand-fitpred");
                    if(p) g_host_len[18]=len;
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=18; cand_hdr8=0;
                        cand_name="fitpred"; }
                    else free(p);
                }
            }
            if(mix_enabled()&&g_tier!=2){
                /* PAQ-style context mixing in G literal path
                   (work-mixg, hdr21): last candidate, min wins,
                   never-worse vs merge5 by construction when
                   HP_MIXG=1 added to the merge5 env. Gate: literal-
                   heavy content only (best > 1/16 B/px); flat/tiny
                   already won by palette/flat2. HP_MIXG_NOGATE. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                /* cpugate: mixg winners ansG/cur<=1.089, near-miss
                   <=1.103, dropped losers >=1.146 corpus; 35->12 */
                int gate_pct=hp_env_int("HP_MIXG_GATE",
                                        hp_cpugate("MIXG")?12:35);
                g_cpugate_cur=cur_best;
                int go=getenv("HP_MIXG_NOGATE")!=NULL||
                       (cur_best*64>n&&cur_best*2<=n*3&&
                        n<=(hp_tier_env()==0?16000000:4000000)&&
                        ansG_len<=(size_t)-1/4&&
                        ansG_len<=cur_best*(100+gate_pct)/100);
                if(go&&hp_budget_exceeded("mixg",0.45)) go=0;
                fprintf(stderr,"cand mixg gate cur=%zu n=%zu go=%d\n",
                        cur_best+9,n,go);
                if(go){
                    size_t len=0;
                    uint8_t *p=mix_encode(px,w,h,&len);
                    fprintf(stderr,"cand mixg size=%zu\n",p?len+9:0);
                    hp_prof("cand-mixg");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=21; cand_hdr8=1;
                        cand_name="mixg"; }
                    else free(p);
                }
            }
            if(getenv("HP_KODAK3")&&atoi(getenv("HP_KODAK3"))&&g_tier!=2){
                /* kodak3 (hdr27): extra mixg trial with property
                   models / WP / regime-adapter ext bits; min wins,
                   never-worse. Spend gate: mixg ran and is within
                   2% of cur best (else ext gain cannot flip). */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                g_cpugate_cur=cur_best;
                int go=g_mix_len&&n>=65536&&
                       g_mix_len<=cur_best*102/100&&
                       !hp_budget_exceeded("kodak3",0.45);
                fprintf(stderr,"cand kodak3 gate cur=%zu mixg=%zu go=%d\n",
                        cur_best+9,g_mix_len?g_mix_len+9:0,go);
                if(go){
                    size_t len=0;
                    int sv_xf=g_mix_best_xf; size_t sv_ml=g_mix_len;
                    int sv_bf=g_mix_best_flags,sv_nt=g_mix_ntrial;
                    int sv_tx[4],sv_tf[4]; size_t sv_tl[4];
                    memcpy(sv_tx,g_mix_trial_xf,sizeof(sv_tx));
                    memcpy(sv_tf,g_mix_trial_flags,sizeof(sv_tf));
                    memcpy(sv_tl,g_mix_trial_len,sizeof(sv_tl));
                    uint8_t *p=k3_encode(px,w,h,&len);
                    g_mix_best_xf=sv_xf; g_mix_len=sv_ml;
                    g_mix_best_flags=sv_bf; g_mix_ntrial=sv_nt;
                    memcpy(g_mix_trial_xf,sv_tx,sizeof(sv_tx));
                    memcpy(g_mix_trial_flags,sv_tf,sizeof(sv_tf));
                    memcpy(g_mix_trial_len,sv_tl,sizeof(sv_tl));
                    fprintf(stderr,"cand kodak3 size=%zu\n",p?len+9:0);
                    hp_prof("cand-kodak3");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=g_k3_hdr3; cand_hdr8=1;
                        cand_name=g_k3_hdr3==28?"pattern-ctx":"kodak3"; }
                    else free(p);
                }
            }
            if(getenv("HP_PATTERN_BASIS")&&atoi(getenv("HP_PATTERN_BASIS"))&&g_tier==0){
                /* pattern basis (hdr29): mixg host + per-tile fitted
                   classes / directional preds; min wins, never-worse
                   vs merge8. Spend gate: mixg ran and is within
                   HP_PB_GATEPCT of cur best. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gate_pct=hp_env_int("HP_PB_GATEPCT",2);
                g_cpugate_cur=cur_best;
                int go=(getenv("HP_PB_FORCE")!=NULL||
                       (g_mix_len&&n>=65536&&n<=4194304&&
                        cur_best*4>=n&&
                        g_mix_len<=cur_best*(100+gate_pct)/100))&&
                       !hp_budget_exceeded("pattern",0.45);
                fprintf(stderr,"cand pattern-basis gate cur=%zu mixg=%zu go=%d\n",
                        cur_best+9,g_mix_len?g_mix_len+9:0,go);
                if(go){
                    size_t len=0;
                    int sv_xf=g_mix_best_xf; size_t sv_ml=g_mix_len;
                    int sv_bf=g_mix_best_flags,sv_nt=g_mix_ntrial;
                    int sv_le=g_mix_last_ext,sv_k3h=g_k3_hdr3;
                    int sv_tx[4],sv_tf[4]; size_t sv_tl[4];
                    memcpy(sv_tx,g_mix_trial_xf,sizeof(sv_tx));
                    memcpy(sv_tf,g_mix_trial_flags,sizeof(sv_tf));
                    memcpy(sv_tl,g_mix_trial_len,sizeof(sv_tl));
                    uint8_t *p=pb_encode(px,w,h,&len);
                    g_mix_best_xf=sv_xf; g_mix_len=sv_ml;
                    g_mix_best_flags=sv_bf; g_mix_ntrial=sv_nt;
                    g_mix_last_ext=sv_le; g_k3_hdr3=sv_k3h;
                    memcpy(g_mix_trial_xf,sv_tx,sizeof(sv_tx));
                    memcpy(g_mix_trial_flags,sv_tf,sizeof(sv_tf));
                    memcpy(g_mix_trial_len,sv_tl,sizeof(sv_tl));
                    fprintf(stderr,"cand pattern-basis size=%zu\n",p?len+9:0);
                    hp_prof("cand-pattern");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=29; cand_hdr8=1;
                        cand_name="pattern-basis"; }
                    else free(p);
                }
            }
            if(lm_enabled()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gate_pct=hp_env_int("HP_LM_GATE",35);
                int go=getenv("HP_LM_NOGATE")!=NULL||
                       (cur_best*64>n&&cur_best*8<=n*5&&
                        n<=(hp_tier_env()==0?16000000:4000000)&&
                        ansG_len<=(size_t)-1/4&&
                        ansG_len<=cur_best*(100+gate_pct)/100);
                if(go&&hp_budget_exceeded("longmatch",0.45)) go=0;
                fprintf(stderr,"cand longmatch gate cur=%zu n=%zu go=%d\n",
                        cur_best+9,n,go);
                if(go){
                    size_t len=0;
                    uint8_t *p=lm_encode(px,w,h,&len);
                    fprintf(stderr,"cand longmatch size=%zu\n",p?len+9:0);
                    hp_prof("cand-longmatch");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=23; cand_hdr8=1;
                        cand_name="longmatch"; }
                    else free(p);
                }
            }
            if(hp_search()&&g_tier!=2&&hp_cpugate("SEARCH")&&
               mix_enabled()&&!getenv("HP_SEARCH")&&
               !getenv("HP_SEARCH_FORCE"))
                fprintf(stderr,"cpugate search skip mixg-on\n");
            else if(hp_search()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                size_t slen=0;
                uint8_t *sp=search_deep(px,w,h,cur_best,ansG_len,&slen);
                hp_prof("cand-search");
                if(sp&&(!cand||slen<cand_len||getenv("HP_SEARCH_FORCE"))){ free(cand); cand=sp;
                    cand_len=slen; cand_hdr3=0; cand_hdr8=2;
                    cand_name="search"; } else free(sp);
            }
            if(getenv("HP_ESCMIX")&&atoi(getenv("HP_ESCMIX"))&&g_tier!=2){
                /* escmix (work-esc-mix, hdr22): re-run winning host
                   cfg/var with mixer entropy coder; min wins,
                   never-worse vs merge6 winner by construction. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int winner=cand&&cand_len<best_len?cand_hdr3:-1;
                int go=getenv("HP_ESCMIX_FORCE")!=NULL||
                       (cur_best*64>n&&cur_best*2<=n*3);
                const char *he=getenv("HP_ESCMIX_HOSTS");
                int want_flat2,want_cj,want_cath,want_photo,want_fp,want_tg;
                if(he){
                    want_flat2=strstr(he,"flat2")!=NULL;
                    want_cj=strstr(he,"cjxl")!=NULL;
                    want_cath=strstr(he,"cath")!=NULL;
                    want_photo=strstr(he,"photo")!=NULL;
                    want_fp=strstr(he,"fitpred")!=NULL;
                    want_tg=strstr(he,"tilegate")!=NULL;
                } else {
                    int flatclass=winner==10||winner==13||winner==14||
                                  winner==15||winner==16||winner==19||
                                  winner==21;
                    /* cath bitmix measured kill vs exact-ctx host
                       (helix/mirror/screenshot); tilegate bitmix
                       +22,735 and cjxl bitmix +4,977 on flat-art-1
                       fast (sweep9) also kills: tg off by default,
                       cj only when it is the winner (archive
                       flat-art-1). Extra-only symbol gain measured
                       ~0.1% of host, so a flat2 host >0.3% behind
                       cur_best cannot win: skip its re-run.
                       Env HP_ESCMIX_HOSTS overrides all. */
                    want_cath=0; (void)flatclass;
                    want_flat2=winner==13||(g_host_len[13]&&
                               g_host_len[13]<=cur_best*1003/1000);
                    want_cj=winner==10;
                    want_photo=winner==17;
                    want_fp=winner==18;
                    want_tg=0;
                }
                /* merge7: esc host13 cannot decode an lm flat2 var
                   (per-pixel MTF / rect patches live in hdr23) */
                if(g_flat2_best_var>=121) want_flat2=0;
                fprintf(stderr,"cand escmix gate cur=%zu winner=%d go=%d "
                        "hosts flat2=%d cjxl=%d cath=%d photo=%d fitpred=%d\n",
                        cur_best+9,winner,go,want_flat2,want_cj,want_cath,
                        want_photo,want_fp);
                (void)want_tg;
                if(go&&hp_budget_exceeded("escmix",0.45)) go=0;
                if(go&&(want_flat2||want_cj||want_cath||want_photo||want_fp||want_tg)){
                    int full=getenv("HP_ESCMIX_FULL")&&
                             atoi(getenv("HP_ESCMIX_FULL"));
                    g_esc_profile=getenv("HP_ESC_PROFILE")?
                        atoi(getenv("HP_ESC_PROFILE")):59;
                    g_esc_on=1;
                    /* cath: bit mixer over esc/tree/residual bits */
                    if(want_cath){
                        static const CathCfg ct[]={
                            {14,32,0,16,3,1,4,1,1,4,4,0},
                            {71,32,0,16,3,1,4,1,1,4,4,0},
                            {135,32,0,16,3,1,4,1,1,4,4,0}};
                        int ntr=full?(g_tier==0?3:2):1;
                        for(int ti=0;ti<ntr;ti++){
                            const CathCfg *cc=&ct[full?ti:
                                (g_cath_best_cfg>=0?g_cath_best_cfg:0)];
                            size_t len=0;
                            esc_bases_clear();
                            uint8_t *p=cath_encode_cfg(px,w,h,cc,&len);
                            fprintf(stderr,"cand escmix cath cfg%d size=%zu\n",
                                    full?ti:g_cath_best_cfg,p?len+10:0);
                            if(p&&(!cand||len+2<cand_len)){
                                uint8_t *wp=malloc(len+2); wp[0]=19; wp[1]=(uint8_t)g_esc_profile;
                                memcpy(wp+2,p,len); free(p); free(cand);
                                cand=wp; cand_len=len+2; cand_hdr3=22;
                                cand_hdr8=1; cand_name="escmix-cath";
                            } else free(p);
                        }
                    }
                    /* cjxl Mode-J: bit mixer */
                    if(want_cj){
                        int nci=full?(g_tier==0?2:1):1;
                        for(int ci=0;ci<nci;ci++){
                            int use_ci=full?ci:
                                (g_cj_best_ci>=0?g_cj_best_ci:0);
                            size_t len=0;
                            esc_bases_clear();
                            uint8_t *p=cj_encode_cfg(px,w,h,63,use_ci,&len);
                            fprintf(stderr,"cand escmix cjxl ci%d size=%zu\n",
                                    use_ci,p?len+10:0);
                            if(p&&(!cand||len+2<cand_len)){
                                uint8_t *wp=malloc(len+2); wp[0]=10; wp[1]=(uint8_t)g_esc_profile;
                                memcpy(wp+2,p,len); free(p); free(cand);
                                cand=wp; cand_len=len+2; cand_hdr3=22;
                                cand_hdr8=1; cand_name="escmix-cjxl";
                            } else free(p);
                        }
                    }
                    /* flat2: symbol mixer over token/escape syms */
                    if(want_flat2){
                        size_t len=0; int fvar=-1; uint8_t *p;
                        esc_bases_clear();
                        if(full||g_flat2_best_var<0)
                            p=flat2_encode(px,w,h,&len,&fvar);
                        else { fvar=g_flat2_best_var;
                               p=flat2_encode_var(px,w,h,fvar,&len); }
                        if(p&&fvar>=121){ free(p); p=NULL; }
                        fprintf(stderr,"cand escmix flat2 var%d size=%zu\n",
                                fvar,p?len+10:0);
                        if(p&&(!cand||len+2<cand_len)){
                            uint8_t *wp=malloc(len+2); wp[0]=13; wp[1]=(uint8_t)g_esc_profile;
                            memcpy(wp+2,p,len); free(p); free(cand);
                            cand=wp; cand_len=len+2; cand_hdr3=22;
                            cand_hdr8=1; cand_name="escmix-flat2";
                        } else free(p);
                    }
                    /* photo: symbol mixer over residuals */
                    if(want_photo){
                        size_t len=0;
                        esc_bases_clear();
                        uint8_t *p=ph_encode(px,w,h,&len);
                        fprintf(stderr,"cand escmix photo size=%zu\n",
                                p?len+10:0);
                        if(p&&(!cand||len+2<cand_len)){
                            uint8_t *wp=malloc(len+2); wp[0]=17; wp[1]=(uint8_t)g_esc_profile;
                            memcpy(wp+2,p,len); free(p); free(cand);
                            cand=wp; cand_len=len+2; cand_hdr3=22;
                            cand_hdr8=1; cand_name="escmix-photo";
                        } else free(p);
                    }
                    /* fitpred: bit mixer esc bits + symbol mixer
                       escape residuals */
                    if(want_fp){
                        size_t len=0;
                        esc_bases_clear();
                        uint8_t *p=fp_encode(px,w,h,&len);
                        fprintf(stderr,"cand escmix fitpred size=%zu\n",
                                p?len+10:0);
                        if(p&&(!cand||len+2<cand_len)){
                            uint8_t *wp=malloc(len+2); wp[0]=18; wp[1]=(uint8_t)g_esc_profile;
                            memcpy(wp+2,p,len); free(p); free(cand);
                            cand=wp; cand_len=len+2; cand_hdr3=22;
                            cand_hdr8=1; cand_name="escmix-fitpred";
                        } else free(p);
                    }
                    /* tilegate: bit mixer over per-tile cascade */
                    if(want_tg){
                        size_t len=0;
                        esc_bases_clear();
                        uint8_t *p=tilegate_encode(px,w,h,&len);
                        fprintf(stderr,"cand escmix tilegate size=%zu\n",
                                p?len+10:0);
                        if(p&&(!cand||len+2<cand_len)){
                            uint8_t *wp=malloc(len+2); wp[0]=16; wp[1]=(uint8_t)g_esc_profile;
                            memcpy(wp+2,p,len); free(p); free(cand);
                            cand=wp; cand_len=len+2; cand_hdr3=22;
                            cand_hdr8=1; cand_name="escmix-tilegate";
                        } else free(p);
                    }
                    g_esc_on=0;
                    hp_prof("cand-escmix");
                }
            }
            if(holes_enabled()&&g_tier!=2){
                /* holes (work-holes, hdr26): delta/mirror/shear
                   rect-copy patches + mismatch holes in flat2 DP
                   host var125; min-selection, never-worse. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                double hit=0; flat2_scout(px,w,h,&hit);
                int hitmin=hp_env_int("HP_HOLES_HIT",40);
                /* host is flat2 var125: measured gain over flat2
                   host <=~1%, so skip when flat2 host is >12%
                   behind cur_best; unknown host (scout closed)
                   only for small high-hit items (helix class) */
                int go=(getenv("HP_HOLES_FORCE")!=NULL||
                        (cur_best*64>n&&
                         (g_host_len[13]
                            ? g_host_len[13]<=cur_best*112/100
                            : (hit*100>=hitmin&&n<=1048576))))&&
                       n<=(hp_tier_env()==0?16000000:4000000)&&
                       w<=32767&&h<=65535;
                fprintf(stderr,"cand holes gate cur=%zu n=%zu hit=%.3f go=%d\n",
                        cur_best+9,n,hit,go);
                if(go){
                    int sv_lm=g_lm; g_lm=1;
                    free(g_lm_patch_blob); g_lm_patch_blob=NULL;
                    g_lm_patch_blob_len=0;
                    size_t len=0;
                    uint8_t *p=flat2_encode_var(px,w,h,125,&len);
                    uint8_t *blob=g_lm_patch_blob;
                    size_t blob_len=g_lm_patch_blob_len;
                    g_lm_patch_blob=NULL; g_lm_patch_blob_len=0;
                    g_lm=sv_lm;
                    size_t wlen=0; uint8_t *wp=NULL;
                    if(p) wp=holes_wrap_flat2(p,len,blob,blob_len,&wlen);
                    fprintf(stderr,"cand holes size=%zu\n",wp?wlen+9:0);
                    hp_prof("cand-holes");
                    free(p); free(blob);
                    if(wp&&(!cand||wlen<cand_len)){
                        free(cand); cand=wp; cand_len=wlen;
                        cand_hdr3=26; cand_hdr8=1; cand_name="holes";
                    } else free(wp);
                }
            }
            if(getenv("HP_PIXBIT")&&atoi(getenv("HP_PIXBIT"))&&g_tier!=2){
                /* pixbit (work-pixbit, hdr25): candidate-copy bits +
                   MTF + literal bits, one mixer. Min wins vs merge7
                   winner => never-worse. Gate: winner <=6bpp archive
                   / <=4bpp fast (pixbit loses on photo/alpha classes
                   above that; trial CPU saved).
                   HP_PIXBIT_FORCE=1 bypasses, HP_PIXBIT_CFG=<cfg>
                   single trial, HP_PIXBIT_MASK=<mask> model mask. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=getenv("HP_PIXBIT_FORCE")!=NULL||
                       hp_pixbit_gate(px,n,cur_best);
                fprintf(stderr,"cand pixbit gate cur=%zu go=%d\n",
                        cur_best+9,go);
                if(go){
                    /* work-pixbit2 (HP_PIXBIT2=1): cfg subset from
                       merge8 logs (fast cfg51 won/tied every gated
                       row, cfg49 never strictly; archive winners
                       only 51/50/249, 49/48 never strictly) + exact
                       early-abort at cur_best. HP_PIXBIT2_SUBSET=0 /
                       HP_PIXBIT2_ABORT=0 ablate each piece.
                       HP_PIXBIT_CFG/FORCE/ONLY keep merge8 full-set,
                       no-abort probing behavior. */
                    static const int cfgs_arch[5]={51,49,50,48,249};
                    static const int cfgs_fast[2]={51,49};
                    static const int cfgs_arch2[3]={51,50,249};
                    static const int cfgs_fast2[1]={51};
                    int pb2=getenv("HP_PIXBIT2")&&atoi(getenv("HP_PIXBIT2"));
                    int probing=getenv("HP_PIXBIT_CFG")||
                        getenv("HP_PIXBIT_FORCE")||getenv("HP_PIXBIT_ONLY");
                    int subset=pb2&&!probing&&
                        !(getenv("HP_PIXBIT2_SUBSET")&&
                          !atoi(getenv("HP_PIXBIT2_SUBSET")));
                    const int *cfgs=subset?(g_tier==0?cfgs_arch2:cfgs_fast2)
                                          :(g_tier==0?cfgs_arch:cfgs_fast);
                    int ncfg=subset?(g_tier==0?3:1):(g_tier==0?5:2);
                    int single=-1;
                    if(getenv("HP_PIXBIT_CFG")){
                        single=atoi(getenv("HP_PIXBIT_CFG"));
                        cfgs=&single; ncfg=1; }
                    unsigned mask=getenv("HP_PIXBIT_MASK")?
                        (unsigned)strtoul(getenv("HP_PIXBIT_MASK"),0,0)
                        :0x3FFFFFu;
                    size_t thresh=(pb2&&!probing&&
                        !(getenv("HP_PIXBIT2_ABORT")&&
                          !atoi(getenv("HP_PIXBIT2_ABORT"))))
                        ?cur_best:0;
                    for(int ci2=0;ci2<ncfg;ci2++){
                        size_t len=0;
                        uint8_t *p=pixbit_encode_cfg(px,w,h,cfgs[ci2],
                                                     mask,thresh,&len);
                        fprintf(stderr,"cand pixbit cfg%d size=%zu%s\n",
                                cfgs[ci2],p?len+9:0,
                                (!p&&thresh)?" abort":"");
                        if(p&&(!cand||len<cand_len||getenv("HP_PIXBIT_ONLY"))){
                            free(cand); cand=p; cand_len=len;
                            cand_hdr3=25; cand_hdr8=1;
                            cand_name="pixbit";
                        } else free(p);
                        if(p&&thresh&&len<thresh) thresh=len;
                    }
                    hp_prof("cand-pixbit");
                }
            }
            if(jlm_enabled()&&g_tier!=2){
                /* work-jlm hdr24: long-match inside Mode J.
                   Gate: literal-heavy enough, J host plausibly
                   near cur_best (winner/host-len/scout), size cap.
                   HP_JLM_FORCE bypasses gate (isolation). */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int winner=cand&&cand_len<best_len?cand_hdr3:-1;
                int go=0;
                if(getenv("HP_JLM_FORCE")) go=1;
                else if(cur_best*64>n&&cur_best<=2*n&&n<=8000000){
                    /* measured jlm gain over plain J ~0.4% on
                       target; host must be near cur to win.
                       Scout path only for >=1MP (fast flat-art:
                       no J trial, scout over-reads 1.65x) */
                    if(winner==10) go=1;
                    else if(g_host_len[10]&&
                            g_host_len[10]<=cur_best*101/100) go=1;
                    else if(!g_host_len[10]&&n>=1000000){
                        double est=cj_scout_est_bytes(px,w,h);
                        go=est<cur_best*1.75;
                        fprintf(stderr,"cand jlm scout est=%.0f "
                                "cur=%zu go=%d\n",est,cur_best+9,go);
                    }
                }
                if(go&&hp_budget_exceeded("jlm",0.45)) go=0;
                fprintf(stderr,"cand jlm gate cur=%zu winner=%d go=%d\n",
                        cur_best+9,winner,go);
                if(go){
                    int ncis=g_tier==0?2:1;
                    size_t jlm_best_len=0; int jlm_best_ci=1;
                    for(int t=0;t<ncis;t++){
                        int ci=g_tier==0?(t==0?1:0)
                            :hp_env_int("HP_JLM_CI",1);
                        g_jlm_trial=1;
                        size_t len=0;
                        uint8_t *p=cj_encode_cfg(px,w,h,63,ci,&len);
                        g_jlm_trial=0;
                        fprintf(stderr,"cand jlm ci%d size=%zu\n",
                                ci,p?len+11:0);
                        hp_prof("cand-jlm");
                        if(p&&(!jlm_best_len||len+2<jlm_best_len)){
                            jlm_best_len=len+2; jlm_best_ci=ci; }
                        if(p&&(!cand||len+2<cand_len)){
                            uint8_t *wp=malloc(len+2);
                            wp[0]=1; wp[1]=(uint8_t)ci;
                            memcpy(wp+2,p,len); free(p); free(cand);
                            cand=wp; cand_len=len+2; cand_hdr3=24;
                            cand_hdr8=1; cand_name="jlm";
                        } else free(p);
                        if(t==0&&g_tier==0&&
                           cand&&cand_hdr3==24) break;
                    }
                    /* work-hostcost: slow-adapt jlm trials reusing
                       the built plan; gated to jlm near/winning */
                    if(hostcost_enabled()&&jlm_best_len){
                        size_t cur_hc=cand&&cand_len<best_len
                            ?cand_len:best_len;
                        int go_hc=getenv("HP_HOSTCOST_FORCE")||
                            (cand&&cand_hdr3==24)||
                            jlm_best_len<=cur_hc*103/100;
                        fprintf(stderr,"cand hostcost jlm gate jlm=%zu cur=%zu go=%d\n",
                                jlm_best_len+9,cur_hc+9,go_hc);
                        if(go_hc){
                            int ads[4],kks[4],na=hostcost_trials(ads,kks);
                            for(int ai=0;ai<na;ai++){
                                g_jlm_trial=1;
                                g_hc_adapt_ovr=ads[ai]; g_hc_k_ovr=kks[ai];
                                size_t len=0;
                                uint8_t *p=cj_encode_cfg(px,w,h,63,
                                                         jlm_best_ci,
                                                         &len);
                                g_hc_adapt_ovr=-1; g_hc_k_ovr=-1;
                                g_jlm_trial=0;
                                fprintf(stderr,"cand hostcost jlm adapt%d K%d ci%d size=%zu\n",
                                        ads[ai],kks[ai],jlm_best_ci,
                                        p?len+11:0);
                                hp_prof("cand-hostcost-jlm");
                                if(p&&(!cand||len+2<cand_len)){
                                    uint8_t *wp=malloc(len+2);
                                    wp[0]=1; wp[1]=(uint8_t)jlm_best_ci;
                                    memcpy(wp+2,p,len); free(p);
                                    free(cand); cand=wp;
                                    cand_len=len+2; cand_hdr3=24;
                                    cand_hdr8=1;
                                    cand_name="hostcost-jlm";
                                } else free(p);
                            }
                        }
                    }
                    jlm_free_plan();
                }
            }
            if(getenv("HP_BITMIXLITE")&&atoi(getenv("HP_BITMIXLITE"))
               &&g_tier==1){
                /* bitmixlite (hdr33): fast tier only, one/two lite
                   trials, exact abort vs incumbent, min-selection
                   => never-worse vs merge11-fast. Gate: incumbent
                   <=0.55 B/px, >=1024 B, n<=6MP, not alpha2. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=cur_best*20<=n*11&&cur_best>=1024
                       &&n<=6000000&&cand_hdr3!=20;
                int mode=(cur_best*100<n*3||cur_best*20>n*7)?0:2;
                fprintf(stderr,"cand bitmixlite gate cur=%zu go=%d "
                        "mode=%d\n",cur_best+9,go,mode);
                if(go){
                    size_t len=0;
                    uint8_t *p=bitmix_encode_lite(px,w,h,cur_best,
                                                  &len,mode);
                    fprintf(stderr,"cand bitmixlite size=%zu\n",
                            p?len+9:0);
                    hp_prof("cand-bitmixlite");
                    if(p&&(!cand||len<cand_len)){
                        free(cand); cand=p; cand_len=len;
                        cand_hdr3=33; cand_hdr8=1;
                        cand_name="bitmixlite";
                    } else free(p);
                }
            }
            if(getenv("HP_BITMIX")&&atoi(getenv("HP_BITMIX"))&&g_tier==0){
                /* bitmix2 (hdr30): archive only, gate cur_best
                   <=2.5 B/px, n<=16MP; HP_BITMIX_FORCE bypasses.
                   Min-selection => never-worse vs merge9. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=getenv("HP_BITMIX_FORCE")!=NULL||
                       (cur_best*2<=n*5&&n<=16000000);
                if(go&&hp_budget_exceeded("bitmix",0)) go=0;
                fprintf(stderr,"cand bitmix gate cur=%zu go=%d\n",
                        cur_best+9,go);
                if(go){
                    size_t len=0; int bhdr=30;
                    uint8_t *p=bitmix_encode3(px,w,h,&len,&bhdr,cur_best);
                    fprintf(stderr,"cand bitmix size=%zu\n",p?len+9:0);
                    hp_prof("cand-bitmix");
                    if(p&&(!cand||len<cand_len)){
                        free(cand); cand=p; cand_len=len;
                        cand_hdr3=bhdr; cand_hdr8=1; cand_name="bitmix";
                    } else free(p);
                }
            }
            if(getenv("HP_GRADFIX")&&atoi(getenv("HP_GRADFIX"))
               &&g_tier!=2){
                /* gradfix (work-gradfix, hdr39): smooth-gradient
                   fitted-stencil trials, exact abort vs incumbent,
                   min-selection => never-worse vs merge15. Gate:
                   smooth scout + incumbent not already tiny. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gf_scout=n<=4000000&&cur_best>n/16&&
                    gradfix_scout(px,w,h);
                int go=getenv("HP_GF_NOGATE")!=NULL||gf_scout;
                if(go&&!gf_scout&&hp_budget_exceeded("gradfix",0))
                    go=0;
                fprintf(stderr,"cand gradfix gate cur=%zu go=%d\n",
                        cur_best+9,go);
                if(go){
                    size_t len=0; int gcfg=-1;
                    uint8_t *p=gradfix_encode(px,w,h,cur_best,&len,&gcfg);
                    fprintf(stderr,"cand gradfix cfg%d size=%zu\n",
                            gcfg,p?len+9:0);
                    hp_prof("cand-gradfix");
                    if(p&&(!cand||len<cand_len)){
                        free(cand); cand=p; cand_len=len;
                        cand_hdr3=39; cand_hdr8=1;
                        cand_name="gradfix";
                    } else free(p);
                }
            }
            if(pa_enabled()&&g_tier!=2){
                /* work-photoalpha appended trials: min-selection
                   vs merge15 incumbent => never-worse. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                if(g_tier==0){
                    /* bitmix cfg-stack trials (exact abort vs
                       cur_best, min-selected). Const-alpha: T4
                       flathost cfg + cfg12 (tempgen covers
                       T8/T7/T6 only). Varying-alpha: T9 winner
                       cfg perturbations. HP_PA_BM mask bits:
                       0 T4c12=59 1 T4c12=27 2 T4c12=11
                       3 T9mtf2 4 T9mtf1 5 T9cfg9=40 */
                    int bmmask=hp_env_int("HP_PA_BM",63);
                    static const int pa_bm[6][13]={
                        {1,11,253,0,9,64,36,255,104,255,0,59,36},
                        {1,11,253,0,9,64,36,255,104,255,0,27,36},
                        {1,11,253,0,9,64,36,255,104,255,0,11,35},
                        {10,11,253,0,9,64,36,255,104,255,0,0,32},
                        {6,11,253,0,9,64,36,255,104,255,0,0,32},
                        {2,11,253,0,9,64,36,255,40,255,0,0,32}};
                    int ca=const_alpha(px,n)>=0;
                    if(bmmask&&cur_best*2<=n*5&&n<=16000000)
                    for(int t=0;t<6;t++){
                        if(hp_budget_exceeded("photoalpha-bm",0))break;
                        if(!(bmmask&(1<<t)))continue;
                        if((t<3)!=ca)continue;
                        size_t lim=cand&&cand_len<best_len?cand_len:best_len;
                        size_t len=0;
                        uint8_t*p=bitmix_encode_cfg(px,w,h,
                            pa_bm[t][0],pa_bm[t][1],pa_bm[t][2],pa_bm[t][3],
                            pa_bm[t][4],pa_bm[t][5],pa_bm[t][6],pa_bm[t][7],
                            pa_bm[t][8],pa_bm[t][9],pa_bm[t][10],pa_bm[t][11],
                            0xFFFFFFFFu,lim,&len,0);
                        fprintf(stderr,"cand photoalpha bm t%d size=%zu "
                                "lim=%zu\n",t,p?len+9:0,lim+9);
                        hp_prof("cand-pa-bm");
                        if(p&&(!cand||len<cand_len)){ free(cand);cand=p;
                            cand_len=len;cand_hdr3=pa_bm[t][12];
                            cand_hdr8=1;cand_name="photoalpha-bm"; }
                        else free(p);
                    }
                    cur_best=cand&&cand_len<best_len?cand_len:best_len;
                }
                if(const_alpha(px,n)>=0&&cur_best>n&&
                   hp_env_int("HP_PA_FP",1)&&n>=16384&&
                   !hp_budget_exceeded("photoalpha-fitpred",0)){
                    /* fitpred scout gate skips const-alpha; at
                       >1 B/px it wins photo-dev (072). */
                    size_t len=0;uint8_t*p=fp_encode(px,w,h,&len);
                    fprintf(stderr,"cand photoalpha fitpred size=%zu "
                            "cur=%zu\n",p?len+9:0,cur_best+9);
                    hp_prof("cand-pa-fitpred");
                    if(p&&(!cand||len<cand_len)){ free(cand);cand=p;
                        cand_len=len;cand_hdr3=18;cand_hdr8=0;
                        cand_name="photoalpha-fitpred"; }
                    else free(p);
                    cur_best=cand&&cand_len<best_len?cand_len:best_len;
                }
                if(const_alpha(px,n)<0&&
                   !hp_budget_exceeded("photoalpha-route",0)){
                    size_t len=0;
                    uint8_t*p=pa_alpha_route(px,w,h,cur_best,&len);
                    fprintf(stderr,"cand photoalpha route size=%zu cur=%zu\n",
                            p?len+9:0,cur_best+9); hp_prof("cand-pa-route");
                    if(p&&(!cand||len<cand_len)){ free(cand);cand=p;
                        cand_len=len;cand_hdr3=40;cand_hdr8=1;
                        cand_name="photoalpha-route"; }
                    else free(p);
                }
                if(const_alpha(px,n)>=0){
                    int mask=hp_env_int("HP_PA_PHOTO",5120); /* bits10+12 */
                    int go=mask&&cur_best*2>n&&n>=16384&&n<=4194304&&
                        (g_tier==1||hp_env_int("HP_PA_PHOTO_ARCH",0));
                    fprintf(stderr,"cand photoalpha photo gate cur=%zu "
                            "n=%zu mask=%d go=%d\n",cur_best+9,n,mask,go);
                    if(go){
                        int xf=g_mix_best_xf>=0&&g_mix_best_xf<=2
                               ?g_mix_best_xf:1;
                        int xf01=xf<=1?xf:0;
                        for(int bit=0;bit<13;bit++){
                            if(!(mask&(1<<bit)))continue;
                            if(hp_budget_exceeded("photoalpha-photo",0))
                                break;
                            size_t len=0; uint8_t*p=NULL; int hdr3=17;
                            if(bit==0)p=pa_photo_prep(px,w,h,xf,8,15,29,0,60,&len);
                            else if(bit==1)p=pa_photo_prep(px,w,h,xf,16,7,29,0,10,&len);
                            else if(bit==2)p=pa_photo_prep(px,w,h,xf,8,7,29,2,60,&len);
                            else if(bit==3){p=pa_mix_trial(px,w,h,xf01,8288,131,4,&len);hdr3=28;}
                            else if(bit==4){p=pa_mix_trial(px,w,h,xf01,96,3,4,&len);hdr3=27;}
                            else if(bit==5){p=pa_mix_trial(px,w,h,xf01,96,6,4,&len);hdr3=27;}
                            else if(bit==6)p=pa_photo_prep(px,w,h,xf,8,31,29,0,60,&len);
                            else if(bit==7)p=pa_photo_prep(px,w,h,xf,8,7,42,0,60,&len);
                            else if(bit==8){p=pa_mix_trial(px,w,h,1-xf01,8288,130,4,&len);hdr3=28;}
                            else if(bit==9){p=pa_mix_trial(px,w,h,xf01,96,130,4,&len);hdr3=28;}
                            else if(bit==10){p=pa_mix_trial2(px,w,h,xf01,96,130,4,16,1,&len);hdr3=28;}
                            else if(bit==11){p=pa_mix_trial2(px,w,h,xf01,8288,130,4,16,1,&len);hdr3=28;}
                            else if(bit==12){p=pa_mix_trial2(px,w,h,1-xf01,8288,130,4,16,1,&len);hdr3=28;}
                            hp_prof("cand-pa-photo");
                            if(p&&(!cand||len<cand_len)){ free(cand);
                                cand=p;cand_len=len;cand_hdr3=hdr3;
                                cand_hdr8=hdr3==17?0:1;
                                cand_name="photoalpha-photo"; }
                            else free(p);
                        }
                    }
                }
            }
            int ca0=const_alpha(px,n);
            if(cand&&(cand_len<best_len||getenv("HP_SEARCH_FORCE"))&&cand_len+9<n*4&&
               !(ca0>=0&&cand_len+9>=n*3+10)){
                uint8_t hdr[9]={'H','P','6',(uint8_t)cand_hdr3,
                                (uint8_t)w,(uint8_t)(w>>8),
                                (uint8_t)h,(uint8_t)(h>>8),
                                (uint8_t)cand_hdr8};
                fwrite(hdr,1,9,stdout);
                fwrite(cand,1,cand_len,stdout);
                fprintf(stderr,"chosen cand %s size %zu (tournament %zu)\n",
                        cand_name,cand_len+9,best_len+9);
                return 0;
            }
            free(cand);
        }
        int mode_b=which==1, mode_c=which==2, mode_d=which==3,
            mode_e=which==4, mode_f=which==5, mode_g=which==6||which==7;
        int ca=const_alpha(px,n);
        if(ca>=0 && best_len+9>=n*3+10 && !force_d && !force_e && !force_f && !force_g){
            write_stored_rgb(px,n,w,h,ca);
            fprintf(stderr,"stored-rgb size %zu\n",n*3+10); return 0; }
        int stored = best_len + 9 >= n*4;
        uint8_t hdr[9]={'H','P','6',(uint8_t)((mode_d&&d_best>0&&!stored)?1:0),
                        (uint8_t)w,(uint8_t)(w>>8),
                        (uint8_t)h,(uint8_t)(h>>8),
                        (uint8_t)(stored?1:((mode_g<<1)|((mode_g&&g_g_banded)<<2)|(mode_b<<3)|(mode_c<<4)|(mode_d<<5)|(mode_e<<6)|(mode_f<<7)))};
        fwrite(hdr,1,9,stdout);
        if(stored) fwrite(px,4,n,stdout);
        else if(mode_b) fwrite(zout,1,zlen,stdout);
        else if(mode_c) fwrite(ec.out,1,ec.out_len,stdout);
        else if(mode_d) fwrite(d_buf[d_best],1,d_best_len,stdout);
        else if(mode_e) fwrite(ansE,1,ansE_len,stdout);
        else if(mode_f) fwrite(ansF,1,ansF_len,stdout);
        else if(which==7) fwrite(ansP,1,ansP_len,stdout);
        else if(mode_g) fwrite(ansG,1,ansG_len,stdout);
        else fwrite(e.out,1,e.out_len,stdout);
        return 0;
    } else {
        hp_setenv_dflt("HP_SPEED","1");
        uint8_t hdr[9];
        if(fread(hdr,1,9,stdin)!=9||memcmp(hdr,"HP",2)||(hdr[2]!='4'&&hdr[2]!='5'&&hdr[2]!='6')){ fprintf(stderr,"bad header\n"); return 1; }
        int w=hdr[4]|(hdr[5]<<8), h=hdr[6]|(hdr[7]<<8);
        int stored=(hdr[8]&1)&&hdr[3]==0; /* alpha2: hdr20 hdr8=1 guard */
        size_t n=(size_t)w*h;
        uint32_t *px=malloc(n*4);
        if(stored && (hdr[8]&8)){ /* stored RGB + constant alpha */
            int alpha=fgetc(stdin); if(alpha==EOF) return 1;
            uint8_t *b=(uint8_t*)px;
            for(size_t i=0;i<n;i++){ if(fread(b+i*4,1,3,stdin)!=3) return 1; b[i*4+3]=(uint8_t)alpha; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(stored){
            if(fread(px,4,n,stdin)!=n) return 1;
            fwrite(px,4,n,stdout); return 0;
        }
        size_t cap=1<<20,len=0; uint8_t *data=malloc(cap);
        size_t r; while((r=fread(data+len,1,cap-len,stdin))>0){
            len+=r; if(len==cap){cap*=2;data=realloc(data,cap);} }
        int16_t *planes[NCH]={NULL,NULL,NULL,NULL}; /* lazy: hdr9-20 modes own theirs */
        if(hdr[3]==25){ /* pixbit (work-pixbit) */
            if(pixbit_decode(data,len,px,w,h)){
                fprintf(stderr,"pixbit decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==22){ /* escmix wrapper (work-esc-mix) */
            if(len<2){ fprintf(stderr,"escmix decode failed\n"); return 1; }
            int host=data[0]; int rc=1;
            g_esc_profile=data[1];
            esc_bases_clear();
            g_esc_on=1; esc_bit_reset();
            if(host==19) rc=cath_decode(data+2,len-2,px,w,h);
            else if(host==10) rc=cj_decode(data+2,len-2,px,w,h);
            else if(host==13) rc=flat2_decode(data+2,len-2,px,w,h);
            else if(host==17) rc=ph_decode(data+2,len-2,px,w,h);
            else if(host==18) rc=fp_decode(data+2,len-2,px,w,h);
            else if(host==16) rc=tilegate_decode(data+2,len-2,px,w,h);
            g_esc_on=0;
            if(rc){ fprintf(stderr,"escmix decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==26){ /* holes rect-copy (work-holes) */
            if(holes_decode(data,len,px,w,h)){
                fprintf(stderr,"holes decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==23){ /* long-match (work-longmatch, merge7) */
            if(len<1){ fprintf(stderr,"longmatch decode failed\n"); return 1; }
            int rc;
            if(data[0]==0){
                if(len<2) return 1;
                int flag=data[1]; size_t off=2;
                free(g_lm_patches); g_lm_patches=NULL; g_lm_npatches=0;
                if(flag){
                    if(len<6) return 1;
                    uint32_t bl; memcpy(&bl,data+2,4); off=6;
                    if(off+bl>len) return 1;
                    uint8_t *blob=NULL; size_t blob_len=0;
                    if(flag==2){
                        unsigned long long ol=
                            ZSTD_getFrameContentSize(data+off,bl);
                        if(ol>64u*1024*1024) return 1;
                        blob=malloc(ol?ol:1);
                        if(ZSTD_isError(ZSTD_decompress(blob,ol,
                                            data+off,bl))) return 1;
                        blob_len=(size_t)ol;
                    } else { blob=malloc(bl?bl:1);
                             memcpy(blob,data+off,bl); blob_len=bl; }
                    off+=bl;
                    if(blob_len<2) return 1;
                    int np=blob[0]|(blob[1]<<8);
                    if(blob_len<2+(size_t)np*12) return 1;
                    g_lm_patches=malloc(sizeof(LmPatch)*(np?np:1));
                    g_lm_npatches=np;
                    for(int k=0;k<np;k++){
                        uint16_t v[6]; memcpy(v,blob+2+k*12,12);
                        int dx=(int16_t)v[4], dy=v[5];
                        g_lm_patches[k]=(LmPatch){
                            v[1]*w+v[0],v[2],v[3],dy*w+dx};
                    }
                    free(blob);
                }
                g_lm_mtfpx=1;
                rc=flat2_decode(data+off,len-off,px,w,h);
                g_lm_mtfpx=0;
                free(g_lm_patches); g_lm_patches=NULL; g_lm_npatches=0;
            }
            else if(data[0]==1) rc=mix_decode(data+1,len-1,px,w,h);
            else rc=1;
            if(rc){ fprintf(stderr,"longmatch decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==39){ /* gradfix smooth-gradient (work-gradfix) */
            if(gradfix_decode(data,len,px,w,h)){
                fprintf(stderr,"gradfix decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==40){ /* photoalpha alpha-route wrapper (merge16 renumber) */
            if(pa_decode(data,len,px,w,h)){
                fprintf(stderr,"photoalpha decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]>36){ fprintf(stderr,"unknown hdr3 %d\n",hdr[3]);
            return 1; }
        if(hdr[3]>=30){ /* bitmix hdr30 / bitmix3 hdr31 / flathost hdr32 */
            if(bitmix_decode2(data,len,px,w,h,hdr[3]-30)){
                fprintf(stderr,"bitmix decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==28){ /* pattern-ctx mixg ext128 (work-pattern-ctx) */
            g_mix_hdr3=28;
            if(mix_decode(data,len,px,w,h)){
                fprintf(stderr,"pattern decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==29){ /* pattern basis mixg ext256 (work-pattern-basis) */
            g_mix_hdr3=29;
            if(mix_decode(data,len,px,w,h)){
                fprintf(stderr,"pattern decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==27){ /* kodak3 mixg ext (work-kodak3) */
            g_mix_hdr3=27;
            if(mix_decode(data,len,px,w,h)){
                fprintf(stderr,"kodak3 decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==24){ /* long-match in Mode J (work-jlm) */
            if(len<2||data[0]!=1){
                fprintf(stderr,"jlm decode failed\n"); return 1; }
            if(cj_decode(data+2,len-2,px,w,h)){
                fprintf(stderr,"jlm decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==21){ /* context mixing in G (work-mixg) */
            if(mix_decode(data,len,px,w,h)){
                fprintf(stderr,"mixg decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==18){ /* fitted predictor in cascade (work-fitpred) */
            if(fp_decode(data,len,px,w,h)){
                fprintf(stderr,"fitpred decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==17){ /* fitted photo predictor (work-photopred) */
            if(ph_decode(data,len,px,w,h)){
                fprintf(stderr,"photo decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==3){ /* flat/logo mode (work-flat) */
            if(flat_decode(data,len,px,w,h)){
                fprintf(stderr,"flat decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==19){ /* spatial/joint cascade (work-cathfm4) */
            if(cath_decode(data,len,px,w,h)){
                fprintf(stderr,"cath decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==14){ /* cascade in full Mode J (work-jcasc) */
            if(jcasc_decode(data,len,px,w,h)){
                fprintf(stderr,"jcasc decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==16){ /* per-tile cascade gate (work-tilegate) */
            if(tilegate_decode(data,len,px,w,h)){
                fprintf(stderr,"tilegate decode failed\n"); return 1; }
            fwrite(px,4,(size_t)w*h,stdout); return 0;
        }
        if(hdr[3]==12||hdr[3]==15){ /* cascade D+/J host; 15 = +gctx
                                       D-host contexts (work-cascgctx) */
            if(cascade_decode(data,len,px,w,h,hdr[3]==15)){
                fprintf(stderr,"cascade decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==20){ /* alpha2: cascgctx + host retune (work-alpha2) */
            if(alpha2_decode(data,len,px,w,h)){
                fprintf(stderr,"alpha2 decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==13){ /* flat2 mode (work-flat2, renumbered from 12) */
            if(flat2_decode(data,len,px,w,h)){
                fprintf(stderr,"flat2 decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==11){ /* value sets in G literal path (work-vs2) */
            if(vs2_decode(data,len,px,w,h)){
                fprintf(stderr,"vs2 decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==10){ /* Mode J cjxl-borrows (work-cjxl2) */
            if(cj_decode(data,len,px,w,h)){
                fprintf(stderr,"cjxl decode failed\n"); return 1; }
            fwrite(px,4,n,stdout);
            return 0;
        }
        if(hdr[3]==9){ /* value sets / delta palette (work-img3) */
            if(img3_decode(data,len,px,w,h)){
                fprintf(stderr,"img3 decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        for(int c=0;c<NCH;c++) planes[c]=calloc(n,2);
        if(hdr[8]&8){ /* mode B */
            unsigned long long rlen=ZSTD_getFrameContentSize(data,len);
            uint8_t *rs=malloc(rlen);
            if(ZSTD_isError(ZSTD_decompress(rs,rlen,data,len))) return 1;
            size_t p=0;
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                    size_t i=(size_t)y*w+x;
                    int m=0,sh=0; uint8_t bb;
                    do{ bb=rs[p++]; m|=(bb&127)<<sh; sh+=7; }while(bb&128);
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0;
                    pl[i]=med(a,b,c)+res;
                }
            }
            for(size_t i=0;i<n;i++) px[i]=planes_to_px(planes,i);
            fwrite(px,4,n,stdout);
            return 0;
        }

        if(hdr[8]&32){ /* mode D / D+ */
            DCfg cfg=d_cfg_orig();
            const uint8_t *dp=data; size_t dl=len;
            if(hdr[3]==1){
                if(len<16){ fprintf(stderr,"short D+ cfg\n"); return 1; }
                if(data[1]!=TILE||data[2]!=0||data[5]!=0||data[6]!=0||
                   (data[10]!=0&&data[10]!=12)){
                    fprintf(stderr,"unsupported D+ cfg\n"); return 1; }
                cfg.xf=data[0]; cfg.adapt=data[3]; cfg.ctxmask=data[4];
                cfg.score=data[7]; cfg.bonus2=data[8];
                cfg.qmode=data[11]; cfg.ctx2=data[12];
                dp=data+16; dl=len-16;
            } else if(hdr[3]!=0){
                fprintf(stderr,"bad hdr[3]=%d for mode D\n",hdr[3]); return 1;
            }
            if(decode_d(dp,dl,px,w,h,&cfg)){
                fprintf(stderr,"invalid D cfg\n"); return 1; }
            fwrite(px,4,n,stdout);
            return 0;
        }

        if(hdr[2]=='6'&&(hdr[8]&2)){ /* mode G */
            if(hdr[8]&4){ /* banded */
                int nb=data[0]; size_t p=1; int y0=0;
                for(int bnd=0;bnd<nb;bnd++){
                    int rows=data[p]|(data[p+1]<<8); p+=2;
                    uint32_t blen; memcpy(&blen,data+p,4); p+=4;
                    int16_t *bplanes[NCH];
                    for(int c=0;c<NCH;c++) bplanes[c]=planes[c]+(size_t)y0*w;
                    if(decode_g(data+p,blen,px+(size_t)y0*w,bplanes,w,rows)) return 1;
                    p+=blen; y0+=rows;
                }
            } else if(decode_g(data,len,px,planes,w,h)) return 1;
            fwrite(px,4,n,stdout);
            return 0;
        }
        if(hdr[8]&192){ /* mode E (64) / F (128): rANS */
            AnsPayload ap;
            if(!ans_parse(data,len,&ap)) return 1;
            RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;
            BitRd br={ap.extra,0,ap.extra_len};
            if(hdr[8]&128){ /* F: plane order */
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int prev_err=0;
                    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                        size_t i=(size_t)y*w+x;
                        int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                            dd=(y&&x+1<w)?pl[i-w+1]:b;
                        int sign, ctx=context_of(a,b,c,dd,&sign);
                        int ctxe=g_ctx4?(ch*NCTX+ctx)*4+err_bucket(prev_err):ch*NCTX+ctx;
                        int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]]);
                        int m=hyb_decode(t,&br);
                        int res=(m%2==0)?m/2:-(m/2)-1;
                        pl[i]=med(a,b,c)+res*sign;
                        prev_err=m/2;
                    }
                }
                for(size_t i=0;i<n;i++) px[i]=planes_to_px(planes,i);
                fwrite(px,4,n,stdout);
                return 0;
            }
            /* E: token stream; small hists at Kc+0..5 */
            memset(color_cache,0,sizeof(color_cache));
            int prev_tok=2, prev_err[4]={0,0,0,0};
            size_t i=0;
            long evn=0;
            while(i<n){
                int tok=rans_dec_sym(&rd,&ap.hists[ap.Kc+prev_tok]);
                if(getenv("HP_TRACE")&&evn<30) fprintf(stderr,"DEC ev%ld tok%d i%zu\n",evn,tok,i);
                evn++;
                if(tok==0){
                    int mlen=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+3]),&br)+1;
                    int cls=rans_dec_sym(&rd,&ap.hists[ap.Kc+4]);
                    int dist = cls==4 ?
                        hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+5]),&br) :
                        cls==0?1:cls==1?w-1:cls==2?w:w+1;
                    for(int k=0;k<mlen;k++){
                        px[i]=px[i-dist];
                        px_to_planes(px[i],planes,i);
                        color_cache[cache_idx_of(px[i])]=px[i];
                        i++;
                    }
                } else if(tok==1){
                    int cidx=rans_dec_sym(&rd,&ap.hists[ap.Kc+6]);
                    px[i]=color_cache[cidx];
                    px_to_planes_x(px[i],planes,i,g_xform);
                    i++;
                } else {
                    int x=(int)(i%w), y=(int)(i/w);
                    int ms[4];
                    for(int ch=0;ch<NCH;ch++){
                        int16_t *pl=planes[ch];
                        int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                            dd=(y&&x+1<w)?pl[i-w+1]:b;
                        int sign, ctx=context_of(a,b,c,dd,&sign);
                        int bucket = ch<2 ? err_bucket(prev_err[ch])
                                          : err_bucket(ms[1]/2);
                        int ctxe=g_ctx4?(ch*NCTX+ctx)*4+bucket:ch*NCTX+ctx;
                        int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]]);
                        int m=hyb_decode(t,&br);
                        ms[ch]=m;
                        int res=(m%2==0)?m/2:-(m/2)-1;
                        pl[i]=med(a,b,c)+res*sign;
                    }
                    for(int ch=0;ch<NCH;ch++) prev_err[ch]=ms[ch]/2;
                    px[i]=planes_to_px(planes,i);
                    color_cache[cache_idx_of(px[i])]=px[i];
                    i++;
                }
                prev_tok=tok;
            }
            fwrite(px,4,n,stdout);
            return 0;
        }
        probs_init();
        if(hdr[8]&16){ /* mode C */
            Dec d; dec_init(&d,data,len);
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                    size_t i=(size_t)y*w+x;
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                        dd=(y&&x+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,dd,&sign);
                    int m=dec_residual(&d,ch,ctx);
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    pl[i]=med(a,b,c)+res*sign;
                }
            }
            for(size_t i=0;i<n;i++) px[i]=planes_to_px(planes,i);
            fwrite(px,4,n,stdout);
            return 0;
        }
        memset(color_cache,0,sizeof(color_cache));
        Dec d; dec_init(&d,data,len);
        int prev_tok=2;
        size_t i=0;
        while(i<n){
            if(dec_bit(&d,&tok_prob[prev_tok][0])){
                int mlen=dec_exp(&d,len_prob)+1;
                int dist=dec_dist(&d,w);
                for(int k=0;k<mlen;k++){
                    px[i]=px[i-dist];
                    px_to_planes(px[i],planes,i);
                    color_cache[cache_idx_of(px[i])]=px[i];
                    i++;
                }
                prev_tok=0;
            } else if(dec_bit(&d,&tok_prob[prev_tok][1])){
                int cidx=0;
                for(int b=CACHE_BITS-1;b>=0;b--)
                    if(dec_bit(&d,&cache_prob[b])) cidx|=1<<b;
                px[i]=color_cache[cidx];
                px_to_planes(px[i],planes,i);
                i++; prev_tok=1;
            } else {
                int x=(int)(i%w), y=(int)(i/w);
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=x?pl[i-1]:0, b=y?pl[i-w]:0, c=(x&&y)?pl[i-w-1]:0,
                        dd=(y&&x+1<w)?pl[i-w+1]:b;
                    int sign, ctx=context_of(a,b,c,dd,&sign);
                    int m=dec_residual(&d,ch,ctx);
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    pl[i]=med(a,b,c)+res*sign;
                }
                px[i]=planes_to_px(planes,i);
                color_cache[cache_idx_of(px[i])]=px[i];
                i++; prev_tok=2;
            }
        }
        fwrite(px,4,n,stdout);
        return 0;
    }
}
