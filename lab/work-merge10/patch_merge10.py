#!/usr/bin/env python3
"""Merge10 wiring: base9.c (merge9 candidate) + bitmix2 engine
renumbered hdr28->hdr30 (hdr28=pattern-ctx, hdr29=pattern-basis
in merge9). HP_MERGE10=1 implies HP_MERGE9 + HP_BITMIX (archive
tournament only); plain/HP_MERGE9 byte-identical merge9.
Creator: Joshua Garrett Watts / Holowatts. Clean-room."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(BASE, "base9.c")).read()
def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:80], s.count(old))
    s = s.replace(old, new)

rep('#include "pixbit.inc.c" /* work-pixbit hdr25 */',
    '#include "pixbit.inc.c" /* work-pixbit hdr25 */\n'
    '#include "bitmix.inc.c" /* work-bitmix2, hdr30 in merge10 */')

# HP_MERGE10 expansion before merge9 block
rep('    /* merge9: HP_MERGE9=1',
    '''    /* merge10: HP_MERGE10=1 = merge9 + bitmix2 (hdr30, archive
       tournament). Explicit lane env values win. */
    if(getenv("HP_MERGE10")&&atoi(getenv("HP_MERGE10"))){
        if(!getenv("HP_MERGE9")) setenv("HP_MERGE9","1",1);
        if(!getenv("HP_BITMIX")) setenv("HP_BITMIX","1",1);
    }
    /* merge9: HP_MERGE9=1''')

# isolation early path
rep("        if(only_photo){",
    """        if(getenv("HP_BITMIX_ONLY")&&atoi(getenv("HP_BITMIX_ONLY"))){
            size_t len=0; uint8_t *p=bitmix_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-bitmix failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',30,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-bitmix size %zu\\n",len+9);
            return 0;
        }
        if(only_photo){""")

# tournament after jlm, before final min-selection (ca0 anchor)
rep("            int ca0=const_alpha(px,n);",
    """            if(getenv("HP_BITMIX")&&atoi(getenv("HP_BITMIX"))&&g_tier==0){
                /* bitmix2 (hdr30): archive only, gate cur_best
                   <=2.5 B/px, n<=16MP; HP_BITMIX_FORCE bypasses.
                   Min-selection => never-worse vs merge9. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=getenv("HP_BITMIX_FORCE")!=NULL||
                       (cur_best*2<=n*5&&n<=16000000);
                fprintf(stderr,"cand bitmix gate cur=%zu go=%d\\n",
                        cur_best+9,go);
                if(go){
                    size_t len=0;
                    uint8_t *p=bitmix_encode(px,w,h,&len);
                    fprintf(stderr,"cand bitmix size=%zu\\n",p?len+9:0);
                    hp_prof("cand-bitmix");
                    if(p&&(!cand||len<cand_len)){
                        free(cand); cand=p; cand_len=len;
                        cand_hdr3=30; cand_hdr8=1; cand_name="bitmix";
                    } else free(p);
                }
            }
            int ca0=const_alpha(px,n);""")

# decode hdr30 + clean reject unknown >30
rep('        if(hdr[3]==28){ /* pattern-ctx mixg ext128 (work-pattern-ctx) */',
    """        if(hdr[3]>30){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);
            return 1; }
        if(hdr[3]==30){ /* bitmix2 (work-bitmix2, renumbered) */
            if(bitmix_decode(data,len,px,w,h)){
                fprintf(stderr,"bitmix decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==28){ /* pattern-ctx mixg ext128 (work-pattern-ctx) */""")

tmp = os.path.join(BASE, "holopress6.c.tmp")
open(tmp, "w").write(s)
os.replace(tmp, os.path.join(BASE, "holopress6.c"))
print("patched ok", len(s))
