#!/usr/bin/env python3
"""O2 per-tile64 predictor selection (candidate only, work-o2).

Base = merge15 (HP_MERGE15=1, archive 4,344,545; merge14
4,345,848). Discovery ledger O2: per-tile64 predictor choice
vs global, UB 3.07% archive, scaled 1.37% (cathedral 4.47,
flat 2.48, alpha 2.22, photo -0.90); unbanked in bitmix
(D+/G hosts already have tilepred, alpha2 inherits it;
bitmix has only causal predsel EMA + OLS/bias adaptation).

Mechanism: hdr37 bitmix extension, cfg13 byte after cfg12,
then packed 3-bit-per-entry predictor map after const-channel
int16s, before the arithmetic stream. Map entry per 64x64
tile (joint channels, oracle form) or per tile x channel.
Candidates: 0 W, 1 N, 2 NW, 3 NE, 4 incumbent med
(predbase+predmode+baserule), 5 avg(W,N), 6 grad W+N-NW.
Choice replaces med base before OLS taps/bias (predsel, if
on, still selects over it as candidate 0). Encoder scoring
is encoder-only (map transmitted, side charged in size):
heuristic residual cost over transformed planes, const
channels skipped, exact-neighbor-copy pixels downweighted
(token pool pays there, not literal). HP_O2_SCORE /
HP_O2_WCOPY / HP_O2_PEN_Q8 screen the scorer; decode never
reads env. cfg13 enum: 1 joint64, 2 perch64, 3 joint32,
4 perch32, 5 joint128, 6 perch128 (32/128 = sensitivity).
Old decoders clean-reject hdr37; new decoder rejects
ext7 with cfg13=0/invalid, map values >6, truncated map.

Gated trial: HP_O2=1 implies HP_MERGE15=1. After all
merge15 bitmix trials, if a completed best exists, beats
the host limit (bitmix will actually be chosen), and
baserule=0, run O2 mode(s) on the winning cfg with exact
abort vs incumbent best + min-selection => never-worse by
construction. Predicted-gain gate: trial aborts before the
walk unless scorer-predicted saving > map bytes + 32 B
(HP_O2_GATE_B overrides margin; forced-cfg screens ungated
and log predgain). HP_O2_MODES overrides mode list.
O10 tile-OLS alpha/photo rider: NOT implemented here --
alpha/photo winners are alpha2/escmix-photo/fitpred, not
bitmix; a rider in bitmix would not address those classes
and per-host format+fitting is not cheap. Stated, not faked.
Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code."""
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

# --- state fields ---
s = rep(s, "    int predema[4][16][7];\n",
"""    int predema[4][16][7];
    /* work-o2: per-tile predictor map (hdr37 cfg13) */
    int cfg13, o2tw, o2th, o2shift, o2perch;
    uint8_t *o2map; long long o2_predgain_q8;
""")
s = rep(s, "    for(int r=0;r<3;r++) free(s->resrow[r]); }",
        "    for(int r=0;r<3;r++) free(s->resrow[r]); free(s->o2map); }")

# --- helpers before bm_walk ---
helpers = r'''
/* ---- work-o2 per-tile predictor selection (hdr37 cfg13) ---- */
static int bm_o2_params(int cfg13,int*shift,int*perch){
    switch(cfg13){
        case 1: *shift=6; *perch=0; return 1;
        case 2: *shift=6; *perch=1; return 1;
        case 3: *shift=5; *perch=0; return 1;
        case 4: *shift=5; *perch=1; return 1;
        case 5: *shift=7; *perch=0; return 1;
        case 6: *shift=7; *perch=1; return 1;
        default: return 0;
    }
}
static size_t bm_o2_entries(BmState*s){
    return (size_t)s->o2tw*s->o2th*(s->o2perch?4:1); }
static size_t bm_o2_mapbytes(BmState*s){
    return s->cfg13?(bm_o2_entries(s)*3+7)/8:0; }
static int bm_o2_setup(BmState*s,int w,int h){
    s->o2map=NULL; s->o2tw=s->o2th=0;
    if(!s->cfg13) return 1;
    if(!bm_o2_params(s->cfg13,&s->o2shift,&s->o2perch)) return 0;
    int ts=1<<s->o2shift;
    s->o2tw=(w+ts-1)/ts; s->o2th=(h+ts-1)/ts;
    s->o2map=calloc(bm_o2_entries(s),1);
    return s->o2map!=NULL;
}
static inline int bm_o2_incumbent(BmState*s,int W,int N,int NW,int NE){
    int med;
    if(s->predbase==1){ int pp=W+N-NW;
        int pa=abs(pp-W),pb=abs(pp-N),pc=abs(pp-NW);
        med=(pa<=pb&&pa<=pc)?W:pb<=pc?N:NW; }
    else if(s->predbase==2) med=W+N-NW;
    else if(s->predbase==3) med=(W+N)>>1;
    else med=bm_med3(W,N,NW);
    int pm=(s->cfg11>>5)&7;
    if(pm==1) med=(W+N+NW)/3;
    else if(pm==2) med=(W+N+NE)/3;
    else if(pm==3) med=(3*W+3*N-2*NW)>>2;
    else if(pm==4){ int dd=W-N; if(dd<0)dd=-dd;
        if(dd<=16) med=(W+N)>>1; }
    else if(pm==5) med=(2*W+N)/3;
    else if(pm==6) med=(W+2*N)/3;
    else if(pm==7) med=(W+N+NW+NE)>>2;
    return med;
}
static inline int bm_o2_cand(int choice,int W,int N,int NW,int NE,
                             int incumbent){
    switch(choice){
        case 0: return W;
        case 1: return N;
        case 2: return NW;
        case 3: return NE;
        case 5: return (W+N)>>1;
        case 6: return W+N-NW;
        default: return incumbent;
    }
}
/* encoder-only map choice: heuristic residual cost per tile
   (x channel if perch) over transformed vals; const channels
   skipped; exact-neighbor-copy pixels downweighted x1/8 when
   HP_O2_WCOPY (default 1) since token bits pay there.
   HP_O2_SCORE: 0 tilepred stab q8, 1 abs, 2 gentle log,
   3 squared capped. HP_O2_PEN_Q8: score penalty added to
   every non-incumbent candidate (adaptation disruption). */
static void bm_o2_choose(BmState*s,const uint32_t*px,int w,int h){
    if(!s->cfg13||!s->o2map) return;
    int score_mode=hp_env_int("HP_O2_SCORE",0);
    int wcopy=hp_env_int("HP_O2_WCOPY",1);
    long pen=hp_env_int("HP_O2_PEN_Q8",0);
    size_t nent=bm_o2_entries(s);
    long long *score=calloc(nent*7,sizeof(long long));
    int16_t *rows[2];
    rows[0]=malloc((size_t)w*4*2); rows[1]=malloc((size_t)w*4*2);
    int zv[4]; bm_vals(s,0,zv);
    for(int y=0;y<h;y++){
        int16_t *cur=rows[y&1], *prv=rows[(y+1)&1];
        for(int x=0;x<w;x++){ int v[4];
            bm_vals(s,px[(size_t)y*w+x],v);
            for(int c=0;c<4;c++) cur[x*4+c]=(int16_t)v[c]; }
        for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int down=wcopy&&((x&&px[i]==px[i-1])||
                (y&&px[i]==px[i-w])||
                (x&&y&&px[i]==px[i-w-1])||
                (y&&x+1<w&&px[i]==px[i-w+1]));
            size_t tile=(size_t)(y>>s->o2shift)*s->o2tw
                        +(x>>s->o2shift);
            for(int ch=0;ch<4;ch++){
                if(s->constch[ch]) continue;
                int W=x?cur[(x-1)*4+ch]:zv[ch];
                int N=y?prv[x*4+ch]:zv[ch];
                int NW=(x&&y)?prv[(x-1)*4+ch]:zv[ch];
                int NE=(y&&x+1<w)?prv[(x+1)*4+ch]:N;
                int inc=bm_o2_incumbent(s,W,N,NW,NE);
                int val=cur[x*4+ch];
                size_t ent=s->o2perch?tile*4+ch:tile;
                for(int k=0;k<7;k++){
                    int r=val-bm_o2_cand(k,W,N,NW,NE,inc);
                    int a=r<0?-r:r; long cst;
                    if(score_mode==1) cst=(long)a<<4;
                    else if(score_mode==2)
                        cst=a==0?32:128+128*(31-__builtin_clz((unsigned)a));
                    else if(score_mode==3)
                        cst=a>64?4096:(long)a*a;
                    else { int mm=a?2*a-1:0;
                        cst=mm==0?77:256+307*(31-__builtin_clz((unsigned)mm)); }
                    if(down) cst>>=3;
                    score[ent*7+k]+=cst;
                }
            }
        }
    }
    s->o2_predgain_q8=0;
    for(size_t e=0;e<nent;e++){
        int bk=4; long long be=score[e*7+4];
        for(int k=0;k<7;k++){ if(k==4) continue;
            long long v=score[e*7+k]+pen;
            if(v<be){ be=v; bk=k; } }
        s->o2map[e]=(uint8_t)bk;
        s->o2_predgain_q8+=score[e*7+4]-score[e*7+bk];
    }
    free(score); free(rows[0]); free(rows[1]);
}
'''
s = rep(s, "/* shared per-pixel walk; encode reads px[], decode writes px[] */",
        helpers + "/* shared per-pixel walk; encode reads px[], decode writes px[] */")

# --- walk override: after baserule, before s->med=med ---
s = rep(s, """                s->med=med;
                int taps[12]={Wv[ch]-med,Nv[ch]-med,NWv[ch]-med,""",
"""                if(s->cfg13&&s->o2map){
                    size_t tile=(size_t)(y>>s->o2shift)*s->o2tw
                                +(x>>s->o2shift);
                    int choice=s->o2map[s->o2perch?tile*4+ch:tile];
                    med=bm_o2_cand(choice,Wv[ch],Nv[ch],NWv[ch],
                                   NEv[ch],med); }
                s->med=med;
                int taps[12]={Wv[ch]-med,Nv[ch]-med,NWv[ch]-med,""")

# --- encode_cfg signature + cfg13 ---
s = rep(s, """static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,int cfg8,int cfg9,int cfg10,
                                  int cfg11,int cfg12,unsigned mask,
                                  size_t limit,size_t*out_len,int lite){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,lite,cfg11,cfg12);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);""",
"""static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,int cfg8,int cfg9,int cfg10,
                                  int cfg11,int cfg12,unsigned mask,
                                  size_t limit,size_t*out_len,int lite,
                                  int cfg13,int o2_mingain){
    if(lite) cfg13=0;
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,lite,cfg11,cfg12);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);
    s->cfg13=cfg13;
    if(!bm_o2_setup(s,w,h)){ bm_state_free(s); free(s); return NULL; }""")

# choose map after const scan
s = rep(s, """    for(size_t i=1;i<n;i++){ int v[4]; bm_vals(s,px[i],v);
        for(int c=0;c<4;c++) if(v[c]!=s->constval[c]) s->constch[c]=0; }""",
"""    for(size_t i=1;i<n;i++){ int v[4]; bm_vals(s,px[i],v);
        for(int c=0;c<4;c++) if(v[c]!=s->constval[c]) s->constch[c]=0; }
    bm_o2_choose(s,px,w,h);
    if(cfg13){
        double pred_b=s->o2_predgain_q8/2048.0;
        fprintf(stderr,"cand bitmix o2pred cfg13=%d map=%zu "
                "predgain=%.1fB\\n",cfg13,bm_o2_mapbytes(s),pred_b);
        if(o2_mingain>=0&&pred_b<(double)bm_o2_mapbytes(s)+o2_mingain){
            bm_state_free(s); free(s); return NULL; } }""")

# header length / bytes / map packing
s = rep(s, """    if((cfg9||cfg10||cfg11||cfg12)&&!cfg8) cfg8=32; /* cfg9-12 need cfg8 carrier */
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+((cfg9||cfg10||cfg11||cfg12)?1:0)
                  +((cfg10||cfg11||cfg12)?1:0)+((cfg11||cfg12)?1:0)
                  +(cfg12?1:0)+(size_t)nconst*2;""",
"""    if((cfg9||cfg10||cfg11||cfg12||cfg13)&&!cfg8) cfg8=32; /* cfg9-13 need cfg8 carrier */
    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)
                  +((cfg9||cfg10||cfg11||cfg12||cfg13)?1:0)
                  +((cfg10||cfg11||cfg12||cfg13)?1:0)
                  +((cfg11||cfg12||cfg13)?1:0)
                  +((cfg12||cfg13)?1:0)+(cfg13?1:0)
                  +(size_t)nconst*2+bm_o2_mapbytes(s);""")
s = rep(s, """    if(cfg9||cfg10||cfg11||cfg12) out[mb++]=(uint8_t)cfg9;
    if(cfg10||cfg11||cfg12) out[mb++]=(uint8_t)cfg10;
    if(cfg11||cfg12) out[mb++]=(uint8_t)cfg11;
    if(cfg12) out[mb++]=(uint8_t)cfg12;""",
"""    if(cfg9||cfg10||cfg11||cfg12||cfg13) out[mb++]=(uint8_t)cfg9;
    if(cfg10||cfg11||cfg12||cfg13) out[mb++]=(uint8_t)cfg10;
    if(cfg11||cfg12||cfg13) out[mb++]=(uint8_t)cfg11;
    if(cfg12||cfg13) out[mb++]=(uint8_t)cfg12;
    if(cfg13) out[mb++]=(uint8_t)cfg13;""")
s = rep(s, """    for(int c=0;c<4;c++) if(s->constch[c]){
        int16_t v=(int16_t)s->constval[c];
        memcpy(out+o,&v,2); o+=2; }
    memcpy(out+hdrlen,enc.out,enc.out_len);""",
"""    for(int c=0;c<4;c++) if(s->constch[c]){
        int16_t v=(int16_t)s->constval[c];
        memcpy(out+o,&v,2); o+=2; }
    if(cfg13){ /* packed 3-bit map entries, LSB first */
        size_t nent=bm_o2_entries(s);
        memset(out+o,0,bm_o2_mapbytes(s));
        for(size_t e=0;e<nent;e++){
            size_t bit=e*3;
            out[o+bit/8]|=(uint8_t)(s->o2map[e]<<(bit%8));
            if(bit%8>5) out[o+bit/8+1]|=
                (uint8_t)(s->o2map[e]>>(8-bit%8)); }
        o+=bm_o2_mapbytes(s); }
    memcpy(out+hdrlen,enc.out,enc.out_len);""")

# --- decode2 parse/validate/unpack ---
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
    if(ext>7) return 1;
    if(ext==7&&!cfg13) return 1; /* hdr37 needs cfg13 map mode */""")
s = rep(s, """    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);""",
"""    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);
    s->cfg13=cfg13;
    if(!bm_o2_setup(s,w,h)){ bm_state_free(s); free(s); return 1; }""")
s = rep(s, """    Dec dec; dec_init(&dec,data+o,len-o);""",
"""    if(cfg13){
        size_t nent=bm_o2_entries(s), mbytes=bm_o2_mapbytes(s);
        if(o+mbytes>len){ bm_state_free(s); free(s); return 1; }
        for(size_t e=0;e<nent;e++){
            size_t bit=e*3;
            int v=(data[o+bit/8]>>(bit%8))&7;
            if(bit%8>5) v|=((data[o+bit/8+1]<<(8-bit%8))&7);
            if(v>6){ bm_state_free(s); free(s); return 1; }
            s->o2map[e]=(uint8_t)v; }
        o+=mbytes; }
    Dec dec; dec_init(&dec,data+o,len-o);""")

# --- forced cfg parse + hdr37 ---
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
                                 lite?0:cfg11,lite?0:cfg12,mask,0,out_len,lite,
                                 lite?0:cfg13,-1); }""")

# --- track best cfg + cfg13=0 at existing trial call sites ---
s = rep(s, "    uint8_t *best=NULL; size_t best_len=0; int best_hdr=30;",
"""    uint8_t *best=NULL; size_t best_len=0; int best_hdr=30;
    int bestcfg[12]={0}; /* winning cfg..cfg12, for O2 gated trial */""")
# main trials
s = rep(s, """                                     use3?(best&&(!host_limit||
                                           best_len<host_limit)?best_len
                                           :host_limit):0,&len,0);""",
"""                                     use3?(best&&(!host_limit||
                                           best_len<host_limit)?best_len
                                           :host_limit):0,&len,0,0,-1);""")
s = rep(s, """        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            best_hdr=tr[t][9]?32:tr[t][8]?31:30; }""",
"""        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            best_hdr=tr[t][9]?32:tr[t][8]?31:30;
            memset(bestcfg,0,sizeof(bestcfg));
            memcpy(bestcfg,tr[t],sizeof(tr[t])); }""")
# holes3 / flatclose / tempgen call sites share this tail x3
s = rep(s, """                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0);""",
"""                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0,0,-1);""", cnt=3)
s = rep(s, """            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=35; }""",
"""            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=35; memcpy(bestcfg,trials_h3[t],sizeof(bestcfg)); }""")
s = rep(s, """            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=36; }
            else free(p);
        }
    }
    /* tempgen added trials""",
"""            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=36; memcpy(bestcfg,trials_fc[t],sizeof(bestcfg)); }
            else free(p);
        }
    }
    /* tempgen added trials""")
s = rep(s, """            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=36; }
            else free(p);
        }
    }
    *out_len=best_len;""",
"""            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=36; memcpy(bestcfg,trials_tg[t],sizeof(bestcfg)); }
            else free(p);
        }
    }
    /* O2 gated trials (HP_O2=1 only; hdr37 cfg13 per-tile64
       predictor map on the winning cfg, exact abort vs
       incumbent, min-selection never-worse; gate: completed
       best that beats host limit + baserule=0). Modes from
       HP_O2_MODES (screen) else joint64+perch64. */
    if(use3&&merge12&&best&&(!host_limit||best_len<host_limit)
       &&(bestcfg[3]&7)==0
       &&getenv("HP_O2")&&atoi(getenv("HP_O2"))){
        int modes[8]={1,2}; int nmodes=2;
        const char *me=getenv("HP_O2_MODES");
        if(me){ nmodes=0; const char *p=me;
            while(*p&&nmodes<8){ modes[nmodes++]=atoi(p);
                while(*p&&*p!=',')p++; if(*p==',')p++; } }
        int origcfg[12]; memcpy(origcfg,bestcfg,sizeof(origcfg));
        for(int t=0;t<nmodes;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                origcfg[0],origcfg[1],origcfg[2],origcfg[3],
                origcfg[4],origcfg[5],origcfg[6],origcfg[7],
                origcfg[8],origcfg[9],origcfg[10],origcfg[11],
                mask,best_len,&len,0,modes[t],
                hp_env_int("HP_O2_GATE_B",32));
            fprintf(stderr,"cand bitmix o2 mode%d size=%zu\\n",
                    modes[t],p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=37; }
            else free(p);
        }
    }
    *out_len=best_len;""")
# lite call sites
s = rep(s, """    uint8_t *best=bitmix_encode_cfg(px,w,h,tr_id[0],tr_id[1],
        tr_id[2],tr_id[3],tr_id[4],tr_id[5],tr_id[6],tr_id[7],
        tr_id[8],0,0,0,mask,limit,&len,1);""",
"""    uint8_t *best=bitmix_encode_cfg(px,w,h,tr_id[0],tr_id[1],
        tr_id[2],tr_id[3],tr_id[4],tr_id[5],tr_id[6],tr_id[7],
        tr_id[8],0,0,0,mask,limit,&len,1,0,-1);""")
s = rep(s, """        uint8_t *p=bitmix_encode_cfg(px,w,h,tr_lit[0],tr_lit[1],
            tr_lit[2],tr_lit[3],tr_lit[4],tr_lit[5],tr_lit[6],
            tr_lit[7],tr_lit[8],0,0,0,mask,lim,&len2,1);""",
"""        uint8_t *p=bitmix_encode_cfg(px,w,h,tr_lit[0],tr_lit[1],
            tr_lit[2],tr_lit[3],tr_lit[4],tr_lit[5],tr_lit[6],
            tr_lit[7],tr_lit[8],0,0,0,mask,lim,&len2,1,0,-1);""")
save("bitmix.inc.c", s)

h = load("holopress6.c")
h = rep(h, """    /* merge15: HP_MERGE15=1 = tempgen gated archive trials""",
"""    /* O2: HP_O2=1 = per-tile64 predictor map gated archive
       trials (hdr37 cfg13) + merge15. Explicit env wins. */
    if(getenv("HP_O2")&&atoi(getenv("HP_O2"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    /* merge15: HP_MERGE15=1 = tempgen gated archive trials""")
h = rep(h, """        if(hdr[3]>36){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);""",
"""        if(hdr[3]>37){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);""")
save("holopress6.c", h)

hh = load("harness.c")
hh = rep(hh, "    if(n<9||(in[3]!=28&&(in[3]<30||in[3]>36))) return 1;",
             "    if(n<9||(in[3]!=28&&(in[3]<30||in[3]>37))) return 1;")
save("harness.c", hh)

b = load("bench.py")
b = rep(b, '''    VARIANTS[f"merge15-{tier}"] = ("hp6merge15", {"HP_TIER": tier, "HP_MERGE15": "1"})''',
'''    VARIANTS[f"merge15-{tier}"] = ("hp6o2", {"HP_TIER": tier, "HP_MERGE15": "1"})
    VARIANTS[f"merge15ref-{tier}"] = ("hp6merge15-ref", {"HP_TIER": tier, "HP_MERGE15": "1"})
    VARIANTS[f"o2-{tier}"] = ("hp6o2", {"HP_TIER": tier, "HP_O2": "1"})''')
# variants referencing binaries we do not build in work-o2: point at hp6o2
for old in ("hp6merge13", "hp6merge10-ref", "hp6merge11-ref",
            "hp6holes3-ref", "hp6merge12-ref", "hp6merge14-ref",
            "hp6flatclose-ref", "hp6merge15"):
    b = b.replace('"%s"' % old, '"hp6o2"')
b = rep(b, '"HP_MERGE9": "0", "HP_MERGE10": "0", "HP_MERGE11": "0", "HP_MERGE12": "0", "HP_MERGE13": "0", "HP_HOLES3": "0", "HP_FLATCLOSE": "0", "HP_MERGE14": "0", "HP_MERGE15": "0", "HP_TEMPGEN": "0",',
           '"HP_MERGE9": "0", "HP_MERGE10": "0", "HP_MERGE11": "0", "HP_MERGE12": "0", "HP_MERGE13": "0", "HP_HOLES3": "0", "HP_FLATCLOSE": "0", "HP_MERGE14": "0", "HP_MERGE15": "0", "HP_TEMPGEN": "0", "HP_O2": "0", "HP_O2_MODES": "9", "HP_O2_SCORE": "9", "HP_O2_WCOPY": "0", "HP_O2_PEN_Q8": "999999", "HP_O2_GATE_B": "999999",')
save("bench.py", b)
print("o2 patched ok")
