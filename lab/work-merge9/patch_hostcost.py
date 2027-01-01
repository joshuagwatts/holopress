#!/usr/bin/env python3
"""Hostcost candidate patch (work-hostcost, 2026-12-31).
Creator: Joshua Garrett Watts / Holowatts.
Mechanism: actual-encode (adapt,K) trials in the cluster-init
Mode J host (plain J hdr10 + jlm hdr24). Diagnosis (diag.log):
J literal nonzero+exp bits dominate flat-art-1 (ch0-2 nz
75,656+60,112+59,122, exp 34,980+36,952+39,917 of 350,796
stream bytes); probs start from two-pass cluster init (clinit)
but adapt at shift4 (1/16/sample), chasing noise, and the
cluster-K pick uses est=bits/8+nctx*0.15 which ignores blob
bytes + init dilution, always picking K=64. Measured flat-art-1
archive jlm (probes*.log, merge8 ref binary, env knobs only):
adapt4/K64 358,053 (merge8) / adapt5/K64 353,458 /
adapt6/K64 352,165 / adapt7/K64 353,033 / adapt8/K64 357,305 /
adapt6/K32 351,082 / adapt5/K32 352,325 / adapt6/K16 350,338 /
adapt6/K128 353,345. Cath/mixg slow-adapt measured worse (no
two-pass init there), so trials are J-host only. Default trial
pairs (adapt:K) 6:16,5:16,6:32 bracket both optima. Adapt byte
+ cluster blob already ride the J payload; merge8 decoder
already validates/decodes adapt 1..8 and any Kc: no new hdr,
no decoder change (compat: hostcost file decodes exact in the
merge8-ref decoder). Env-gated HP_HOSTCOST=1; tournament
min-selection => never-worse vs merge8 by construction; plain /
HP_MERGE8-only encode byte-identical (compat-checked).
HP_HOSTCOST_CFG="6:16,5:16,6:32" trial override (scout),
HP_HOSTCOST_FORCE=1 bypasses spend gates (scout).
Asserted replacements, atomic write. Merge9 adaptation: input
 holopress6.c in place (lane original read pristine base.c)
(inc files copied verbatim by regen.sh)."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(BASE, "holopress6.c")).read()  # merge9: in-place in chain

def rep(s, old, new, cnt=1):
    assert s.count(old) == cnt, (old[:90], s.count(old))
    return s.replace(old, new)

# ---- globals + helpers ----
src = rep(src, "static double *g_jlm_meter=NULL;",
"""static double *g_jlm_meter=NULL;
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
    return k; }""")

# ---- cj_cfg adapt override ----
src = rep(src, """    JCcfg c; c.mask=hp_env_int("HP_CJXL",mask_dflt);
    c.adapt=hp_env_int("HP_CJXL_ADAPT",4);""",
"""    JCcfg c; c.mask=hp_env_int("HP_CJXL",mask_dflt);
    c.adapt=hp_env_int("HP_CJXL_ADAPT",4);
    if(g_hc_adapt_ovr>0) c.adapt=g_hc_adapt_ovr; /* work-hostcost */
    if(g_hc_k_ovr>0) c.K=g_hc_k_ovr;""")

src = rep(src, "        if(getenv(\"HP_CJXL_K\")){ Ks[0]=cfg.K; nk=1; }",
"        if(getenv(\"HP_CJXL_K\")||g_hc_k_ovr>0){ Ks[0]=cfg.K; nk=1; }")

# ---- cjxl slot: adapt trials after ci loop ----
src = rep(src, """                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=10; cand_hdr8=0; cand_name="cjxl"; }
                    else free(p);
                  }
                }
            }""",
"""                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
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
                    fprintf(stderr,"cand hostcost cjxl gate host=%zu cur=%zu go=%d\\n",
                            g_host_len[10]+9,cur_hc+9,go_hc);
                    if(go_hc){
                        int ads[4],kks[4],na=hostcost_trials(ads,kks);
                        for(int ai=0;ai<na;ai++){
                            g_hc_adapt_ovr=ads[ai]; g_hc_k_ovr=kks[ai];
                            size_t len=0;
                            uint8_t *p=cj_encode_cfg(px,w,h,63,
                                                     g_cj_best_ci,&len);
                            g_hc_adapt_ovr=-1; g_hc_k_ovr=-1;
                            fprintf(stderr,"cand hostcost cjxl adapt%d K%d ci%d size=%zu\\n",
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
            }""")

# ---- jlm slot: track best, adapt trials before plan free ----
src = rep(src, """                if(go){
                    int ncis=g_tier==0?2:1;
                    for(int t=0;t<ncis;t++){""",
"""                if(go){
                    int ncis=g_tier==0?2:1;
                    size_t jlm_best_len=0; int jlm_best_ci=1;
                    for(int t=0;t<ncis;t++){""")
src = rep(src, """                        fprintf(stderr,"cand jlm ci%d size=%zu\\n",
                                ci,p?len+11:0);
                        hp_prof("cand-jlm");""",
"""                        fprintf(stderr,"cand jlm ci%d size=%zu\\n",
                                ci,p?len+11:0);
                        hp_prof("cand-jlm");
                        if(p&&(!jlm_best_len||len+2<jlm_best_len)){
                            jlm_best_len=len+2; jlm_best_ci=ci; }""")
src = rep(src, """                        if(t==0&&g_tier==0&&
                           cand&&cand_hdr3==24) break;
                    }
                    jlm_free_plan();""",
"""                        if(t==0&&g_tier==0&&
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
                        fprintf(stderr,"cand hostcost jlm gate jlm=%zu cur=%zu go=%d\\n",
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
                                fprintf(stderr,"cand hostcost jlm adapt%d K%d ci%d size=%zu\\n",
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
                    jlm_free_plan();""")

tmp = os.path.join(BASE, "holopress6.c.tmp")
with open(tmp, "w") as f:
    f.write(src)
os.replace(tmp, os.path.join(BASE, "holopress6.c"))
print("patch_hostcost applied")
