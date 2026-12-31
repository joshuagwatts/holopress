#!/usr/bin/env python3
"""work-jcasc (merge4 chain step 2): cascade in FULL Mode J, hdr[3]=14
(keeps lane number). Patches CURRENT holopress6.c + cascade.inc.c
(after patch_flatdp.py). CascCfg is the merge4 union
{...,host_adapt,gctx,xfsplit}: gctx slot added here (0 in jcasc
cfgs), filled by patch_cascgctx.py next.
Every hunk asserted exactly-once; atomic write via .tmp + os.replace.
Ideas only, clean-room integer; no libjxl/fm4/AGPL/GPL code."""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(src, hunks, tag):
    for old, new in hunks:
        n = src.count(old)
        assert n == 1, f"{tag}: anchor count {n} != 1: {old[:120]!r}"
        src = src.replace(old, new)
    return src

def atomic_write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, path)

# ---------------- holopress6.c hunks ----------------
H = []

H.append((r"""   integer decode, header params in payload. --only-vs2 isolation. */""",
r"""   integer decode, header params in payload. --only-vs2 isolation.
   jcasc round (work-jcasc): exact-G cascade (work-cascade core)
   hosted inside FULL Mode J -- tile/weighted predictors, grad729 x
   max_error x prev-channel contexts, per-group RCT, leaf
   offset/multiplier, histogram-cluster prob-init -- as hdr[3]=14
   (8B cascade cfg prefix + Mode J payload). Tournament candidate
   HP_JCASC=1 after cascade, gated, never-worse vs merge3 by
   construction. --only-jcasc isolation, HP_JCASC=key,setmax,
   casc_adapt,asplit,warm,xfsplit. */"""))

# JCcfg: cascade fields + override globals + env parse in cj_cfg
H.append((r"""typedef struct { int mask,adapt,xf,gshift,K,errbn,prevmode,sub,corr,
                 leafmode,clinit,onepass,wc,corrshift,wpower,emode,
                 tile,tree,leafpred,clmode,chmajor; } JCcfg;""",
r"""typedef struct { int mask,adapt,xf,gshift,K,errbn,prevmode,sub,corr,
                 leafmode,clinit,onepass,wc,corrshift,wpower,emode,
                 tile,tree,leafpred,clmode,chmajor,
                 casc_key,casc_setmax,casc_adapt,casc_asplit,
                 casc_warm,casc_xfsplit; } JCcfg;
/* work-jcasc tournament overrides (set only around jcasc trials,
   reset after; plain Mode J candidate never sees them) */
static int g_jcasc_ovr_on=0, g_jcasc_ovr[6]={0,64,4,0,2,1};
static int g_jcasc_mask_ovr=-1, g_jcasc_xf_ovr=-1, g_jcasc_hyst_ovr=-1;
static void jcasc_parse_env(int v[6]){
    v[0]=2; v[1]=64; v[2]=4; v[3]=0; v[4]=2; v[5]=1;
    const char *e=getenv("HP_JCASC_CFG");
    if(e){ int k=0; const char *p=e;
        while(k<6&&*p){ v[k++]=strtol(p,(char**)&p,10);
                        if(*p==',') p++; } }
}"""))

H.append((r"""    c.chmajor=hp_env_int("HP_CJXL_CHMAJOR",0);
    return c;""",
r"""    c.chmajor=hp_env_int("HP_CJXL_CHMAJOR",0);
    c.casc_key=0; c.casc_setmax=64; c.casc_adapt=4;
    c.casc_asplit=0; c.casc_warm=2; c.casc_xfsplit=1;
    if(g_jcasc_ovr_on){
        c.casc_key=g_jcasc_ovr[0]; c.casc_setmax=g_jcasc_ovr[1];
        c.casc_adapt=g_jcasc_ovr[2]; c.casc_asplit=g_jcasc_ovr[3];
        c.casc_warm=g_jcasc_ovr[4]; c.casc_xfsplit=g_jcasc_ovr[5];
        if(g_jcasc_mask_ovr>=0) c.mask=g_jcasc_mask_ovr;
        if(g_jcasc_xf_ovr>=0) c.xf=g_jcasc_xf_ovr;
    } else if(getenv("HP_JCASC_CFG")){
        int v[6]; jcasc_parse_env(v);
        c.casc_key=v[0]; c.casc_setmax=v[1]; c.casc_adapt=v[2];
        c.casc_asplit=v[3]; c.casc_warm=v[4]; c.casc_xfsplit=v[5];
    }
    return c;"""))

# JCState: opaque cascade state + forward decls (core in cascade.inc.c)
H.append((r"""    int16_t *planes[4]; int16_t *resprev,*rescur;
} JCState;""",
r"""    int16_t *planes[4]; int16_t *resprev,*rescur;
    void *casc_state; /* work-jcasc, opaque CascState */
} JCState;
/* cascade core lives in cascade.inc.c (included after Mode J) */
static void *jcasc_new(int setmax,int xfsplit);
static void jcasc_free(void *st);
static int jcasc_enc_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,Enc *enc,uint16_t *P,uint16_t *flag_prob,
    int mult,int r,int val,int ch,int cur[4],int gb,int xf,
    int host_adapt);
static int jcasc_dec_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,Dec *dec,uint16_t *P,uint16_t *flag_prob,
    int mult,int pred,int sign,int off,int ch,int cur[4],int gb,
    int xf,int host_adapt,int *val_out,int *res_out);
static void jcasc_stats(void *st,int key);"""))

# cj_pass: create cascade state for encode/decode passes only.
# Stats passes (0 leaf/cluster, 3 tile, 4 tree) stay host-only, so
# leaf/cluster/tile selection is identical to full Mode J; the
# cascade cheaper-of decision then compares hit vs escape+host
# residual (leaf offset/mult + flag included) with live probs.
H.append((r"""    if(!ae_cur||!ae_prev||!se_cur||!se_prev||!we_cur||!we_prev) return -1;""",
r"""    if(!ae_cur||!ae_prev||!se_cur||!se_prev||!we_cur||!we_prev) return -1;
    if((mode==1||mode==2)&&c->casc_key>0)
        s->casc_state=jcasc_new(c->casc_setmax,c->casc_xfsplit);"""))

# gb (alpha gradient bucket, cascade defaults) per pixel
H.append((r"""            int prev_res=0;
            for(int chi=0;chi<(c->chmajor?1:4);chi++){""",
r"""            int prev_res=0;
            int casc_gbv=0;
            if(s->casc_state){
                int aA=x?(int)(px[i-1]>>24):0,
                    bA=y?(int)(px[i-w]>>24):0,
                    cA=(x&&y)?(int)(px[i-w-1]>>24):0,
                    dA=(y&&x+1<w)?(int)(px[i-w+1]>>24):bA;
                int g1=abs(dA-bA),g2=abs(bA-cA),g3=abs(cA-aA);
                int gm=g1>g2?(g1>g3?g1:g3):(g2>g3?g2:g3);
                casc_gbv=gm<=2?0:gm<=8?1:gm<=32?2:3;
            }
            for(int chi=0;chi<(c->chmajor?1:4);chi++){"""))

# decode branch: cascade wraps residual coding
H.append((r"""                    uint16_t*P=&s->probs[(size_t)pctx*24];
                    int m=dec_residualD2(dec,P);
                    int q=(m%2==0)?m/2:-(m/2)-1;
                    if(mult>1){
                        int div=dec_bit(dec,&s->flag_prob[leaf]);
                        res_coded=off+(div?q*mult:q);
                    } else res_coded=off+q;
                    cur[ch]=pred+res_coded*sign;""",
r"""                    uint16_t*P=&s->probs[(size_t)pctx*24];
                    if(s->casc_state){
                        int val=0;
                        if(jcasc_dec_sample(s->casc_state,c->casc_key,
                               c->casc_adapt,c->casc_asplit,c->casc_warm,
                               c->casc_xfsplit,dec,P,&s->flag_prob[leaf],
                               mult,pred,sign,off,ch,cur,casc_gbv,xf,
                               c->adapt,&val,&res_coded))
                            goto casc_fail;
                        cur[ch]=val;
                    } else {
                    int m=dec_residualD2(dec,P);
                    int q=(m%2==0)?m/2:-(m/2)-1;
                    if(mult>1){
                        int div=dec_bit(dec,&s->flag_prob[leaf]);
                        res_coded=off+(div?q*mult:q);
                    } else res_coded=off+q;
                    cur[ch]=pred+res_coded*sign;
                    }"""))

# encode branch
H.append((r"""                        uint16_t*P=&s->probs[(size_t)pctx*24];
                        if(mult>1){
                            int div=!(r%mult);
                            int q=div?r/mult:r;
                            enc_residualD2(enc,P,q>=0?q*2:-q*2-1);
                            enc_bit(enc,&s->flag_prob[leaf],div);
                        } else
                            enc_residualD2(enc,P,r>=0?r*2:-r*2-1);""",
r"""                        uint16_t*P=&s->probs[(size_t)pctx*24];
                        if(s->casc_state){
                            jcasc_enc_sample(s->casc_state,c->casc_key,
                                c->casc_adapt,c->casc_asplit,c->casc_warm,
                                c->casc_xfsplit,enc,P,&s->flag_prob[leaf],
                                mult,r,cur[ch],ch,cur,casc_gbv,xf,
                                c->adapt);
                        } else if(mult>1){
                            int div=!(r%mult);
                            int q=div?r/mult:r;
                            enc_residualD2(enc,P,q>=0?q*2:-q*2-1);
                            enc_bit(enc,&s->flag_prob[leaf],div);
                        } else
                            enc_residualD2(enc,P,r>=0?r*2:-r*2-1);"""))

# cj_pass exit: stats + free + fail label
H.append((r"""    if(mode==1&&getenv("HP_CJXL_STATS"))
        for(int ch=0;ch<4;ch++)
            fprintf(stderr,"cjstats ch%d meanabs=%.3f zero=%.3f\n",ch,
                    (double)dbg_abs[ch]/s->n,(double)dbg_zero[ch]/s->n);
    free(ae_cur);free(ae_prev);free(se_cur);free(se_prev);
    free(we_cur);free(we_prev);
    return 0;
}""",
r"""    if(mode==1&&getenv("HP_CJXL_STATS"))
        for(int ch=0;ch<4;ch++)
            fprintf(stderr,"cjstats ch%d meanabs=%.3f zero=%.3f\n",ch,
                    (double)dbg_abs[ch]/s->n,(double)dbg_zero[ch]/s->n);
    if(s->casc_state){ jcasc_stats(s->casc_state,c->casc_key);
                       jcasc_free(s->casc_state); s->casc_state=NULL; }
    free(ae_cur);free(ae_prev);free(se_cur);free(se_prev);
    free(we_cur);free(we_prev);
    return 0;
casc_fail:
    if(s->casc_state){ jcasc_free(s->casc_state); s->casc_state=NULL; }
    free(ae_cur);free(ae_prev);free(se_cur);free(se_prev);
    free(we_cur);free(we_prev);
    return -1;
}"""))

# cj_encode_cfg sanitize cascade fields; cascade forces pixel-major
H.append((r"""    cfg.wc=cfg.wc<=1?1:cfg.wc<=2?2:cfg.wc<=4?4:8;""",
r"""    if(cfg.casc_key<0||cfg.casc_key>11||cfg.casc_key==9)cfg.casc_key=0;
    if(cfg.casc_setmax!=8&&cfg.casc_setmax!=16&&cfg.casc_setmax!=32&&
       cfg.casc_setmax!=64&&cfg.casc_setmax!=128)cfg.casc_setmax=64;
    if(cfg.casc_adapt<1||cfg.casc_adapt>8)cfg.casc_adapt=4;
    if(cfg.casc_asplit<0||cfg.casc_asplit>3)cfg.casc_asplit=0;
    if(cfg.casc_warm<0||cfg.casc_warm>3)cfg.casc_warm=2;
    cfg.casc_xfsplit=cfg.casc_xfsplit?1:0;
    if(cfg.casc_key>0)cfg.chmajor=0;
    cfg.wc=cfg.wc<=1?1:cfg.wc<=2?2:cfg.wc<=4?4:8;"""))

# RCT hysteresis override (cascade prefers subtract-green base)
H.append((r"""                if(xf!=cfg.xf) sc+=hp_env_int("HP_CJXL_RCT_HYST",2)/1000.0;""",
r"""                if(xf!=cfg.xf) sc+=(g_jcasc_hyst_ovr>=0?g_jcasc_hyst_ovr
                    :hp_env_int("HP_CJXL_RCT_HYST",2))/1000.0;"""))

# cj_decode -> cj_decode_casc with cascade params; wrapper keeps old name
H.append((r"""static int cj_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){""",
r"""static int cj_decode_casc(const uint8_t*data,size_t len,uint32_t*px,
                          int w,int h,const int casc[6]){"""))

H.append((r"""    cfg.clinit=data[11]&1;""",
r"""    cfg.clinit=data[11]&1;
    cfg.casc_key=casc?casc[0]:0; cfg.casc_setmax=casc?casc[1]:64;
    cfg.casc_adapt=casc?casc[2]:4; cfg.casc_asplit=casc?casc[3]:0;
    cfg.casc_warm=casc?casc[4]:2; cfg.casc_xfsplit=casc?casc[5]:1;
    if(cfg.casc_key<0||cfg.casc_key>11||cfg.casc_key==9||
       (cfg.casc_setmax!=8&&cfg.casc_setmax!=16&&cfg.casc_setmax!=32&&
        cfg.casc_setmax!=64&&cfg.casc_setmax!=128)||
       cfg.casc_adapt<1||cfg.casc_adapt>8||cfg.casc_asplit<0||
       cfg.casc_asplit>3||cfg.casc_warm<0||cfg.casc_warm>3||
       (cfg.casc_xfsplit!=0&&cfg.casc_xfsplit!=1)||
       (cfg.casc_key>0&&cfg.chmajor)) return -1;"""))

# jcasc encode/decode wrappers after cj_encode
H.append((r"""static uint8_t *cj_encode(uint32_t*px,int w,int h,int mask_dflt,
                          size_t*out_len){
    return cj_encode_cfg(px,w,h,mask_dflt,-1,out_len);
}""",
r"""static uint8_t *cj_encode(uint32_t*px,int w,int h,int mask_dflt,
                          size_t*out_len){
    return cj_encode_cfg(px,w,h,mask_dflt,-1,out_len);
}
static int cj_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    return cj_decode_casc(data,len,px,w,h,NULL);
}
/* work-jcasc: hdr[3]=14 payload = 8B cascade cfg
   [key,setmax,casc_adapt,asplit,warm,xfsplit,0,0] + Mode J payload.
   mask_ovr/xf_ovr/hyst_ovr <0 = leave env/default. */
static uint8_t *jcasc_encode_cfg(uint32_t*px,int w,int h,int mask_dflt,
    int prevmode_ovr,const int casc[6],int mask_ovr,int xf_ovr,
    int hyst_ovr,size_t*out_len){
    for(int i=0;i<6;i++) g_jcasc_ovr[i]=casc[i];
    g_jcasc_ovr_on=1; g_jcasc_mask_ovr=mask_ovr;
    g_jcasc_xf_ovr=xf_ovr; g_jcasc_hyst_ovr=hyst_ovr;
    size_t len=0;
    uint8_t *p=cj_encode_cfg(px,w,h,mask_dflt,prevmode_ovr,&len);
    g_jcasc_ovr_on=0; g_jcasc_mask_ovr=-1;
    g_jcasc_xf_ovr=-1; g_jcasc_hyst_ovr=-1;
    if(!p){ *out_len=0; return NULL; }
    uint8_t *out=malloc(len+8);
    for(int i=0;i<6;i++) out[i]=(uint8_t)casc[i];
    out[6]=0; out[7]=0;
    memcpy(out+8,p,len); free(p);
    *out_len=len+8;
    return out;
}
static int jcasc_decode(const uint8_t*data,size_t len,uint32_t*px,
                        int w,int h){
    if(len<8||data[6]||data[7]) return -1;
    int casc[6]={data[0],data[1],data[2],data[3],data[4],data[5]};
    return cj_decode_casc(data+8,len-8,px,w,h,casc);
}
static int jcasc_enabled(void){
    const char *e=getenv("HP_JCASC");
    if(e) return atoi(e)!=0;
    const char *c=getenv("HP_CAND");
    return c&&strstr(c,"jcasc")!=NULL;
}"""))

# --only-jcasc isolation
H.append((r"""        int only_cjxl=0, only_cjpal=0, only_vs2=0, only_casc=0, only_flat2=0;""",
r"""        int only_cjxl=0, only_cjpal=0, only_vs2=0, only_casc=0, only_flat2=0;
        int only_jcasc=0;"""))
H.append((r"""            if(!strcmp(argv[i],"--only-cjxl"))only_cjxl=1;""",
r"""            if(!strcmp(argv[i],"--only-cjxl"))only_cjxl=1;
            if(!strcmp(argv[i],"--only-jcasc"))only_jcasc=1;"""))
H.append((r"""        if(only_cjxl){""",
r"""        if(only_jcasc){
            int casc[6]; jcasc_parse_env(casc);
            size_t len=0;
            uint8_t *p=jcasc_encode_cfg(px,w,h,63,-1,casc,-1,-1,-1,&len);
            if(!p){ fprintf(stderr,"only-jcasc failed\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',14,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-jcasc key%d size %zu\n",casc[0],len+9);
            return 0;
        }
        if(only_cjxl){"""))

# tournament candidate after cascade block, before ca0. Gate: same
# competitiveness evidence as cascade (vs/VS2/cascade within gate% of
# best, flat2 not winning) unless HP_JCASC_NOGATE; archive/fast only.
# Trial set filled from isolation sweep (patch regenerates).
H.append((r"""            int ca0=const_alpha(px,n);""",
r"""            if(jcasc_enabled()&&g_tier!=2){
                int gate_pct=hp_env_int("HP_JCASC_GATE",25);
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                size_t casc_len=(cand&&cand_hdr3==12)?cand_len:0;
                int go=getenv("HP_JCASC_NOGATE")!=NULL||
                       casc_len>0||
                       (vs_cand_len&&vs_cand_len<=best_len*(100+gate_pct)/100)||
                       (vs2_cand_len&&vs2_cand_len<=best_len*(100+gate_pct)/100);
                if(go&&!getenv("HP_JCASC_NOGATE")&&flat2_cand_len&&
                   flat2_cand_len<=cur_best&&!casc_len) go=0;
                fprintf(stderr,"cand jcasc gate vs=%zu vs2=%zu casc=%zu flat2=%zu best=%zu cur=%zu go=%d\n",
                        vs_cand_len?vs_cand_len+9:0,
                        vs2_cand_len?vs2_cand_len+9:0,
                        casc_len?casc_len+9:0,
                        flat2_cand_len?flat2_cand_len+9:0,
                        best_len+9,cur_best+9,go);
                if(go){
                    /* {prevmode, mask_ovr, xf_ovr, hyst_ovr,
                        key,setmax,casc_adapt,asplit,warm,xfsplit} */
                    static const int jtrials[][10]={
                        {1,-1,-1,-1, 2,64,4,0,2,1},
                    };
                    int ntr=sizeof(jtrials)/sizeof(jtrials[0]);
                    if(getenv("HP_JCASC_TRIALS"))
                        ntr=atoi(getenv("HP_JCASC_TRIALS"));
                    if(ntr<0)ntr=0;
                    if(ntr>(int)(sizeof(jtrials)/sizeof(jtrials[0])))
                        ntr=sizeof(jtrials)/sizeof(jtrials[0]);
                    for(int ti=0;ti<ntr;ti++){
                        const int *t=jtrials[ti];
                        int casc[6]={t[4],t[5],t[6],t[7],t[8],t[9]};
                        size_t len=0;
                        uint8_t *p=jcasc_encode_cfg(px,w,h,63,t[0],
                            casc,t[1],t[2],t[3],&len);
                        fprintf(stderr,"cand jcasc trial%d prev%d mask%d xf%d hyst%d key%d adapt%d asplit%d warm%d xfs%d size=%zu\n",
                                ti,t[0],t[1],t[2],t[3],t[4],t[6],t[7],
                                t[8],t[9],p?len+9:0);
                        if(p&&(!cand||len<cand_len)){ free(cand);
                            cand=p; cand_len=len; cand_hdr3=14;
                            cand_hdr8=0; cand_name="jcasc"; }
                        else free(p);
                    }
                }
            }
            int ca0=const_alpha(px,n);"""))

# candidate-set condition: jcasc alone must enter tournament block
H.append((r"""            hp_cand("flat2")||hp_cand("cjxl")||hp_cand("recomp")||
            vs2_enabled()||casc_enabled())){""",
r"""            hp_cand("flat2")||hp_cand("cjxl")||hp_cand("recomp")||
            vs2_enabled()||casc_enabled()||jcasc_enabled())){"""))

# decode dispatch hdr[3]=14
H.append((r"""        if(hdr[3]==12){ /* exact-G cascade in D+/J host (work-cascade) */""",
r"""        if(hdr[3]==14){ /* cascade in full Mode J (work-jcasc) */
            if(jcasc_decode(data,len,px,w,h)){
                fprintf(stderr,"jcasc decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==12){ /* exact-G cascade in D+/J host (work-cascade) */"""))

# ---------------- cascade.inc.c hunks ----------------
C = []

C.append((r"""typedef struct { int host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt; } CascCfg;
#define CASC_NCLS (4*4*512)""",
r"""typedef struct { int host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt,gctx,xfsplit; } CascCfg;
#define CASC_NCLS (4*4*512)
#define CASC_NCLS_XF (4*20*512) /* work-jcasc: xf(5) x asplit(4) */"""))

C.append((r"""    int setmax;
    long samp[4], hitE[4], hitC[4], escp[4];
} CascState;
static CascState *casc_new(int setmax){
    CascState *s=calloc(1,sizeof(CascState));
    s->setmax=setmax;
    for(int l=0;l<2;l++){
        s->set[l]=calloc((size_t)CASC_NCLS*setmax,2);
        s->sz[l]=calloc(CASC_NCLS,1);
        s->esc[l]=malloc((size_t)CASC_NCLS*2);
        s->tree[l]=malloc((size_t)CASC_NCLS*24*2);
        for(int i=0;i<CASC_NCLS;i++) s->esc[l][i]=2048;
        for(size_t i=0;i<(size_t)CASC_NCLS*24;i++) s->tree[l][i]=2048;
    }
    return s;
}""",
r"""    int setmax,ncls;
    long samp[4], hitE[4], hitC[4], escp[4];
} CascState;
static CascState *casc_new_n(int setmax,int ncls){
    CascState *s=calloc(1,sizeof(CascState));
    s->setmax=setmax; s->ncls=ncls;
    for(int l=0;l<2;l++){
        s->set[l]=calloc((size_t)ncls*setmax,2);
        s->sz[l]=calloc(ncls,1);
        s->esc[l]=malloc((size_t)ncls*2);
        s->tree[l]=malloc((size_t)ncls*24*2);
        for(int i=0;i<ncls;i++) s->esc[l][i]=2048;
        for(size_t i=0;i<(size_t)ncls*24;i++) s->tree[l][i]=2048;
    }
    return s;
}
static CascState *casc_new(int setmax){
    return casc_new_n(setmax,CASC_NCLS);
}"""))

C.append((r"""    if(c->asplit<0||c->asplit>3||c->warm<0||c->warm>3) return 0;""",
r"""    if(c->asplit<0||c->asplit>3||c->warm<0||c->warm>3) return 0;
    if(c->xfsplit<0||c->xfsplit>1) return 0;"""))

C.append((r"""static int casc_cls(const CascCfg*c,int layer,int ch,int cur[4],int gb){
    int kv=casc_keyval(c,layer,ch,cur,gb);
    if(kv<0) return -1;
    int asp=0;
    if(ch>0){
        if(c->asplit==1) asp=alpha_bucket(cur[0]);
        else if(c->asplit==2) asp=cur[0]!=0;
        else if(c->asplit==3) asp=cur[0]==0?0:cur[0]==255?2:1;
    }
    return ((ch*4)+asp)*512+kv;
}""",
r"""static int casc_cls(const CascCfg*c,int layer,int ch,int cur[4],int gb,
                    int xf){
    int kv=casc_keyval(c,layer,ch,cur,gb);
    if(kv<0) return -1;
    int asp=0;
    if(ch>0){
        if(c->asplit==1) asp=alpha_bucket(cur[0]);
        else if(c->asplit==2) asp=cur[0]!=0;
        else if(c->asplit==3) asp=cur[0]==0?0:cur[0]==255?2:1;
    }
    if(c->xfsplit){
        if(xf<0)xf=0; if(xf>4)xf=4;
        return ((ch*20)+(xf*4+asp))*512+kv;
    }
    return ((ch*4)+asp)*512+kv;
}"""))

# generalized enc sample: leaf mult/flag in host cost + coding + warm.
# r = res_coded-off (host space), m = zigzag(q), div = !(r%mult).
C.append((r"""static int casc_enc_sample(CascState*s,const CascCfg*c,Enc*ed,uint16_t*P,
                           int m,int val,int ch,int cur[4],int gb,
                           int host_adapt){
    int clsE=casc_cls(c,0,ch,cur,gb), clsC=casc_cls(c,1,ch,cur,gb);""",
r"""static int casc_enc_sample2(CascState*s,const CascCfg*c,Enc*ed,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int r,int m,int val,int ch,int cur[4],
                            int gb,int xf,int host_adapt){
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);"""))

C.append((r"""    int res_cost=img3_residual_cost_q8(P,m);""",
r"""    int res_cost=img3_residual_cost_q8(P,m);
    int div=(mult>1&&!(r%mult));
    if(mult>1) res_cost+=img3_bit_cost_q8(*flag_prob,div);"""))

C.append((r"""    g_adapt_shift=host_adapt;
    if(best==0) enc_residualD2(ed,P,m);
    else if(c->warm&1) img3_residual_adapt(P,m);""",
r"""    g_adapt_shift=host_adapt;
    if(best==0){ enc_residualD2(ed,P,m);
                 if(mult>1) enc_bit(ed,flag_prob,div); }
    else if(c->warm&1){ img3_residual_adapt(P,m);
        if(mult>1) img3_prob_adapt(flag_prob,div); }"""))

# wrapper restoring old signature (D / J-core hosts, xf=1 subtract-green)
C.append((r"""static int casc_dec_exp_capped(Dec*d,uint16_t*P,int maxv,const CascCfg*c){""",
r"""static int casc_enc_sample(CascState*s,const CascCfg*c,Enc*ed,uint16_t*P,
                           int m,int val,int ch,int cur[4],int gb,
                           int host_adapt){
    return casc_enc_sample2(s,c,ed,P,NULL,1,0,m,val,ch,cur,gb,1,
                            host_adapt);
}
static int casc_dec_exp_capped(Dec*d,uint16_t*P,int maxv,const CascCfg*c){"""))

# generalized dec sample
C.append((r"""static int casc_dec_sample(CascState*s,const CascCfg*c,Dec*dd,uint16_t*P,
                           int pred,int sign,int ch,int cur[4],int gb,
                           int host_adapt,int*val_out,int*res_out){
    int clsE=casc_cls(c,0,ch,cur,gb), clsC=casc_cls(c,1,ch,cur,gb);""",
r"""static int casc_dec_sample2(CascState*s,const CascCfg*c,Dec*dd,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int off,int pred,int sign,int ch,
                            int cur[4],int gb,int xf,int host_adapt,
                            int*val_out,int*res_out){
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);"""))

C.append((r"""    g_adapt_shift=host_adapt;
    int res=(val-pred)*sign;
    if(!path){
        int m=dec_residualD2(dd,P);
        res=(m%2==0)?m/2:-(m/2)-1;
        val=pred+res*sign;
    } else if(c->warm&1){
        int m=res>=0?res*2:-res*2-1;
        img3_residual_adapt(P,m);
    }""",
r"""    g_adapt_shift=host_adapt;
    int res=(val-pred)*sign;
    if(!path){
        int m=dec_residualD2(dd,P);
        int q=(m%2==0)?m/2:-(m/2)-1;
        if(mult>1){
            int div=dec_bit(dd,flag_prob);
            res=off+(div?q*mult:q);
        } else res=off+q;
        val=pred+res*sign;
    } else if(c->warm&1){
        int r=res-off,div=(mult>1&&!(r%mult));
        int q=div?r/mult:r;
        int m=q>=0?q*2:-q*2-1;
        img3_residual_adapt(P,m);
        if(mult>1) img3_prob_adapt(flag_prob,div);
    }"""))

C.append((r"""static void casc_debug_stats(const char*tag,const CascCfg*c,CascState*s){""",
r"""static int casc_dec_sample(CascState*s,const CascCfg*c,Dec*dd,uint16_t*P,
                           int pred,int sign,int ch,int cur[4],int gb,
                           int host_adapt,int*val_out,int*res_out){
    return casc_dec_sample2(s,c,dd,P,NULL,1,0,pred,sign,ch,cur,gb,1,
                            host_adapt,val_out,res_out);
}
static void casc_debug_stats(const char*tag,const CascCfg*c,CascState*s){"""))

# jcasc wrappers appended at end of cascade.inc.c
C.append((r"""    return c.host==0?casc_decode_d(data+8,len-8,px,w,h,&c)
                    :casc_decode_j(data+8,len-8,px,w,h,&c);
}""",
r"""    return c.host==0?casc_decode_d(data+8,len-8,px,w,h,&c)
                    :casc_decode_j(data+8,len-8,px,w,h,&c);
}

/* ---- work-jcasc: cascade core hosted in full Mode J ----
   cur[] semantics follow the group's RCT (xf): ch1 is G under
   subtract-green (exact-G cascade), Y/R/B under other RCTs; classes
   optionally split by xf so sets never mix channel semantics.
   Key modes are the cascade family above (2 exact-first default). */
static void *jcasc_new(int setmax,int xfsplit){
    return casc_new_n(setmax,xfsplit?CASC_NCLS_XF:CASC_NCLS);
}
static void jcasc_free(void *st){ casc_free((CascState*)st); }
static int jcasc_enc_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,Enc *enc,uint16_t *P,uint16_t *flag_prob,
    int mult,int r,int val,int ch,int cur[4],int gb,int xf,
    int host_adapt){
    CascCfg c={1,key,64,casc_adapt,0,asplit,warm,0,0,xfsplit};
    int div=(mult>1&&!(r%mult));
    int q=div?r/mult:r;
    int m=q>=0?q*2:-q*2-1;
    return casc_enc_sample2((CascState*)st,&c,enc,P,flag_prob,mult,r,m,
                            val,ch,cur,gb,xf,host_adapt);
}
static int jcasc_dec_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,Dec *dec,uint16_t *P,uint16_t *flag_prob,
    int mult,int pred,int sign,int off,int ch,int cur[4],int gb,
    int xf,int host_adapt,int *val_out,int *res_out){
    CascCfg c={1,key,64,casc_adapt,0,asplit,warm,0,0,xfsplit};
    return casc_dec_sample2((CascState*)st,&c,dec,P,flag_prob,mult,off,
                            pred,sign,ch,cur,gb,xf,host_adapt,
                            val_out,res_out);
}
static void jcasc_stats(void *st,int key){
    CascCfg c={1,key,64,4,0,0,2,0,0,0};
    casc_debug_stats("enc-jfull",&c,(CascState*)st);
}"""))

# ---- escaped-only leaf/cluster stats (encoder-only selection) ----
H.append((r"""                 casc_warm,casc_xfsplit; } JCcfg;""",
r"""                 casc_warm,casc_xfsplit,casc_escstats; } JCcfg;"""))
H.append((r"""static int g_jcasc_mask_ovr=-1, g_jcasc_xf_ovr=-1, g_jcasc_hyst_ovr=-1;""",
r"""static int g_jcasc_mask_ovr=-1, g_jcasc_xf_ovr=-1, g_jcasc_hyst_ovr=-1;
static int g_jcasc_escstats_ovr=-1;"""))
H.append((r"""    c.casc_asplit=0; c.casc_warm=2; c.casc_xfsplit=1;""",
r"""    c.casc_asplit=0; c.casc_warm=2; c.casc_xfsplit=1;
    c.casc_escstats=hp_env_int("HP_JCASC_ESCSTATS",0);
    if(g_jcasc_escstats_ovr>=0) c.casc_escstats=g_jcasc_escstats_ovr;"""))
H.append((r"""static void jcasc_stats(void *st,int key);""",
r"""static void jcasc_stats(void *st,int key);
static int jcasc_sim_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,uint16_t *P,uint16_t *flag_prob,int mult,
    int r,int val,int ch,int cur[4],int gb,int xf,int host_adapt);"""))
H.append((r"""    if((mode==1||mode==2)&&c->casc_key>0)
        s->casc_state=jcasc_new(c->casc_setmax,c->casc_xfsplit);""",
r"""    uint16_t *simP=NULL,*simFlag=NULL;
    if((mode==1||mode==2)&&c->casc_key>0)
        s->casc_state=jcasc_new(c->casc_setmax,c->casc_xfsplit);
    if(mode==0&&c->casc_key>0&&c->casc_escstats){
        /* simulate cascade cheaper-of with plain-init host probs;
           leaf/cluster stats then describe escaped residuals only */
        s->casc_state=jcasc_new(c->casc_setmax,c->casc_xfsplit);
        simP=malloc((size_t)s->nctx_eff*24*2);
        simFlag=malloc((size_t)s->nleaf*2);
        for(size_t q=0;q<(size_t)s->nctx_eff*24;q++)simP[q]=2048;
        for(int q=0;q<s->nleaf;q++)simFlag[q]=2048;
    }"""))
H.append((r"""                    if(mode==0){
                        if(s->collect_leaf){""",
r"""                    if(mode==0){
                        int collect=1;
                        if(simP){
                            int path=jcasc_sim_sample(s->casc_state,
                                c->casc_key,c->casc_adapt,c->casc_asplit,
                                c->casc_warm,c->casc_xfsplit,
                                &simP[(size_t)ctx*24],&simFlag[leaf],
                                mult,r,cur[ch],ch,cur,casc_gbv,xf,
                                c->adapt);
                            collect=(path==0);
                        }
                        if(collect&&s->collect_leaf){"""))
H.append((r"""                        if(s->collect_cluster){""",
r"""                        if(collect&&s->collect_cluster){"""))
H.append((r"""    if(s->casc_state){ jcasc_stats(s->casc_state,c->casc_key);
                       jcasc_free(s->casc_state); s->casc_state=NULL; }""",
r"""    if(s->casc_state){ if(mode==1)jcasc_stats(s->casc_state,c->casc_key);
                       jcasc_free(s->casc_state); s->casc_state=NULL; }
    free(simP); free(simFlag);"""))
H.append((r"""casc_fail:
    if(s->casc_state){ jcasc_free(s->casc_state); s->casc_state=NULL; }""",
r"""casc_fail:
    if(s->casc_state){ jcasc_free(s->casc_state); s->casc_state=NULL; }
    free(simP); free(simFlag);"""))
H.append((r"""static uint8_t *jcasc_encode_cfg(uint32_t*px,int w,int h,int mask_dflt,
    int prevmode_ovr,const int casc[6],int mask_ovr,int xf_ovr,
    int hyst_ovr,size_t*out_len){""",
r"""static uint8_t *jcasc_encode_cfg(uint32_t*px,int w,int h,int mask_dflt,
    int prevmode_ovr,const int casc[6],int mask_ovr,int xf_ovr,
    int hyst_ovr,int escstats_ovr,size_t*out_len){"""))
H.append((r"""    g_jcasc_ovr_on=1; g_jcasc_mask_ovr=mask_ovr;
    g_jcasc_xf_ovr=xf_ovr; g_jcasc_hyst_ovr=hyst_ovr;""",
r"""    g_jcasc_ovr_on=1; g_jcasc_mask_ovr=mask_ovr;
    g_jcasc_xf_ovr=xf_ovr; g_jcasc_hyst_ovr=hyst_ovr;
    g_jcasc_escstats_ovr=escstats_ovr;"""))
H.append((r"""    g_jcasc_ovr_on=0; g_jcasc_mask_ovr=-1;
    g_jcasc_xf_ovr=-1; g_jcasc_hyst_ovr=-1;""",
r"""    g_jcasc_ovr_on=0; g_jcasc_mask_ovr=-1;
    g_jcasc_xf_ovr=-1; g_jcasc_hyst_ovr=-1; g_jcasc_escstats_ovr=-1;"""))
H.append((r"""            uint8_t *p=jcasc_encode_cfg(px,w,h,63,-1,casc,-1,-1,-1,&len);""",
r"""            uint8_t *p=jcasc_encode_cfg(px,w,h,63,-1,casc,-1,-1,-1,-1,&len);"""))
H.append((r"""                    /* {prevmode, mask_ovr, xf_ovr, hyst_ovr,
                        key,setmax,casc_adapt,asplit,warm,xfsplit} */
                    static const int jtrials[][10]={
                        {1,-1,-1,-1, 2,64,4,0,2,1},
                    };""",
r"""                    /* {prevmode, mask_ovr, xf_ovr, hyst_ovr,
                        key,setmax,casc_adapt,asplit,warm,xfsplit,
                        escstats} */
                    static const int jtrials[][11]={
                        {1,-1,-1,-1, 2,64,4,0,2,1, 0},
                    };"""))
H.append((r"""                        uint8_t *p=jcasc_encode_cfg(px,w,h,63,t[0],
                            casc,t[1],t[2],t[3],&len);""",
r"""                        uint8_t *p=jcasc_encode_cfg(px,w,h,63,t[0],
                            casc,t[1],t[2],t[3],t[10],&len);"""))

C.append((r"""static int casc_enc_sample2(CascState*s,const CascCfg*c,Enc*ed,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int r,int m,int val,int ch,int cur[4],
                            int gb,int xf,int host_adapt){
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);""",
r"""/* cheaper-of decision shared by encode + stats simulation */
static int casc_decide(CascState*s,const CascCfg*c,uint16_t*P,
                       uint16_t*flag_prob,int mult,int r,int m,int val,
                       int ch,int cur[4],int gb,int xf,
                       int*clsE_out,int*clsC_out,int*bestidx_out,
                       int*nonemptyE_out,int*nonemptyC_out){
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);"""))
C.append((r"""        if(cc<bestcost){ bestcost=cc; best=2; bestidx=idxC; }
    }
    g_adapt_shift=c->casc_adapt;""",
r"""        if(cc<bestcost){ bestcost=cc; best=2; bestidx=idxC; }
    }
    *clsE_out=clsE; *clsC_out=clsC; *bestidx_out=bestidx;
    *nonemptyE_out=nonemptyE; *nonemptyC_out=nonemptyC;
    return best;
}
static int casc_enc_sample2(CascState*s,const CascCfg*c,Enc*ed,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int r,int m,int val,int ch,int cur[4],
                            int gb,int xf,int host_adapt){
    int clsE,clsC,bestidx,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,
                         &clsE,&clsC,&bestidx,&nonemptyE,&nonemptyC);
    int div=(mult>1&&!(r%mult));
    g_adapt_shift=c->casc_adapt;"""))
# sim sample + wrapper, appended after jcasc_stats
C.append((r"""static void jcasc_stats(void *st,int key){
    CascCfg c={1,key,64,4,0,0,2,0,0,0};
    casc_debug_stats("enc-jfull",&c,(CascState*)st);
}""",
r"""static void jcasc_stats(void *st,int key){
    CascCfg c={1,key,64,4,0,0,2,0,0,0};
    casc_debug_stats("enc-jfull",&c,(CascState*)st);
}
/* stats-pass simulation: same decision + prob adaptation as encode,
   no coding. Returns path 0 escape / 1 exact hit / 2 coarse hit. */
static void casc_sim_bit(uint16_t*prob,int bit,const CascCfg*c){
    *prob+=(int)(((bit<<12)-*prob)>>c->casc_adapt);
    if(c->warm&2){ if(*prob<1)*prob=1; if(*prob>4095)*prob=4095; }
    else { if(*prob<16)*prob=16; if(*prob>4080)*prob=4080; }
}
static void casc_sim_exp(uint16_t*P,int m,const CascCfg*c){
    int exp=0; while((1<<(exp+1))<=m) exp++;
    for(int i=0;i<exp;i++) casc_sim_bit(&P[i<10?i:10],1,c);
    casc_sim_bit(&P[exp<10?exp:10],0,c);
    for(int i=exp-1;i>=0;i--)
        casc_sim_bit(&P[12+(i<11?i:11)],(m>>i)&1,c);
}
static int casc_sim_sample(CascState*s,const CascCfg*c,uint16_t*P,
                           uint16_t*flag_prob,int mult,int r,int m,
                           int val,int ch,int cur[4],int gb,int xf,
                           int host_adapt){
    int clsE,clsC,bestidx,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,
                         &clsE,&clsC,&bestidx,&nonemptyE,&nonemptyC);
    int div=(mult>1&&!(r%mult));
    if(nonemptyE) casc_sim_bit(&s->esc[0][clsE],best==1,c);
    if(best==1) casc_sim_exp(s->tree[0]+(size_t)clsE*24,bestidx+1,c);
    else {
        if(nonemptyC) casc_sim_bit(&s->esc[1][clsC],best==2,c);
        if(best==2) casc_sim_exp(s->tree[1]+(size_t)clsC*24,bestidx+1,c);
    }
    g_adapt_shift=host_adapt;
    if(best==0||(c->warm&1)){
        img3_residual_adapt(P,m);
        if(mult>1) img3_prob_adapt(flag_prob,div);
    }
    s->samp[ch]++;
    if(best==1)s->hitE[ch]++; else if(best==2)s->hitC[ch]++;
    else s->escp[ch]++;
    casc_update_one(s,0,clsE,val);
    casc_update_one(s,1,clsC,val);
    return best;
}
static int jcasc_sim_sample(void *st,int key,int casc_adapt,int asplit,
    int warm,int xfsplit,uint16_t *P,uint16_t *flag_prob,int mult,
    int r,int val,int ch,int cur[4],int gb,int xf,int host_adapt){
    CascCfg c={1,key,64,casc_adapt,0,asplit,warm,0,0,xfsplit};
    int div=(mult>1&&!(r%mult));
    int q=div?r/mult:r;
    int m=q>=0?q*2:-q*2-1;
    return casc_sim_sample((CascState*)st,&c,P,flag_prob,mult,r,m,val,
                           ch,cur,gb,xf,host_adapt);
}"""))

# ---- final gate + trial set (from isolation sweep) ----
H.append((r"""                if(go){
                    size_t len=0;
                    uint8_t *p=cascade_encode(px,w,h,&len);""",
r"""                if(go){
                    size_t len=0;
                    uint8_t *p=cascade_encode(px,w,h,&len);
                    g_jcasc_casc_len=p?len:0;"""))
H.append((r"""static int jcasc_enabled(void){""",
r"""static size_t g_jcasc_casc_len=0; /* cascade trial size this encode */
static int jcasc_enabled(void){"""))
H.append((r"""            if(jcasc_enabled()&&g_tier!=2){
                int gate_pct=hp_env_int("HP_JCASC_GATE",25);
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                size_t casc_len=(cand&&cand_hdr3==12)?cand_len:0;
                int go=getenv("HP_JCASC_NOGATE")!=NULL||
                       casc_len>0||
                       (vs_cand_len&&vs_cand_len<=best_len*(100+gate_pct)/100)||
                       (vs2_cand_len&&vs2_cand_len<=best_len*(100+gate_pct)/100);
                if(go&&!getenv("HP_JCASC_NOGATE")&&flat2_cand_len&&
                   flat2_cand_len<=cur_best&&!casc_len) go=0;""",
r"""            if(jcasc_enabled()&&g_tier!=2){
                /* gate (bench-verified): J-host scout hint AND the
                   cascade trial itself within HP_JCASC_GATE% (2) of
                   current best. Alpha frames (D hint) and photo/
                   footage (cascade trial +5..9%) skip: jcasc lost
                   every such isolation. HP_JCASC_NOGATE overrides. */
                int gate_pct=hp_env_int("HP_JCASC_GATE",2);
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                size_t casc_len=g_jcasc_casc_len;
                int go=getenv("HP_JCASC_NOGATE")!=NULL||
                       (g_casc_host_hint==1&&casc_len&&
                        casc_len<=cur_best*(100+gate_pct)/100);"""))
H.append((r"""                    static const int jtrials[][11]={
                        {1,-1,-1,-1, 2,64,4,0,2,1, 0},
                    };
                    int ntr=sizeof(jtrials)/sizeof(jtrials[0]);""",
r"""                    static const int jtrials[][11]={
                        /* cathedral: maxerr+prev, warm1 floor16 */
                        {1,6,1,-1, 2,64,4,0,1,1, 0},
                        /* alpha-photo: grad729-only contexts, warm2 */
                        {0,0,1,-1, 2,64,4,0,2,1, 0},
                        /* archive middle: maxerr+prev, warm2 */
                        {1,6,1,-1, 2,64,4,0,2,1, 0},
                    };
                    int ntr=g_tier==0?3:2;"""))

if __name__ == "__main__":
    src = open(os.path.join(BASE, "holopress6.c")).read()
    out = patch(src, H, "holopress6.c")
    atomic_write(os.path.join(BASE, "holopress6.c"), out)
    src2 = open(os.path.join(BASE, "cascade.inc.c")).read()
    out2 = patch(src2, C, "cascade.inc.c")
    atomic_write(os.path.join(BASE, "cascade.inc.c"), out2)
    print("patched holopress6.c", len(out), "cascade.inc.c", len(out2))
