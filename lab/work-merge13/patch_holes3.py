#!/usr/bin/env python3
"""Holes3 on merge12 sources: hdr34/cfg11 experiment surface.
cfg11 bits: 0 hash-x4 (extra +1 index bit on hash-wide subset),
1 smap+1, 2 lit-ext2 models 88-91, 3 copy-ext2 models 92-95,
4 id-ext models 96-99, 5-7 predmode (0 off,1 avg3 W/N/NW,
2 avg3 W/N/NE,3 damped-grad,4 soft-MED,5 (2W+N)/3,6 (W+2N)/3,
7 avg4). cfg11=0 = merge12 byte-identical (compat-verified).
hdr34 payload carries cfg9+cfg10+cfg11 bytes; hdr35 adds cfg12
(bit0 apm1-off, bit1 apm2-off, bit2 hash-table rate-1, bit3
weight clamp x2). Merge12 decoder clean-rejects hdr34/35 (>33).
NOTE renumber risk vs other lanes.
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

s = load("bitmix.merge12.inc.c")
s = rep(s, "#define BM_NM 88 /* +12 copy, +8 cfg9 ext, +16 cfg10 ext */",
        "#define BM_NM 100 /* +12 copy, +8 cfg9, +16 cfg10, +12 cfg11 */")
s = rep(s, "    1<<9,1<<12,1<<18,1<<13,1<<13,1<<12,1<<12,1<<18};",
        "    1<<9,1<<12,1<<18,1<<13,1<<13,1<<12,1<<12,1<<18,\n"
        "    1<<13,1<<18,1<<13,1<<19,1<<18,1<<12,1<<18,1<<11,\n"
        "    1<<19,1<<10,1<<18,1<<10}; /* cfg11 models 88-99 */")
s = rep(s, "    int cfg10, cur_model;", "    int cfg10, cfg11, cfg12, cur_model;")
# bm_ishash extend
s = rep(s, """      0,1,1,0,1,0,0,0,0,1,0,0,0,0,0,1};
    return m>=0&&m<88?h[m]:0; }""",
        """      0,1,1,0,1,0,0,0,1,0,0,0,0,0,0,1,
      0,1,0,1,1,0,1,0,1,0,1,0};
    return m>=0&&m<100?h[m]:0; }""")
s = rep(s, "    static const uint8_t h[88]={", "    static const uint8_t h[100]={")
# state_init cfg11 + smap
s = rep(s, "static int bm_state_init(BmState*s,int w,int cfg10,int lite){\n"
           "    memset(s,0,sizeof(*s));\n    s->cfg10=cfg10; s->cur_model=-1; s->lite=lite;",
        "static int bm_state_init(BmState*s,int w,int cfg10,int lite){\n"
        "    memset(s,0,sizeof(*s));\n    s->cfg10=cfg10; s->cur_model=-1; s->lite=lite;\n"
        "    s->cfg11=lite?0:0; /* set by caller via bm_set_cfg11 */")
# simpler: add helper after state_init? Instead pass cfg11 via global-free:
# we add a field set before tabs_init in encode/decode; sbits computed in
# state_init needs cfg11 -> read env-free param: change signature instead.
s = rep(s, "static int bm_state_init(BmState*s,int w,int cfg10,int lite){",
        "static int bm_state_init(BmState*s,int w,int cfg10,int lite,int cfg11){")
s = rep(s, "    s->cfg11=lite?0:0; /* set by caller via bm_set_cfg11 */",
        "    s->cfg11=lite?0:cfg11;")
s = rep(s, "      if(cfg10&64) for(int m=0;m<6;m++) s->sbits[m]++; }",
        "      if(cfg10&64) for(int m=0;m<6;m++) s->sbits[m]++;\n"
        "      if(s->cfg11&2) for(int m=0;m<6;m++) s->sbits[m]++; }")
# tabs_init act + hash shift
s = rep(s, "    if(s->cfg10&16) for(int m=84;m<88;m++) act[m]=1;",
        "    if(s->cfg10&16) for(int m=84;m<88;m++) act[m]=1;\n"
        "    if(s->cfg11&4) for(int m=88;m<92;m++) act[m]=1;\n"
        "    if(s->cfg11&8) for(int m=92;m<96;m++) act[m]=1;\n"
        "    if(s->cfg11&16) for(int m=96;m<100;m++) act[m]=1;")
s = rep(s, "        int sz=bm_sizes[m]<<((s->cfg10&2)&&bm_ishash(m)?1:0);",
        "        int sz=bm_sizes[m]<<((bm_ishash(m)?((s->cfg10&2)?1:0)+((s->cfg11&1)?1:0):0));")
s = rep(s, """        -1,-1,-1,-1,-1,-1,-1,-1};
    s->need_hbase=0;""",
        """        -1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,15,-1,-1,-1,-1,0,-1,-1,-1};
    s->need_hbase=0;""")
# need_vote unchanged (models 88+ don't read vote except 95 reads vote1)
s = rep(s, "    s->need_vote=act[16]||act[62]||act[83];",
        "    s->need_vote=act[16]||act[62]||act[83]||act[95];")
# bm_bit ranges
s = rep(s, "    int rng[8][2]; int nrng=0;", "    int rng[12][2]; int nrng=0;")
s = rep(s, """    if(copystage&&(s->cfg10&16)){ rng[nrng][0]=84; rng[nrng++][1]=88; }""",
        """    if(copystage&&(s->cfg10&16)){ rng[nrng][0]=84; rng[nrng++][1]=88; }
    if(lit&&(s->cfg11&4)){ rng[nrng][0]=88; rng[nrng++][1]=92; }
    if(copystage&&(s->cfg11&8)){ rng[nrng][0]=92; rng[nrng++][1]=96; }
    if(!lit&&!copystage&&(s->cfg11&16)){ rng[nrng][0]=96; rng[nrng++][1]=100; }""")
# idx for cfg11 models + generalized hash widening: replace hashwide block
old_hw = s[s.index("    if(s->cfg10&2){ /* hash-wide"):s.index("    int logits[BM_NM];")]
new_hw = """    if(s->cfg11&28){
    if(s->cfg11&4) idx[88]=((bm_magbk(s->wres)*8+bm_magbk(s->nwres))*16+sc)*4+ch;
    if(s->cfg11&4) idx[89]=(int)(((bm_hash32((uint32_t)(((s->wv>>2)+64)*131
                    +((s->nv>>2)+64))^(uint32_t)(s->prevres*131+65536)
                    ^(uint32_t)(ch<<4)^(uint32_t)sc
                    ^(uint32_t)node*40503u))*0x9E3779B1u)>>(32-18));
    if(s->cfg11&4){ int d1=s->wv>s->nwv?s->wv-s->nwv:s->nwv-s->wv;
      int d2=s->nv>s->nwv?s->nv-s->nwv:s->nwv-s->nv;
      int dir=d1*2<d2?0:d2*2<d1?1:2;
      idx[90]=((dir*8+(s->spreadbk&7))*16+sc)*4+ch; }
    if(s->cfg11&4) idx[91]=(int)(((s->hbase[15]^(uint32_t)(stage<<8)
                    ^(uint32_t)node*40503u)*0x9E3779B1u)>>(32-19));
    if(s->cfg11&8) idx[92]=(int)(((bm_hash32(s->cand_px^(s->cW*0x9E3779B1u)
                    ^(s->cN*0x85EBCA6Bu)^((uint32_t)cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    if(s->cfg11&8) idx[93]=(((s->cand_type&31)*16+s->runfine)<<3)|(s->vrunbk&7);
    if(s->cfg11&8) idx[94]=(int)(((bm_hash32(s->cand_px
                    ^(s->succ_hit[0]?s->succ[0]:0)*0x85EBCA6Bu
                    ^s->matchpx^((uint32_t)cstage<<8)))
                  *0x9E3779B1u)>>(32-18));
    if(s->cfg11&8) idx[95]=((s->vote1&15)<<7)|((s->segremfine&15)<<3)
                    |(s->cand_type&7);
    if(s->cfg11&16) idx[96]=(int)(((s->hbase[0]^(uint32_t)(stage<<8)
                    ^(uint32_t)node*2654435761u)*0x9E3779B1u)>>(32-19));
    if(s->cfg11&16) idx[97]=(((sc&15)*8+(s->actbk&7))<<3)
                    |(s->prev_hit>=21?7:s->prev_hit&7);
    if(s->cfg11&16) idx[98]=(int)(((bm_hash32((s->succ_hit[0]?s->succ[0]:0)
                    ^(s->cW*0x9E3779B1u)^(uint32_t)node*40503u))
                  *0x9E3779B1u)>>(32-18));
    if(s->cfg11&16) idx[99]=(((sc&15)<<6)|((s->actbk&7)<<3)|((s->eqbits>>3)&7));
    }
    { int hs=((s->cfg10&2)?1:0)+((s->cfg11&1)?1:0);
    if(hs){ /* hash-wide subset, +hs index bits */
    if((actmask>>4u)&1u) idx[4]=(int)(((s->hbase[0]^(uint32_t)(stage<<8)^(uint32_t)node*2654435761u)
                  *0x9E3779B1u)>>(32-(20+hs)));
    if((actmask>>5u)&1u) idx[5]=(int)(((s->hbase[1]^(uint32_t)(stage<<16)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-(19+hs)));
    if((actmask>>6u)&1u) idx[6]=(int)(((s->hbase[2]^(uint32_t)(stage<<16)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-(19+hs)));
    if((actmask>>26u)&1u) idx[26]=(int)(((s->hbase[6]^(uint32_t)(stage<<8)^(uint32_t)node*2654435761u)
                  *0x9E3779B1u)>>(32-(20+hs)));
    if((actmask>>30u)&1u) idx[30]=(int)(((s->hbase[9]^(uint32_t)(stage<<8)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-(19+hs)));
    idx[32]=(int)(((s->hbase[10]^(uint32_t)(stage<<8)^(uint32_t)node*40503u)
                  *0x9E3779B1u)>>(32-(19+hs)));
    idx[37]=(int)(((s->hbase[12]^(uint32_t)(stage<<8)^(uint32_t)node*97u)
                  *0x9E3779B1u)>>(32-(19+hs)));
    if(copystage&&(s->copyctx&27)){
    if(s->copyctx&1) idx[40]=(int)(((bm_hash32(s->cand_px^(uint32_t)(cstage*2654435761u)))
                  *0x9E3779B1u)>>(32-(19+hs)));
    if(s->copyctx&8) idx[55]=(int)(((bm_hash32(s->hbase[0]^s->cand_px*0x85EBCA6Bu
                    ^(uint32_t)(cstage<<8)))*0x9E3779B1u)>>(32-(19+hs)));
    } } }
"""
s = s.replace(old_hw, new_hw)
# predmode override after predbase med, before baserule
s = rep(s, """                else med=bm_med3(Wv[ch],Nv[ch],NWv[ch]);
                if(s->baserule==1){""",
        """                else med=bm_med3(Wv[ch],Nv[ch],NWv[ch]);
                { int pm=(s->cfg11>>5)&7;
                  if(pm==1) med=(Wv[ch]+Nv[ch]+NWv[ch])/3;
                  else if(pm==2) med=(Wv[ch]+Nv[ch]+NEv[ch])/3;
                  else if(pm==3) med=(3*Wv[ch]+3*Nv[ch]-2*NWv[ch])>>2;
                  else if(pm==4){ int dd=Wv[ch]-Nv[ch]; if(dd<0)dd=-dd;
                      if(dd<=16) med=(Wv[ch]+Nv[ch])>>1; }
                  else if(pm==5) med=(2*Wv[ch]+Nv[ch])/3;
                  else if(pm==6) med=(Wv[ch]+2*Nv[ch])/3;
                  else if(pm==7) med=(Wv[ch]+Nv[ch]+NWv[ch]+NEv[ch])>>2; }
                if(s->baserule==1){""")
# encode_cfg cfg11 param + payload
s = rep(s, """                                  int cfg7,int cfg8,int cfg9,int cfg10,
                                  unsigned mask,""",
        """                                  int cfg7,int cfg8,int cfg9,int cfg10,
                                  int cfg11,unsigned mask,""")
s = rep(s, "    bm_state_init(s,w,cfg10,lite);\n    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);",
        "    bm_state_init(s,w,cfg10,lite,cfg11);\n    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);")
s = rep(s, """    if((cfg9||cfg10)&&!cfg8) cfg8=32; /* cfg9/10 need cfg8 carrier */""",
        """    if((cfg9||cfg10||cfg11)&&!cfg8) cfg8=32; /* cfg9/10/11 need cfg8 carrier */""")
s = rep(s, """    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+((cfg9||cfg10)?1:0)
                  +(cfg10?1:0)+(size_t)nconst*2;""",
        """    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+((cfg9||cfg10||cfg11)?1:0)
                  +((cfg10||cfg11)?1:0)+(cfg11?1:0)+(size_t)nconst*2;""")
s = rep(s, """    if(cfg9||cfg10) out[mb++]=(uint8_t)cfg9;
    if(cfg10) out[mb++]=(uint8_t)cfg10;""",
        """    if(cfg9||cfg10||cfg11) out[mb++]=(uint8_t)cfg9;
    if(cfg10||cfg11) out[mb++]=(uint8_t)cfg10;
    if(cfg11) out[mb++]=(uint8_t)cfg11;""")
# decode ext=4
s = rep(s, "    int cfg7=0, cfg8=0, cfg9=0, cfg10=0; size_t mb=6;",
        "    int cfg7=0, cfg8=0, cfg9=0, cfg10=0, cfg11=0; size_t mb=6;")
s = rep(s, """            if(ext>=1){ if(len<14) return 1; cfg9=data[8]; mb=9; }
            if(ext==2){ if(len<15) return 1; cfg10=data[9]; mb=10; } }""",
        """            if(ext>=1){ if(len<14) return 1; cfg9=data[8]; mb=9; }
            if(ext==2||ext==4){ if(len<15) return 1; cfg10=data[9]; mb=10; }
            if(ext==4){ if(len<16) return 1; cfg11=data[10]; mb=11; } }""")
s = rep(s, "    bm_state_init(s,w,cfg10,ext==3);",
        "    bm_state_init(s,w,cfg10,ext==3,cfg11);")
# forced cfg parse 11th + hdr34
s = rep(s, """        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0,cfg10=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10);
        int lite=getenv("HP_BITMIX_LITE")&&atoi(getenv("HP_BITMIX_LITE"));
        if(hdr3&&lite)*hdr3=33;
        else if(hdr3&&cfg10)*hdr3=32;
        else if(hdr3&&cfg9)*hdr3=31;
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,cfg9,lite?0:cfg10,
                                 mask,0,out_len,lite); }""",
        """        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0,cfg8=0,cfg9=0,cfg10=0,cfg11=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10,&cfg11);
        int lite=getenv("HP_BITMIX_LITE")&&atoi(getenv("HP_BITMIX_LITE"));
        if(hdr3&&lite)*hdr3=33;
        else if(hdr3&&cfg11)*hdr3=34;
        else if(hdr3&&cfg10)*hdr3=32;
        else if(hdr3&&cfg9)*hdr3=31;
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,cfg9,lite?0:cfg10,
                                 lite?0:cfg11,mask,0,out_len,lite); }""")
# tournament + lite call sites pass cfg11=0 (trials added later in patch)
s = rep(s, """                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],mask,""",
        """                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],0,mask,""")
s = s.replace("tr_id[8],0,mask,limit,&len,1)", "tr_id[8],0,0,mask,limit,&len,1)")
s = s.replace("tr_lit[8],0,mask,lim,&len2,1)", "tr_lit[8],0,0,mask,lim,&len2,1)")
assert "0,0,mask,limit" in s and "0,0,mask,lim" in s

# ---- cfg12 / hdr35: apm-off, hash-rate-1, clamp x2 ----
s = rep(s, "static int bm_state_init(BmState*s,int w,int cfg10,int lite,int cfg11){",
        "static int bm_state_init(BmState*s,int w,int cfg10,int lite,int cfg11,int cfg12){")
s = rep(s, "    s->cfg11=lite?0:cfg11;", "    s->cfg11=lite?0:cfg11; s->cfg12=lite?0:cfg12;")
s = rep(s, "    if((s->cfg10&128)&&s->cur_model>=0&&bm_ishash(s->cur_model)) sh++;",
        "    if((s->cfg10&128)&&s->cur_model>=0&&bm_ishash(s->cur_model)) sh++;\n"
        "    if((s->cfg12&4)&&s->cur_model>=0&&bm_ishash(s->cur_model)&&sh>1) sh--;")
s = rep(s, "    int p=s->apm1.p[ap1]+(((int)s->apm1.p[ap1+1]-s->apm1.p[ap1])*(xx&127)>>7);",
        "    int p=(s->cfg12&1)?pmix:s->apm1.p[ap1]+(((int)s->apm1.p[ap1+1]-s->apm1.p[ap1])*(xx&127)>>7);")
s = rep(s, "    p=s->apm2.p[ap2]+(((int)s->apm2.p[ap2+1]-s->apm2.p[ap2])*(yy&127)>>7);",
        "    if(!(s->cfg12&2)) p=s->apm2.p[ap2]+(((int)s->apm2.p[ap2+1]-s->apm2.p[ap2])*(yy&127)>>7);")
s = rep(s, "            int nw=W[m]+dw; if(nw>4096)nw=4096; if(nw<-2048)nw=-2048;",
        "            int nw=W[m]+dw; int cl=(s->cfg12&8)?8192:4096;\n"
        "            if(nw>cl)nw=cl; if(nw<-cl/2)nw=-cl/2;")
s = rep(s, "                                  int cfg11,unsigned mask,",
        "                                  int cfg11,int cfg12,unsigned mask,")
s = rep(s, "    bm_state_init(s,w,cfg10,lite,cfg11);",
        "    bm_state_init(s,w,cfg10,lite,cfg11,cfg12);")
s = rep(s, "    if((cfg9||cfg10||cfg11)&&!cfg8) cfg8=32; /* cfg9/10/11 need cfg8 carrier */",
        "    if((cfg9||cfg10||cfg11||cfg12)&&!cfg8) cfg8=32; /* cfg9-12 need cfg8 carrier */")
s = rep(s, """    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+((cfg9||cfg10||cfg11)?1:0)
                  +((cfg10||cfg11)?1:0)+(cfg11?1:0)+(size_t)nconst*2;""",
        """    size_t hdrlen=(cfg7?12:11)+(cfg8?1:0)+((cfg9||cfg10||cfg11||cfg12)?1:0)
                  +((cfg10||cfg11||cfg12)?1:0)+((cfg11||cfg12)?1:0)
                  +(cfg12?1:0)+(size_t)nconst*2;""")
s = rep(s, """    if(cfg9||cfg10||cfg11) out[mb++]=(uint8_t)cfg9;
    if(cfg10||cfg11) out[mb++]=(uint8_t)cfg10;
    if(cfg11) out[mb++]=(uint8_t)cfg11;""",
        """    if(cfg9||cfg10||cfg11||cfg12) out[mb++]=(uint8_t)cfg9;
    if(cfg10||cfg11||cfg12) out[mb++]=(uint8_t)cfg10;
    if(cfg11||cfg12) out[mb++]=(uint8_t)cfg11;
    if(cfg12) out[mb++]=(uint8_t)cfg12;""")
s = rep(s, "    int cfg7=0, cfg8=0, cfg9=0, cfg10=0, cfg11=0; size_t mb=6;",
        "    int cfg7=0, cfg8=0, cfg9=0, cfg10=0, cfg11=0, cfg12=0; size_t mb=6;")
s = rep(s, """            if(ext==2||ext==4){ if(len<15) return 1; cfg10=data[9]; mb=10; }
            if(ext==4){ if(len<16) return 1; cfg11=data[10]; mb=11; } }""",
        """            if(ext==2||ext==4||ext==5){ if(len<15) return 1; cfg10=data[9]; mb=10; }
            if(ext==4||ext==5){ if(len<16) return 1; cfg11=data[10]; mb=11; }
            if(ext==5){ if(len<17) return 1; cfg12=data[11]; mb=12; } }""")
s = rep(s, "    bm_state_init(s,w,cfg10,ext==3,cfg11);",
        "    bm_state_init(s,w,cfg10,ext==3,cfg11,cfg12);")
s = rep(s, "cfg9=0,cfg10=0,cfg11=0;", "cfg9=0,cfg10=0,cfg11=0,cfg12=0;")
s = rep(s, '"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",', '"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",')
s = rep(s, "&cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10,&cfg11);",
        "&cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7,&cfg8,&cfg9,&cfg10,&cfg11,&cfg12);")
s = rep(s, "        else if(hdr3&&cfg11)*hdr3=34;",
        "        else if(hdr3&&cfg12)*hdr3=35;\n        else if(hdr3&&cfg11)*hdr3=34;")
s = rep(s, "                                 lite?0:cfg11,mask,0,out_len,lite); }",
        "                                 lite?0:cfg11,lite?0:cfg12,mask,0,out_len,lite); }")
s = rep(s, "                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],0,mask,",
        "                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],0,0,mask,")
s = s.replace("tr_id[8],0,0,mask,limit", "tr_id[8],0,0,0,mask,limit")
s = s.replace("tr_lit[8],0,0,mask,lim", "tr_lit[8],0,0,0,mask,lim")
assert "0,0,0,mask,limit" in s and "0,0,0,mask,lim" in s

# ---- HP_HOLES3 added tournament trials (archive only) ----
s = rep(s, """        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            best_hdr=tr[t][9]?32:tr[t][8]?31:30; }
        else free(p);
    }
    *out_len=best_len;""",
        """        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            best_hdr=tr[t][9]?32:tr[t][8]?31:30; }
        else free(p);
    }
    /* holes3 added trials (HP_HOLES3=1 only; merge12 trials
       unchanged, exact abort vs incumbent/host limit, min-
       selection never-worse; gate: only refine a completed
       merge12 best). cfg = cfg..cfg10,cfg11,cfg12 (hdr35):
       screenshot pred3/ord4/mixxoff/hash-x4/apm2-off/clamp-x2,
       helix copyord4/ctx27/predmode1/ext28/apm-both-off/clamp,
       flat xf2/actsplit/ord4/napm10/ext28/apm-both-off/
       hash-rate-1 last (catastrophic on gray/photo classes). */
    if(use3&&merge12&&best&&getenv("HP_HOLES3")
       &&atoi(getenv("HP_HOLES3"))){
        static const int trials_h3[][12]={
            {0,207,255,0,9,160,42,143,40,18,1,10},
            {13,15,191,64,73,226,42,155,241,31,61,11},
            {2,15,253,0,9,64,36,159,248,191,29,7},
        };
        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_h3[t][0],trials_h3[t][1],trials_h3[t][2],
                trials_h3[t][3],trials_h3[t][4],trials_h3[t][5],
                trials_h3[t][6],trials_h3[t][7],trials_h3[t][8],
                trials_h3[t][9],trials_h3[t][10],trials_h3[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0);
            fprintf(stderr,"cand bitmix holes3 trial%d size=%zu\\n",
                    t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=35; }
            else free(p);
        }
    }
    *out_len=best_len;""")
save("bitmix.inc.c", s)

# harness hdr34
h = load("harness.merge12.c")
h = rep(h, "if(n<9||(in[3]!=28&&(in[3]<30||in[3]>33))) return 1;",
        "if(n<9||(in[3]!=28&&(in[3]<30||in[3]>35))) return 1;")
save("harness.c", h)

# host hdr34
g = load("holopress6.merge12.c")
g = rep(g, "if(hdr[3]>33){", "if(hdr[3]>35){")
g = rep(g, """    if(getenv("HP_MERGE12")&&atoi(getenv("HP_MERGE12"))){""",
        """    /* holes3: HP_HOLES3=1 = merge12 + 3 added archive
       bitmix trials (hdr35 cfg11/cfg12). Fast tier unchanged. */
    if(getenv("HP_HOLES3")&&atoi(getenv("HP_HOLES3"))){
        if(!getenv("HP_MERGE12")) setenv("HP_MERGE12","1",1);
    }
    if(getenv("HP_MERGE12")&&atoi(getenv("HP_MERGE12"))){""")
save("holopress6.c", g)
print("holes3 exp patched ok")
