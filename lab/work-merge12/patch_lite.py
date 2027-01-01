#!/usr/bin/env python3
"""Bitmix-lite (hdr33) for fast tier, on merge11 base.
Reads pristine *.merge11.* copies, writes bitmix.inc.c /
holopress6.c / harness.c. Atomic writes, asserted hunks.
Creator: Joshua Garrett Watts / Holowatts."""
import os, re
BASE = os.path.dirname(os.path.abspath(__file__))

def load(name):
    return open(os.path.join(BASE, name)).read()

def save(name, s):
    tmp = os.path.join(BASE, name + ".tmp")
    open(tmp, "w").write(s)
    os.replace(tmp, os.path.join(BASE, name))
    print("patched", name)

def rep(s, old, new, cnt=1):
    assert s.count(old) == cnt, (old[:90], s.count(old))
    return s.replace(old, new)

# ================= bitmix.inc.c =================
s = load("bitmix.merge11.inc.c")
s = rep(s, r"""   richer APM2, copyx +6 copy candidates. See patch_bitmix2.py. */""",
r"""   richer APM2, copyx +6 copy candidates. See patch_bitmix2.py.
   work-bitmixlite (hdr33, fast tier): same payload layout as
   hdr31 (cfg9 carrier, no cfg10 byte) but lite semantics --
   candidate set capped at the base 12 (no copyx/slots47),
   model tables capped at 2^18, successor maps 2^18/2^17,
   active-model-only table/hash/vote work. Old decoders clean-
   reject hdr33. Non-lite paths output-identical to merge11:
   every skip removes only work no active model reads (masked
   idx, unused hbase, vote with models 16/62/83 off, OLS taps
   6-11 when olsx off, lazy Mv/Sv/WWW/NNN, fused updates). */""")
s = rep(s, "    int cfg10, cur_model;",
"""    int cfg10, cur_model;
    int lite, sbits[6], tabmask[BM_NM], need_hbase, need_vote;
    int idmapalloc, colmask;""")
s = rep(s, r"""static int bm_state_init(BmState*s,int w,int cfg10){
    memset(s,0,sizeof(*s));
    s->cfg10=cfg10; s->cur_model=-1;
    for(int m=0;m<BM_NM;m++)
        bm_tab_init(&s->tab[m],bm_sizes[m]<<((cfg10&2)&&bm_ishash(m)?1:0));""",
r"""static int bm_state_init(BmState*s,int w,int cfg10,int lite){
    memset(s,0,sizeof(*s));
    s->cfg10=cfg10; s->cur_model=-1; s->lite=lite;
    { static const int sb_full[6]={19,18,18,18,18,18};
      static const int sb_lite[6]={18,17,17,17,17,17};
      for(int m=0;m<6;m++) s->sbits[m]=lite?sb_lite[m]:sb_full[m];
      if(cfg10&64) for(int m=0;m<6;m++) s->sbits[m]++; }""")
s = rep(s, r"""    int sbits[6]={19,18,18,18,18,18};
    if(cfg10&64) for(int m=0;m<6;m++) sbits[m]++;
    for(int m=0;m<6;m++){
        s->smap[m]=malloc(sizeof(BmSEnt)<<(sbits[m]));
        memset(s->smap[m],0xFF,sizeof(BmSEnt)<<(sbits[m])); }
    s->mtf=malloc(sizeof(uint32_t)*65536);
    s->palvalid=calloc(65536,1);
    s->idmap_c=malloc(sizeof(uint32_t)*262144);
    s->idmap_v=malloc(sizeof(int)*262144);
    for(int i=0;i<262144;i++) s->idmap_v[i]=-1;
    s->idmapsz=8192; s->idmapmask=8191;""",
r"""    s->mtf=malloc(sizeof(uint32_t)*65536);
    s->palvalid=calloc(65536,1);
    s->idmapsz=8192; s->idmapmask=8191;""")
s = rep(s, r"""    s->hrun_prev=calloc(w,4); s->hrun_cur=calloc(w,4);
    s->col_c=malloc(sizeof(uint32_t)*(1<<19));
    s->col_pos=malloc(sizeof(int32_t)*(1<<19));
    s->col_cnt=calloc(1<<19,4);
    for(int i=0;i<(1<<19);i++) s->col_pos[i]=-1;
    s->hitrow_prev=calloc(w,4); s->hitrow_cur=calloc(w,4);""",
r"""    s->hrun_prev=calloc(w,4); s->hrun_cur=calloc(w,4);
    s->hitrow_prev=calloc(w,4); s->hitrow_cur=calloc(w,4);""")
s = rep(s, r"""    for(int r=0;r<3;r++) s->resrow[r]=calloc((size_t)w*4,2);
    s->indres=malloc(sizeof(int32_t)*(1<<18));
    for(int i=0;i<(1<<18);i++) s->indres[i]=0x7FFFFFFF;
    return 1; }""",
r"""    for(int r=0;r<3;r++) s->resrow[r]=calloc((size_t)w*4,2);
    return 1; }
/* allocate only what cfg+mask can touch; after bm_apply_cfg
   and mask/mask64 set, encode+decode. Lite caps tables 2^18. */
static void bm_tabs_init(BmState*s){
    int act[BM_NM]={0};
    for(int m=0;m<32;m++) act[m]=(s->mask>>m)&1u;
    if(s->mixx) for(int m=32;m<40;m++) act[m]=1;
    if(s->copyctx&1) for(int m=40;m<46;m++) act[m]=1;
    if(s->copyctx&2) for(int m=46;m<52;m++) act[m]=1;
    if(s->copyctx&8) for(int m=52;m<64;m++) act[m]=1;
    if(s->extctx&4) for(int m=64;m<68;m++) act[m]=1;
    if(s->extctx&8) for(int m=68;m<72;m++) act[m]=1;
    if(s->cfg10&4) for(int m=72;m<76;m++) act[m]=1;
    if(s->cfg10&8) for(int m=80;m<84;m++) act[m]=1;
    if(s->cfg10&16) for(int m=84;m<88;m++) act[m]=1;
    for(int m=0;m<BM_NM;m++){
        if(!act[m]){ s->tab[m].p=NULL; s->tab[m].n=NULL;
                      s->tabmask[m]=0; continue; }
        int sz=bm_sizes[m]<<((s->cfg10&2)&&bm_ishash(m)?1:0);
        if(s->lite&&sz>(1<<18)) sz=1<<18;
        bm_tab_init(&s->tab[m],sz);
        s->tabmask[m]=sz-1; }
    static const int8_t hb_of[BM_NM]={
        -1,-1,-1,-1,0,1,2,3,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,4,5,-1,-1,6,7,8,-1,9,-1,
        10,11,-1,-1,-1,-1,12,-1,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,0,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,13,-1,-1,-1,14,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,-1};
    s->need_hbase=0;
    for(int m=0;m<BM_NM;m++)
        if(act[m]&&hb_of[m]>=0) s->need_hbase|=1<<hb_of[m];
    if(act[29]) s->need_hbase|=1; /* indres hash: hbase[0] */
    s->need_vote=act[16]||act[62]||act[83];
    for(int m=0;m<6;m++){
        if(m>=3&&!(s->copyctx&16)){ s->smap[m]=NULL; continue; }
        s->smap[m]=malloc(sizeof(BmSEnt)<<(s->sbits[m]));
        memset(s->smap[m],0xFF,sizeof(BmSEnt)<<(s->sbits[m])); }
    if(s->copyctx&2){
        int cb=s->lite?17:19; s->colmask=(1<<cb)-1;
        s->col_c=malloc(sizeof(uint32_t)*(1<<cb));
        s->col_pos=malloc(sizeof(int32_t)*(1<<cb));
        s->col_cnt=calloc(1<<cb,4);
        for(int i=0;i<(1<<cb);i++) s->col_pos[i]=-1; }
    s->idmapalloc=s->lite?s->idmapsz:262144;
    s->idmap_c=malloc(sizeof(uint32_t)*(size_t)s->idmapalloc);
    s->idmap_v=malloc(sizeof(int)*(size_t)s->idmapalloc);
    for(int i=0;i<s->idmapalloc;i++) s->idmap_v[i]=-1;
    if(act[29]){
        s->indres=malloc(sizeof(int32_t)*(1<<18));
        for(int i=0;i<(1<<18);i++) s->indres[i]=0x7FFFFFFF; } }""")
s = rep(s, r"""static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key){
    int sbits[6]={19,18,18,18,18,18};
    if(s->cfg10&64) for(int k=0;k<6;k++) sbits[k]++;
    uint32_t h=bm_hash32((uint32_t)key^(uint32_t)(key>>32)*0x85EBCA6Bu);
    return &s->smap[m][h&((1u<<sbits[m])-1)]; }""",
r"""static inline BmSEnt* bm_smap_ent(BmState*s,int m,uint64_t key){
    uint32_t h=bm_hash32((uint32_t)key^(uint32_t)(key>>32)*0x85EBCA6Bu);
    return &s->smap[m][h&((1u<<s->sbits[m])-1)]; }""")

# guard every idx[m]= statement by its model's active condition
def guard(m):
    if m < 32: return "if((actmask>>%du)&1u) " % m
    if m < 40: return ""            # mixx block already gated
    if m < 46: return "if(s->copyctx&1) "
    if m < 52: return "if(s->copyctx&2) "
    if m < 64: return "if(s->copyctx&8) "
    if m < 68: return "if(extmask&0xF) "
    if m < 72: return "if(extmask&0xF0) "
    if m < 76: return "if(s->cfg10&4) "
    if m < 80: return "if(0) "      # 76-79: no range includes them
    if m < 84: return "if(s->cfg10&8) "
    return "if(s->cfg10&16) "
n_guard = [0]
def _g(mo):
    n_guard[0] += 1
    return mo.group(1) + guard(int(mo.group(2))) + "idx[%s]=" % mo.group(2)
s = re.sub(r"(?m)^([ \t]*)idx\[(\d+)\]=", _g, s)
assert n_guard[0] == 93, n_guard

# sum loop: mask idx to table size (lite cap; no-op full-size)
s = rep(s, r"""        logits[m]=bm_stretch(s->tab[m].p[idx[m]]);""",
r"""        idx[m]&=s->tabmask[m];
        logits[m]=bm_stretch(s->tab[m].p[idx[m]]);""")

# fuse tab-update + weight-update loops
s = rep(s, r"""    for(int r=0;r<nrng;r++) for(int m=rng[r][0];m<rng[r][1];m++)
        if(m<64?((actmask>>m)&1u):m<72?((extmask>>(m-64))&1u):1){
            s->cur_model=m; bm_tab_upd(s,&s->tab[m],idx[m],*bit); }""",
r"""    int err=((*bit)<<14)-pmix;
    for(int r=0;r<nrng;r++) for(int m=rng[r][0];m<rng[r][1];m++)
        if(m<64?((actmask>>m)&1u):m<72?((extmask>>(m-64))&1u):1){
            s->cur_model=m; bm_tab_upd(s,&s->tab[m],idx[m],*bit);
            int dw=(int)(((long)err*logits[m])>>(s->wshift+((copystage&&(s->cfg10&128))?1:0)));
            int nw=W[m]+dw; if(nw>4096)nw=4096; if(nw<-2048)nw=-2048;
            W[m]=(int16_t)nw; }""")
s = rep(s, r"""    int err=((*bit)<<14)-pmix;
    for(int r=0;r<nrng;r++) for(int m=rng[r][0];m<rng[r][1];m++){
        if(m<64?!((actmask>>m)&1u):m<72?!((extmask>>(m-64))&1u):0) continue;
        int dw=(int)(((long)err*logits[m])>>(s->wshift+((copystage&&(s->cfg10&128))?1:0)));
        int nw=W[m]+dw; if(nw>4096)nw=4096; if(nw<-2048)nw=-2048;
        W[m]=(int16_t)nw; }
}""", "}")

# vote guards
s = rep(s, r"""    int v1=0,nv=0;
    for(int i=0;i<ncand;i++){
        if(i==0&&s->match_len==0) continue;
        if(i==1&&!s->succ_hit[0]) continue;
        int b=bm_predbit_res(candres[i],sc);
        if(b>=0){ nv++; v1+=b; } }""",
r"""    int v1=0,nv=0;
    if(s->need_vote) for(int i=0;i<ncand;i++){
        if(i==0&&s->match_len==0) continue;
        if(i==1&&!s->succ_hit[0]) continue;
        int b=bm_predbit_res(candres[i],sc);
        if(b>=0){ nv++; v1+=b; } }""")
s = rep(s, r"""    int v1=0,nv=0;
    for(int i=0;i<4;i++) if(pb[i]>=0){ nv++; v1+=pb[i]; }
    s->vote1=v1; s->nvotes=nv; }""",
r"""    int v1=0,nv=0;
    if(s->need_vote)
        for(int i=0;i<4;i++) if(pb[i]>=0){ nv++; v1+=pb[i]; }
    s->vote1=v1; s->nvotes=nv; }""")

# col map size parameter
s = s.replace("bm_hash32(c)&((1u<<19)-1)", "bm_hash32(c)&(uint32_t)s->colmask")
s = s.replace("h=(h+1)&((1u<<19)-1); }", "h=(h+1)&(uint32_t)s->colmask; }")
assert "1u<<19" not in s

# hbase: compute only needed hashes
for k in range(16):
    old = "            s->hbase[%d]=" % k
    assert s.count(old) == 1, k
    s = s.replace(old, "            if(s->need_hbase&(1<<%d)) s->hbase[%d]=" % (k, k))

# candidate compaction (lite) + vote guard in walk
s = rep(s, r"""                int ncand=no;
                uint32_t cands[25]; int chit[25];""",
r"""                if(s->lite){ /* compact: W,match,N,succ0,NW,NE,
                                succW,succN (stage = position) */
                    int no2=0;
                    for(int k=0;k<no;k++){
                        int t=ord[k];
                        if(t<12) ord[no2++]=t; }
                    no=no2; }
                int ncand=no;
                uint32_t cands[25]; int chit[25];""")
s = rep(s, r"""                    int v1=0,nv=0;
                    for(int k=0;k<ncand;k++) if(chit[k]&&k!=ci){
                        nv++; if(cands[k]==cands[ci]) v1++; }""",
r"""                    int v1=0,nv=0;
                    if(s->need_vote)
                    for(int k=0;k<ncand;k++) if(chit[k]&&k!=ci){
                        nv++; if(cands[k]==cands[ci]) v1++; }""")
# id-bit vote guard
s = rep(s, r"""                          for(int k=0;k<4;k++){
                              pb[k]=cid[k]>=0?
                                  (((cid[k]^pred_id)>>bp)&1):-1;
                              if(pb[k]>=0){ nv++; v1+=pb[k]; } }""",
r"""                          for(int k=0;k<4;k++){
                              pb[k]=cid[k]>=0?
                                  (((cid[k]^pred_id)>>bp)&1):-1;
                              if(s->need_vote&&pb[k]>=0){
                                  nv++; v1+=pb[k]; } }""")

# lazy neighbor vals + OLS tap bound + indres guard
s = rep(s, r"""            int Mv[4],Sv[4],WWWv[4],NNNv[4];
            bm_vals(s,s->cWWW,WWWv); bm_vals(s,s->cNNN,NNNv);
            bm_vals(s,s->matchpx,Mv);
            bm_vals(s,s->succ_hit[0]?s->succ[0]:s->cW,Sv);""",
r"""            int Mv[4]={0,0,0,0},Sv[4]={0,0,0,0},WWWv[4],NNNv[4];
            if(s->olsx){ bm_vals(s,s->cWWW,WWWv);
                         bm_vals(s,s->cNNN,NNNv); }
            if(!done||s->baserule||s->predsel||s->olsx){
                bm_vals(s,s->matchpx,Mv);
                bm_vals(s,s->succ_hit[0]?s->succ[0]:s->cW,Sv); }""")
s = rep(s, r"""                long acc=0;
                for(int k=0;k<12;k++) acc+=(long)ow[k]*taps[k];""",
r"""                long acc=0;
                for(int k=0;k<(s->olsx?12:6);k++)
                    acc+=(long)ow[k]*taps[k];""")
s = rep(s, r"""                    if(!s->constch[ch]){
                        for(int k=0;k<12;k++){""",
r"""                    if(!s->constch[ch]){
                        for(int k=0;k<(s->olsx?12:6);k++){""")
s = rep(s, r"""                    uint32_t indh=bm_hash32(s->hbase[0]^(uint32_t)(ch*2654435761u))
                                  &((1u<<18)-1);
                    int indr=s->indres[indh];""",
r"""                    uint32_t indh=s->indres?
                        bm_hash32(s->hbase[0]^(uint32_t)(ch*2654435761u))
                                  &((1u<<18)-1):0;
                    int indr=s->indres?s->indres[indh]:0x7FFFFFFF;""")
s = rep(s, "                    s->indres[indh]=res;",
        "                    if(s->indres) s->indres[indh]=res;")
# ring reset bound
s = rep(s, r"""                            for(int k=0;k<262144;k++)
                                s->idmap_v[k]=-1;""",
r"""                            for(int k=0;k<s->idmapalloc;k++)
                                s->idmap_v[k]=-1;""")

# hostile cfg7 can drive rate to -3 (sh<0 UB in bm_tab_upd,
# pre-existing); clamp at trial minimum -1, output-identical
s = rep(s, "    s->rate-=((cfg7>>3)&3);",
        "    s->rate-=((cfg7>>3)&3); if(s->rate<-1)s->rate=-1;")
# encode_cfg: lite param + tabs_init
s = rep(s, r"""                                  unsigned mask,
                                  size_t limit,size_t*out_len){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);
    s->mask=mask; if(!s->mask)s->mask=0xFFFFFFFFu;
    s->mask64=s->mask|(s->mixx?0xFF00000000ull:0)
             |(s->copyctx?0xFFFFFF0000000000ull:0);""",
r"""                                  unsigned mask,
                                  size_t limit,size_t*out_len,int lite){
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,lite);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);
    s->mask=mask; if(!s->mask)s->mask=0xFFFFFFFFu;
    s->mask64=s->mask|(s->mixx?0xFF00000000ull:0)
             |(s->copyctx?0xFFFFFF0000000000ull:0);
    bm_tabs_init(s);""")
# decode2: ext3 lite + tabs_init
s = rep(s, r"""    else if(ext) return 1;
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);
    memcpy(&s->mask,data+mb,4);
    if(!s->mask){ bm_state_free(s); free(s); return 1; }
    s->mask64=s->mask|(s->mixx?0xFF00000000ull:0)
             |(s->copyctx?0xFFFFFF0000000000ull:0);""",
r"""        else if(ext) return 1;
    BmState *s=malloc(sizeof(BmState));
    bm_state_init(s,w,cfg10,ext==3);
    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7,cfg8,cfg9,cfg10);
    memcpy(&s->mask,data+mb,4);
    if(!s->mask){ bm_state_free(s); free(s); return 1; }
    s->mask64=s->mask|(s->mixx?0xFF00000000ull:0)
             |(s->copyctx?0xFFFFFF0000000000ull:0);
    bm_tabs_init(s);""")
s = rep(s, r"""            if(ext>=1){ if(len<14) return 1; cfg9=data[8]; mb=9; }
            if(ext>=2){ if(len<15) return 1; cfg10=data[9]; mb=10; } }""",
r"""            if(ext>=1){ if(len<14) return 1; cfg9=data[8]; mb=9; }
            if(ext==2){ if(len<15) return 1; cfg10=data[9]; mb=10; } }""")

# env-forced trial: lite isolation + call-site lite args
s = rep(s, r"""        if(hdr3&&cfg10)*hdr3=32;
        else if(hdr3&&cfg9)*hdr3=31;
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,cfg9,cfg10,mask,0,out_len); }""",
r"""        int lite=getenv("HP_BITMIX_LITE")&&atoi(getenv("HP_BITMIX_LITE"));
        if(hdr3&&lite)*hdr3=33;
        else if(hdr3&&cfg10)*hdr3=32;
        else if(hdr3&&cfg9)*hdr3=31;
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,cfg8,cfg9,lite?0:cfg10,
                                 mask,0,out_len,lite); }""")
s = rep(s, r"""                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],mask,
                                     use3?(best&&(!host_limit||
                                           best_len<host_limit)?best_len
                                           :host_limit):0,&len);""",
r"""                                     tr[t][6],tr[t][7],tr[t][8],tr[t][9],mask,
                                     use3?(best&&(!host_limit||
                                           best_len<host_limit)?best_len
                                           :host_limit):0,&len,0);""")

# lite trial set + encoder (appended before bitmix_encode2)
s = rep(s, r"""static uint8_t *bitmix_encode2(uint32_t*px,int w,int h,size_t*out_len,int*hdr3){""",
r"""/* work-bitmixlite trials (hdr33): id + lit, mask15, copyctx9.
   mode 0 = id only; mode 2 = id, then lit exact-abort vs
   min(limit,id_len) only when id result is 0.03..0.30 B/px
   (lit wins screenshot/flat-art class, loses logos/cathedral
   where id is already tiny or dominant). Returns payload or
   NULL when aborted/losing; *out_len set on success. */
static uint8_t *bitmix_encode_lite(uint32_t*px,int w,int h,
                                   size_t limit,size_t*out_len,
                                   int mode){
    static const int tr_id[10]={13,15,255,64,73,66,42,233,241,0};
    static const int tr_lit[10]={1,15,255,0,9,0,36,233,96,0};
    const unsigned mask=0x800f70fdu;
    size_t len=0;
    uint8_t *best=bitmix_encode_cfg(px,w,h,tr_id[0],tr_id[1],
        tr_id[2],tr_id[3],tr_id[4],tr_id[5],tr_id[6],tr_id[7],
        tr_id[8],0,mask,limit,&len,1);
    size_t best_len=best?len:0;
    fprintf(stderr,"cand bitmixlite id size=%zu\n",best?len+9:0);
    size_t n=(size_t)w*h;
    if(mode==2&&(!best||(best_len*100>=n*3&&best_len*10<=n*3))){
        size_t lim=best?(limit&&limit<best_len?limit:best_len):limit;
        size_t len2=0;
        uint8_t *p=bitmix_encode_cfg(px,w,h,tr_lit[0],tr_lit[1],
            tr_lit[2],tr_lit[3],tr_lit[4],tr_lit[5],tr_lit[6],
            tr_lit[7],tr_lit[8],0,mask,lim,&len2,1);
        fprintf(stderr,"cand bitmixlite lit size=%zu\n",p?len2+9:0);
        if(p&&(!best||len2<best_len)){ free(best); best=p; best_len=len2; }
        else free(p);
    }
    if(!best) return NULL;
    *out_len=best_len;
    return best;
}
static uint8_t *bitmix_encode2(uint32_t*px,int w,int h,size_t*out_len,int*hdr3){""")
save("bitmix.inc.c", s)

# ================= holopress6.c =================
s = load("holopress6.merge11.c")
s = rep(s, r"""            if(getenv("HP_BITMIX")&&atoi(getenv("HP_BITMIX"))&&g_tier==0){""",
r"""            if(getenv("HP_BITMIXLITE")&&atoi(getenv("HP_BITMIXLITE"))
               &&g_tier==1){
                /* bitmixlite (hdr33): fast tier only, one/two lite
                   trials, exact abort vs incumbent, min-selection
                   => never-worse vs merge11-fast. Gate: incumbent
                   <=0.55 B/px, >=1024 B, n<=6MP, not alpha2. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=cur_best*20<=n*11&&cur_best>=1024
                       &&n<=6000000&&cand_hdr3!=20;
                int mode=(cur_best*100<n*3||cur_best*20>n*7)?0:2;
                fprintf(stderr,"cand bitmixlite gate cur=%zu go=%d "
                        "mode=%d\n",cur_best+9,go,mode);
                if(go){
                    size_t len=0;
                    uint8_t *p=bitmix_encode_lite(px,w,h,cur_best,
                                                  &len,mode);
                    fprintf(stderr,"cand bitmixlite size=%zu\n",
                            p?len+9:0);
                    hp_prof("cand-bitmixlite");
                    if(p&&(!cand||len<cand_len)){
                        free(cand); cand=p; cand_len=len;
                        cand_hdr3=33; cand_hdr8=1;
                        cand_name="bitmixlite";
                    } else free(p);
                }
            }
            if(getenv("HP_BITMIX")&&atoi(getenv("HP_BITMIX"))&&g_tier==0){""")
# decode dispatch hdr33
s = rep(s, r"""        if(hdr[3]>32){ fprintf(stderr,"unknown hdr3 %d\n",hdr[3]);""",
r"""        if(hdr[3]>33){ fprintf(stderr,"unknown hdr3 %d\n",hdr[3]);""")
save("holopress6.c", s)

# ================= harness.c =================
s = load("harness.merge11.c")
s = rep(s, "    if(n<9||(in[3]!=28&&(in[3]<30||in[3]>32))) return 1;",
        "    if(n<9||(in[3]!=28&&(in[3]<30||in[3]>33))) return 1;")
save("harness.c", s)
print("all patched")
