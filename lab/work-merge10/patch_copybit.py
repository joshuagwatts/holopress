#!/usr/bin/env python3
"""work-copybit: copy-bit modeling on bitmix2 (hdr28). Applied to
bitmix2.inc.c (work-bitmix2 final) -> bitmix.inc.c. Asserted, atomic.

cfg8 ext byte: cfg7 copyorder field ==7 (never emitted by bitmix2
trials, which use copyorder 0/1) signals a cfg8 byte after cfg7.
cfg8 bits0-4 = copyctx mode, bits5-7 = actual copyorder.
cfg8==0 => payload format and decode identical to bitmix2.
  bit0 models A (40-45): cand-color hash, (W,cand) pair hash,
       prev-hit x cand-type x run, candidate equality pattern,
       tried-candidate mask hash, run lengths (h/v/cand-source)
  bit1 models B (46-51): cand color age/frequency (color map),
       cand distance to W/N, succ/match ages, position block,
       cand x prev-hit hash, cand-delta hash
  bit2 copy weight-context split (stage x activity x prev-hit
       class, new wctx range >=640) + copy APM2 contexts
  bit3 models C+D (52-63): prev-row hit type, prev-row segment
       geometry, literal streak, exact (W,N,cand) transition hash,
       diagonal-delta hash, prev2-hit, cand x hitabove/prev-hit
       hash, segment boundary flags, W-N gradient sign pattern,
       cand vs match/succ delta hash, vote fraction, cand vs
       WW/NN delta (D measured separately before folding into bit3)
  bit4 extra copy candidates types 18-20: successor of (W,NW),
       (NW,N), (N,NE), inserted after match candidate
  (copy adaptation one shift faster measured +4,844 on flat-art-1;
   repurposed.)
  (skip-tail / skip-succ-slot bits measured losers on flat-art-1:
   +96 / +3,630 alone, +850 on top of A+B+wctx; repurposed.)
  copyorder 5/6/7 (cfg8 bits5-7): NE/NW swap / tail by hit-rate /
       NE early (never emitted by bitmix2)
Models 40-51 are active ONLY on copy stages (0-15, 144-149);
literal/idcode bit probabilities are unchanged given the same
copy outcomes. Clean-room; no rival/Grok code.
Creator: Joshua Garrett Watts / Holowatts."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(BASE, "bitmix2.inc.c")).read()

def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:90], s.count(old))
    s = s.replace(old, new)

# --- model count / sizes / weight ctx space ---
rep("#define BM_NM 40", "#define BM_NM 52 /* +12 copy-only (work-copybit) */")
rep("#define BM_NWCTX 640", "#define BM_NWCTX 1024 /* >=640 copyctx wctx */")
rep("""    1<<19,1<<18,1<<18,1<<15,1<<15,1<<19,1<<18,1<<16};""",
    """    1<<19,1<<18,1<<18,1<<15,1<<15,1<<19,1<<18,1<<16,
    1<<19,1<<18,1<<12,1<<16,1<<16,1<<14,
    1<<11,1<<12,1<<13,1<<10,1<<18,1<<18};""")
rep("                         (m==0||m==31)?384:m>=32?384:512; }",
    "                         (m==0||m==31)?384:(m>=32&&m<40)?384:512; }")

# --- state fields ---
rep("""    int predsel, apmrate;
    int predema[4][16][7];""",
    """    int predsel, apmrate;
    int predema[4][16][7];
    /* work-copybit */
    int copyctx, prev_hit, prev2_hit;
    int *hrun_prev, *hrun_cur;
    uint32_t *col_c; int32_t *col_pos, *col_cnt;
    uint32_t cand_px;
    int cand_type, cand_triedmask, cand_distinct, cand_eqpat;
    int cand_age_bk, cand_freq_bk, cand_distW_bk, cand_distN_bk;
    int cand_runbk, vrunbk, succage1bk, succage2bk;""")

# --- init / free ---
rep("    s->vrun=calloc(w,4);",
    """    s->vrun=calloc(w,4);
    s->hrun_prev=calloc(w,4); s->hrun_cur=calloc(w,4);
    s->col_c=malloc(sizeof(uint32_t)*(1<<19));
    s->col_pos=malloc(sizeof(int32_t)*(1<<19));
    s->col_cnt=calloc(1<<19,4);
    for(int i=0;i<(1<<19);i++) s->col_pos[i]=-1;""")
rep("    free(s->mtf); free(s->palvalid); free(s->vrun); free(s->indres);",
    """    free(s->mtf); free(s->palvalid); free(s->vrun); free(s->indres);
    free(s->hrun_prev); free(s->hrun_cur);
    free(s->col_c); free(s->col_pos); free(s->col_cnt);""")

# --- helpers before walk ---
rep("/* shared per-pixel walk; encode reads px[], decode writes px[] */",
    """/* work-copybit helpers */
static inline int bm_runbk_of(int v){
    return v==0?0:v==1?1:v<=3?2:v<=7?3:v<=15?4:v<=31?5:v<=63?6:7; }
static inline int bm_coldist_bk(uint32_t a,uint32_t b){
    int d=abs((int)(a&255)-(int)(b&255))+
          abs((int)((a>>8)&255)-(int)((b>>8)&255))+
          abs((int)((a>>16)&255)-(int)((b>>16)&255));
    return d==0?0:d<=4?1:d<=16?2:d<=64?3:d<=192?4:d<=384?5:6; }
static inline int bm_age_bk(long age){
    return age<0?0:age<=2?1:age<=8?2:age<=32?3:age<=128?4:
           age<=512?5:age<=4096?6:7; }
static inline int bm_freq_bk(int c){
    return c==0?0:c==1?1:c==2?2:c<=4?3:c<=8?4:c<=16?5:c<=64?6:7; }
/* color map: last pos + count, probe-capped, deterministic */
static void bm_col_lookup(BmState*s,uint32_t c,long i,
                          int*age_bk,int*freq_bk){
    uint32_t h=bm_hash32(c)&((1u<<19)-1);
    for(int k=0;k<64;k++){
        if(s->col_pos[h]<0){ *age_bk=0; *freq_bk=0; return; }
        if(s->col_c[h]==c){
            *age_bk=bm_age_bk(i-(long)s->col_pos[h]);
            *freq_bk=bm_freq_bk(s->col_cnt[h]); return; }
        h=(h+1)&((1u<<19)-1); }
    *age_bk=0; *freq_bk=0; }
static void bm_col_update(BmState*s,uint32_t c,long i){
    uint32_t h0=bm_hash32(c)&((1u<<19)-1), h=h0;
    for(int k=0;k<64;k++){
        if(s->col_pos[h]<0||s->col_c[h]==c){
            if(s->col_pos[h]<0){ s->col_c[h]=c; s->col_cnt[h]=0; }
            s->col_pos[h]=(int32_t)i;
            if(s->col_cnt[h]<1000000) s->col_cnt[h]++;
            return; }
        h=(h+1)&((1u<<19)-1); }
    s->col_c[h0]=c; s->col_pos[h0]=(int32_t)i; s->col_cnt[h0]=1; }
/* shared per-pixel walk; encode reads px[], decode writes px[] */""")

# --- bm_bit: copy stage detection, wctx split, active mask ---
rep("""static void bm_bit(BmState*s,int stage,int*bit){
    int lit=stage>=48&&stage<128;
    int wctx=stage;""",
    """static void bm_bit(BmState*s,int stage,int*bit){
    int lit=stage>=48&&stage<128;
    int copystage=stage<16||(stage>=144&&stage<160);
    int cstage=stage<16?stage:12+(stage-144);
    uint64_t actmask=s->mask64;
    if(!copystage||!(s->copyctx&1)) actmask&=~(0x3Full<<40);
    if(!copystage||!(s->copyctx&2)) actmask&=~(0x3Full<<46);
    int wctx=stage;
    if(copystage&&(s->copyctx&4)){
        int phc=s->prev_hit==s->cand_type?0:s->prev_hit==0?1:
                s->prev_hit>=18?2:3;
        wctx=640+cstage*16+((s->actbk>>1)<<2)+phc; }""")
# rich/actsplit must not override copyctx wctx: guard them
rep("""    if(s->rich) wctx=stage+BM_NSTAGE*(s->actbk>>1);
    else if(s->actsplit&&(lit||s->actall))
        wctx=stage+(s->actbk>=4?BM_NSTAGE:0);""",
    """    else if(s->rich) wctx=stage+BM_NSTAGE*(s->actbk>>1);
    else if(s->actsplit&&(lit||s->actall))
        wctx=stage+(s->actbk>=4?BM_NSTAGE:0);""")

# idx 40-51 after mixx block
rep("""    } else for(int m=32;m<BM_NM;m++) idx[m]=0;""",
    """    } else for(int m=32;m<40;m++) idx[m]=0;
    if(copystage&&(s->copyctx&3)){
    idx[40]=(int)(((bm_hash32(s->cand_px^(uint32_t)(cstage*2654435761u)))
                  *0x9E3779B1u)>>(32-19));
    idx[41]=(int)(((bm_hash32(s->cand_px*0x9E3779B1u^s->cW
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-18));
    idx[42]=((s->cand_type*24+(s->prev_hit<24?s->prev_hit:23))<<3)
            |s->runbk;
    idx[43]=(cstage<<11)|(s->cand_eqpat<<3)|(s->actbk&7);
    idx[44]=(int)(((bm_hash32((uint32_t)s->cand_triedmask
                    ^(uint32_t)(s->eqbits<<18)^(uint32_t)(cstage<<24)
                    ^((uint32_t)s->cand_distinct<<28)))
                  *0x9E3779B1u)>>(32-16));
    idx[45]=(cstage<<9)|(s->runbk<<6)|(s->vrunbk<<3)|s->cand_runbk;
    idx[46]=(cstage<<7)|(s->cand_age_bk<<4)|(s->cand_freq_bk<<1)
            |(s->prev_hit==s->cand_type);
    idx[47]=(cstage<<6)|(s->cand_distW_bk<<3)|s->cand_distN_bk;
    idx[48]=(cstage<<9)|(s->succagebk<<6)|(s->matchlenbk<<3)
            |(s->actbk&7);
    idx[49]=((s->x&7)<<7)|((s->y&7)<<4)|cstage;
    idx[50]=(int)(((bm_hash32(s->cand_px
                    ^(uint32_t)(s->prev_hit*40503u)
                    ^(uint32_t)(cstage<<16)))*0x9E3779B1u)>>(32-18));
    idx[51]=(int)(((bm_hash32((s->cand_px^s->cW)*0x9E3779B1u
                    ^(s->cand_px^s->cN)^(uint32_t)(cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    } else for(int m=40;m<BM_NM;m++) idx[m]=0;""")

# active mask in the three model loops
rep("""    for(int m=0;m<BM_NM;m++){
        if(!((s->mask64>>m)&1u)){ logits[m]=0; continue; }""",
    """    for(int m=0;m<BM_NM;m++){
        if(!((actmask>>m)&1u)){ logits[m]=0; continue; }""")
rep("""    for(int m=0;m<BM_NM;m++)
        if((s->mask64>>m)&1u) bm_tab_upd(s,&s->tab[m],idx[m],*bit);""",
    """    for(int m=0;m<BM_NM;m++)
        if((actmask>>m)&1u) bm_tab_upd(s,&s->tab[m],idx[m],*bit);""")
rep("""    for(int m=0;m<BM_NM;m++){
        if(!((s->mask64>>m)&1u)) continue;""",
    """    for(int m=0;m<BM_NM;m++){
        if(!((actmask>>m)&1u)) continue;""")

# APM2 copy contexts
rep("""    int ap2ctx=s->rich?""",
    """    int ap2ctx=(copystage&&(s->copyctx&4)&&!s->rich)?
        256+cstage*16+(s->actbk<<1)+(s->prev_hit==s->cand_type)
        :s->rich?""")

# --- walk: prev_hit init, per-pixel copy ctx, candidate fields ---
rep("""static int bm_walk(BmState*s,uint32_t*px,int w,int h){
    int run=0;""",
    """static int bm_walk(BmState*s,uint32_t*px,int w,int h){
    int run=0;
    s->prev_hit=20; s->prev2_hit=20;""")
rep("""            s->runbk=run==0?0:run==1?1:run<=3?2:run<=7?3:run<=15?4:
                     run<=31?5:run<=63?6:7;""",
    """            s->runbk=run==0?0:run==1?1:run<=3?2:run<=7?3:run<=15?4:
                     run<=31?5:run<=63?6:7;
            s->vrunbk=bm_runbk_of(s->vrun[x]);
            { int a1=s->succ_hit[1]?(int)(i-spos[1]):0;
              int a2=s->succ_hit[2]?(int)(i-spos[2]):0;
              s->succage1bk=!s->succ_hit[1]?0:a1<=8?1:a1<=64?2:
                            a1<=512?3:4;
              s->succage2bk=!s->succ_hit[2]?0:a2<=8?1:a2<=64?2:
                            a2<=512?3:4; }""")

# copy loop: tried mask, skip bits, candidate context fields
rep("""                /* vote: how many candidates equal each candidate */
                for(int ci=0;ci<ncand&&!done;ci++){
                    if(!chit[ci]) continue;""",
    """                /* vote: how many candidates equal each candidate */
                int triedmask=0, ndistinct=0;
                for(int ci=0;ci<ncand&&!done;ci++){
                    if(!chit[ci]) continue;
                    if((s->copyctx&8)&&ord[ci]>=7) continue;
                    if((s->copyctx&16)&&ord[ci]>=4&&ord[ci]<=6)
                        continue;""")
rep("""                    s->src_match=(s->match_len>0&&cands[ci]==s->matchpx);
                    s->src_succ=(s->succ_hit[0]&&cands[ci]==s->succ[0]);
                    int bit=s->enc?(cur==cands[ci]):0;""",
    """                    s->src_match=(s->match_len>0&&cands[ci]==s->matchpx);
                    s->src_succ=(s->succ_hit[0]&&cands[ci]==s->succ[0]);
                    if(s->copyctx){
                        s->cand_px=cands[ci]; s->cand_type=ord[ci];
                        s->cand_triedmask=triedmask;
                        s->cand_distinct=ndistinct;
                        s->cand_eqpat=
                            ((cands[ci]==s->cW)<<7)|
                            ((cands[ci]==s->cN)<<6)|
                            ((cands[ci]==s->cNW)<<5)|
                            ((cands[ci]==s->cNE)<<4)|
                            ((cands[ci]==s->cWW)<<3)|
                            ((cands[ci]==s->cNN)<<2)|
                            ((s->succ_hit[0]&&
                              cands[ci]==s->succ[0])<<1)|
                            (s->match_len>0&&cands[ci]==s->matchpx);
                        s->cand_distW_bk=bm_coldist_bk(cands[ci],s->cW);
                        s->cand_distN_bk=bm_coldist_bk(cands[ci],s->cN);
                        s->cand_runbk=
                            ord[ci]==0||ord[ci]==16?s->runbk:
                            ord[ci]==2?bm_runbk_of(y?s->hrun_prev[x]:0):
                            ord[ci]==7?bm_runbk_of((x&&y)?
                                s->hrun_prev[x-1]:0):
                            ord[ci]==8?bm_runbk_of(y?
                                s->hrun_prev[x+1<w?x+1:x]:0):
                            ord[ci]==17?s->vrunbk:0;
                        if(s->copyctx&2)
                            bm_col_lookup(s,cands[ci],(long)i,
                                          &s->cand_age_bk,
                                          &s->cand_freq_bk);
                        else { s->cand_age_bk=0; s->cand_freq_bk=0; }
                    }
                    triedmask|=1<<ord[ci]; ndistinct++;
                    int bit=s->enc?(cur==cands[ci]):0;""")

# end-of-pixel: prev_hit, hrun, colmap
rep("""            s->vrun[x]=(y&&cur==s->cN)?s->vrun[x]+1:0;
            if(x&&cur==s->cW) run++; else run=0;""",
    """            s->vrun[x]=(y&&cur==s->cN)?s->vrun[x]+1:0;
            if(x&&cur==s->cW) run++; else run=0;
            s->prev2_hit=s->prev_hit;
            s->prev_hit=ispend?19:hit_ci>=0?hit_ci:done?21:18;
            s->hrun_cur[x]=(x&&cur==s->cW)?s->hrun_cur[x-1]+1:0;
            if(s->copyctx&2) bm_col_update(s,cur,(long)i);""")
rep("""            bm_smap_put(s,2,s->cN,cur,(uint32_t)i);
        }
    }
    return 0;
}""",
    """            bm_smap_put(s,2,s->cN,cur,(uint32_t)i);
        }
        { int *t=s->hrun_prev; s->hrun_prev=s->hrun_cur;
          s->hrun_cur=t; }
    }
    return 0;
}""")

# --- cfg plumbing ---
rep("""static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,
                         int cfg5,int cfg6,int cfg7){""",
    """static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,
                         int cfg5,int cfg6,int cfg7,int cfg8){""")
rep("    s->copyorder=cfg7?(cfg7>>5)&7:cfg5&7; s->possrc=(cfg5>>3)&1;",
    """    s->copyctx=cfg8&31;
    s->copyorder=cfg8?(cfg8>>5)&7:cfg7?(cfg7>>5)&7:cfg5&7;
    s->possrc=(cfg5>>3)&1;""")
rep("""static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,unsigned mask,size_t*out_len){""",
    """static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,int cfg8,unsigned mask,
                                  size_t*out_len){""")
rep("    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7);",
    "    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8);", cnt=2)
rep("    s->mask64=s->mask|(s->mixx?0xFF00000000ull:0);",
    """    s->mask64=s->mask|(s->mixx?0xFF00000000ull:0)
             |(s->copyctx?0xFFF0000000000ull:0);""", cnt=2)
rep("""    size_t hdrlen=(cfg7?12:11)+(size_t)nconst*2;""",
    """    if(cfg8&&!cfg7) cfg7=(1<<5); /* cfg8 needs cfg7 carrier */
    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+(size_t)nconst*2;""")
rep("""    size_t mb=6;
    if(cfg7) out[mb++]=(uint8_t)cfg7;""",
    """    size_t mb=6;
    if(cfg7) out[mb++]=(uint8_t)(cfg8?((cfg7&31)|0xE0):cfg7);
    if(cfg8) out[mb++]=(uint8_t)cfg8;""")
rep("""    int cfg7=0; size_t mb=6;
    if((cfg5&7)==5){ if(len<12) return 1; cfg7=data[6]; mb=7; }""",
    """    int cfg7=0, cfg8=0; size_t mb=6;
    if((cfg5&7)==5){ if(len<12) return 1; cfg7=data[6]; mb=7;
        if(((cfg7>>5)&7)==7){ if(len<13) return 1;
            cfg8=data[7]; mb=8; } }""")

# env cfg 8th value + trials 8 cols
rep("""        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7);
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,mask,out_len); }""",
    """        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8);
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,mask,out_len); }""")
rep("""    static const int trials[][7]={
        {1,15,255,32,9,64,34},
        {1,15,255,32,9,96,42},
        {13,15,255,32,73,66,42},
        {13,15,255,32,201,66,42},
        {0,15,255,32,9,64,34},
        {81,13,255,0,41,0,0},
        {76,13,255,0,73,0,0},
        {1,15,255,32,9,32,34},
    };""",
    """    static const int trials[][8]={
        {1,15,255,32,9,64,34,0},
        {1,15,255,32,9,96,42,0},
        {13,15,255,32,73,66,42,0},
        {13,15,255,32,201,66,42,0},
        {0,15,255,32,9,64,34,0},
        {81,13,255,0,41,0,0,0},
        {76,13,255,0,73,0,0,0},
        {1,15,255,32,9,32,34,0},
    };""")
rep("""        uint8_t *p=bitmix_encode_cfg(px,w,h,trials[t][0],trials[t][1],
                                     trials[t][2],trials[t][3],
                                     trials[t][4],trials[t][5],
                                     trials[t][6],mask,&len);""",
    """        uint8_t *p=bitmix_encode_cfg(px,w,h,trials[t][0],trials[t][1],
                                     trials[t][2],trials[t][3],
                                     trials[t][4],trials[t][5],
                                     trials[t][6],trials[t][7],
                                     mask,&len);""")
rep("""        fprintf(stderr,"cand bitmix trial%d cfg%d,%d,%d,%d,%d,%d,%d "
                "size=%zu\\n",t,trials[t][0],trials[t][1],
                trials[t][2],trials[t][3],trials[t][4],trials[t][5],
                trials[t][6],p?len+9:0);""",
    """        fprintf(stderr,"cand bitmix trial%d cfg%d,%d,%d,%d,%d,%d,%d,%d "
                "size=%zu\\n",t,trials[t][0],trials[t][1],
                trials[t][2],trials[t][3],trials[t][4],trials[t][5],
                trials[t][6],trials[t][7],p?len+9:0);""")


# ================= v2: models C + adaptation + orders =================
rep("#define BM_NM 52", "#define BM_NM 58")
rep("""    1<<11,1<<12,1<<13,1<<10,1<<18,1<<18};""",
    """    1<<12,1<<12,1<<14,1<<11,1<<18,1<<18,
    1<<12,1<<14,1<<12,1<<19,1<<18,1<<12};""")
rep("""    int cand_runbk, vrunbk, succage1bk, succage2bk;""",
    """    int cand_runbk, vrunbk, succage1bk, succage2bk;
    int *hitrow_prev, *hitrow_cur;
    int *seglen_prev, *segoff_prev, *seglen_cur, *segoff_cur;
    int hitabove, seglenbk, segoffbk, segrembk, streakbk;
    int since_lit, lit_streak;""")
rep("""    for(int i=0;i<(1<<19);i++) s->col_pos[i]=-1;""",
    """    for(int i=0;i<(1<<19);i++) s->col_pos[i]=-1;
    s->hitrow_prev=calloc(w,4); s->hitrow_cur=calloc(w,4);
    s->seglen_prev=calloc(w,4); s->segoff_prev=calloc(w,4);
    s->seglen_cur=calloc(w,4); s->segoff_cur=calloc(w,4);
    for(int i=0;i<w;i++) s->hitrow_prev[i]=20;""")
rep("""    free(s->col_c); free(s->col_pos); free(s->col_cnt);""",
    """    free(s->col_c); free(s->col_pos); free(s->col_cnt);
    free(s->hitrow_prev); free(s->hitrow_cur);
    free(s->seglen_prev); free(s->segoff_prev);
    free(s->seglen_cur); free(s->segoff_cur);""")
rep("""    if(!copystage||!(s->copyctx&2)) actmask&=~(0x3Full<<46);""",
    """    if(!copystage||!(s->copyctx&2)) actmask&=~(0x3Full<<46);
    if(!copystage||!(s->copyctx&8)) actmask&=~(0x3Full<<52);""")
rep("    if(copystage&&(s->copyctx&3)){",
    "    if(copystage&&(s->copyctx&11)){")
rep("""    } else for(int m=40;m<BM_NM;m++) idx[m]=0;""",
    """    idx[52]=((s->cand_type*24+(s->hitabove<24?s->hitabove:23))<<3)
            |(s->actbk&7);
    idx[53]=(cstage<<9)|(s->seglenbk<<6)|(s->segoffbk<<3)
            |s->segrembk;
    idx[54]=((s->cand_type*24+(s->prev_hit<24?s->prev_hit:23))<<3)
            |s->streakbk;
    idx[55]=(int)(((bm_hash32(s->hbase[0]^s->cand_px*0x85EBCA6Bu
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-19));
    idx[56]=(int)(((bm_hash32((s->cand_px^s->cNW)*0x9E3779B1u
                    ^(s->cand_px^s->cNE)^(uint32_t)(cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    { int p2=s->prev2_hit==0?0:s->prev2_hit==2?1:s->prev2_hit==3?2:
             s->prev2_hit==7?3:s->prev2_hit==8?4:s->prev2_hit==18?5:
             s->prev2_hit==21?6:7;
      idx[57]=((s->cand_type*24+(s->prev_hit<24?s->prev_hit:23))<<3)
              |p2; }
    } else for(int m=40;m<BM_NM;m++) idx[m]=0;""")
rep("""    for(int m=0;m<BM_NM;m++)
        if((actmask>>m)&1u) bm_tab_upd(s,&s->tab[m],idx[m],*bit);""",
    """    { int adapt=copystage&&(s->copyctx&16);
      if(adapt) s->rate--;
      for(int m=0;m<BM_NM;m++)
          if((actmask>>m)&1u) bm_tab_upd(s,&s->tab[m],idx[m],*bit);
      if(adapt) s->rate++; }""")
rep("    { int sv=s->rate; s->rate=s->apmrate; /* APM adaptation */",
    """    { int sv=s->rate;
      s->rate=s->apmrate-((copystage&&(s->copyctx&16))?1:0);""")
rep("        int dw=(int)(((long)err*logits[m])>>s->wshift);",
    """        int dw=(int)(((long)err*logits[m])>>
            (s->wshift-((copystage&&(s->copyctx&16))?1:0)));""")
rep("    s->prev_hit=20; s->prev2_hit=20;",
    "    s->prev_hit=20; s->prev2_hit=20;\n    s->since_lit=0; s->lit_streak=0;")
rep("""              s->succage2bk=!s->succ_hit[2]?0:a2<=8?1:a2<=64?2:
                            a2<=512?3:4; }""",
    """              s->succage2bk=!s->succ_hit[2]?0:a2<=8?1:a2<=64?2:
                            a2<=512?3:4; }
            s->hitabove=y?s->hitrow_prev[x]:20;
            s->seglenbk=bm_runbk_of(y?s->seglen_prev[x]:0);
            s->segoffbk=bm_runbk_of(y?s->segoff_prev[x]:0);
            s->segrembk=bm_runbk_of(y&&s->seglen_prev[x]>0?
                s->seglen_prev[x]-s->segoff_prev[x]-1:0);
            s->streakbk=bm_runbk_of(s->prev_hit>=18?s->lit_streak
                                                    :s->since_lit);""")
rep("""                    if((s->copyctx&8)&&ord[ci]>=7) continue;
                    if((s->copyctx&16)&&ord[ci]>=4&&ord[ci]<=6)
                        continue;
""", "")
rep("""                static const int ords[5][12]={
                    {0,1,2,3,4,5,6,7,8,9,10,11},
                    {0,2,3,4,5,6,1,7,8,9,10,11},
                    {0,3,4,5,6,2,1,7,8,9,10,11},
                    {1,0,2,3,4,5,6,7,8,9,10,11},
                    {0,2,7,8,3,4,5,6,1,9,10,11}};
                const int *ord0=ords[s->copyorder<5?s->copyorder:0];""",
    """                static const int ords[8][12]={
                    {0,1,2,3,4,5,6,7,8,9,10,11},
                    {0,2,3,4,5,6,1,7,8,9,10,11},
                    {0,3,4,5,6,2,1,7,8,9,10,11},
                    {1,0,2,3,4,5,6,7,8,9,10,11},
                    {0,2,7,8,3,4,5,6,1,9,10,11},
                    {0,2,3,4,5,6,1,8,7,9,10,11},
                    {0,2,3,4,5,6,1,8,10,11,7,9},
                    {0,2,8,3,4,5,6,1,7,10,11,9}};
                const int *ord0=ords[s->copyorder<8?s->copyorder:0];""")
rep("""            if(s->copyctx&2) bm_col_update(s,cur,(long)i);""",
    """            if(s->copyctx&2) bm_col_update(s,cur,(long)i);
            s->hitrow_cur[x]=s->prev_hit;
            if(s->prev_hit>=18&&s->prev_hit!=19){
                s->lit_streak++; s->since_lit=0; }
            else { s->since_lit++; s->lit_streak=0; }""")
rep("""        { int *t=s->hrun_prev; s->hrun_prev=s->hrun_cur;
          s->hrun_cur=t; }""",
    """        { int *t=s->hrun_prev; s->hrun_prev=s->hrun_cur;
          s->hrun_cur=t; }
        { int *t=s->hitrow_prev; s->hitrow_prev=s->hitrow_cur;
          s->hitrow_cur=t; }
        { int sx=0;
          while(sx<w){ int ex=sx;
              while(ex+1<w&&px[(size_t)y*w+ex+1]==px[(size_t)y*w+sx])
                  ex++;
              for(int k=sx;k<=ex;k++){
                  s->seglen_cur[k]=ex-sx; s->segoff_cur[k]=k-sx; }
              sx=ex+1; }
          int *t=s->seglen_prev; s->seglen_prev=s->seglen_cur;
          s->seglen_cur=t;
          t=s->segoff_prev; s->segoff_prev=s->segoff_cur;
          s->segoff_cur=t; }""")
rep("             |(s->copyctx?0xFFF0000000000ull:0);",
    "             |(s->copyctx?0x3FFFF0000000000ull:0);", cnt=2)


# ================= v3: models D (bit4) =================
rep("#define BM_NM 58", "#define BM_NM 64")
rep("""    1<<12,1<<14,1<<12,1<<19,1<<18,1<<12};""",
    """    1<<12,1<<14,1<<12,1<<19,1<<18,1<<12,
    1<<18,1<<11,1<<12,1<<18,1<<12,1<<18};""")
rep("    int since_lit, lit_streak;",
    "    int since_lit, lit_streak, signpat;")
rep("""    if(!copystage||!(s->copyctx&8)) actmask&=~(0x3Full<<52);""",
    """    if(!copystage||!(s->copyctx&8)) actmask&=~(0x3Full<<52);
    if(!copystage||!(s->copyctx&16)) actmask&=~(0x3Full<<58);""")
rep("    if(copystage&&(s->copyctx&11)){",
    "    if(copystage&&(s->copyctx&27)){")
rep("""    } else for(int m=40;m<BM_NM;m++) idx[m]=0;""",
    """    idx[58]=(int)(((bm_hash32(s->cand_px
                    ^(uint32_t)(s->hitabove*2654435761u)
                    ^(uint32_t)(s->prev_hit*40503u)
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-18));
    idx[59]=((s->cand_type*8+(s->segoffbk==0)*4+(s->segrembk==0)*2
              +(s->runbk>=4))<<3)|s->vrunbk;
    idx[60]=((s->signpat*18+cstage)<<3)|(s->actbk&7);
    idx[61]=(int)(((bm_hash32((s->cand_px^s->matchpx)*0x9E3779B1u
                    ^(s->cand_px^(s->succ_hit[0]?s->succ[0]:0))
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-18));
    idx[62]=((s->vote1&15)<<7)|((s->nvotes&7)<<4)|cstage;
    idx[63]=(int)(((bm_hash32((s->cand_px^s->cWW)*0x9E3779B1u
                    ^(s->cand_px^s->cNN)^(uint32_t)(cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    } else for(int m=40;m<BM_NM;m++) idx[m]=0;""")
# remove adaptation (bit4 repurposed)
rep("""    { int adapt=copystage&&(s->copyctx&16);
      if(adapt) s->rate--;
      for(int m=0;m<BM_NM;m++)
          if((actmask>>m)&1u) bm_tab_upd(s,&s->tab[m],idx[m],*bit);
      if(adapt) s->rate++; }""",
    """    for(int m=0;m<BM_NM;m++)
        if((actmask>>m)&1u) bm_tab_upd(s,&s->tab[m],idx[m],*bit);""")
rep("""    { int sv=s->rate;
      s->rate=s->apmrate-((copystage&&(s->copyctx&16))?1:0);""",
    "    { int sv=s->rate; s->rate=s->apmrate; /* APM adaptation */")
rep("""        int dw=(int)(((long)err*logits[m])>>
            (s->wshift-((copystage&&(s->copyctx&16))?1:0)));""",
    "        int dw=(int)(((long)err*logits[m])>>s->wshift);")
# signpat per pixel
rep("""            s->streakbk=bm_runbk_of(s->prev_hit>=18?s->lit_streak
                                                    :s->since_lit);""",
    """            s->streakbk=bm_runbk_of(s->prev_hit>=18?s->lit_streak
                                                    :s->since_lit);
            { int sp=0;
              for(int c=0;c<3;c++){
                  int d=(int)((s->cW>>(8*c))&255)
                       -(int)((s->cN>>(8*c))&255);
                  sp=sp*3+(d>0?2:d<0?0:1); }
              s->signpat=sp; }""")
rep("             |(s->copyctx?0x3FFFF0000000000ull:0);",
    "             |(s->copyctx?0xFFFFFF0000000000ull:0);", cnt=2)


# ================= v4: extra candidates (bit4), D folded to bit3 ====
rep("""    if(!copystage||!(s->copyctx&8)) actmask&=~(0x3Full<<52);
    if(!copystage||!(s->copyctx&16)) actmask&=~(0x3Full<<58);""",
    """    if(!copystage||!(s->copyctx&8)) actmask&=~(0xFFFull<<52);""")
# prev-hit class remap: types 0-20, lit 21, idcode 22, pend 23, start 24
rep("                s->prev_hit>=18?2:3;", "                s->prev_hit>=21?2:3;")
rep("    s->prev_hit=20; s->prev2_hit=20;",
    "    s->prev_hit=24; s->prev2_hit=24;")
rep("    for(int i=0;i<w;i++) s->hitrow_prev[i]=20;",
    "    for(int i=0;i<w;i++) s->hitrow_prev[i]=24;")
rep("            s->hitabove=y?s->hitrow_prev[x]:20;",
    "            s->hitabove=y?s->hitrow_prev[x]:24;")
rep("""            s->streakbk=bm_runbk_of(s->prev_hit>=18?s->lit_streak""",
    """            s->streakbk=bm_runbk_of(s->prev_hit>=21?s->lit_streak""")
rep("            s->prev_hit=ispend?19:hit_ci>=0?hit_ci:done?21:18;",
    "            s->prev_hit=ispend?23:hit_ci>=0?hit_ci:done?22:21;")
rep("            if(s->prev_hit>=18&&s->prev_hit!=19){",
    "            if(s->prev_hit>=21&&s->prev_hit!=23){")
# successor maps 3-5
rep("    BmSEnt *smap[3]; /* 0:(W,N) 1:W 2:N */",
    "    BmSEnt *smap[6]; /* 0:(W,N) 1:W 2:N 3:(W,NW) 4:(NW,N) 5:(N,NE) */")
rep("    static const int sbits[3]={19,18,18};",
    "    static const int sbits[6]={19,18,18,18,18,18};", cnt=2)
rep("    for(int m=0;m<3;m++){", "    for(int m=0;m<6;m++){")
rep("    for(int m=0;m<3;m++) free(s->smap[m]);",
    "    for(int m=0;m<6;m++) free(s->smap[m]);")
# extra candidates in copy loop
rep("""                uint32_t call_[18]={s->cW,s->matchpx,s->cN,succslot[0],
                    succslot[1],succslot[2],succslot[3],s->cNW,s->cNE,
                    s->succ[1],s->succ[2],succw1,
                    succw23[0],succw23[1],succn12[0],succn12[1],
                    s->cWW,s->cNN};""",
    """                uint32_t succx[3]={0,0,0}; int succx_hit[3]={0,0,0};
                if(s->copyctx&16){ uint32_t dp;
                    succx[0]=bm_smap_get(s,3,
                        ((uint64_t)s->cW<<32)|s->cNW,&succx_hit[0],&dp);
                    succx[1]=bm_smap_get(s,4,
                        ((uint64_t)s->cNW<<32)|s->cN,&succx_hit[1],&dp);
                    succx[2]=bm_smap_get(s,5,
                        ((uint64_t)s->cN<<32)|s->cNE,&succx_hit[2],&dp); }
                uint32_t call_[21]={s->cW,s->matchpx,s->cN,succslot[0],
                    succslot[1],succslot[2],succslot[3],s->cNW,s->cNE,
                    s->succ[1],s->succ[2],succw1,
                    succw23[0],succw23[1],succn12[0],succn12[1],
                    s->cWW,s->cNN,succx[0],succx[1],succx[2]};""")
rep("""                int chall[18]={x>0,s->match_len>0&&(long)i>=s->match_off,
                    y>0,s->succ_hit[0],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,x&&y,y>0,
                    s->succ_hit[1],s->succ_hit[2],
                    s->succ_hit[1]&&slotok,
                    s->succ_hit[1]&&slotok,s->succ_hit[1]&&slotok,
                    s->succ_hit[2]&&slotok,s->succ_hit[2]&&slotok,
                    x>1,y>1};""",
    """                int chall[21]={x>0,s->match_len>0&&(long)i>=s->match_off,
                    y>0,s->succ_hit[0],
                    s->succ_hit[0]&&slotok,s->succ_hit[0]&&slotok,
                    s->succ_hit[0]&&slotok,x&&y,y>0,
                    s->succ_hit[1],s->succ_hit[2],
                    s->succ_hit[1]&&slotok,
                    s->succ_hit[1]&&slotok,s->succ_hit[1]&&slotok,
                    s->succ_hit[2]&&slotok,s->succ_hit[2]&&slotok,
                    x>1,y>1,succx_hit[0],succx_hit[1],succx_hit[2]};""")
rep("""                int ord[18]; for(int k=0;k<12;k++)ord[k]=ord0[k];
                for(int k=12;k<18;k++)ord[k]=k;
                int ncand=s->copyx?18:12;
                uint32_t cands[18]; int chit[18];""",
    """                int ord[21]; int no=0;
                for(int k=0;k<12;k++){ ord[no++]=ord0[k];
                    if((s->copyctx&16)&&ord0[k]==1){
                        ord[no++]=18; ord[no++]=19; ord[no++]=20; } }
                if(s->copyx) for(int k=12;k<18;k++)ord[no++]=k;
                int ncand=no;
                uint32_t cands[21]; int chit[21];""")
# successor map updates for extra contexts
rep("""            bm_smap_put(s,2,s->cN,cur,(uint32_t)i);""",
    """            bm_smap_put(s,2,s->cN,cur,(uint32_t)i);
            if(s->copyctx&16){
                bm_smap_put(s,3,((uint64_t)s->cW<<32)|s->cNW,cur,
                            (uint32_t)i);
                bm_smap_put(s,4,((uint64_t)s->cNW<<32)|s->cN,cur,
                            (uint32_t)i);
                bm_smap_put(s,5,((uint64_t)s->cN<<32)|s->cNE,cur,
                            (uint32_t)i); }""")


# ================= v5: trial set +4 copyctx trials =================
rep("""        {1,15,255,32,9,32,34,0},
    };""",
    """        {1,15,255,32,9,32,34,0},
        /* work-copybit: lit+extra / olsx / idcode+extra /
           idcode-copyx, all copyctx mode15/31 order7 */
        {1,15,255,32,9,64,34,255},
        {1,15,255,32,9,96,42,239},
        {13,15,255,32,73,66,42,255},
        {13,15,255,32,201,66,42,239},
    };""")
rep("""    int nt=hp_env_int("HP_BITMIX_TRIALS",8);
    if(nt>8)nt=8; if(nt<1)nt=1;""",
    """    int nt=hp_env_int("HP_BITMIX_TRIALS",12);
    if(nt>12)nt=12; if(nt<1)nt=1;""")

tmp = os.path.join(BASE, "bitmix.inc.c.tmp")
open(tmp, "w").write(s)
os.replace(tmp, os.path.join(BASE, "bitmix.inc.c"))
print("patched copybit ok", len(s))
