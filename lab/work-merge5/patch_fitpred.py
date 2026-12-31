#!/usr/bin/env python3
"""Apply work-fitpred lane to copied merge4 holopress6.c (asserted, atomic)."""
import os, sys
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "holopress6.c")
s = open(P).read()
orig = s

def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:80], s.count(old))
    s = s.replace(old, new)

# 1. include after photo
rep('#include "photo.inc.c"\n',
    '#include "photo.inc.c"\n#include "fitpred.inc.c"\n')

# 2. only-fitpred flag
rep('        int only_photo=0;\n',
    '        int only_photo=0, only_fitpred=0;\n')
rep('            if(!strcmp(argv[i],"--only-photo"))only_photo=1;\n',
    '            if(!strcmp(argv[i],"--only-photo"))only_photo=1;\n'
    '            if(!strcmp(argv[i],"--only-fitpred"))only_fitpred=1;\n')
rep('''        if(only_casc){
''',
    '''        if(only_fitpred){
            size_t len=0; uint8_t *p=fp_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-fitpred failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',18,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-fitpred size %zu\\n",len+9);
            return 0;
        }
        if(only_casc){
''')

# 3. tournament candidate after photo block, before ca0 chosen check
rep('''            int ca0=const_alpha(px,n);
            if(cand&&cand_len<best_len''',
    '''            if(fp_enabled()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                /* same B/px gate as photo (fitted fit cost);
                   HP_FP_NOGATE overrides */
                int go=getenv("HP_FP_NOGATE")!=NULL||
                       cur_best*(g_tier==0?4:2)>n;
                fprintf(stderr,"cand fitpred gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);
                if(go){
                    size_t len=0;
                    uint8_t *p=fp_encode(px,w,h,&len);
                    fprintf(stderr,"cand fitpred size=%zu\\n",p?len+9:0);
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=18; cand_hdr8=0;
                        cand_name="fitpred"; }
                    else free(p);
                }
            }
            int ca0=const_alpha(px,n);
            if(cand&&cand_len<best_len''')

# 4. decode hdr18
rep('''        if(hdr[3]==17){ /* fitted photo predictor (work-photopred) */''',
    '''        if(hdr[3]==18){ /* fitted predictor in cascade (work-fitpred) */
            if(fp_decode(data,len,px,w,h)){
                fprintf(stderr,"fitpred decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==17){ /* fitted photo predictor (work-photopred) */''')

assert s != orig
tmp = P + ".tmp"
open(tmp, "w").write(s)
os.replace(tmp, P)
print("patched", len(orig), "->", len(s))
