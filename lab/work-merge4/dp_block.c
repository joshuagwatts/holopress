/* ---------- flatdp: cost-aware DP token choice (work-flatdp) ----------
   Encoder-only: DP variants 111..120 map to a base flat2 var and the
   emitted stream is stored under the BASE var id, so the merge3 flat2
   decoder (hdr[3]=13) reads DP files unchanged -- every DP token
   (neighbor 0..5, idxres 6, literal 7, run 8, vm 9, MTF 10, LZ 11,
   delta 12) is already legal in the base var's decoder, with the same
   ctx formula. No format change.
   Why DP state is tiny: neighbor idx values, eq6, alpha-class and the
   per-pixel MTF list are all functions of the image alone (MTF updates
   once per token with the token's first pixel; for adv=1 tokens and
   for run tokens -- covered pixels share the first pixel's idx -- the
   MTF list before pixel i is the per-pixel simulation). So the only
   choice-dependent state is prev-token class (4, or 2 for prev0 ctx
   vars, or 1 for no-prev ctx vars). Forward DP over positions x
   prev-class, options = every legal token at i priced by estimated
   rANS symbol cost + hybrid extra bits. VM/LZ tokens (adv>1, covered
   idx differ) break MTF determinism, so MTF is not offered in
   VM/LZ DP variants (118/119 or HP_FLATDP_VM/LZ).
   Costs: pass 1 is the base var's greedy stream. Cost table from its
   res_cnt, three modes (HP_FLATDP_COST): 0 = per-ctx empirical with
   family-prior shrinkage M (HP_FLATDP_M, default 16); 1 = true
   clustered rANS costs (AnsCosts from ans_build_c at the winning K);
   2 = mean of both. Iterate (HP_FLATDP_ITER, default 2): DP stream
   recount -> new costs -> DP again. Every DP blob and the greedy blob
   are ans_build'ed for real and the min kept, so a DP var is never
   worse than its base var; the tournament keeps it never-worse
   overall. Env knobs are encoder-only. */
static int f2_ctx_of(int var,int eq6,int aclass,int prevtok,int x,int y,
                     int a,int bb,int c,int d,int ww,int nn,
                     const uint16_t*idx,size_t i,int w){
    int prev0=(prevtok==0||prevtok==8)?1:0;
    if(var==28) return eq6;
    if(var==31||var==74||var==98||var==99||var==100||var==101||var==102||var==105||var==107||var==110)
        return ((eq6*4)+prevtok)*3+aclass;
    if(var==96||var==109){ int gd=a==0xFFFF||bb==0xFFFF?99:abs(a-bb);
        int gb=gd==0?0:gd==1?1:gd<=4?2:3;
        return ((eq6*4)+prevtok)*4+gb; }
    if((var>=47&&var<=55)||var==60||var==61) return eq6*2+prev0;
    if(var==71||var==93) return (((eq6*3)+aclass)*2+prev0)*2+((x==0||y==0)?1:0);
    if(var==72||var==94||var==104||var==106||var==108){
        int lr=0; while(x>lr&&lr<8&&idx[i-1-lr]==a)lr++;
        int lb=lr==0?0:lr==1?1:lr<=3?2:lr<=7?3:4;
        return (eq6*3+aclass)*5+lb; }
    if(var==73||var==103){ int gd=a==0xFFFF||bb==0xFFFF?99:abs(a-bb);
        int gb=gd==0?0:gd==1?1:gd<=4?2:3;
        return (eq6*3+aclass)*4+gb; }
    if(var==75||var==95){ int eq8=eq6|((a==nn)?64:0)|((bb==ww)?128:0);
        return eq8*2+prev0; }
    if(var==76){ int cand6[6]={a,bb,c,d,ww,nn}; int distinct=0;
        for(int k=0;k<6;k++){ int seen=0;
            for(int j=0;j<k;j++) if(cand6[j]==cand6[k])seen=1;
            if(!seen)distinct++; }
        int db=distinct<=1?0:distinct==2?1:distinct==3?2:3;
        return (eq6*3+aclass)*4+db; }
    return ((eq6*3)+aclass)*2+prev0;
}
static int f2dp_states(int var){
    if(var==31||var==74||var==96||var==98||var==99||var==100||var==101||
       var==102||var==105||var==107||var==109||var==110) return 4;
    if(var==28||var==72||var==73||var==76||var==103||var==104||
       var==106||var==108) return 1;
    return 2;
}
static int f2dp_next_state(int tok,int S){
    int cl=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:
           (tok==10||tok==11)?2:3;
    return S==4?cl:S==2?(cl==0):0;
}
static void f2dp_free_ac(AnsCosts*ac){
    if(!ac)return;
    free(ac->assign); free(ac->res_cost);
    if(ac->small_cost){ for(int i=0;i<ac->nsmall;i++)free(ac->small_cost[i]);
        free(ac->small_cost); }
    free(ac->small_alpha); memset(ac,0,sizeof(*ac));
}
/* cost[ctx*256+sym] in bits */
static float *f2dp_costs(const int*res_cnt,AnsCosts*ac,int mode,double M){
    float *cost=malloc(sizeof(float)*F2_NCTX*256);
    /* family priors: main/idxres/lit/len/mtf/delta/lz ctx ranges */
    static const int fam_hi[7]={1024,1216,1248,1272,1280,1288,F2_NCTX};
    double famcnt[7][256]; double famtot[7];
    memset(famcnt,0,sizeof(famcnt)); memset(famtot,0,sizeof(famtot));
    for(int ctx=0;ctx<F2_NCTX;ctx++){
        int fam=0; while(ctx>=fam_hi[fam])fam++;
        const int*rc=res_cnt+(size_t)ctx*256;
        for(int s=0;s<256;s++) if(rc[s]){ famcnt[fam][s]+=rc[s]; famtot[fam]+=rc[s]; }
    }
    for(int ctx=0;ctx<F2_NCTX;ctx++){
        int fam=0; while(ctx>=fam_hi[fam])fam++;
        const int*rc=res_cnt+(size_t)ctx*256;
        long tot=0; for(int s=0;s<256;s++)tot+=rc[s];
        float *co=cost+(size_t)ctx*256;
        for(int s=0;s<256;s++){
            double prior=(famcnt[fam][s]+0.25)/(famtot[fam]+64.0);
            double cctx=-log2((rc[s]+M*prior)/(tot+M));
            double c=cctx;
            if(mode>0&&ac&&ac->res_cost){
                int alpha=ac->alpha_res;
                const float*rcost=&ac->res_cost[(size_t)ac->assign[ctx]*alpha];
                double ccl=s<alpha?rcost[s]
                                  :rcost[alpha-1]+1.5*(s-(alpha-1));
                c=mode==1?ccl:0.5*(cctx+ccl);
            }
            co[s]=(float)c;
        }
    }
    return cost;
}
typedef struct {
    int S; size_t n;
    uint16_t *ctxs;      /* n*S */
    uint8_t *eq6,*hits;  /* hits: neighbor-hit bitmask */
    int8_t *rank;        /* MTF rank 0..63 or -1 */
    int8_t *didx;        /* delta idx or -1 (NULL if no delta) */
    uint8_t *ires_tok,*ires_nb; uint16_t *ires_ctx;
    uint8_t *lit_tok;    /* 4*n */ uint8_t *lit_nb;
    uint16_t *runmax,*vmmax;
    uint8_t *lz_n; uint16_t *lz_len; uint32_t *lz_dist; /* 4 per px */
} F2DP;
static void f2dp_free(F2DP*p){
    if(!p)return;
    free(p->ctxs);free(p->eq6);free(p->hits);free(p->rank);free(p->didx);
    free(p->ires_tok);free(p->ires_nb);free(p->ires_ctx);
    free(p->lit_tok);free(p->lit_nb);free(p->runmax);free(p->vmmax);
    free(p->lz_n);free(p->lz_len);free(p->lz_dist);free(p);
}
static F2DP *f2dp_prep(uint32_t*px,uint16_t*idx,int w,int h,int var,
                       int use_delta,int ndelta,int8_t deltas[63][4],
                       int want_vm,int want_lz){
    size_t n=(size_t)w*h;
    F2DP*p=calloc(1,sizeof(F2DP)); p->n=n; p->S=f2dp_states(var);
    { int so=hp_env_int("HP_FLATDP_S",0);
      if(so>=1&&so<p->S)p->S=so; } /* approx: price ctx by rep prevtok */
    p->ctxs=malloc(sizeof(uint16_t)*n*p->S);
    p->eq6=malloc(n); p->hits=malloc(n); p->rank=malloc(n);
    p->ires_tok=malloc(n); p->ires_nb=malloc(n);
    p->ires_ctx=malloc(sizeof(uint16_t)*n);
    p->lit_tok=malloc(4*n); p->lit_nb=malloc(n);
    p->runmax=malloc(sizeof(uint16_t)*n);
    if(want_vm)p->vmmax=malloc(sizeof(uint16_t)*n);
    if(use_delta&&ndelta)p->didx=malloc(n);
    /* delta lookup hash */
    uint32_t dkeys[256]; int8_t dvals[256]; uint8_t dused[256];
    memset(dused,0,sizeof(dused));
    if(p->didx) for(int k=0;k<ndelta;k++){
        uint32_t key; memcpy(&key,deltas[k],4);
        int s=(int)((key*2654435761u)>>24);
        while(dused[s])s=(s+1)&255;
        dused[s]=1; dkeys[s]=key; dvals[s]=(int8_t)k;
    }
    int mtf[64]; int mtf_n=0; for(int k=0;k<64;k++)mtf[k]=-1;
    int x=0,y=0;
    for(size_t i=0;i<n;i++){
        if(x==w){x=0;y++;}
        int a=x?idx[i-1]:(y?idx[i-w]:0);
        int bb=y?idx[i-w]:a;
        int c=(x&&y)?idx[i-w-1]:bb;
        int d=(y&&x+1<w)?idx[i-w+1]:bb;
        int ww=x>1?idx[i-2]:a;
        int nn=y>1?idx[i-2*w]:bb;
        int eq6=((a==bb)?1:0)|((a==c)?2:0)|((a==d)?4:0)|((a==ww)?8:0)|
                ((bb==c)?16:0)|((bb==nn)?32:0);
        p->eq6[i]=(uint8_t)eq6;
        uint32_t leftpx=x?px[i-1]:(y?px[i-w]:0);
        int aclass=((leftpx>>24)==0)?0:(((leftpx>>24)==255)?2:1);
        for(int s=0;s<p->S;s++){
            int prevtok=p->S==4?s:p->S==2?(s?0:1):1;
            p->ctxs[i*p->S+s]=(uint16_t)f2_ctx_of(var,eq6,aclass,prevtok,
                                                  x,y,a,bb,c,d,ww,nn,idx,i,w);
        }
        int candpos[6];
        candpos[0]=x?(int)i-1:(y?(int)i-w:-1);
        candpos[1]=y?(int)i-w:candpos[0];
        candpos[2]=(x&&y)?(int)i-w-1:candpos[1];
        candpos[3]=(y&&x+1<w)?(int)i-w+1:candpos[1];
        candpos[4]=x>1?(int)i-2:candpos[0];
        candpos[5]=y>1?(int)i-2*w:candpos[1];
        int hits=0;
        for(int k=0;k<6;k++)
            if(candpos[k]>=0&&px[candpos[k]]==px[i])hits|=1<<k;
        p->hits[i]=(uint8_t)hits;
        int rank=-1;
        if(idx[i]!=0xFFFF){ /* rank + per-pixel MTF update, one scan */
            int v=idx[i],pos=-1;
            for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
            rank=pos;
            if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
            for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
            mtf[0]=v;
        }
        p->rank[i]=(int8_t)rank;
        if(idx[i]!=0xFFFF){
            int ep=var==86?(a==0xFFFF?0:a)
                   :var==87?((a==0xFFFF?0:a)+(bb==0xFFFF?0:bb)-(c==0xFFFF?0:c))
                   :med(a==0xFFFF?0:a,bb==0xFFFF?0:bb,c==0xFFFF?0:c);
            int ictx=F2_CTX_IDXRES+((var==54||var==55||var==62||var==63)
                                    ?eq6*3+aclass:eq6);
            if(ictx>=F2_CTX_LIT)ictx=F2_CTX_IDXRES+eq6;
            uint32_t ex; int nb;
            p->ires_tok[i]=(uint8_t)hyb_token(zz_enc((int)idx[i]-ep),&ex,&nb);
            p->ires_nb[i]=(uint8_t)nb; p->ires_ctx[i]=(uint16_t)ictx;
        } else { p->ires_tok[i]=0; p->ires_nb[i]=0; p->ires_ctx[i]=0; }
        uint32_t pa=x?px[i-1]:(y?px[i-w]:0);
        uint32_t pb=y?px[i-w]:pa;
        uint32_t pc=(x&&y)?px[i-w-1]:pb;
        int nbsum=0;
        int want_lit=(idx[i]==0xFFFF||hp_env_int("HP_FLATDP_LIT",1)>=2);
        for(int ch=0;want_lit&&ch<4;ch++){
            int va=(pa>>(8*ch))&0xFF, vb=(pb>>(8*ch))&0xFF,
                vc=(pc>>(8*ch))&0xFF, v=(px[i]>>(8*ch))&0xFF;
            uint32_t ex; int nb;
            p->lit_tok[i*4+ch]=(uint8_t)hyb_token(zz_enc(v-med(va,vb,vc)),&ex,&nb);
            nbsum+=nb;
        }
        p->lit_nb[i]=(uint8_t)nbsum;
        if(p->didx){
            int dd[4],ok=1;
            for(int ch=0;ch<4;ch++){
                dd[ch]=(int)((px[i]>>(8*ch))&0xFF)-(int)((leftpx>>(8*ch))&0xFF);
                if(dd[ch]<-128||dd[ch]>127)ok=0;
            }
            int didx=-1;
            if(ok){
                uint32_t key=(uint32_t)(dd[0]&0xFF)|((uint32_t)(dd[1]&0xFF)<<8)|
                             ((uint32_t)(dd[2]&0xFF)<<16)|((uint32_t)(dd[3]&0xFF)<<24);
                int s=(int)((key*2654435761u)>>24);
                while(dused[s]&&dkeys[s]!=key)s=(s+1)&255;
                if(dused[s])didx=dvals[s];
            }
            p->didx[i]=(int8_t)didx;
        }
        x++;
    }
    /* run/vm max lengths, backward */
    int runlen=0,uprun=0;
    x=w-1; y=h-1;
    for(size_t ii=n;ii-- >0;){
        runlen=(ii+1<n&&px[ii+1]==px[ii])?(runlen<65535?runlen+1:65535):1;
        p->runmax[ii]=(x&&px[ii]==px[ii-1])?(uint16_t)runlen:0;
        if(p->vmmax){
            uprun=(y&&px[ii]==px[ii-w])?(uprun<65535?uprun+1:65535):0;
            p->vmmax[ii]=(uint16_t)uprun;
        }
        if(--x<0){x=w-1;y--;}
    }
    if(want_lz){
        p->lz_n=calloc(n,1);
        p->lz_len=malloc(sizeof(uint16_t)*4*n);
        p->lz_dist=malloc(sizeof(uint32_t)*4*n);
        int32_t *head=malloc(sizeof(int32_t)*65536);
        for(int k=0;k<65536;k++)head[k]=-1;
        int32_t *prev=malloc(sizeof(int32_t)*n);
        #define F2DP_HASH(q) ((int)((((uint32_t)idx[q]*2654435761u)^ \
            ((uint32_t)idx[q+1]*40503u)^((uint32_t)idx[q+2]*65599u))>>16)&65535)
        for(size_t i=0;i+2<n;i++){
            int hh=F2DP_HASH(i);
            int32_t cand=head[hh]; int steps=0;
            /* collect up to 4 Pareto (len,dist) candidates */
            int cl[8],cd[8],nc=0;
            while(cand>=0&&steps<16){
                size_t dist=i-(size_t)cand;
                if(dist>(size_t)1<<20)break;
                if(px[cand]==px[i]&&px[cand+1]==px[i+1]&&px[cand+2]==px[i+2]){
                    size_t maxl=n-i; if(maxl>4096)maxl=4096;
                    size_t L=3; while(L<maxl&&px[cand+L]==px[i+L])L++;
                    if(L>=4&&nc<8){ cl[nc]=(int)L; cd[nc]=(int)dist; nc++; }
                    if(L>=256)break;
                }
                cand=prev[cand]; steps++;
            }
            int kept=0;
            for(int a2=0;a2<nc&&kept<4;a2++){
                int dom=0;
                for(int b2=0;b2<nc;b2++)
                    if(b2!=a2&&cl[b2]>=cl[a2]&&cd[b2]<=cd[a2]&&
                       (cl[b2]>cl[a2]||cd[b2]<cd[a2]))dom=1;
                if(!dom){ p->lz_len[i*4+kept]=(uint16_t)cl[a2];
                          p->lz_dist[i*4+kept]=(uint32_t)cd[a2]; kept++; }
            }
            p->lz_n[i]=(uint8_t)kept;
            prev[i]=head[hh]; head[hh]=(int32_t)i;
        }
        #undef F2DP_HASH
        free(head); free(prev);
    }
    return p;
}
/* one DP pass: fills out buf + res_cnt, returns est bits, tok counts,
   stream hash. offer flags from env/var. */
static uint64_t f2dp_run(F2DP*p,const float*cost,uint32_t*px,uint16_t*idx,
                         int w,int h,int var,int mtf_offer,int use_run,
                         int use_vm,int use_lz,int use_lit,
                         F2Buf*out,int*res_cnt,double*est_bits,long tokcnt[13]){
    size_t n=p->n; int S=p->S;
    float *dp=malloc(sizeof(float)*(n+1)*S);
    int32_t *back_from=malloc(sizeof(int32_t)*(n+1)*S);
    int8_t *back_tp=malloc((n+1)*S); /* tok*4+prev_state, -1 unset */
    int32_t *back_aux=use_lz?malloc(sizeof(int32_t)*(n+1)*S):NULL;
    for(size_t i=0;i<(n+1)*(size_t)S;i++){ dp[i]=1e30f; back_tp[i]=-1; }
    int ns_tab[13]; for(int t=0;t<13;t++)ns_tab[t]=f2dp_next_state(t,S);
    /* compact main-token costs: cost16[ctx*16+tok], L2-resident */
    float *cost16=malloc(sizeof(float)*F2_NCTX*16);
    for(int ctx=0;ctx<F2_NCTX;ctx++)
        memcpy(cost16+ctx*16,cost+(size_t)ctx*256,sizeof(float)*16);
    int init=p->S==4?3:0;
    dp[init]=0;
    /* hyb token/nb tables for lengths up to 65535 */
    static uint8_t len_tok[65536],len_nb[65536]; static int len_init=-1;
    if(len_init!=g_hyb_split){ len_init=g_hyb_split;
        for(int v=0;v<65536;v++){ uint32_t ex; int nb;
            len_tok[v]=(uint8_t)hyb_token(v,&ex,&nb); len_nb[v]=(uint8_t)nb; } }
    #define F2DP_RELAX(tgt,tok_,c_,aux_) do{ \
        float nc_=cur+(c_); \
        size_t ti_=(size_t)(tgt)*S+ns_tab[tok_]; \
        if(nc_<dp[ti_]-1e-6f){ dp[ti_]=nc_; back_from[ti_]=(int32_t)i; \
            back_tp[ti_]=(int8_t)((tok_)*4+s); \
            if(back_aux)back_aux[ti_]=(aux_); } }while(0)
    int dx_=0;
    for(size_t i=0;i<n;i++){
        if(dx_==w)dx_=0;
        int eq6=p->eq6[i];
        int eq3=(eq6&1)|(((eq6>>1)&1)<<1)|(((eq6>>4)&1)<<2);
        /* secondary costs (state-independent) */
        float c_mtf=1e30f,c_delta=1e30f,c_ires=1e30f,c_lit=1e30f;
        int rank=p->rank[i];
        if(mtf_offer&&rank>=0&&rank<mtf_offer)
            c_mtf=cost[(size_t)(F2_CTX_MTF+eq3)*256+rank];
        if(p->didx&&p->didx[i]>=0)
            c_delta=cost[(size_t)(F2_CTX_DELTA+eq3)*256+p->didx[i]];
        if(idx[i]!=0xFFFF)
            c_ires=cost[(size_t)p->ires_ctx[i]*256+p->ires_tok[i]]+p->ires_nb[i];
        if(use_lit&&(idx[i]==0xFFFF||use_lit>=2)){
            c_lit=p->lit_nb[i];
            for(int ch=0;ch<4;ch++)
                c_lit+=cost[(size_t)(F2_CTX_LIT+ch*8+eq3)*256+p->lit_tok[i*4+ch]];
        }
        int hits=p->hits[i];
        /* run/vm edges only near a run/vm start: mid-run starts are
           dominated by starting earlier, and ungated edges in long
           flat runs cost ~100 relaxes/pixel for ~0.1% (measured) */
        int runmax=(use_run&&p->runmax[i]>=2&&
                    (dx_<=1||px[i-2]!=px[i]))?p->runmax[i]:0;
        int vmmax=(use_vm&&p->vmmax&&p->vmmax[i]>=2&&
                   (dx_==0||px[i-1]!=px[i-1-w]))?p->vmmax[i]:0;
        for(int s=0;s<S;s++){
            float cur=dp[i*S+s];
            if(cur>=1e29f)continue;
            const float*co=cost16+(size_t)p->ctxs[i*S+s]*16;
            for(int k=0;k<6;k++) if(hits&(1<<k))
                F2DP_RELAX(i+1,k,co[k],0);
            if(c_mtf<1e29f)   F2DP_RELAX(i+1,10,co[10]+c_mtf,0);
            if(c_delta<1e29f) F2DP_RELAX(i+1,12,co[12]+c_delta,0);
            if(c_ires<1e29f)  F2DP_RELAX(i+1,6,co[6]+c_ires,0);
            if(c_lit<1e29f)   F2DP_RELAX(i+1,7,co[7]+c_lit,0);
            if(runmax>=2){
                for(int L=2;;){
                    float cc=co[8]+cost[(size_t)(F2_CTX_LEN+eq3)*256+len_tok[L-1]]
                             +len_nb[L-1];
                    F2DP_RELAX(i+L,8,cc,0);
                    if(L>=runmax)break;
                    int nl=L<8?L+1:L+(L>>1);
                    if(nl>runmax)nl=runmax;
                    /* row-boundary lengths */
                    int rb=w-dx_; if(rb>L&&rb<nl&&rb<=runmax)nl=rb;
                    if(rb+w>L&&rb+w<nl&&rb+w<=runmax)nl=rb+w;
                    L=nl;
                }
            }
            if(vmmax>=2){
                for(int L=2;;){
                    float cc=co[9]+cost[(size_t)(F2_CTX_LEN+8+eq3)*256+len_tok[L-1]]
                             +len_nb[L-1];
                    F2DP_RELAX(i+L,9,cc,0);
                    if(L>=vmmax)break;
                    int nl=L<8?L+1:L+(L>>1);
                    if(nl>vmmax)nl=vmmax;
                    L=nl;
                }
            }
            if(use_lz&&p->lz_n&&p->lz_n[i]){
                for(int q=0;q<p->lz_n[i];q++){
                    int maxl=p->lz_len[i*4+q]; int dist=(int)p->lz_dist[i*4+q];
                    int dy=dist/w, dx=dist%w;
                    if(dx>w/2){dx-=w;dy+=1;}
                    uint32_t ex; int nbdy,nbdx;
                    int tdy=hyb_token(dy,&ex,&nbdy);
                    int tdx=hyb_token(zz_enc(dx),&ex,&nbdx);
                    float cdist=cost[(size_t)(F2_CTX_LZ+eq3)*256+tdy]+nbdy
                               +cost[(size_t)(F2_CTX_LZ+8+eq3)*256+tdx]+nbdx;
                    for(int L=4;;){
                        float cc=co[11]+cdist
                            +cost[(size_t)(F2_CTX_LEN+16+eq3)*256+len_tok[L-1]]
                            +len_nb[L-1];
                        F2DP_RELAX(i+L,11,cc,dist);
                        if(L>=maxl)break;
                        int nl=L<8?L+1:L+(L>>1);
                        if(nl>maxl)nl=maxl;
                        L=nl;
                    }
                }
            }
        }
        dx_++;
    }
    #undef F2DP_RELAX
    int bs=0; for(int s=1;s<S;s++) if(dp[n*S+s]<dp[n*S+bs])bs=s;
    *est_bits=dp[n*S+bs];
    /* backtrack */
    size_t ntok=0;
    for(size_t pos=n;pos>0;){ int tp=back_tp[pos*S+bs];
        if(tp<0){ fprintf(stderr,"flatdp backtrack broken at %zu\n",pos); exit(2); }
        size_t from=(size_t)back_from[pos*S+bs];
        bs=tp&3; pos=from; ntok++; }
    size_t *tpos=malloc(sizeof(size_t)*ntok);
    int8_t *ttok=malloc(ntok); int32_t *tadv=malloc(sizeof(int32_t)*ntok);
    int32_t *taux=malloc(sizeof(int32_t)*ntok);
    uint16_t *tctx=malloc(sizeof(uint16_t)*ntok);
    bs=0; for(int s=1;s<S;s++) if(dp[n*S+s]<dp[n*S+bs])bs=s;
    size_t ti=ntok;
    for(size_t pos=n;pos>0;){
        int tp=back_tp[pos*S+bs]; int t=tp>>2; int ps=tp&3;
        size_t from=(size_t)back_from[pos*S+bs];
        ti--; tpos[ti]=from; ttok[ti]=(int8_t)t;
        tadv[ti]=(int32_t)(pos-from);
        taux[ti]=back_aux?back_aux[pos*S+bs]:0;
        tctx[ti]=p->ctxs[from*S+ps];
        bs=ps; pos=from;
    }
    free(dp);free(back_from);free(back_tp);free(back_aux);free(cost16);
    memset(tokcnt,0,sizeof(long)*13);
    uint64_t hash=1469598103934665603ull;
    int prevtok=3;
    for(size_t q=0;q<ntok;q++){
        size_t i=tpos[q]; int tok=ttok[q];
        int x=(int)(i%w), y=(int)(i/w);
        int a=x?idx[i-1]:(y?idx[i-w]:0);
        int bb=y?idx[i-w]:a;
        int c=(x&&y)?idx[i-w-1]:bb;
        int d=(y&&x+1<w)?idx[i-w+1]:bb;
        int ww=x>1?idx[i-2]:a;
        int nn=y>1?idx[i-2*w]:bb;
        uint32_t leftpx=x?px[i-1]:(y?px[i-w]:0);
        int aclass=((leftpx>>24)==0)?0:(((leftpx>>24)==255)?2:1);
        int ctx=f2_ctx_of(var,p->eq6[i],aclass,prevtok,x,y,a,bb,c,d,ww,nn,
                          idx,i,w);
        (void)tctx;
        int eq6=p->eq6[i];
        int eq3=(eq6&1)|(((eq6>>1)&1)<<1)|(((eq6>>4)&1)<<2);
        tokcnt[tok]++;
        hash^=(uint64_t)(tok+1)*0x9E3779B97F4A7C15ull+(uint64_t)tadv[q];
        hash*=1099511628211ull;
        if(tok>=0&&tok<=5){ f2_sym(out,tok,ctx,res_cnt); }
        else if(tok==10){ f2_sym(out,10,ctx,res_cnt);
            f2_sym(out,p->rank[i],F2_CTX_MTF+eq3,res_cnt); }
        else if(tok==12){ f2_sym(out,12,ctx,res_cnt);
            f2_sym(out,p->didx[i],F2_CTX_DELTA+eq3,res_cnt); }
        else if(tok==6){
            int x=(int)(i%w), y=(int)(i/w);
            int a=x?idx[i-1]:(y?idx[i-w]:0);
            int bb=y?idx[i-w]:a;
            int c=(x&&y)?idx[i-w-1]:bb;
            int ep=var==86?(a==0xFFFF?0:a)
                   :var==87?((a==0xFFFF?0:a)+(bb==0xFFFF?0:bb)-(c==0xFFFF?0:c))
                   :med(a==0xFFFF?0:a,bb==0xFFFF?0:bb,c==0xFFFF?0:c);
            f2_sym(out,6,ctx,res_cnt);
            f2_hyb(out,zz_enc((int)idx[i]-ep),p->ires_ctx[i],res_cnt);
        } else if(tok==7){
            int x=(int)(i%w), y=(int)(i/w);
            uint32_t pa=x?px[i-1]:(y?px[i-w]:0);
            uint32_t pb=y?px[i-w]:pa;
            uint32_t pc=(x&&y)?px[i-w-1]:pb;
            f2_sym(out,7,ctx,res_cnt);
            for(int ch=0;ch<4;ch++){
                int va=(pa>>(8*ch))&0xFF, vb=(pb>>(8*ch))&0xFF,
                    vc=(pc>>(8*ch))&0xFF, v=(px[i]>>(8*ch))&0xFF;
                f2_hyb(out,zz_enc(v-med(va,vb,vc)),
                       F2_CTX_LIT+ch*8+eq3,res_cnt);
            }
        } else if(tok==8||tok==9){
            f2_sym(out,tok,ctx,res_cnt);
            f2_hyb(out,tadv[q]-1,F2_CTX_LEN+(tok==8?0:8)+eq3,res_cnt);
        } else if(tok==11){
            int dist=taux[q];
            f2_sym(out,11,ctx,res_cnt);
            f2_hyb(out,tadv[q]-1,F2_CTX_LEN+16+eq3,res_cnt);
            int dy=dist/w, dx=dist%w;
            if(dx>w/2){dx-=w;dy+=1;}
            f2_hyb(out,dy,F2_CTX_LZ+eq3,res_cnt);
            f2_hyb(out,zz_enc(dx),F2_CTX_LZ+8+eq3,res_cnt);
        }
        prevtok=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:
                (tok==10||tok==11)?2:3;
    }
    free(tpos);free(ttok);free(tadv);free(taux);free(tctx);
    return hash;
}

/* Tournament gates/hints (gctx limit, VS2 fused hint, cascade
   flat2-winner skip) must see the GREEDY flat2 length, not the DP
   length: a smaller DP flat2 could otherwise skip a cascade/VS2/gctx
   trial that would have won in merge3, breaking never-worse.
   g_flat2_gate_len = min greedy blob over the var pool (= merge3
   flat2 candidate length exactly: same greedy var pool, same K sweep
   for greedy streams). flat2_gate_adjust returns a cand_len as the
   gates should see it (>= true cand_len, permissive: extra trials
   only, never a skipped winner). */
static size_t g_flat2_gate_len=0;
static size_t flat2_gate_adjust(size_t cand_len,size_t best_len){
    /* merge4: DP inactive (plain/HP_MERGE3-only) -> identity, so
       tournament gates are exactly merge3's */
    if((getenv("HP_FLATDP_OFF")&&atoi(getenv("HP_FLATDP_OFF")))||
       !((getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))||
         (getenv("HP_FLATDP")&&atoi(getenv("HP_FLATDP")))))
        return cand_len;
    if(!g_flat2_gate_len||!cand_len)return cand_len;
    size_t g=g_flat2_gate_len<best_len?g_flat2_gate_len:best_len;
    return cand_len>g?cand_len:g;
}
