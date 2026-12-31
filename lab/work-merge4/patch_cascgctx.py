#!/usr/bin/env python3
"""work-cascgctx (merge4 chain step 3): gctx contexts in cascade D
 host, renumbered hdr[3]=14 -> 15 (9B payload, byte8 = enum).
Patches CURRENT holopress6.c + cascade.inc.c (after flatdp+jcasc).
Union core: CascCfg {..,gctx,xfsplit}, CascState {ncls,escP},
casc_decide/enc_sample2/dec_sample2 carry esc_prop (jcasc/sim
pass 0, escP=1 there); gctx only in hdr15 payload.
Asserts every hunk, atomic write (tmp + os.replace), re-runnable.
Creator: Joshua Garrett Watts / Holowatts. Ideas only, clean-room integer.
"""
import os

BASE = os.path.dirname(os.path.abspath(__file__))


def patch(src, pairs, name):
    for old, new in pairs:
        assert src.count(old) == 1, (name, old[:90], src.count(old))
        src = src.replace(old, new)
    return src


def atomic(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, path)


# ---------------------------------------------------------------- cascade
casc = open(os.path.join(BASE, "cascade.inc.c")).read()

casc_pairs = [
    # header comment: document the new lane
    (r"""   Env-gated candidate (HP_CASC=1 or HP_CAND contains casc;
   HP_CASC_CFG=host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt
   trials one cfg instead of the default D+J pair; gate + tournament
   in main, never-worse by mode selection). --only-casc isolation. */""",
     r"""   Env-gated candidate (HP_CASC=1 or HP_CAND contains casc;
   HP_CASC_CFG=host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt
   trials one cfg instead of the default D+J pair; gate + tournament
   in main, never-worse by mode selection). --only-casc isolation.
   cascgctx round (work-cascgctx, hdr[3]=15): gctx properties
   (work-gctx: max_error = bucket of max |residual| over W/N/NW/NE
   same channel; prev-residual = bucket of |residual| of previous
   channel same pixel -- channel-major D host has it fully coded,
   errmap[ch-1][i]) added to the D-host (host 0) literal/residual
   coding. cfg field 9 = gctx enum (0 = merge3 cascade exactly,
   8B payload hdr12; >0 = 9B payload hdr15, byte8 = enum):
     eb_src: residual ctx err-bucket source (0 orig W/cross-err,
             1 prev-residual, 2 max_error) -- replacement, nctx same
     n_src:  residual ctx N-err factor source (0 N, 1 max_error,
             2 prev-residual) -- replacement, nctx same
     extra:  extra residual-ctx factor (0 none, 1 maxerr4,
             2 prevres4, 3 maxerr4 x prevres4, 4 coarse2 x coarse2)
     esc:    esc/tree prob split, sets shared (0 none, 1 maxerr4,
             2 prevres4, 3 coarse2 x coarse2, 4 maxerr4 x prevres4)
   enum: 0 off        1 n=maxerr      2 eb=prevres    3 eb=prevres,n=maxerr
         4 extra=max4 5 extra=prev4   6 extra=16      7 extra=coarse4
         8 esc=max4   9 esc=prev4    10 esc=coarse4  11 =3+esc-coarse4
        12 eb=maxerr 13 n=prevres    14 eb=maxerr,n=prevres
        15 =3+extra-coarse4           16 esc=16
        17 =3+esc-max4                18 =3+esc-prev4
        19 n=maxerr+esc-coarse4       20 eb=prevres+esc-coarse4
        21 n=max+esc-max4 22 n=max+esc-prev4 23 n=max+esc16
        24 eb=max+esc-coarse4 25 eb=max,n=max 26 =25+esc-coarse4
        27 n=max+extra-prevres2 28 extra-prevres2
        29 n=max+esc-maxerr2 30 n=max+esc-prevres2 31 =3+esc16
        32 n=max+extra-prevres4 33 eb=max,n=max,esc-max4
        34 n=max+extra-coarse4+esc-coarse4
   extra 5 = prevres2 factor; esc 5/6 = maxerr2/prevres2 split.
        35 eb=max,n=max,esc-prev4 36 =25+esc-maxerr2 37 =25+esc-prevres2
        38 =25+extra-prevres2 39 =25+extra-prevres4
        40 eb=max8,n=max8 41 eb=max,n=max8 42 eb=max8,n=max
        43 =40+esc-coarse4 44 eb=signed-prevres7,n=max
        45 =44+esc-coarse4 46 eb=max,n=prevres8 47 eb=prevres8,n=max
        48 eb=max8,n=max,esc-coarse4 49 eb=max,n=max8,esc-coarse4
   eb_src 3/5 = maxerr8/prevres8 (EB 8), 4 = signed prevres (EB 7,
   serrmap[ch-1]); n_src 3/4 = maxerr8/prevres8 (factor 8).
        50 eb=max,n=fold 51 eb=fold,n=max 52 =50+esc-coarse4
        53 =50+esc-maxerr2 54 eb=max8,n=fold 55 =50+esc-prevres2
        56 eb=max,n=fold,extra-prevres2 57 eb=prevres,n=fold
        58 eb=max,n=prevres-fold... (n_src5=fold factor1; eb_src6=fold
        EB1. g25's two max4 slots are one partition duplicated;
        folding one cuts nctx 4x; fold sizes measured identical.)
        59 =50+esc(maxb>=1) 60 =50+esc(maxb>=3)
        61 eb=maxerr8nbr,n=fold 62 =61+esc-maxerr2
   esc 7/8 = maxb>=1 / maxb>=3 split; eb_src7 = bucket of max |res|
   over 8 neighbors (W + prev row x-2..x+2 + NW/NE incl).
   Buckets err_bucket (0 / <=2 / <=8 / >8, work-gctx); coarse2 =
   bucket>=2. ch0 has no previous channel: prevres bucket 0 there
   (eb replacement keeps orig source on ch0). J host: gctx must be 0
   (it already carries max_error x prev-channel in its ctx).
   Tournament: HP_CASCGCTX=1 adds D-host gctx trials after cascade
   (HP_CASCGCTX_CFGS="g,g" enum list, HP_CASCGCTX_CFG=full 9-field
   single cfg; scout gate in main), never-worse by mode selection. */"""),

    (r"""typedef struct { int host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt,gctx,xfsplit; } CascCfg;""",
     r"""typedef struct { int host,key,setmax,casc_adapt,subcfg,asplit,warm,host_adapt,gctx,xfsplit; } CascCfg;
/* gctx enum -> (eb_src, n_src, extra, esc); see header comment */
static void casc_gctx_params(int g,int*eb,int*n,int*extra,int*esc){
    static const int8_t T[63][4]={
        {0,0,0,0},{0,1,0,0},{1,0,0,0},{1,1,0,0},{0,0,1,0},
        {0,0,2,0},{0,0,3,0},{0,0,4,0},{0,0,0,1},{0,0,0,2},
        {0,0,0,3},{1,1,0,3},{2,0,0,0},{0,2,0,0},{2,2,0,0},
        {1,1,4,0},{0,0,0,4},{1,1,0,1},{1,1,0,2},{0,1,0,3},
        {1,0,0,3},{0,1,0,1},{0,1,0,2},{0,1,0,4},{2,0,0,3},
        {2,1,0,0},{2,1,0,3},{0,1,5,0},{0,0,5,0},{0,1,0,5},
        {0,1,0,6},{1,1,0,4},{0,1,2,0},{2,1,0,1},{0,1,4,3},
        {2,1,0,2},{2,1,0,5},{2,1,0,6},{2,1,5,0},{2,1,2,0},
        {3,3,0,0},{2,3,0,0},{3,1,0,0},{3,3,0,3},{4,1,0,0},
        {4,1,0,3},{2,4,0,0},{5,1,0,0},{3,1,0,3},{2,3,0,3},
        {2,5,0,0},{6,1,0,0},{2,5,0,3},{2,5,0,5},{3,5,0,0},
        {2,5,0,6},{2,5,5,0},{1,5,0,0},{2,5,0,1},
        {2,5,0,7},{2,5,0,8},{7,5,0,0},{7,5,0,5}};
    if(g<0||g>62) g=0;
    *eb=T[g][0]; *n=T[g][1]; *extra=T[g][2]; *esc=T[g][3];
}
static int casc_gctx_escP(int g){
    int eb,n,extra,esc; casc_gctx_params(g,&eb,&n,&extra,&esc);
    return esc==0?1:esc==4?16:(esc>=5&&esc<=8)?2:4;
}
static int casc_gctx_extraP(int g){
    int eb,n,extra,esc; casc_gctx_params(g,&eb,&n,&extra,&esc);
    return extra==0?1:extra==3?16:extra==5?2:4;
}
/* residual ctx count scale vs DState nctx (finer eb/n factors).
   EBorig = (ctx2&6)?7:4; n factor present iff ctxmask&4. Ratios are
   exact: EB in {4,7,8} over EBorig in {4,7} -- eb_src 3/5 (EB8) and
   4 (EB7) are only used with alpha cfg (EBorig 4); guard anyway by
   rounding scale up (ctx space sparse, never out of bounds). */
static int casc_gctx_ctxscale(const CascCfg*c,int ctxmask,int ctx2){
    int eb,n,extra,esc; casc_gctx_params(c->gctx,&eb,&n,&extra,&esc);
    int EB=(eb==3||eb==5)?8:eb==4?7:eb==6?1:(ctx2&6)?7:4;
    int EBo=(ctx2&6)?7:4;
    int nfac=(ctxmask&4)?(n>=3&&n<=4?8:n==5?1:4):1;
    int nfac_o=(ctxmask&4)?4:1;
    /* scale = extraP * EB/EBo * nfac/nfac_o, rounded up */
    long num=(long)casc_gctx_extraP(c->gctx)*EB*nfac;
    long den=(long)EBo*nfac_o;
    return (int)((num+den-1)/den);
}"""),

    (r"""    uint16_t *esc[2];
    uint16_t *tree[2];          /* [2][CASC_NCLS][24] exp-coding probs */
    int setmax,ncls;""",
     r"""    uint16_t *esc[2];           /* [2][CASC_NCLS*escP] */
    uint16_t *tree[2];          /* [2][ncls*escP][24] exp probs */
    int setmax,ncls,escP;"""),

    (r"""static CascState *casc_new_n(int setmax,int ncls){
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
}""",
     r"""static CascState *casc_new_n(int setmax,int ncls,int escP){
    CascState *s=calloc(1,sizeof(CascState));
    s->setmax=setmax; s->ncls=ncls; s->escP=escP;
    for(int l=0;l<2;l++){
        s->set[l]=calloc((size_t)ncls*setmax,2);
        s->sz[l]=calloc(ncls,1);
        s->esc[l]=malloc((size_t)ncls*escP*2);
        s->tree[l]=malloc((size_t)ncls*escP*24*2);
        for(int i=0;i<ncls*escP;i++) s->esc[l][i]=2048;
        for(size_t i=0;i<(size_t)ncls*escP*24;i++) s->tree[l][i]=2048;
    }
    return s;
}
static CascState *casc_new(int setmax,int escP){
    return casc_new_n(setmax,CASC_NCLS,escP);
}"""),

    (r"""    if(c->asplit<0||c->asplit>3||c->warm<0||c->warm>3) return 0;
    if(c->xfsplit<0||c->xfsplit>1) return 0;
    if(c->host_adapt<0||c->host_adapt>8) return 0;
    return 1;""",
     r"""    if(c->asplit<0||c->asplit>3||c->warm<0||c->warm>3) return 0;
    if(c->xfsplit<0||c->xfsplit>1) return 0;
    if(c->host_adapt<0||c->host_adapt>8) return 0;
    if(c->gctx<0||c->gctx>62) return 0;
    if(c->host==1&&c->gctx) return 0; /* J host already has both props */
    if(c->gctx&&c->xfsplit) return 0; /* no payload carries both */
    return 1;"""),

    (r"""static CascCfg casc_cfg_env(void){
    CascCfg c={0,2,64,3,0,0,1,0};
    const char *e=getenv("HP_CASC_CFG");
    if(e){
        int v[8],k=0; const char *p=e;
        while(k<8&&*p){ v[k++]=strtol(p,(char**)&p,10);
                        if(*p==',') p++; }
        if(k>=1)c.host=v[0]; if(k>=2)c.key=v[1]; if(k>=3)c.setmax=v[2];
        if(k>=4)c.casc_adapt=v[3]; if(k>=5)c.subcfg=v[4];
        if(k>=6)c.asplit=v[5]; if(k>=7)c.warm=v[6];
        if(k>=8)c.host_adapt=v[7];
    }
    return c;
}""",
     r"""static CascCfg casc_cfg_env(void){
    CascCfg c={0,2,64,3,0,0,1,0,0,0};
    const char *e=getenv("HP_CASC_CFG");
    if(e){
        int v[9],k=0; const char *p=e;
        while(k<9&&*p){ v[k++]=strtol(p,(char**)&p,10);
                        if(*p==',') p++; }
        if(k>=1)c.host=v[0]; if(k>=2)c.key=v[1]; if(k>=3)c.setmax=v[2];
        if(k>=4)c.casc_adapt=v[3]; if(k>=5)c.subcfg=v[4];
        if(k>=6)c.asplit=v[5]; if(k>=7)c.warm=v[6];
        if(k>=8)c.host_adapt=v[7];
        if(k>=9)c.gctx=v[8];
    }
    return c;
}
static int cascgctx_enabled(void){
    const char *e=getenv("HP_CASCGCTX");
    if(e) return atoi(e)!=0;
    const char *c=getenv("HP_CAND");
    if(!c) return 0;
    size_t nl=8; const char *p=c;
    while(*p){ const char *e2=strchr(p,',');
        size_t l=e2?(size_t)(e2-p):strlen(p);
        if(l==nl&&!strncmp(p,"cascgctx",nl)) return 1;
        if(!e2) break; p=e2+1; }
    return 0;
}"""),

    # union core: esc_prop split through jcasc decide/enc2/dec2.
    # jcasc + sim callers pass esc_prop=0 (their escP=1, eE==clsE).
    (r"""static int casc_decide(CascState*s,const CascCfg*c,uint16_t*P,
                       uint16_t*flag_prob,int mult,int r,int m,int val,
                       int ch,int cur[4],int gb,int xf,
                       int*clsE_out,int*clsC_out,int*bestidx_out,
                       int*nonemptyE_out,int*nonemptyC_out){
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);""",
     r"""static int casc_decide(CascState*s,const CascCfg*c,uint16_t*P,
                       uint16_t*flag_prob,int mult,int r,int m,int val,
                       int ch,int cur[4],int gb,int xf,int esc_prop,
                       int*clsE_out,int*clsC_out,int*eE_out,int*eC_out,
                       int*bestidx_out,
                       int*nonemptyE_out,int*nonemptyC_out){
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);
    int eE=clsE>=0?clsE*s->escP+esc_prop:-1;
    int eC=clsC>=0?clsC*s->escP+esc_prop:-1;"""),
    (r"""    *clsE_out=clsE; *clsC_out=clsC; *bestidx_out=bestidx;""",
     r"""    *clsE_out=clsE; *clsC_out=clsC; *eE_out=eE; *eC_out=eC;
    *bestidx_out=bestidx;"""),
    (r"""static int casc_enc_sample2(CascState*s,const CascCfg*c,Enc*ed,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int r,int m,int val,int ch,int cur[4],
                            int gb,int xf,int host_adapt){
    int clsE,clsC,bestidx,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,
                         &clsE,&clsC,&bestidx,&nonemptyE,&nonemptyC);""",
     r"""static int casc_enc_sample2(CascState*s,const CascCfg*c,Enc*ed,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int r,int m,int val,int ch,int cur[4],
                            int gb,int xf,int host_adapt,int esc_prop){
    int clsE,clsC,eE,eC,bestidx,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,
                         esc_prop,&clsE,&clsC,&eE,&eC,&bestidx,
                         &nonemptyE,&nonemptyC);"""),
    (r"""static int casc_enc_sample(CascState*s,const CascCfg*c,Enc*ed,uint16_t*P,
                           int m,int val,int ch,int cur[4],int gb,
                           int host_adapt){
    return casc_enc_sample2(s,c,ed,P,NULL,1,0,m,val,ch,cur,gb,1,
                            host_adapt);
}""",
     r"""static int casc_enc_sample(CascState*s,const CascCfg*c,Enc*ed,uint16_t*P,
                           int m,int val,int ch,int cur[4],int gb,
                           int host_adapt,int esc_prop){
    return casc_enc_sample2(s,c,ed,P,NULL,1,0,m,val,ch,cur,gb,1,
                            host_adapt,esc_prop);
}"""),
    (r"""    if(nonemptyE) pre+=img3_bit_cost_q8(s->esc[0][clsE],0);
    int bestcost=pre;
    if(nonemptyC) bestcost+=img3_bit_cost_q8(s->esc[1][clsC],0);""",
     r"""    if(nonemptyE) pre+=img3_bit_cost_q8(s->esc[0][eE],0);
    int bestcost=pre;
    if(nonemptyC) bestcost+=img3_bit_cost_q8(s->esc[1][eC],0);"""),
    (r"""        int cc=img3_bit_cost_q8(s->esc[0][clsE],1)
              +img3_exp_cost_q8(s->tree[0]+(size_t)clsE*24,idxE+1);""",
     r"""        int cc=img3_bit_cost_q8(s->esc[0][eE],1)
              +img3_exp_cost_q8(s->tree[0]+(size_t)eE*24,idxE+1);"""),
    (r"""        int cc=pre+img3_bit_cost_q8(s->esc[1][clsC],1)
              +img3_exp_cost_q8(s->tree[1]+(size_t)clsC*24,idxC+1);""",
     r"""        int cc=pre+img3_bit_cost_q8(s->esc[1][eC],1)
              +img3_exp_cost_q8(s->tree[1]+(size_t)eC*24,idxC+1);"""),
    (r"""    if(nonemptyE) casc_enc_bit(ed,&s->esc[0][clsE],best==1,c);
    if(best==1) casc_enc_exp(ed,s->tree[0]+(size_t)clsE*24,bestidx+1,c);
    else {
        if(nonemptyC) casc_enc_bit(ed,&s->esc[1][clsC],best==2,c);
        if(best==2) casc_enc_exp(ed,s->tree[1]+(size_t)clsC*24,bestidx+1,c);
    }""",
     r"""    if(nonemptyE) casc_enc_bit(ed,&s->esc[0][eE],best==1,c);
    if(best==1) casc_enc_exp(ed,s->tree[0]+(size_t)eE*24,bestidx+1,c);
    else {
        if(nonemptyC) casc_enc_bit(ed,&s->esc[1][eC],best==2,c);
        if(best==2) casc_enc_exp(ed,s->tree[1]+(size_t)eC*24,bestidx+1,c);
    }"""),

    # dec_sample2 + wrapper: esc_prop split
    (r"""static int casc_dec_sample2(CascState*s,const CascCfg*c,Dec*dd,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int off,int pred,int sign,int ch,
                            int cur[4],int gb,int xf,int host_adapt,
                            int*val_out,int*res_out){
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);""",
     r"""static int casc_dec_sample2(CascState*s,const CascCfg*c,Dec*dd,
                            uint16_t*P,uint16_t*flag_prob,int mult,
                            int off,int pred,int sign,int ch,
                            int cur[4],int gb,int xf,int host_adapt,
                            int esc_prop,int*val_out,int*res_out){
    int clsE=casc_cls(c,0,ch,cur,gb,xf), clsC=casc_cls(c,1,ch,cur,gb,xf);
    int eE=clsE>=0?clsE*s->escP+esc_prop:-1;
    int eC=clsC>=0?clsC*s->escP+esc_prop:-1;"""),
    (r"""static int casc_dec_sample(CascState*s,const CascCfg*c,Dec*dd,uint16_t*P,
                           int pred,int sign,int ch,int cur[4],int gb,
                           int host_adapt,int*val_out,int*res_out){
    return casc_dec_sample2(s,c,dd,P,NULL,1,0,pred,sign,ch,cur,gb,1,
                            host_adapt,val_out,res_out);
}""",
     r"""static int casc_dec_sample(CascState*s,const CascCfg*c,Dec*dd,uint16_t*P,
                           int pred,int sign,int ch,int cur[4],int gb,
                           int host_adapt,int esc_prop,
                           int*val_out,int*res_out){
    return casc_dec_sample2(s,c,dd,P,NULL,1,0,pred,sign,ch,cur,gb,1,
                            host_adapt,esc_prop,val_out,res_out);
}"""),
    # jcasc callers + sim: esc_prop=0, escP=1
    (r"""    return casc_enc_sample2((CascState*)st,&c,enc,P,flag_prob,mult,r,m,
                            val,ch,cur,gb,xf,host_adapt);""",
     r"""    return casc_enc_sample2((CascState*)st,&c,enc,P,flag_prob,mult,r,m,
                            val,ch,cur,gb,xf,host_adapt,0);"""),
    (r"""    return casc_dec_sample2((CascState*)st,&c,dec,P,flag_prob,mult,off,
                            pred,sign,ch,cur,gb,xf,host_adapt,
                            val_out,res_out);""",
     r"""    return casc_dec_sample2((CascState*)st,&c,dec,P,flag_prob,mult,off,
                            pred,sign,ch,cur,gb,xf,host_adapt,0,
                            val_out,res_out);"""),
    (r"""    int clsE,clsC,bestidx,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,
                         &clsE,&clsC,&bestidx,&nonemptyE,&nonemptyC);
    int div=(mult>1&&!(r%mult));
    if(nonemptyE) casc_sim_bit(&s->esc[0][clsE],best==1,c);
    if(best==1) casc_sim_exp(s->tree[0]+(size_t)clsE*24,bestidx+1,c);
    else {
        if(nonemptyC) casc_sim_bit(&s->esc[1][clsC],best==2,c);
        if(best==2) casc_sim_exp(s->tree[1]+(size_t)clsC*24,bestidx+1,c);
    }""",
     r"""    int clsE,clsC,eE,eC,bestidx,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,0,
                         &clsE,&clsC,&eE,&eC,&bestidx,
                         &nonemptyE,&nonemptyC);
    int div=(mult>1&&!(r%mult));
    if(nonemptyE) casc_sim_bit(&s->esc[0][eE],best==1,c);
    if(best==1) casc_sim_exp(s->tree[0]+(size_t)eE*24,bestidx+1,c);
    else {
        if(nonemptyC) casc_sim_bit(&s->esc[1][eC],best==2,c);
        if(best==2) casc_sim_exp(s->tree[1]+(size_t)eC*24,bestidx+1,c);
    }"""),
    (r"""    return casc_new_n(setmax,xfsplit?CASC_NCLS_XF:CASC_NCLS);""",
     r"""    return casc_new_n(setmax,xfsplit?CASC_NCLS_XF:CASC_NCLS,1);"""),
    (r"""    if(clsE>=0&&s->sz[0][clsE]>0&&casc_dec_bit(dd,&s->esc[0][clsE],c)){
        int idx1=casc_dec_exp_capped(dd,s->tree[0]+(size_t)clsE*24,""",
     r"""    if(clsE>=0&&s->sz[0][clsE]>0&&casc_dec_bit(dd,&s->esc[0][eE],c)){
        int idx1=casc_dec_exp_capped(dd,s->tree[0]+(size_t)eE*24,"""),
    (r"""              casc_dec_bit(dd,&s->esc[1][clsC],c)){
        int idx1=casc_dec_exp_capped(dd,s->tree[1]+(size_t)clsC*24,""",
     r"""              casc_dec_bit(dd,&s->esc[1][eC],c)){
        int idx1=casc_dec_exp_capped(dd,s->tree[1]+(size_t)eC*24,"""),
]

casc = patch(casc, casc_pairs, "cascade-1")

# ---- D host: custom ctx + own probs (extra factor) + esc_prop ----
d_ctx_fn = r"""
/* D-host residual ctx with gctx sources. gctx=0 replicates
   d_ctx_index exactly (verified: isolation size = merge3 cascade D).
   max_error: max |res| W/N/NW/NE same channel (errmap, capped 255;
   bucket thresholds <=8 so cap is invisible). prev-residual:
   errmap[ch-1][i], previous channel fully coded (channel-major);
   ch0 bucket 0. Both decoder-computable: residual known on hits too
   (val-pred), errmap updated after every sample in both. */
static int casc_d_ctx(DState*s,const CascCfg*c,int ch,size_t i,int x,int y,
                      int grad,int mode,int*esc_prop){
    DCfg*cfg=&s->cfg;
    int eb_src,n_src,extra,esc;
    casc_gctx_params(c->gctx,&eb_src,&n_src,&extra,&esc);
    uint8_t*em=s->errmap[ch];
    int ew=x?em[i-1]:0, en=y?em[i-s->w]:0,
        enw=(x&&y)?em[i-s->w-1]:0, ene=(y&&x+1<s->w)?em[i-s->w+1]:en;
    int maxerr=ew; if(en>maxerr)maxerr=en;
    if(enw>maxerr)maxerr=enw; if(ene>maxerr)maxerr=ene;
    int maxb=err_bucket(maxerr);
    int prevb=ch>0?err_bucket(s->errmap[ch-1][i]):0;
    int EB=(eb_src==3||eb_src==5)?8:eb_src==4?7:eb_src==6?1
          :(cfg->ctx2&6)?7:4;
    int eb;
    if(eb_src==6) eb=0;
    else if(eb_src==1&&ch>0) eb=prevb;
    else if(eb_src==2) eb=maxb;
    else if(eb_src==7){
        int m8=maxerr;
        if(y){ if(x>=2&&em[i-s->w-2]>m8)m8=em[i-s->w-2];
               if(x+2<s->w&&em[i-s->w+2]>m8)m8=em[i-s->w+2]; }
        eb=err_bucket(m8);
    }
    else if(eb_src==3) eb=cj_errb(maxerr,8);
    else if(eb_src==5) eb=ch>0?cj_errb(s->errmap[ch-1][i],8):0;
    else if(eb_src==4){
        int sr=ch>0?s->serrmap[ch-1][i]:s->prev_sres[ch];
        int mb=sr==0?0:(abs(sr)<=2?1:abs(sr)<=8?2:3);
        eb=3+(sr>0?mb:-mb);
    }
    else if(cfg->ctx2&6){
        int sr=(cfg->ctx2&4)&&ch>0 ? s->serrmap[ch==1?0:1][i]
                                   : s->prev_sres[ch];
        int mb=sr==0?0:(abs(sr)<=2?1:abs(sr)<=8?2:3);
        eb=3+(sr>0?mb:-mb);
    } else {
        int esrc=s->prev_err[ch];
        if((cfg->ctxmask&32)&&ch>0) esrc=s->errmap[ch==1?0:1][i];
        eb=err_bucket(esrc);
    }
    int ctx=grad*EB+eb;
    if(cfg->ctxmask&64){
        int aw=x?s->planes[0][i-1]:0, an=y?s->planes[0][i-s->w]:0;
        int ac=ch==0?((x&&y)?s->planes[0][i-s->w-1]:0):s->planes[0][i];
        ctx=ctx*8+((ac==0)?4:0)+((aw==0)?2:0)+((an==0)?1:0);
    } else if(cfg->ctxmask&2){
        int av=ch==0?(x?s->planes[0][i-1]:0):s->planes[0][i];
        ctx=ctx*4+alpha_bucket(av);
    }
    if(cfg->ctxmask&4){
        if(n_src==5){ /* folded: no factor */ }
        else if(n_src>=3){
            int nb=n_src==3?cj_errb(maxerr,8)
                   :(ch>0?cj_errb(s->errmap[ch-1][i],8):0);
            ctx=ctx*8+nb;
        } else {
            int nb=n_src==1?maxb:n_src==2?prevb:err_bucket(en);
            ctx=ctx*4+nb;
        }
    }
    if(cfg->ctxmask&16) ctx=ctx*8+mode;
    if(extra==1) ctx=ctx*4+maxb;
    else if(extra==2) ctx=ctx*4+prevb;
    else if(extra==3) ctx=ctx*16+maxb*4+prevb;
    else if(extra==4) ctx=ctx*4+(maxb>=2)*2+(prevb>=2);
    else if(extra==5) ctx=ctx*2+(prevb>=2);
    *esc_prop=esc==1?maxb:esc==2?prevb:esc==3?(maxb>=2)*2+(prevb>=2)
             :esc==4?maxb*4+prevb:esc==5?(maxb>=2):esc==6?(prevb>=2)
             :esc==7?(maxb>=1):esc==8?(maxb>=3):0;
    return ctx;
}
"""
casc_pairs2 = [
    (r"""/* ---- host 0: Mode D+ channel-major ---- */""",
     d_ctx_fn + r"""/* ---- host 0: Mode D+ channel-major ---- */"""),

    # D encode
    (r"""    CascState *cs=casc_new(c->setmax);
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    g_adapt_shift=host_adapt;
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);""",
     r"""    CascState *cs=casc_new(c->setmax,casc_gctx_escP(c->gctx));
    int nctx_eff=s.nctx*casc_gctx_ctxscale(c,cfg.ctxmask,cfg.ctx2);
    uint16_t *probs=calloc((size_t)NCH*nctx_eff*NBIT,2);
    uint8_t *touched=calloc((size_t)NCH*nctx_eff,1);
    if(!probs||!touched){ fprintf(stderr,"cascgctx alloc failed\n");
                          exit(1); }
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    g_adapt_shift=host_adapt;
    for(int ch=0;ch<NCH;ch++){
        d_choose_modes(&s,&ed,ch);"""),
    (r"""            int ctx=d_ctx_index(&s,ch,i,x,y,grad,mode);
            if(s.lazy&&!s.touched[(size_t)ch*s.nctx+ctx]){
                s.touched[(size_t)ch*s.nctx+ctx]=1;
                uint16_t *P0=&s.probs[((size_t)ch*s.nctx+ctx)*NBIT];
                for(int q=0;q<NBIT;q++)P0[q]=2048; }
            uint16_t *P=&s.probs[((size_t)ch*s.nctx+ctx)*NBIT];
            int cur[4]={s.planes[0][i],s.planes[1][i],
                        s.planes[2][i],s.planes[3][i]};
            int gb=casc_gb(s.planes[0],w,x,y,i);
            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,host_adapt);""",
     r"""            int esc_prop;
            int ctx=casc_d_ctx(&s,c,ch,i,x,y,grad,mode,&esc_prop);
            if(!touched[(size_t)ch*nctx_eff+ctx]){
                touched[(size_t)ch*nctx_eff+ctx]=1;
                uint16_t *P0=&probs[((size_t)ch*nctx_eff+ctx)*NBIT];
                for(int q=0;q<NBIT;q++)P0[q]=2048; }
            uint16_t *P=&probs[((size_t)ch*nctx_eff+ctx)*NBIT];
            int cur[4]={s.planes[0][i],s.planes[1][i],
                        s.planes[2][i],s.planes[3][i]};
            int gb=casc_gb(s.planes[0],w,x,y,i);
            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,host_adapt,
                            esc_prop);"""),
    (r"""    casc_debug_stats("enc-d",c,cs);
    casc_free(cs); d_state_free(&s);""",
     r"""    casc_debug_stats("enc-d",c,cs);
    free(probs); free(touched);
    casc_free(cs); d_state_free(&s);"""),

    # D decode
    (r"""    DState s; d_state_init(&s,&cfg,w,h);
    CascState *cs=casc_new(c->setmax);
    Dec dd; dec_init(&dd,data,len);""",
     r"""    DState s; d_state_init(&s,&cfg,w,h);
    CascState *cs=casc_new(c->setmax,casc_gctx_escP(c->gctx));
    int nctx_eff=s.nctx*casc_gctx_ctxscale(c,cfg.ctxmask,cfg.ctx2);
    uint16_t *probs=calloc((size_t)NCH*nctx_eff*NBIT,2);
    uint8_t *touched=calloc((size_t)NCH*nctx_eff,1);
    if(!probs||!touched){ casc_free(cs); d_state_free(&s); return -1; }
    Dec dd; dec_init(&dd,data,len);"""),
    (r"""            int ctx=d_ctx_index(&s,ch,i,x,y,grad,mode);
            if(s.lazy&&!s.touched[(size_t)ch*s.nctx+ctx]){
                s.touched[(size_t)ch*s.nctx+ctx]=1;
                uint16_t *P0=&s.probs[((size_t)ch*s.nctx+ctx)*NBIT];
                for(int q=0;q<NBIT;q++)P0[q]=2048; }
            uint16_t *P=&s.probs[((size_t)ch*s.nctx+ctx)*NBIT];
            int cur[4]={s.planes[0][i],s.planes[1][i],
                        s.planes[2][i],s.planes[3][i]};
            int gb=casc_gb(s.planes[0],w,x,y,i);
            int val,res;
            if(casc_dec_sample(cs,c,&dd,P,pred,sign,ch,cur,gb,
                               host_adapt,&val,&res)){ rc=-1; break; }""",
     r"""            int esc_prop;
            int ctx=casc_d_ctx(&s,c,ch,i,x,y,grad,mode,&esc_prop);
            if(!touched[(size_t)ch*nctx_eff+ctx]){
                touched[(size_t)ch*nctx_eff+ctx]=1;
                uint16_t *P0=&probs[((size_t)ch*nctx_eff+ctx)*NBIT];
                for(int q=0;q<NBIT;q++)P0[q]=2048; }
            uint16_t *P=&probs[((size_t)ch*nctx_eff+ctx)*NBIT];
            int cur[4]={s.planes[0][i],s.planes[1][i],
                        s.planes[2][i],s.planes[3][i]};
            int gb=casc_gb(s.planes[0],w,x,y,i);
            int val,res;
            if(casc_dec_sample(cs,c,&dd,P,pred,sign,ch,cur,gb,
                               host_adapt,esc_prop,&val,&res)){
                rc=-1; break; }"""),
    (r"""    if(!rc) for(size_t i=0;i<s.n;i++)
        px[i]=planes_to_px_x(s.planes,i,cfg.xf);
    casc_free(cs); d_state_free(&s);
    return rc;
}""",
     r"""    if(!rc) for(size_t i=0;i<s.n;i++)
        px[i]=planes_to_px_x(s.planes,i,cfg.xf);
    free(probs); free(touched);
    casc_free(cs); d_state_free(&s);
    return rc;
}"""),

    # J host: escP=1, esc_prop=0 (gctx invalid there)
    (r"""    casc_j_choose_modes(&s);
    CascState *cs=casc_new(c->setmax);""",
     r"""    casc_j_choose_modes(&s);
    CascState *cs=casc_new(c->setmax,1);"""),
    (r"""            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,s.host_adapt);""",
     r"""            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,s.host_adapt,0);"""),
    (r"""    CascJ s; casc_j_init(&s,c,w,h,1);
    CascState *cs=casc_new(c->setmax);""",
     r"""    CascJ s; casc_j_init(&s,c,w,h,1);
    CascState *cs=casc_new(c->setmax,1);"""),
    (r"""            if(casc_dec_sample(cs,c,&dd,P,pred,sign,ch,cur,gb,
                               s.host_adapt,&val,&res)){ rc=-1; break; }""",
     r"""            if(casc_dec_sample(cs,c,&dd,P,pred,sign,ch,cur,gb,
                               s.host_adapt,0,&val,&res)){ rc=-1; break; }"""),

    # payload wrapper: 9th byte when gctx
    (r"""    uint8_t *out=malloc(len+8);
    out[0]=(uint8_t)c->host; out[1]=(uint8_t)c->key;
    out[2]=(uint8_t)c->setmax; out[3]=(uint8_t)c->casc_adapt;
    out[4]=(uint8_t)c->subcfg; out[5]=(uint8_t)c->asplit;
    out[6]=(uint8_t)c->warm; out[7]=(uint8_t)c->host_adapt;
    memcpy(out+8,body,len); free(body);
    *out_len=len+8;
    return out;""",
     r"""    int hdrlen=c->gctx?9:8;
    uint8_t *out=malloc(len+hdrlen);
    out[0]=(uint8_t)c->host; out[1]=(uint8_t)c->key;
    out[2]=(uint8_t)c->setmax; out[3]=(uint8_t)c->casc_adapt;
    out[4]=(uint8_t)c->subcfg; out[5]=(uint8_t)c->asplit;
    out[6]=(uint8_t)c->warm; out[7]=(uint8_t)c->host_adapt;
    if(c->gctx) out[8]=(uint8_t)c->gctx;
    memcpy(out+hdrlen,body,len); free(body);
    *out_len=len+hdrlen;
    return out;"""),

    (r"""static const CascCfg casc_trial_cfgs[2]={
    {0,3,64,2,0,1,3,3},   /* D+ host, exact-prev cascade, alpha-split */
    {1,2,64,4,1,0,2,0},   /* J-core host, exact-first, prev-residual */
};""",
     r"""static const CascCfg casc_trial_cfgs[2]={
    {0,3,64,2,0,1,3,3,0,0}, /* D+ host, exact-prev cascade, alpha-split */
    {1,2,64,4,1,0,2,0,0,0}, /* J-core host, exact-first, prev-residual */
};
/* cascgctx tournament trials: D trial cfg + gctx enum(s).
   Default list "62,53" on D trial cfg with host_adapt=4, set from
   work-cascgctx sweep (RESULTS.md);
   HP_CASCGCTX_CFGS="g,g" overrides, HP_CASCGCTX_CFG=9-field single. */
static uint8_t *cascade_gctx_encode(uint32_t*px,int w,int h,
                                    size_t*out_len){
    const char *full=getenv("HP_CASCGCTX_CFG");
    if(full){
        CascCfg c={0,3,64,2,0,1,3,3,0,0};
        int v[9],k=0; const char *p=full;
        while(k<9&&*p){ v[k++]=strtol(p,(char**)&p,10);
                        if(*p==',') p++; }
        if(k>=1)c.host=v[0]; if(k>=2)c.key=v[1]; if(k>=3)c.setmax=v[2];
        if(k>=4)c.casc_adapt=v[3]; if(k>=5)c.subcfg=v[4];
        if(k>=6)c.asplit=v[5]; if(k>=7)c.warm=v[6];
        if(k>=8)c.host_adapt=v[7]; if(k>=9)c.gctx=v[8];
        uint8_t *p2=cascade_encode_cfg(px,w,h,&c,out_len);
        fprintf(stderr,"cand cascgctx cfg gctx%d size=%zu\n",
                c.gctx,p2?*out_len+9:0);
        return p2;
    }
    const char *list=getenv("HP_CASCGCTX_CFGS");
    if(!list) list="62,53";
    char buf[96]; snprintf(buf,sizeof(buf),"%s",list);
    uint8_t *best=NULL; size_t best_len=0;
    for(char *tok=strtok(buf,",");tok;tok=strtok(NULL,",")){
        CascCfg c=casc_trial_cfgs[0];
        c.host_adapt=4; /* gctx ctx: slower host adapt wins (sweep);
                           g0/host4 loses, interaction not retune */
        c.gctx=atoi(tok);
        size_t len=0;
        uint8_t *p=cascade_encode_cfg(px,w,h,&c,&len);
        fprintf(stderr,"cand cascgctx gctx%d size=%zu\n",
                c.gctx,p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best;
}"""),

    (r"""static int cascade_decode(const uint8_t*data,size_t len,uint32_t*px,
                          int w,int h){
    if(len<8) return -1;
    CascCfg c={data[0],data[1],data[2],data[3],
               data[4],data[5],data[6],data[7]};
    if(!casc_cfg_valid(&c)) return -1;
    return c.host==0?casc_decode_d(data+8,len-8,px,w,h,&c)
                    :casc_decode_j(data+8,len-8,px,w,h,&c);
}""",
     r"""static int cascade_decode(const uint8_t*data,size_t len,uint32_t*px,
                          int w,int h,int has_gctx){
    int hdrlen=has_gctx?9:8;
    if(len<(size_t)hdrlen) return -1;
    CascCfg c={data[0],data[1],data[2],data[3],
               data[4],data[5],data[6],data[7],
               has_gctx?data[8]:0,0};
    if(has_gctx&&!c.gctx) return -1; /* hdr15 must carry a real enum */
    if(!casc_cfg_valid(&c)) return -1;
    return c.host==0?casc_decode_d(data+hdrlen,len-hdrlen,px,w,h,&c)
                    :casc_decode_j(data+hdrlen,len-hdrlen,px,w,h,&c);
}"""),
    (r"""static uint8_t *cascade_encode_cfg(uint32_t*px,int w,int h,
                                   const CascCfg*c,size_t*out_len){
    if(!casc_cfg_valid(c)){ *out_len=0; return NULL; }""",
     r"""static uint8_t *cascade_encode_cfg(uint32_t*px,int w,int h,
                                   const CascCfg*c,size_t*out_len){
    /* hdr12/15 payloads carry no xfsplit (jcasc hdr14 only) */
    if(!casc_cfg_valid(c)||c->xfsplit){ *out_len=0; return NULL; }"""),
]
casc = patch(casc, casc_pairs2, "cascade-2")
atomic(os.path.join(BASE, "cascade.inc.c"), casc)

# ------------------------------------------------------------------- main
main = open(os.path.join(BASE, "holopress6.c")).read()
main_pairs = [
    (r"""   HP_VS2_FUSED_GATE% of tournament best; cascade gate
   HP_CASC_GATE% on vs/VS2 size vs best; flat2 var44 (pal16384)
   skipped when uniq<=4096. cand_hdr8 reset on every candidate win.""",
     r"""   HP_VS2_FUSED_GATE% of tournament best; cascade gate
   HP_CASC_GATE% on vs/VS2 size vs best; flat2 var44 (pal16384)
   skipped when uniq<=4096. cand_hdr8 reset on every candidate win.
   cascgctx round (work-cascgctx, hdr[3]=15): gctx max_error /
   prev-residual contexts in cascade D host (see cascade.inc.c);
   HP_CASCGCTX=1 adds D-host trials after cascade, scout-gated
   (D host hint only; J-winning items measured losing), never-worse."""),
    (r"""            uint8_t hdr[9]={'H','P','6',12,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-casc host%d key%d size %zu\n",
                    cc.host,cc.key,len+9);""",
     r"""            uint8_t hdr[9]={'H','P','6',(uint8_t)(cc.gctx?15:12),
                            (uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-casc host%d key%d gctx%d size %zu\n",
                    cc.host,cc.key,cc.gctx,len+9);"""),
    (r"""                if(go){
                    size_t len=0;
                    uint8_t *p=cascade_encode(px,w,h,&len);
                    g_jcasc_casc_len=p?len:0;
                    fprintf(stderr,"cand casc size=%zu\n",p?len+9:0);
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=12; cand_hdr8=0;
                        cand_name="casc"; }
                    else free(p);
                }""",
     r"""                if(go){
                    size_t len=0;
                    uint8_t *p=cascade_encode(px,w,h,&len);
                    g_jcasc_casc_len=p?len:0;
                    fprintf(stderr,"cand casc size=%zu\n",p?len+9:0);
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=12; cand_hdr8=0;
                        cand_name="casc"; }
                    else free(p);
                }
                /* cascgctx: D-host gctx trials. Scout: D host hint
                   only (alpha frames). Cascade-J-winning items
                   (alpha-photo/cathedral) measured D+gctx trials
                   losing by 25-38% -- pure CPU waste, gated out;
                   HP_CASCGCTX_NOGATE forces. Never-worse:
                   appended after cascade, min wins. */
                if(cascgctx_enabled()&&go&&
                   (getenv("HP_CASCGCTX_NOGATE")||
                    g_casc_host_hint==0)){
                    size_t len=0;
                    uint8_t *p=cascade_gctx_encode(px,w,h,&len);
                    fprintf(stderr,"cand cascgctx size=%zu\n",
                            p?len+9:0);
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=15; cand_hdr8=0;
                        cand_name="cascgctx"; }
                    else free(p);
                }"""),
    (r"""        if(hdr[3]==12){ /* exact-G cascade in D+/J host (work-cascade) */
            if(cascade_decode(data,len,px,w,h)){
                fprintf(stderr,"cascade decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }""",
     r"""        if(hdr[3]==12||hdr[3]==15){ /* cascade D+/J host; 15 = +gctx
                                       D-host contexts (work-cascgctx) */
            if(cascade_decode(data,len,px,w,h,hdr[3]==15)){
                fprintf(stderr,"cascade decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }"""),
]
main = patch(main, main_pairs, "main")
atomic(os.path.join(BASE, "holopress6.c"), main)
print("patched cascade.inc.c + holopress6.c OK")
