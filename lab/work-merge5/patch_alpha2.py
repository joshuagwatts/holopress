#!/usr/bin/env python3
"""Alpha2 lane patch: base.c (merge4 holopress6.c) + cascade.inc.c.orig
-> holopress6.c + cascade.inc.c. Asserts every hunk, atomic writes,
byte-identical regeneration.

What: hdr[3]=20 = cascgctx D-host cascade (hdr15 payload) + host-coder
retune carried in 3 extra payload bytes [floor, qmode, adapt_packed]:
  - host residual/mode prob floor 16 -> 4 (same membership-tax mechanism
    cascade esc/tree low floor fixed; alpha channel residual-codes every
    sample, deterministic stretches paid 16/4096 per bit)
  - gradient quantizer q6 {0,1,4,10} -> q3 {0,2,6,18}
  - fractional host adapt 5/64 (vs shift4 = 4/64); mode-choice score0
    bonus32 is encoder-only, not in payload.
Tournament: HP_ALPHA2=1 appends g62+g53 alpha2 trials after cascgctx,
same D-hint scout gate; merge4 candidates untouched => never-worse.
Without HP_ALPHA2, encode = merge4 exactly. hdr20 decode validates
host/gctx/floor/qmode/adapt ranges. Integer-only decode."""
import os
BASE=os.path.dirname(os.path.abspath(__file__))
def load(p): return open(os.path.join(BASE,p)).read()
def save(p,s):
    tmp=os.path.join(BASE,p+".tmp"); open(tmp,"w").write(s); os.replace(tmp,os.path.join(BASE,p))
def rep(s,old,new,cnt=1):
    assert s.count(old)==cnt,(old[:80],s.count(old))
    return s.replace(old,new)

main=load("base.c"); casc=load("cascade.inc.c.orig")

# ---- main coder: prob floor + fractional adapt globals ----
main=rep(main,
"static _Thread_local int g_adapt_shift=5; /* Mode D+ sets 4/5 during its encode/decode, restores 5 */",
"""static _Thread_local int g_adapt_shift=5; /* Mode D+ sets 4/5 during its encode/decode, restores 5 */
static _Thread_local int g_prob_floor=16; /* alpha2 hdr20: host prob floor */
static _Thread_local int g_adapt_num=1;   /* alpha2 hdr20: adapt = num>>shift */""")
main=rep(main,
"""    *prob += (int)(((bit<<12) - *prob) >> g_adapt_shift);
    if(*prob<16) *prob=16; if(*prob>4080) *prob=4080;
    while(e->range < 0x1000000u){ e->range<<=8; enc_shift(e); }""",
"""    *prob += (int)((((bit<<12) - *prob)*g_adapt_num) >> g_adapt_shift);
    if(*prob<g_prob_floor) *prob=(uint16_t)g_prob_floor;
    if(*prob>4096-g_prob_floor) *prob=(uint16_t)(4096-g_prob_floor);
    while(e->range < 0x1000000u){ e->range<<=8; enc_shift(e); }""")
main=rep(main,
"""    *prob += (int)(((bit<<12) - *prob) >> g_adapt_shift);
    if(*prob<16) *prob=16; if(*prob>4080) *prob=4080;
    while(d->range < 0x1000000u){ d->range<<=8; d->code=(d->code<<8)|dec_byte(d); }""",
"""    *prob += (int)((((bit<<12) - *prob)*g_adapt_num) >> g_adapt_shift);
    if(*prob<g_prob_floor) *prob=(uint16_t)g_prob_floor;
    if(*prob>4096-g_prob_floor) *prob=(uint16_t)(4096-g_prob_floor);
    while(d->range < 0x1000000u){ d->range<<=8; d->code=(d->code<<8)|dec_byte(d); }""")
main=rep(main,
"""static void img3_prob_adapt(uint16_t*prob,int bit){
    *prob+=(int)(((bit<<12)-*prob)>>g_adapt_shift);
    if(*prob<16)*prob=16; if(*prob>4080)*prob=4080;
}""",
"""static void img3_prob_adapt(uint16_t*prob,int bit){
    *prob+=(int)((((bit<<12)-*prob)*g_adapt_num)>>g_adapt_shift);
    if(*prob<g_prob_floor)*prob=(uint16_t)g_prob_floor;
    if(*prob>4096-g_prob_floor)*prob=(uint16_t)(4096-g_prob_floor);
}""")

# ---- cascade: alpha2 cfg state + setup/restore in D host ----
casc=rep(casc,
"typedef struct { int host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt,gctx,xfsplit; } CascCfg;",
"""typedef struct { int host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt,gctx,xfsplit; } CascCfg;
/* alpha2 (hdr[3]=20): cascgctx D host + host-coder retune.
   Payload 12B: [8B CascCfg][gctx][floor][qmode][adapt num<<4|shift].
   score/bonus2 are encoder-only trial params, not carried. */
typedef struct { int floor,qmode,score,bonus2,adapt_num,adapt_shift; } A2Cfg;
static _Thread_local A2Cfg g_a2={16,6,2,32,1,4};
static _Thread_local int g_a2_on=0;
static int a2_cfg_valid(const A2Cfg*a){
    return a->floor>=1&&a->floor<=16&&a->qmode>=0&&a->qmode<=7&&
           a->adapt_num>=1&&a->adapt_num<=15&&
           a->adapt_shift>=1&&a->adapt_shift<=8&&
           a->adapt_num<=(1<<a->adapt_shift);
}
static void a2_setup(void){
    if(!g_a2_on) return;
    g_prob_floor=g_a2.floor; g_adapt_num=g_a2.adapt_num;
}
static void a2_restore(void){
    g_prob_floor=16; g_adapt_num=1; g_a2_on=0;
}
static int alpha2_enabled(void){
    const char*e=getenv("HP_ALPHA2");
    return e&&atoi(e)!=0;
}""")
# D cfg: qmode/score/bonus from a2 when on
casc=rep(casc,
"""static uint8_t *casc_encode_d(uint32_t*px,int w,int h,const CascCfg*c,
                              const TgCfg*tg,size_t*out_len){
    DCfg cfg=img3_cfgs[c->subcfg]; /* 0 alpha, 1 footage; both xf=1 */""",
"""static DCfg a2_dcfg(const CascCfg*c){
    DCfg cfg=img3_cfgs[c->subcfg];
    if(g_a2_on){ cfg.qmode=g_a2.qmode; cfg.score=g_a2.score;
                 cfg.bonus2=g_a2.bonus2; }
    return cfg;
}
static uint8_t *casc_encode_d(uint32_t*px,int w,int h,const CascCfg*c,
                              const TgCfg*tg,size_t*out_len){
    DCfg cfg=a2_dcfg(c); /* 0 alpha, 1 footage; both xf=1 */""")
casc=rep(casc,
"""static int casc_decode_d(const uint8_t*data,size_t len,uint32_t*px,
                         int w,int h,const CascCfg*c,const TgCfg*tg){
    DCfg cfg=img3_cfgs[c->subcfg];""",
"""static int casc_decode_d(const uint8_t*data,size_t len,uint32_t*px,
                         int w,int h,const CascCfg*c,const TgCfg*tg){
    DCfg cfg=a2_dcfg(c);""")
# host adapt shift: sample wrappers pass host_adapt; a2 shift replaces it.
# casc_enc_sample2 sets g_adapt_shift=host_adapt for residual, casc_adapt
# for esc/tree. a2 adapt_shift is absolute (trials host_adapt=4).
casc=rep(casc,
"""    return casc_enc_sample2(s,c,ed,P,NULL,1,0,m,val,ch,cur,gb,1,
                            host_adapt,esc_prop);""",
"""    return casc_enc_sample2(s,c,ed,P,NULL,1,0,m,val,ch,cur,gb,1,
                            g_a2_on?g_a2.adapt_shift:host_adapt,esc_prop);""")
casc=rep(casc,
"""    return casc_dec_sample2(s,c,dd,P,NULL,1,0,pred,sign,ch,cur,gb,1,
                            host_adapt,esc_prop,val_out,res_out);""",
"""    return casc_dec_sample2(s,c,dd,P,NULL,1,0,pred,sign,ch,cur,gb,1,
                            g_a2_on?g_a2.adapt_shift:host_adapt,esc_prop,
                            val_out,res_out);""")
# setup/restore encode_d (mode probs coded in d_choose_modes use floor/
# adapt too: g_adapt_shift=host_adapt there; set shift for a2 as well)
casc=rep(casc,
"""    if(!probs||!touched){ fprintf(stderr,"cascgctx alloc failed\\n");
                          exit(1); }
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;""",
"""    if(!probs||!touched){ fprintf(stderr,"cascgctx alloc failed\\n");
                          exit(1); }
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    a2_setup();""")
casc=rep(casc,
"""    g_adapt_shift=host_adapt;
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);""",
"""    g_adapt_shift=g_a2_on?g_a2.adapt_shift:host_adapt;
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);""")
casc=rep(casc,
"""    for(int k=0;k<5;k++) enc_shift(&ed);
    g_adapt_shift=5;
    casc_debug_stats("enc-d",c,cs);""",
"""    for(int k=0;k<5;k++) enc_shift(&ed);
    g_adapt_shift=5; a2_restore();
    casc_debug_stats("enc-d",c,cs);""")
# setup/restore decode_d
casc=rep(casc,
"""    if(!probs||!touched){ casc_free(cs); d_state_free(&s); return -1; }
    Dec dd; dec_init(&dd,data,len);""",
"""    if(!probs||!touched){ casc_free(cs); d_state_free(&s); return -1; }
    Dec dd; dec_init(&dd,data,len);
    a2_setup();""")
casc=rep(casc,
"""    g_adapt_shift=host_adapt;
    int rc=0;
    for(int ch=0;ch<NCH&&!rc;ch++){
        d_read_modes(&s,&dd,ch);""",
"""    g_adapt_shift=g_a2_on?g_a2.adapt_shift:host_adapt;
    int rc=0;
    for(int ch=0;ch<NCH&&!rc;ch++){
        d_read_modes(&s,&dd,ch);""")
casc=rep(casc,
"""    g_adapt_shift=5;
    if(!rc) for(size_t i=0;i<s.n;i++)
        px[i]=planes_to_px_x(s.planes,i,cfg.xf);""",
"""    g_adapt_shift=5; a2_restore();
    if(!rc) for(size_t i=0;i<s.n;i++)
        px[i]=planes_to_px_x(s.planes,i,cfg.xf);""")

# ---- alpha2 encode/decode wrappers + tournament trials ----
casc=rep(casc,
"static int g_casc_host_hint=-1; /* -1 both hosts, 0 D only, 1 J only */",
"""static uint8_t *alpha2_encode_cfg(uint32_t*px,int w,int h,
                                  const CascCfg*c,const A2Cfg*a,
                                  size_t*out_len){
    if(!casc_cfg_valid(c)||c->host!=0||!c->gctx||c->xfsplit||
       !a2_cfg_valid(a)){ *out_len=0; return NULL; }
    g_a2=*a; g_a2_on=1;
    size_t len=0;
    uint8_t *body=casc_encode_d(px,w,h,c,NULL,&len);
    g_a2_on=0;
    if(!body){ *out_len=0; return NULL; }
    uint8_t *out=malloc(len+12);
    out[0]=(uint8_t)c->host; out[1]=(uint8_t)c->key;
    out[2]=(uint8_t)c->setmax; out[3]=(uint8_t)c->casc_adapt;
    out[4]=(uint8_t)c->subcfg; out[5]=(uint8_t)c->asplit;
    out[6]=(uint8_t)c->warm; out[7]=(uint8_t)c->host_adapt;
    out[8]=(uint8_t)c->gctx; out[9]=(uint8_t)a->floor;
    out[10]=(uint8_t)a->qmode;
    out[11]=(uint8_t)((a->adapt_num<<4)|a->adapt_shift);
    memcpy(out+12,body,len); free(body);
    *out_len=len+12;
    return out;
}
/* alpha2 tournament trials: cascgctx D cfg, floor4 q3 adapt5/64
   score0 bonus32, g62+g53 (work-alpha2 sweep). HP_ALPHA2_TRIALS=n
   truncates the list (CPU knob). */
static uint8_t *alpha2_encode(uint32_t*px,int w,int h,size_t*out_len){
    static const int gs[2]={62,53};
    int ntr=hp_env_int("HP_ALPHA2_TRIALS",2);
    if(ntr<0)ntr=0; if(ntr>2)ntr=2;
    uint8_t *best=NULL; size_t best_len=0;
    for(int i=0;i<ntr;i++){
        CascCfg c=casc_trial_cfgs[0]; c.host_adapt=4; c.gctx=gs[i];
        A2Cfg a={4,3,0,32,5,6};
        size_t len=0;
        uint8_t *p=alpha2_encode_cfg(px,w,h,&c,&a,&len);
        fprintf(stderr,"cand alpha2 gctx%d size=%zu\\n",gs[i],p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}
static int alpha2_decode(const uint8_t*data,size_t len,uint32_t*px,
                         int w,int h){
    if(len<12) return -1;
    CascCfg c={data[0],data[1],data[2],data[3],
               data[4],data[5],data[6],data[7],data[8],0};
    A2Cfg a={data[9],data[10],0,32,data[11]>>4,data[11]&15};
    if(!casc_cfg_valid(&c)||c.host!=0||!c.gctx||!a2_cfg_valid(&a))
        return -1;
    g_a2=a; g_a2_on=1;
    int rc=casc_decode_d(data+12,len-12,px,w,h,&c,NULL);
    g_a2_on=0;
    return rc;
}
static int g_casc_host_hint=-1; /* -1 both hosts, 0 D only, 1 J only */""")

# ---- main: tournament entry after cascgctx, decode dispatch, only-casc ----
main=rep(main,
"""                if(cascgctx_enabled()&&go&&
                   (getenv("HP_CASCGCTX_NOGATE")||
                    g_casc_host_hint<=0)){
                    size_t len=0;
                    uint8_t *p=cascade_gctx_encode(px,w,h,&len);
                    fprintf(stderr,"cand cascgctx size=%zu\\n",
                            p?len+9:0);
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=15; cand_hdr8=0;
                        cand_name="cascgctx"; }
                    else free(p);
                }""",
"""                if(cascgctx_enabled()&&go&&
                   (getenv("HP_CASCGCTX_NOGATE")||
                    g_casc_host_hint<=0)){
                    size_t len=0;
                    uint8_t *p=cascade_gctx_encode(px,w,h,&len);
                    fprintf(stderr,"cand cascgctx size=%zu\\n",
                            p?len+9:0);
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=15; cand_hdr8=0;
                        cand_name="cascgctx"; }
                    else free(p);
                }
                /* alpha2: hdr20 host-retune trials, same scout gate
                   as cascgctx (D hint). Appended, min wins:
                   never-worse vs merge4 by construction. */
                if(alpha2_enabled()&&go&&
                   (getenv("HP_CASCGCTX_NOGATE")||
                    g_casc_host_hint<=0)){
                    size_t len=0;
                    uint8_t *p=alpha2_encode(px,w,h,&len);
                    fprintf(stderr,"cand alpha2 size=%zu\\n",
                            p?len+9:0);
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=20; cand_hdr8=1; /* guard: merge4 decoder reads stored, short -> rc1 (else unknown-hdr fallthrough can crash) */
                        cand_name="alpha2"; }
                    else free(p);
                }""")
main=rep(main,
"""        if(hdr[3]==12||hdr[3]==15){ /* cascade D+/J host; 15 = +gctx
                                       D-host contexts (work-cascgctx) */
            if(cascade_decode(data,len,px,w,h,hdr[3]==15)){
                fprintf(stderr,"cascade decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }""",
"""        if(hdr[3]==12||hdr[3]==15){ /* cascade D+/J host; 15 = +gctx
                                       D-host contexts (work-cascgctx) */
            if(cascade_decode(data,len,px,w,h,hdr[3]==15)){
                fprintf(stderr,"cascade decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==20){ /* alpha2: cascgctx + host retune (work-alpha2) */
            if(alpha2_decode(data,len,px,w,h)){
                fprintf(stderr,"alpha2 decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }""")
# stored gate: hdr20 carries hdr8=1 as old-decoder guard (see tournament);
# stored files are hdr3=0, so gate stored handling on that.
main=rep(main,
"        int stored=hdr[8]&1;",
"        int stored=(hdr[8]&1)&&hdr[3]==0; /* alpha2: hdr20 hdr8=1 guard */")
# only-casc isolation: HP_ALPHA2=1 -> hdr20 with default a2 params
main=rep(main,
"""        if(only_casc){
            CascCfg cc=casc_cfg_env();
            size_t len=0; uint8_t *p;
            int hdr3=cc.gctx?15:12;
            if(tilegate_enabled()){
                TgCfg tt=tg_cfg_env(cc.host);
                p=tilegate_encode_cfg(px,w,h,&cc,&tt,&len); hdr3=16;
            } else p=cascade_encode_cfg(px,w,h,&cc,&len);""",
"""        if(only_casc){
            CascCfg cc=casc_cfg_env();
            size_t len=0; uint8_t *p;
            int hdr3=cc.gctx?15:12;
            if(alpha2_enabled()){
                A2Cfg a={4,3,0,32,5,6};
                p=alpha2_encode_cfg(px,w,h,&cc,&a,&len); hdr3=20;
            } else if(tilegate_enabled()){
                TgCfg tt=tg_cfg_env(cc.host);
                p=tilegate_encode_cfg(px,w,h,&cc,&tt,&len); hdr3=16;
            } else p=cascade_encode_cfg(px,w,h,&cc,&len);""")

main=rep(main,
"                            (uint8_t)(hdr3==16?32:0)};",
"                            (uint8_t)(hdr3==16?32:hdr3==20?1:0)};")

save("holopress6.c",main); save("cascade.inc.c",casc)
print("patched ok")
