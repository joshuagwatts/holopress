#!/usr/bin/env python3
"""Synthfeat gated trial (candidate only): merge15 base + cathedral
med3+prevres synthesized program (work-discovery-synth KEEP) as a
feature inside bitmix only. New hdr37 / ext7 / cfg13 byte after
cfg12; merge15 decoder clean-rejects hdr37. cfg13 modes:
 1 synth corr replaces MED base (OLS taps/act vs synth med)
 2 synth pred replaces final pred (no bias/OLS in pred)
 3 synth corr added to final pred
 4 hand-simple med3(eW+dWW,eN+dNN,0)+3/4,3/8 prevres, MED-base
 5 hand-simple replaces final pred
 6 synth ch0-only, MED-base    7 prevres-only (ch1/ch2), MED-base
 9 blend final pred with synth pred
11 synth residual as source feature (candres[7]/src_ind slot,
   pred unchanged; replaces indirect-residual source input)
Program (transformed-channel space, ch = bitmix channel index,
prevres = previous decoded channel actual-MED, westres =
same-channel W actual-MED, borders x<2|y<2|x=w-1 corr=0):
 ch0 med3(med3(med3(eN,dWW,gNE),med3(gW,gN,-westres),eN),eN+dNN,eW)
 ch1 avg(prevres,prevres>>1)   ch2 (prevres-(prevres>>2))>>1  ch3 0
Leaves vs MED (med0, before pm/baserule/predsel synth adjustment;
winning cathedral cfgs have med0=MED): eW=W-med0 eN=N-med0
gW=W-NW gN=N-NW gNE=NE-N dWW=W-WW dNN=N-NN. Shr = arithmetic
(floor), matching synth.py Python >>.
Gate (HP_SYNTHFEAT=1, archive bitmix tournament, after tempgen
trials, exact abort, min-selection never-worse): completed best
hdr>=35 and 0.30<=best_len/n<=0.60 B/px (cathedral/shader band;
archive: exactly cathedral six, next hdr36 item flat-art-1 is
0.213). HP_SYNTHFEAT=1 implies HP_MERGE15=1 in host.
Creator: Joshua Garrett Watts / Holowatts. Clean-room."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
# gated trial set: cfg..cfg12,cfg13 (screened, see RESULTS.md)
TRIALS = [  # A9 blend, C9 blend (helix/curved base), A7 prevres
    (13,15,255,0,201,66,42,239,241,27,0,59,9),
    (13,15,191,64,73,226,42,155,241,31,61,27,9),
    (13,15,255,0,201,66,42,239,241,27,0,59,7),
]
def load(n): return open(os.path.join(BASE, n)).read()
def save(n, s):
    tmp = os.path.join(BASE, n + ".tmp"); open(tmp, "w").write(s)
    os.replace(tmp, os.path.join(BASE, n)); print("patched", n, len(s))
def rep(s, old, new, cnt=1):
    assert s.count(old) == cnt, (old[:100], s.count(old))
    return s.replace(old, new)

s = load("bitmix.inc.c")
# state fields
s = rep(s, "    int cfg10, cfg11, cfg12, cur_model; int fc; /* cfg12>>4 */",
           "    int cfg10, cfg11, cfg12, cfg13, cur_model; int fc; /* cfg12>>4 */\n    int16_t *medresrow[3]; /* synthfeat: actual-MED rows */")
s = rep(s, "static int bm_state_init(BmState*s,int w,int cfg10,int lite,int cfg11,int cfg12){\n    memset(s,0,sizeof(*s));\n    s->cfg10=cfg10; s->cur_model=-1; s->lite=lite;\n    s->cfg11=lite?0:cfg11; s->cfg12=lite?0:cfg12;",
           "static int bm_state_init(BmState*s,int w,int cfg10,int lite,int cfg11,int cfg12,int cfg13){\n    memset(s,0,sizeof(*s));\n    s->cfg10=cfg10; s->cur_model=-1; s->lite=lite;\n    s->cfg11=lite?0:cfg11; s->cfg12=lite?0:cfg12;\n    s->cfg13=lite?0:cfg13;")
s = rep(s, "    for(int r=0;r<3;r++) s->resrow[r]=calloc((size_t)w*4,2);\n    return 1; }",
           "    for(int r=0;r<3;r++) s->resrow[r]=calloc((size_t)w*4,2);\n    if(s->cfg13) for(int r=0;r<3;r++)\n        s->medresrow[r]=calloc((size_t)w*4,2);\n    return 1; }")
s = rep(s, "    for(int r=0;r<3;r++) free(s->resrow[r]); }",
           "    for(int r=0;r<3;r++) free(s->resrow[r]);\n    for(int r=0;r<3;r++) free(s->medresrow[r]); }")
# synth correction helper after bm_med3
s = rep(s, """static inline int bm_magbk(int m){""",
"""/* synthfeat correction (cfg13); see patch_synthfeat.py header */
static inline int bm_synth_corr(int mode,int ch,int eW,int eN,int gW,
    int gN,int gNE,int dWW,int dNN,int prevmedres,int westres){
    if(ch==3) return 0;
    int hand=(mode==4||mode==5);
    if(ch==0){
        if(mode==7) return 0;
        if(hand) return bm_med3(eW+dWW,eN+dNN,0);
        return bm_med3(bm_med3(bm_med3(eN,dWW,gNE),
                               bm_med3(gW,gN,-westres),eN),
                       eN+dNN,eW);
    }
    if(mode==6) return 0;
    if(ch==1) return (prevmedres+(prevmedres>>1))>>1;
    return (prevmedres-(prevmedres>>2))>>1;
}
static inline int bm_magbk(int m){""")
# walk: medres rows + prevmedres local
s = rep(s, """        int16_t *rcur=s->resrow[y%3];
        int16_t *rprev=s->resrow[(y+2)%3];
        int16_t *rprev2=s->resrow[(y+1)%3];""",
"""        int16_t *rcur=s->resrow[y%3];
        int16_t *rprev=s->resrow[(y+2)%3];
        int16_t *rprev2=s->resrow[(y+1)%3];
        int16_t *mrcur=s->cfg13?s->medresrow[y%3]:NULL;""")
s = rep(s, "            int vals[4]; int prevres=0, prevchv=0;",
           "            int vals[4]; int prevres=0, prevchv=0, prevmedres=0;")
# flat-equal shortcut: medres=0
s = rep(s, """                    rcur[x*4+ch]=(int16_t)err;
                    prevres=err; prevchv=vv&255;""",
"""                    rcur[x*4+ch]=(int16_t)err;
                    if(mrcur) mrcur[x*4+ch]=0;
                    prevmedres=0;
                    prevres=err; prevchv=vv&255;""")
# main channel loop: synth after med set, before taps
s = rep(s, """                s->med=med;
                int taps[12]={Wv[ch]-med,Nv[ch]-med,NWv[ch]-med,""",
"""                s->med=med;
                int med0=med, synthcorr=0;
                if(s->cfg13&&x>=2&&y>=2&&x+1<w){
                    synthcorr=bm_synth_corr(s->cfg13,ch,
                        Wv[ch]-med0,Nv[ch]-med0,Wv[ch]-NWv[ch],
                        Nv[ch]-NWv[ch],NEv[ch]-Nv[ch],Wv[ch]-WWv[ch],
                        Nv[ch]-NNv[ch],prevmedres,
                        x?mrcur[(x-1)*4+ch]:0);
                    if(s->cfg13==1||s->cfg13==4||s->cfg13==6
                       ||s->cfg13==7){ med=med0+synthcorr; s->med=med; }
                }
                int taps[12]={Wv[ch]-med,Nv[ch]-med,NWv[ch]-med,""")
# pred adjustment after clamp
s = rep(s, """                if(pred<s->plo_ch[ch])pred=s->plo_ch[ch];
                if(pred>s->phi_ch[ch])pred=s->phi_ch[ch];
                s->pred=pred;
                int spread=0;""",
"""                if(s->cfg13==2||s->cfg13==5) pred=med0+synthcorr;
                else if(s->cfg13==3) pred+=synthcorr;
                else if(s->cfg13==9) pred=(pred+med0+synthcorr)>>1;
                if(pred<s->plo_ch[ch])pred=s->plo_ch[ch];
                if(pred>s->phi_ch[ch])pred=s->phi_ch[ch];
                s->pred=pred;
                int spread=0;""")
# source-feature mode 11
s = rep(s, """                        s->wres,indr==0x7FFFFFFF?0:indr};""",
"""                        s->wres,s->cfg13==11?(med0+synthcorr-pred)
                            :(indr==0x7FFFFFFF?0:indr)};""")
# medres store + prevmedres in update section
s = rep(s, """                    rcur[x*4+ch]=(int16_t)err;
                    prevres=err; prevchv=vals[ch]&255;""",
"""                    rcur[x*4+ch]=(int16_t)err;
                    if(mrcur) mrcur[x*4+ch]=(int16_t)(vals[ch]-med0);
                    prevmedres=vals[ch]-med0;
                    prevres=err; prevchv=vals[ch]&255;""")
# encode_cfg signature + header write
s = rep(s, """                                  int cfg11,int cfg12,unsigned mask,
                                  size_t limit,size_t*out_len,int lite){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,lite,cfg11,cfg12);""",
"""                                  int cfg11,int cfg12,unsigned mask,
                                  size_t limit,size_t*out_len,int lite,
                                  int cfg13){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,lite,cfg11,cfg12,cfg13);""")
s = rep(s, """    if((cfg9||cfg10||cfg11||cfg12)&&!cfg8) cfg8=32; /* cfg9-12 need cfg8 carrier */
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+((cfg9||cfg10||cfg11||cfg12)?1:0)
                  +((cfg10||cfg11||cfg12)?1:0)+((cfg11||cfg12)?1:0)
                  +(cfg12?1:0)+(size_t)nconst*2;""",
"""    if((cfg9||cfg10||cfg11||cfg12||cfg13)&&!cfg8) cfg8=32;
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)
                  +((cfg9||cfg10||cfg11||cfg12||cfg13)?1:0)
                  +((cfg10||cfg11||cfg12||cfg13)?1:0)
                  +((cfg11||cfg12||cfg13)?1:0)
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
# decode2 ext7
s = rep(s, "    int cfg7=0, cfg8=0, cfg9=0, cfg10=0, cfg11=0, cfg12=0; size_t mb=6;",
           "    int cfg7=0, cfg8=0, cfg9=0, cfg10=0, cfg11=0, cfg12=0, cfg13=0; size_t mb=6;")
s = rep(s, """            if(ext>=5){ if(len<17) return 1; cfg12=data[11]; mb=12; } }""",
"""            if(ext>=5){ if(len<17) return 1; cfg12=data[11]; mb=12; }
            if(ext>=7){ if(len<18) return 1; cfg13=data[12]; mb=13; } }""")
s = rep(s, """    if(ext==5&&(cfg12&0xF0)) return 1; /* flatclose bits need hdr36 */
    if(ext==6&&!(cfg12&0xF0)) return 1;
    if(ext>6) return 1;""",
"""    if(ext==5&&(cfg12&0xF0)) return 1; /* flatclose bits need hdr36 */
    if(ext==6&&!(cfg12&0xF0)) return 1;
    if(ext==7&&!(cfg13>=1&&cfg13<=11)) return 1;
    if(ext>7) return 1;""")
s = rep(s, "    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12);",
           "    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12,cfg13);")
# forced cfg parse
s = rep(s, """        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0,cfg10=0,cfg11=0,cfg12=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10,&cfg11,&cfg12);""",
"""        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0,cfg10=0,cfg11=0,cfg12=0,cfg13=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10,&cfg11,&cfg12,&cfg13);""")
s = rep(s, """        if(hdr3&&lite)*hdr3=33;
        else if(hdr3&&(cfg12&0xF0))*hdr3=36;""",
"""        if(hdr3&&lite)*hdr3=33;
        else if(hdr3&&cfg13)*hdr3=37;
        else if(hdr3&&(cfg12&0xF0))*hdr3=36;""")
s = rep(s, """                                 cfg6,cfg7,cfg8,cfg9,lite?0:cfg10,
                                 lite?0:cfg11,lite?0:cfg12,mask,0,out_len,lite); }""",
"""                                 cfg6,cfg7,cfg8,cfg9,lite?0:cfg10,
                                 lite?0:cfg11,lite?0:cfg12,mask,0,out_len,lite,
                                 lite?0:cfg13); }""")
# existing trial call sites: append ,0 cfg13
s = rep(s, """                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],0,0,mask,""",
           """                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],0,0,mask,""")
for old, new in [
  ("""                                           :host_limit):0,&len,0);""",
   """                                           :host_limit):0,&len,0,0);"""),
]:
    s = rep(s, old, new)
# holes3/flatclose/tempgen identical call tails (3x)
old = """                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0);"""
assert s.count(old) == 3, s.count(old)
s = s.replace(old, """                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,0);""")
# lite call sites
s = rep(s, "        tr_id[8],0,0,0,mask,limit,&len,1);",
           "        tr_id[8],0,0,0,mask,limit,&len,1,0);")
s = rep(s, "            tr_lit[7],tr_lit[8],0,0,0,mask,lim,&len2,1);",
           "            tr_lit[7],tr_lit[8],0,0,0,mask,lim,&len2,1,0);")
# gated synthfeat trials after tempgen block, before final return of encode3
trials_c = ",\n            ".join("{" + ",".join(str(v) for v in t) + "}" for t in TRIALS)
s = rep(s, """    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}
/* work-bitmixlite trials""",
"""    /* synthfeat added trials (HP_SYNTHFEAT=1 only; hdr37 cfg13,
       cathedral med3+prevres feature, exact abort, min-selection
       never-worse; gate: completed best hdr>=35 and
       0.30<=best_len/n<=0.60 B/px shader band). */
    if(use3&&merge12&&best&&best_hdr>=35
       &&best_len*100>=(size_t)w*h*30&&best_len*100<=(size_t)w*h*60
       &&getenv("HP_SYNTHFEAT")&&atoi(getenv("HP_SYNTHFEAT"))){
        static const int trials_sf[][13]={
            %s,
        };
        for(int t=0;t<(int)(sizeof(trials_sf)/sizeof(trials_sf[0]));t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_sf[t][0],trials_sf[t][1],trials_sf[t][2],
                trials_sf[t][3],trials_sf[t][4],trials_sf[t][5],
                trials_sf[t][6],trials_sf[t][7],trials_sf[t][8],
                trials_sf[t][9],trials_sf[t][10],trials_sf[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,trials_sf[t][12]);
            fprintf(stderr,"cand bitmix synthfeat trial%%d size=%%zu\\n",
                    t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=37; }
            else free(p);
        }
    }
    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}
/* work-bitmixlite trials""" % trials_c)
save("bitmix.inc.c", s)

h = load("holopress6.c")
h = rep(h, """    /* merge15: HP_MERGE15=1 = tempgen gated archive trials""",
"""    /* synthfeat: HP_SYNTHFEAT=1 = cathedral med3+prevres gated
       bitmix trials (hdr37 cfg13) + merge15. Explicit env wins. */
    if(getenv("HP_SYNTHFEAT")&&atoi(getenv("HP_SYNTHFEAT"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    /* merge15: HP_MERGE15=1 = tempgen gated archive trials""")
h = rep(h, """        if(hdr[3]>36){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);""",
"""        if(hdr[3]>37){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);""")
save("holopress6.c", h)

g = load("harness.c")
g = rep(g, "if(n<9||(in[3]!=28&&(in[3]<30||in[3]>36))) return 1;",
           "if(n<9||(in[3]!=28&&(in[3]<30||in[3]>37))) return 1;")
save("harness.c", g)
print("synthfeat patched ok, trials", TRIALS)
