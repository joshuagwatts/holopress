#!/usr/bin/env python3
"""Wire work-mixg (hdr[3]=21) into holopress6.c. Asserted, atomic.
Idempotent check: refuses if already applied."""
import os, sys
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'holopress6.c')
s = open(P).read()
if 'mixg.inc.c' in s:
    print('already applied'); sys.exit(0)
def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:80], s.count(old))
    s = s.replace(old, new)
# 1. include after decode_g, before vs2
rep('#include "vs2.inc.c"',
    '#include "mixg.inc.c"\n\n#include "vs2.inc.c"')
# 2. --only-mixg flag
rep('int only_jcasc=0, only_cath=0;',
    'int only_jcasc=0, only_cath=0, only_mixg=0;')
rep('if(!strcmp(argv[i],"--only-cath"))only_cath=1;',
    'if(!strcmp(argv[i],"--only-cath"))only_cath=1;\n'
    '            if(!strcmp(argv[i],"--only-mixg"))only_mixg=1;')
rep('        if(only_cath){',
    '''        if(only_mixg){
            size_t len=0; uint8_t *p=mix_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-mixg failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',21,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-mixg size %zu\\n",len+9);
            return 0;
        }
        if(only_cath){''')
# 3. tournament candidate after fitpred, before final cand selection
rep('            int ca0=const_alpha(px,n);',
    '''            if(mix_enabled()&&g_tier!=2){
                /* PAQ-style context mixing in G literal path
                   (work-mixg, hdr21): last candidate, min wins,
                   never-worse vs merge5 by construction when
                   HP_MIXG=1 added to the merge5 env. Gate: literal-
                   heavy content only (best > 1/16 B/px); flat/tiny
                   already won by palette/flat2. HP_MIXG_NOGATE. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gate_pct=hp_env_int("HP_MIXG_GATE",35);
                int go=getenv("HP_MIXG_NOGATE")!=NULL||
                       (cur_best*64>n&&cur_best*2<=n*3&&
                        n<=(hp_tier_env()==0?16000000:4000000)&&
                        ansG_len<=(size_t)-1/4&&
                        ansG_len<=cur_best*(100+gate_pct)/100);
                fprintf(stderr,"cand mixg gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);
                if(go){
                    size_t len=0;
                    uint8_t *p=mix_encode(px,w,h,&len);
                    fprintf(stderr,"cand mixg size=%zu\\n",p?len+9:0);
                    hp_prof("cand-mixg");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=21; cand_hdr8=1;
                        cand_name="mixg"; }
                    else free(p);
                }
            }
            int ca0=const_alpha(px,n);''')
# 4. decode hdr21 (hdr8=1 guard: merge5 decoder reads stored, short
#    payload -> rc1 instead of unknown-hdr fallthrough)
rep('        if(hdr[3]==18){ /* fitted predictor in cascade (work-fitpred) */',
    '''        if(hdr[3]==21){ /* context mixing in G (work-mixg) */
            if(mix_decode(data,len,px,w,h)){
                fprintf(stderr,"mixg decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==18){ /* fitted predictor in cascade (work-fitpred) */''')
open(P + '.tmp', 'w').write(s)
os.replace(P + '.tmp', P)
print('patched')
