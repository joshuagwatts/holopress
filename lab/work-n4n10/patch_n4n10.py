#!/usr/bin/env python3
"""N4/N10 gated trials (candidate only) on merge15 base.
Discovery-MI ranked trials: N4 normalized position (4x4 quadrant
of x/W,y/H) and N10 far-diagonal residual at (x+2,y-1), as new
literal-stage mixer models 100-103, signaled by new hdr37 +
cfg13 byte (bit0=N4 models 100/101, bit1=N10 models 102/103).
HP_N4N10=1|2|3 (N4|N10|both) implies HP_MERGE15=1; gated
archive trials after tempgen, exact abort vs incumbent/host
limit, min-selection never-worse; gate: completed bitmix best
(same as holes3/flatclose; banked merge15 logs show best
completes exactly on the 20 hdr35/36 items). Trial base cfgs
= winner families A tempgen-T8, D flatclose-screenshot,
E flatclose-helix, F flatclose-flat. Old decoders clean-reject
hdr37 (host hdr>36, bitmix ext>6 in merge15).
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

s = load("bitmix.inc.c")
s = rep(s, "#define BM_NM 100 /* +12 copy, +8 cfg9, +16 cfg10, +12 cfg11 */",
           "#define BM_NM 104 /* +12 copy, +8 cfg9, +16 cfg10, +12 cfg11, +4 cfg13 */")
s = rep(s, "    1<<19,1<<10,1<<18,1<<10}; /* cfg11 models 88-99 */",
           "    1<<19,1<<10,1<<18,1<<10,\n    1<<11,1<<12,1<<11,1<<12}; /* cfg11 88-99, cfg13 100-103 */")
s = rep(s, "    int cfg10, cfg11, cfg12, cur_model; int fc; /* cfg12>>4 */",
           "    int cfg10, cfg11, cfg12, cfg13, cur_model; int fc; /* cfg12>>4 */")
s = rep(s, "    int wres,nres,nwres,neres,wwres,nnres;",
           "    int wres,nres,nwres,neres,wwres,nnres,fdres;\n    int normpos, hgt; /* cfg13: 4x4 normalized position */")
# ishash table: extend to 104 entries, guard m<104
s = rep(s, "    static const uint8_t h[100]={",
           "    static const uint8_t h[104]={")
s = rep(s, "      0,1,0,1,1,0,1,0,1,0,1,0};\n    return m>=0&&m<100?h[m]:0; }",
           "      0,1,0,1,1,0,1,0,1,0,1,0,0,0,0,0};\n    return m>=0&&m<104?h[m]:0; }")
# act selection + lists (literal stage only)
s = rep(s, "    if(s->cfg11&16) for(int m=96;m<100;m++) act[m]=1;\n    { size_t total=0;",
           "    if(s->cfg11&16) for(int m=96;m<100;m++) act[m]=1;\n"
           "    if(s->cfg13&1){ act[100]=1; act[101]=1; }\n"
           "    if(s->cfg13&2){ act[102]=1; act[103]=1; }\n"
           "    { size_t total=0;")
s = rep(s, "      if(s->cfg11&16) for(int m=96;m<100;m++) BM_ACT(s->act_non,nn,m);",
           "      if(s->cfg11&16) for(int m=96;m<100;m++) BM_ACT(s->act_non,nn,m);\n"
           "      if(s->cfg13&1){ BM_ACT(s->act_copy,nc,100); BM_ACT(s->act_lit,nl,100); BM_ACT(s->act_non,nn,100); BM_ACT(s->act_lit,nl,101); }\n"
           "      if(s->cfg13&2){ BM_ACT(s->act_lit,nl,102); BM_ACT(s->act_lit,nl,103); }")
s = rep(s, "        -1,-1,-1,15,-1,-1,-1,-1,0,-1,-1,-1};",
           "        -1,-1,-1,15,-1,-1,-1,-1,0,-1,-1,-1,-1,-1,-1,-1};")
# idx computation after cfg11 block
s = rep(s, """    if(s->cfg11&16) idx[99]=(((sc&15)<<6)|((s->actbk&7)<<3)|((s->eqbits>>3)&7));
    }""",
"""    if(s->cfg11&16) idx[99]=(((sc&15)<<6)|((s->actbk&7)<<3)|((s->eqbits>>3)&7));
    }
    if(s->cfg13&1){ /* N4 normalized position 4x4 */
    idx[100]=((s->normpos*16+sc)*4+ch)*2+(node&1);
    { int d1=s->wv>s->nwv?s->wv-s->nwv:s->nwv-s->wv;
      int d2=s->nv>s->nwv?s->nv-s->nwv:s->nwv-s->nv;
      int dir=d1*2<d2?0:d2*2<d1?1:2; /* orientation */
      idx[101]=((s->normpos*3+dir)*16+sc)*4+ch; } }
    if(s->cfg13&2){ /* N10 far-diagonal residual (x+2,y-1) */
    idx[102]=((bm_resbk(s->fdres)*16+sc)*4+ch)*2+(node&1);
    idx[103]=((bm_magbk(s->fdres)*8+bm_magbk(s->neres))*16+sc)*4+ch; }""")
# walk: hgt + normpos per pixel + fdres in both channel loops
s = rep(s, "    s->w=w;\n    int16_t zero_vals[4];",
           "    s->w=w; s->hgt=h;\n    int16_t zero_vals[4];")
s = rep(s, "        for(int x=0;x<w;x++){\n            s->x=x;",
           "        for(int x=0;x<w;x++){\n            s->x=x;\n"
           "            if(s->cfg13&1){ int qx=w>1?(x*4)/w:0; if(qx>3)qx=3;\n"
           "                int qy=h>1?(y*4)/h:0; if(qy>3)qy=3;\n"
           "                s->normpos=qy*4+qx; }")
s = rep(s, "s->neres=(y&&x+1<w)?rprev[(x+1)*4+ch]:s->nres;",
           "s->neres=(y&&x+1<w)?rprev[(x+1)*4+ch]:s->nres;\n"
           "                    s->fdres=(y&&x+2<w)?rprev[(x+2)*4+ch]:s->neres;",
           cnt=2)
# encode_cfg signature + cfg13 state + payload carrier chain
s = rep(s, """static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,int cfg8,int cfg9,int cfg10,
                                  int cfg11,int cfg12,unsigned mask,
                                  size_t limit,size_t*out_len,int lite){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,lite,cfg11,cfg12);""",
"""static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,int cfg8,int cfg9,int cfg10,
                                  int cfg11,int cfg12,int cfg13,unsigned mask,
                                  size_t limit,size_t*out_len,int lite){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,lite,cfg11,cfg12);
    s->cfg13=lite?0:cfg13;""")
s = rep(s, """    if((cfg9||cfg10||cfg11||cfg12)&&!cfg8) cfg8=32; /* cfg9-12 need cfg8 carrier */
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+((cfg9||cfg10||cfg11||cfg12)?1:0)
                  +((cfg10||cfg11||cfg12)?1:0)+((cfg11||cfg12)?1:0)
                  +(cfg12?1:0)+(size_t)nconst*2;""",
"""    if((cfg9||cfg10||cfg11||cfg12||cfg13)&&!cfg8) cfg8=32; /* cfg9-13 need cfg8 carrier */
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+((cfg9||cfg10||cfg11||cfg12||cfg13)?1:0)
                  +((cfg10||cfg11||cfg12||cfg13)?1:0)+((cfg11||cfg12||cfg13)?1:0)
                  +((cfg12||cfg13)?1:0)+(cfg13?1:0)+(size_t)nconst*2;""")
s = rep(s, """    if(cfg9||cfg10||cfg11||cfg12) out[mb++]=(uint8_t)cfg9;
    if(cfg10||cfg11||cfg12) out[mb++]=(uint8_t)cfg10;
    if(cfg11||cfg12) out[mb++]=(uint8_t)cfg11;
    if(cfg12) out[mb++]=(uint8_t)cfg12;""",
"""    if(cfg9||cfg10||cfg11||cfg12||cfg13) out[mb++]=(uint8_t)cfg9;
    if(cfg10||cfg11||cfg12||cfg13) out[mb++]=(uint8_t)cfg10;
    if(cfg11||cfg12||cfg13) out[mb++]=(uint8_t)cfg11;
    if(cfg12||cfg13) out[mb++]=(uint8_t)cfg12;
    if(cfg13) out[mb++]=(uint8_t)cfg13;""")
# decode ext7
s = rep(s, "    int cfg7=0, cfg8=0, cfg9=0, cfg10=0, cfg11=0, cfg12=0; size_t mb=6;",
           "    int cfg7=0, cfg8=0, cfg9=0, cfg10=0, cfg11=0, cfg12=0, cfg13=0; size_t mb=6;")
s = rep(s, """            if(ext>=5){ if(len<17) return 1; cfg12=data[11]; mb=12; } }""",
"""            if(ext>=5){ if(len<17) return 1; cfg12=data[11]; mb=12; }
            if(ext>=7){ if(len<18) return 1; cfg13=data[12]; mb=13; } }""")
s = rep(s, """    if(ext==6&&!(cfg12&0xF0)) return 1;
    if(ext>6) return 1;
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12);""",
"""    if(ext==6&&!(cfg12&0xF0)) return 1;
    if(ext==7&&(cfg13<1||cfg13>3)) return 1; /* hdr37 cfg13 bits */
    if(ext>7) return 1;
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12);
    s->cfg13=ext==7?cfg13:0;""")
# forced cfg: 13th value cfg13, hdr37, HP_BITMIX_LIMIT exact abort
s = rep(s, """        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0,cfg10=0,cfg11=0,cfg12=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10,&cfg11,&cfg12);
        int lite=getenv("HP_BITMIX_LITE")&&atoi(getenv("HP_BITMIX_LITE"));
        if(hdr3&&lite)*hdr3=33;
        else if(hdr3&&(cfg12&0xF0))*hdr3=36;""",
"""        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0,cfg10=0,cfg11=0,cfg12=0,cfg13=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10,&cfg11,&cfg12,&cfg13);
        int lite=getenv("HP_BITMIX_LITE")&&atoi(getenv("HP_BITMIX_LITE"));
        if(hdr3&&lite)*hdr3=33;
        else if(hdr3&&cfg13)*hdr3=37;
        else if(hdr3&&(cfg12&0xF0))*hdr3=36;""")
s = rep(s, """        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,cfg9,lite?0:cfg10,
                                 lite?0:cfg11,lite?0:cfg12,mask,0,out_len,lite); }""",
"""        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,cfg9,lite?0:cfg10,
                                 lite?0:cfg11,lite?0:cfg12,lite?0:cfg13,mask,
                                 getenv("HP_BITMIX_LIMIT")?
                                   (size_t)atol(getenv("HP_BITMIX_LIMIT")):0,
                                 out_len,lite); }""")
# existing trial call sites pass cfg13=0
s = rep(s, """                                     tr[t][4],tr[t][5],
                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],0,0,mask,""",
"""                                     tr[t][4],tr[t][5],
                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],0,0,0,mask,""")
for name in ("trials_h3", "trials_fc", "trials_tg"):
    s = rep(s, f"""                {name}[t][9],{name}[t][10],{name}[t][11],
                mask,""",
f"""                {name}[t][9],{name}[t][10],{name}[t][11],0,
                mask,""")
s = rep(s, """    uint8_t *best=bitmix_encode_cfg(px,w,h,tr_id[0],tr_id[1],
        tr_id[2],tr_id[3],tr_id[4],tr_id[5],tr_id[6],tr_id[7],
        tr_id[8],0,0,0,mask,limit,&len,1);""",
"""    uint8_t *best=bitmix_encode_cfg(px,w,h,tr_id[0],tr_id[1],
        tr_id[2],tr_id[3],tr_id[4],tr_id[5],tr_id[6],tr_id[7],
        tr_id[8],0,0,0,0,mask,limit,&len,1);""")
s = rep(s, """        uint8_t *p=bitmix_encode_cfg(px,w,h,tr_lit[0],tr_lit[1],
            tr_lit[2],tr_lit[3],tr_lit[4],tr_lit[5],tr_lit[6],
            tr_lit[7],tr_lit[8],0,0,0,mask,lim,&len2,1);""",
"""        uint8_t *p=bitmix_encode_cfg(px,w,h,tr_lit[0],tr_lit[1],
            tr_lit[2],tr_lit[3],tr_lit[4],tr_lit[5],tr_lit[6],
            tr_lit[7],tr_lit[8],0,0,0,0,mask,lim,&len2,1);""")
# gated N4/N10 trials after tempgen block, before final return
s = rep(s, """    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}""",
"""    /* n4n10 added trials (HP_N4N10=1|2|3, hdr37 cfg13; exact
       abort, min-selection never-worse; gate: completed best).
       Base cfgs = winner families tempgen-T8 / flatclose-
       screenshot / flatclose-helix / flatclose-flat. */
    { int n4n10=getenv("HP_N4N10")?atoi(getenv("HP_N4N10")):0;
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
                n4n10,mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0);
            fprintf(stderr,"cand bitmix n4n10-%d trial%d size=%zu\\n",
                    n4n10,t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=37; }
            else free(p);
        }
      } }
    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}""")
save("bitmix.inc.c", s)

h = load("holopress6.c")
h = rep(h, """    /* merge15: HP_MERGE15=1 = tempgen gated archive trials""",
"""    /* n4n10: HP_N4N10=1|2|3 = N4/N10/both gated hdr37 trials
       + merge15. Explicit lane env values win. */
    if(getenv("HP_N4N10")&&atoi(getenv("HP_N4N10"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    /* merge15: HP_MERGE15=1 = tempgen gated archive trials""")
h = rep(h, '        if(hdr[3]>36){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);',
           '        if(hdr[3]>37){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);')
save("holopress6.c", h)

g = load("harness.c")
g = rep(g, "    if(n<9||(in[3]!=28&&(in[3]<30||in[3]>36))) return 1;",
           "    if(n<9||(in[3]!=28&&(in[3]<30||in[3]>37))) return 1;")
save("harness.c", g)
print("n4n10 patched ok")
