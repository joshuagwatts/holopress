#!/usr/bin/env python3
"""Merge11 host wiring on merge10 holopress6.c: bitmix3 engine
(work-bitmix3, hdr31 cfg9, patch_bitmix3.py) + flathost cfg10
(hdr32, patch_flathost.py) merged into merge10.
HP_MERGE11=1 implies HP_BITMIX3 + HP_MERGE10 (archive tournament
only; explicit lane env values win, per merge10 convention).
hdr31/32 decode; tournament/isolation carry hdr30/31/32 from
bitmix_encode2/3. Plain / HP_MERGE10 (no HP_MERGE11/HP_BITMIX3)
byte-identical merge10. Creator: Joshua Garrett Watts / Holowatts.
Clean-room fixed-point; no fm4/PAQ/libjxl/AGPL/GPL/Grok code."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(BASE, "holopress6.c")).read()
def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:90], s.count(old))
    s = s.replace(old, new)

rep("""    if(getenv("HP_MERGE10")&&atoi(getenv("HP_MERGE10"))){
        if(!getenv("HP_MERGE9")) setenv("HP_MERGE9","1",1);
        if(!getenv("HP_BITMIX")) setenv("HP_BITMIX","1",1);
    }""",
"""    /* merge11: HP_MERGE11=1 = merge10 + bitmix3 (hdr31 cfg9,
       archive tournament). Explicit lane env values win. */
    if(getenv("HP_MERGE11")&&atoi(getenv("HP_MERGE11"))){
        if(!getenv("HP_BITMIX3")) setenv("HP_BITMIX3","1",1);
        if(!getenv("HP_MERGE10")) setenv("HP_MERGE10","1",1);
    }
    if(getenv("HP_BITMIX3")&&atoi(getenv("HP_BITMIX3"))){
        if(!getenv("HP_MERGE10")) setenv("HP_MERGE10","1",1);
    }
    if(getenv("HP_MERGE10")&&atoi(getenv("HP_MERGE10"))){
        if(!getenv("HP_MERGE9")) setenv("HP_MERGE9","1",1);
        if(!getenv("HP_BITMIX")) setenv("HP_BITMIX","1",1);
    }""")
rep("""            size_t len=0; uint8_t *p=bitmix_encode(px,w,h,&len);
            if(!p){ fprintf(stderr,"only-bitmix failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',30,(uint8_t)w,(uint8_t)(w>>8),""",
"""            size_t len=0; int bhdr=30;
            uint8_t *p=bitmix_encode2(px,w,h,&len,&bhdr);
            if(!p){ fprintf(stderr,"only-bitmix failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',(uint8_t)bhdr,(uint8_t)w,(uint8_t)(w>>8),""")
rep("""                    size_t len=0;
                    uint8_t *p=bitmix_encode(px,w,h,&len);""",
"""                    size_t len=0; int bhdr=30;
                    uint8_t *p=bitmix_encode3(px,w,h,&len,&bhdr,cur_best);""")
rep("""                        cand_hdr3=30; cand_hdr8=1; cand_name="bitmix";""",
"""                        cand_hdr3=bhdr; cand_hdr8=1; cand_name="bitmix";""")
rep("""        if(hdr[3]>30){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);
            return 1; }
        if(hdr[3]==30){ /* bitmix2 (work-bitmix2, renumbered) */
            if(bitmix_decode(data,len,px,w,h)){""",
"""        if(hdr[3]>32){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);
            return 1; }
        if(hdr[3]>=30){ /* bitmix hdr30 / bitmix3 hdr31 / flathost hdr32 */
            if(bitmix_decode2(data,len,px,w,h,hdr[3]-30)){""")
tmp = os.path.join(BASE, "holopress6.c.tmp")
open(tmp, "w").write(s)
os.replace(tmp, os.path.join(BASE, "holopress6.c"))
print("merge11 host patched ok", len(s))
