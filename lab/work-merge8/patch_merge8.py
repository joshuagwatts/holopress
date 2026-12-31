#!/usr/bin/env python3
"""work-merge8 wiring, applied last in regen chain after
kodak3 (hdr27, after mixg) -> holes (hdr26) -> pixbit (hdr25) ->
jlm (hdr24); holes/pixbit/jlm all insert after escmix, before
final min-selection, in that order.

- HP_MERGE8=1 implies HP_MERGE7 + HP_JLM + HP_PIXBIT + HP_HOLES +
  HP_KODAK3 unless explicitly set (explicit off wins, same
  convention as HP_MERGE7). Plain / HP_MERGE7-only encode stays
  byte-identical to merge7 (compat-checked): every lane is
  env-gated and inert without its env.
- JLM copy-delta default OFF (lane RESULTS: delta-on 358,120 vs
  exact-only 358,053 on flat-art-1 archive, +67 B; delta kept
  env-gated HP_JLM_DELTA=1, decoder handles both).
- Pixbit gate tightened (measured, see RESULTS): lane gate
  (winner <=4bpp fast / <=6bpp archive) spent full mixer trials
  on every lane loser. Merge8 gate: n<=4M, cur_best <=0.5bpp,
  <=1024 unique colors (early-exit count). Measured winners:
  flat-logo-3/5/7/8/10/11, flat-logo-alpha-2 (uniq<=293,
  <=0.18bpp) and flat-art-13 (uniq 908, 0.43bpp). Measured
  losers excluded: screenshot-1 (uniq 396 but 0.89bpp),
  flat-logo-alpha-4 (uniq 256, 0.58bpp, cand 442,437),
  flat-ui-12 (uniq 4,412, cand 97,717), helix/mirror/photo-ish/
  flat-art-1/gradient/alpha-photo (uniq or bpp). flat-shapes
  (uniq 2) still trials and loses by 12 B; small n, cheap.
  HP_PIXBIT_FORCE=1 bypasses; HP_PIXBIT_MAXUNIQ / HP_PIXBIT_DEN
  (bpp = 8/DEN... cur_best*DEN<=n) / HP_PIXBIT_MAXN knobs.
Asserted, atomic."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(fname, pairs):
    p = os.path.join(BASE, fname)
    s = open(p).read()
    for old, new in pairs:
        assert s.count(old) == 1, (fname, s.count(old), old[:100])
        s = s.replace(old, new)
    open(p + ".tmp", "w").write(s)
    os.replace(p + ".tmp", p)
    print("patched", fname, len(pairs), "hunks")

patch("holopress6.c", [
    # HP_MERGE8 env implication, before HP_MERGE7 -> HP_MERGE6
    ("""    /* merge7: HP_MERGE7=1 = merge6 + escmix hdr22 + longmatch""",
     """    /* merge8: HP_MERGE8=1 = merge7 + jlm hdr24 + pixbit hdr25 +
       holes hdr26 + kodak3 hdr27. Explicit HP_MERGE7/HP_JLM/
       HP_PIXBIT/HP_HOLES/HP_KODAK3 values win over HP_MERGE8. */
    if(getenv("HP_MERGE8")&&atoi(getenv("HP_MERGE8"))){
        if(!getenv("HP_MERGE7")) setenv("HP_MERGE7","1",1);
        if(!getenv("HP_JLM")) setenv("HP_JLM","1",1);
        if(!getenv("HP_PIXBIT")) setenv("HP_PIXBIT","1",1);
        if(!getenv("HP_HOLES")) setenv("HP_HOLES","1",1);
        if(!getenv("HP_KODAK3")) setenv("HP_KODAK3","1",1);
    }
    /* merge7: HP_MERGE7=1 = merge6 + escmix hdr22 + longmatch"""),
    # jlm delta default off (exact-only wins flat-art-1 by 67 B)
    ("""    int use_delta=hp_env_int("HP_JLM_DELTA",1);""",
     """    int use_delta=hp_env_int("HP_JLM_DELTA",0); /* merge8: exact-only default */"""),
    # pixbit tight gate helper, after pixbit include
    ("""#include "pixbit.inc.c" /* work-pixbit hdr25 */""",
     """#include "pixbit.inc.c" /* work-pixbit hdr25 */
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
}"""),
    # kodak3 trial must not perturb downstream longmatch: k3_encode
    # re-runs mix_encode, overwriting g_mix_best_xf/g_mix_len that
    # lm_encode reads (flat-ui-12 archive: mixg best xf2, k3 trial
    # xf0, lm then xf0 92,323 instead of xf2 87,777 = +810 loss vs
    # merge7, measured in first merge8 bench). Save/restore both.
    ("""                if(go){
                    size_t len=0;
                    uint8_t *p=k3_encode(px,w,h,&len);""",
     """                if(go){
                    size_t len=0;
                    int sv_xf=g_mix_best_xf; size_t sv_ml=g_mix_len;
                    uint8_t *p=k3_encode(px,w,h,&len);
                    g_mix_best_xf=sv_xf; g_mix_len=sv_ml;"""),
    # pixbit gate: replace lane bpp gate with tight gate
    ("""                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=getenv("HP_PIXBIT_FORCE")!=NULL||
                       cur_best<=(g_tier==0?n*3/4:n/2);""",
     """                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=getenv("HP_PIXBIT_FORCE")!=NULL||
                       hp_pixbit_gate(px,n,cur_best);"""),
])
print("merge8 wiring ok")
