#!/usr/bin/env python3
"""Scout2 gates on merge4+profile source (merge5 copy: HP_MERGE5=1
defaults scout level 2, HP_SCOUT2 overrides). HP_SCOUT2:
  0 = merge4 exactly (all gates off)
  1 = fast-tier gates (corpus size-preserving, measured)
  2 = + archive-tier gates (corpus size-preserving, measured)
  3 = turbo: extra fast tradeoffs (measured size delta, may be >0)
Per-gate override HP_SCOUT2_<NAME>=0|1 forces off/on (ablation).
Edit tier: only exact-duplicate recomp skip (uniq<=4096).
Format unchanged; decoder untouched."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(fname, pairs):
    p = os.path.join(BASE, fname)
    s = open(p).read()
    for old, new in pairs:
        if new in s:
            continue
        assert old in s, (fname, old[:90])
        assert s.count(old) == 1, (fname, "multi", old[:90], s.count(old))
        s = s.replace(old, new)
    tmp = p + ".tmp"
    open(tmp, "w").write(s)
    os.replace(tmp, p)
    print("patched", fname)

HELPER = '''
/* ---- scout2 gates (work-scout2) ---- */
static int hp_scout2(void){ const char*e=getenv("HP_SCOUT2");
    if(e) return atoi(e);
    /* merge5: HP_MERGE5=1 enables scout level 2 (fast gates +
       archive gates); HP_SCOUT2=0/1/3 overrides (3=turbo, measured
       size tradeoff, never default). Plain/HP_MERGE4: scout off. */
    return (getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5")))?2:0; }
static int hp_tier_env(void){ const char*t=getenv("HP_TIER");
    return (t&&!strcmp(t,"fast"))?1:(t&&!strcmp(t,"edit"))?2:0; }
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
static size_t g_flat2_cur_hint=0; /* scout flat2 DP gate hint */
'''

patch("holopress6.c", [
    # helper after hp_prof
    ('''    hp_prof_last=now;
}''',
     '''    hp_prof_last=now;
}''' + HELPER),

    # --- flat2 vars + DP greedy gate (flat2_encode) ---
    ('''    static const int defvars[]={20,43,44,111,112,113,114};
    static const int fastvars[]={20,43,111,112,114};''',
     '''    static const int defvars[]={20,43,44,111,112,113,114};
    static const int fastvars[]={20,43,111,112,114};
    /* scout2: var43 never wins fast (greedy gate_len from var20,
       permissive-only downstream); archive drop 43/44/111 (113=100+DP
       covers 111=74+DP on corpus; gate_len from var20) */
    static const int scoutfastvars[]={20,111,112,114};
    static const int scoutdefvars[]={20,112,113,114};'''),
    ('''    else if(g_tier==1){ vars=dp_off?oldfast:fastvars; nv=5; }''',
     '''    else if(g_tier==1){ vars=dp_off?oldfast:
        (hp_scout_gate("FLAT2VARS",1)?scoutfastvars:fastvars);
        nv=dp_off?5:(hp_scout_gate("FLAT2VARS",1)?4:5); }
    else if(g_tier==0&&!dp_off&&hp_scout_gate("FLAT2VARS",2)){
        vars=scoutdefvars; nv=4; }'''),
    # DP gate: vars are ordered greedy-first; once a greedy var is done,
    # skip DP vars if min-greedy > cur_hint*1.08 (DP gain <=~5% corpus).
    # g_flat2_gate_len at that point = min greedy blob so far.
    ('''    uint8_t *best=NULL; size_t best_len=0; int best_var=-1;
    for(int vi=0;vi<nv;vi++){
        int var=vars[vi];''',
     '''    uint8_t *best=NULL; size_t best_len=0; int best_var=-1;
    for(int vi=0;vi<nv;vi++){
        int var=vars[vi];
        if(var>=111&&only<0&&hp_scout_gate("FLAT2DP",1)&&
           g_flat2_cur_hint&&g_flat2_gate_len&&
           g_flat2_gate_len>g_flat2_cur_hint*108/100){
            fprintf(stderr,"scout2 flat2 DP skip var%d greedy=%zu cur=%zu\\n",
                    var,g_flat2_gate_len,g_flat2_cur_hint);
            continue; }'''),

    # --- pal/flat skip when flat2 will run (not edit: pal wins there) ---
    ('''            if(probe&&hp_cand("pal")){''',
     '''            int scout_palflat=hp_scout_gate("PALFLAT",1)&&hp_cand("flat2");
            if(scout_palflat)
                fprintf(stderr,"scout2 pal/flat skip (flat2 runs)\\n");
            if(probe&&hp_cand("pal")&&!scout_palflat){'''),
    ('''            if(probe&&hp_cand("flat")){''',
     '''            if(probe&&hp_cand("flat")&&!scout_palflat){'''),
    # flat2 cur hint
    ('''            if(hp_cand("flat2")){
                double hit=0; int go=probe!=NULL||flat2_scout(px,w,h,&hit);''',
     '''            if(hp_cand("flat2")){
                g_flat2_cur_hint=best_len;
                if(cand&&cand_len<g_flat2_cur_hint)
                    g_flat2_cur_hint=cand_len;
                double hit=0; int go=probe!=NULL||flat2_scout(px,w,h,&hit);'''),

    # --- recomp: fast skip all; archive skip probe-dup; edit exact dup ---
    ('''            if(hp_cand("recomp")){
                int m=hp_env_int("HP_CJPAL",2);''',
     '''            if(hp_cand("recomp")&&
               !(hp_scout_gate("RECOMP",1)&&(g_tier==1||probe))&&
               !(hp_scout2()&&g_tier==2&&probe&&uniq_np<=4096)){
                int m=hp_env_int("HP_CJPAL",2);'''),

    # --- cjxl fast: skip varying alpha (scout est unreliable there) ---
    ('''            if(hp_cand("cjxl")){
                int scout=hp_env_int("HP_CJXL_SCOUT",0);''',
     '''            if(hp_cand("cjxl")&&
               !(hp_scout_gate("CJXL",1)&&g_tier==1&&const_alpha(px,n)<0)){
                int scout=hp_env_int("HP_CJXL_SCOUT",0);'''),

    # --- gctx: only if ansG already below limit ---
    ('''                int go=expl||((g_tier!=0||n>524288)&&ansG_len<=limit*2
                              &&ansG_len*100<=limit*(size_t)(100+gatepct));''',
     '''                int go=expl||((g_tier!=0||n>524288)&&ansG_len<=limit*2
                              &&ansG_len*100<=limit*(size_t)(100+gatepct));
                if(go&&!expl&&hp_scout_gate("GCTX",1)&&ansG_len>=limit){
                    go=0;
                    fprintf(stderr,"scout2 gctx skip ansG=%zu limit=%zu\\n",
                            ansG_len,limit); }'''),

    # --- cascade family: flat2-winning skip + plain-casc skip ---
    ('''                { int dp_active=''',
     '''                if(go&&hp_scout_gate("FLAT2WIN",1)&&cand&&
                   cand_hdr3==13&&flat2_cand_len&&
                   flat2_cand_len<=best_len&&
                   !(const_alpha(px,n)<0&&vs_cand_len&&
                     vs_cand_len<=flat2_cand_len*11/10)&&
                   !(vs2_cand_len&&
                     vs2_cand_len<=flat2_cand_len*105/100)){
                    go=0;
                    fprintf(stderr,"scout2 casc family skip flat2-win flat2=%zu vs=%zu\\n",
                            flat2_cand_len,vs_cand_len); }
                { int dp_active='''),
    # reorder tilegate before plain cascade; skip plain when scout
    ('''                    g_jcasc_casc_len=0;
                    if(!tg_replace){
                        size_t len=0;
                        uint8_t *p=cascade_encode(px,w,h,&len);
                        g_jcasc_casc_len=p?len:0;
                        fprintf(stderr,"cand casc size=%zu\\n",p?len+9:0); hp_prof("cand-casc");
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
                        fprintf(stderr,"cand tilegate size=%zu\\n",p?len+9:0); hp_prof("cand-tilegate");
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=16; cand_hdr8=32;
                            cand_name="tilegate"; }
                        else free(p);
                    }''',
     '''                    g_jcasc_casc_len=0;
                    /* scout2: tilegate first; plain cascade is never
                       family-best when tilegate+cascgctx/jcasc run
                       (corpus), skip it and gate jcasc on tg length */
                    int scout_cascskip=hp_scout_gate("CASCSKIP",1)&&
                        tilegate_enabled()&&!tg_replace;
                    if(tilegate_enabled()){
                        g_tg_flat2_len=flat2_cand_len;
                        g_tg_cur_best=cur_best;
                        size_t len=0;
                        uint8_t *p=tilegate_encode(px,w,h,&len);
                        fprintf(stderr,"cand tilegate size=%zu\\n",p?len+9:0); hp_prof("cand-tilegate");
                        if(scout_cascskip) g_jcasc_casc_len=p?len:0;
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=16; cand_hdr8=32;
                            cand_name="tilegate"; }
                        else free(p);
                    }
                    if(!tg_replace&&!scout_cascskip){
                        size_t len=0;
                        uint8_t *p=cascade_encode(px,w,h,&len);
                        g_jcasc_casc_len=p?len:0;
                        fprintf(stderr,"cand casc size=%zu\\n",p?len+9:0); hp_prof("cand-casc");
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=12; cand_hdr8=0;
                            cand_name="casc"; }
                        else free(p);
                    }'''),
    # cascgctx gate: only if casc/tg within 2.5% of current best
    ('''                if(cascgctx_enabled()&&go&&
                   (getenv("HP_CASCGCTX_NOGATE")||
                    g_casc_host_hint<=0)){''',
     '''                if(cascgctx_enabled()&&go&&
                   (getenv("HP_CASCGCTX_NOGATE")||
                    g_casc_host_hint<=0)&&
                   !(hp_scout_gate("CASCGCTXGATE",1)&&
                     !getenv("HP_CASCGCTX_NOGATE")&&g_jcasc_casc_len&&
                     g_jcasc_casc_len>
                       (cand&&cand_len<best_len?cand_len:best_len)*1025/1000)){'''),

    # --- jcasc gate: vs2 must be current best; 1 trial ---
    ('''                int go=getenv("HP_JCASC_NOGATE")!=NULL||
                       (g_casc_host_hint!=0&&casc_len&&
                        casc_len<=cur_best*(100+gate_pct)/100);''',
     '''                int go=getenv("HP_JCASC_NOGATE")!=NULL||
                       (g_casc_host_hint!=0&&casc_len&&
                        casc_len<=cur_best*(100+gate_pct)/100);
                if(go&&hp_scout_gate("JCASCGATE",1)&&
                   !getenv("HP_JCASC_NOGATE")&&
                   !(vs2_cand_len&&vs2_cand_len<=cur_best)){
                    go=0;
                    fprintf(stderr,"scout2 jcasc skip vs2=%zu cur=%zu\\n",
                            vs2_cand_len,cur_best); }'''),
    # merge5: anchor with JCASC_TRIALS context (cath adds a second ntr)
    ('''                    int ntr=g_tier==0?3:2;
                    if(getenv("HP_JCASC_TRIALS"))''',
     '''                    int ntr=g_tier==0?3:2;
                    if(hp_scout_gate("JCASC1",1)) ntr=1;
                    if(getenv("HP_JCASC_TRIALS"))'''),

    # --- photo cur hint for est gate ---
    ('''                if(go){
                    size_t len=0;
                    uint8_t *p=ph_encode(px,w,h,&len);''',
     '''                if(go){
                    g_photo_cur_best=cur_best;
                    size_t len=0;
                    uint8_t *p=ph_encode(px,w,h,&len);'''),
])

patch("vs2.inc.c", [
    # fused skip fast scout (archive keeps: coffer fused win)
    ('''        int fv=fe?atoi(fe):(((getenv("HP_COMBINE")&&atoi(getenv("HP_COMBINE")))||''',
     '''        int fv=fe?atoi(fe):(hp_scout_gate("VS2FUSED",1)&&hp_tier_env()==1)?0:
            (((getenv("HP_COMBINE")&&atoi(getenv("HP_COMBINE")))||'''),
    # turbo: o2-only plain (fast)
    ('''    if(fast) for(int i=0;i<2;i++){ dflt[i].iter=2; dflt[i].ksweep=0; }
    for(int i=0;i<2&&i<maxcfg;i++) cfgs[n++]=dflt[i];''',
     '''    if(fast) for(int i=0;i<2;i++){ dflt[i].iter=2; dflt[i].ksweep=0; }
    if(fast&&hp_scout_gate("VS2O2",3)){ cfgs[n++]=dflt[1]; return n; }
    for(int i=0;i<2&&i<maxcfg;i++) cfgs[n++]=dflt[i];'''),
])

patch("cascade.inc.c", [
    # tilegate extra-J only when flat2 not already winning
    ('''    int extra_j=host_hint==0&&g_tg_flat2_len&&
        g_tg_flat2_len<=g_tg_cur_best*5/4;''',
     '''    int extra_j=host_hint==0&&g_tg_flat2_len&&
        g_tg_flat2_len<=g_tg_cur_best*5/4;
    if(extra_j&&hp_scout_gate("TGEXTRAJ",1)&&
       g_tg_flat2_len<=g_tg_cur_best){
        extra_j=0;
        fprintf(stderr,"scout2 tilegate extra-j skip flat2=%zu cur=%zu\\n",
                g_tg_flat2_len,g_tg_cur_best); }'''),
    # turbo cascgctx single gctx62
    ('''    const char *list=getenv("HP_CASCGCTX_CFGS");
    if(!list) list="62,53";''',
     '''    const char *list=getenv("HP_CASCGCTX_CFGS");
    if(!list) list=hp_scout_gate("CASCGCTX1",3)?"62":"62,53";'''),
])

patch("photo.inc.c", [
    # est gate: skip finishes if best scout est > cur*1.02
    ('''    for(int i=0;i<nsc;i++)for(int j=i+1;j<nsc;j++)
        if(sc[j].est<sc[i].est){Sc t=sc[i];sc[i]=sc[j];sc[j]=t;}
    int nfull=g_tier==0?3:1;''',
     '''    for(int i=0;i<nsc;i++)for(int j=i+1;j<nsc;j++)
        if(sc[j].est<sc[i].est){Sc t=sc[i];sc[i]=sc[j];sc[j]=t;}
    if(hp_scout_gate("PHOTOEST",1)&&g_photo_cur_best&&nsc&&
       sc[0].est>(double)g_photo_cur_best*1.02){
        fprintf(stderr,"scout2 photo est skip est=%.0f cur=%zu\\n",
                sc[0].est,g_photo_cur_best);
        for(int i=0;i<nxf;i++)ph_prep_free(&preps[i]);
        *out_len=0; return NULL; }
    int nfull=g_tier==0?3:1;'''),
])
print("done")
