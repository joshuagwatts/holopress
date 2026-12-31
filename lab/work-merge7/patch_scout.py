#!/usr/bin/env python3
"""Kodak2 scout integration (HP_KODAK2=1): property ctx25/29/42 finish
variants on every prep + one extra const-alpha prep (feat2=7
prev-prev cross, ridge60, 3 fit passes; tune-screen combo4)
for best-est xf. Never-worse by construction:
merge6's exact finish set (fast top1 / archive top3 old variants by
est) is always finished; kodak2 finishes are additional, min wins.
HP_KODAK2 unset/0: scout byte-identical to merge6."""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(BASE, "photo.inc.c"); s = open(p).read()
if "hp_kodak2" in s:
    print("already"); sys.exit(0)
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)

rep("""static uint8_t*ph_encode(uint32_t*px,int w,int h,size_t*out_len){""",
"""static int hp_kodak2(void){ const char*e=getenv("HP_KODAK2");
    return e&&atoi(e)!=0; }
static uint8_t*ph_encode(uint32_t*px,int w,int h,size_t*out_len){""")

rep("""    typedef struct{PhPrep p;PhCfg c;double est;} Sc;
    Sc sc[40]; int nsc=0;
    PhPrep preps[5];""",
"""    typedef struct{PhPrep p;PhCfg c;double est;int is_new;} Sc;
    Sc sc[96]; int nsc=0;
    PhPrep preps[6]; int k2=hp_kodak2();""")

rep("""            sc[nsc].p=preps[i]; sc[nsc].c=c; sc[nsc].est=est; nsc++;
            fprintf(stderr,"cand photo scout xf%d ctx%d sf%d bias%d est=%.0f\\n",
                    c.xf,c.ctxmode,sf,bi,est);
        }
    }""",
"""            sc[nsc].p=preps[i]; sc[nsc].c=c; sc[nsc].est=est;
            sc[nsc].is_new=0; nsc++;
            fprintf(stderr,"cand photo scout xf%d ctx%d sf%d bias%d est=%.0f\\n",
                    c.xf,c.ctxmode,sf,bi,est);
        }
        if(k2){ /* kodak2 property contexts on same prep */
            static const int kctx[3]={29,25,42};
            int nk=g_tier==0?3:2;
            for(int ci=0;ci<nk;ci++){
                PhCfg c=base; c.ctxmode=kctx[ci]; c.signflip=0; c.bias=0;
                double est=0; ph_finish(&preps[i],&c,NULL,&est);
                sc[nsc].p=preps[i]; sc[nsc].c=c; sc[nsc].est=est;
                sc[nsc].is_new=1; nsc++;
                fprintf(stderr,"cand photo scout kodak2 xf%d ctx%d est=%.0f\\n",
                        c.xf,c.ctxmode,est);
            }
        }
    }""")

rep("""            sc[nsc].p=preps[nxf]; sc[nsc].c=c; sc[nsc].est=est; nsc++;
            fprintf(stderr,"cand photo scout xf%d feat2=0 ctx%d sf%d bias%d est=%.0f\\n",
                    c.xf,c.ctxmode,sf,bi2,est);
        }
        nxf++;
    }""",
"""            sc[nsc].p=preps[nxf]; sc[nsc].c=c; sc[nsc].est=est;
            sc[nsc].is_new=0; nsc++;
            fprintf(stderr,"cand photo scout xf%d feat2=0 ctx%d sf%d bias%d est=%.0f\\n",
                    c.xf,c.ctxmode,sf,bi2,est);
        }
        nxf++;
    }
    if(k2&&ca>=0&&n>=100000){
        /* kodak2 extra prep: prev-prev cross (feat2=7) + ridge60
           + 3 fit passes on best-est xf; skip if photo est
           already far above tournament best (PHOTOEST skip). */
        int bi=0; for(int i=1;i<nsc;i++)if(sc[i].est<sc[bi].est)bi=i;
        if(!g_photo_cur_best||sc[bi].est<=(double)g_photo_cur_best*1.05){
            PhCfg base=ph_cfg_default(); base.xf=sc[bi].c.xf;
            base.feat2=7; base.ridge=60; base.passes=3;
            if(g_tier==1)base.K=32;
            ph_prepare(px,w,h,&base,&preps[nxf]);
            hp_prof("photo-prep-kodak2");
            static const int kctx2[2]={29,25};
            for(int ci=0;ci<2;ci++){
                PhCfg c=base; c.ctxmode=kctx2[ci];
                c.signflip=0; c.bias=0;
                double est=0; ph_finish(&preps[nxf],&c,NULL,&est);
                sc[nsc].p=preps[nxf]; sc[nsc].c=c; sc[nsc].est=est;
                sc[nsc].is_new=1; nsc++;
                fprintf(stderr,"cand photo scout kodak2 xf%d feat2=7 ctx%d est=%.0f\\n",
                        c.xf,c.ctxmode,est);
            }
            nxf++;
        }
    }""")

rep("""    int nfull=g_tier==0?3:1;
    uint8_t*best=NULL;size_t best_len=0;
    for(int i=0;i<nfull&&i<nsc;i++){""",
"""    /* finish merge6's set (old variants, fast top1/archive top3 by
       est) plus top kodak2 variants (fast 2/archive 1): min wins,
       so photo never regresses vs merge6 when HP_KODAK2=1. */
    int nfull_old=g_tier==0?3:1, nfull_new=k2?(g_tier==0?1:2):0;
    int seen_old=0,seen_new=0;
    uint8_t*best=NULL;size_t best_len=0;
    for(int i=0;i<nsc;i++){
        if(sc[i].is_new){ if(seen_new>=nfull_new)continue; seen_new++; }
        else { if(seen_old>=nfull_old)continue; seen_old++; }""")

tmp = p + ".tmp"; open(tmp, "w").write(s); os.replace(tmp, p)
print("patched scout")
