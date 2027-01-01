#!/usr/bin/env python3
"""Pixbit CPU trim (work-pixbit2) on merge8 candidate.

Transforms pixbit.inc.c (size-neutral hot-loop/state-init opts; encoded
bytes for a given cfg/mask are identical to merge8) and the pixbit
tournament block in holopress6.c (env-gated HP_PIXBIT2=1: cfg subset
fast {51} / archive {51,50,249} + exact early-abort of a trial whose
emitted bytes already reach the current best payload length).
Every hunk asserted exactly once; atomic writes.
Creator: Joshua Garrett Watts / Holowatts. Clean-room; no external code.
"""
import os

def patch(path, hunks):
    s = open(path).read()
    for old, new in hunks:
        assert s.count(old) == 1, (path, old[:90], s.count(old))
        s = s.replace(old, new)
    tmp = path + ".tmp"
    open(tmp, "w").write(s)
    os.replace(tmp, path)
    print("patched", path, len(hunks), "hunks")

PB = []
def h(old, new): PB.append((old, new))

# --- PbTab: store q = p-8192 in int16, calloc-zero == p 8192 ---
h("typedef struct { uint16_t *p; uint8_t *n; } PbTab;",
  "typedef struct { int16_t *p; uint8_t *n; } PbTab; /* p stores q=p14-8192; calloc 0 == p14 8192 */")
h("typedef struct { uint64_t key; uint32_t val; uint32_t pos; } PbSEnt;",
  "typedef struct { uint64_t key; uint32_t val; uint32_t posp1; } PbSEnt; /* posp1=0 empty (calloc), else pos+1 */")
h("""    PbTab tab[PB_NM]; PbTab apm;""",
  """    PbTab tab[PB_NM]; PbTab apm;
    int16_t *tabp[PB_NM]; uint8_t *tabn[PB_NM];
    PbSEnt *smap_slot[6]; uint64_t smap_key[6];
    int candbits[4]; uint32_t h19, h21;
    size_t abort_thresh; int abort_hdrlen;""")

# --- full stretch/squash tables, built once from the exact formulas ---
h("""static inline int pb_stretch(int p14){
    int i=p14>>4; if(i>1023)i=1023; int f=p14&15;
    return pb_stretch_tab[i]+((pb_stretch_tab[i+1]-pb_stretch_tab[i])*f>>4); }
static inline int pb_squash(int logit){
    int x=(logit>>2)+512; if(x<0)x=0; if(x>1023)x=1023; int f=logit&3;
    return pb_squash_tab[x]+(((int)pb_squash_tab[x+1]-pb_squash_tab[x])*f>>2); }""",
  """static int pb_stretch_slow(int p14){
    int i=p14>>4; if(i>1023)i=1023; int f=p14&15;
    return pb_stretch_tab[i]+((pb_stretch_tab[i+1]-pb_stretch_tab[i])*f>>4); }
static int pb_squash_slow(int logit){
    int x=(logit>>2)+512; if(x<0)x=0; if(x>1023)x=1023; int f=logit&3;
    return pb_squash_tab[x]+(((int)pb_squash_tab[x+1]-pb_squash_tab[x])*f>>2); }
/* work-pixbit2: full tables, exact same values. Squash saturates
   outside [-2048,2048] (slow: x clamped, tab ends flat), so clamping
   the index is exact. Built once; pixbit encode/decode are called
   sequentially (tournament / decode dispatch), never concurrently. */
static int16_t pb_stretch_full[16384];
static int16_t pb_squash_full[4097];
static int pb_tables_built=0;
static void pb_build_tables(void){
    if(pb_tables_built) return;
    for(int i=0;i<16384;i++) pb_stretch_full[i]=(int16_t)pb_stretch_slow(i);
    for(int i=0;i<4097;i++) pb_squash_full[i]=(int16_t)pb_squash_slow(i-2048);
    pb_tables_built=1; }
static inline int pb_squash(int logit){
    int x=logit+2048; if(x<0)x=0; if(x>4096)x=4096;
    return pb_squash_full[x]; }""")

# --- tab init / update on q representation ---
h("""static void pb_tab_init(PbTab*t,int size){
    t->p=malloc(sizeof(uint16_t)*(size_t)size);
    t->n=calloc((size_t)size,1);
    for(int i=0;i<size;i++)t->p[i]=8192; }
static inline void pb_tab_upd(PbTab*t,int idx,int bit){
    int s=3; uint8_t n=t->n[idx];
    if(n>=8)s++; if(n>=32)s++; if(n>=128)s++;
    int diff=(bit<<14)-(int)t->p[idx];
    int d=diff>=0?(diff+(1<<(s-1)))>>s:-((-diff+(1<<(s-1)))>>s);
    int p=(int)t->p[idx]+d; if(p<2)p=2; if(p>16382)p=16382;
    t->p[idx]=(uint16_t)p; if(n<255)t->n[idx]=n+1; }""",
  """static void pb_tab_init(PbTab*t,int size){
    t->p=calloc((size_t)size,sizeof(int16_t)); /* q=0 == p14 8192 */
    t->n=calloc((size_t)size,1); }
static inline void pb_upd_ptr(int16_t*pq,uint8_t*nn,int idx,int bit){
    uint8_t n=nn[idx];
    int s=3+(n>=8)+(n>=32)+(n>=128);
    int p=(int)pq[idx]+8192;
    int diff=(bit<<14)-p;
    /* round-half-away-from-zero /2^s, exact vs merge8 formula */
    int d=(diff+(1<<(s-1))-(diff<0))>>s;
    p+=d; if(p<2)p=2; if(p>16382)p=16382;
    pq[idx]=(int16_t)(p-8192); if(n<255)nn[idx]=n+1; }
static inline void pb_tab_upd(PbTab*t,int idx,int bit){
    pb_upd_ptr(t->p,t->n,idx,bit); }""")

# --- state init: build tables, apm q, smap calloc, tab pointers ---
h("""static int pb_state_init(PbState*s,int w){
    memset(s,0,sizeof(*s));
    for(int m=0;m<PB_NM;m++) pb_tab_init(&s->tab[m],pb_sizes[m]);
    pb_tab_init(&s->apm,PB_NWCTX*33);
    for(int i=0;i<PB_NWCTX;i++){
        for(int j=0;j<33;j++) s->apm.p[i*33+j]=(uint16_t)pb_squash((j-16)*128);
        for(int m=0;m<PB_NM;m++) s->wgt[i][m]=(m==2||m==5)?48:24; }
    for(int m=0;m<6;m++){
        s->smap[m]=malloc(sizeof(PbSEnt)<<(pb_smap_bits[m]));
        memset(s->smap[m],0xFF,sizeof(PbSEnt)<<(pb_smap_bits[m])); }""",
  """static int pb_state_init(PbState*s,int w){
    memset(s,0,sizeof(*s));
    pb_build_tables();
    for(int m=0;m<PB_NM;m++){ pb_tab_init(&s->tab[m],pb_sizes[m]);
        s->tabp[m]=s->tab[m].p; s->tabn[m]=s->tab[m].n; }
    pb_tab_init(&s->apm,PB_NWCTX*33);
    for(int i=0;i<PB_NWCTX;i++){
        for(int j=0;j<33;j++) s->apm.p[i*33+j]=(int16_t)(pb_squash((j-16)*128)-8192);
        for(int m=0;m<PB_NM;m++) s->wgt[i][m]=(m==2||m==5)?48:24; }
    for(int m=0;m<6;m++)
        s->smap[m]=calloc((size_t)1<<pb_smap_bits[m],sizeof(PbSEnt));""")

# --- smap: cache slot+key from get, put reuses (no rehash) ---
h("""static inline uint32_t pb_smap_get(PbState*s,int m,uint64_t key,int*hit){
    uint32_t h=pb_hash32((uint32_t)key^(uint32_t)(key>>32)*0x85EBCA6Bu);
    PbSEnt*e=&s->smap[m][h&((1u<<pb_smap_bits[m])-1)];
    *hit=(e->key==key); s->smap_pos[m]=e->pos; return e->val; }
static inline void pb_smap_put(PbState*s,int m,uint64_t key,uint32_t val,uint32_t pos){
    uint32_t h=pb_hash32((uint32_t)key^(uint32_t)(key>>32)*0x85EBCA6Bu);
    PbSEnt*e=&s->smap[m][h&((1u<<pb_smap_bits[m])-1)];
    e->key=key; e->val=val; e->pos=pos; }""",
  """static inline uint32_t pb_smap_get(PbState*s,int m,uint64_t key,int*hit){
    uint32_t h=pb_hash32((uint32_t)key^(uint32_t)(key>>32)*0x85EBCA6Bu);
    PbSEnt*e=&s->smap[m][h&((1u<<pb_smap_bits[m])-1)];
    s->smap_slot[m]=e; s->smap_key[m]=key;
    /* key stored inverted: calloc-empty reads as merge8's 0xFF init
       (key/val/pos all-ones, incl. hit when key==~0ULL); occupied
       collision returns stale val/pos exactly as merge8. */
    *hit=(e->key==~key);
    if(!e->posp1){ s->smap_pos[m]=0xFFFFFFFFu; return 0xFFFFFFFFu; }
    s->smap_pos[m]=e->posp1-1; return e->val; }
static inline void pb_smap_put_cached(PbState*s,int m,uint32_t val,uint32_t pos){
    PbSEnt*e=s->smap_slot[m];
    e->key=~s->smap_key[m]; e->val=val; e->posp1=pos+1; }""")

# --- pb_vals4: all 4 channel values, channels extracted once ---
h("""static uint32_t pb_px_from_vals(PbState*s,int v[4]){""",
  """static void pb_vals4(PbState*s,uint32_t px,int v[4]){
    int r=px&255,g=(px>>8)&255,b=(px>>16)&255; v[0]=(int)(px>>24);
    if(s->litres){
        if(s->mode==1){ v[1]=g; v[2]=r-g; v[3]=b-g; }
        else if(s->mode==2){ int co=r-b,t=b+(co>>1),cg=g-t;
            v[1]=t+(cg>>1); v[2]=co; v[3]=cg; }
        else { v[1]=g; v[2]=r; v[3]=b; }
    } else {
        if(s->mode==1){ v[1]=g; v[2]=r^g; v[3]=b^g; }
        else if(s->mode==2){ v[1]=g; v[2]=(r-g)&255; v[3]=(b-g)&255; }
        else { v[1]=g; v[2]=r; v[3]=b; }
    } }
static uint32_t pb_px_from_vals(PbState*s,int v[4]){""")

# --- pb_bit idx: precomputed candbits / h19 / h21 ---
h("""    idx[9]=(stage<<6)|(s->hit[0]<<5)|(cAb<<4)|(wb<<3)|(nb<<2)|
           ((s->cand[0]==s->cW)<<1)|(s->cand[0]==s->cN);
    idx[10]=(stage<<6)|(s->hit[1]<<5)|(cBb<<4)|(wb<<3)|(nb<<2)|
            ((s->cand[1]==s->cW)<<1)|(s->cand[1]==s->cN);
    idx[11]=(stage<<6)|(s->hit[2]<<5)|(cCb<<4)|(wb<<3)|(nb<<2)|
            ((s->cand[2]==s->cW)<<1)|(s->cand[2]==s->cN);""",
  """    idx[9]=(stage<<6)|(s->hit[0]<<5)|(cAb<<4)|(wb<<3)|(nb<<2)|s->candbits[0];
    idx[10]=(stage<<6)|(s->hit[1]<<5)|(cBb<<4)|(wb<<3)|(nb<<2)|s->candbits[1];
    idx[11]=(stage<<6)|(s->hit[2]<<5)|(cCb<<4)|(wb<<3)|(nb<<2)|s->candbits[2];""")
h("""    idx[14]=(stage<<7)|(cDb<<6)|(s->hit[3]<<5)|(wb<<4)|(nb<<3)|
            ((s->cand[3]==s->cN)<<2)|((s->cand[3]==s->cW)<<1)|pb;""",
  """    idx[14]=(stage<<7)|(cDb<<6)|(s->hit[3]<<5)|(wb<<4)|(nb<<3)|
            s->candbits[3]|pb;""")
h("""    idx[19]=(int)(((pb_hash32(s->cW^s->cNE*3u)^(uint32_t)(stage<<8)^
                    (uint32_t)(s->runbk<<4)^(uint32_t)node)
                   *0x9E3779B1u)>>(32-18));""",
  """    idx[19]=(int)(((s->h19^(uint32_t)(stage<<8)^
                    (uint32_t)(s->runbk<<4)^(uint32_t)node)
                   *0x9E3779B1u)>>(32-18));""")
h("""    idx[21]=(int)(((pb_hash32(s->cN^s->cNN*3u^s->cW*5u)^(uint32_t)(stage<<8)^
                    (uint32_t)(s->lrunbk<<4))*0x9E3779B1u)>>(32-18));""",
  """    idx[21]=(int)(((s->h21^(uint32_t)(stage<<8)^
                    (uint32_t)(s->lrunbk<<4))*0x9E3779B1u)>>(32-18));""")

# --- pb_bit mix/update: full stretch table, fused update loop ---
h("""    int logits[PB_NM]; long sum=0;
    int16_t *W=s->wgt[stage];
    for(int m=0;m<PB_NM;m++){
        if(!(s->mask&(1u<<m))){ logits[m]=0; continue; }
        logits[m]=pb_stretch(s->tab[m].p[idx[m]]);
        sum+=(long)W[m]*logits[m]; }""",
  """    int logits[PB_NM]; long sum=0;
    int16_t *W=s->wgt[stage];
    unsigned mask=s->mask;
    for(int m=0;m<PB_NM;m++){
        if(!(mask&(1u<<m))){ logits[m]=0; continue; }
        logits[m]=pb_stretch_full[s->tabp[m][idx[m]]+8192];
        sum+=(long)W[m]*logits[m]; }""")
h("    int p0=s->apm.p[apidx],p1=s->apm.p[apidx+1];",
  "    int p0=s->apm.p[apidx]+8192,p1=s->apm.p[apidx+1]+8192;")
h("""    for(int m=0;m<PB_NM;m++)
        if(s->mask&(1u<<m)) pb_tab_upd(&s->tab[m],idx[m],*bit);
    pb_tab_upd(&s->apm,apidx,*bit);
    pb_tab_upd(&s->apm,apidx+1,*bit);
    int err=((*bit)<<14)-pmix;
    for(int m=0;m<PB_NM;m++){
        if(!(s->mask&(1u<<m))) continue;
        int dw=(int)(((long)err*logits[m])>>18);
        int nw=W[m]+dw; if(nw>1024)nw=1024; if(nw<-512)nw=-512;
        W[m]=(int16_t)nw; }""",
  """    int err=((*bit)<<14)-pmix;
    for(int m=0;m<PB_NM;m++){
        if(!(mask&(1u<<m))) continue;
        pb_upd_ptr(s->tabp[m],s->tabn[m],idx[m],*bit);
        int dw=(int)(((long)err*logits[m])>>18);
        int nw=W[m]+dw; if(nw>1024)nw=1024; if(nw<-512)nw=-512;
        W[m]=(int16_t)nw; }
    pb_tab_upd(&s->apm,apidx,*bit);
    pb_tab_upd(&s->apm,apidx+1,*bit);""")

# --- pb_walk: abort check ---
h("""        for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;""",
  """        for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            /* exact early-abort (encode only): emitted bytes are a
               lower bound on final payload; at/over thresh this
               trial can never be chosen, so stopping preserves
               the tournament result exactly. */
            if(s->enc&&s->abort_thresh&&((i&0x3FFF)==0)&&
               (size_t)s->abort_hdrlen+s->enc->out_len>=s->abort_thresh)
                return 2;""")

# --- pb_walk: shared hashes / candbits ---
h("""            s->cand[0]=pb_smap_get(s,0,((uint64_t)s->cW<<32)|s->cN,&s->hit[0]);
            s->cand[1]=pb_smap_get(s,1,pb_hash32(s->cW^s->cN*3u^s->cNW*5u^s->cNE*7u)|
                ((uint64_t)pb_hash32(s->cW+s->cN+s->cNW+s->cNE)<<32),&s->hit[1]);""",
  """            uint32_t hexpr=s->cW^s->cN*3u^s->cNW*5u^s->cNE*7u;
            uint32_t hhexpr=pb_hash32(hexpr);
            s->cand[0]=pb_smap_get(s,0,((uint64_t)s->cW<<32)|s->cN,&s->hit[0]);
            s->cand[1]=pb_smap_get(s,1,hhexpr|
                ((uint64_t)pb_hash32(s->cW+s->cN+s->cNW+s->cNE)<<32),&s->hit[1]);""")
h("""            s->hbase[3]=pb_hash32(s->cW^s->cN*3u^s->cNW*5u^s->cNE*7u);
            s->hbase[4]=pb_hash32(s->cWW^s->cNN*3u^s->cW*5u^s->cN*7u);
            s->hbase[5]=pb_hash32(s->cW);""",
  """            s->hbase[3]=hhexpr;
            s->hbase[4]=pb_hash32(s->cWW^s->cNN*3u^s->cW*5u^s->cN*7u);
            s->hbase[5]=s->hbase[1];
            s->h19=pb_hash32(s->cW^s->cNE*3u);
            s->h21=pb_hash32(s->cN^s->cNN*3u^s->cW*5u);
            for(int k=0;k<3;k++)
                s->candbits[k]=((s->cand[k]==s->cW)<<1)|(s->cand[k]==s->cN);
            s->candbits[3]=((s->cand[3]==s->cN)<<2)|((s->cand[3]==s->cW)<<1);""")

# --- dup check early break ---
h("""                int dup=0;
                for(int k=0;k<ci;k++)
                    if(chit[k]&&cands[k]==cands[ci]) dup=1;""",
  """                int dup=0;
                for(int k=0;k<ci;k++)
                    if(chit[k]&&cands[k]==cands[ci]){ dup=1; break; }""")

# --- literal litres: vals4 arrays + hoisted booleans ---
h("""                if(s->litres){
                    int prevres=0;
                    for(int ch=0;ch<4;ch++){
                        if(s->constch[ch]){ vals[ch]=s->constval[ch];
                            prevres=0; continue; }
                        int wv=pb_sval(s,s->cW,ch),nv=pb_sval(s,s->cN,ch),
                            nwv=pb_sval(s,s->cNW,ch),nev=pb_sval(s,s->cNE,ch);
                        int pred=pb_med3(wv,nv,nwv);""",
  """                if(s->litres){
                    int prevres=0;
                    int Wv[4],Nv[4],NWv[4],NEv[4],Cv[4][4];
                    pb_vals4(s,s->cW,Wv); pb_vals4(s,s->cN,Nv);
                    pb_vals4(s,s->cNW,NWv); pb_vals4(s,s->cNE,NEv);
                    for(int k=0;k<4;k++) pb_vals4(s,s->cand[k],Cv[k]);
                    for(int ch=0;ch<4;ch++){
                        if(s->constch[ch]){ vals[ch]=s->constval[ch];
                            prevres=0; continue; }
                        int wv=Wv[ch],nv=Nv[ch],nwv=NWv[ch],nev=NEv[ch];
                        int pred=pb_med3(wv,nv,nwv);
                        int bw=wv>pred,bn=nv>pred,bnw=nwv>pred,bne=nev>pred,
                            bpw=pred==wv,bc0=Cv[0][ch]>pred,bc1=Cv[1][ch]>pred,
                            bc2=Cv[2][ch]>pred,bc3=Cv[3][ch]>pred;""")
# encode litres pb_bit args
h("""                                pb_bit(s,64+ch*16+sg,&b,node,(prevres+256)&255,
                                    wv>pred,nv>pred,nwv>pred,nev>pred,
                                    pred==wv,pb_sval(s,s->cand[0],ch)>pred,
                                    pb_sval(s,s->cand[1],ch)>pred,
                                    pb_sval(s,s->cand[2],ch)>pred,
                                    pb_sval(s,s->cand[3],ch)>pred);""",
  """                                pb_bit(s,64+ch*16+sg,&b,node,(prevres+256)&255,
                                    bw,bn,bnw,bne,bpw,bc0,bc1,bc2,bc3);""")
# decode litres: three identical arg blocks -> replace via count-aware
# handling below (special-cased in main)

# --- literal raw: vals4 arrays + hoisted candidate channel values ---
h("""                    int prevchv=0;
                    for(int ch=0;ch<4;ch++){
                        if(s->constch[ch]){ vals[ch]=s->constval[ch];
                            prevchv=0; continue; }
                        int wv=pb_chval(s,s->cW,ch),nv=pb_chval(s,s->cN,ch),
                            nwv=pb_chval(s,s->cNW,ch),nev=pb_chval(s,s->cNE,ch);""",
  """                    int prevchv=0;
                    int Wv[4],Nv[4],NWv[4],NEv[4],Cv[4][4];
                    pb_vals4(s,s->cW,Wv); pb_vals4(s,s->cN,Nv);
                    pb_vals4(s,s->cNW,NWv); pb_vals4(s,s->cNE,NEv);
                    for(int k=0;k<4;k++) pb_vals4(s,s->cand[k],Cv[k]);
                    for(int ch=0;ch<4;ch++){
                        if(s->constch[ch]){ vals[ch]=s->constval[ch];
                            prevchv=0; continue; }
                        int wv=Wv[ch],nv=Nv[ch],nwv=NWv[ch],nev=NEv[ch];
                        int cv0=Cv[0][ch],cv1=Cv[1][ch],cv2=Cv[2][ch],
                            cv3=Cv[3][ch];""")
h("""                            pb_bit(s,32+ch*8+(7-bp),&b,node,prevchv,
                                (wv>>bp)&1,(nv>>bp)&1,(nwv>>bp)&1,
                                (nev>>bp)&1,(pred>>bp)&1,
                                (pb_chval(s,s->cand[0],ch)>>bp)&1,
                                (pb_chval(s,s->cand[1],ch)>>bp)&1,
                                (pb_chval(s,s->cand[2],ch)>>bp)&1,
                                (pb_chval(s,s->cand[3],ch)>>bp)&1);""",
  """                            pb_bit(s,32+ch*8+(7-bp),&b,node,prevchv,
                                (wv>>bp)&1,(nv>>bp)&1,(nwv>>bp)&1,
                                (nev>>bp)&1,(pred>>bp)&1,
                                (cv0>>bp)&1,(cv1>>bp)&1,
                                (cv2>>bp)&1,(cv3>>bp)&1);""")

# --- MTF memmove skip ---
h("              memmove(s->mtf+1,s->mtf,(size_t)pos*4); s->mtf[0]=cur; }",
  "              if(pos) memmove(s->mtf+1,s->mtf,(size_t)pos*4); s->mtf[0]=cur; }")

# --- resrow via vals4 ---
h("""            if(s->litres){
                for(int ch=0;ch<4;ch++){
                    int pred=pb_med3(pb_sval(s,s->cW,ch),pb_sval(s,s->cN,ch),
                                     pb_sval(s,s->cNW,ch));
                    rcur[x*4+ch]=(int16_t)(pb_sval(s,cur,ch)-pred); }
            }""",
  """            if(s->litres){
                int Uv[4],Wv[4],Nv[4],NWv[4];
                pb_vals4(s,cur,Uv); pb_vals4(s,s->cW,Wv);
                pb_vals4(s,s->cN,Nv); pb_vals4(s,s->cNW,NWv);
                for(int ch=0;ch<4;ch++)
                    rcur[x*4+ch]=(int16_t)(Uv[ch]-pb_med3(Wv[ch],Nv[ch],NWv[ch]));
            }""")

# --- smap puts cached ---
h("""            pb_smap_put(s,0,((uint64_t)s->cW<<32)|s->cN,cur,(uint32_t)i);
            pb_smap_put(s,1,pb_hash32(s->cW^s->cN*3u^s->cNW*5u^s->cNE*7u)|
                ((uint64_t)pb_hash32(s->cW+s->cN+s->cNW+s->cNE)<<32),
                cur,(uint32_t)i);
            pb_smap_put(s,2,s->cW,cur,(uint32_t)i);
            pb_smap_put(s,3,s->cN,cur,(uint32_t)i);
            pb_smap_put(s,4,((uint64_t)s->cW<<32)|s->cNW,cur,(uint32_t)i);
            pb_smap_put(s,5,((uint64_t)s->cN<<32)|s->cNE,cur,(uint32_t)i);""",
  """            for(int m=0;m<6;m++) pb_smap_put_cached(s,m,cur,(uint32_t)i);""")

# --- encode_cfg: thresh param, const-scan early exit, no px copy ---
h("""static uint8_t *pixbit_encode_cfg(uint32_t*px,int w,int h,int cfg,
                                  unsigned mask,size_t*out_len){""",
  """static uint8_t *pixbit_encode_cfg(uint32_t*px,int w,int h,int cfg,
                                  unsigned mask,size_t thresh,
                                  size_t*out_len){""")
h("""    for(size_t i=1;i<n;i++)for(int c=0;c<4;c++)
        if(pb_val(s,px[i],c)!=s->constval[c]) s->constch[c]=0;
    Enc enc; memset(&enc,0,sizeof(enc));
    enc.range=0xFFFFFFFFu; enc.cache=0; enc.cache_len=1;
    s->enc=&enc;
    uint32_t *copy=malloc(n*4); memcpy(copy,px,n*4);
    int rc=pb_walk(s,copy,w,h); free(copy);""",
  """    for(size_t i=1;i<n;i++){
        for(int c=0;c<4;c++)
            if(s->constch[c]&&pb_val(s,px[i],c)!=s->constval[c])
                s->constch[c]=0;
        if((i&0x3FF)==0&&!s->constch[0]&&!s->constch[1]&&
           !s->constch[2]&&!s->constch[3]) break; }
    int nconst0=0; for(int c=0;c<4;c++) nconst0+=s->constch[c];
    s->abort_thresh=thresh; s->abort_hdrlen=5+nconst0*2;
    Enc enc; memset(&enc,0,sizeof(enc));
    enc.range=0xFFFFFFFFu; enc.cache=0; enc.cache_len=1;
    s->enc=&enc;
    /* encode walk writes px[i]=cur with cur==px[i] always (candidate
       hit implies equality), so no defensive copy is needed. */
    int rc=pb_walk(s,px,w,h);
    if(rc==2){ *out_len=0; free(enc.out); pb_state_free(s); free(s);
        return NULL; }""")

TOURN_OLD = """                if(go){
                    static const int cfgs_arch[5]={51,49,50,48,249};
                    static const int cfgs_fast[2]={51,49};
                    const int *cfgs=g_tier==0?cfgs_arch:cfgs_fast;
                    int ncfg=g_tier==0?5:2, single=-1;
                    if(getenv("HP_PIXBIT_CFG")){
                        single=atoi(getenv("HP_PIXBIT_CFG"));
                        cfgs=&single; ncfg=1; }
                    unsigned mask=getenv("HP_PIXBIT_MASK")?
                        (unsigned)strtoul(getenv("HP_PIXBIT_MASK"),0,0)
                        :0x3FFFFFu;
                    for(int ci2=0;ci2<ncfg;ci2++){
                        size_t len=0;
                        uint8_t *p=pixbit_encode_cfg(px,w,h,cfgs[ci2],
                                                     mask,&len);
                        fprintf(stderr,"cand pixbit cfg%d size=%zu\\n",
                                cfgs[ci2],p?len+9:0);
                        if(p&&(!cand||len<cand_len||getenv("HP_PIXBIT_ONLY"))){
                            free(cand); cand=p; cand_len=len;
                            cand_hdr3=25; cand_hdr8=1;
                            cand_name="pixbit";
                        } else free(p);
                    }
                    hp_prof("cand-pixbit");
                }"""
TOURN_NEW = """                if(go){
                    /* work-pixbit2 (HP_PIXBIT2=1): cfg subset from
                       merge8 logs (fast cfg51 won/tied every gated
                       row, cfg49 never strictly; archive winners
                       only 51/50/249, 49/48 never strictly) + exact
                       early-abort at cur_best. HP_PIXBIT2_SUBSET=0 /
                       HP_PIXBIT2_ABORT=0 ablate each piece.
                       HP_PIXBIT_CFG/FORCE/ONLY keep merge8 full-set,
                       no-abort probing behavior. */
                    static const int cfgs_arch[5]={51,49,50,48,249};
                    static const int cfgs_fast[2]={51,49};
                    static const int cfgs_arch2[3]={51,50,249};
                    static const int cfgs_fast2[1]={51};
                    int pb2=getenv("HP_PIXBIT2")&&atoi(getenv("HP_PIXBIT2"));
                    int probing=getenv("HP_PIXBIT_CFG")||
                        getenv("HP_PIXBIT_FORCE")||getenv("HP_PIXBIT_ONLY");
                    int subset=pb2&&!probing&&
                        !(getenv("HP_PIXBIT2_SUBSET")&&
                          !atoi(getenv("HP_PIXBIT2_SUBSET")));
                    const int *cfgs=subset?(g_tier==0?cfgs_arch2:cfgs_fast2)
                                          :(g_tier==0?cfgs_arch:cfgs_fast);
                    int ncfg=subset?(g_tier==0?3:1):(g_tier==0?5:2);
                    int single=-1;
                    if(getenv("HP_PIXBIT_CFG")){
                        single=atoi(getenv("HP_PIXBIT_CFG"));
                        cfgs=&single; ncfg=1; }
                    unsigned mask=getenv("HP_PIXBIT_MASK")?
                        (unsigned)strtoul(getenv("HP_PIXBIT_MASK"),0,0)
                        :0x3FFFFFu;
                    size_t thresh=(pb2&&!probing&&
                        !(getenv("HP_PIXBIT2_ABORT")&&
                          !atoi(getenv("HP_PIXBIT2_ABORT"))))
                        ?cur_best:0;
                    for(int ci2=0;ci2<ncfg;ci2++){
                        size_t len=0;
                        uint8_t *p=pixbit_encode_cfg(px,w,h,cfgs[ci2],
                                                     mask,thresh,&len);
                        fprintf(stderr,"cand pixbit cfg%d size=%zu%s\\n",
                                cfgs[ci2],p?len+9:0,
                                (!p&&thresh)?" abort":"");
                        if(p&&(!cand||len<cand_len||getenv("HP_PIXBIT_ONLY"))){
                            free(cand); cand=p; cand_len=len;
                            cand_hdr3=25; cand_hdr8=1;
                            cand_name="pixbit";
                        } else free(p);
                        if(p&&thresh&&len<thresh) thresh=len;
                    }
                    hp_prof("cand-pixbit");
                }"""

def main():
    patch("pixbit.inc.c", PB)
    # decode-litres arg blocks: 4 sites, same tokens, varying indent
    import re
    s = open("pixbit.inc.c").read()
    pat = re.compile(
        r"wv>pred,nv>pred,nwv>pred,nev>pred,(?:\n\s*)?pred==wv,(?:\n\s*)?"
        r"pb_sval\(s,s->cand\[0\],ch\)>pred,\n\s*"
        r"pb_sval\(s,s->cand\[1\],ch\)>pred,\n\s*"
        r"pb_sval\(s,s->cand\[2\],ch\)>pred,\n\s*"
        r"pb_sval\(s,s->cand\[3\],ch\)>pred\);")
    s, cnt = pat.subn("bw,bn,bnw,bne,bpw,bc0,bc1,bc2,bc3);", s)
    assert cnt == 4, cnt
    assert "pb_sval(s,s->cand" not in s
    tmp = "pixbit.inc.c.tmp"; open(tmp, "w").write(s); os.replace(tmp, "pixbit.inc.c")
    print("patched pixbit.inc.c decode-litres x4")
    patch("holopress6.c", [(TOURN_OLD, TOURN_NEW)])

if __name__ == "__main__":
    main()
