/* ---------- value sets in Mode G literal path (work-vs2, hdr[3]=11) ----
   Clean-room membership/escape model hosted where Mode G already wins:
   G prep (match/cache/MTF candidates, tile predictors) + DP optimal
   parse + clustered rANS for token/match/cache/sym/copy symbols and
   literal escape residuals. Literal pixels code channels in a chosen
   order; per channel a binary membership stream offers a decoder-
   derived value set (MTF, keyed by previously coded channels exact or
   coarse, neighbor set, or cascades). Encoder picks per sample the
   cheaper of {membership+index} vs {escape+ANS residual} by estimated
   bits, so a hit is never forced. Sets update after every decoded
   pixel (or literal-only, flag) identically in encoder/decoder; zero
   transmitted set. Per-tile trial: tile bitmap shipped (counted),
   tile kept only if simulated literal saving >= 0.5% of tile literal
   residual cost. All decode arithmetic integer; every parameter in
   payload header. Env-gated candidate (HP_VS2 / HP_CAND=vs2), trial-
   encoded in tournament, never-worse by mode selection.
   Combine round (work-combine): fused gctx contexts inside VS2 residual
   coding (cfg field 9 / payload byte 7: 0 off, 1 maxerr, 2 prevres,
   4 maxerr+prevres; prevres = previous coded channel, decoder-
   computable in literal order). HP_COMBINE=1 enables VS2 + fused
   default trials (maxerr-only, measured) alongside plain;
   HP_VS2_GCTX=0/1/<enum> overrides. Never-worse by trial selection. */
typedef struct { int order,key,setmax,tile,upd_lit,adapt,iter,ksweep,gctx; } Vs2Cfg;
/* order table: xf, plane order[4]. Planes: xf0 A,Y,Co,Cg; xf1 A,G,R-G,B-G;
   xf2 A,R,G,B. Plane1 always coded before planes 2/3 (bucket rule). */
static const int vs2_orders[7][5]={
    {0,0,1,2,3}, /* 0 A,Y,Co,Cg (G baseline order) */
    {1,0,1,2,3}, /* 1 A,G,R-G,B-G */
    {1,1,2,3,0}, /* 2 G,R-G,B-G,A */
    {2,2,1,3,0}, /* 3 G,R,B,A (R|G,B|G/R) */
    {2,1,2,3,0}, /* 4 R,G,B,A (RGB,A) */
    {2,0,1,2,3}, /* 5 A,R,G,B */
    {1,1,3,2,0}, /* 6 G,B-G,R-G,A */
};
/* key modes: 0 coarse32 prev, 1 exact prev, 2 exact+coarse cascade,
   3 neighbor set, 4 neighbor+coarse MTF, 5 coarse16 prev,
   6 coarse32 first-channel, 7 exact first-channel, 8 no VS (control),
   9 cascade exact-first -> coarse-first, 10 neighbor+exact-first MTF */
#define VS2_MAXCLS 2048
#define VS2_MAXSET 128
typedef struct {
    int16_t set[2][VS2_MAXCLS][VS2_MAXSET];
    uint8_t sz[2][VS2_MAXCLS];
    uint16_t esc[2][VS2_MAXCLS];
    uint16_t tree[2][VS2_MAXCLS][24];
    int setmax;
} Vs2State;
static Vs2State *vs2_new(int setmax){
    Vs2State *s=calloc(1,sizeof(Vs2State));
    s->setmax=setmax;
    for(int l=0;l<2;l++)for(int i=0;i<VS2_MAXCLS;i++){
        s->esc[l][i]=2048;
        for(int j=0;j<24;j++) s->tree[l][i][j]=2048;
    }
    return s;
}
static int vs2_keyval(int keymode,int pos,int prev_val,int first_val,int gb){
    if(pos==0) return gb&3;
    int v=(keymode==6||keymode==7)?first_val:prev_val;
    if(keymode==1||keymode==7){ int k=v+256; return k<0?0:k>511?511:k; }
    if(keymode==5){ int k=(v+256)>>5; return k<0?0:k>15?15:k; }
    { int k=(v+256)>>4; return k<0?0:k>31?31:k; } /* coarse32 */
}
/* class for layer: cascade layer0=exact, layer1=coarse; else layer0 */
static int vs2_cls(const Vs2Cfg*c,int layer,int pos,int prev_val,int first_val,int gb){
    int km=c->key;
    if(km==2) km=layer==0?1:0;
    if(km==9) km=layer==0?7:6;
    if(km==10) km=7;
    if(km==3) return pos*4+(gb&3);
    return pos*512+vs2_keyval(km,pos,prev_val,first_val,gb);
}
HP_INLINE int vs2_find(Vs2State*s,int layer,int cls,int val){
    for(int k=0;k<s->sz[layer][cls];k++)
        if(s->set[layer][cls][k]==val) return k;
    return -1;
}
static void vs2_mtf_to(Vs2State*s,int layer,int cls,int idx){
    int16_t v=s->set[layer][cls][idx];
    memmove(&s->set[layer][cls][1],&s->set[layer][cls][0],sizeof(int16_t)*idx);
    s->set[layer][cls][0]=v;
}
static void vs2_insert(Vs2State*s,int layer,int cls,int val){
    int sz=s->sz[layer][cls];
    int mv=sz<s->setmax?sz:s->setmax-1;
    memmove(&s->set[layer][cls][1],&s->set[layer][cls][0],sizeof(int16_t)*mv);
    s->set[layer][cls][0]=(int16_t)val;
    if(sz<s->setmax) s->sz[layer][cls]=sz+1;
}
HP_INLINE void vs2_update_one(Vs2State*s,int layer,int cls,int val){
    int idx=vs2_find(s,layer,cls,val);
    if(idx>=0) vs2_mtf_to(s,layer,cls,idx);
    else vs2_insert(s,layer,cls,val);
}
/* neighbor candidate values for plane ch at i, deduped W,N,NW,NE,WW,NN */
static int vs2_neighbors(int16_t*pl,int w,int h,size_t i,int out[6]){
    int x=(int)(i%w), y=(int)(i/w), cnt=0;
    int cand[6], nc=0;
    if(x) cand[nc++]=pl[i-1];
    if(y) cand[nc++]=pl[i-w];
    if(x&&y) cand[nc++]=pl[i-w-1];
    if(y&&x+1<w) cand[nc++]=pl[i-w+1];
    if(x>1) cand[nc++]=pl[i-2];
    if(y>1) cand[nc++]=pl[i-2*w];
    for(int k=0;k<nc;k++){
        int dup=0; for(int j=0;j<cnt;j++) if(out[j]==cand[k]) dup=1;
        if(!dup) out[cnt++]=cand[k];
    }
    return cnt;
}
static double vs2_bitcost(uint16_t prob,int bit){
    double p=prob/4096.0;
    return -log2(bit?p:1.0-p);
}
static double vs2_expcost(uint16_t*P,int m){ /* m>=1, enc_exp layout */
    double c=0; int e=0; while((1<<(e+1))<=m) e++;
    for(int i=0;i<e;i++) c+=vs2_bitcost(P[i<10?i:10],1);
    c+=vs2_bitcost(P[e<10?e:10],0);
    for(int i=e-1;i>=0;i--) c+=vs2_bitcost(P[12+(i<11?i:11)],(m>>i)&1);
    return c;
}
static void vs2_prob_adapt(uint16_t*prob,int bit,int shift){
    *prob+=(int)(((bit<<12)-*prob)>>shift);
    if(*prob<16)*prob=16; if(*prob>4080)*prob=4080;
}
static void vs2_exp_adapt(uint16_t*P,int m,int shift){
    int e=0; while((1<<(e+1))<=m) e++;
    for(int i=0;i<e;i++) vs2_prob_adapt(&P[i<10?i:10],1,shift);
    vs2_prob_adapt(&P[e<10?e:10],0,shift);
    for(int i=e-1;i>=0;i--) vs2_prob_adapt(&P[12+(i<11?i:11)],(m>>i)&1,shift);
}
/* Decide path for one literal channel sample.
   Returns 0 residual, 1 hit layer0/combined/neighbor, 2 hit layer1 (cascade).
   idx_out = index in chosen list. Costs in bits (encoder estimate).
   Does NOT adapt probs or update sets; caller does per coded path. */
static int vs2_decide(Vs2State*s,const Vs2Cfg*c,int pos,int prev_val,int first_val,
                      int gb,int val,int neigh[6],int nneigh,double res_cost,
                      int *idx_out,double *cost_out,int *cls0_out,int *cls1_out){
    *idx_out=-1; *cls0_out=-1; *cls1_out=-1;
    if(c->key==8){ *cost_out=res_cost; return 0; }
    if(c->key==2||c->key==9){ /* cascade -> residual */
        int clsE=vs2_cls(c,0,pos,prev_val,first_val,gb);
        int clsC=vs2_cls(c,1,pos,prev_val,first_val,gb);
        *cls0_out=clsE; *cls1_out=clsC;
        int idxE=vs2_find(s,0,clsE,val), idxC=vs2_find(s,1,clsC,val);
        double pre=0; int best=0; double bestc=1e30; int bestidx=-1;
        if(s->sz[0][clsE]>0){
            if(idxE>=0){
                double cc=vs2_bitcost(s->esc[0][clsE],1)
                         +vs2_expcost(s->tree[0][clsE],idxE+1);
                if(cc<bestc){bestc=cc;best=1;bestidx=idxE;}
            }
            pre+=vs2_bitcost(s->esc[0][clsE],0);
        }
        if(s->sz[1][clsC]>0){
            if(idxC>=0){
                double cc=pre+vs2_bitcost(s->esc[1][clsC],1)
                         +vs2_expcost(s->tree[1][clsC],idxC+1);
                if(cc<bestc){bestc=cc;best=2;bestidx=idxC;}
            }
            pre+=vs2_bitcost(s->esc[1][clsC],0);
        }
        if(pre+res_cost<bestc){bestc=pre+res_cost;best=0;bestidx=-1;}
        *idx_out=bestidx; *cost_out=bestc; return best;
    }
    int cls=vs2_cls(c,0,pos,prev_val,first_val,gb);
    *cls0_out=cls;
    /* build candidate list */
    int list[VS2_MAXSET+6], nl=0;
    if(c->key==3||c->key==4||c->key==10){
        for(int k=0;k<nneigh;k++) list[nl++]=neigh[k];
    }
    if(c->key!=3){
        for(int k=0;k<s->sz[0][cls];k++){
            int v=s->set[0][cls][k], dup=0;
            if(c->key==4||c->key==10) for(int j=0;j<nneigh;j++) if(neigh[j]==v) dup=1;
            if(!dup) list[nl++]=v;
        }
    }
    if(nl==0){ *cost_out=res_cost; return 0; }
    int idx=-1; for(int k=0;k<nl;k++) if(list[k]==val){idx=k;break;}
    double cres=vs2_bitcost(s->esc[0][cls],0)+res_cost;
    if(idx>=0){
        double chit=vs2_bitcost(s->esc[0][cls],1)
                   +vs2_expcost(s->tree[0][cls],idx+1);
        if(chit<cres){ *idx_out=idx; *cost_out=chit; return 1; }
    }
    *cost_out=cres; return 0;
}
/* adapt esc/tree probs exactly as coded path (encoder sim + build) */
static void vs2_adapt_path(Vs2State*s,const Vs2Cfg*c,int path,int idx,
                           int cls0,int cls1){
    if(c->key==8) return;
    if(c->key==2||c->key==9){
        if(s->sz[0][cls0]>0){
            vs2_prob_adapt(&s->esc[0][cls0],path==1,c->adapt);
            if(path==1) vs2_exp_adapt(s->tree[0][cls0],idx+1,c->adapt);
        }
        if(path!=1&&s->sz[1][cls1]>0){
            vs2_prob_adapt(&s->esc[1][cls1],path==2,c->adapt);
            if(path==2) vs2_exp_adapt(s->tree[1][cls1],idx+1,c->adapt);
        }
        return;
    }
    /* nl==0 case: no bit coded; caller signals path=-1 */
    if(path<0) return;
    vs2_prob_adapt(&s->esc[0][cls0],path==1,c->adapt);
    if(path==1) vs2_exp_adapt(s->tree[0][cls0],idx+1,c->adapt);
}
static int vs2_list_nonempty(Vs2State*s,const Vs2Cfg*c,int cls0,int nneigh){
    if(c->key==3) return nneigh>0;
    if(c->key==4||c->key==10) return nneigh>0||s->sz[0][cls0]>0;
    return s->sz[0][cls0]>0;
}
/* update sets with a fully known pixel (vals by plane index) */
static void vs2_update_pixel(Vs2State*s,const Vs2Cfg*c,int vals[4],int gb){
    if(c->key==3||c->key==8) return;
    const int *ord=vs2_orders[c->order];
    int first_val=vals[ord[1]];
    for(int pos=0;pos<4;pos++){
        int prev_val=pos?vals[ord[pos]]:0; /* ord[0]=xf, ord[pos]=plane of pos-1 */
        if(c->key==2||c->key==9){
            vs2_update_one(s,0,vs2_cls(c,0,pos,prev_val,first_val,gb),vals[ord[pos+1]]);
            vs2_update_one(s,1,vs2_cls(c,1,pos,prev_val,first_val,gb),vals[ord[pos+1]]);
        } else {
            vs2_update_one(s,0,vs2_cls(c,0,pos,prev_val,first_val,gb),vals[ord[pos+1]]);
        }
    }
}
HP_INLINE int vs2_gb_of(int16_t*ply,int w,size_t i){
    int x=(int)(i%w), y=(int)(i/w);
    int a=x?ply[i-1]:0, b=y?ply[i-w]:0, cc=(x&&y)?ply[i-w-1]:0,
        d=(y&&x+1<w)?ply[i-w+1]:b;
    int g1=abs(d-b),g2=abs(b-cc),g3=abs(cc-a);
    int gm=g1>g2?(g1>g3?g1:g3):(g2>g3?g2:g3);
    return gm<=2?0:gm<=8?1:gm<=32?2:3;
}
/* residual cost per channel for DP/choice, from AnsCosts or heuristic */
static int vs2_lit_ctxe(GPrep*g,const Vs2Cfg*c,size_t i,int ch,int pos){
    int bucket=pos==0?err_bucket_g((i?g->m[(i-1)*4+ch]:0)/2)
                      :err_bucket_g(g->m[i*4+vs2_orders[c->order][1]]/2);
    return (ch*NCTX+g->ctx[i*4+ch])*g_nbucket+bucket;
}
/* fused gctx packed prop (encoder): maxerr from neighbor residual mags
   (g_prep formula), prevres mag supplied by caller (prev coded channel) */
static int vs2_packed_enc(GPrep*g,size_t i,int ch,int prevres_mag){
    int w=g->w, x=(int)(i%w), y=(int)(i/w);
    #define VMAG(j) ((g->m[(j)*4+ch]+1)>>1)
    int en=y?VMAG(i-w):0;
    int ew=x?VMAG(i-1):en;
    int enw=(x&&y)?VMAG(i-w-1):en;
    int ene=(y&&x+1<w)?VMAG(i-w+1):en;
    int mx=ew; if(en>mx)mx=en; if(enw>mx)mx=enw; if(ene>mx)mx=ene;
    #undef VMAG
    return gctx_bk4(mx)|(gctx_bk4(prevres_mag)<<2);
}
static float vs2_res_cost(GPrep*g,const Vs2Cfg*c,AnsCosts*ac,size_t i,int ch,int pos){
    int mm=g->m[i*4+ch];
    if(!ac) return mm==0?0.3f:1.0f+1.2f*(31-__builtin_clz((unsigned)mm));
    uint32_t ex; int nb; int t=hyb_token(mm,&ex,&nb);
    int ctxe=vs2_lit_ctxe(g,c,i,ch,pos);
    int P=g_gctx_p();
    int combo=0;
    if(P>1){
        const int *ord=vs2_orders[c->order];
        int pm=pos?(g->m[i*4+ord[pos]]+1)>>1:0;
        combo=gctx_propcombo(vs2_packed_enc(g,i,ch,pm));
    }
    return ac->res_cost[(ac->assign[ctxe]*P+combo)*ac->alpha_res+t]+nb;
}
/* simulate VS literal cost over all pixels (set update every pixel;
   approx when upd_lit) and set g->lit_cost. bitmap NULL = all tiles on. */
static void vs2_sim_lit_cost(GPrep*g,const Vs2Cfg*c,AnsCosts*ac,
                             const uint8_t*bitmap,int tw,int tshift){
    if(c->key==8) return; /* g_costs_from already set lit_cost */
    Vs2State *s=vs2_new(c->setmax);
    const int *ord=vs2_orders[c->order];
    for(size_t i=0;i<g->n;i++){
        int vals[4]; for(int ch=0;ch<4;ch++) vals[ch]=g->planes[ch][i];
        int gb=g->gb[i];
        int tile_on=1;
        if(bitmap){
            int x=(int)(i%g->w), y=(int)(i/g->w);
            int t=(y>>tshift)*tw+(x>>tshift);
            tile_on=(bitmap[t>>3]>>(t&7))&1;
        }
        double tot=0;
        int first_val=vals[ord[1]];
        for(int pos=0;pos<4;pos++){
            int ch=ord[pos+1];
            double rc=vs2_res_cost(g,c,ac,i,ch,pos);
            if(!tile_on){ tot+=rc; continue; }
            int prev_val=pos?vals[ord[pos]]:0;
            int neigh[6], nn=0;
            if(c->key==3||c->key==4||c->key==10)
                nn=vs2_neighbors(g->planes[ch],g->w,g->h,i,neigh);
            int idx,cls0,cls1; double cost;
            int path=vs2_decide(s,c,pos,prev_val,first_val,gb,vals[ch],
                                neigh,nn,rc,&idx,&cost,&cls0,&cls1);
            tot+=cost;
            if(c->key==2||c->key==9) vs2_adapt_path(s,c,path,idx,cls0,cls1);
            else if(vs2_list_nonempty(s,c,cls0,nn))
                vs2_adapt_path(s,c,path,idx,cls0,cls1);
        }
        g->lit_cost[i]=(float)tot;
        vs2_update_pixel(s,c,vals,gb);
    }
    free(s);
}
/* per-tile accounting on an actual parse: simulate in event order,
   accumulate literal base vs VS cost per tile. Returns bitmap (malloc)
   kept where saving >= 0.5% of base and > 0. */
static uint8_t *vs2_tile_trial(GPrep*g,GEvent*ev,size_t nev,const Vs2Cfg*c,
                               AnsCosts*ac,int tw,int th,int tshift,
                               long *kept_out,long *tot_out){
    int nt=tw*th;
    double *base=calloc(nt,sizeof(double)), *vsc=calloc(nt,sizeof(double));
    Vs2State *s=vs2_new(c->setmax);
    const int *ord=vs2_orders[c->order];
    size_t pos=0;
    for(size_t e=0;e<nev;e++){
        int len=(ev[e].type==0||ev[e].type==4||ev[e].type==5||ev[e].type==6)
                ?ev[e].len:1;
        for(int k=0;k<len;k++,pos++){
            int vals[4]; for(int ch=0;ch<4;ch++) vals[ch]=g->planes[ch][pos];
            int gb=g->gb[pos];
            if(ev[e].type==2&&c->key!=8){
                int x=(int)(pos%g->w), y=(int)(pos/g->w);
                int t=(y>>tshift)*tw+(x>>tshift);
                int first_val=vals[ord[1]];
                for(int p=0;p<4;p++){
                    int ch=ord[p+1];
                    double rc=vs2_res_cost(g,c,ac,pos,ch,p);
                    int prev_val=p?vals[ord[p]]:0;
                    int neigh[6], nn=0;
                    if(c->key==3||c->key==4||c->key==10)
                        nn=vs2_neighbors(g->planes[ch],g->w,g->h,pos,neigh);
                    int idx,cls0,cls1; double cost;
                    int path=vs2_decide(s,c,p,prev_val,first_val,gb,vals[ch],
                                        neigh,nn,rc,&idx,&cost,&cls0,&cls1);
                    base[t]+=rc; vsc[t]+=cost;
                    if(c->key==2||c->key==9) vs2_adapt_path(s,c,path,idx,cls0,cls1);
                    else if(vs2_list_nonempty(s,c,cls0,nn))
                        vs2_adapt_path(s,c,path,idx,cls0,cls1);
                }
            }
            if(!c->upd_lit||ev[e].type==2) vs2_update_pixel(s,c,vals,gb);
        }
    }
    uint8_t *bitmap=calloc((nt+7)/8,1);
    long kept=0;
    for(int t=0;t<nt;t++){
        if(base[t]>0&&(base[t]-vsc[t])>=0.005*base[t]){
            bitmap[t>>3]|=1<<(t&7); kept++;
        }
    }
    if(getenv("HP_VS2_DEBUG")){
        double tb=0,tv=0; for(int t=0;t<nt;t++){tb+=base[t];tv+=vsc[t];}
        fprintf(stderr,"vs2 tile trial kept %ld/%d litbase %.0fB vscost %.0fB\n",
                kept,nt,tb/8,tv/8);
    }
    *kept_out=kept; *tot_out=nt;
    free(base); free(vsc); free(s);
    return bitmap;
}
/* build ANS payload + binary membership stream from events (g_build twin) */
static uint8_t *vs2_build(GPrep*g,GEvent*ev,size_t nev,const Vs2Cfg*c,
                          const uint8_t*bitmap,int tw,int tshift,
                          AnsCosts*ac,int K,size_t*out_len,
                          uint8_t**bin_out,size_t*bin_len,AnsCosts*costs){
    int alpha_res=hyb_alpha_for(9);
    int nctx=NCH*NCTX*g_nbucket;
    ASym *syms=malloc(sizeof(ASym)*(g->n*6+16)); size_t nsym=0;
    Extra *extras=malloc(sizeof(Extra)*(g->n*5+16)); size_t nextra=0;
    int P=g_gctx_p();
    int *res_cnt=calloc((size_t)nctx*P*alpha_res,sizeof(int));
    Hist small[G_NSMALL]; memset(small,0,sizeof(small));
    int alphas[G_NSMALL];
    for(int i=0;i<28;i++) alphas[i]=G_NTOK;
    alphas[28]=hyb_alpha_for(13); alphas[29]=hyb_alpha_for(13);
    alphas[30]=11; alphas[31]=hyb_alpha_for(16); alphas[32]=hyb_alpha_for(16);
    alphas[33]=1<<g_cache_bits; alphas[34]=g_mtf_size;
    for(int i=0;i<G_NSMALL;i++){ small[i].alpha=alphas[i];
        small[i].counts=calloc(alphas[i],sizeof(int)); }
    Enc be={0}; be.range=0xFFFFFFFFu; be.cache=0; be.cache_len=1;
    int saved_shift=g_adapt_shift; g_adapt_shift=c->adapt;
    Vs2State *s=vs2_new(c->setmax);
    const int *ord=vs2_orders[c->order];
    int pt=2; size_t pos=0;
    for(size_t e2=0;e2<nev;e2++){
        GEvent *E=&ev[e2];
        int tctx=pt*4+g->gb[pos];
        syms[nsym].sym=E->type; syms[nsym].small=tctx; syms[nsym].ctx=0; nsym++;
        small[tctx].counts[E->type]++;
        int elen=(E->type==0||E->type==4||E->type==5||E->type==6)?E->len:1;
        if(E->type==0||E->type==4){
            uint32_t ex; int nb;
            int cls=g_dist_class(E->dist,g->w);
            syms[nsym].sym=cls; syms[nsym].small=30; nsym++;
            small[30].counts[cls]++;
            int t=hyb_token(E->len-1,&ex,&nb);
            int lh=cls<10?28:29;
            syms[nsym].sym=t; syms[nsym].small=lh; nsym++;
            small[lh].counts[t]++;
            if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            if(cls==10){
                int dy=E->dist/g->w, dx=E->dist%g->w;
                if(dx>g->w/2){ dx-=g->w; dy+=1; }
                t=hyb_token(dy,&ex,&nb);
                syms[nsym].sym=t; syms[nsym].small=31; nsym++;
                small[31].counts[t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                int zz=dx>=0?dx*2:-dx*2-1;
                t=hyb_token(zz,&ex,&nb);
                syms[nsym].sym=t; syms[nsym].small=32; nsym++;
                small[32].counts[t]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            }
            if(E->type==4) for(int k=0;k<E->len;k++){
                for(int ch=0;ch<NCH;ch++){
                    int res=g->planes[ch][pos+k]-g->planes[ch][pos+k-E->dist];
                    int mm=res>=0?res*2:-res*2-1;
                    int tt=hyb_token(mm,&ex,&nb);
                    int ctxe=g_ctxe(g,pos+k,ch);
                    int prp=P>1?gctx_propcombo(vs2_packed_enc(g,pos+k,ch,
                        ch?(g->m[(pos+k)*4+ch-1]+1)>>1:0)):0;
                    syms[nsym].sym=tt; syms[nsym].small=-1; syms[nsym].ctx=ctxe;
                    syms[nsym].prop=(int8_t)prp; nsym++;
                    res_cnt[(ctxe*P+prp)*alpha_res+tt]++;
                    if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                }
            }
        } else if(E->type==1){
            syms[nsym].sym=E->cidx; syms[nsym].small=33; nsym++;
            small[33].counts[E->cidx]++;
        } else if(E->type==3){
            syms[nsym].sym=E->cidx; syms[nsym].small=34; nsym++;
            small[34].counts[E->cidx]++;
        } else if(E->type==5||E->type==6){
            uint32_t ex; int nb;
            int t=hyb_token(E->len-1,&ex,&nb);
            syms[nsym].sym=t; syms[nsym].small=28; nsym++;
            small[28].counts[t]++;
            if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            int k=E->type-5;
            for(int j=0;j<E->len;j++) for(int ch=0;ch<NCH;ch++){
                int mm=g->m_sym[((pos+j)*2+k)*4+ch];
                int tt=hyb_token(mm,&ex,&nb);
                int ctxe=g_ctxe(g,pos+j,ch);
                int prp=P>1?gctx_propcombo(vs2_packed_enc(g,pos+j,ch,
                    ch?(g->m[(pos+j)*4+ch-1]+1)>>1:0)):0;
                syms[nsym].sym=tt; syms[nsym].small=-1; syms[nsym].ctx=ctxe;
                syms[nsym].prop=(int8_t)prp; nsym++;
                res_cnt[(ctxe*P+prp)*alpha_res+tt]++;
                if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
            }
        } else { /* literal: channels in order, membership or residual */
            int vals[4]; for(int ch=0;ch<4;ch++) vals[ch]=g->planes[ch][pos];
            int gb=g->gb[pos];
            int tile_on=1;
            if(bitmap){
                int x=(int)(pos%g->w), y=(int)(pos/g->w);
                int t=(y>>tshift)*tw+(x>>tshift);
                tile_on=(bitmap[t>>3]>>(t&7))&1;
            }
            int first_val=vals[ord[1]];
            for(int p=0;p<4;p++){
                int ch=ord[p+1];
                int path=0, idx=-1, cls0=-1, cls1=-1;
                if(tile_on&&c->key!=8){
                    int prev_val=p?vals[ord[p]]:0;
                    int neigh[6], nn=0;
                    if(c->key==3||c->key==4||c->key==10)
                        nn=vs2_neighbors(g->planes[ch],g->w,g->h,pos,neigh);
                    double cost;
                    path=vs2_decide(s,c,p,prev_val,first_val,gb,vals[ch],neigh,nn,
                                    vs2_res_cost(g,c,ac,pos,ch,p),&idx,&cost,&cls0,&cls1);
                    if(c->key==2||c->key==9){
                        if(s->sz[0][cls0]>0){
                            enc_bit(&be,&s->esc[0][cls0],path==1);
                            if(path==1) enc_exp(&be,s->tree[0][cls0],idx+1);
                        }
                        if(path!=1&&s->sz[1][cls1]>0){
                            enc_bit(&be,&s->esc[1][cls1],path==2);
                            if(path==2) enc_exp(&be,s->tree[1][cls1],idx+1);
                        }
                    } else if(vs2_list_nonempty(s,c,cls0,nn)){
                        enc_bit(&be,&s->esc[0][cls0],path==1);
                        if(path==1) enc_exp(&be,s->tree[0][cls0],idx+1);
                    }
                }
                if(path==0){
                    uint32_t ex; int nb;
                    int t=hyb_token(g->m[pos*4+ch],&ex,&nb);
                    int ctxe=vs2_lit_ctxe(g,c,pos,ch,p);
                    int prp=P>1?gctx_propcombo(vs2_packed_enc(g,pos,ch,
                        p?(g->m[pos*4+ord[p]]+1)>>1:0)):0;
                    syms[nsym].sym=t; syms[nsym].small=-1; syms[nsym].ctx=ctxe;
                    syms[nsym].prop=(int8_t)prp; nsym++;
                    res_cnt[(ctxe*P+prp)*alpha_res+t]++;
                    if(nb){extras[nextra].val=ex;extras[nextra].nbits=nb;nextra++;}
                }
            }
        }
        for(int k=0;k<elen;k++){
            if(!c->upd_lit||E->type==2){
                int vals[4]; for(int ch=0;ch<4;ch++) vals[ch]=g->planes[ch][pos+k];
                vs2_update_pixel(s,c,vals,g->gb[pos+k]);
            }
        }
        pos+=elen;
        pt=E->type;
    }
    for(int k=0;k<5;k++) enc_shift(&be);
    g_adapt_shift=saved_shift;
    free(s);
    const uint8_t *cs=NULL; size_t cslen=0;
    if(g_tilepred){ cs=g_tilemap; cslen=g_tilemap_len; }
    g_adapter_used=0;
    uint8_t *out;
    if(K>0) out=ans_build_c(syms,nsym,res_cnt,nctx,alpha_res,small,G_NSMALL,
                            extras,nextra,cs,cslen,K,out_len,costs);
    else { int bk; out=ans_build_sweep(syms,nsym,res_cnt,nctx,alpha_res,small,
                            G_NSMALL,extras,nextra,cs,cslen,out_len,&bk);
           if(costs) memset(costs,0,sizeof(*costs)); }
    for(int i=0;i<G_NSMALL;i++) free(small[i].counts);
    free(syms); free(extras); free(res_cnt);
    *bin_out=be.out; *bin_len=be.out_len;
    return out;
}
static uint8_t *vs2_encode_cfg(uint32_t*px,int w,int h,const Vs2Cfg*c0,
                               size_t*out_len){
    Vs2Cfg c=*c0;
    const int *ord=vs2_orders[c.order];
    g_xform=ord[0]; g_pred=0; g_mtf_size=128; g_cache_bits=10;
    g_tilepred_want=hp_env_int("HP_VS2_TILEPRED",1);
    g_tilepred_ch=0; g_tree_want=0; g_tree=0; g_copy_sep=0; g_nbucket=4;
    g_adapter_want=0; g_adapter=0;
    int sv_gctx=g_gctx, sv_fold=g_gctx_fold, sv_cap=g_gctx_restarts_cap;
    int sv_mixenc=g_mixer_encode; g_mixer_encode=0;
    g_gctx=(c.gctx==1||c.gctx==2||c.gctx==4)?c.gctx:0;
    g_gctx_fold=0; g_gctx_restarts_cap=c.iter>1?4:1;
    /* tilepred candidate 14 maps to adapter predictor 17, whose weights
       VS2 does not ship; cap tile predictors at 14 (archive FAIL fix) */
    setenv("HP_TILEPRED_N","14",1);
    if(g_allow_copy<0) g_allow_copy=getenv("HP_COPY")?1:0;
    GPrep g; g_prep(&g,px,w,h);
    g.leaf=NULL; g_tree=0;
    int tshift=c.tile?5:0;
    if(c.tile==2) tshift=6;
    int tw=tshift?(w+(1<<tshift)-1)>>tshift:1;
    int th=tshift?(h+(1<<tshift)-1)>>tshift:1;
    uint8_t *bitmap=NULL;
    uint8_t *best=NULL; size_t best_len=0;
    AnsCosts ac; int have_ac=0;
    int iter=c.iter>0?c.iter:2;
    for(int it=0;it<iter;it++){
        GCosts gc;
        g_costs_from(&g,have_ac?&ac:NULL,&gc);
        vs2_sim_lit_cost(&g,&c,have_ac?&ac:NULL,bitmap,tw,tshift);
        size_t nev; GEvent *ev=g_parse(&g,&gc,&nev);
        if(c.tile&&c.key!=8&&it==0&&iter>1){
            long kept,tot;
            free(bitmap);
            bitmap=vs2_tile_trial(&g,ev,nev,&c,have_ac?&ac:NULL,tw,th,tshift,
                                  &kept,&tot);
            if(getenv("HP_VS2_DEBUG"))
                fprintf(stderr,"vs2 cfg o%d k%d set%d tile kept %ld/%ld\n",
                        c.order,c.key,c.setmax,kept,tot);
            /* reparse with gated lit costs before building */
            g_costs_from(&g,have_ac?&ac:NULL,&gc);
            vs2_sim_lit_cost(&g,&c,have_ac?&ac:NULL,bitmap,tw,tshift);
            free(ev); ev=g_parse(&g,&gc,&nev);
        }
        size_t ans_len,bin_len; uint8_t *bin=NULL;
        int K=(it==iter-1&&c.ksweep)?0:8;
        AnsCosts ac_out; memset(&ac_out,0,sizeof(ac_out));
        uint8_t *ans=vs2_build(&g,ev,nev,&c,bitmap,tw,tshift,
                               have_ac?&ac:NULL,K,
                               &ans_len,&bin,&bin_len,K?&ac_out:NULL);
        if(have_ac){ g_free_costs(&ac); have_ac=0; }
        if(K){ ac=ac_out; have_ac=1; }
        free(ev);
        size_t bm_len=bitmap?(size_t)((tw*th+7)/8):0;
        size_t total=16+bm_len+ans_len+bin_len;
        uint8_t *out=malloc(total);
        out[0]=1; out[1]=(uint8_t)c.order; out[2]=(uint8_t)c.key;
        out[3]=(uint8_t)((bitmap?1:0)|(c.upd_lit?2:0));
        out[4]=(uint8_t)c.setmax; out[5]=(uint8_t)tshift;
        out[6]=(uint8_t)c.adapt; out[7]=(uint8_t)g_gctx;
        uint32_t a32=(uint32_t)ans_len,b32=(uint32_t)bin_len;
        memcpy(out+8,&a32,4); memcpy(out+12,&b32,4);
        size_t op=16;
        if(bm_len){ memcpy(out+op,bitmap,bm_len); op+=bm_len; }
        memcpy(out+op,ans,ans_len); op+=ans_len;
        if(bin_len) memcpy(out+op,bin,bin_len); op+=bin_len;
        free(ans); free(bin);
        if(getenv("HP_VS2_DEBUG"))
            fprintf(stderr,"vs2 cfg o%d k%d set%d tile%d upd%d iter%d len %zu ans %zu bin %zu bm %zu\n",
                    c.order,c.key,c.setmax,c.tile,c.upd_lit,it,total,ans_len,bin_len,bm_len);
        if(!best||total<best_len){ free(best); best=out; best_len=total; }
        else free(out);
    }
    if(have_ac) g_free_costs(&ac);
    free(bitmap);
    for(int ch=0;ch<NCH;ch++) free(g.planes[ch]);
    free(g.m); free(g.ctx); free(g.gb); free(g.lit_cost);
    free(g.m_copy); free(g.copy_prefix); free(g.leaf);
    free(g.m_sym); free(g.sym_prefix); free(g.prop);
    g_tilepred_want=0; g_pred=0; g_xform=0;
    g_gctx=sv_gctx; g_gctx_fold=sv_fold; g_gctx_restarts_cap=sv_cap;
    g_mixer_encode=sv_mixenc;
    *out_len=best_len;
    return best;
}
static int vs2_parse_cfgs(Vs2Cfg*cfgs,int maxcfg){
    const char *e=getenv("HP_VS2_CFG");
    int n=0;
    if(e){
        char buf[512]; snprintf(buf,sizeof(buf),"%s",e);
        char *save=NULL;
        for(char *tok=strtok_r(buf,";",&save);tok&&n<maxcfg;
            tok=strtok_r(NULL,";",&save)){
            Vs2Cfg c={2,0,64,1,0,4,2,0,0};
            int v[9]={2,0,64,1,0,4,2,0,0}, nv=0;
            char *s2=NULL;
            for(char *t2=strtok_r(tok,",",&s2);t2&&nv<9;t2=strtok_r(NULL,",",&s2))
                v[nv++]=atoi(t2);
            c.order=v[0];c.key=v[1];c.setmax=v[2];c.tile=v[3];
            c.upd_lit=v[4];c.adapt=v[5];c.iter=v[6];c.ksweep=v[7];
            c.gctx=v[8];
            if(c.order<0||c.order>6||c.key<0||c.key>10) continue;
            if(c.setmax<8)c.setmax=8; if(c.setmax>VS2_MAXSET)c.setmax=VS2_MAXSET;
            if(c.adapt<1)c.adapt=1; if(c.adapt>8)c.adapt=8;
            cfgs[n++]=c;
        }
        if(n) return n;
    }
    /* default tournament set (work-vs2 sweep, RESULTS.md): exact-first
       cascade, identity G,R,B,A + subtract-green G,R-G,B-G,A orders.
       Archive iter3+K-sweep, fast/edit iter2 (CPU). */
    const char *tier=getenv("HP_TIER");
    int fast=tier&&(!strcmp(tier,"fast")||!strcmp(tier,"edit"));
    Vs2Cfg dflt[2]={{3,9,64,2,0,3,3,1,0},{2,9,64,2,0,3,3,1,0}};
    if(fast) for(int i=0;i<2;i++){ dflt[i].iter=2; dflt[i].ksweep=0; }
    if(fast&&hp_scout_gate("VS2O2",3)){ cfgs[n++]=dflt[1]; return n; }
    for(int i=0;i<2&&i<maxcfg;i++) cfgs[n++]=dflt[i];
    return n;
}
static size_t g_vs2_best_hint=0; /* tournament best, fused scout gate */
static uint8_t *vs2_encode(uint32_t*px,int w,int h,size_t*out_len){
    Vs2Cfg cfgs[16]; int n=vs2_parse_cfgs(cfgs,16);
    if(!getenv("HP_VS2_CFG")){
        /* fused trials alongside plain defaults (never-worse) */
        const char *fe=getenv("HP_VS2_GCTX");
        int fv=fe?atoi(fe):(hp_scout_gate("VS2FUSED",1)&&hp_tier_env()==1)?0:
            (((getenv("HP_COMBINE")&&atoi(getenv("HP_COMBINE")))||
            (getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3")))||
            (getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))))?1:0);
        if(fv&&n<=8){
            /* maxerr-only default: prevres redundant with VS2 bucket/set
               key (measured, RESULTS.md); HP_VS2_GCTX=2|4 forces enum */
            int en=fv>1?fv:1;
            if(en==1||en==2||en==4){
                int m=n;
                for(int i=0;i<m;i++){ cfgs[n]=cfgs[i]; cfgs[n].gctx=en; n++; }
            }
        }
    }
    /* scout2 VS2SAMPLE: band-sample both plain orders, keep winner */
    if(hp_scout_gate("VS2SAMPLE",1)&&hp_tier_env()==1&&!getenv("HP_VS2_CFG")&&n>=2){
        int sh=0; uint32_t *samp=hp_sample_bands(px,w,h,&sh);
        if(samp){
            size_t sl[2]={0,0};
            for(int i=0;i<2;i++){
                Vs2Cfg c=cfgs[i]; c.gctx=0;
                size_t len=0; uint8_t *p=vs2_encode_cfg(samp,w,sh,&c,&len);
                sl[i]=p?len:0; free(p);
                { char lb[40]; snprintf(lb,sizeof(lb),"vs2-sample-o%d",c.order); hp_prof(lb); }
            }
            free(samp); hp_g_shared_reset();
            int pick=sl[1]<sl[0]?1:0;
            fprintf(stderr,"scout2 vs2 sample o%d=%zu o%d=%zu pick o%d\n",
                    cfgs[0].order,sl[0],cfgs[1].order,sl[1],
                    cfgs[pick].order);
            int po=cfgs[pick].order, m=0;
            for(int i=0;i<n;i++) if(cfgs[i].order==po) cfgs[m++]=cfgs[i];
            n=m;
        }
    }
    uint8_t *best=NULL; size_t best_len=0;
    /* two-phase: plain cfgs first, fused (gctx) cfgs only if plain VS2
       is within HP_VS2_FUSED_GATE% of tournament best hint (scout:
       fused wins where VS2 already competitive, loses on photo-class
       where plain VS2 trails; work-combine CPU note). */
    /* cpugate: fused cfgs only when plain VS2 already <=0.90*hint
       (cathedral plain/hint 0.91-0.99, fused gain <=0.7% there;
       alpha-photo/cathedral 0.83/0.90 keep fused) */
    int fused_gate=hp_env_int("HP_VS2_FUSED_GATE",
                              hp_cpugate("VS2")?-10:0);
    for(int phase=0;phase<2;phase++){
        if(phase==1){
            int go=fused_gate<=-100||!g_vs2_best_hint||!best||
                   best_len<=g_vs2_best_hint*(100+fused_gate)/100;
            fprintf(stderr,"cand vs2 fused scout plain=%zu hint=%zu gate=%d go=%d\n",
                    best?best_len+9:0,g_vs2_best_hint?g_vs2_best_hint+9:0,
                    fused_gate,go);
            if(!go) break;
        }
        for(int i=0;i<n;i++){
            if(phase==0&&cfgs[i].gctx) continue;
            if(phase==1&&!cfgs[i].gctx) continue;
            size_t len; uint8_t *p=vs2_encode_cfg(px,w,h,&cfgs[i],&len);
            fprintf(stderr,"cand vs2 cfg o%d k%d set%d tile%d upd%d gctx%d size=%zu\n",
                    cfgs[i].order,cfgs[i].key,cfgs[i].setmax,cfgs[i].tile,
                    cfgs[i].upd_lit,cfgs[i].gctx,len+9);
            { char lb[40]; snprintf(lb,sizeof(lb),"vs2-o%d-g%d",cfgs[i].order,cfgs[i].gctx); hp_prof(lb); }
            if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
            else free(p);
        }
    }
    *out_len=best_len;
    return best;
}
static int vs2_enabled(void){
    if(getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3"))) return 1;
    if(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))) return 1;
    if(getenv("HP_COMBINE")&&atoi(getenv("HP_COMBINE"))) return 1;
    if(getenv("HP_VS2")) return atoi(getenv("HP_VS2"))!=0;
    const char *c=getenv("HP_CAND");
    return c&&strstr(c,"vs2")!=NULL;
}
/* fused gctx packed prop (decoder): maxerr from resmag ring, prevres
   mag of previous coded channel supplied by caller */
static int vs2_packed_dec(int w,int x,int y,int ch,const uint8_t*resmag,
                          int prevres_mag){
    int mx=0;
    if(resmag){
        const uint8_t *pr=resmag+(size_t)((y&1)^1)*w*4;
        const uint8_t *cr=resmag+(size_t)(y&1)*w*4;
        int en=y?pr[x*4+ch]:0;
        int ew=x?cr[(x-1)*4+ch]:en;
        int enw=(x&&y)?pr[(x-1)*4+ch]:en;
        int ene=(y&&x+1<w)?pr[(x+1)*4+ch]:en;
        mx=ew; if(en>mx)mx=en; if(enw>mx)mx=enw; if(ene>mx)mx=ene;
    }
    return gctx_bk4(mx)|(gctx_bk4(prevres_mag)<<2);
}
/* decoder: integer only */
static int vs2_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    if(len<16||data[0]!=1) return 1;
    Vs2Cfg c; memset(&c,0,sizeof(c));
    c.order=data[1]; c.key=data[2];
    int has_bitmap=data[3]&1; c.upd_lit=(data[3]>>1)&1;
    c.setmax=data[4]; int tshift=data[5]; c.adapt=data[6];
    if(c.order>6||c.key>10||c.setmax<8||c.setmax>VS2_MAXSET) return 1;
    if(c.adapt<1||c.adapt>8) return 1;
    if(has_bitmap&&(tshift<4||tshift>7)) return 1;
    uint32_t ans_len,bin_len;
    memcpy(&ans_len,data+8,4); memcpy(&bin_len,data+12,4);
    int tw=tshift?(w+(1<<tshift)-1)>>tshift:1;
    int th=tshift?(h+(1<<tshift)-1)>>tshift:1;
    size_t bm_len=has_bitmap?(size_t)((tw*th+7)/8):0;
    if(16+bm_len+ans_len+bin_len>len) return 1;
    const uint8_t *bitmap=has_bitmap?data+16:NULL;
    const uint8_t *ans=data+16+bm_len;
    const uint8_t *bin=ans+ans_len;
    AnsPayload ap;
    if(!ans_parse(ans,ans_len,&ap)) return 1;
    if(data[7]!=g_gctx||g_gctx_fold) return 1;
    int P=g_gctx_p();
    if(g_tree||g_palette) return 1;
    if(g_xform!=vs2_orders[c.order][0]) return 1;
    const int *ord=vs2_orders[c.order];
    size_t n=(size_t)w*h;
    int16_t *planes[NCH];
    for(int ch=0;ch<NCH;ch++) planes[ch]=calloc(n,2);
    int twp=(w+TILEP-1)/TILEP;
    const uint8_t *tile_base=ap.cache;
    #define VS2_PRED(xx,yy) (g_tilepred?tile_base[((yy)/TILEP)*twp+((xx)/TILEP)]:g_pred)
    RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;
    BitRd br={ap.extra,0,ap.extra_len};
    Dec bd; dec_init(&bd,bin,bin_len);
    int saved_shift=g_adapt_shift; g_adapt_shift=c.adapt;
    Vs2State *s=vs2_new(c.setmax);
    memset(color_cache,0,sizeof(color_cache));
    g_init_near(w);
    uint32_t mtf[256]; int mtf_n=0;
    int prev_tok=2, prev_m[4]={0,0,0,0};
    uint8_t *resmag=g_gctx_has(0)?calloc((size_t)2*w*4,1):NULL;
    int cur_mag[4]={0,0,0,0};
    size_t i=0; int rc=0;
    while(i<n&&!rc){
        int x=(int)(i%w), y=(int)(i/w);
        int gb=vs2_gb_of(planes[1],w,i);
        int tok=rans_dec_sym(&rd,&ap.hists[ap.Kc+prev_tok*4+gb]);
        if(tok>6){ rc=1; break; }
        int elen=1;
        if(tok==0||tok==4){
            int cls=rans_dec_sym(&rd,&ap.hists[ap.Kc+30]);
            if(cls>10){ rc=1; break; }
            int lh=cls<10?28:29;
            int mlen=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+lh]),&br)+1;
            int dist;
            if(cls<10) dist=g_near_dists[cls];
            else{
                int dy=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+31]),&br);
                int zz=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+32]),&br);
                int dx=(zz%2==0)?zz/2:-(zz/2)-1;
                dist=dy*w+dx;
            }
            if(dist<1||(size_t)dist>i||mlen<1||i+mlen>n){ rc=1; break; }
            elen=mlen;
            for(int k=0;k<mlen&&!rc;k++){
                if(tok==0){
                    px[i]=px[i-dist];
                    px_to_planes_x(px[i],planes,i,g_xform);
                } else {
                    int jx=(int)(i%w), jy=(int)(i/w);
                    int16_t tmpbuf[4]; int16_t *tmp[NCH];
                    for(int ch=0;ch<NCH;ch++) tmp[ch]=&tmpbuf[ch];
                    px_to_planes_x(px[i-dist],tmp,0,g_xform);
                    int lit_m1=0;
                    for(int ch=0;ch<NCH;ch++){
                        int16_t *pl=planes[ch];
                        int a=jx?pl[i-1]:0, b=jy?pl[i-w]:0,
                            cc=(jx&&jy)?pl[i-w-1]:0,
                            dd=(jy&&jx+1<w)?pl[i-w+1]:b;
                        int sign,ctx=context_of(a,b,cc,dd,&sign);
                        int bucket=ch<2?err_bucket_g(prev_m[ch]/2)
                                        :err_bucket_g(lit_m1/2);
                        int ctxe=(ch*NCTX+ctx)*g_nbucket+bucket;
                        int combo=P>1?gctx_propcombo(vs2_packed_dec(w,jx,jy,ch,
                            resmag,ch?cur_mag[ch-1]:0)):0;
                        if(ctxe<0||ctxe>=ap.nctx||ap.assign[ctxe]*P+combo>=ap.Kc){ rc=1; break; }
                        int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]*P+combo]);
                        int m=hyb_decode(t,&br);
                        int res=(m%2==0)?m/2:-(m/2)-1;
                        pl[i]=tmpbuf[ch]+res;
                        if(ch==1||g_gctx){
                            int e2=jy>1?pl[i-2*w]:b, f2=jx>1?pl[i-2]:a;
                            int lres=(pl[i]-predict_var_ch(VS2_PRED(jx,jy),ch,a,b,cc,dd,e2,f2))*sign;
                            if(ch==1) lit_m1=lres>=0?lres*2:-lres*2-1;
                            cur_mag[ch]=lres<0?-lres:lres;
                        }
                    }
                    px[i]=planes_to_px_x(planes,i,g_xform);
                }
                color_cache[cache_idx_of(px[i])]=px[i];
                int mi=-1;
                for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
                if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
                else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                     memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                     if(mtf_n<g_mtf_size)mtf_n++;}
                if(!c.upd_lit){
                    int vals[4]; for(int ch=0;ch<4;ch++) vals[ch]=planes[ch][i];
                    vs2_update_pixel(s,&c,vals,vs2_gb_of(planes[1],w,i));
                }
                if(resmag){ int jx=(int)(i%w),jy=(int)(i/w),pids[4];
                    for(int ch=0;ch<NCH;ch++) pids[ch]=VS2_PRED(jx,jy);
                    dec_store_resmag(planes,w,i,pids,resmag,NULL); }
                /* prev_m for next pixel in run */
                {
                    int jx=(int)(i%w), jy=(int)(i/w);
                    for(int ch=0;ch<NCH;ch++){
                        int16_t *pl=planes[ch];
                        int a=jx?pl[i-1]:0, b=jy?pl[i-w]:0,
                            cc=(jx&&jy)?pl[i-w-1]:0,
                            dd=(jy&&jx+1<w)?pl[i-w+1]:b;
                        int sign; context_of(a,b,cc,dd,&sign);
                        int e2=jy>1?pl[i-2*w]:b, f2=jx>1?pl[i-2]:a;
                        int res=(pl[i]-predict_var_ch(VS2_PRED(jx,jy),ch,a,b,cc,dd,e2,f2))*sign;
                        prev_m[ch]=res>=0?res*2:-res*2-1;
                    }
                }
                i++;
            }
        } else if(tok==1||tok==3){
            if(tok==1){
                int cidx=rans_dec_sym(&rd,&ap.hists[ap.Kc+33]);
                px[i]=color_cache[cidx];
            } else {
                int mi=rans_dec_sym(&rd,&ap.hists[ap.Kc+34]);
                if(mi>=mtf_n){ rc=1; break; }
                px[i]=mtf[mi];
            }
            px_to_planes_x(px[i],planes,i,g_xform);
            color_cache[cache_idx_of(px[i])]=px[i];
            int mi=-1;
            for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
            if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
            else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                 memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                 if(mtf_n<g_mtf_size)mtf_n++;}
            if(!c.upd_lit){
                int vals[4]; for(int ch=0;ch<4;ch++) vals[ch]=planes[ch][i];
                vs2_update_pixel(s,&c,vals,gb);
            }
            if(resmag){ int pids[4];
                for(int ch=0;ch<NCH;ch++) pids[ch]=VS2_PRED(x,y);
                dec_store_resmag(planes,w,i,pids,resmag,NULL); }
            i++;
        } else if(tok==5||tok==6){
            int mlen=hyb_decode(rans_dec_sym(&rd,&ap.hists[ap.Kc+28]),&br)+1;
            if(mlen<1||i+mlen>n){ rc=1; break; }
            elen=mlen;
            for(int k=0;k<mlen&&!rc;k++){
                int jx=(int)(i%w), jy=(int)(i/w);
                size_t src=tok==5?(size_t)jy*w+(w-1-jx):(size_t)(h-1-jy)*w+jx;
                if(src>=i&&tok==6){ /* UD source row below: not decoded yet
                                        in G either; encoder only emits
                                        when valid per g_parse (2y>h-1)
                                        meaning src row < y... guard: */
                    if(src>=n){ rc=1; break; }
                }
                int16_t tmpbuf[4]; int16_t *tmp[NCH];
                for(int ch=0;ch<NCH;ch++) tmp[ch]=&tmpbuf[ch];
                px_to_planes_x(px[src],tmp,0,g_xform);
                int lit_m1=0;
                for(int ch=0;ch<NCH;ch++){
                    int16_t *pl=planes[ch];
                    int a=jx?pl[i-1]:0, b=jy?pl[i-w]:0,
                        cc=(jx&&jy)?pl[i-w-1]:0,
                        dd=(jy&&jx+1<w)?pl[i-w+1]:b;
                    int sign,ctx=context_of(a,b,cc,dd,&sign);
                    int bucket=ch<2?err_bucket_g(prev_m[ch]/2)
                                    :err_bucket_g(lit_m1/2);
                    int ctxe=(ch*NCTX+ctx)*g_nbucket+bucket;
                    int combo=P>1?gctx_propcombo(vs2_packed_dec(w,jx,jy,ch,
                        resmag,ch?cur_mag[ch-1]:0)):0;
                    if(ctxe<0||ctxe>=ap.nctx||ap.assign[ctxe]*P+combo>=ap.Kc){ rc=1; break; }
                    int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]*P+combo]);
                    int m=hyb_decode(t,&br);
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    pl[i]=tmpbuf[ch]+res;
                    if(ch==1||g_gctx){
                        int e2=jy>1?pl[i-2*w]:b, f2=jx>1?pl[i-2]:a;
                        int lres=(pl[i]-predict_var_ch(VS2_PRED(jx,jy),ch,a,b,cc,dd,e2,f2))*sign;
                        if(ch==1) lit_m1=lres>=0?lres*2:-lres*2-1;
                        cur_mag[ch]=lres<0?-lres:lres;
                    }
                }
                px[i]=planes_to_px_x(planes,i,g_xform);
                color_cache[cache_idx_of(px[i])]=px[i];
                int mi=-1;
                for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
                if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
                else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                     memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                     if(mtf_n<g_mtf_size)mtf_n++;}
                if(!c.upd_lit){
                    int vals[4]; for(int ch=0;ch<4;ch++) vals[ch]=planes[ch][i];
                    vs2_update_pixel(s,&c,vals,vs2_gb_of(planes[1],w,i));
                }
                if(resmag){ int pids[4];
                    for(int ch=0;ch<NCH;ch++) pids[ch]=VS2_PRED(jx,jy);
                    dec_store_resmag(planes,w,i,pids,resmag,NULL); }
                {
                    int jx2=jx, jy2=jy;
                    for(int ch=0;ch<NCH;ch++){
                        int16_t *pl=planes[ch];
                        int a=jx2?pl[i-1]:0, b=jy2?pl[i-w]:0,
                            cc=(jx2&&jy2)?pl[i-w-1]:0,
                            dd=(jy2&&jx2+1<w)?pl[i-w+1]:b;
                        int sign; context_of(a,b,cc,dd,&sign);
                        int e2=jy2>1?pl[i-2*w]:b, f2=jx2>1?pl[i-2]:a;
                        int res=(pl[i]-predict_var_ch(VS2_PRED(jx2,jy2),ch,a,b,cc,dd,e2,f2))*sign;
                        prev_m[ch]=res>=0?res*2:-res*2-1;
                    }
                }
                i++;
            }
        } else { /* literal */
            int tile_on=1;
            if(bitmap){
                int t=(y>>tshift)*tw+(x>>tshift);
                tile_on=(bitmap[t>>3]>>(t&7))&1;
            }
            int vals[4]={0,0,0,0};
            int lit_first_m=0;
            for(int p=0;p<4&&!rc;p++){
                int ch=ord[p+1];
                int16_t *pl=planes[ch];
                int a=x?pl[i-1]:0, b=y?pl[i-w]:0,
                    cc=(x&&y)?pl[i-w-1]:0,
                    dd=(y&&x+1<w)?pl[i-w+1]:b;
                int sign,ctx=context_of(a,b,cc,dd,&sign);
                int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
                int pred=predict_var_ch(VS2_PRED(x,y),ch,a,b,cc,dd,e2,f2);
                int prev_val=p?vals[ord[p]]:0;
                int first_val=vals[ord[1]];
                int path=0, idx=-1;
                int cls0=vs2_cls(&c,0,p,prev_val,first_val,gb);
                int cls1=vs2_cls(&c,1,p,prev_val,first_val,gb);
                int neigh[6], nn=0;
                if(c.key==3||c.key==4||c.key==10)
                    nn=vs2_neighbors(pl,w,h,i,neigh);
                if(tile_on&&c.key!=8){
                    if(c.key==2||c.key==9){
                        if(s->sz[0][cls0]>0&&dec_bit(&bd,&s->esc[0][cls0])){
                            path=1; idx=dec_exp(&bd,s->tree[0][cls0])-1;
                            if(idx<0||idx>=s->sz[0][cls0]) rc=1;
                            else vals[ch]=s->set[0][cls0][idx];
                        } else if(s->sz[1][cls1]>0&&dec_bit(&bd,&s->esc[1][cls1])){
                            path=2; idx=dec_exp(&bd,s->tree[1][cls1])-1;
                            if(idx<0||idx>=s->sz[1][cls1]) rc=1;
                            else vals[ch]=s->set[1][cls1][idx];
                        }
                    } else if(vs2_list_nonempty(s,&c,cls0,nn)){
                        if(dec_bit(&bd,&s->esc[0][cls0])){
                            path=1; idx=dec_exp(&bd,s->tree[0][cls0])-1;
                            int list[VS2_MAXSET+6], nl=0;
                            if(c.key==3||c.key==4||c.key==10)
                                for(int k=0;k<nn;k++) list[nl++]=neigh[k];
                            if(c.key!=3)
                                for(int k=0;k<s->sz[0][cls0];k++){
                                    int v=s->set[0][cls0][k], dup=0;
                                    if(c.key==4||c.key==10) for(int j=0;j<nn;j++)
                                        if(neigh[j]==v) dup=1;
                                    if(!dup) list[nl++]=v;
                                }
                            if(idx<0||idx>=nl) rc=1;
                            else vals[ch]=list[idx];
                        }
                    }
                }
                if(rc) break;
                if(path==0){
                    int bucket=p==0?err_bucket_g(prev_m[ch]/2)
                                    :err_bucket_g(lit_first_m/2);
                    int ctxe=(ch*NCTX+ctx)*g_nbucket+bucket;
                    int combo=P>1?gctx_propcombo(vs2_packed_dec(w,x,y,ch,
                        resmag,p?cur_mag[p-1]:0)):0;
                    if(ctxe<0||ctxe>=ap.nctx||ap.assign[ctxe]*P+combo>=ap.Kc){ rc=1; break; }
                    int t=rans_dec_sym(&rd,&ap.hists[ap.assign[ctxe]*P+combo]);
                    int m=hyb_decode(t,&br);
                    int res=(m%2==0)?m/2:-(m/2)-1;
                    vals[ch]=pred+res*sign;
                }
                pl[i]=(int16_t)vals[ch];
                { int lres=(vals[ch]-pred)*sign;
                  cur_mag[p]=lres<0?-lres:lres;
                  if(p==0) lit_first_m=lres>=0?lres*2:-lres*2-1; }
            }
            if(rc) break;
            px[i]=planes_to_px_x(planes,i,g_xform);
            color_cache[cache_idx_of(px[i])]=px[i];
            int mi=-1;
            for(int j=0;j<mtf_n;j++) if(mtf[j]==px[i]){mi=j;break;}
            if(mi>=0){memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mi);mtf[0]=px[i];}
            else{int mv=mtf_n<g_mtf_size?mtf_n:g_mtf_size-1;
                 memmove(&mtf[1],&mtf[0],sizeof(uint32_t)*mv);mtf[0]=px[i];
                 if(mtf_n<g_mtf_size)mtf_n++;}
            vs2_update_pixel(s,&c,vals,gb); /* upd_lit or all: literal always */
            if(resmag){ int pids[4];
                for(int ch=0;ch<NCH;ch++) pids[ch]=VS2_PRED(x,y);
                dec_store_resmag(planes,w,i,pids,resmag,NULL); }
            i++;
        }
        (void)elen;
        if(i>0&&!rc){
            size_t j=i-1; int jx=(int)(j%w), jy=(int)(j/w);
            for(int ch=0;ch<NCH;ch++){
                int16_t *pl=planes[ch];
                int a=jx?pl[j-1]:0, b=jy?pl[j-w]:0,
                    cc=(jx&&jy)?pl[j-w-1]:0,
                    dd=(jy&&jx+1<w)?pl[j-w+1]:b;
                int sign; context_of(a,b,cc,dd,&sign);
                int e2=jy>1?pl[j-2*w]:b, f2=jx>1?pl[j-2]:a;
                int res=(pl[j]-predict_var_ch(VS2_PRED(jx,jy),ch,a,b,cc,dd,e2,f2))*sign;
                prev_m[ch]=res>=0?res*2:-res*2-1;
            }
        }
        prev_tok=tok;
    }
    g_adapt_shift=saved_shift;
    free(resmag);
    free(s);
    for(int ch=0;ch<NCH;ch++) free(planes[ch]);
    return rc;
}
