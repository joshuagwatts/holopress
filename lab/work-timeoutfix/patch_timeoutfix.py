#!/usr/bin/env python3
"""Timeoutfix on pristine merge15 copies (holopress6.merge15.c,
bitmix.merge15.inc.c, escmix/mixg pristine in-tree copies are
merge15's; regen.sh restores them from .merge15 backups made by
this script's caller -- see regen.sh).

1) escmix registry bug fix (always on): stale prob-base registry
   entries (freed heap / dead stack frames from earlier tournament
   trials) matched unregistered prob arrays (cj tile-mode mp[9][4]
   stack array fell inside a stale cath stree base) on encode,
   while decode (fresh process, empty registry) saw kind 0 ->
   mixer keys diverged from bit 0, hdr22 file undecodable
   (gradient-test-024 fast). Fix: esc_bases_clear() before every
   escmix host trial encode and before hdr22 host decode, plus
   overlap eviction on register (reused allocation evicts stale
   other-kind entries). No format change: kind-0 semantics for
   unregistered arrays preserved, so fixed files decode with the
   merge15 decoder and vice versa (merge15 files that decoded
   still decode; corrupt ones stay corrupt).

2) HP_TIMEOUTFIX=1 (opt-in candidate): projected-rate exact-ish
   abort + process-CPU budget, min-selection never-worse vs the
   incumbent at every step (aborted/skipped trials only lose a
   potential win, measured on dev).
   - hp_proj_abort(out,done,total,limit): at done>=total/16,
     abort when out > limit*(done/total)*margin(f),
     margin(f)=1+HP_PROJ_A*(1-f)+HP_PROJ_B (defaults A=0.25,
     B=0.02; HP_PROJ_TRACE=1 logs checkpoints for calibration).
   - bitmix bm_walk row checkpoint (existing exact-abort site).
   - mixg mix_encode_events pos checkpoint, limit =
     min(g_cpugate_cur, best-so-far); pass abort keeps earlier
     pass best; aborted first pass = trial NULL.
   - CPU budget: HP_BUDGET_CPU sec (0=off; default archive
     3+n*1.2e-4, fast 1.5+n*6e-5, edit off unless env).
     Checked before expensive candidate families; pre-bitmix
     families reserve 35% of budget for bitmix (archive winner
     class, runs last); bitmix trial loops check between trials.
Creator: Joshua Garrett Watts / Holowatts. Clean-room.
"""
import sys

def patch(path, pairs):
    s = open(path).read()
    for old, new in pairs:
        assert s.count(old) == 1, (path, old[:80], s.count(old))
        s = s.replace(old, new)
    open(path, 'w').write(s)
    print('patched', path)

# ---------- escmix.inc.c: registry clear + overlap eviction ----------
patch('escmix.inc.c', [
("""typedef struct { uint16_t*base; size_t size; int kind,eb,pb; } EscBase;
static EscBase esc_bases[24]; static int esc_nbases=0;
static void esc_register_base(uint16_t*base,size_t size,int kind,int eb,int pb){
    if(!base||!size) return;
    for(int i=0;i<esc_nbases;i++)
        if(esc_bases[i].kind==kind){
            esc_bases[i].base=base; esc_bases[i].size=size;
            esc_bases[i].eb=eb; esc_bases[i].pb=pb; return; }
    if(esc_nbases<24){
        esc_bases[esc_nbases].base=base; esc_bases[esc_nbases].size=size;
        esc_bases[esc_nbases].kind=kind; esc_bases[esc_nbases].eb=eb;
        esc_bases[esc_nbases].pb=pb; esc_nbases++; } }""",
"""typedef struct { uint16_t*base; size_t size; int kind,eb,pb; } EscBase;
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
        esc_bases[esc_nbases].pb=pb; esc_nbases++; } }"""),
("""static const EscBase* esc_lookup_base(uint16_t*prob,size_t*idx_out){
    static const EscBase* last=NULL;
    if(last&&prob>=last->base&&(size_t)(prob-last->base)<last->size){
        *idx_out=(size_t)(prob-last->base); return last; }
    for(int i=0;i<esc_nbases;i++){
        EscBase*b=&esc_bases[i];
        if(prob>=b->base&&(size_t)(prob-b->base)<b->size){
            *idx_out=(size_t)(prob-b->base); last=b; return b; } }
    *idx_out=0; return NULL; }""",
"""static const EscBase* esc_lookup_base(uint16_t*prob,size_t*idx_out){
    if(esc_last_base&&prob>=esc_last_base->base&&
       (size_t)(prob-esc_last_base->base)<esc_last_base->size){
        *idx_out=(size_t)(prob-esc_last_base->base);
        return esc_last_base; }
    for(int i=0;i<esc_nbases;i++){
        EscBase*b=&esc_bases[i];
        if(prob>=b->base&&(size_t)(prob-b->base)<b->size){
            *idx_out=(size_t)(prob-b->base);
            esc_last_base=b; return b; } }
    *idx_out=0; return NULL; }"""),
])

# ---------- holopress6.c: budget/proj globals + clear sites ----------
patch('holopress6.c', [
("""static size_t g_cpugate_cur=0;""",
"""static size_t g_cpugate_cur=0;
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
                        :hp_tier_env()==2?0:3.0+(double)n*1.2e-4);
    if(b<=0) return;
    g_budget_total=b;
    g_budget_deadline=hp_cpu_now()+b;
    fprintf(stderr,"timeoutfix budget_cpu=%.2f n=%zu\\n",b,n); }
/* reserve_frac: keep that fraction of the total budget for later
   families (bitmix runs last and wins archive photo/flat). */
static int hp_budget_exceeded(const char*where,double reserve_frac){
    if(g_budget_deadline<0) return 0;
    double now=hp_cpu_now();
    if(now>g_budget_deadline-g_budget_total*reserve_frac){
        fprintf(stderr,"timeoutfix budget skip %s cpu=%.2f "
                "deadline=%.2f reserve=%.2f\\n",where,now,
                g_budget_deadline,g_budget_total*reserve_frac);
        return 1; }
    return 0; }
static long g_proj_aborts=0;
static int hp_proj_abort(size_t out_len,size_t done,size_t total,
                         size_t limit){
    if(!hp_timeoutfix()||limit<8192||!total||done<total/16) return 0;
    double f=(double)done/(double)total;
    const char*ea=getenv("HP_PROJ_A"),*eb=getenv("HP_PROJ_B");
    double margin=1.0+(ea?atof(ea):0.6)*(1.0-f)+(eb?atof(eb):0.02);
    if(getenv("HP_PROJ_TRACE"))
        fprintf(stderr,"proj f=%.3f out=%zu limit=%zu ratio=%.4f "
                "margin=%.4f\\n",f,out_len,limit,
                (double)out_len/((double)limit*f),margin);
    if((double)out_len>(double)limit*f*margin){
        g_proj_aborts++;
        if(getenv("HP_PROJ_TRACE"))
            fprintf(stderr,"proj ABORT f=%.3f out=%zu limit=%zu\\n",
                    f,out_len,limit);
        return 1; }
    return 0; }"""),
# decl for esc_bases_clear
("""static void esc_bit_reset(void);""",
 """static void esc_bit_reset(void);
static void esc_bases_clear(void);"""),
# budget init in main encode
("""        hp_tier_setup((size_t)w*h);""",
 """        hp_tier_setup((size_t)w*h);
        hp_budget_init((size_t)w*h);"""),
# escmix host trials: clear before each
("""                            size_t len=0;
                            uint8_t *p=cath_encode_cfg(px,w,h,cc,&len);""",
 """                            size_t len=0;
                            esc_bases_clear();
                            uint8_t *p=cath_encode_cfg(px,w,h,cc,&len);"""),
("""                            size_t len=0;
                            uint8_t *p=cj_encode_cfg(px,w,h,63,use_ci,&len);""",
 """                            size_t len=0;
                            esc_bases_clear();
                            uint8_t *p=cj_encode_cfg(px,w,h,63,use_ci,&len);"""),
("""                        size_t len=0; int fvar=-1; uint8_t *p;
                        if(full||g_flat2_best_var<0)""",
 """                        size_t len=0; int fvar=-1; uint8_t *p;
                        esc_bases_clear();
                        if(full||g_flat2_best_var<0)"""),
("""                        size_t len=0;
                        uint8_t *p=ph_encode(px,w,h,&len);
                        fprintf(stderr,"cand escmix photo size=%zu\\n",""",
 """                        size_t len=0;
                        esc_bases_clear();
                        uint8_t *p=ph_encode(px,w,h,&len);
                        fprintf(stderr,"cand escmix photo size=%zu\\n","""),
("""                        size_t len=0;
                        uint8_t *p=fp_encode(px,w,h,&len);
                        fprintf(stderr,"cand escmix fitpred size=%zu\\n",""",
 """                        size_t len=0;
                        esc_bases_clear();
                        uint8_t *p=fp_encode(px,w,h,&len);
                        fprintf(stderr,"cand escmix fitpred size=%zu\\n","""),
("""                    /* tilegate: bit mixer over per-tile cascade */
                    if(want_tg){
                        size_t len=0;
                        uint8_t *p=tilegate_encode(px,w,h,&len);""",
 """                    /* tilegate: bit mixer over per-tile cascade */
                    if(want_tg){
                        size_t len=0;
                        esc_bases_clear();
                        uint8_t *p=tilegate_encode(px,w,h,&len);"""),
# hdr22 decode: clear before host decode
("""            int host=data[0]; int rc=1;
            g_esc_profile=data[1];
            g_esc_on=1; esc_bit_reset();""",
 """            int host=data[0]; int rc=1;
            g_esc_profile=data[1];
            esc_bases_clear();
            g_esc_on=1; esc_bit_reset();"""),
])

# budget gates before expensive families (reserve 0.35 pre-bitmix)
patch('holopress6.c', [
# photo
("""                fprintf(stderr,"cand photo gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);""",
 """                if(go&&hp_budget_exceeded("photo",0.35)) go=0;
                fprintf(stderr,"cand photo gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);"""),
# mixg
("""                fprintf(stderr,"cand mixg gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);""",
 """                if(go&&hp_budget_exceeded("mixg",0.35)) go=0;
                fprintf(stderr,"cand mixg gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);"""),
# kodak3: set cpugate cur + budget
("""                int go=g_mix_len&&n>=65536&&
                       g_mix_len<=cur_best*102/100;""",
 """                g_cpugate_cur=cur_best;
                int go=g_mix_len&&n>=65536&&
                       g_mix_len<=cur_best*102/100&&
                       !hp_budget_exceeded("kodak3",0.35);"""),
# pattern-basis
("""                int go=getenv("HP_PB_FORCE")!=NULL||
                       (g_mix_len&&n>=65536&&n<=4194304&&
                        cur_best*4>=n&&
                        g_mix_len<=cur_best*(100+gate_pct)/100);""",
 """                g_cpugate_cur=cur_best;
                int go=(getenv("HP_PB_FORCE")!=NULL||
                       (g_mix_len&&n>=65536&&n<=4194304&&
                        cur_best*4>=n&&
                        g_mix_len<=cur_best*(100+gate_pct)/100))&&
                       !hp_budget_exceeded("pattern",0.35);"""),
# escmix
("""                if(go&&(want_flat2||want_cj||want_cath||want_photo||want_fp||want_tg)){""",
 """                if(go&&hp_budget_exceeded("escmix",0.35)) go=0;
                if(go&&(want_flat2||want_cj||want_cath||want_photo||want_fp||want_tg)){"""),
# jlm
("""                fprintf(stderr,"cand jlm gate cur=%zu winner=%d go=%d\\n",
                        cur_best+9,winner,go);""",
 """                if(go&&hp_budget_exceeded("jlm",0.35)) go=0;
                fprintf(stderr,"cand jlm gate cur=%zu winner=%d go=%d\\n",
                        cur_best+9,winner,go);"""),
# bitmix gate (no reserve; trial loop checks inside)
("""                fprintf(stderr,"cand bitmix gate cur=%zu go=%d\\n",
                        cur_best+9,go);""",
 """                if(go&&hp_budget_exceeded("bitmix",0)) go=0;
                fprintf(stderr,"cand bitmix gate cur=%zu go=%d\\n",
                        cur_best+9,go);"""),
])

# ---------- bitmix.inc.c: projected abort + trial budget ----------
patch('bitmix.inc.c', [
("""        if(s->enc&&s->enc_limit&&s->enc->out_len>=s->enc_limit) return 2; /* exact abort: payload only grows */""",
 """        if(s->enc&&s->enc_limit&&s->enc->out_len>=s->enc_limit) return 2; /* exact abort: payload only grows */
        if(s->enc&&s->enc_limit&&
           hp_proj_abort(s->enc->out_len,(size_t)y*w,(size_t)w*h,
                         s->enc_limit)) return 3; /* timeoutfix projected abort */"""),
# trial loop budget check (main trials)
("""    for(int t=0;t<nt;t++){
        /* merge12 CPU gate (holes2): added trials only refine a""",
 """    for(int t=0;t<nt;t++){
        if(t&&hp_budget_exceeded("bitmix-trial",0)) break;
        /* merge12 CPU gate (holes2): added trials only refine a"""),
# holes3/flatclose/tempgen loops: budget check each
("""        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_h3[t][0],trials_h3[t][1],trials_h3[t][2],""",
 """        for(int t=0;t<3;t++){
            if(hp_budget_exceeded("bitmix-holes3",0)) break;
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_h3[t][0],trials_h3[t][1],trials_h3[t][2],"""),
("""        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_fc[t][0],trials_fc[t][1],trials_fc[t][2],""",
 """        for(int t=0;t<3;t++){
            if(hp_budget_exceeded("bitmix-flatclose",0)) break;
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_fc[t][0],trials_fc[t][1],trials_fc[t][2],"""),
("""        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_tg[t][0],trials_tg[t][1],trials_tg[t][2],""",
 """        for(int t=0;t<3;t++){
            if(hp_budget_exceeded("bitmix-tempgen",0)) break;
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_tg[t][0],trials_tg[t][1],trials_tg[t][2],"""),
])

# ---------- mixg.inc.c: limit + projected abort in events ----------
patch('mixg.inc.c', [
# global limit + abort flag, before mix_encode_events
("""static uint8_t *mix_encode_events(GPrep*g,GEvent*ev,size_t nev,""",
 """static size_t g_mix_limit=0; /* timeoutfix: 0=off */
static int g_mix_aborted=0;
static uint8_t *mix_encode_events(GPrep*g,GEvent*ev,size_t nev,"""),
# checkpoint at event loop top
("""    int pt=2; size_t pos=0;
    for(size_t ei=0;ei<nev;ei++){
        GEvent*E=&ev[ei];""",
 """    int pt=2; size_t pos=0;
    size_t proj_next=n/16;
    for(size_t ei=0;ei<nev;ei++){
        if(g_mix_limit&&pos>=proj_next){
            proj_next+=n/16;
            if(hp_proj_abort(e.out_len,pos,n,g_mix_limit)){
                g_mix_aborted=1;
                mix_state_free(&s); free(e.out);
                *out_len=0; return NULL; } }
        GEvent*E=&ev[ei];"""),
# mix_encode_cfg: pass handling of abort + pass scout
("""        size_t len;
        uint8_t *p=mix_encode_events(&g,ev,nev,&cfg,&len,lit_cost,
                                     &gc,tok_delta,tok_cnt);""",
 """        size_t len=0;
        g_mix_aborted=0;
        uint8_t *p=mix_encode_events(&g,ev,nev,&cfg,&len,lit_cost,
                                     &gc,tok_delta,tok_cnt);
        if(!p){ free(ev); break; } /* projected abort: keep earlier best */"""),
# mix_encode trial loop: set limit per trial
("""        size_t len=0;
        uint8_t *p=mix_encode_cfg(px,w,h,c,&len);
        fprintf(stderr,"cand mixg trial%d xf%d tp%d size=%zu\\n",""",
 """        size_t len=0;
        g_mix_limit=hp_timeoutfix()?
            (best&&(!g_cpugate_cur||best_len<g_cpugate_cur)
             ?best_len:g_cpugate_cur):0;
        uint8_t *p=mix_encode_cfg(px,w,h,c,&len);
        g_mix_limit=0;
        fprintf(stderr,"cand mixg trial%d xf%d tp%d size=%zu\\n","""),
])

# ---------- v2: G sweep prune, photo prune, mixg pass cap ----------
patch('holopress6.c', [
("""    double b=e?atof(e):(hp_tier_env()==1?1.5+(double)n*6e-5
                        :hp_tier_env()==2?0:3.0+(double)n*1.2e-4);""",
 """    double b=e?atof(e):(hp_tier_env()==1?1.5+(double)n*6e-5
                        :hp_tier_env()==2?0:4.0+(double)n*1.4e-4);
    if(!getenv("HP_SEARCH_PRUNE")) setenv("HP_SEARCH_PRUNE","1",1);"""),
# G sweep: skip full sweep unless fast G wins hint by >3%
("""        if(scout_gfast_len>=g_g_sweep_hint){
            *out_len=scout_gfast_len; return scout_gfast; }""",
 """        if(scout_gfast_len>=g_g_sweep_hint||
           (hp_timeoutfix()&&
            scout_gfast_len*100>=g_g_sweep_hint*97)){
            if(hp_timeoutfix())
                fprintf(stderr,"timeoutfix G sweep skip fast=%zu "
                        "hint=%zu\\n",scout_gfast_len,g_g_sweep_hint);
            *out_len=scout_gfast_len; return scout_gfast; }"""),
# G refine prune
("""    uint8_t *best=NULL; size_t best_len=0;
    for(int i=0;i<3&&i<nv;i++){
        for(int mt=0;mt<2;mt++) for(int tp=0;tp<2;tp++)
        for(int cb=0;cb<(tp?2:1);cb++)
        for(int tr=0;tr<((tp&&mt)?2:1);tr++){
            g_xform=vars[i].xf; g_pred=vars[i].pred;
            g_mtf_size=mt?128:64;
            g_tilepred_want=tp;
            g_cache_bits=cb?11:10;
            g_tree_want=tr;
            size_t len; uint8_t *p=g_encode_variant(px,w,h,16,&len);""",
 """    uint8_t *best=NULL; size_t best_len=0;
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
            size_t len; uint8_t *p=g_encode_variant(px,w,h,tf?8:16,&len);"""),
])
# reserve 0.35 -> 0.45 pre-bitmix
s = open('holopress6.c').read()
assert s.count(',0.35)') == 6, s.count(',0.35)')
open('holopress6.c', 'w').write(s.replace(',0.35)', ',0.45)'))
print('patched reserve frac')

patch('photo.inc.c', [
("""    const int*xfs=ca>=0?xf_const:xf_var;
    int nxf=ca>=0?3:4;
    if(g_tier==1)nxf=2;""",
 """    const int*xfs=ca>=0?xf_const:xf_var;
    int nxf=ca>=0?3:4;
    if(g_tier==1)nxf=2;
    if(hp_timeoutfix()&&nxf>2)nxf=2; /* timeoutfix prep prune */"""),
("""        PhCfg base=ph_cfg_default(); base.xf=xfs[i];
        base.passes=g_tier==0?3:2;""",
 """        PhCfg base=ph_cfg_default(); base.xf=xfs[i];
        base.passes=(g_tier==0&&!hp_timeoutfix())?3:2;"""),
("""    if(g_tier==0){
        /* wide taps hurt some content (photo-ish): also prepare""",
 """    if(g_tier==0&&!hp_timeoutfix()){
        /* wide taps hurt some content (photo-ish): also prepare"""),
("""    if(k2&&ca>=0&&n>=100000){""",
 """    if(k2&&ca>=0&&n>=100000&&!hp_timeoutfix()){"""),
])

patch('mixg.inc.c', [
("""    int passes=hp_env_int("HP_MIXG_PASSES",hp_tier_env()==0?3:2);
    if(passes<1)passes=1; if(passes>4)passes=4;""",
 """    int passes=hp_env_int("HP_MIXG_PASSES",hp_tier_env()==0?3:2);
    if(passes<1)passes=1; if(passes>4)passes=4;
    if(hp_timeoutfix()&&passes>2)passes=2;"""),
])

# ---------- v2: bitmix band-scout ranking, top-K full trials ----------
patch('bitmix.inc.c', [
("""    int use3=getenv("HP_BITMIX3")&&atoi(getenv("HP_BITMIX3"));
    const int (*tr)[10]=use3?trials3:trials;
    int merge12=getenv("HP_MERGE12")&&atoi(getenv("HP_MERGE12"));
    int ntr=use3?(merge12?(int)(sizeof(trials3)/sizeof(trials3[0])):5)
                :(int)(sizeof(trials)/sizeof(trials[0]));
    int nt=hp_env_int("HP_BITMIX_TRIALS",ntr);
    if(nt>ntr)nt=ntr; if(nt<1)nt=1;""",
 """    int use3=getenv("HP_BITMIX3")&&atoi(getenv("HP_BITMIX3"));
    const int (*tr)[10]=use3?trials3:trials;
    int merge12=getenv("HP_MERGE12")&&atoi(getenv("HP_MERGE12"));
    int ntr=use3?(merge12?(int)(sizeof(trials3)/sizeof(trials3[0])):5)
                :(int)(sizeof(trials)/sizeof(trials[0]));
    int nt=hp_env_int("HP_BITMIX_TRIALS",ntr);
    if(nt>ntr)nt=ntr; if(nt<1)nt=1;
    /* timeoutfix bitmix scout: band-sample (4 bands, ~h/16 rows)
       encode every trial cfg, rank by sample size, full-encode
       only top-K (HP_BITMIX_SCOUT_K, default 5) with exact +
       projected abort vs min(best,host_limit) and budget checks.
       Added-trial gates (holes3/flatclose/tempgen only refine a
       completed best) are replaced by the scout ranking. */
    if(hp_timeoutfix()&&use3&&merge12&&(size_t)w*h>=16384&&h>=64&&
       !getenv("HP_BITMIX_SCOUT_OFF")){
        static const int trials_h3s[][12]={
            {0,207,255,0,9,160,42,143,40,18,1,10},
            {13,15,191,64,73,226,42,155,241,31,61,11},
            {2,15,253,0,9,64,36,159,248,191,29,7}};
        static const int trials_fcs[][12]={
            {0,207,255,0,9,160,42,143,40,18,1,26},
            {13,15,191,64,73,226,42,155,241,31,61,27},
            {2,15,253,0,9,64,36,159,248,191,29,255}};
        static const int trials_tgs[][12]={
            {13,15,255,0,201,66,42,239,241,27,0,59},
            {1,15,255,0,9,224,42,239,40,19,0,27},
            {13,15,255,64,73,194,42,255,241,27,0,59}};
        typedef struct { int cfg[12]; int hdr; size_t score; } BmTr;
        BmTr all[24]; int na=0;
        for(int t=0;t<nt;t++){ memset(&all[na],0,sizeof(BmTr));
            for(int q=0;q<10;q++)all[na].cfg[q]=tr[t][q];
            all[na].hdr=tr[t][9]?32:tr[t][8]?31:30; na++; }
        if(getenv("HP_HOLES3")&&atoi(getenv("HP_HOLES3")))
            for(int t=0;t<3;t++){ memset(&all[na],0,sizeof(BmTr));
                for(int q=0;q<12;q++)all[na].cfg[q]=trials_h3s[t][q];
                all[na].hdr=35; na++; }
        if(getenv("HP_FLATCLOSE")&&atoi(getenv("HP_FLATCLOSE")))
            for(int t=0;t<3;t++){ memset(&all[na],0,sizeof(BmTr));
                for(int q=0;q<12;q++)all[na].cfg[q]=trials_fcs[t][q];
                all[na].hdr=36; na++; }
        if(getenv("HP_TEMPGEN")&&atoi(getenv("HP_TEMPGEN")))
            for(int t=0;t<3;t++){ memset(&all[na],0,sizeof(BmTr));
                for(int q=0;q<12;q++)all[na].cfg[q]=trials_tgs[t][q];
                all[na].hdr=36; na++; }
        int band=h/64; if(band<4)band=4;
        int sh=band*4;
        uint32_t *samp=malloc((size_t)w*sh*4);
        for(int b=0;b<4;b++){
            int y0=(h-band)*b/3;
            memcpy(samp+(size_t)b*band*w,px+(size_t)y0*w,
                   (size_t)band*w*4); }
        size_t scout_best=0;
        for(int t=0;t<na;t++){
            size_t len=0;
            if(t>=5&&hp_budget_exceeded("bitmix-scout",0)){
                all[t].score=(size_t)-1/2; continue; }
            uint8_t *p=bitmix_encode_cfg(samp,w,sh,
                all[t].cfg[0],all[t].cfg[1],all[t].cfg[2],all[t].cfg[3],
                all[t].cfg[4],all[t].cfg[5],all[t].cfg[6],all[t].cfg[7],
                all[t].cfg[8],all[t].cfg[9],all[t].cfg[10],all[t].cfg[11],
                mask,scout_best,&len,0);
            all[t].score=p?len:scout_best;
            if(p&&(!scout_best||len<scout_best))scout_best=len;
            free(p);
            fprintf(stderr,"cand bitmix scout t%d hdr%d score=%zu\\n",
                    t,all[t].hdr,all[t].score); }
        free(samp);
        int order[24]; for(int t=0;t<na;t++)order[t]=t;
        for(int i=0;i<na;i++)for(int j=i+1;j<na;j++)
            if(all[order[j]].score<all[order[i]].score){
                int tmp=order[i];order[i]=order[j];order[j]=tmp; }
        int K=hp_env_int("HP_BITMIX_SCOUT_K",5);
        if(K>na)K=na; if(K<1)K=1;
        uint8_t *sbest=NULL; size_t sbest_len=0; int sbest_hdr=30;
        for(int oi=0;oi<K;oi++){
            int t=order[oi];
            if(oi&&hp_budget_exceeded("bitmix-scout-trial",0))break;
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                all[t].cfg[0],all[t].cfg[1],all[t].cfg[2],all[t].cfg[3],
                all[t].cfg[4],all[t].cfg[5],all[t].cfg[6],all[t].cfg[7],
                all[t].cfg[8],all[t].cfg[9],all[t].cfg[10],all[t].cfg[11],
                mask,sbest&&(!host_limit||sbest_len<host_limit)
                     ?sbest_len:host_limit,&len,0);
            fprintf(stderr,"cand bitmix scout-full rank%d t%d hdr%d "
                    "size=%zu\\n",oi,t,all[t].hdr,p?len+9:0);
            if(p&&(!sbest||len<sbest_len)){ free(sbest); sbest=p;
                sbest_len=len; sbest_hdr=all[t].hdr; }
            else free(p); }
        *out_len=sbest_len;
        if(hdr3)*hdr3=sbest_hdr;
        return sbest; }"""),
])
# ---------- v3: rate-curve projected abort + scout fixes ----------
patch('holopress6.c', [
("""static long g_proj_aborts=0;
static int hp_proj_abort(size_t out_len,size_t done,size_t total,
                         size_t limit){
    if(!hp_timeoutfix()||limit<8192||!total||done<total/16) return 0;
    double f=(double)done/(double)total;
    const char*ea=getenv("HP_PROJ_A"),*eb=getenv("HP_PROJ_B");
    double margin=1.0+(ea?atof(ea):0.6)*(1.0-f)+(eb?atof(eb):0.02);
    if(getenv("HP_PROJ_TRACE"))
        fprintf(stderr,"proj f=%.3f out=%zu limit=%zu ratio=%.4f "
                "margin=%.4f\\n",f,out_len,limit,
                (double)out_len/((double)limit*f),margin);
    if((double)out_len>(double)limit*f*margin){""",
 """static long g_proj_aborts=0;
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
                "ratio=%.4f margin=%.4f\\n",f,ef,out_len,limit,
                (double)out_len/((double)limit*ef),margin);
    if((double)out_len>(double)limit*ef*margin+64){"""),
# call rate curve after fread in main encode
("""        if(fread(px,4,n,stdin)!=n){ fprintf(stderr,"short input\\n"); return 1; }""",
 """        if(fread(px,4,n,stdin)!=n){ fprintf(stderr,"short input\\n"); return 1; }
        hp_rate_curve(px,w,h);"""),
])

patch('bitmix.inc.c', [
# scout: 8 bands, no limit (true sample sizes for ranking)
("""        int band=h/64; if(band<4)band=4;
        int sh=band*4;
        uint32_t *samp=malloc((size_t)w*sh*4);
        for(int b=0;b<4;b++){
            int y0=(h-band)*b/3;
            memcpy(samp+(size_t)b*band*w,px+(size_t)y0*w,
                   (size_t)band*w*4); }
        size_t scout_best=0;
        for(int t=0;t<na;t++){
            size_t len=0;
            if(t>=5&&hp_budget_exceeded("bitmix-scout",0)){
                all[t].score=(size_t)-1/2; continue; }
            uint8_t *p=bitmix_encode_cfg(samp,w,sh,
                all[t].cfg[0],all[t].cfg[1],all[t].cfg[2],all[t].cfg[3],
                all[t].cfg[4],all[t].cfg[5],all[t].cfg[6],all[t].cfg[7],
                all[t].cfg[8],all[t].cfg[9],all[t].cfg[10],all[t].cfg[11],
                mask,scout_best,&len,0);
            all[t].score=p?len:scout_best;
            if(p&&(!scout_best||len<scout_best))scout_best=len;
            free(p);""",
 """        int band=h/128; if(band<1)band=1;
        int sh=band*8;
        uint32_t *samp=malloc((size_t)w*sh*4);
        for(int b=0;b<8;b++){
            int y0=(h-band)*b/7;
            memcpy(samp+(size_t)b*band*w,px+(size_t)y0*w,
                   (size_t)band*w*4); }
        for(int t=0;t<na;t++){
            size_t len=0;
            if(t>=5&&hp_budget_exceeded("bitmix-scout",0)){
                all[t].score=(size_t)-1/2; continue; }
            uint8_t *p=bitmix_encode_cfg(samp,w,sh,
                all[t].cfg[0],all[t].cfg[1],all[t].cfg[2],all[t].cfg[3],
                all[t].cfg[4],all[t].cfg[5],all[t].cfg[6],all[t].cfg[7],
                all[t].cfg[8],all[t].cfg[9],all[t].cfg[10],all[t].cfg[11],
                mask,0,&len,0);
            all[t].score=p?len:(size_t)-1/2;
            free(p);"""),
# full: continue until K completions (scout misrank protection)
("""        uint8_t *sbest=NULL; size_t sbest_len=0; int sbest_hdr=30;
        for(int oi=0;oi<K;oi++){""",
 """        uint8_t *sbest=NULL; size_t sbest_len=0; int sbest_hdr=30;
        int ncomp=0;
        for(int oi=0;oi<na&&ncomp<K;oi++){"""),
("""            if(p&&(!sbest||len<sbest_len)){ free(sbest); sbest=p;
                sbest_len=len; sbest_hdr=all[t].hdr; }
            else free(p); }""",
 """            if(p)ncomp++;
            if(p&&(!sbest||len<sbest_len)){ free(sbest); sbest=p;
                sbest_len=len; sbest_hdr=all[t].hdr; }
            else free(p); }"""),
])
# ---------- v5: bitmix continue-until-beat + longmatch gate ----------
patch('bitmix.inc.c', [
("""        for(int oi=0;oi<na&&ncomp<K;oi++){""",
 """        for(int oi=0;oi<na&&(ncomp<K||!sbest||
                (host_limit&&sbest_len>=host_limit));oi++){"""),
])
patch('holopress6.c', [
("""                fprintf(stderr,"cand longmatch gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);""",
 """                if(go&&hp_budget_exceeded("longmatch",0.45)) go=0;
                fprintf(stderr,"cand longmatch gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);"""),
])

print('done')
