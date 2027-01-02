#!/usr/bin/env python3
"""Merge16 synth+N4N10 combined (candidate only) on merge15 base.
Synthfeat keeps hdr37/ext7/cfg13 (med3+prevres modes). N4/N10
renumbered hdr37->hdr38/ext8/cfg14 (bit0=N4 models 100/101,
bit1=N10 models 102/103) so both live in one tournament and
can combine in one file (cfg13 synth mode + cfg14 bits).
HP_MERGE16SN=1 = synth trials + N4N10 combined trials +
synth+N4 combined trials + merge15. HP_SYNTHFEAT=1 / HP_N4N10=
1|2|3 keep lane behavior (N4N10 now hdr38). Explicit env wins.
Exact abort + min-selection never-worse vs merge15.
Creator: Joshua Garrett Watts / Holowatts. Clean-room."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
def load(n): return open(os.path.join(BASE, n)).read()
def save(n, s):
    tmp = os.path.join(BASE, n + ".tmp"); open(tmp, "w").write(s)
    os.replace(tmp, os.path.join(BASE, n)); print("patched", n, len(s))
def rep(s, old, new, cnt=1):
    assert s.count(old) == cnt, (old[:90], s.count(old))
    return s.replace(old, new)

s = load("bitmix.inc.c")  # synthfeat-patched
s = rep(s, "#define BM_NM 100 /* +12 copy, +8 cfg9, +16 cfg10, +12 cfg11 */",
           "#define BM_NM 104 /* +12 copy, +8 cfg9, +16 cfg10, +12 cfg11, +4 cfg14 */")
s = rep(s, "    1<<19,1<<10,1<<18,1<<10}; /* cfg11 models 88-99 */",
           "    1<<19,1<<10,1<<18,1<<10,\n    1<<11,1<<12,1<<11,1<<12}; /* cfg11 88-99, cfg14 100-103 */")
s = rep(s, "    int cfg10, cfg11, cfg12, cfg13, cur_model; int fc; /* cfg12>>4 */",
           "    int cfg10, cfg11, cfg12, cfg13, cfg14, cur_model; int fc;")
s = rep(s, "    int wres,nres,nwres,neres,wwres,nnres;",
           "    int wres,nres,nwres,neres,wwres,nnres,fdres;\n    int normpos, hgt; /* cfg14: 4x4 normalized position */")
s = rep(s, "    static const uint8_t h[100]={",
           "    static const uint8_t h[104]={")
s = rep(s, "      0,1,0,1,1,0,1,0,1,0,1,0};\n    return m>=0&&m<100?h[m]:0; }",
           "      0,1,0,1,1,0,1,0,1,0,1,0,0,0,0,0};\n    return m>=0&&m<104?h[m]:0; }")
s = rep(s, "    if(s->cfg11&16) for(int m=96;m<100;m++) act[m]=1;\n    { size_t total=0;",
           "    if(s->cfg11&16) for(int m=96;m<100;m++) act[m]=1;\n"
           "    if(s->cfg14&1){ act[100]=1; act[101]=1; }\n"
           "    if(s->cfg14&2){ act[102]=1; act[103]=1; }\n"
           "    { size_t total=0;")
s = rep(s, "      if(s->cfg11&16) for(int m=96;m<100;m++) BM_ACT(s->act_non,nn,m);",
           "      if(s->cfg11&16) for(int m=96;m<100;m++) BM_ACT(s->act_non,nn,m);\n"
           "      if(s->cfg14&1){ BM_ACT(s->act_copy,nc,100); BM_ACT(s->act_lit,nl,100); BM_ACT(s->act_non,nn,100); BM_ACT(s->act_lit,nl,101); }\n"
           "      if(s->cfg14&2){ BM_ACT(s->act_lit,nl,102); BM_ACT(s->act_lit,nl,103); }")
s = rep(s, "        -1,-1,-1,15,-1,-1,-1,-1,0,-1,-1,-1};",
           "        -1,-1,-1,15,-1,-1,-1,-1,0,-1,-1,-1,-1,-1,-1,-1};")
s = rep(s, """    if(s->cfg11&16) idx[99]=(((sc&15)<<6)|((s->actbk&7)<<3)|((s->eqbits>>3)&7));
    }""",
"""    if(s->cfg11&16) idx[99]=(((sc&15)<<6)|((s->actbk&7)<<3)|((s->eqbits>>3)&7));
    }
    if(s->cfg14&1){ /* N4 normalized position 4x4 */
    idx[100]=((s->normpos*16+sc)*4+ch)*2+(node&1);
    { int d1=s->wv>s->nwv?s->wv-s->nwv:s->nwv-s->wv;
      int d2=s->nv>s->nwv?s->nv-s->nwv:s->nwv-s->nv;
      int dir=d1*2<d2?0:d2*2<d1?1:2;
      idx[101]=((s->normpos*3+dir)*16+sc)*4+ch; } }
    if(s->cfg14&2){ /* N10 far-diagonal residual (x+2,y-1) */
    idx[102]=((bm_resbk(s->fdres)*16+sc)*4+ch)*2+(node&1);
    idx[103]=((bm_magbk(s->fdres)*8+bm_magbk(s->neres))*16+sc)*4+ch; }""")
# state init cfg14
s = rep(s, "static int bm_state_init(BmState*s,int w,int cfg10,int lite,int cfg11,int cfg12,int cfg13){",
           "static int bm_state_init(BmState*s,int w,int cfg10,int lite,int cfg11,int cfg12,int cfg13,int cfg14){")
s = rep(s, "    s->cfg13=lite?0:cfg13;",
           "    s->cfg13=lite?0:cfg13; s->cfg14=lite?0:cfg14;")
# walk
s = rep(s, "    s->w=w;\n    int16_t zero_vals[4];",
           "    s->w=w; s->hgt=h;\n    int16_t zero_vals[4];")
s = rep(s, "        for(int x=0;x<w;x++){\n            s->x=x;",
           "        for(int x=0;x<w;x++){\n            s->x=x;\n"
           "            if(s->cfg14&1){ int qx=w>1?(x*4)/w:0; if(qx>3)qx=3;\n"
           "                int qy=h>1?(y*4)/h:0; if(qy>3)qy=3;\n"
           "                s->normpos=qy*4+qx; }")
s = rep(s, "s->neres=(y&&x+1<w)?rprev[(x+1)*4+ch]:s->nres;",
           "s->neres=(y&&x+1<w)?rprev[(x+1)*4+ch]:s->nres;\n"
           "                    s->fdres=(y&&x+2<w)?rprev[(x+2)*4+ch]:s->neres;",
           cnt=2)
# encode_cfg cfg14
s = rep(s, """                                  size_t limit,size_t*out_len,int lite,
                                  int cfg13){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,lite,cfg11,cfg12,cfg13);""",
"""                                  size_t limit,size_t*out_len,int lite,
                                  int cfg13,int cfg14){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,lite,cfg11,cfg12,cfg13,cfg14);""")
s = rep(s, """    if((cfg9||cfg10||cfg11||cfg12||cfg13)&&!cfg8) cfg8=32;
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)
                  +((cfg9||cfg10||cfg11||cfg12||cfg13)?1:0)
                  +((cfg10||cfg11||cfg12||cfg13)?1:0)
                  +((cfg11||cfg12||cfg13)?1:0)
                  +((cfg12||cfg13)?1:0)+(cfg13?1:0)+(size_t)nconst*2;""",
"""    if((cfg9||cfg10||cfg11||cfg12||cfg13||cfg14)&&!cfg8) cfg8=32;
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)
                  +((cfg9||cfg10||cfg11||cfg12||cfg13||cfg14)?1:0)
                  +((cfg10||cfg11||cfg12||cfg13||cfg14)?1:0)
                  +((cfg11||cfg12||cfg13||cfg14)?1:0)
                  +((cfg12||cfg13||cfg14)?1:0)
                  +((cfg13||cfg14)?1:0)+(cfg14?1:0)+(size_t)nconst*2;""")
s = rep(s, """    if(cfg9||cfg10||cfg11||cfg12||cfg13) out[mb++]=(uint8_t)cfg9;
    if(cfg10||cfg11||cfg12||cfg13) out[mb++]=(uint8_t)cfg10;
    if(cfg11||cfg12||cfg13) out[mb++]=(uint8_t)cfg11;
    if(cfg12||cfg13) out[mb++]=(uint8_t)cfg12;
    if(cfg13) out[mb++]=(uint8_t)cfg13;""",
"""    if(cfg9||cfg10||cfg11||cfg12||cfg13||cfg14) out[mb++]=(uint8_t)cfg9;
    if(cfg10||cfg11||cfg12||cfg13||cfg14) out[mb++]=(uint8_t)cfg10;
    if(cfg11||cfg12||cfg13||cfg14) out[mb++]=(uint8_t)cfg11;
    if(cfg12||cfg13||cfg14) out[mb++]=(uint8_t)cfg12;
    if(cfg13||cfg14) out[mb++]=(uint8_t)cfg13;
    if(cfg14) out[mb++]=(uint8_t)cfg14;""")
# decode ext8
s = rep(s, "    int cfg7=0, cfg8=0, cfg9=0, cfg10=0, cfg11=0, cfg12=0, cfg13=0; size_t mb=6;",
           "    int cfg7=0, cfg8=0, cfg9=0, cfg10=0, cfg11=0, cfg12=0, cfg13=0, cfg14=0; size_t mb=6;")
s = rep(s, "            if(ext>=7){ if(len<18) return 1; cfg13=data[12]; mb=13; } }",
           "            if(ext>=7){ if(len<18) return 1; cfg13=data[12]; mb=13; }\n"
           "            if(ext>=8){ if(len<19) return 1; cfg14=data[13]; mb=14; } }")
s = rep(s, """    if(ext==7&&!(cfg13>=1&&cfg13<=11)) return 1;
    if(ext>7) return 1;""",
"""    if(ext==7&&!(cfg13>=1&&cfg13<=11)) return 1;
    if(ext==8&&(!(cfg14>=1&&cfg14<=3)||!(cfg13==0||(cfg13>=1&&cfg13<=11)))) return 1;
    if(ext>8) return 1;""")
s = rep(s, "    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12,cfg13);",
           "    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12,cfg13,cfg14);")
# forced cfg: 14th cfg14, hdr38, HP_BITMIX_LIMIT
s = rep(s, """        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0,cfg10=0,cfg11=0,cfg12=0,cfg13=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10,&cfg11,&cfg12,&cfg13);
        int lite=getenv("HP_BITMIX_LITE")&&atoi(getenv("HP_BITMIX_LITE"));
        if(hdr3&&lite)*hdr3=33;
        else if(hdr3&&cfg13)*hdr3=37;""",
"""        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0,cfg10=0,cfg11=0,cfg12=0,cfg13=0,cfg14=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10,&cfg11,&cfg12,&cfg13,&cfg14);
        int lite=getenv("HP_BITMIX_LITE")&&atoi(getenv("HP_BITMIX_LITE"));
        if(hdr3&&lite)*hdr3=33;
        else if(hdr3&&cfg14)*hdr3=38;
        else if(hdr3&&cfg13)*hdr3=37;""")
s = rep(s, """                                 lite?0:cfg11,lite?0:cfg12,mask,0,out_len,lite,
                                 lite?0:cfg13); }""",
"""                                 lite?0:cfg11,lite?0:cfg12,mask,
                                 getenv("HP_BITMIX_LIMIT")?
                                   (size_t)atol(getenv("HP_BITMIX_LIMIT")):0,
                                 out_len,lite,lite?0:cfg13,lite?0:cfg14); }""")
# existing trial call sites: append ,0 cfg14
s = rep(s, "                                           :host_limit):0,&len,0,0);",
           "                                           :host_limit):0,&len,0,0,0);")
old = """                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,0);"""
assert s.count(old) == 3, s.count(old)
s = s.replace(old, """                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,0,0);""")
s = rep(s, "                     ?best_len:host_limit,&len,0,trials_sf[t][12]);",
           "                     ?best_len:host_limit,&len,0,trials_sf[t][12],0);")
s = rep(s, "        tr_id[8],0,0,0,mask,limit,&len,1,0);",
           "        tr_id[8],0,0,0,mask,limit,&len,1,0,0);")
s = rep(s, "            tr_lit[7],tr_lit[8],0,0,0,mask,lim,&len2,1,0);",
           "            tr_lit[7],tr_lit[8],0,0,0,mask,lim,&len2,1,0,0);")
# synth gate also under merge16sn
s = rep(s, """       &&getenv("HP_SYNTHFEAT")&&atoi(getenv("HP_SYNTHFEAT"))){""",
"""       &&((getenv("HP_SYNTHFEAT")&&atoi(getenv("HP_SYNTHFEAT")))
          ||(getenv("HP_MERGE16SN")&&atoi(getenv("HP_MERGE16SN"))))){""")
# N4 + combined trials before final return
s = rep(s, """    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}
/* work-bitmixlite trials""",
"""    /* merge16sn N4/N10 trials (HP_N4N10=1|2|3 or HP_MERGE16SN=1
       => bits3; hdr38 cfg14 renumbered from lane hdr37/cfg13;
       exact abort, min-selection; gate: completed best). */
    { int n4n10=getenv("HP_N4N10")?atoi(getenv("HP_N4N10")):0;
      if(getenv("HP_MERGE16SN")&&atoi(getenv("HP_MERGE16SN")))
          n4n10=3;
      if(use3&&merge12&&best&&n4n10>=1&&n4n10<=3){
        static const int trials_nn[][12]={
            {13,15,255,0,201,66,42,239,241,27,0,59},
            {0,207,255,0,9,160,42,143,40,18,1,26},
            {13,15,191,64,73,226,42,155,241,31,61,27},
            {2,15,253,0,9,64,36,159,248,191,29,255},
        };
        for(int t=0;t<4;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_nn[t][0],trials_nn[t][1],trials_nn[t][2],
                trials_nn[t][3],trials_nn[t][4],trials_nn[t][5],
                trials_nn[t][6],trials_nn[t][7],trials_nn[t][8],
                trials_nn[t][9],trials_nn[t][10],trials_nn[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,0,n4n10);
            fprintf(stderr,"cand bitmix n4n10-%d trial%d size=%zu\\n",
                    n4n10,t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=38; }
            else free(p);
        }
      } }
    /* merge16sn combined synth+N4N10 trials (HP_MERGE16SN=1;
       hdr38 cfg13=synth mode + cfg14=3; synth gate band). */
    if(use3&&merge12&&best&&best_hdr>=35
       &&best_len*100>=(size_t)w*h*30&&best_len*100<=(size_t)w*h*60
       &&getenv("HP_MERGE16SN")&&atoi(getenv("HP_MERGE16SN"))){
        static const int trials_sn[][13]={
            {13,15,255,0,201,66,42,239,241,27,0,59,9},
            {13,15,191,64,73,226,42,155,241,31,61,27,9},
            {13,15,255,0,201,66,42,239,241,27,0,59,7},
        };
        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_sn[t][0],trials_sn[t][1],trials_sn[t][2],
                trials_sn[t][3],trials_sn[t][4],trials_sn[t][5],
                trials_sn[t][6],trials_sn[t][7],trials_sn[t][8],
                trials_sn[t][9],trials_sn[t][10],trials_sn[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,trials_sn[t][12],3);
            fprintf(stderr,"cand bitmix synthn4 trial%d size=%zu\\n",
                    t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=38; }
            else free(p);
        }
    }
    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}
/* work-bitmixlite trials""")
save("bitmix.inc.c", s)

h = load("holopress6.c")  # synthfeat-patched host
h = rep(h, """    /* synthfeat: HP_SYNTHFEAT=1 = cathedral med3+prevres gated""",
"""    /* merge16sn: HP_MERGE16SN=1 = synth hdr37 + N4N10 hdr38
       (renumbered cfg14) + combined trials + merge15.
       HP_N4N10=1|2|3 = N4/N10/both hdr38 trials + merge15. */
    if(getenv("HP_MERGE16SN")&&atoi(getenv("HP_MERGE16SN"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    if(getenv("HP_N4N10")&&atoi(getenv("HP_N4N10"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    /* synthfeat: HP_SYNTHFEAT=1 = cathedral med3+prevres gated""")
h = rep(h, '        if(hdr[3]>37){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);',
           '        if(hdr[3]>38){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);')
save("holopress6.c", h)

g = load("harness.c")
g = rep(g, "if(n<9||(in[3]!=28&&(in[3]<30||in[3]>37))) return 1;",
           "if(n<9||(in[3]!=28&&(in[3]<30||in[3]>38))) return 1;")
save("harness.c", g)
print("merge16sn patched ok")
