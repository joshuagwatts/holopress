#!/usr/bin/env python3
"""Apply pixbit lane (hdr25) to merge7 holopress6.c in place.
Anchors asserted; atomic write. pixbit.inc.c is a new file beside it."""
import os, sys
path = sys.argv[1] if len(sys.argv) > 1 else "holopress6.c"
s = open(path).read()
assert "pixbit" not in s, "already patched"

a = '#include "escmix.inc.c"'
assert s.count(a) == 1
s = s.replace(a, a + '\n#include "pixbit.inc.c" /* work-pixbit hdr25 */')

a = "            int ca0=const_alpha(px,n);"
assert s.count(a) == 1
tour = """            if(getenv("HP_PIXBIT")&&atoi(getenv("HP_PIXBIT"))&&g_tier!=2){
                /* pixbit (work-pixbit, hdr25): candidate-copy bits +
                   MTF + literal bits, one mixer. Min wins vs merge7
                   winner => never-worse. Gate: winner <=6bpp archive
                   / <=4bpp fast (pixbit loses on photo/alpha classes
                   above that; trial CPU saved).
                   HP_PIXBIT_FORCE=1 bypasses, HP_PIXBIT_CFG=<cfg>
                   single trial, HP_PIXBIT_MASK=<mask> model mask. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=getenv("HP_PIXBIT_FORCE")!=NULL||
                       cur_best<=(g_tier==0?n*3/4:n/2);
                fprintf(stderr,"cand pixbit gate cur=%zu go=%d\\n",
                        cur_best+9,go);
                if(go){
                    static const int cfgs_arch[5]={51,49,50,48,249};
                    static const int cfgs_fast[2]={51,49};
                    const int *cfgs=g_tier==0?cfgs_arch:cfgs_fast;
                    int ncfg=g_tier==0?5:2, single=-1;
                    if(getenv("HP_PIXBIT_CFG")){
                        single=atoi(getenv("HP_PIXBIT_CFG"));
                        cfgs=&single; ncfg=1; }
                    unsigned mask=getenv("HP_PIXBIT_MASK")?
                        (unsigned)strtoul(getenv("HP_PIXBIT_MASK"),0,0)
                        :0x3FFFFFu;
                    for(int ci2=0;ci2<ncfg;ci2++){
                        size_t len=0;
                        uint8_t *p=pixbit_encode_cfg(px,w,h,cfgs[ci2],
                                                     mask,&len);
                        fprintf(stderr,"cand pixbit cfg%d size=%zu\\n",
                                cfgs[ci2],p?len+9:0);
                        if(p&&(!cand||len<cand_len||getenv("HP_PIXBIT_ONLY"))){
                            free(cand); cand=p; cand_len=len;
                            cand_hdr3=25; cand_hdr8=1;
                            cand_name="pixbit";
                        } else free(p);
                    }
                    hp_prof("cand-pixbit");
                }
            }
"""
s = s.replace(a, tour + a)

a = "        if(hdr[3]==22){ /* escmix wrapper (work-esc-mix) */"
assert s.count(a) == 1
dec = """        if(hdr[3]==25){ /* pixbit (work-pixbit) */
            if(pixbit_decode(data,len,px,w,h)){
                fprintf(stderr,"pixbit decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
"""
s = s.replace(a, dec + a)

tmp = path + ".tmp"
open(tmp, "w").write(s)
os.replace(tmp, path)
print("patched", path)
