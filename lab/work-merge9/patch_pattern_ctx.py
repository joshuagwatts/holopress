#!/usr/bin/env python3
"""HoloPress pattern-ctx lane (hdr28): causal local-pattern class
driving mixer model selection / APM / pattern-keyed model in mixg.
Base = merge8 generated holopress6.c.base (md5 fe2c1369...) +
mixg.inc.c.base (md5 0ea6f05b...). Asserted hunks, atomic writes.
Clean-room integer; no fm4/PAQ/libjxl/GPL/AGPL/Grok code.

Pattern (causal, sign-canonical, decoder-computable), ext bit 128:
 pat256 bits: rw>0, rn>0, rnw>0, rne>0 (neighbor residual signs),
 (W-WW)*sign>0, (N-NN)*sign>0 (second-ring continuation),
 (W-N)*sign>0, prev-channel residual>0 (ch0: (NE-W)*sign>0).
 pat16 = rw>0 | rn>0<<1 | contH<<2 | contV<<3.
Variant v=(flags>>13)&7, only active when ext&128:
 0 model11pat s0=2 (screen1 var0 split16 dead, +2549)
 1 model11pat s0=3 + model14pat16 (screen1 var1 APM16 dead, +3757)
 2 model11 key = pat256 (enlarge)
 3 extra model22 = pat256, small prior
 4 model11pat + model14 key=pat16 (screen1 var4 was split8, dead)
 5 model11pat + extra model22 (screen1 var5 unrun)
 6 APM16 + model11pat   7 model11pat, faster tab adapt s0=3
ext<128 => every path byte-identical to merge8 (model22 skipped,
same allocs/keys/weights). Tournament: HP_PATTERN=1 trial after
kodak3, ext=(kodak3 ext)|128, hdr28, min-selection."""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(path, hunks):
    src = open(path).read()
    for old, new in hunks:
        assert src.count(old) == 1, (path, old[:70], src.count(old))
        src = src.replace(old, new)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(src)
    os.replace(tmp, path)
    print("patched", path, len(hunks), "hunks")

MIX = [
# ext validation: bit128 = pattern
("           c->ext>=0&&c->ext<128&&",
 "           c->ext>=0&&c->ext<256&&"),
# model count 22 -> 23 (model22 pattern, gated ext128 var3)
("#define MIX_NMODEL 22", "#define MIX_NMODEL 23"),
("static const int mix_w_prior[MIX_NMODEL]={16,64,48,56,48,48,32,56,56,24,32,40,56,40,32,56,48,40,40,40,48,48};",
 "static const int mix_w_prior[MIX_NMODEL]={16,64,48,56,48,48,32,56,56,24,32,40,56,40,32,56,48,40,40,40,48,48,16};\n"
 "static int mix_pat_var(const MixCfg*c){ return (c->ext&128)?((c->flags>>13)&7):-1; }\n"
 "static int mix_pat_splitw(const MixCfg*c){ int v=mix_pat_var(c);\n"
 "    return 0; }\n"
 "static int mix_pat_splitapm(const MixCfg*c){ int v=mix_pat_var(c);\n"
 "    return v==6; }"),
# tab sizes: model11 enlarge when var 2/5/6; model22 size
("""        4*16*8*5,       /* 20 kodak3 prev-resid fine x act */
        262144};        /* 21 kodak3 hash (W,N,prevresid,grad) */""",
 """        4*16*8*5,       /* 20 kodak3 prev-resid fine x act */
        262144,         /* 21 kodak3 hash (W,N,prevresid,grad) */
        4*256*5};       /* 22 pattern pat256 x nodegrp (ext128 var3) */"""),
("    static const int s0s[MIX_NMODEL]={3,4,4,4,4,4,3,3,3,3,4,4,4,4,3,3,4,4,4,4,4,3};",
 "    static const int s0s[MIX_NMODEL]={3,4,4,4,4,4,3,3,3,3,4,4,4,4,3,3,4,4,4,4,4,3,5};"),
("    static const int smaxs[MIX_NMODEL]={7,7,7,7,6,7,6,5,5,6,7,7,6,6,6,5,6,7,7,6,6,5};",
 "    static const int smaxs[MIX_NMODEL]={7,7,7,7,6,7,6,5,5,6,7,7,6,6,6,5,6,7,7,6,6,5,7};"),
("""        int sz=sizes[i];""",
 """        int sz=sizes[i];
        { int pv=mix_pat_var(c);
          if(i==11&&pv>=0&&pv!=3) sz=4*256*64;
          if(i==14&&(pv==4||pv==1)) sz=4*16*5;
          if(i==11&&(pv==7||pv==1)){ s0=3; sm=6; }
          if(i==11&&pv==0){ s0=2; sm=5; } }"""),
# weights + APM alloc/init expanded when pattern-split
("""    s->weights=malloc(sizeof(int16_t)*160*MIX_NMODEL);
    for(int i=0;i<160;i++) for(int j=0;j<MIX_NMODEL;j++){""",
 """    { int nw=mix_pat_splitw(c)?160*16:160;
    s->weights=malloc(sizeof(int16_t)*nw*MIX_NMODEL);
    for(int i=0;i<nw;i++) for(int j=0;j<MIX_NMODEL;j++){"""),
("""        s->weights[i*MIX_NMODEL+j]=(int16_t)(pr>>c->wsh); }
    mix_tab_init(&s->apm,160*33,5,7);
    for(int i=0;i<160;i++) for(int j=0;j<33;j++)
        s->apm.p[i*33+j]=(uint16_t)mix_squash((j-16)*128);""",
 """        s->weights[i*MIX_NMODEL+j]=(int16_t)(pr>>c->wsh); } }
    { int na=mix_pat_splitapm(c)?160*16:160;
    mix_tab_init(&s->apm,na*33,5,7);
    for(int i=0;i<na;i++) for(int j=0;j<33;j++)
        s->apm.p[i*33+j]=(uint16_t)mix_squash((j-16)*128); }"""),
# MixCtx pattern fields
("    int pcw,pcn,lvl,dir,magbk,rww,rnn,prevfine;",
 "    int pcw,pcn,lvl,dir,magbk,rww,rnn,prevfine;\n"
 "    int pat,pat16,patvar; /* pattern-ctx (ext128) */"),
# model keys 11 / 22
("    keys[11]=(ch*16+c->eqpat)*64+nd;",
 "    keys[11]=(c->patvar>=0&&c->patvar!=3)\n"
 "             ?(ch*256+c->pat)*64+nd:(ch*16+c->eqpat)*64+nd;"),
("    keys[14]=(ch*8+c->runbk)*5+ng;",
 "    keys[14]=(c->patvar==4||c->patvar==1)?((ch*16+c->pat16)*5+ng):(ch*8+c->runbk)*5+ng;"),
("""    keys[21]=(int)((c->hash4^(uint32_t)(ng*0xC2B2AE35u)^(uint32_t)(c->prefix*0x27D4EB2Fu))&(c->big_hash?1048575u:262143u)); }""",
 """    keys[21]=(int)((c->hash4^(uint32_t)(ng*0xC2B2AE35u)^(uint32_t)(c->prefix*0x27D4EB2Fu))&(c->big_hash?1048575u:262143u));
    keys[22]=((ch*256+c->pat)*5+ng); }"""),
# mix_bit: pattern-split wctx/apmctx + model22 gating (2 loops)
("""    int wctx=(s->cfg.flags&16)?(c->ch*5+c->nodegrp)*8+c->act
                             :(c->ch*5+c->nodegrp)*4+(c->act>3?3:c->act);
    int16_t *W=&s->weights[wctx*MIX_NMODEL];""",
 """    int wctx=(s->cfg.flags&16)?(c->ch*5+c->nodegrp)*8+c->act
                             :(c->ch*5+c->nodegrp)*4+(c->act>3?3:c->act);
    int patv=c->patvar==4?(c->pat16&7):c->patvar==7?(c->pat16&3):c->pat16;
    int wctxw=mix_pat_splitw(&s->cfg)?wctx*16+patv:wctx;
    int wctxa=mix_pat_splitapm(&s->cfg)?wctx*16+patv:wctx;
    int16_t *W=&s->weights[wctxw*MIX_NMODEL];"""),
("""    for(int i=0;i<MIX_NMODEL;i++){
        if(i<16?!(s->cfg.mask&(1<<i)):!(s->cfg.ext&1)){ logits[i]=0; continue; }""",
 """    for(int i=0;i<MIX_NMODEL;i++){
        if(i<16?!(s->cfg.mask&(1<<i)):i<22?!(s->cfg.ext&1)
           :!(c->patvar==3||c->patvar==5)){ logits[i]=0; continue; }"""),
("""        int p0=s->apm.p[wctx*33+apm_idx];
        int p1=s->apm.p[wctx*33+apm_idx+1];""",
 """        int p0=s->apm.p[wctxa*33+apm_idx];
        int p1=s->apm.p[wctxa*33+apm_idx+1];"""),
("""    for(int i=0;i<MIX_NMODEL;i++){
        if(i<16?!(s->cfg.mask&(1<<i)):!(s->cfg.ext&1)) continue;""",
 """    for(int i=0;i<MIX_NMODEL;i++){
        if(i<16?!(s->cfg.mask&(1<<i)):i<22?!(s->cfg.ext&1)
           :!(c->patvar==3||c->patvar==5)) continue;"""),
("""        mix_tab_update(&s->apm,wctx*33+apm_idx,*bit);
        mix_tab_update(&s->apm,wctx*33+apm_idx+1,*bit); } }""",
 """        mix_tab_update(&s->apm,wctxa*33+apm_idx,*bit);
        mix_tab_update(&s->apm,wctxa*33+apm_idx+1,*bit); } }"""),
# ctx_fill: compute pattern (only ext128; else patvar=-1, inert)
("""    c->node=0; c->nodegrp=0; c->prefix=1; }""",
 """    c->pat=0; c->pat16=0; c->patvar=mix_pat_var(cfg);
    if(c->patvar>=0){
        int b0=rw>0,b1=rn>0,b4=(a-f2)*sign>0,b5=(b-e2)*sign>0;
        c->pat=b0|(b1<<1)|((rnw>0)<<2)|((rne>0)<<3)|(b4<<4)|(b5<<5)
              |(((a-b)*sign>0)<<6)
              |((ch?(prev_r>0):((d-a)*sign>0))<<7);
        c->pat16=b0|(b1<<1)|(b4<<2)|(b5<<3);
    }
    c->node=0; c->nodegrp=0; c->prefix=1; }"""),
# pat_encode after k3_encode (anchor: mix_decode def)
("static int mix_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){",
 """/* pattern-ctx tournament trial (hdr28): kodak3 cfg + ext128,
   variant HP_PATTERN_VAR (default 1 = model11pat s0=3 + model14pat16),
   xf = mixg best xf, passes HP_PATTERN_PASSES (default 4). */
static uint8_t *pat_encode(uint32_t*px,int w,int h,size_t*out_len){
    int ext=hp_env_int("HP_KODAK3_EXT",K3_DEFAULT_EXT)|128;
    int var=hp_env_int("HP_PATTERN_VAR",1)&7;
    int ppasses=hp_env_int("HP_PATTERN_PASSES",4);
    int pflags=hp_env_int("HP_KODAK3_FLAGS",K3_DEFAULT_FLAGS)|(var<<13);
    int xf0=g_mix_best_xf>=0&&g_mix_best_xf<=1?g_mix_best_xf:0;
    char buf[96];
    snprintf(buf,sizeof(buf),"%d,0,1,128,10,0,16,65535,1,0,1,%d,%d",
             xf0,pflags,ext);
    const char *sv=getenv("HP_MIXG_CFG");
    char svbuf[128]={0}; if(sv)snprintf(svbuf,sizeof(svbuf),"%s",sv);
    const char *svp=getenv("HP_MIXG_PASSES");
    char svpbuf[32]={0}; if(svp)snprintf(svpbuf,sizeof(svpbuf),"%s",svp);
    setenv("HP_MIXG_CFG",buf,1);
    if(ppasses>0){ char pb[16]; snprintf(pb,sizeof(pb),"%d",ppasses);
                   setenv("HP_MIXG_PASSES",pb,1); }
    size_t len=0;
    uint8_t *p=mix_encode(px,w,h,&len);
    if(sv)setenv("HP_MIXG_CFG",svbuf,1); else unsetenv("HP_MIXG_CFG");
    if(ppasses>0){ if(svp)setenv("HP_MIXG_PASSES",svpbuf,1);
                   else unsetenv("HP_MIXG_PASSES"); }
    fprintf(stderr,"cand pattern trial xf%d ext%d var%d size=%zu\\n",
            xf0,ext,var,p?len+9:0);
    *out_len=len;
    return p; }

static int mix_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){"""),
]

MAIN = [
("static uint8_t *k3_encode(uint32_t*px,int w,int h,size_t*out_len);",
 "static uint8_t *k3_encode(uint32_t*px,int w,int h,size_t*out_len);\n"
 "static uint8_t *pat_encode(uint32_t*px,int w,int h,size_t*out_len);"),
# only-mixg hdr28 when ext128
("""            uint8_t hdr[9]={'H','P','6',(uint8_t)(p[15]?27:21),(uint8_t)w,(uint8_t)(w>>8),""",
 """            uint8_t hdr[9]={'H','P','6',(uint8_t)((p[15]&128)?28:p[15]?27:21),(uint8_t)w,(uint8_t)(w>>8),"""),
# tournament trial after kodak3 block
("""            if(lm_enabled()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gate_pct=hp_env_int("HP_LM_GATE",35);""",
 """            if(getenv("HP_PATTERN")&&atoi(getenv("HP_PATTERN"))&&g_tier!=2){
                /* pattern-ctx (hdr28): extra mixg trial, kodak3 cfg
                   + ext128 pattern contexts; min wins, never-worse
                   vs merge8. Same spend gate as kodak3. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=g_mix_len&&n>=65536&&
                       g_mix_len<=cur_best*102/100;
                fprintf(stderr,"cand pattern gate cur=%zu mixg=%zu go=%d\\n",
                        cur_best+9,g_mix_len?g_mix_len+9:0,go);
                if(go){
                    size_t len=0;
                    int sv_xf=g_mix_best_xf; size_t sv_ml=g_mix_len;
                    uint8_t *p=pat_encode(px,w,h,&len);
                    g_mix_best_xf=sv_xf; g_mix_len=sv_ml;
                    fprintf(stderr,"cand pattern size=%zu\\n",p?len+9:0);
                    hp_prof("cand-pattern");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=28; cand_hdr8=1;
                        cand_name="pattern"; }
                    else free(p);
                }
            }
            if(lm_enabled()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gate_pct=hp_env_int("HP_LM_GATE",35);"""),
# decode hdr28
("""        if(hdr[3]==27){ /* kodak3 mixg ext (work-kodak3) */""",
 """        if(hdr[3]==28){ /* pattern-ctx mixg ext128 (work-pattern-ctx) */
            if(mix_decode(data,len,px,w,h)){
                fprintf(stderr,"pattern decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==27){ /* kodak3 mixg ext (work-kodak3) */"""),
]

if __name__ == "__main__":
    # merge9 adaptation: no extra tournament trial and no pat_encode;
    # patch_merge9.py folds ext128/var1 into the kodak3 trial itself
    # (replacement, lane recommendation). Mixer model + hdr28 decode
    # hunks are the lane originals verbatim.
    MIX=[h for h in MIX if "pat_encode(uint32_t" not in h[1]]
    MAIN=[h for h in MAIN if "pat_encode(uint32_t" not in h[1]
          and "cand pattern gate" not in h[1]]
    patch(os.path.join(BASE, "mixg.inc.c"), MIX)
    patch(os.path.join(BASE, "holopress6.c"), MAIN)
