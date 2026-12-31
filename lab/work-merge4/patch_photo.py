#!/usr/bin/env python3
"""work-photopred (merge4 chain step 5): Mode P renumbered
hdr[3]=14 -> 17. Patches CURRENT holopress6.c + photo.inc.c hooks.
Tournament candidate gated to HP_MERGE4=1 / HP_PHOTO=1 /
HP_CAND=photo (HP_PHOTO=0 disables) so plain/HP_MERGE3-only is
merge3-identical; --only-photo isolation unchanged. Asserts
every hunk, atomic write."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(BASE, "holopress6.c")).read()

def rep(old, new, cnt=1):
    global src
    assert src.count(old) == cnt, (old[:80], src.count(old))
    src = src.replace(old, new)

rep("""   construction. --only-jcasc isolation, HP_JCASC=key,setmax,
   casc_adapt,asplit,warm,xfsplit. */""",
"""   construction. --only-jcasc isolation, HP_JCASC=key,setmax,
   casc_adapt,asplit,warm,xfsplit.
   photopred round (work-photopred): Mode P hdr[3]=17 in merge4,
   per-channel x activity-regime fitted predictor (MED + LS
   correction, neighbor-residual + previous-channel cross
   features, RCT variants scouted), clustered-rANS residuals.
   Tournament candidate HP_MERGE4/HP_PHOTO/HP_CAND=photo
   (archive/fast, edit excluded), --only-photo isolation,
   HP_PHOTO_CFG forces one config. Ideas only, clean-room
   integer; no AGPL/GPL/libjxl code. */""")

rep("""static int hp_cand(const char*name){""",
"""#include "photo.inc.c"

static int hp_cand(const char*name){""")

rep("""        if(g_tier==2) return strcmp(name,"vs")!=0&&strcmp(name,"cjxl")!=0
                            &&strcmp(name,"gctx")!=0;""",
"""        if(g_tier==2) return strcmp(name,"vs")!=0&&strcmp(name,"cjxl")!=0
                            &&strcmp(name,"gctx")!=0
                            &&strcmp(name,"photo")!=0;""")
rep("""    if(g_tier==2) return strcmp(name,"vs")!=0&&strcmp(name,"cjxl")!=0&&strcmp(name,"gctx")!=0; /* edit: pal+flat+recomp */""",
"""    if(g_tier==2) return strcmp(name,"vs")!=0&&strcmp(name,"cjxl")!=0&&strcmp(name,"gctx")!=0&&strcmp(name,"photo")!=0; /* edit: pal+flat+recomp */""")

rep("""        int only_cjxl=0, only_cjpal=0, only_vs2=0, only_casc=0, only_flat2=0;""",
"""        int only_cjxl=0, only_cjpal=0, only_vs2=0, only_casc=0, only_flat2=0;
        int only_photo=0;""")
rep("""            if(!strcmp(argv[i],"--only-flat2"))only_flat2=1;""",
"""            if(!strcmp(argv[i],"--only-flat2"))only_flat2=1;
            if(!strcmp(argv[i],"--only-photo"))only_photo=1;""")
rep("""        if(only_casc){""",
"""        if(only_photo){
            size_t len=0; uint8_t *p=ph_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-photo failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',17,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-photo size %zu\\n",len+9);
            return 0;
        }
        if(only_casc){""")

rep("""           (hp_cand("vs")||hp_cand("pal")||hp_cand("flat")||
            hp_cand("flat2")||hp_cand("cjxl")||hp_cand("recomp")||
            vs2_enabled()||casc_enabled()||jcasc_enabled())){""",
"""            (hp_cand("vs")||hp_cand("pal")||hp_cand("flat")||
            hp_cand("flat2")||hp_cand("cjxl")||hp_cand("recomp")||
            hp_cand("photo")||
            vs2_enabled()||casc_enabled()||jcasc_enabled())){""")

rep("""            int ca0=const_alpha(px,n);
            if(cand&&cand_len<best_len&&cand_len+9<n*4&&""",
"""            if(hp_cand("photo")&&g_tier!=2&&
               (!getenv("HP_PHOTO")||atoi(getenv("HP_PHOTO")))&&
               ((getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))||
                (getenv("HP_PHOTO")&&atoi(getenv("HP_PHOTO")))||
                (getenv("HP_CAND")&&strstr(getenv("HP_CAND"),"photo")))){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                /* gate: fitted predictor only pays on photo-class
                   content (best > 0.25 B/px archive, 0.5 fast);
                   HP_PHOTO_NOGATE overrides */
                int go=getenv("HP_PHOTO_NOGATE")!=NULL||
                       cur_best*(g_tier==0?4:2)>n;
                fprintf(stderr,"cand photo gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);
                if(go){
                    size_t len=0;
                    uint8_t *p=ph_encode(px,w,h,&len);
                    fprintf(stderr,"cand photo size=%zu\\n",p?len+9:0);
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=17; cand_hdr8=0;
                        cand_name="photo"; }
                    else free(p);
                }
            }
            int ca0=const_alpha(px,n);
            if(cand&&cand_len<best_len&&cand_len+9<n*4&&""")

rep("""        if(hdr[3]==3){ /* flat/logo mode (work-flat) */""",
"""        if(hdr[3]==17){ /* fitted photo predictor (work-photopred) */
            if(ph_decode(data,len,px,w,h)){
                fprintf(stderr,"photo decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==3){ /* flat/logo mode (work-flat) */""")

tmp = os.path.join(BASE, "holopress6.c.tmp")
open(tmp, "w").write(src)
os.replace(tmp, os.path.join(BASE, "holopress6.c"))
print("patched ok", len(src))
