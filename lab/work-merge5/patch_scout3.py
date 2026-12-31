#!/usr/bin/env python3
"""Scout2 round 3: band-sample trial selection.
 VS2SAMPLE (scout1): sample-encode both plain orders, full-encode winner
   order only (plain+fused). 
 FLAT2DPSAMPLE/PHOTOPREP/VSCFG1 (turbo): same idea for DP var / photo xf /
   img3 vs cfg."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
def patch(fname, pairs):
    p = os.path.join(BASE, fname); s = open(p).read()
    for old, new in pairs:
        if new in s: continue
        assert old in s, (fname, old[:90])
        assert s.count(old) == 1, (fname, "multi", old[:90])
        s = s.replace(old, new)
    tmp = p + ".tmp"; open(tmp, "w").write(s); os.replace(tmp, p)
    print("patched", fname)

patch("vs2.inc.c", [
    ('''    uint8_t *best=NULL; size_t best_len=0;
    /* two-phase: plain cfgs first''',
     '''    /* scout2 VS2SAMPLE: band-sample both plain orders, keep winner */
    if(hp_scout_gate("VS2SAMPLE",1)&&hp_tier_env()==1&&!getenv("HP_VS2_CFG")&&n>=2){
        int sh=0; uint32_t *samp=hp_sample_bands(px,w,h,&sh);
        if(samp){
            size_t sl[2]={0,0};
            for(int i=0;i<2;i++){
                Vs2Cfg c=cfgs[i]; c.gctx=0;
                size_t len=0; uint8_t *p=vs2_encode_cfg(samp,w,sh,&c,&len);
                sl[i]=p?len:0; free(p);
                { char lb[40]; snprintf(lb,sizeof(lb),"vs2-sample-o%d",c.order); hp_prof(lb); }
            }
            free(samp); hp_g_shared_reset();
            int pick=sl[1]<sl[0]?1:0;
            fprintf(stderr,"scout2 vs2 sample o%d=%zu o%d=%zu pick o%d\\n",
                    cfgs[0].order,sl[0],cfgs[1].order,sl[1],
                    cfgs[pick].order);
            int po=cfgs[pick].order, m=0;
            for(int i=0;i<n;i++) if(cfgs[i].order==po) cfgs[m++]=cfgs[i];
            n=m;
        }
    }
    uint8_t *best=NULL; size_t best_len=0;
    /* two-phase: plain cfgs first'''),
])

patch("holopress6.c", [
    ("static _Thread_local int16_t *g_shared_cidx11=NULL;\n",
     """static _Thread_local int16_t *g_shared_cidx11=NULL;
/* scout2: G-prep shared caches are sized by n; sample encodes must
   reset them before a different-sized encode reuses the buffers */
static void hp_g_shared_reset(void){
    free(g_shared_cidx); free(g_shared_cidx11); free(g_shared_mtf);
    free(g_shared_cl); free(g_shared_cd);
    g_shared_cidx=NULL; g_shared_cidx11=NULL; g_shared_mtf=NULL;
    g_shared_cl=NULL; g_shared_cd=NULL;
}
"""),
    # turbo vs cfg1 only (param2 = fast cfgs {0,1})
    ('''    const int *cfgs=param==1?cfgs_a:(param==2?cfgs_af:cfgs_all);
    int ncfg=param==1?1:(param==2?2:3);''',
     '''    static const int cfgs_turbo[1]={1};
    const int *cfgs=param==1?cfgs_a:(param==2?cfgs_af:cfgs_all);
    int ncfg=param==1?1:(param==2?2:3);
    if(param==2&&hp_scout_gate("VSCFG1",3)){ cfgs=cfgs_turbo; ncfg=1; }'''),
    # turbo flat2 DP var sample selection
    ('''    uint8_t *best=NULL; size_t best_len=0; int best_var=-1;
    for(int vi=0;vi<nv;vi++){''',
     '''    uint8_t *best=NULL; size_t best_len=0; int best_var=-1;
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
                fprintf(stderr,"scout2 flat2 DP sample var%d=%zu\\n",
                        vars[vi],p?len:0);
                { char lb[40]; snprintf(lb,sizeof(lb),"flat2-dpsample-var%d",vars[vi]); hp_prof(lb); }
                if(p&&(!bl||len<bl)){ bl=len; dp_pick=vars[vi]; }
                free(p);
            }
            g_flat2_gate_len=saved_gate;
            free(samp);
            fprintf(stderr,"scout2 flat2 DP pick var%d\\n",dp_pick);
        }
    }
    for(int vi=0;vi<nv;vi++){'''),
    ('''        if(var>=111&&only<0&&hp_scout_gate("FLAT2DP",1)&&''',
     '''        if(var>=111&&dp_pick>=0&&var!=dp_pick) continue;
        if(var>=111&&only<0&&hp_scout_gate("FLAT2DP",1)&&'''),
    ('''        size_t ansG_len=0; uint8_t *ansG=hp_mode('G')?g_encode(px,w,h,&ansG_len):NULL;''',
     '''        size_t ansG_len=0; uint8_t *ansG=NULL;
        int scout_ggate=hp_mode('G')&&hp_scout_gate("GGATE",1)&&
            n>1048576&&g_g_sweep_hint;
        if(scout_ggate){
            int sh=0; uint32_t *samp=hp_sample_bands(px,w,h,&sh);
            if(samp){
                size_t sl=0; uint8_t *sp=g_encode(samp,w,sh,&sl);
                free(sp); free(samp); hp_g_shared_reset();
                double est=(double)sl*n/((double)w*sh);
                fprintf(stderr,"scout2 G sample est=%.0f hint=%zu run=%d\\n",
                        est,g_g_sweep_hint,est<g_g_sweep_hint*0.98);
                hp_prof("mode-G-sample");
                if(est>=g_g_sweep_hint*0.98) scout_ggate=2;
            }
        }
        if(hp_mode('G')&&scout_ggate!=2)
            ansG=g_encode(px,w,h,&ansG_len);'''),
    ("        if(!hp_mode('G')) ansG_len=(size_t)-1/2;",
     "        if(!hp_mode('G')||scout_ggate==2) ansG_len=(size_t)-1/2;"),
    ("""        uint8_t *p=g_encode_variant(px,w,h,getenv("HP_ITER")?atoi(getenv("HP_ITER")):8,out_len);
        free(g_shared_cidx); free(g_shared_cidx11); g_shared_cidx11=NULL; free(g_shared_mtf); free(g_shared_cl); free(g_shared_cd);
        g_shared_cidx=NULL; g_pred=0; g_xform=0;""",
     """        uint8_t *p=g_encode_variant(px,w,h,getenv("HP_ITER")?atoi(getenv("HP_ITER")):8,out_len);
        hp_g_shared_reset(); g_pred=0; g_xform=0;"""),
    ("""    free(g_shared_cidx); free(g_shared_cidx11); g_shared_cidx11=NULL; free(g_shared_mtf); free(g_shared_cl); free(g_shared_cd);
    g_shared_cidx=NULL;
    if(scout_gfast""",
     """    hp_g_shared_reset();
    if(scout_gfast"""),
    ('        int scout_ggate=hp_mode(\'G\')&&hp_scout_gate("GGATE",1)&&\n            n>1048576&&g_g_sweep_hint;\n        if(scout_ggate){\n            int sh=0; uint32_t *samp=hp_sample_bands(px,w,h,&sh);\n            if(samp){\n                size_t sl=0; uint8_t *sp=g_encode(samp,w,sh,&sl);\n                free(sp); free(samp); hp_g_shared_reset();\n                double est=(double)sl*n/((double)w*sh);\n                fprintf(stderr,"scout2 G sample est=%.0f hint=%zu run=%d\\n",\n                        est,g_g_sweep_hint,est<g_g_sweep_hint*0.98);\n                hp_prof("mode-G-sample");\n                if(est>=g_g_sweep_hint*0.98) scout_ggate=2;\n            }\n        }\n        if(hp_mode(\'G\')&&scout_ggate!=2)\n            ansG=g_encode(px,w,h,&ansG_len);',
     '        /* scout2 GGATE: band-sample G est is garbage (measured both\n           directions); instead iter1 full G as scout, iter2 only if\n           iter1 already beats other modes. Losing G keeps iter1\n           blob (ansG gate effects checked corpus). */\n        int scout_ggate=hp_mode(\'G\')&&hp_scout_gate("GGATE",1)&&\n            n>1048576&&g_g_sweep_hint&&getenv("HP_GONLY");\n        if(scout_ggate){\n            const char *sv_iter=getenv("HP_ITER");\n            char sv_buf[16]; snprintf(sv_buf,sizeof(sv_buf),"%s",\n                                      sv_iter?sv_iter:"");\n            setenv("HP_ITER","1",1);\n            ansG=g_encode(px,w,h,&ansG_len);\n            if(sv_iter) setenv("HP_ITER",sv_buf,1);\n            else unsetenv("HP_ITER");\n            fprintf(stderr,"scout2 G iter1=%zu hint=%zu full=%d\\n",\n                    ansG_len,g_g_sweep_hint,\n                    ansG_len<g_g_sweep_hint*99/100);\n            hp_prof("mode-G-iter1");\n            if(ansG_len<g_g_sweep_hint*99/100){\n                free(ansG); ansG=NULL; ansG_len=0;\n            } else scout_ggate=2;\n        }\n        if(hp_mode(\'G\')&&scout_ggate!=2)\n            ansG=g_encode(px,w,h,&ansG_len);'),
    ("        if(!hp_mode('G')||scout_ggate==2) ansG_len=(size_t)-1/2;",
     "        if(!hp_mode('G')) ansG_len=(size_t)-1/2;"),
    ('        /* scout2 GGATE: band-sample G est is garbage (measured both\n           directions); instead iter1 full G as scout, iter2 only if\n           iter1 already beats other modes. Losing G keeps iter1\n           blob (ansG gate effects checked corpus). */\n        int scout_ggate=hp_mode(\'G\')&&hp_scout_gate("GGATE",1)&&\n            n>1048576&&g_g_sweep_hint&&getenv("HP_GONLY");\n        if(scout_ggate){\n            const char *sv_iter=getenv("HP_ITER");\n            char sv_buf[16]; snprintf(sv_buf,sizeof(sv_buf),"%s",\n                                      sv_iter?sv_iter:"");\n            setenv("HP_ITER","1",1);\n            ansG=g_encode(px,w,h,&ansG_len);\n            if(sv_iter) setenv("HP_ITER",sv_buf,1);\n            else unsetenv("HP_ITER");\n            fprintf(stderr,"scout2 G iter1=%zu hint=%zu full=%d\\n",\n                    ansG_len,g_g_sweep_hint,\n                    ansG_len<g_g_sweep_hint*99/100);\n            hp_prof("mode-G-iter1");\n            if(ansG_len<g_g_sweep_hint*99/100){\n                free(ansG); ansG=NULL; ansG_len=0;\n            } else scout_ggate=2;\n        }\n        if(hp_mode(\'G\')&&scout_ggate!=2)\n            ansG=g_encode(px,w,h,&ansG_len);\n',
     '        /* scout2 GGATE: >1MP G usually loses (flat-ui class wins).\n           Cheap scout: iter1 + matchcap64/chain2 full G; run real\n           G only if scout already beats other modes (corpus ratio\n           separation: winner 0.83, losers >=1.10). Band-sample and\n           iter1-only scouts measured garbage/too dear. */\n        int scout_ggate=hp_mode(\'G\')&&hp_scout_gate("GGATE",1)&&\n            n>1048576&&g_g_sweep_hint&&getenv("HP_GONLY");\n        if(scout_ggate){\n            const char *sv[3]={getenv("HP_ITER"),getenv("HP_MATCHCAP"),\n                               getenv("HP_CHAIN")};\n            char svb[3][16];\n            for(int i=0;i<3;i++) snprintf(svb[i],16,"%s",sv[i]?sv[i]:"");\n            setenv("HP_ITER","1",1); setenv("HP_MATCHCAP","64",1);\n            setenv("HP_CHAIN","2",1);\n            size_t sl=0; uint8_t *sp=g_encode(px,w,h,&sl);\n            free(sp);\n            const char *names[3]={"HP_ITER","HP_MATCHCAP","HP_CHAIN"};\n            for(int i=0;i<3;i++)\n                if(sv[i]) setenv(names[i],svb[i],1);\n                else unsetenv(names[i]);\n            fprintf(stderr,"scout2 G cap64=%zu hint=%zu run=%d\\n",\n                    sl,g_g_sweep_hint,sl<g_g_sweep_hint);\n            hp_prof("mode-G-cap64");\n            if(sl>=g_g_sweep_hint) scout_ggate=2;\n        }\n        if(hp_mode(\'G\')&&scout_ggate!=2)\n            ansG=g_encode(px,w,h,&ansG_len);\n'),
    ("        if(!hp_mode('G')) ansG_len=(size_t)-1/2;",
     "        if(!hp_mode('G')||scout_ggate==2) ansG_len=(size_t)-1/2;"),
])

patch("photo.inc.c", [
    ('''    if(g_tier==1)nxf=2;
    /* scout: fit each xf once, estimate finish variants cheaply */''',
     '''    if(g_tier==1)nxf=2;
    /* scout2 turbo PHOTOPREP: band-sample prep+est per xf, full-prep
       winner only (prep dominates photo CPU) */
    static int xf_pick_buf[1];
    if(hp_scout_gate("PHOTOPREP",3)&&nxf==2){
        int sh=0; uint32_t *samp=hp_sample_bands(px,w,h,&sh);
        if(samp){
            double be=0; int pick=0;
            for(int i=0;i<nxf;i++){
                PhCfg base=ph_cfg_default(); base.xf=xfs[i];
                base.passes=2; base.K=32;
                PhPrep sp; ph_prepare(samp,w,sh,&base,&sp);
                PhCfg c=base; c.ctxmode=3; c.signflip=0; c.bias=0;
                double est=0; ph_finish(&sp,&c,NULL,&est);
                fprintf(stderr,"scout2 photo prep sample xf%d est=%.0f\\n",
                        base.xf,est);
                { char lb[40]; snprintf(lb,sizeof(lb),"photo-prepsample-xf%d",base.xf); hp_prof(lb); }
                ph_prep_free(&sp);
                if(!be||est<be){ be=est; pick=i; }
            }
            free(samp);
            xf_pick_buf[0]=xfs[pick]; xfs=xf_pick_buf; nxf=1;
            fprintf(stderr,"scout2 photo prep pick xf%d\\n",xfs[0]);
        }
    }
    /* scout: fit each xf once, estimate finish variants cheaply */'''),
])
print("done")
