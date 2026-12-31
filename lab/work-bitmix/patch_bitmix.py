#!/usr/bin/env python3
"""work-bitmix wiring: base.c (pristine merge8 holopress6.c) ->
holopress6.c with hdr28 bitmix candidate. Asserted, atomic.
Creator: Joshua Garrett Watts / Holowatts."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(BASE, "base.c")).read()

def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:80], s.count(old))
    s = s.replace(old, new)

# 1. include engine after pixbit (Enc/Dec + hp_env_int already defined)
rep('#include "pixbit.inc.c" /* work-pixbit hdr25 */',
    '#include "pixbit.inc.c" /* work-pixbit hdr25 */\n'
    '#include "bitmix.inc.c" /* work-bitmix hdr28 */')

# 2. isolation early path (env-gated; plain/merge8 untouched)
rep("""        if(only_photo){""",
    """        if(getenv("HP_BITMIX_ONLY")&&atoi(getenv("HP_BITMIX_ONLY"))){
            size_t len=0; uint8_t *p=bitmix_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-bitmix failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',28,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-bitmix size %zu\\n",len+9);
            return 0;
        }
        if(only_photo){""")

# 3. tournament candidate after jlm, before final min-selection.
# Archive tier only, HP_BITMIX=1 (NOT implied by HP_MERGE8, so
# plain/HP_MERGE8 stay byte-identical to merge8).
rep("""            int ca0=const_alpha(px,n);""",
    """            if(getenv("HP_BITMIX")&&atoi(getenv("HP_BITMIX"))&&g_tier==0){
                /* bitmix (work-bitmix, hdr28): full context-mixing
                   bit engine, archive tier only. Gate: winner
                   <=2.5 B/px (noise class excluded), n<=16MP;
                   HP_BITMIX_FORCE bypasses. Min-selection =>
                   never-worse vs merge8 same env. */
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
                        cand_hdr3=28; cand_hdr8=1; cand_name="bitmix";
                    } else free(p);
                }
            }
            int ca0=const_alpha(px,n);""")

# 4. decode hdr28
rep("""        if(hdr[3]==25){ /* pixbit (work-pixbit) */""",
    """        if(hdr[3]>28){ /* unknown future mode: clean reject
                           (merge8 base segfaults here) */
            fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]); return 1; }
        if(hdr[3]==28){ /* bitmix (work-bitmix) */
            if(bitmix_decode(data,len,px,w,h)){
                fprintf(stderr,"bitmix decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==25){ /* pixbit (work-pixbit) */""")

tmp = os.path.join(BASE, "holopress6.c.tmp")
open(tmp, "w").write(s)
os.replace(tmp, os.path.join(BASE, "holopress6.c"))
print("patched ok", len(s))
