#!/usr/bin/env python3
"""gradfix wiring onto merge15: hdr39 smooth-gradient candidate.
Creator: Joshua Garrett Watts / Holowatts."""
import sys
s=open('holopress6.c').read()
def rep(old,new,cnt=1):
    global s
    assert s.count(old)>=cnt, old[:80]
    s=s.replace(old,new,cnt)
# include gradfix after fitpred (Enc/Dec, const_alpha, g_tier visible)
rep('#include "fitpred.inc.c"',
    '#include "fitpred.inc.c"\n#include "gradfix.inc.c" /* work-gradfix hdr39 */')
# HP_GRADFIX=1 implies HP_MERGE15=1 (explicit lane env wins)
rep('''    if(getenv("HP_MERGE15")&&atoi(getenv("HP_MERGE15"))){''',
'''    if(getenv("HP_GRADFIX")&&atoi(getenv("HP_GRADFIX"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    if(getenv("HP_MERGE15")&&atoi(getenv("HP_MERGE15"))){''')
# --only-gradfix isolation
rep('int only_photo=0, only_fitpred=0;',
    'int only_photo=0, only_fitpred=0, only_gradfix=0;')
rep('if(!strcmp(argv[i],"--only-fitpred"))only_fitpred=1;',
    'if(!strcmp(argv[i],"--only-fitpred"))only_fitpred=1;\n'
    '            if(!strcmp(argv[i],"--only-gradfix"))only_gradfix=1;')
rep('''        if(getenv("HP_BITMIX_ONLY")&&atoi(getenv("HP_BITMIX_ONLY"))){''',
'''        if(only_gradfix){
            size_t len=0; int gcfg=-1;
            uint8_t *p=gradfix_encode(px,w,h,0,&len,&gcfg);
            if(!p){ fprintf(stderr,"only-gradfix failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',39,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-gradfix cfg%d size %zu\\n",gcfg,len+9);
            return 0;
        }
        if(getenv("HP_BITMIX_ONLY")&&atoi(getenv("HP_BITMIX_ONLY"))){''')
# tournament candidate after bitmix block, before final selection
rep('''            int ca0=const_alpha(px,n);''',
'''            if(getenv("HP_GRADFIX")&&atoi(getenv("HP_GRADFIX"))
               &&g_tier!=2){
                /* gradfix (work-gradfix, hdr39): smooth-gradient
                   fitted-stencil trials, exact abort vs incumbent,
                   min-selection => never-worse vs merge15. Gate:
                   smooth scout + incumbent not already tiny. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=getenv("HP_GF_NOGATE")!=NULL||
                    (n<=4000000&&cur_best>n/16&&gradfix_scout(px,w,h));
                fprintf(stderr,"cand gradfix gate cur=%zu go=%d\\n",
                        cur_best+9,go);
                if(go){
                    size_t len=0; int gcfg=-1;
                    uint8_t *p=gradfix_encode(px,w,h,cur_best,&len,&gcfg);
                    fprintf(stderr,"cand gradfix cfg%d size=%zu\\n",
                            gcfg,p?len+9:0);
                    hp_prof("cand-gradfix");
                    if(p&&(!cand||len<cand_len)){
                        free(cand); cand=p; cand_len=len;
                        cand_hdr3=39; cand_hdr8=1;
                        cand_name="gradfix";
                    } else free(p);
                }
            }
            int ca0=const_alpha(px,n);''')
# candidate block entry: also run when only gradfix lane on
rep('''            vs2_enabled()||casc_enabled()||jcasc_enabled()||cath_enabled())){''',
'''            vs2_enabled()||casc_enabled()||jcasc_enabled()||cath_enabled()||
            (getenv("HP_GRADFIX")&&atoi(getenv("HP_GRADFIX"))))){''')
# decode hdr39 before unknown-hdr reject
rep('''        if(hdr[3]>36){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);''',
'''        if(hdr[3]==39){ /* gradfix smooth-gradient (work-gradfix) */
            if(gradfix_decode(data,len,px,w,h)){
                fprintf(stderr,"gradfix decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]>36){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);''')
open('holopress6.c','w').write(s)
print('patched')
