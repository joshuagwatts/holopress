#!/usr/bin/env python3
"""CPU-gate lane patch: merge6 sources (*.orig pristine) -> candidate.
Asserted replacements, atomic writes. HP_CPUGATE=1 master opt-in;
HP_CPUGATE_<NAME>=0 disables one gate (ablation). Without HP_CPUGATE
the candidate is byte-identical to merge6 (compat-checked).
Gates (all encoder-only; no format/decoder change):
 MIXG   ansG/cur gate 35%->12% + sequential trial stops + exact
        grayscale xf0==xf1 duplicate skip
 GSWEEP archive G-sweep scout (fast-G first, sweep only if it beats
        every other mode) enabled under cpugate
 GGATE  >1MP G scout (cap64/chain2/iter1) enabled under cpugate
 MODES  low-bpp (D<1/8 B/px) skip A/C/E/F; B only if D<n/16
 CJXL   archive scout-est gate (archive threshold 1.70: est/actual
        hit 1.65 on flat-art-1, the archive cjxl winner; 1.02 lost
        +3608 B there) + cfg1 sequential stop
 FLAT2  probe-only (uniq<=16384); RECOMP skip big-gate partial pal
 VS2    gate ansG<=best*1.02 + fused only if plain<=hint*0.90
 CATH   sequential trial stops; JCASC skip when cath will run
 CASC2  cascgctx/alpha2 trial1 stop when trial0 cannot flip cur
 PHOTO  sample gate f 1.90->1.35; FITPRED cur>0.75 B/px
 SEARCH skip when mixg enabled (subsumed, merge6 RESULTS)
"""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))

_seen = set()
def patch(fname, pairs):
    # merge7 adaptation: stack on the esc/kodak2/longmatch candidate
    # already written by earlier lane patches, not pristine .orig
    # (regen.sh restores pristine merge6 before the chain).
    srcfile = fname
    _seen.add(fname)
    src = open(os.path.join(BASE, srcfile)).read()
    for old, new in pairs:
        assert src.count(old) == 1, (fname, old[:90], src.count(old))
        src = src.replace(old, new)
    tmp = os.path.join(BASE, fname + ".tmp")
    with open(tmp, "w") as f:
        f.write(src)
    os.replace(tmp, os.path.join(BASE, fname))
    print("patched", fname, len(pairs), "hunks")

patch("holopress6.c", [
# --- helper ---
("""/* band sample for scout trials: 4 horizontal bands, ~h/8 rows total.""",
 """/* ---- cpugate gates (work-cpugate): HP_CPUGATE=1 master opt-in,
   HP_CPUGATE_<NAME>=0 disables one gate. Encoder-only trial spend;
   no format change. g_cpugate_cur = tournament cur_best hint for
   sequential trial stops (0 = unknown, no stop). ---- */
static int hp_cpugate(const char*name){
    const char*e=getenv("HP_CPUGATE"); if(!e||!atoi(e)) return 0;
    char buf[64]; snprintf(buf,sizeof(buf),"HP_CPUGATE_%s",name);
    e=getenv(buf); return !e||atoi(e)!=0; }
static size_t g_cpugate_cur=0;
/* band sample for scout trials: 4 horizontal bands, ~h/8 rows total."""),
# --- GSWEEP ---
("""    if(hp_scout_gate("GSWEEP",3)&&g_g_sweep_hint){""",
 """    if((hp_scout_gate("GSWEEP",3)||hp_cpugate("GSWEEP"))&&g_g_sweep_hint){"""),
# --- MODES: flags + planes/litcost/head guards ---
("""        int16_t *planes[NCH];
        for(int c=0;c<NCH;c++) planes[c]=malloc(n*2);
        for(size_t i=0;i<n;i++) px_to_planes(px[i],planes,i);

        /* per-pixel literal cost estimate, bits*10, for token choice */
        int *litcost=malloc(n*4);
        for(size_t i=0;i<n;i++){""",
 """        /* cpugate MODES: at D<1/8 B/px modes A/C/E/F never win or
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
            fprintf(stderr,"cpugate modes lowbpp=%d bgate=%d d=%zu n=%zu\\n",
                    cg_modes,cg_bgate,d_best_len,n);
        int cg_run_b=hp_mode('B')&&!cg_bgate&&(!getenv("HP_BGATE")||
                    d_best_len<n/(size_t)atoi(getenv("HP_BGATE")));
        int cg_planes=cg_a||cg_c||cg_e||cg_f||cg_run_b;
        int16_t *planes[NCH];
        for(int c=0;c<NCH;c++) planes[c]=cg_planes?malloc(n*2):NULL;
        if(cg_planes) for(size_t i=0;i<n;i++) px_to_planes(px[i],planes,i);

        /* per-pixel literal cost estimate, bits*10, for token choice */
        int *litcost=malloc((cg_a||cg_e)?n*4:4);
        for(size_t i=0;(cg_a||cg_e)&&i<n;i++){"""),
("""        int32_t *head=malloc((1<<HBITS)*4), *prev=malloc(n*4);
        for(int i=0;i<(1<<HBITS);i++) head[i]=-1;""",
 """        int32_t *head=malloc((1<<HBITS)*4),
                *prev=malloc((cg_a||cg_e)?n*4:4);
        for(int i=0;i<(1<<HBITS);i++) head[i]=-1;"""),
("""        Event *events=malloc(sizeof(Event)*(hp_mode('E')?n+1:1)); size_t nev=0;""",
 """        Event *events=malloc(sizeof(Event)*(cg_e?n+1:1)); size_t nev=0;"""),
("""        if(!hp_mode('A')&&!hp_mode('E')) e.out_len=(size_t)-1/2;
        while(i<n&&(hp_mode('A')||hp_mode('E'))){""",
 """        if(!cg_a&&!cg_e) e.out_len=(size_t)-1/2;
        while(i<n&&(cg_a||cg_e)){"""),
("""        if(hp_mode('A')||hp_mode('E')) for(int k=0;k<5;k++) enc_shift(&e);
        if(!hp_mode('A')) e.out_len=(size_t)-1/2;""",
 """        if(cg_a||cg_e) for(int k=0;k<5;k++) enc_shift(&e);
        if(!cg_a) e.out_len=(size_t)-1/2;"""),
("""        int run_b=hp_mode('B')&&(!getenv("HP_BGATE")||
                    d_best_len<n/(size_t)atoi(getenv("HP_BGATE")));""",
 """        int run_b=hp_mode('B')&&!cg_bgate&&(!getenv("HP_BGATE")||
                    d_best_len<n/(size_t)atoi(getenv("HP_BGATE")));"""),
("""        if(hp_mode('C')) for(int ch=0;ch<NCH;ch++){""",
 """        if(cg_c) for(int ch=0;ch<NCH;ch++){"""),
("""        if(hp_mode('C')) for(int k=0;k<5;k++) enc_shift(&ec);""",
 """        if(cg_c) for(int k=0;k<5;k++) enc_shift(&ec);"""),
("""        uint8_t *ansE=NULL; size_t ansE_len=hp_mode('E')?0:(size_t)-1/2; int ansE_k=0;
        if(hp_mode('E')) {""",
 """        uint8_t *ansE=NULL; size_t ansE_len=cg_e?0:(size_t)-1/2; int ansE_k=0;
        if(cg_e) {"""),
("""        uint8_t *ansF=NULL; size_t ansF_len=hp_mode('F')?0:(size_t)-1/2; int ansF_k=0;
        if(hp_mode('F')) {""",
 """        uint8_t *ansF=NULL; size_t ansF_len=cg_f?0:(size_t)-1/2; int ansF_k=0;
        if(cg_f) {"""),
# --- GGATE ---
("""        int scout_ggate=hp_mode('G')&&hp_scout_gate("GGATE",3)&&
            n>1048576&&g_g_sweep_hint&&getenv("HP_GONLY");""",
 """        int scout_ggate=hp_mode('G')&&(hp_scout_gate("GGATE",3)||
            hp_cpugate("GGATE"))&&
            n>1048576&&g_g_sweep_hint&&getenv("HP_GONLY")&&!force_g;"""),
# --- FLAT2 probe-only ---
("""                double hit=0; int go=probe!=NULL||flat2_scout(px,w,h,&hit);""",
 """                double hit=0; int go=probe!=NULL||flat2_scout(px,w,h,&hit);
                if(go&&!probe&&hp_cpugate("FLAT2")&&
                   !(getenv("HP_CAND")&&strstr(getenv("HP_CAND"),"flat2"))){
                    go=0;
                    fprintf(stderr,"cpugate flat2 skip probe-closed hit=%.3f\\n",hit); }"""),
# --- RECOMP skip big-gate ---
("""            if(hp_cand("recomp")&&
               !(hp_scout_gate("RECOMP",1)&&(g_tier==1||probe))&&
               !(hp_scout2()&&g_tier==2&&probe&&uniq_np<=4096)){""",
 """            if(hp_cand("recomp")&&
               !(hp_cpugate("RECOMP")&&!probe&&
                 !(getenv("HP_CAND")&&strstr(getenv("HP_CAND"),"recomp")))&&
               !(hp_scout_gate("RECOMP",1)&&(g_tier==1||probe))&&
               !(hp_scout2()&&g_tier==2&&probe&&uniq_np<=4096)){"""),
# --- CJXL scout archive + sequential cfg1 ---
("""                int scout=hp_env_int("HP_CJXL_SCOUT",0);
                int gate=(scout==1)||(scout==0&&g_tier==1);
                double est=0; int go=1;
                if(gate){
                    est=cj_scout_est_bytes(px,w,h);
                    go=est<best_len*1.02;""",
 """                int scout=hp_env_int("HP_CJXL_SCOUT",0);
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
                                     ?1.70:1.02);"""),
("""                  int ncfg=(g_tier==0&&!getenv("HP_CJXL_PREVMODE"))?2:1;
                  for(int ci=0;ci<ncfg;ci++){
                    size_t len=0;
                    uint8_t *p=cj_encode_cfg(px,w,h,63,ci,&len);""",
 """                  int ncfg=(g_tier==0&&!getenv("HP_CJXL_PREVMODE"))?2:1;
                  size_t cj_first=0;
                  for(int ci=0;ci<ncfg;ci++){
                    /* cpugate: cfg1 improves cfg0 by <=8.3% corpus;
                       skip when cfg0 cannot flip best_len */
                    if(ci&&hp_cpugate("CJXL")&&cj_first>best_len*110/100){
                        fprintf(stderr,"cpugate cjxl skip cfg1 first=%zu best=%zu\\n",
                                cj_first,best_len+9); break; }
                    size_t len=0;
                    uint8_t *p=cj_encode_cfg(px,w,h,63,ci,&len);
                    if(!ci) cj_first=p?len+9:0;"""),
# --- VS2 gate tighten ---
("""            if(vs2_enabled()&&(getenv("HP_VS2_NOGATE")||
               (ansG_len<best_len*11/10&&best_len*16>=n&&best_len<=2*n&&(g_tier==0||n<=1048576)))){""",
 """            if(vs2_enabled()&&(getenv("HP_VS2_NOGATE")||
               (ansG_len<(hp_cpugate("VS2")?best_len*102/100:best_len*11/10)&&best_len*16>=n&&best_len<=2*n&&(g_tier==0||n<=1048576)))){"""),
# --- CASC2 cur hints ---
("""                if(cascgctx_enabled()&&go&&""",
 """                g_cpugate_cur=cand&&cand_len<best_len?cand_len:best_len;
                if(cascgctx_enabled()&&go&&"""),
("""                if(alpha2_enabled()&&go&&""",
 """                g_cpugate_cur=cand&&cand_len<best_len?cand_len:best_len;
                if(alpha2_enabled()&&go&&"""),
# --- JCASC skip when cath will run ---
("""                if(go&&hp_scout_gate("JCASCGATE",1)&&
                   !getenv("HP_JCASC_NOGATE")&&
                   !vs2_cand_len){
                    go=0;
                    fprintf(stderr,"scout2 jcasc skip vs2=%zu cur=%zu\\n",
                            vs2_cand_len,cur_best); }""",
 """                if(go&&hp_scout_gate("JCASCGATE",1)&&
                   !getenv("HP_JCASC_NOGATE")&&
                   !vs2_cand_len){
                    go=0;
                    fprintf(stderr,"scout2 jcasc skip vs2=%zu cur=%zu\\n",
                            vs2_cand_len,cur_best); }
                /* cpugate: jcasc never beats cath on corpus; skip
                   jcasc when the cath gate will open anyway */
                if(go&&hp_cpugate("JCASC")&&!getenv("HP_JCASC_NOGATE")&&
                   cath_enabled()&&g_casc_host_hint!=0&&casc_len&&
                   casc_len<=cur_best*108/100){
                    go=0;
                    fprintf(stderr,"cpugate jcasc skip cath-runs casc=%zu cur=%zu\\n",
                            casc_len+9,cur_best+9); }"""),
# --- CATH sequential stops ---
("""                    for(int ti=0;ti<ntr;ti++){
                        size_t len=0;
                        uint8_t *p=cath_encode_cfg(px,w,h,
                                                   &ctrials[ti],&len);""",
 """                    size_t cath_best=0;
                    for(int ti=0;ti<ntr;ti++){
                        /* cpugate sequential: trial1 improves trial0
                           <=1.6% corpus, trial2 <=0.45%; skip a trial
                           that cannot flip cur_best */
                        if(ti==1&&hp_cpugate("CATH")&&cath_best&&
                           cath_best>cur_best*103/100){
                            fprintf(stderr,"cpugate cath skip trial1 best=%zu cur=%zu\\n",
                                    cath_best+9,cur_best+9); continue; }
                        if(ti==2&&hp_cpugate("CATH")&&cath_best&&
                           cath_best>cur_best*1006/1000){
                            fprintf(stderr,"cpugate cath skip trial2 best=%zu cur=%zu\\n",
                                    cath_best+9,cur_best+9); continue; }
                        size_t len=0;
                        uint8_t *p=cath_encode_cfg(px,w,h,
                                                   &ctrials[ti],&len);
                        if(p&&(!cath_best||len<cath_best)) cath_best=len;"""),
# --- PHOTO sample f ---
("""                    double f=hp_env_int("HP_SCOUT2_PHOTOSAMPLE_F",190)/100.0;""",
 """                    double f=hp_env_int("HP_SCOUT2_PHOTOSAMPLE_F",
                                        hp_cpugate("PHOTO")?135:190)/100.0;"""),
# --- FITPRED bpp gate ---
("""                int go=getenv("HP_FP_NOGATE")!=NULL||
                       cur_best*(g_tier==0?4:2)>n;
                /* merge5 scout gate: fitpred win class is varying-""",
 """                int go=getenv("HP_FP_NOGATE")!=NULL||
                       (hp_cpugate("FITPRED")?cur_best*4>n*3
                                             :cur_best*(g_tier==0?4:2)>n);
                /* merge5 scout gate: fitpred win class is varying-"""),
# --- MIXG gate 12% + cur hint ---
("""                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gate_pct=hp_env_int("HP_MIXG_GATE",35);""",
 """                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                /* cpugate: mixg winners ansG/cur<=1.089, near-miss
                   <=1.103, dropped losers >=1.146 corpus; 35->12 */
                int gate_pct=hp_env_int("HP_MIXG_GATE",
                                        hp_cpugate("MIXG")?12:35);
                g_cpugate_cur=cur_best;"""),
# --- SEARCH skip when mixg enabled ---
("""            if(hp_search()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                size_t slen=0;""",
 """            if(hp_search()&&g_tier!=2&&hp_cpugate("SEARCH")&&
               mix_enabled()&&!getenv("HP_SEARCH")&&
               !getenv("HP_SEARCH_FORCE"))
                fprintf(stderr,"cpugate search skip mixg-on\\n");
            else if(hp_search()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                size_t slen=0;"""),
])

patch("mixg.inc.c", [
# pass-size instrumentation (stderr, env only)
# merge7: anchor adapted to longmatch g_lm_collect best-update block
("""        if(!best||len<best_len){ free(best); best=p; best_len=len;
            if(g_lm_collect){ free(g_lm_ev); g_lm_ev=ev; g_lm_nev=nev; }
            else free(ev); }
        else { free(p); free(ev); }
        if(pass+1>=passes) break;""",
 """        if(getenv("HP_MIXG_PASSLOG"))
            fprintf(stderr,"mixg pass xf%d pass%d size=%zu\\n",
                    cfg.xf,pass,len+9);
        if(!best||len<best_len){ free(best); best=p; best_len=len;
            if(g_lm_collect){ free(g_lm_ev); g_lm_ev=ev; g_lm_nev=nev; }
            else free(ev); }
        else { free(p); free(ev); }
        if(pass+1>=passes) break;"""),
# sequential trial stops + grayscale duplicate
("""    uint8_t *best=NULL; size_t best_len=0;
    for(int ti=0;ti<ntr;ti++){
        const MixCfg*c=present?&env_cfg:&trials[ti];
        if(!mix_cfg_valid(c)) continue;""",
 """    uint8_t *best=NULL; size_t best_len=0;
    /* cpugate: exact grayscale => xf0/xf1 planes identical
       (YCoCg y=g,co=cg=0; SG g,r-g=0,b-g=0), trial1 is a duplicate */
    int cg_gray=0;
    if(hp_cpugate("MIXG")&&!present&&ntr>1){
        cg_gray=1; size_t nn=(size_t)w*h;
        for(size_t i=0;i<nn;i++){ uint32_t p=px[i];
            if((p&0xFF)!=((p>>8)&0xFF)||(p&0xFF)!=((p>>16)&0xFF)){
                cg_gray=0; break; } }
        if(cg_gray) fprintf(stderr,"cpugate mixg grayscale xf1 dup\\n");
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
                fprintf(stderr,"cpugate mixg skip trial2 best=%zu cur=%zu\\n",
                        best_len+9,g_cpugate_cur+9); continue; }
            if(ti>=2&&best_len>g_cpugate_cur*1045/1000){
                fprintf(stderr,"cpugate mixg stop ti%d best=%zu cur=%zu\\n",
                        ti,best_len+9,g_cpugate_cur+9); break; }
            if(ntr==2&&ti==1&&best_len>g_cpugate_cur*1045/1000){
                fprintf(stderr,"cpugate mixg stop ti1 best=%zu cur=%zu\\n",
                        best_len+9,g_cpugate_cur+9); break; }
        }"""),
])

patch("vs2.inc.c", [
("""    int fused_gate=hp_env_int("HP_VS2_FUSED_GATE",0);
    for(int phase=0;phase<2;phase++){
        if(phase==1){
            int go=fused_gate<0||!g_vs2_best_hint||!best||""",
 """    /* cpugate: fused cfgs only when plain VS2 already <=0.90*hint
       (cathedral plain/hint 0.91-0.99, fused gain <=0.7% there;
       alpha-photo/cathedral 0.83/0.90 keep fused) */
    int fused_gate=hp_env_int("HP_VS2_FUSED_GATE",
                              hp_cpugate("VS2")?-10:0);
    for(int phase=0;phase<2;phase++){
        if(phase==1){
            int go=fused_gate<=-100||!g_vs2_best_hint||!best||"""),
])

patch("cascade.inc.c", [
("""    const char *list=getenv("HP_CASCGCTX_CFGS");
    if(!list) list=hp_scout_gate("CASCGCTX1",3)?"62":"62,53";
    char buf[96]; snprintf(buf,sizeof(buf),"%s",list);
    uint8_t *best=NULL; size_t best_len=0;
    for(char *tok=strtok(buf,",");tok;tok=strtok(NULL,",")){""",
 """    const char *list=getenv("HP_CASCGCTX_CFGS");
    int cg_default=!list;
    if(!list) list=hp_scout_gate("CASCGCTX1",3)?"62":"62,53";
    char buf[96]; snprintf(buf,sizeof(buf),"%s",list);
    uint8_t *best=NULL; size_t best_len=0;
    for(char *tok=strtok(buf,",");tok;tok=strtok(NULL,",")){
        /* cpugate: g53 improves g62 <=0.16% corpus; skip trial1
           when it cannot flip cur */
        if(best&&cg_default&&hp_cpugate("CASC2")&&g_cpugate_cur&&
           best_len>g_cpugate_cur*1003/1000){
            fprintf(stderr,"cpugate cascgctx skip trial1 best=%zu cur=%zu\\n",
                    best_len+9,g_cpugate_cur+9); break; }"""),
("""    uint8_t *best=NULL; size_t best_len=0;
    for(int i=0;i<ntr;i++){
        CascCfg c=casc_trial_cfgs[0]; c.host_adapt=4; c.gctx=gs[i];""",
 """    uint8_t *best=NULL; size_t best_len=0;
    for(int i=0;i<ntr;i++){
        if(best&&!getenv("HP_ALPHA2_TRIALS")&&hp_cpugate("CASC2")&&
           g_cpugate_cur&&best_len>g_cpugate_cur*1003/1000){
            fprintf(stderr,"cpugate alpha2 skip trial1 best=%zu cur=%zu\\n",
                    best_len+9,g_cpugate_cur+9); break; }
        CascCfg c=casc_trial_cfgs[0]; c.host_adapt=4; c.gctx=gs[i];"""),
])

patch("holopress6.c", [
# GGATE scout pollution fix: HP_MATCHCAP/HP_CHAIN were cached in
# function statics on first g_prep, so the cap64/chain2 scout poisoned
# every later G/mixg prep in the process (flat-ui-12 fast G 112515 ->
# 145508, mixg 95810 -> 111228). Read them per g_prep into TLS vars;
# env is constant outside the scout, so non-GGATE bytes unchanged.
("""static _Thread_local int g_fast=-1;""",
 """static _Thread_local int g_fast=-1;
static _Thread_local int g_matchcap=0, g_chain=-1; /* per-g_prep env */"""),
("""static void g_prep(GPrep *g, uint32_t *px, int w, int h){
    size_t n=(size_t)w*h;""",
 """static void g_prep(GPrep *g, uint32_t *px, int w, int h){
    g_matchcap=hp_env_int("HP_MATCHCAP",0);
    g_chain=hp_env_int("HP_CHAIN",-1);
    size_t n=(size_t)w*h;"""),
("""                { static int _mc=-2; if(_mc==-2)_mc=hp_env_int("HP_MATCHCAP",0);
                  if(_mc>0&&(size_t)_mc<maxlen)maxlen=_mc; }
                size_t len=match_len(px,i-dist,i,maxlen);""",
 """                if(g_matchcap>0&&(size_t)g_matchcap<maxlen)maxlen=g_matchcap;
                size_t len=match_len(px,i-dist,i,maxlen);"""),
("""            { static int _chain=-2; if(_chain==-2)_chain=hp_env_int("HP_CHAIN",-1);
              int chain_lim=_chain>=0?_chain:(g_fast?32:256);""",
 """            { int chain_lim=g_chain>=0?g_chain:(g_fast?32:256);"""),
("""                    { static int _mc=-2; if(_mc==-2)_mc=hp_env_int("HP_MATCHCAP",0);
                      if(_mc>0&&(size_t)_mc<maxlen)maxlen=_mc; }
                    size_t len=match_len(px,cand,i,maxlen);""",
 """                    if(g_matchcap>0&&(size_t)g_matchcap<maxlen)maxlen=g_matchcap;
                    size_t len=match_len(px,cand,i,maxlen);"""),
])

patch("holopress6.c", [
("""            if(sl>=g_g_sweep_hint) scout_ggate=2;""",
 """            if(sl>=g_g_sweep_hint*(size_t)hp_env_int("HP_CPUGATE_GGATE_PCT",100)/100)
                scout_ggate=2;"""),
])
print("done")
