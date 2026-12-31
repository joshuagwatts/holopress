#!/usr/bin/env python3
"""Per-tile-channel cascade benefit gate (work-tilegate).
Merge4 chain step 4b: after patch_oracle.py, patches CURRENT
cascade.inc.c + holopress6.c; renumbered hdr[3]=14 -> 16
(hdr[8]=32, 12B payload header). Union core: off-tile check in
enc_sample2/dec_sample2 (tg_flags NULL for plain/cascgctx/jcasc
states, so those paths are untouched); tg cfg carries gctx=0,
xfsplit=0 (guarded in tilegate_encode_cfg).
12B header [8B CascCfg, tile, update, 0,0] + arithmetic stream
starting with per-tile-channel on/off flags (ch,ty,tx order,
context ch+left+top flag, adapt4), then host stream unchanged
except off tile-channels code residual only (no esc bits, no
find; sets frozen unless update=1).
Encoder decision: sampled scout simulation of cascade sets/esc/
tree probs + cheaper-of vs predictor residual-cost estimate,
per tile-channel delta/sample > threshold => on.
Env: HP_TILEGATE=1 enable candidate, HP_TG_REPLACE=1 replace
plain cascade trial, HP_TG_TILE=32|64|128 (64), HP_TG_STRIDE=
1|2|4 (2), HP_TG_THRESH=milli-bits/sample (0),
HP_TG_THRESH_CH=a,b,c,d, HP_TG_UPDATE=0|1, HP_TG_RESCALE=pct,
HP_TG_RESOFF=q8 bits."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(BASE, "cascade.inc.c")).read()
def rep(old, new):
    global src
    assert src.count(old) == 1, "cascade: " + old[:90]
    src = src.replace(old, new)

# CascState gains tilegate fields
rep("""    int setmax,ncls,escP;
    long samp[4], hitE[4], hitC[4], escp[4];
} CascState;""",
"""    int setmax,ncls,escP;
    long samp[4], hitE[4], hitC[4], escp[4];
    uint8_t *tg_flags; int tg_tile,tg_tw,tg_th,tg_update,tg_any_on[4];
} CascState;
static void tg_set_flags(CascState*s,uint8_t*flags,int tile,int tw,int th,
                         int update){
    s->tg_flags=flags; s->tg_tile=tile; s->tg_tw=tw; s->tg_th=th;
    s->tg_update=update;
    for(int ch=0;ch<4;ch++){ s->tg_any_on[ch]=0;
        for(int j=0;j<tw*th;j++)
            if(flags[(size_t)ch*tw*th+j]){ s->tg_any_on[ch]=1; break; } }
}
static int tg_on(CascState*s,int ch,int x,int y){
    if(!s->tg_flags) return 1;
    return s->tg_flags[((size_t)ch*s->tg_th+y/s->tg_tile)*s->tg_tw
                        +x/s->tg_tile];
}""")
rep("""    free(s);
}
static int casc_cfg_valid""",
"""    free(s->tg_flags);
    free(s);
}
static int casc_cfg_valid""")

# enc/dec sample: on parameter

# off-tile set/prob update helper (update modes 0..4)
rep("""/* cheaper-of decision shared by encode + stats simulation */""",
"""static void tg_shadow_bit(uint16_t*prob,int bit,const CascCfg*c){
    *prob+=(int)(((bit<<12)-*prob)>>c->casc_adapt);
    int lo=(c->warm&2)?1:16, hi=(c->warm&2)?4095:4080;
    if(*prob<lo)*prob=(uint16_t)lo; if(*prob>hi)*prob=(uint16_t)hi;
}
static void tg_shadow_exp(uint16_t*P,int idx,const CascCfg*c){
    int m=idx+1,exp=0; while((1<<(exp+1))<=m)exp++;
    for(int i=0;i<exp;i++)tg_shadow_bit(&P[i<10?i:10],1,c);
    tg_shadow_bit(&P[exp<10?exp:10],0,c);
    for(int i=exp-1;i>=0;i--)tg_shadow_bit(&P[12+(i<11?i:11)],(m>>i)&1,c);
}
static void tg_off_update(CascState*s,const CascCfg*c,int ch,int cur[4],
                          int gb,int val,int esc_prop){
    int mode=s->tg_update; if(!mode||!s->tg_any_on[ch]) return;
    int clsE=casc_cls(c,0,ch,cur,gb,1), clsC=casc_cls(c,1,ch,cur,gb,1);
    int eE=clsE>=0?clsE*s->escP+esc_prop:-1;
    int eC=clsC>=0?clsC*s->escP+esc_prop:-1;
    if(mode>=4){
        int idxE=clsE>=0?casc_find(s,0,clsE,val):-1;
        int idxC=clsC>=0?casc_find(s,1,clsC,val):-1;
        CascCfg sc=*c; if(mode==7) sc.casc_adapt+=2;
        if(clsE>=0&&s->sz[0][clsE]>0){
            if(mode!=6) tg_shadow_bit(&s->esc[0][eE],idxE>=0,&sc);
            if(mode!=5&&idxE>=0)
                tg_shadow_exp(s->tree[0]+(size_t)eE*24,idxE,&sc);
        }
        if(idxE<0&&clsC>=0&&s->sz[1][clsC]>0){
            if(mode!=6) tg_shadow_bit(&s->esc[1][eC],idxC>=0,&sc);
            if(mode!=5&&idxC>=0)
                tg_shadow_exp(s->tree[1]+(size_t)eC*24,idxC,&sc);
        }
    }
    if(mode!=3) casc_update_one(s,0,clsE,val);
    if(mode!=2) casc_update_one(s,1,clsC,val);
}
/* cheaper-of decision shared by encode + stats simulation */""")

rep("""static int casc_enc_sample2(CascState*s,const CascCfg*c,Enc*ed,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int r,int m,int val,int ch,int cur[4],
                            int gb,int xf,int host_adapt,int esc_prop){""",
"""static int casc_enc_sample2(CascState*s,const CascCfg*c,Enc*ed,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int r,int m,int val,int ch,int cur[4],
                            int gb,int xf,int host_adapt,int esc_prop){
    if(!tg_on(s,ch,g_tg_x,g_tg_y)){
        /* off tile: host residual only. mult>1 (jcasc leaf flag)
           never co-occurs with tg_flags; coded anyway so the
           union core stays stream-consistent if combined. */
        g_adapt_shift=host_adapt;
        enc_residualD2(ed,P,m);
        if(mult>1) enc_bit(ed,flag_prob,!(r%mult));
        s->samp[ch]++; s->escp[ch]++;
        tg_off_update(s,c,ch,cur,gb,val,esc_prop);
        return 0;
    }""")
rep("""static int casc_dec_sample2(CascState*s,const CascCfg*c,Dec*dd,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int off,int pred,int sign,int ch,
                            int cur[4],int gb,int xf,int host_adapt,
                            int esc_prop,int*val_out,int*res_out){
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);""",
"""static int casc_dec_sample2(CascState*s,const CascCfg*c,Dec*dd,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int off,int pred,int sign,int ch,
                            int cur[4],int gb,int xf,int host_adapt,
                            int esc_prop,int*val_out,int*res_out){
    if(!tg_on(s,ch,g_tg_x,g_tg_y)){
        g_adapt_shift=host_adapt;
        /* capped residual: corrupt streams must not run exp away
           (off tiles bypass hit-index validation) */
        int m=0;
        if(dec_bit(dd,&P[0])){
            int exp=0;
            while(dec_bit(dd,&P[1+(exp<10?exp:10)])){
                if(++exp>10) return -1;
            }
            m=1<<exp;
            for(int i=exp-1;i>=0;i--)
                if(dec_bit(dd,&P[12+(i<11?i:11)])) m|=1<<i;
        }
        int q=(m%2==0)?m/2:-(m/2)-1;
        int res=off+q;
        if(mult>1){ int div=dec_bit(dd,flag_prob);
                    res=off+(div?q*mult:q); }
        int val=pred+res*sign;
        if(ch<2?(val<0||val>255):(val<-255||val>255)) return -1;
        tg_off_update(s,c,ch,cur,gb,val,esc_prop);
        *val_out=val; *res_out=res;
        return 0;
    }
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);""")
# decoder x/y globals in both hosts
rep("""            int cur[4]={s.planes[0][i],s.planes[1][i],
                        s.planes[2][i],s.planes[3][i]};
            int gb=casc_gb(s.planes[0],w,x,y,i);
            int val,res;""",
"""            int cur[4]={s.planes[0][i],s.planes[1][i],
                        s.planes[2][i],s.planes[3][i]};
            int gb=casc_gb(s.planes[0],w,x,y,i);
            g_tg_x=x; g_tg_y=y;
            int val,res;""")
rep("""            uint16_t *P=&s.probs[(size_t)ctx*NBIT];
            int val,res;""",
"""            uint16_t *P=&s.probs[(size_t)ctx*NBIT];
            g_tg_x=x; g_tg_y=y;
            int val,res;""")

# ---- scout + flag stream + tg encode/decode wrappers ----
# inserted before payload wrapper; host encode/decode gain tg params
rep("""/* ---- host 0: Mode D+ channel-major ---- */""",
"""/* ---- tilegate scout: sampled cascade simulation ----
   Simulates sets/esc/tree probs and the cheaper-of decision on a
   strided sample; residual cost estimated from median-predictor
   residual magnitude (static table, HP_TG_RESCALE/RESOFF tune).
   Per tile-channel mean delta (Q8 bits/sample) vs threshold. */
static int tg_res_est_q8(int r){
    static int tab[512]; static int init=0;
    if(!init){ init=1;
        double a=hp_env_int("HP_TG_RESA",2200)/1000.0;
        double b=hp_env_int("HP_TG_RESB",1100)/1000.0;
        tab[0]=hp_env_int("HP_TG_RES0",13);
        for(int i=1;i<512;i++) tab[i]=(int)((a+b*log2((double)i))*256+0.5); }
    int a=abs(r); if(a>511)a=511;
    int v=tab[a]*hp_env_int("HP_TG_RESCALE",100)/100
         +hp_env_int("HP_TG_RESOFF",0);
    return v<0?0:v;
}
static void tg_sim_bit(uint16_t*prob,int bit,const CascCfg*c){
    *prob+=(int)(((bit<<12)-*prob)>>c->casc_adapt);
    int lo=(c->warm&2)?1:16, hi=(c->warm&2)?4095:4080;
    if(*prob<lo)*prob=(uint16_t)lo; if(*prob>hi)*prob=(uint16_t)hi;
}
static void tg_sim_exp(uint16_t*P,int m,const CascCfg*c){
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) tg_sim_bit(&P[i<10?i:10],1,c);
    tg_sim_bit(&P[exp<10?exp:10],0,c);
    for(int i=exp-1;i>=0;i--) tg_sim_bit(&P[12+(i<11?i:11)],(m>>i)&1,c);
}
typedef struct { int tile,update,stride; int thresh_q8[4]; } TgCfg;
static TgCfg tg_cfg_env(int host){
    TgCfg t; t.tile=hp_env_int("HP_TG_TILE",64);
    t.update=hp_env_int("HP_TG_UPDATE",host?4:0);
    t.stride=hp_env_int("HP_TG_STRIDE",2);
    int base=hp_env_int("HP_TG_THRESH",0);
    for(int ch=0;ch<4;ch++) t.thresh_q8[ch]=base*256/1000;
    if(!getenv("HP_TG_THRESH")&&!getenv("HP_TG_THRESH_CH")){
        t.thresh_q8[0]=1000000;
        t.thresh_q8[1]=(host?100:-100)*256/1000;
        t.thresh_q8[2]=0; t.thresh_q8[3]=0;
    }
    const char *e=getenv("HP_TG_THRESH_CH");
    if(e){ int v[4],k=0; const char *p=e;
        while(k<4&&*p){ v[k++]=strtol(p,(char**)&p,10); if(*p==',')p++; }
        for(int ch=0;ch<k;ch++) t.thresh_q8[ch]=v[ch]*256/1000; }
    return t;
}
static int tg_cfg_valid(const TgCfg*t){
    return (t->tile==32||t->tile==64||t->tile==128)&&
           (t->update>=0&&t->update<=7);
}
/* planes[4] xf=1; returns flags[4][th][tw] */
static uint8_t *tg_scout(int16_t*planes[4],int w,int h,
                         const CascCfg*c,const TgCfg*t){
    int tw=(w+t->tile-1)/t->tile, th=(h+t->tile-1)/t->tile;
    long long *delta=calloc((size_t)4*tw*th,8);
    long *cnt=calloc((size_t)4*tw*th,sizeof(long));
    CascState *ss=casc_new(c->setmax,1);
    int sx=t->stride>=2?2:1, sy=t->stride>=4?2:1;
    for(int y=0;y<h;y+=sy)for(int x=0;x<w;x+=sx){
        size_t i=(size_t)y*w+x;
        int cur[4]={planes[0][i],planes[1][i],planes[2][i],planes[3][i]};
        int gb=casc_gb(planes[0],w,x,y,i);
        size_t ti=(size_t)(y/t->tile)*tw+x/t->tile;
        for(int ch=0;ch<4;ch++){
            if(t->thresh_q8[ch]>100000||t->thresh_q8[ch]<-100000) continue;
            int16_t*pl=planes[ch];
            int a=x?pl[i-1]:0,b=y?pl[i-w]:0,cc=(x&&y)?pl[i-w-1]:0;
            int res_cost=tg_res_est_q8(cur[ch]-med(a,b,cc));
            int clsE=casc_cls(c,0,ch,cur,gb,1), clsC=casc_cls(c,1,ch,cur,gb,1);
            int idxE=clsE>=0?casc_find(ss,0,clsE,cur[ch]):-1;
            int idxC=clsC>=0?casc_find(ss,1,clsC,cur[ch]):-1;
            int neE=clsE>=0&&ss->sz[0][clsE]>0;
            int neC=clsC>=0&&ss->sz[1][clsC]>0;
            int pre=neE?img3_bit_cost_q8(ss->esc[0][clsE],0):0;
            int best=0,bestidx=-1;
            int bestcost=pre+(neC?img3_bit_cost_q8(ss->esc[1][clsC],0):0)
                         +res_cost;
            if(neE&&idxE>=0){
                int cc2=img3_bit_cost_q8(ss->esc[0][clsE],1)
                    +img3_exp_cost_q8(ss->tree[0]+(size_t)clsE*24,idxE+1);
                if(cc2<bestcost){ bestcost=cc2; best=1; bestidx=idxE; }
            }
            if(neC&&idxC>=0){
                int cc2=pre+img3_bit_cost_q8(ss->esc[1][clsC],1)
                    +img3_exp_cost_q8(ss->tree[1]+(size_t)clsC*24,idxC+1);
                if(cc2<bestcost){ bestcost=cc2; best=2; bestidx=idxC; }
            }
            if(neE) tg_sim_bit(&ss->esc[0][clsE],best==1,c);
            if(best==1) tg_sim_exp(ss->tree[0]+(size_t)clsE*24,bestidx+1,c);
            else {
                if(neC) tg_sim_bit(&ss->esc[1][clsC],best==2,c);
                if(best==2) tg_sim_exp(ss->tree[1]+(size_t)clsC*24,
                                       bestidx+1,c);
            }
            casc_update_one(ss,0,clsE,cur[ch]);
            casc_update_one(ss,1,clsC,cur[ch]);
            delta[(size_t)ch*tw*th+ti]+=res_cost-bestcost;
            cnt[(size_t)ch*tw*th+ti]++;
        }
    }
    casc_free(ss);
    uint8_t *flags=malloc((size_t)4*tw*th);
    long on[4]={0,0,0,0}, tot[4]={0,0,0,0};
    for(int ch=0;ch<4;ch++)for(int j=0;j<tw*th;j++){
        size_t idx=(size_t)ch*tw*th+j;
        int f=t->thresh_q8[ch]<-100000?1:
              cnt[idx]&&delta[idx]>(long long)t->thresh_q8[ch]*cnt[idx];
        flags[idx]=(uint8_t)f; on[ch]+=f; tot[ch]++;
    }
    fprintf(stderr,"tilegate scout tile%d stride%d on=%ld/%ld,%ld/%ld,"
        "%ld/%ld,%ld/%ld\\n",t->tile,t->stride,on[0],tot[0],on[1],tot[1],
        on[2],tot[2],on[3],tot[3]);
    free(delta); free(cnt);
    return flags;
}
static void tg_flags_enc(Enc*ed,uint8_t*flags,int tw,int th){
    uint16_t prob[16]; for(int i=0;i<16;i++)prob[i]=2048;
    g_adapt_shift=4;
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<th;ty++)for(int tx=0;tx<tw;tx++){
        size_t idx=((size_t)ch*th+ty)*tw+tx;
        int left=tx?flags[idx-1]:1, top=ty?flags[idx-tw]:1;
        enc_bit(ed,&prob[ch*4+left*2+top],flags[idx]);
    }
}
static uint8_t *tg_flags_dec(Dec*dd,int tw,int th){
    uint16_t prob[16]; for(int i=0;i<16;i++)prob[i]=2048;
    uint8_t *flags=malloc((size_t)4*tw*th);
    g_adapt_shift=4;
    for(int ch=0;ch<4;ch++)for(int ty=0;ty<th;ty++)for(int tx=0;tx<tw;tx++){
        size_t idx=((size_t)ch*th+ty)*tw+tx;
        int left=tx?flags[idx-1]:1, top=ty?flags[idx-tw]:1;
        flags[idx]=(uint8_t)dec_bit(dd,&prob[ch*4+left*2+top]);
    }
    return flags;
}

/* ---- host 0: Mode D+ channel-major ---- */""")

# host encode/decode signatures gain tg (NULL = plain cascade)
rep("static uint8_t *casc_encode_d(uint32_t*px,int w,int h,const CascCfg*c,\n                              size_t*out_len){",
    "static uint8_t *casc_encode_d(uint32_t*px,int w,int h,const CascCfg*c,\n                              const TgCfg*tg,size_t*out_len){")
rep("static int casc_decode_d(const uint8_t*data,size_t len,uint32_t*px,\n                         int w,int h,const CascCfg*c){",
    "static int casc_decode_d(const uint8_t*data,size_t len,uint32_t*px,\n                         int w,int h,const CascCfg*c,const TgCfg*tg){")
rep("static uint8_t *casc_encode_j(uint32_t*px,int w,int h,const CascCfg*c,\n                              size_t*out_len){",
    "static uint8_t *casc_encode_j(uint32_t*px,int w,int h,const CascCfg*c,\n                              const TgCfg*tg,size_t*out_len){")
rep("static int casc_decode_j(const uint8_t*data,size_t len,uint32_t*px,\n                         int w,int h,const CascCfg*c){",
    "static int casc_decode_j(const uint8_t*data,size_t len,uint32_t*px,\n                         int w,int h,const CascCfg*c,const TgCfg*tg){")

# D encode: scout+flags after planes filled
rep("""    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    g_adapt_shift=host_adapt;
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);""",
"""    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    if(tg){
        tg_set_flags(cs,tg_scout(s.planes,w,h,c,tg),tg->tile,
                     (w+tg->tile-1)/tg->tile,(h+tg->tile-1)/tg->tile,
                     tg->update);
        tg_flags_enc(&ed,cs->tg_flags,cs->tg_tw,cs->tg_th);
    }
    g_adapt_shift=host_adapt;
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);""")
# D decode flags
rep("""    Dec dd; dec_init(&dd,data,len);
    g_adapt_shift=host_adapt;
    int rc=0;
    for(int ch=0;ch<NCH&&!rc;ch++){""",
"""    Dec dd; dec_init(&dd,data,len);
    if(tg){
        int tw2=(w+tg->tile-1)/tg->tile, th2=(h+tg->tile-1)/tg->tile;
        tg_set_flags(cs,tg_flags_dec(&dd,tw2,th2),tg->tile,tw2,th2,
                     tg->update);
    }
    g_adapt_shift=host_adapt;
    int rc=0;
    for(int ch=0;ch<NCH&&!rc;ch++){""")
# J encode scout+flags
rep("""    casc_j_choose_modes(&s);
    CascState *cs=casc_new(c->setmax,1);
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    g_adapt_shift=s.host_adapt;
    casc_j_modes_enc(&s,&ed);""",
"""    casc_j_choose_modes(&s);
    CascState *cs=casc_new(c->setmax,1);
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    if(tg){
        tg_set_flags(cs,tg_scout(s.planes,w,h,c,tg),tg->tile,
                     (w+tg->tile-1)/tg->tile,(h+tg->tile-1)/tg->tile,
                     tg->update);
        tg_flags_enc(&ed,cs->tg_flags,cs->tg_tw,cs->tg_th);
    }
    g_adapt_shift=s.host_adapt;
    casc_j_modes_enc(&s,&ed);""")
# J decode flags
rep("""    CascState *cs=casc_new(c->setmax,1);
    Dec dd; dec_init(&dd,data,len);
    g_adapt_shift=s.host_adapt;
    casc_j_modes_dec(&s,&dd);""",
"""    CascState *cs=casc_new(c->setmax,1);
    Dec dd; dec_init(&dd,data,len);
    if(tg){
        int tw2=(w+tg->tile-1)/tg->tile, th2=(h+tg->tile-1)/tg->tile;
        tg_set_flags(cs,tg_flags_dec(&dd,tw2,th2),tg->tile,tw2,th2,
                     tg->update);
    }
    g_adapt_shift=s.host_adapt;
    casc_j_modes_dec(&s,&dd);""")

# payload wrappers
rep("""    uint8_t *body=c->host==0?casc_encode_d(px,w,h,c,&len)
                            :casc_encode_j(px,w,h,c,&len);""",
"""    uint8_t *body=c->host==0?casc_encode_d(px,w,h,c,NULL,&len)
                            :casc_encode_j(px,w,h,c,NULL,&len);""")
rep("""    if(!casc_cfg_valid(&c)) return -1;
    return c.host==0?casc_decode_d(data+hdrlen,len-hdrlen,px,w,h,&c)
                    :casc_decode_j(data+hdrlen,len-hdrlen,px,w,h,&c);
}""",
"""    if(!casc_cfg_valid(&c)) return -1;
    return c.host==0?casc_decode_d(data+hdrlen,len-hdrlen,px,w,h,&c,NULL)
                    :casc_decode_j(data+hdrlen,len-hdrlen,px,w,h,&c,NULL);
}
/* ---- tilegate payload (hdr[3]=16, hdr[8]=32, 12B header) ---- */
static uint8_t *tilegate_encode_cfg(uint32_t*px,int w,int h,
                                    const CascCfg*c,const TgCfg*t,
                                    size_t*out_len){
    /* hdr16 payload carries no gctx/xfsplit */
    if(!casc_cfg_valid(c)||c->gctx||c->xfsplit||!tg_cfg_valid(t)){
        *out_len=0; return NULL; }
    tg_oracle_init(w,h);
    size_t len=0;
    uint8_t *body=c->host==0?casc_encode_d(px,w,h,c,t,&len)
                            :casc_encode_j(px,w,h,c,t,&len);
    if(!body){ *out_len=0; return NULL; }
    tg_oracle_dump(px,w,h,c);
    uint8_t *out=malloc(len+12);
    out[0]=(uint8_t)c->host; out[1]=(uint8_t)c->key;
    out[2]=(uint8_t)c->setmax; out[3]=(uint8_t)c->casc_adapt;
    out[4]=(uint8_t)c->subcfg; out[5]=(uint8_t)c->asplit;
    out[6]=(uint8_t)c->warm; out[7]=(uint8_t)c->host_adapt;
    out[8]=(uint8_t)t->tile; out[9]=(uint8_t)t->update;
    out[10]=0; out[11]=0;
    memcpy(out+12,body,len); free(body);
    *out_len=len+12;
    return out;
}
static size_t g_tg_flat2_len=0, g_tg_cur_best=0;
static int tilegate_enabled(void){
    const char *e=getenv("HP_TILEGATE");
    return e&&atoi(e)!=0;
}
static uint8_t *tilegate_encode(uint32_t*px,int w,int h,size_t*out_len){
    if(getenv("HP_CASC_CFG")){
        CascCfg c=casc_cfg_env();
        TgCfg t=tg_cfg_env(c.host);
        uint8_t *p=tilegate_encode_cfg(px,w,h,&c,&t,out_len);
        fprintf(stderr,"cand tilegate cfg host%d key%d size=%zu\\n",
                c.host,c.key,p?*out_len+9:0);
        return p;
    }
    int host_hint=g_casc_host_hint;
    const char *he=getenv("HP_CASC_HOST");
    if(he) host_hint=!strcmp(he,"both")?-1:atoi(he);
    if(getenv("HP_TG_BOTH")&&atoi(getenv("HP_TG_BOTH"))) host_hint=-1;
    /* flat-art class: D hint but J-host tilegate wins big when a
       flat2 candidate was competitive; trial J as extra host */
    int extra_j=host_hint==0&&g_tg_flat2_len&&
        g_tg_flat2_len<=g_tg_cur_best*5/4;
    if(extra_j) fprintf(stderr,"cand tilegate extra-j flat2=%zu best=%zu\\n",
                        g_tg_flat2_len,g_tg_cur_best);
    uint8_t *best=NULL; size_t best_len=0;
    for(int k=0;k<2;k++){
        if(host_hint>=0&&casc_trial_cfgs[k].host!=host_hint&&
           !(extra_j&&casc_trial_cfgs[k].host==1)) continue;
        size_t len=0;
        TgCfg t=tg_cfg_env(casc_trial_cfgs[k].host);
        uint8_t *p=tilegate_encode_cfg(px,w,h,&casc_trial_cfgs[k],&t,&len);
        fprintf(stderr,"cand tilegate host%d key%d size=%zu\\n",
                casc_trial_cfgs[k].host,casc_trial_cfgs[k].key,
                p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
static int tilegate_decode(const uint8_t*data,size_t len,uint32_t*px,
                           int w,int h){
    if(len<12) return -1;
    CascCfg c={data[0],data[1],data[2],data[3],
               data[4],data[5],data[6],data[7],0,0};
    TgCfg t; memset(&t,0,sizeof(t));
    t.tile=data[8]; t.update=data[9];
    if(!casc_cfg_valid(&c)||!tg_cfg_valid(&t)) return -1;
    return c.host==0?casc_decode_d(data+12,len-12,px,w,h,&c,&t)
                    :casc_decode_j(data+12,len-12,px,w,h,&c,&t);
}""")
_t=os.path.join(BASE,"cascade.inc.c.tmp")
open(_t,"w").write(src); os.replace(_t,os.path.join(BASE,"cascade.inc.c"))

# ---- holopress6.c main integration ----
src = open(os.path.join(BASE, "holopress6.c")).read()
def rep2(old, new):
    global src
    assert src.count(old) == 1, "main: " + old[:90]
    src = src.replace(old, new)
# only-casc tilegate isolation
rep2("""        if(only_casc){
            CascCfg cc=casc_cfg_env();
            size_t len=0; uint8_t *p=cascade_encode_cfg(px,w,h,&cc,&len);
            if(!p){ fprintf(stderr,"only-casc bad cfg\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',(uint8_t)(cc.gctx?15:12),
                            (uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};""",
"""        if(only_casc){
            CascCfg cc=casc_cfg_env();
            size_t len=0; uint8_t *p;
            int hdr3=cc.gctx?15:12;
            if(tilegate_enabled()){
                TgCfg tt=tg_cfg_env(cc.host);
                p=tilegate_encode_cfg(px,w,h,&cc,&tt,&len); hdr3=16;
            } else p=cascade_encode_cfg(px,w,h,&cc,&len);
            if(!p){ fprintf(stderr,"only-casc bad cfg\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',(uint8_t)hdr3,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),
                            (uint8_t)(hdr3==16?32:0)};""")
# tournament: tilegate after cascade, optional replace
rep2("""                if(go){
                    size_t len=0;
                    uint8_t *p=cascade_encode(px,w,h,&len);
                    g_jcasc_casc_len=p?len:0;
                    fprintf(stderr,"cand casc size=%zu\\n",p?len+9:0);
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=12; cand_hdr8=0;
                        cand_name="casc"; }
                    else free(p);
                }""",
"""                if(go){
                    int tg_replace=tilegate_enabled()&&
                        getenv("HP_TG_REPLACE")&&atoi(getenv("HP_TG_REPLACE"));
                    g_jcasc_casc_len=0;
                    if(!tg_replace){
                        size_t len=0;
                        uint8_t *p=cascade_encode(px,w,h,&len);
                        g_jcasc_casc_len=p?len:0;
                        fprintf(stderr,"cand casc size=%zu\\n",p?len+9:0);
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=12; cand_hdr8=0;
                            cand_name="casc"; }
                        else free(p);
                    }
                    if(tilegate_enabled()){
                        g_tg_flat2_len=flat2_cand_len;
                        g_tg_cur_best=cur_best;
                        size_t len=0;
                        uint8_t *p=tilegate_encode(px,w,h,&len);
                        fprintf(stderr,"cand tilegate size=%zu\\n",p?len+9:0);
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=16; cand_hdr8=32;
                            cand_name="tilegate"; }
                        else free(p);
                    }
                }""")
# decode dispatch
rep2("""        if(hdr[3]==12||hdr[3]==15){ /* cascade D+/J host; 15 = +gctx""",
"""        if(hdr[3]==16){ /* per-tile cascade gate (work-tilegate) */
            if(tilegate_decode(data,len,px,w,h)){
                fprintf(stderr,"tilegate decode failed\\n"); return 1; }
            fwrite(px,4,(size_t)w*h,stdout); return 0;
        }
        if(hdr[3]==12||hdr[3]==15){ /* cascade D+/J host; 15 = +gctx""")
_t=os.path.join(BASE,"holopress6.c.tmp")
open(_t,"w").write(src); os.replace(_t,os.path.join(BASE,"holopress6.c"))
print("patched tilegate")
