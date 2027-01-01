/* ---------- hdr[3]=18: fitted predictor inside cascade (work-fitpred)
   Creator: Joshua Garrett Watts / Holowatts. Ideas only (fitted/
   weighted predictor + exact-key membership/escape value sets),
   clean-room integer; no AGPL/GPL/libjxl code.
   Mode P (photo.inc.c) fitted residuals are the cascade ESCAPE path:
   per sample the encoder picks cheaper-of {exact-layer hit} vs
   {coarse-layer hit} vs {escape bits + fitted residual}, estimated
   in Q8 bits from live adaptive esc/tree probs (cascade.inc.c core,
   reused verbatim: CascState sets, casc_cls/casc_keyval on plane
   values cur[4] in xf order, casc_enc/dec_bit/exp) vs empirical
   per-context rANS token cost of the fitted residual. Two streams:
   adaptive-binary decision stream (esc bits + hit indices) and the
   Mode P clustered-rANS stream carrying escape residuals only, in
   sample order (pixel-major, ch 0..3, const planes elided).
   Key modes are cascade's (2 exact-first, 7 alpha-off, 4 ch2/3-only,
   3 exact-prev, 8, 10, 11); generalized to any xf because cur[] is
   plane values: ch1 keyed exact A, ch2/ch3 keyed exact ch1 (G under
   subtract-G, B under subtract-B, ...), coarse = key>>4.
   esc_split: esc/tree prob split by decoder-known property
   (0 none, 1 maxerr-bk4, 2 prevres-bk4, 3 coarse2x2), sets shared.
   Weights shipped zstd-compressed and counted, as Mode P. Decode
   integer-only; header carries every parameter.
   Tournament candidate after Mode P (HP_MERGE4 / HP_FITPRED=1 /
   HP_CAND=fitpred; HP_FITPRED=0 disables; edit tier excluded),
   same B/px gate as photo, never-worse by min-wins append.
   HP_FITPRED_CFG=xf,key,setmax,adapt,asplit,warm,ctx,feat2,esc,K
   forces one config; --only-fitpred isolation. */
typedef struct {
    PhCfg ph;      /* xf, regimes, dirsplit, feat, ctxmode, feat2 */
    int key, setmax, casc_adapt, asplit, warm, esc_split, K;
    int split, signflip, bias, bias_q8;
} FpCfg;
static FpCfg fp_cfg_default(void){
    FpCfg c; c.ph=ph_cfg_default();
    c.key=12; c.setmax=64; c.casc_adapt=4; c.asplit=0; c.warm=2;
    c.esc_split=0; c.K=0; c.split=3; c.signflip=0; c.bias=0;
    c.bias_q8=-256;
    return c;
}
static int fp_escP(const FpCfg*c){
    return c->esc_split==3?4:(c->esc_split==1||c->esc_split==2)?4:1;
}
static int fp_cfg_valid(const FpCfg*c){
    if(c->ph.xf<0||c->ph.xf>4) return 0;
    if(!(c->ph.regimes==1||c->ph.regimes==4||c->ph.regimes==8||
         c->ph.regimes==16)) return 0;
    if(c->ph.dirsplit<0||c->ph.dirsplit>1) return 0;
    if(c->ph.ctxmode<0||c->ph.ctxmode>12) return 0;
    if(c->ph.feat2<0||c->ph.feat2>31) return 0;
    if(c->key<0||c->key>17||c->key==9) return 0;
    if(c->setmax!=8&&c->setmax!=16&&c->setmax!=32&&c->setmax!=64&&
       c->setmax!=128) return 0;
    if(c->casc_adapt<1||c->casc_adapt>8) return 0;
    if(c->asplit<0||c->asplit>3||c->warm<0||c->warm>3) return 0;
    if(c->esc_split<0||c->esc_split>3) return 0;
    if(c->split<1||c->split>3||c->signflip<0||c->signflip>1||
       c->bias<0||c->bias>1) return 0;
    if(c->bias_q8<-1024||c->bias_q8>1024||(c->bias_q8&15)) return 0;
    return 1;
}
/* Extended keys (>=12, fitpred-only; 0..11 delegate to cascade):
   12 ch2/3 exact-prev only (ch0/ch1 off)
   13 ch0 gb, ch1 off, ch2 exact ch1, ch3 exact ch2
   14 ch0/ch1 off, ch2 exact ch1, ch3 exact pair(ch1,ch2) hash512,
      coarse ch3 = exact ch2
   15 ch0/ch1 off, ch2 exact pair(ch0,ch1) hash512 (coarse exact ch1),
      ch3 exact pair(ch1,ch2) hash512 (coarse exact ch2)
   16 ch0 off, ch1 exact ch0, ch2 pair(ch0,ch1), ch3 pair(ch1,ch2)
   17 ch0/ch1 off, ch2 pair(ch0,ch1), ch3 exact ch2
   Pair-hash classes merge by hash only; set values stay exact, so
   collisions cost index bits, never correctness. */
static int fp_hash512(int a,int b){
    unsigned x=(unsigned)(a+512)*2654435761u^(unsigned)(b+512)*40503u;
    x^=x>>13; x*=0x5bd1e995u; x^=x>>15;
    return (int)(x&511);
}
static int fp_keyval(const CascCfg*c,int layer,int ch,int cur[4],int gb){
    int key=c->key;
    if(key<12) return casc_keyval(c,layer,ch,cur,gb);
    if(ch==0) return (key==13&&!layer)?gb:-1;
    if(ch==1){
        if(key!=16) return -1;
        return layer?(cur[0]>>4):cur[0];
    }
    if(ch==2){
        if(key==15||key==16||key==17)
            return layer?cur[1]:fp_hash512(cur[0],cur[1]);
        return layer?(cur[1]>>4):cur[1];
    }
    /* ch==3 */
    if(key==14||key==15||key==16)
        return layer?((cur[2]+256<0)?0:(cur[2]+256>511)?511:cur[2]+256)
                    :fp_hash512(cur[1],cur[2]);
    if(!layer){ int k=cur[2]+256; return k<0?0:k>511?511:k; }
    { int k=(cur[2]+256)>>4; return k<0?0:k>31?31:k; }
}
static int fp_cls(const CascCfg*c,int layer,int ch,int cur[4],int gb){
    int kv=fp_keyval(c,layer,ch,cur,gb);
    if(kv<0) return -1;
    int asp=0;
    if(ch>0){
        if(c->asplit==1) asp=alpha_bucket(cur[0]);
        else if(c->asplit==2) asp=cur[0]!=0;
        else if(c->asplit==3) asp=cur[0]==0?0:cur[0]==255?2:1;
    }
    return ((ch*4)+asp)*512+kv;
}
static CascCfg fp_casc_cfg(const FpCfg*c){
    CascCfg cc={1,c->key,c->setmax,c->casc_adapt,0,c->asplit,c->warm,
                0,0,0};
    return cc;
}
/* esc property from decoder-known residuals (mirrors cascgctx) */
static int fp_esc_prop(const FpCfg*c,const int16_t*res_prev,
                       const int16_t*res_cur,int w,int x,int y,int ch,
                       size_t i){
    if(!c->esc_split) return 0;
    int maxerr=0;
    if(res_cur){
        int e;
        e=x?abs(res_cur[i-1]):0; if(e>maxerr)maxerr=e;
        e=y?abs(res_cur[i-w]):0; if(e>maxerr)maxerr=e;
        e=(x&&y)?abs(res_cur[i-w-1]):0; if(e>maxerr)maxerr=e;
        e=(y&&x+1<w)?abs(res_cur[i-w+1]):0; if(e>maxerr)maxerr=e;
    }
    int maxb=err_bucket(maxerr);
    int prevb=(ch>0&&res_prev)?err_bucket(abs(res_prev[i])):0;
    if(c->esc_split==1) return maxb;
    if(c->esc_split==2) return prevb;
    return (maxb>=2)*2+(prevb>=2);
}
/* shadow prob adaptation identical to casc_enc_bit (no coding) */
static void fp_sim_bit(uint16_t*prob,int bit,const CascCfg*c){
    *prob+=(int)(((bit<<12)-*prob)>>c->casc_adapt);
    int lo=(c->warm&2)?1:16, hi=(c->warm&2)?4095:4080;
    if(*prob<lo)*prob=(uint16_t)lo; if(*prob>hi)*prob=(uint16_t)hi;
}
static void fp_sim_exp(uint16_t*P,int m,const CascCfg*c){
    int exp=0; while((1<<(exp+1))<=m)exp++;
    for(int i=0;i<exp;i++)fp_sim_bit(&P[i<10?i:10],1,c);
    fp_sim_bit(&P[exp<10?exp:10],0,c);
    for(int i=exp-1;i>=0;i--)fp_sim_bit(&P[12+(i<11?i:11)],(m>>i)&1,c);
}
static int g_fp_bias_q8=0;
static int g_fp_trace=0;
/* cheaper-of decision; res_cost_q8 = estimated escape residual cost.
   Returns 0 escape / 1 exact hit / 2 coarse hit. */
static int fp_decide(CascState*s,const CascCfg*cc,int res_cost_q8,
                     int val,int ch,int cur[4],int gb,int esc_prop,
                     int*clsE_out,int*clsC_out,int*eE_out,int*eC_out,
                     int*bestidx_out,int*cost_out){
    int clsE=fp_cls(cc,0,ch,cur,gb), clsC=fp_cls(cc,1,ch,cur,gb);
    int eE=clsE>=0?clsE*s->escP+esc_prop:-1;
    int eC=clsC>=0?clsC*s->escP+esc_prop:-1;
    int idxE=clsE>=0?casc_find(s,0,clsE,val):-1;
    int idxC=clsC>=0?casc_find(s,1,clsC,val):-1;
    int nonemptyE=clsE>=0&&s->sz[0][clsE]>0;
    int nonemptyC=clsC>=0&&s->sz[1][clsC]>0;
    int bias=g_fp_bias_q8;
    int pre=nonemptyE?img3_bit_cost_q8(s->esc[0][eE],0):0;
    int best=0,bestidx=-1;
    int bestcost=pre+(nonemptyC?img3_bit_cost_q8(s->esc[1][eC],0):0)
                 +res_cost_q8;
    if(nonemptyE&&idxE>=0){
        int cst=img3_bit_cost_q8(s->esc[0][eE],1)
               +img3_exp_cost_q8(s->tree[0]+(size_t)eE*24,idxE+1);
        if(cst+bias<bestcost){ bestcost=cst; best=1; bestidx=idxE; }
    }
    if(nonemptyC&&idxC>=0){
        int cst=pre+img3_bit_cost_q8(s->esc[1][eC],1)
               +img3_exp_cost_q8(s->tree[1]+(size_t)eC*24,idxC+1);
        if(cst+bias<bestcost){ bestcost=cst; best=2; bestidx=idxC; }
    }
    *clsE_out=clsE; *clsC_out=clsC; *eE_out=eE; *eC_out=eC;
    *bestidx_out=bestidx; *cost_out=bestcost;
    return best;
}
/* Finish one variant on a prepared fit. est_only (out_len NULL):
   simulate decisions, *est_out = estimated total bytes. Full:
   decision stream + rANS escape stream, *out_len set. */
static uint8_t*fp_finish(PhPrep*p,const FpCfg*fc,size_t*out_len,
                         double*est_out){
    const PhCfg*c=&fc->ph;
    int w=p->w,h=p->h; size_t n=(size_t)w*h;
    int m=ph_nfeat(c)+1,nreg=ph_nreg(c);
    int cpc=ph_ctx_per_ch(c), nctx=4*cpc;
    CascCfg cc=fp_casc_cfg(fc);
    int alpha_res=fc->split==1?24:fc->split==3?80:44;
    /* working residuals; bias variant recomputes sequentially */
    int16_t*RES[4]; int8_t*off=NULL;
    for(int ch=0;ch<4;ch++){ RES[ch]=malloc(n*2);
        memcpy(RES[ch],p->res[ch],n*2); }
    if(fc->bias){
        off=calloc(nctx,1);
        for(int ch=0;ch<4;ch++){
            if(p->const_mask&(1<<ch))continue;
            long *sum=calloc(cpc,sizeof(long));
            long *cnt=calloc(cpc,sizeof(long));
            for(size_t i=0;i<n;i++){
                int x=(int)(i%w),y=(int)(i/w);
                PhPx o; ph_pixel(c,p->planes,ch?RES[ch-1]:NULL,RES[ch],
                                 p->medres[ch],ch>1?RES[ch-2]:NULL,
                                 w,h,x,y,ch,&o);
                sum[o.ctxbase]+=RES[ch][i]; cnt[o.ctxbase]++;
            }
            for(int q=0;q<cpc;q++){
                long v=cnt[q]?(sum[q]>=0?(sum[q]+cnt[q]/2)/(cnt[q]+16)
                                        :(sum[q]-cnt[q]/2)/(cnt[q]+16)):0;
                if(v>16)v=16; if(v<-16)v=-16;
                off[ch*cpc+q]=(int8_t)v;
            }
            free(sum);free(cnt);
            int16_t*pl=p->planes[ch];
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){ size_t i=(size_t)y*w+x;
                PhPx o; ph_pixel(c,p->planes,ch?RES[ch-1]:NULL,RES[ch],
                                 p->medres[ch],ch>1?RES[ch-2]:NULL,
                                 w,h,x,y,ch,&o);
                int pred=ph_predict(c,p->wts+((size_t)ch*nreg+o.regime)*m,&o)
                         +off[ch*cpc+o.ctxbase];
                RES[ch][i]=(int16_t)(pl[i]-pred);
            }
        }
    }
    /* empirical per-ctx token counts over ALL fitted residuals:
       escape cost estimate for the decision (encoder-only) */
    int *res_cnt_all=calloc((size_t)nctx*alpha_res,sizeof(int));
    int sv_split=g_hyb_split,sv_gctx=g_gctx,sv_tree=g_tree,
        sv_ad=g_adapter_used,sv_tp=g_tilepred,sv_pal=g_palette,
        sv_cs=g_copy_sep,sv_nb=g_nbucket,sv_ctx4=g_ctx4,
        sv_pred=g_pred,sv_xf=g_xform,sv_cb=g_cache_bits,sv_mtf=g_mtf_size;
    g_hyb_split=fc->split; g_gctx=0; g_tree=0; g_adapter_used=0;
    g_tilepred=0; g_palette=0; g_copy_sep=0; g_nbucket=4; g_ctx4=1;
    g_pred=0; g_xform=c->xf>2?2:c->xf; g_cache_bits=10; g_mtf_size=64;
    for(size_t i=0;i<n;i++){
        int x=(int)(i%w),y=(int)(i/w);
        for(int ch=0;ch<4;ch++){
            if(p->const_mask&(1<<ch))continue;
            PhPx o; ph_pixel(c,p->planes,ch?RES[ch-1]:NULL,RES[ch],
                             p->medres[ch],ch>1?RES[ch-2]:NULL,
                             w,h,x,y,ch,&o);
            int r=RES[ch][i]*(fc->signflip?o.sign:1);
            int mm=r>=0?r*2:-r*2-1;
            uint32_t ex;int nb;int t=hyb_token(mm,&ex,&nb);
            res_cnt_all[(size_t)(ch*cpc+o.ctxbase)*alpha_res+t]++;
        }
    }
    /* weights blob (counted in both est and full) */
    int nch_live=0; for(int ch=0;ch<4;ch++)
        if(!(p->const_mask&(1<<ch)))nch_live++;
    size_t wraw_len=(size_t)nch_live*nreg*m*2+(fc->bias?nctx:0);
    uint8_t*wraw=malloc(wraw_len?wraw_len:1); size_t wp=0;
    for(int ch=0;ch<4;ch++){ if(p->const_mask&(1<<ch))continue;
        memcpy(wraw+wp,p->wts+(size_t)ch*nreg*m,(size_t)nreg*m*2);
        wp+=(size_t)nreg*m*2; }
    if(fc->bias){ memcpy(wraw+wp,off,nctx); wp+=nctx; }
    size_t wzcap=ZSTD_compressBound(wraw_len?wraw_len:1);
    uint8_t*wz=malloc(wzcap);
    size_t wzlen=ZSTD_compress(wz,wzcap,wraw,wraw_len,19);
    free(wraw);
    /* main pass: decisions (+ escape symbol collection when full) */
    CascState *cs=casc_new(fc->setmax,fp_escP(fc));
    g_fp_bias_q8=hp_env_int("HP_FP_BIAS_Q8",fc->bias_q8);
    g_fp_trace=getenv("HP_FP_TRACE")!=NULL;
    g_adapt_shift=fc->casc_adapt;
    if(g_esc_on&&out_len) esc_bit_reset();
    Enc ed={0}; ed.range=0xFFFFFFFFu; ed.cache=0; ed.cache_len=1;
    int *res_cnt=calloc((size_t)nctx*alpha_res,sizeof(int));
    ASym*syms=NULL; Extra*extras=NULL; size_t nsym=0,nextra=0;
    if(out_len){
        syms=malloc(sizeof(ASym)*(n*4+8));
        extras=malloc(sizeof(Extra)*(n*4+8));
    }
    double est_bits=0;
    long stat_hit[4]={0,0,0,0},stat_esc[4]={0,0,0,0};
    double stat_bits[4]={0,0,0,0};
    for(size_t i=0;i<n;i++){
        int x=(int)(i%w),y=(int)(i/w);
        int cur[4]={p->planes[0][i],p->planes[1][i],
                    p->planes[2][i],p->planes[3][i]};
        int gb=casc_gb(p->planes[0],w,x,y,i);
        for(int ch=0;ch<4;ch++){
            if(p->const_mask&(1<<ch))continue;
            PhPx o; ph_pixel(c,p->planes,ch?RES[ch-1]:NULL,RES[ch],
                             p->medres[ch],ch>1?RES[ch-2]:NULL,
                             w,h,x,y,ch,&o);
            int r=RES[ch][i]*(fc->signflip?o.sign:1);
            int mm=r>=0?r*2:-r*2-1;
            uint32_t ex;int nb;int t=hyb_token(mm,&ex,&nb);
            int ctx=ch*cpc+o.ctxbase;
            long tot=0; for(int q=0;q<alpha_res;q++)
                tot+=res_cnt_all[(size_t)ctx*alpha_res+q];
            double rcost=-log2((res_cnt_all[(size_t)ctx*alpha_res+t]
                                 +0.25)/(tot+0.25*alpha_res))+nb;
            int res_q8=(int)(rcost*256+0.5);
            int esc_prop=fp_esc_prop(fc,ch?RES[ch-1]:NULL,RES[ch],
                                     w,x,y,ch,i);
            g_esc_sp_ch=ch;
            g_esc_sp_ch_hash[ch]=esc_hash32(
                (uint32_t)(o.base+512)*0x9E3779B1u^
                (uint32_t)o.act*0x85EBCA6Bu^(uint32_t)o.regime*0xC2B2AE35u^
                (uint32_t)o.ctxbase*0x27D4EB2Fu^(uint32_t)ch);
            g_esc_sp1=g_esc_sp_ch_hash[ch]; g_esc_sp_ch_hash[4]=g_esc_sp1;
            int clsE,clsC,eE,eC,bestidx,cost_q8;
            int best=fp_decide(cs,&cc,res_q8,cur[ch],ch,cur,gb,esc_prop,
                               &clsE,&clsC,&eE,&eC,&bestidx,&cost_q8);
            int nonemptyE=clsE>=0&&cs->sz[0][clsE]>0;
            int nonemptyC=clsC>=0&&cs->sz[1][clsC]>0;
            if(out_len){
                if(nonemptyE)
                    casc_enc_bit(&ed,&cs->esc[0][eE],best==1,&cc);
                if(best==1)
                    casc_enc_exp(&ed,cs->tree[0]+(size_t)eE*24,
                                 bestidx+1,&cc);
                else {
                    if(nonemptyC)
                        casc_enc_bit(&ed,&cs->esc[1][eC],best==2,&cc);
                    if(best==2)
                        casc_enc_exp(&ed,cs->tree[1]+(size_t)eC*24,
                                     bestidx+1,&cc);
                }
            } else {
                if(nonemptyE) fp_sim_bit(&cs->esc[0][eE],best==1,&cc);
                if(best==1) fp_sim_exp(cs->tree[0]+(size_t)eE*24,
                                       bestidx+1,&cc);
                else {
                    if(nonemptyC) fp_sim_bit(&cs->esc[1][eC],best==2,&cc);
                    if(best==2) fp_sim_exp(cs->tree[1]+(size_t)eC*24,
                                           bestidx+1,&cc);
                }
                est_bits+=cost_q8/256.0;
                stat_bits[ch]+=cost_q8/256.0;
            }
            if(g_fp_trace&&i<120)
                fprintf(stderr,"ENC i=%zu ch=%d val=%d r=%d ctx=%d best=%d idx=%d\n",
                        i,ch,cur[ch],r,ctx,best,bestidx);
            if(best){ stat_hit[ch]++; }
            else {
                stat_esc[ch]++;
                if(out_len){
                    syms[nsym].sym=(uint16_t)t; syms[nsym].small=-1;
                    syms[nsym].ctx=ctx; syms[nsym].prop=1; nsym++; /* escmix hybrid */
                    res_cnt[(size_t)ctx*alpha_res+t]++;
                    if(nb){ extras[nextra].val=ex;
                            extras[nextra].nbits=(uint8_t)nb; nextra++; }
                }
            }
            casc_update_one(cs,0,clsE,cur[ch]);
            casc_update_one(cs,1,clsC,cur[ch]);
        }
    }
    if(getenv("HP_FP_STATS"))
        fprintf(stderr,"fp stats xf%d key%d ctx%d esc%d hit=%ld,%ld,%ld,%ld "
                "esc=%ld,%ld,%ld,%ld bits=%.0f,%.0f,%.0f,%.0f\n",
                c->xf,fc->key,c->ctxmode,fc->esc_split,
                stat_hit[0],stat_hit[1],stat_hit[2],stat_hit[3],
                stat_esc[0],stat_esc[1],stat_esc[2],stat_esc[3],
                stat_bits[0],stat_bits[1],stat_bits[2],stat_bits[3]);
    casc_free(cs);
    g_adapt_shift=5;
    free(res_cnt_all);
    uint8_t*out=NULL;
    if(est_out&&!out_len){
        /* + header/weights/ans-cluster overhead allowance */
        *est_out=est_bits/8.0+wzlen+9+24+64;
    }
    if(out_len){
        for(int k=0;k<5;k++) enc_shift(&ed);
        size_t ans_len=0; uint8_t*ans=NULL;
        if(fc->K>0){
            ans=ans_build(syms,nsym,res_cnt,nctx,alpha_res,NULL,0,
                          extras,nextra,NULL,0,fc->K,&ans_len);
        } else {
            static const int Ks[4]={24,32,48,64};
            int nseed=hp_env_int("HP_PHOTO_SEEDS",2);
            for(int ki=0;ki<4;ki++)for(int sd=0;sd<nseed;sd++){
                char buf[16]; snprintf(buf,sizeof(buf),"%d",sd);
                setenv("HP_CLUSTER_SEED",buf,1);
                size_t len; uint8_t*pp=ans_build(syms,nsym,res_cnt,nctx,
                    alpha_res,NULL,0,extras,nextra,NULL,0,Ks[ki],&len);
                if(!ans||len<ans_len){free(ans);ans=pp;ans_len=len;}
                else free(pp);
            }
            unsetenv("HP_CLUSTER_SEED");
        }
        size_t total=20+8+4+wzlen+4+ed.out_len+ans_len;
        out=malloc(total); size_t op=0;
        out[op++]=1;
        out[op++]=(uint8_t)c->xf;
        out[op++]=(uint8_t)c->regimes;
        out[op++]=(uint8_t)c->dirsplit;
        out[op++]=(uint8_t)c->feat;
        out[op++]=(uint8_t)c->ctxmode;
        out[op++]=(uint8_t)p->const_mask;
        out[op++]=(uint8_t)c->feat2;
        out[op++]=(uint8_t)fc->key;
        out[op++]=(uint8_t)fc->setmax;
        out[op++]=(uint8_t)fc->casc_adapt;
        out[op++]=(uint8_t)fc->asplit;
        out[op++]=(uint8_t)fc->warm;
        out[op++]=(uint8_t)fc->esc_split;
        out[op++]=(uint8_t)fc->split;
        out[op++]=(uint8_t)fc->signflip;
        out[op++]=(uint8_t)fc->bias;
        out[op++]=(uint8_t)(fc->bias_q8/16);
        out[op++]=0;out[op++]=0;
        for(int ch=0;ch<4;ch++){ memcpy(out+op,&p->const_val[ch],2); op+=2; }
        uint32_t wz32=(uint32_t)wzlen; memcpy(out+op,&wz32,4); op+=4;
        memcpy(out+op,wz,wzlen); op+=wzlen;
        uint32_t dec32=(uint32_t)ed.out_len; memcpy(out+op,&dec32,4); op+=4;
        memcpy(out+op,ed.out,ed.out_len); op+=ed.out_len;
        memcpy(out+op,ans,ans_len); op+=ans_len;
        free(ans);
        *out_len=op;
        if(est_out)*est_out=(double)op+9;
    }
    free(ed.out);
    g_hyb_split=sv_split;g_gctx=sv_gctx;g_tree=sv_tree;
    g_adapter_used=sv_ad;g_tilepred=sv_tp;g_palette=sv_pal;
    g_copy_sep=sv_cs;g_nbucket=sv_nb;g_ctx4=sv_ctx4;
    g_pred=sv_pred;g_xform=sv_xf;g_cache_bits=sv_cb;g_mtf_size=sv_mtf;
    free(res_cnt);free(syms);free(extras);free(wz);
    for(int ch=0;ch<4;ch++)free(RES[ch]);
    free(off);
    return out;
}
static int fp_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    if(len<32||data[0]!=1)return 1;
    FpCfg fc=fp_cfg_default();
    fc.ph.xf=data[1];fc.ph.regimes=data[2];fc.ph.dirsplit=data[3];
    fc.ph.feat=data[4];fc.ph.ctxmode=data[5];
    int const_mask=data[6];
    fc.ph.feat2=data[7];
    fc.key=data[8];fc.setmax=data[9];fc.casc_adapt=data[10];
    fc.asplit=data[11];fc.warm=data[12];fc.esc_split=data[13];
    fc.split=data[14];fc.signflip=data[15];fc.bias=data[16];
    fc.bias_q8=(int)(int8_t)data[17]*16;
    if(!fp_cfg_valid(&fc)||(const_mask&~15))return 1;
    for(int q=18;q<20;q++)if(data[q])return 1;
    const PhCfg*c=&fc.ph;
    int16_t const_val[4];
    for(int ch=0;ch<4;ch++)memcpy(&const_val[ch],data+20+ch*2,2);
    uint32_t wzlen; memcpy(&wzlen,data+28,4);
    if(32+(size_t)wzlen+4>len)return 1;
    int m=ph_nfeat(c)+1,nreg=ph_nreg(c);
    int cpc=ph_ctx_per_ch(c),nctx=4*cpc;
    int nch_live=0;for(int ch=0;ch<4;ch++)if(!(const_mask&(1<<ch)))nch_live++;
    size_t wraw_len=(size_t)nch_live*nreg*m*2+(fc.bias?nctx:0);
    uint8_t*wraw=malloc(wraw_len?wraw_len:1);
    if(wraw_len&&ZSTD_isError(ZSTD_decompress(wraw,wraw_len,data+32,wzlen))){
        free(wraw);return 1; }
    int16_t*wts=calloc((size_t)4*nreg*m,2);
    int8_t*off=NULL;
    { size_t wp=0;
      for(int ch=0;ch<4;ch++){ if(const_mask&(1<<ch))continue;
          memcpy(wts+(size_t)ch*nreg*m,wraw+wp,(size_t)nreg*m*2);
          wp+=(size_t)nreg*m*2; }
      if(fc.bias){ off=malloc(nctx); memcpy(off,wraw+wp,nctx); } }
    free(wraw);
    uint32_t declen; memcpy(&declen,data+32+wzlen,4);
    if(32+(size_t)wzlen+4+declen>len){free(wts);return 1;}
    AnsPayload ap;
    if(!ans_parse(data+36+wzlen+declen,len-36-wzlen-declen,&ap)){
        free(wts);return 1;}
    if(ap.nctx!=nctx){free(wts);return 1;}
    for(int i=0;i<ap.nctx;i++)if(ap.assign[i]>=ap.Kc){free(wts);return 1;}
    size_t n=(size_t)w*h;
    int16_t*planes[4];int16_t*res[4];int16_t*medres[4];
    for(int ch=0;ch<4;ch++){
        planes[ch]=calloc(n,2);res[ch]=calloc(n,2);medres[ch]=calloc(n,2);
        if(const_mask&(1<<ch))
            for(size_t i=0;i<n;i++)planes[ch][i]=const_val[ch];
    }
    CascCfg cc=fp_casc_cfg(&fc);
    CascState *cs=casc_new(fc.setmax,fp_escP(&fc));
    Dec dd; dec_init(&dd,data+36+wzlen,declen);
    g_fp_trace=getenv("HP_FP_TRACE")!=NULL;
    g_adapt_shift=fc.casc_adapt;
    RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;
    BitRd br={ap.extra,0,ap.extra_len};
    int rc=0;
    int x=0,y=0;
    for(size_t i=0;i<n&&!rc;i++){
        int cur[4]={planes[0][i],planes[1][i],planes[2][i],planes[3][i]};
        int gb=casc_gb(planes[0],w,x,y,i);
        for(int ch=0;ch<4;ch++){
            if(const_mask&(1<<ch)){ cur[ch]=planes[ch][i]; continue; }
            PhPx o; ph_pixel(c,planes,ch?res[ch-1]:NULL,res[ch],
                             medres[ch],ch>1?res[ch-2]:NULL,
                             w,h,x,y,ch,&o);
            int pred=ph_predict(c,wts+((size_t)ch*nreg+o.regime)*m,&o)
                     +(fc.bias?off[ch*cpc+o.ctxbase]:0);
            int esc_prop=fp_esc_prop(&fc,ch?res[ch-1]:NULL,res[ch],
                                     w,x,y,ch,i);
            g_esc_sp_ch=ch;
            g_esc_sp_ch_hash[ch]=esc_hash32(
                (uint32_t)(o.base+512)*0x9E3779B1u^
                (uint32_t)o.act*0x85EBCA6Bu^(uint32_t)o.regime*0xC2B2AE35u^
                (uint32_t)o.ctxbase*0x27D4EB2Fu^(uint32_t)ch);
            g_esc_sp1=g_esc_sp_ch_hash[ch]; g_esc_sp_ch_hash[4]=g_esc_sp1;
            int clsE=fp_cls(&cc,0,ch,cur,gb);
            int clsC=fp_cls(&cc,1,ch,cur,gb);
            int eE=clsE>=0?clsE*cs->escP+esc_prop:-1;
            int eC=clsC>=0?clsC*cs->escP+esc_prop:-1;
            int val=0,path=0;
            if(clsE>=0&&cs->sz[0][clsE]>0&&
               casc_dec_bit(&dd,&cs->esc[0][eE],&cc)){
                int idx1=casc_dec_exp_capped(&dd,cs->tree[0]+(size_t)eE*24,
                                             fc.setmax,&cc);
                if(idx1<1||idx1>cs->sz[0][clsE]){ if(getenv("HP_FP_DEBUG"))fprintf(stderr,"fpdec bad idxE i=%zu ch=%d idx=%d sz=%d\n",i,ch,idx1,cs->sz[0][clsE]); rc=1; break; }
                val=cs->set[0][(size_t)clsE*fc.setmax+(idx1-1)];
                path=1;
            } else if(clsC>=0&&cs->sz[1][clsC]>0&&
                      casc_dec_bit(&dd,&cs->esc[1][eC],&cc)){
                int idx1=casc_dec_exp_capped(&dd,cs->tree[1]+(size_t)eC*24,
                                             fc.setmax,&cc);
                if(idx1<1||idx1>cs->sz[1][clsC]){ if(getenv("HP_FP_DEBUG"))fprintf(stderr,"fpdec bad idxC i=%zu ch=%d idx=%d sz=%d\n",i,ch,idx1,cs->sz[1][clsC]); rc=1; break; }
                val=cs->set[1][(size_t)clsC*fc.setmax+(idx1-1)];
                path=2;
            }
            if(!path){
                int ctx=ch*cpc+o.ctxbase;
                g_esc_ctx=ctx; g_esc_hyb=1;
                int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctx]]);
                int mm=hyb_decode(t,&br);
                int r=(mm&1)?-(mm/2)-1:mm/2;
                if(fc.signflip)r*=o.sign;
                val=pred+r;
            }
            if(g_fp_trace&&i<120)
                fprintf(stderr,"DEC i=%zu ch=%d val=%d pred=%d ctx=%d path=%d\n",
                        i,ch,val,pred,o.ctxbase,path);
            if(ch<2?(val<0||val>255):(val<-255||val>255)){ if(getenv("HP_FP_DEBUG"))fprintf(stderr,"fpdec bad val i=%zu x=%d y=%d ch=%d val=%d pred=%d path=%d ctx=%d\n",i,x,y,ch,val,pred,path,o.ctxbase); rc=1; break; }
            cur[ch]=val;
            planes[ch][i]=(int16_t)val;
            res[ch][i]=(int16_t)(val-pred);
            medres[ch][i]=(int16_t)(val-o.base);
            casc_update_one(cs,0,clsE,val);
            casc_update_one(cs,1,clsC,val);
        }
        if(++x==w){x=0;y++;}
    }
    g_adapt_shift=5;
    if(!rc)for(size_t i=0;i<n;i++)px[i]=ph_px(planes,i,c->xf);
    for(int ch=0;ch<4;ch++){free(planes[ch]);free(res[ch]);free(medres[ch]);}
    casc_free(cs);
    free(wts); free(off);
    return rc;
}
/* HP_FITPRED_CFG="xf,key,setmax,adapt,asplit,warm,ctx,feat2,esc,K,
   split,signflip,bias" */
static FpCfg fp_cfg_env(int*present){
    FpCfg fc=fp_cfg_default(); *present=0;
    const char*e=getenv("HP_FITPRED_CFG");
    if(!e)return fc;
    *present=1;
    int v[14]; int nv=0;
    const char*p=e;
    while(*p&&nv<14){ v[nv++]=strtol(p,(char**)&p,10); if(*p==',')p++; }
    if(nv>0)fc.ph.xf=v[0]; if(nv>1)fc.key=v[1];
    if(nv>2)fc.setmax=v[2]; if(nv>3)fc.casc_adapt=v[3];
    if(nv>4)fc.asplit=v[4]; if(nv>5)fc.warm=v[5];
    if(nv>6)fc.ph.ctxmode=v[6]; if(nv>7)fc.ph.feat2=v[7];
    if(nv>8)fc.esc_split=v[8]; if(nv>9)fc.K=v[9];
    if(nv>10)fc.split=v[10]; if(nv>11)fc.signflip=v[11];
    if(nv>12)fc.bias=v[12]; if(nv>13)fc.bias_q8=v[13];
    return fc;
}
static int fp_enabled(void){
    const char*e=getenv("HP_FITPRED");
    if(e) return atoi(e)!=0;
    if(getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5"))) return 1;
    const char*c=getenv("HP_CAND");
    return c&&strstr(c,"fitpred")!=NULL;
}
static void fp_fit_env(PhCfg*c){
    if(getenv("HP_FP_REGIMES"))c->regimes=atoi(getenv("HP_FP_REGIMES"));
    if(getenv("HP_FP_QUANT"))c->quant=atoi(getenv("HP_FP_QUANT"));
    if(getenv("HP_FP_RIDGE"))c->ridge=atoi(getenv("HP_FP_RIDGE"));
    if(getenv("HP_FP_FEAT"))c->feat=atoi(getenv("HP_FP_FEAT"));
    if(getenv("HP_FP_DIRSPLIT"))c->dirsplit=atoi(getenv("HP_FP_DIRSPLIT"));
    if(getenv("HP_FP_PASSES"))c->passes=atoi(getenv("HP_FP_PASSES"));
}
static uint8_t*fp_encode(uint32_t*px,int w,int h,size_t*out_len){
    int present; FpCfg ec=fp_cfg_env(&present);
    if(present){
        if(!fp_cfg_valid(&ec)){ *out_len=0; return NULL; }
        ec.ph.passes=g_tier==0?3:2;
        fp_fit_env(&ec.ph);
        PhPrep p; ph_prepare(px,w,h,&ec.ph,&p);
        double est=0;
        uint8_t*out=fp_finish(&p,&ec,out_len,&est);
        fprintf(stderr,"cand fitpred cfg xf%d key%d est=%.0f size=%zu\n",
                ec.ph.xf,ec.key,est,out?*out_len+9:0);
        ph_prep_free(&p);
        return out;
    }
    size_t n=(size_t)w*h;
    int ca=const_alpha(px,n);
    static const int xf_const[3]={1,0,3};
    static const int xf_var[4]={4,2,0,1};
    const int*xfs=ca>=0?xf_const:xf_var;
    int nxf=ca>=0?3:4;
    if(g_tier==1)nxf=2;
    /* scout keys/ctx per prepared xf by decision simulation */
    static const int keys_def[3]={12,3,4};
    int keys[8],nkeys=0;
    const char*ke=getenv("HP_FP_KEYS");
    if(ke){ const char*p=ke;
        while(*p&&nkeys<8){ keys[nkeys++]=strtol(p,(char**)&p,10);
                            if(*p==',')p++; } }
    else { nkeys=g_tier==0?2:1;
           for(int i=0;i<nkeys;i++)keys[i]=keys_def[i]; }
    typedef struct{PhPrep p;FpCfg c;double est;} Sc;
    Sc sc[64]; int nsc=0;
    PhPrep preps[5];
    for(int i=0;i<nxf;i++){
        FpCfg base=fp_cfg_default(); base.ph.xf=xfs[i];
        base.ph.passes=g_tier==0?3:2;
        fp_fit_env(&base.ph);
        if(g_tier==1)base.K=32;
        ph_prepare(px,w,h,&base.ph,&preps[i]);
        static const int ctxs[2]={8,2};
        static const int biases[2]={-256,0};
        int nctxv=g_tier==1?1:2;
        for(int ki=0;ki<nkeys;ki++)for(int ci=0;ci<nctxv;ci++)
        for(int bi=0;bi<2;bi++){
            FpCfg c=base; c.key=keys[ki]; c.ph.ctxmode=ctxs[ci];
            c.bias_q8=biases[bi];
            double est=0;
            fp_finish(&preps[i],&c,NULL,&est);
            sc[nsc].p=preps[i]; sc[nsc].c=c; sc[nsc].est=est; nsc++;
            fprintf(stderr,"cand fitpred scout xf%d key%d ctx%d bias%d est=%.0f\n",
                    c.ph.xf,c.key,c.ph.ctxmode,c.bias_q8,est);
        }
    }
    if(g_tier==0){
        int bi=0; for(int i=1;i<nsc;i++)if(sc[i].est<sc[bi].est)bi=i;
        FpCfg base=fp_cfg_default(); base.ph.xf=sc[bi].c.ph.xf;
        base.ph.feat2=0; base.ph.passes=3;
        fp_fit_env(&base.ph); base.ph.feat2=0;
        ph_prepare(px,w,h,&base.ph,&preps[nxf]);
        static const int ctxs2[2]={8,2};
        static const int biases2[2]={-256,0};
        for(int ki=0;ki<nkeys;ki++)for(int ci=0;ci<2;ci++)
        for(int bi=0;bi<2;bi++){
            FpCfg c=base; c.key=keys[ki]; c.ph.ctxmode=ctxs2[ci];
            c.bias_q8=biases2[bi];
            double est=0;
            fp_finish(&preps[nxf],&c,NULL,&est);
            sc[nsc].p=preps[nxf]; sc[nsc].c=c; sc[nsc].est=est; nsc++;
            fprintf(stderr,"cand fitpred scout xf%d feat2=0 key%d ctx%d bias%d est=%.0f\n",
                    c.ph.xf,c.key,c.ph.ctxmode,c.bias_q8,est);
        }
        nxf++;
    }
    for(int i=0;i<nsc;i++)for(int j=i+1;j<nsc;j++)
        if(sc[j].est<sc[i].est){Sc t=sc[i];sc[i]=sc[j];sc[j]=t;}
    int nfull=g_tier==0?3:1;
    uint8_t*best=NULL;size_t best_len=0;
    for(int i=0;i<nfull&&i<nsc;i++){
        size_t len=0;double est=0;
        uint8_t*out=fp_finish(&sc[i].p,&sc[i].c,&len,&est);
        fprintf(stderr,"cand fitpred size=%zu xf%d key%d ctx%d bias%d feat2%d\n",
                out?len+9:0,sc[i].c.ph.xf,sc[i].c.key,
                sc[i].c.ph.ctxmode,sc[i].c.bias_q8,sc[i].c.ph.feat2);
        if(out&&(!best||len<best_len)){free(best);best=out;best_len=len;}
        else free(out);
    }
    for(int i=0;i<nxf;i++)ph_prep_free(&preps[i]);
    *out_len=best_len;
    return best;
}
