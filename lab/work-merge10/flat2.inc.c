/* ---------- flat2 mode (work-flat2, hdr[3]=12) ----------
   Ideas only, clean-room: palette (<=4096, variant <=16384, partial +
   literal escape) + neighbor value-set tokens (copy W/N/NW/NE/WW/NN)
   with eq6 neighbor-equality contexts (a==b,a==c,a==d,a==ww,b==c,b==nn)
   x alpha-class x prev-token, run / vertical-match tokens, MTF recent
   palette value set, learned frequent channel-delta palette, LZ over
   palette-index stream, palette-blob planar-delta re-compaction,
   NN-greedy palette ordering. Clustered rANS (ans_build), alphabet
   trimmed to max symbol used. All variants trial-encoded by caller
   tournament; never-worse by mode selection. */
#define F2_NCTX 2048
#define F2_CTX_IDXRES 1024
#define F2_CTX_LIT 1216
#define F2_CTX_LEN 1248
#define F2_CTX_MTF 1272
#define F2_CTX_DELTA 1280
#define F2_CTX_LZ 1288
typedef struct { ASym *s; size_t n,cap; Extra *e; size_t ne,cape; int maxsym; } F2Buf;
static void f2_sym(F2Buf*b,int sym,int ctx,int *res_cnt){
    if(sym>=256||ctx>=F2_NCTX){ fprintf(stderr,"flat2 sym/ctx overflow %d %d\n",sym,ctx); exit(2); }
    if(sym>b->maxsym)b->maxsym=sym;
    if(b->n>=b->cap){ b->cap=b->cap?b->cap*2:1<<20;
        b->s=realloc(b->s,sizeof(ASym)*b->cap); }
    b->s[b->n].sym=(uint16_t)sym; b->s[b->n].small=-1; b->s[b->n].ctx=ctx; b->n++;
    res_cnt[ctx*256+sym]++;
}
static void f2_hyb(F2Buf*b,int v,int ctx,int *res_cnt){
    uint32_t ex; int nb; int t=hyb_token(v,&ex,&nb);
    f2_sym(b,t,ctx,res_cnt);
    if(nb){ if(b->ne>=b->cape){ b->cape=b->cape?b->cape*2:1<<20;
                b->e=realloc(b->e,sizeof(Extra)*b->cape); }
            b->e[b->ne].val=ex; b->e[b->ne].nbits=(uint8_t)nb; b->ne++; }
}
/* idx16 per pixel for ordered palette (np<=16384); 0xFFFF = not in palette */
static uint16_t *f2_idx(uint32_t*px,size_t n,PalEnt*pal,int np){
    int cap=1024; while(cap<np*4)cap*=2;
    int shift=32-__builtin_ctz((unsigned)cap);
    uint32_t *keys=malloc(cap*4); int *pos=malloc(cap*4);
    uint8_t *used=calloc(cap,1);
    for(int i=0;i<np;i++){ uint32_t k=pal[i].col;
        int s=(int)((uint32_t)((k^(k>>18))*0x9E3779B1u)>>shift);
        while(used[s]) s=(s+1)&(cap-1);
        used[s]=1; keys[s]=k; pos[s]=i; }
    uint16_t *idx=malloc(n*2);
    for(size_t i=0;i<n;i++){ uint32_t k=px[i];
        int s=(int)((uint32_t)((k^(k>>18))*0x9E3779B1u)>>shift);
        while(used[s]&&keys[s]!=k) s=(s+1)&(cap-1);
        idx[i]=used[s]?(uint16_t)pos[s]:0xFFFF; }
    free(keys);free(pos);free(used); return idx;
}
static int f2_cmp_nn_start(const void*A,const void*B){ return cmp_freq(A,B); }
/* greedy nearest-neighbor palette order (np<=4096), start = most frequent */
static void f2_order_nn(PalEnt*pal,int np){
    if(np<=2)return;
    qsort(pal,np,sizeof(PalEnt),f2_cmp_nn_start);
    PalEnt *out=malloc(sizeof(PalEnt)*np); uint8_t *used=calloc(np,1);
    out[0]=pal[0]; used[0]=1;
    for(int i=1;i<np;i++){
        uint32_t cur=out[i-1].col; int best=-1; long bestd=1L<<60;
        for(int j=0;j<np;j++){ if(used[j])continue;
            long d=0;
            for(int c=0;c<3;c++){ int dd=(int)((pal[j].col>>(8*c))&0xFF)-(int)((cur>>(8*c))&0xFF); d+=dd<0?-dd:dd; }
            int da=(int)(pal[j].col>>24)-(int)(cur>>24); d+=2*(da<0?-da:da);
            if(d<bestd){bestd=d;best=j;}
        }
        out[i]=pal[best]; used[best]=1;
    }
    memcpy(pal,out,sizeof(PalEnt)*np); free(out); free(used);
}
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

/* variant ids:
   20 eq6 per-pixel pal4096 alpha-order split4
   21 =20 + run/vm thr2        32 run/vm thr8   33 run/vm thr4
   22 =21 + MTF                27 =21 + LZ      37 =22 + LZ
   23 =21 pal16384             36 =20 pal16384
   24 =21 freq order           34 =21 NN order (np<=4096)
   25 =21 split2               26 =21 split3
   28 =20 eq6-only ctx         31 =21 rich prevclass ctx
   29 =21 + learned delta      35 =21 + delta only for literal px
   30 =21 palette planar-delta blob transform
   38 =22 pal16384             39 =37 pal16384  40 =22+delta35
   41 =40 pal16384             42 =21 + MTF rank<8 only
   43 =20 + MTF (no run/vm)    44 =43 pal16384
   45 =22 run/vm thr4          46 =22 run/vm thr8
   47 =21 ctx eq6 x prev0 only (no aclass)  48 =22 ctx eq6 x prev0
   49 =48 pal16384             50 =48 + delta35  51 =50 pal16384
   52 =48 + LZ                 53 =52 pal16384
   54 =48 + idxres ctx eq6 x aclass  55 =54 pal16384
   56 =43 + LZ   57 =44 + LZ   58 =43 + delta35   59 =44 + delta35
   60 =43 ctx eq6 x prev0   61 =60 pal16384
   62 =43 + idxres ctx eq6 x aclass   63 =62 pal16384
   64 =43 freq order   65 =43 NN order   66 =43 palette planar-delta blob
   67 =43 split2   68 =43 split3   69 =20 split2   70 =20 split3
   71 =43 ctx +edge flag   72 =43 ctx eq6 x aclass x leftrun-bucket
   73 =43 ctx eq6 x aclass x grad-bucket   74 =43 ctx eq6 x prevclass x aclass
   75 =43 ctx eq8 x prev0   76 =43 ctx eq6 x aclass x distinct-bucket
   83 =43 MTF rank<8   84 =43 MTF rank<64
   86 =43 idxres pred=left   87 =43 idxres pred=grad
   88 =43 + delta-all   90 =20 + delta-all   91 =20 + delta-lit
   93 =71 pal16384   94 =72 pal16384   95 =75 pal16384
   96 =43 ctx eq6 x prevclass x grad   98 =74 MTF rank<64   99 =74 split3
   100 =74 palblob   101 =74 NN order   102 =74 no MTF   103 =73 no MTF
   104 =72 no MTF   105 =65+74ctx   106 =65+72ctx   107 =66+74ctx   108 =66+72ctx
   109 =96 pal16384   110 =74 pal16384
   111 =74+DP  112 =101+DP  113 =100+DP  114 =103+DP  115 =43+DP
   116 =20+DP  117 =44+DP   118 =103+DP+VM(no MTF offer)
   119 =20+DP+LZ(no MTF offer)  120 =74+DP+delta palette
   DP vars store the base var id in the stream (no format change). */
static uint8_t *flat2_encode_var(uint32_t*px,int w,int h,int var,size_t*out_len){
    size_t n=(size_t)w*h;
    int var_in=var, dp=0, dp_vm=0, dp_lz=0, dp_delta=0;
    if(var>=111){ /* flatdp: map to base var, stream keeps base id */
        static const int dpbase[]={74,101,100,103,43,20,44,103,20,74};
        if(var>120) return NULL;
        dp=1; var=dpbase[var-111];
        dp_vm=(var_in==118); dp_lz=(var_in==119); dp_delta=(var_in==120);
        if(getenv("HP_FLATDP_VM"))dp_vm=atoi(getenv("HP_FLATDP_VM"));
        if(getenv("HP_FLATDP_LZ"))dp_lz=atoi(getenv("HP_FLATDP_LZ"));
        if(getenv("HP_FLATDP_DELTA"))dp_delta=atoi(getenv("HP_FLATDP_DELTA"));
    }
    int saved_split=g_hyb_split;
    g_hyb_split=(var==25||var==67||var==69)?2:(var==26||var==68||var==70||var==99)?3:4;
    int palcap=(var==23||var==36||var==38||var==39||var==41||var==44||var==49||var==51||var==53||var==55||var==57||var==59||var==61||var==63||var==93||var==94||var==95||var==109||var==110)?16384:4096;
    int runthr=(var==20||var==28||var==36||var==43||var==44||var>=56)?1<<30:
               (var==32||var==46)?8:(var==33||var==45)?4:2;
    int use_mtf=(var==22||var==37||var==38||var==39||var==40||var==41||var==42||var==43||var==44||var==45||var==46||var==48||var==49||var==50||var==51||var==52||var==53||var==54||var==55||(var>=56&&var<=68)||(var>=71&&var<=76)||var==83||var==84||var==86||var==87||var==88||(var>=93&&var<=101)||(var>=105&&var<=110));
    int mtf_max=(var==42||var==83)?8:(var==84||var==98)?64:32;
    int use_lz=(var==27||var==37||var==39||var==52||var==53||var==56||var==57);
    int use_delta=(var==29||var==35||var==40||var==41||var==50||var==51||var==58||var==59||var==88||var==90||var==91)||dp_delta;
    int delta_lit_only=(var==35||var==40||var==41||var==50||var==51||var==58||var==59||var==91);
    int np=0; PalEnt *pal=flat_uniques(px,n,1<<20,&np);
    if(!pal){ g_hyb_split=saved_split; return NULL; }
    if(np>palcap){ qsort(pal,np,sizeof(PalEnt),cmp_freq); np=palcap; }
    if(var==24||var==64) qsort(pal,np,sizeof(PalEnt),cmp_freq);
    else if((var==34||var==65||var==101||var==105||var==106)&&np<=4096) f2_order_nn(pal,np);
    else qsort(pal,np,sizeof(PalEnt),cmp_alpha);
    uint16_t *idx=f2_idx(px,n,pal,np);
    /* learned frequent channel deltas vs left, each channel in [-128,127] */
    int8_t deltas[63][4]; int ndelta=0;
    if(use_delta){
        int cap=1<<16, shift=32-16;
        uint32_t *keys=malloc(cap*4); int *cnt=calloc(cap,4);
        uint8_t *used=calloc(cap,1); int nd=0, overflow=0;
        for(int y=0;y<h&&!overflow;y++) for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            uint32_t pred=x?px[i-1]:(y?px[i-w]:0);
            int d[4],any=0,ok=1;
            for(int c=0;c<4;c++){ d[c]=(int)((px[i]>>(8*c))&0xFF)-(int)((pred>>(8*c))&0xFF);
                if(d[c])any=1; if(d[c]<-128||d[c]>127)ok=0; }
            if(!any||!ok)continue;
            uint32_t k=(uint32_t)(d[0]&0xFF)|((uint32_t)(d[1]&0xFF)<<8)|
                       ((uint32_t)(d[2]&0xFF)<<16)|((uint32_t)(d[3]&0xFF)<<24);
            int s=(int)((uint32_t)((k^(k>>18))*0x9E3779B1u)>>shift);
            while(used[s]&&keys[s]!=k) s=(s+1)&(cap-1);
            if(!used[s]){ used[s]=1; keys[s]=k; nd++;
                if(nd>cap*3/4){ overflow=1; break; } }
            cnt[s]++;
        }
        if(!overflow){
            typedef struct{uint32_t k;int cnt;} DE;
            DE *de=malloc(sizeof(DE)*(nd?nd:1)); int j=0;
            for(int i=0;i<cap;i++) if(used[i]){ de[j].k=keys[i]; de[j].cnt=cnt[i]; j++; }
            int cmp_de(const void*A,const void*B){ return ((const DE*)B)->cnt-((const DE*)A)->cnt; }
            qsort(de,nd,sizeof(DE),cmp_de);
            ndelta=nd<63?nd:63;
            for(int k2=0;k2<ndelta;k2++) memcpy(deltas[k2],&de[k2].k,4);
            free(de);
        }
        free(keys);free(cnt);free(used);
    }
    /* LZ hash chains over idx triples */
    int32_t *lzhead=NULL,*lzprev=NULL;
    if(use_lz){
        lzhead=malloc(sizeof(int32_t)*65536);
        for(int k=0;k<65536;k++)lzhead[k]=-1;
        lzprev=malloc(sizeof(int32_t)*n);
    }
    #define F2_LZ_HASH(p) ((int)((((uint32_t)idx[p]*2654435761u)^((uint32_t)idx[p+1]*40503u)^((uint32_t)idx[p+2]*65599u))>>16)&65535)
    F2Buf b={0}; int *res_cnt=calloc((size_t)F2_NCTX*256,4);
    int mtf[64]; int mtf_n=0; for(int k=0;k<64;k++)mtf[k]=-1;
    int prevtok=3; /* prevclass init */
    size_t i=0;
    while(i<n){
        int x=(int)(i%w), y=(int)(i/w);
        int a=x?idx[i-1]:(y?idx[i-w]:0);
        int bb=y?idx[i-w]:a;
        int c=(x&&y)?idx[i-w-1]:bb;
        int d=(y&&x+1<w)?idx[i-w+1]:bb;
        int ww=x>1?idx[i-2]:a;
        int nn=y>1?idx[i-2*w]:bb;
        int eq6=((a==bb)?1:0)|((a==c)?2:0)|((a==d)?4:0)|((a==ww)?8:0)|((bb==c)?16:0)|((bb==nn)?32:0);
        int eq3=((a==bb)?1:0)|((a==c)?2:0)|((bb==c)?4:0);
        uint32_t leftpx=x?px[i-1]:(y?px[i-w]:0);
        int aclass=((leftpx>>24)==0)?0:(((leftpx>>24)==255)?2:1);
        int ctx=f2_ctx_of(var,eq6,aclass,prevtok,x,y,a,bb,c,d,ww,nn,idx,i,w);
        /* run / vm lengths */
        size_t run=0,vm=0;
        if(runthr<(1<<30)){
            if(x&&px[i]==px[i-1]){ run=1; while(i+run<n&&run<65535&&px[i+run]==px[i])run++; }
            if(y){ while(i+vm<n&&vm<65535&&px[i+vm]==px[i+vm-w])vm++; }
        }
        /* LZ match */
        int lzlen=0,lzdist=0;
        if(use_lz&&i+3<n){
            int hh=F2_LZ_HASH(i);
            int32_t cand=lzhead[hh]; int steps=0;
            while(cand>=0&&steps<32){
                size_t dist=i-(size_t)cand;
                if(dist>(size_t)1<<20)break;
                if(px[cand]==px[i]&&px[cand+1]==px[i+1]&&px[cand+2]==px[i+2]){
                    size_t maxl=n-i; if(maxl>4096)maxl=4096;
                    size_t L=3; while(L<maxl&&px[cand+L]==px[i+L])L++;
                    if((int)L>lzlen){lzlen=(int)L;lzdist=(int)dist; if(L>=256)break;}
                }
                cand=lzprev[cand]; steps++;
            }
        }
        int tok=-1; size_t adv=1;
        if(use_lz&&lzlen>=8&&(size_t)lzlen>run&&(size_t)lzlen>vm){
            tok=11; adv=lzlen;
            f2_sym(&b,11,ctx,res_cnt);
            f2_hyb(&b,lzlen-1,F2_CTX_LEN+2*8+eq3,res_cnt);
            int dy=lzdist/w, dx=lzdist%w;
            if(dx>w/2){dx-=w;dy+=1;}
            f2_hyb(&b,dy,F2_CTX_LZ+eq3,res_cnt);
            f2_hyb(&b,zz_enc(dx),F2_CTX_LZ+8+eq3,res_cnt);
        } else if(run>=(size_t)runthr&&run>=vm){
            tok=8; adv=run;
            f2_sym(&b,8,ctx,res_cnt);
            f2_hyb(&b,(int)run-1,F2_CTX_LEN+0*8+eq3,res_cnt);
        } else if(vm>=(size_t)runthr){
            tok=9; adv=vm;
            f2_sym(&b,9,ctx,res_cnt);
            f2_hyb(&b,(int)vm-1,F2_CTX_LEN+1*8+eq3,res_cnt);
        } else {
            /* neighbor copy by exact pixel */
            int candpos[6];
            candpos[0]=x?(int)i-1:(y?(int)i-w:-1);
            candpos[1]=y?(int)i-w:candpos[0];
            candpos[2]=(x&&y)?(int)i-w-1:candpos[1];
            candpos[3]=(y&&x+1<w)?(int)i-w+1:candpos[1];
            candpos[4]=x>1?(int)i-2:candpos[0];
            candpos[5]=y>1?(int)i-2*w:candpos[1];
            int hit=-1;
            for(int k=0;k<6;k++)
                if(candpos[k]>=0&&px[candpos[k]]==px[i]){hit=k;break;}
            if(hit>=0){ tok=hit; f2_sym(&b,hit,ctx,res_cnt); }
            else {
                int rank=-1;
                if(use_mtf&&idx[i]!=0xFFFF)
                    for(int k=0;k<mtf_n&&k<mtf_max;k++) if(mtf[k]==idx[i]){rank=k;break;}
                int didx=-1;
                if(use_delta&&!dp_delta&&ndelta&&(!delta_lit_only||idx[i]==0xFFFF)){
                    int dd[4],ok=1;
                    for(int ch=0;ch<4;ch++){ dd[ch]=(int)((px[i]>>(8*ch))&0xFF)-(int)((leftpx>>(8*ch))&0xFF);
                        if(dd[ch]<-128||dd[ch]>127)ok=0; }
                    if(ok) for(int k=0;k<ndelta;k++){
                        if(deltas[k][0]==dd[0]&&deltas[k][1]==dd[1]&&deltas[k][2]==dd[2]&&deltas[k][3]==dd[3]){didx=k;break;}
                    }
                }
                if(rank>=0){
                    tok=10; f2_sym(&b,10,ctx,res_cnt);
                    f2_sym(&b,rank,F2_CTX_MTF+eq3,res_cnt);
                } else if(didx>=0){
                    tok=12; f2_sym(&b,12,ctx,res_cnt);
                    f2_sym(&b,didx,F2_CTX_DELTA+eq3,res_cnt);
                } else if(idx[i]!=0xFFFF){
                    tok=6; f2_sym(&b,6,ctx,res_cnt);
                    int ep=var==86?(a==0xFFFF?0:a):var==87?((a==0xFFFF?0:a)+(bb==0xFFFF?0:bb)-(c==0xFFFF?0:c)):med(a==0xFFFF?0:a,bb==0xFFFF?0:bb,c==0xFFFF?0:c);
                    int ictx=F2_CTX_IDXRES+((var==54||var==55||var==62||var==63)?eq6*3+aclass:eq6);
                    if(ictx>=F2_CTX_LIT)ictx=F2_CTX_IDXRES+eq6;
                    f2_hyb(&b,zz_enc((int)idx[i]-ep),ictx,res_cnt);
                } else {
                    tok=7; f2_sym(&b,7,ctx,res_cnt);
                    uint32_t pa=x?px[i-1]:(y?px[i-w]:0);
                    uint32_t pb=y?px[i-w]:pa;
                    uint32_t pc=(x&&y)?px[i-w-1]:pb;
                    for(int ch=0;ch<4;ch++){
                        int va=(pa>>(8*ch))&0xFF, vb=(pb>>(8*ch))&0xFF, vc=(pc>>(8*ch))&0xFF;
                        int v=(px[i]>>(8*ch))&0xFF;
                        f2_hyb(&b,zz_enc(v-med(va,vb,vc)),F2_CTX_LIT+ch*8+eq3,res_cnt);
                    }
                }
            }
        }
        /* MTF update once per token, with first pixel's idx if in palette */
        if(idx[i]!=0xFFFF){
            int v=idx[i],pos=-1;
            for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
            if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
            for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
            mtf[0]=v;
        }
        prevtok=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:(tok==10||tok==11)?2:3;
        if(use_lz){
            for(size_t k=i;k<i+adv&&k+2<n;k++){
                int h2=F2_LZ_HASH(k); lzprev[k]=lzhead[h2]; lzhead[h2]=(int32_t)k;
            }
        }
        i+=adv;
    }
    free(lzhead); free(lzprev);
    /* cache stream: var,np,palette[,ndelta,deltas] */
    size_t cslen=1+2+(size_t)np*4+1+(size_t)ndelta*4;
    uint8_t *cs=malloc(cslen); size_t op=0;
    cs[op++]=(uint8_t)var; cs[op++]=np&0xFF; cs[op++]=(np>>8)&0xFF;
    if(var==30||var==66||var==100||var==107||var==108){ /* planar delta palette */
        for(int ch=0;ch<4;ch++){ int prev=0;
            for(int k=0;k<np;k++){ int v=(pal[k].col>>(8*ch))&0xFF;
                cs[op++]=(uint8_t)(v-prev); prev=v; } }
    } else for(int k=0;k<np;k++){ memcpy(cs+op,&pal[k].col,4); op+=4; }
    cs[op++]=(uint8_t)ndelta;
    for(int k=0;k<ndelta;k++){ memcpy(cs+op,deltas[k],4); op+=4; }
    { size_t zcap=ZSTD_compressBound(cslen); uint8_t *zb=malloc(zcap+5);
      size_t zl=ZSTD_compress(zb+5,zcap,cs+1,cslen-1,19);
      if(!ZSTD_isError(zl)&&zl+5<cslen){
          zb[0]=cs[0]|128; uint32_t ol=(uint32_t)(cslen-1);
          memcpy(zb+1,&ol,4); free(cs); cs=zb; cslen=zl+5;
      } else free(zb); }
    int alpha=b.maxsym+1; if(alpha<16)alpha=16; if(alpha>256)alpha=256;
    /* res_cnt is NCTX*256; ans_build expects NCTX*alpha_res packed:
       repack when alpha<256 */
    int *rc=res_cnt;
    if(alpha<256){
        rc=calloc((size_t)F2_NCTX*alpha,4);
        for(int c2=0;c2<F2_NCTX;c2++)
            memcpy(rc+(size_t)c2*alpha,res_cnt+(size_t)c2*256,sizeof(int)*alpha);
    }
    g_palette=1;
    static const int Ks_big[]={8,16};
    static const int Ks_all[]={4,8,16,32};
    const int *Ks=n>8000000?Ks_big:Ks_all;
    int nk=n>8000000?2:4;
    if(getenv("HP_FLAT2_K")){ static int one[1]; one[0]=atoi(getenv("HP_FLAT2_K")); Ks=one; nk=1; }
    uint8_t *best=NULL; size_t best_len=0;
    AnsCosts greedy_ac; memset(&greedy_ac,0,sizeof(greedy_ac));
    int have_gac=0;
    for(int k=0;k<nk;k++){
        size_t len; AnsCosts ac_tmp; memset(&ac_tmp,0,sizeof(ac_tmp));
        uint8_t *p=ans_build_c(b.s,b.n,rc,F2_NCTX,alpha,
                               NULL,0,b.e,b.ne,cs,cslen,Ks[k],&len,
                               dp?&ac_tmp:NULL);
        if(!best||len<best_len){ free(best); best=p; best_len=len;
            f2dp_free_ac(&greedy_ac); greedy_ac=ac_tmp; have_gac=dp;
        } else { free(p); f2dp_free_ac(&ac_tmp); }
    }
    if(!g_flat2_gate_len||best_len<g_flat2_gate_len)
        g_flat2_gate_len=best_len;
    if(dp){
        const char *cseq=getenv("HP_FLATDP_COSTSEQ");
        if(!cseq||!cseq[0])cseq=g_tier==0?"0101":g_tier==1?"01":"0";
        int iter=hp_env_int("HP_FLATDP_ITER",(int)strlen(cseq));
        if(iter<1)iter=1; if(iter>6)iter=6;
        int cmode_fix=hp_env_int("HP_FLATDP_COST",-1);
        double t_dp0=now_s();
        double M=hp_env_int("HP_FLATDP_M",16);
        int use_run=hp_env_int("HP_FLATDP_RUN",1);
        int use_lit=hp_env_int("HP_FLATDP_LIT",1);
        int mtf_offer=(dp_vm||dp_lz)?0:hp_env_int("HP_FLATDP_MTF",64);
        F2DP *pre=f2dp_prep(px,idx,w,h,var,use_delta,ndelta,deltas,
                             dp_vm,dp_lz);
        double t_prep=now_s();
        int cmode0=cmode_fix>=0?cmode_fix:cseq[0]-'0';
        float *cost=f2dp_costs(res_cnt,have_gac?&greedy_ac:NULL,cmode0,M);
        double greedy_est=0;
        for(size_t q=0;q<b.n;q++)
            greedy_est+=cost[(size_t)b.s[q].ctx*256+b.s[q].sym];
        for(size_t q=0;q<b.ne;q++)greedy_est+=b.e[q].nbits;
        uint64_t prev_hash=0;
        for(int it=0;it<iter;it++){
            int cmode=cmode_fix>=0?cmode_fix
                      :cseq[it%(int)strlen(cseq)]-'0';
            double t_it0=now_s();
            F2Buf db={0}; int *drc=calloc((size_t)F2_NCTX*256,4);
            double est=0; long tc[13];
            uint64_t hh=f2dp_run(pre,cost,px,idx,w,h,var,mtf_offer,
                                 use_run,dp_vm,dp_lz,use_lit,
                                 &db,drc,&est,tc);
            int dalpha=db.maxsym+1;
            if(dalpha<16)dalpha=16; if(dalpha>256)dalpha=256;
            int *drcp=drc;
            if(dalpha<256){
                drcp=calloc((size_t)F2_NCTX*dalpha,4);
                for(int c2=0;c2<F2_NCTX;c2++)
                    memcpy(drcp+(size_t)c2*dalpha,drc+(size_t)c2*256,
                           sizeof(int)*dalpha);
            }
            double t_run=now_s();
            uint8_t *dbest=NULL; size_t dbest_len=0;
            AnsCosts dac; memset(&dac,0,sizeof(dac)); int have_dac=0;
            static const int Ks_mid_big[]={32,64};
            static const int Ks_mid_small[]={8,16};
            static const int Ks_fin_big[]={16,32,64};
            const int *dKs=Ks; int dnk=nk;
            if(!getenv("HP_FLAT2_K")){
                if(it+1<iter){ dKs=n>=500000?Ks_mid_big:Ks_mid_small; dnk=2; }
                else if(n>=500000&&n<=8000000){ dKs=Ks_fin_big; dnk=3; }
            }
            for(int k=0;k<dnk;k++){
                size_t len; AnsCosts ac_tmp; memset(&ac_tmp,0,sizeof(ac_tmp));
                uint8_t *p=ans_build_c(db.s,db.n,drcp,F2_NCTX,dalpha,
                                       NULL,0,db.e,db.ne,cs,cslen,dKs[k],
                                       &len,dp?&ac_tmp:NULL);
                if(!dbest||len<dbest_len){ free(dbest); dbest=p;
                    dbest_len=len; f2dp_free_ac(&dac); dac=ac_tmp;
                    have_dac=1;
                } else { free(p); f2dp_free_ac(&ac_tmp); }
            }
            fprintf(stderr," flatdp var%d base%d iter%d cost%d M%.0f "
                    "estB=%.0f greedyEstB=%.0f blob=%zu greedy=%zu "
                    "tok neigh%ld mtf%ld ires%ld lit%ld run%ld vm%ld "
                    "lz%ld delta%ld\n",
                    var_in,var,it,cmode,M,est/8,greedy_est/8,dbest_len,
                    best_len,tc[0]+tc[1]+tc[2]+tc[3]+tc[4]+tc[5],tc[10],
                    tc[6],tc[7],tc[8],tc[9],tc[11],tc[12]);
            if(dbest&&dbest_len<best_len){ free(best); best=dbest;
                best_len=dbest_len; } else free(dbest);
            free(db.s); free(db.e); if(drcp!=drc)free(drcp);
            if(hh==prev_hash){ f2dp_free_ac(&dac); free(drc); break; }
            prev_hash=hh;
            if(getenv("HP_FLATDP_TIME"))
                fprintf(stderr," flatdp-time var%d iter%d prep=%.2f "
                        "run=%.2f ans=%.2f\n",var_in,it,t_prep-t_dp0,
                        t_run-t_it0,now_s()-t_run);
            if(it+1<iter){ free(cost);
                int cmode_next=cmode_fix>=0?cmode_fix
                    :cseq[(it+1)%(int)strlen(cseq)]-'0';
                cost=f2dp_costs(drc,have_dac?&dac:NULL,cmode_next,M); }
            f2dp_free_ac(&dac); free(drc);
        }
        free(cost); f2dp_free(pre);
    }
    f2dp_free_ac(&greedy_ac);
    g_palette=0;
    if(getenv("HP_DEBUG")) fprintf(stderr,"  flat2 var%d np=%d ndelta=%d nsym=%zu alpha=%d len=%zu\n",
                                   var,np,ndelta,b.n,alpha,best_len);
    free(cs); free(b.s); free(b.e); free(res_cnt); if(rc!=res_cnt)free(rc);
    free(pal); free(idx);
    *out_len=best_len; g_hyb_split=saved_split; return best;
    #undef F2_LZ_HASH
}
static int g_flat2_uniq_hint=-1; /* >0: exact uniq<=16384 from probe */
static int flat2_scout(uint32_t*px,int w,int h,double*hit_out){
    /* sampled neighbor-hit rate: trial flat2 when flat structure present */
    int rstep=h>256?h/256:1;
    long hit=0,tot=0;
    for(int y=0;y<h;y+=rstep) for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x; tot++;
        if((x&&px[i]==px[i-1])||(y&&px[i]==px[i-w]))hit++;
    }
    double rate=tot?(double)hit/tot:0;
    if(hit_out)*hit_out=rate;
    return rate>=(g_tier==0?0.70:0.85);
}
static uint8_t *flat2_encode(uint32_t*px,int w,int h,size_t*out_len,int*var_out){
    size_t n=(size_t)w*h;
    g_flat2_gate_len=0;
    int only=getenv("HP_FLAT2_ONLY")?atoi(getenv("HP_FLAT2_ONLY")):-1;
    static const int defvars[]={20,43,44,111,112,113,114};
    static const int fastvars[]={20,43,111,112,114};
    static const int editvars[]={43,111,114};
    static const int olddef[]={20,43,44,74,100,101,103};
    static const int oldfast[]={20,43,74,101,103};
    static const int oldedit[]={43,74,103};
    static const int bigvars[]={20,43};
    static const int allvars[]={20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75,76,83,84,86,87,88,90,91,93,94,95,96,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,116,117,118,119,120};
    int dp_off=(getenv("HP_FLATDP_OFF")&&atoi(getenv("HP_FLATDP_OFF")))||
        !((getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))||
          (getenv("HP_FLATDP")&&atoi(getenv("HP_FLATDP"))));
    const int *vars=dp_off?olddef:defvars; int nv=7;
    if(getenv("HP_FLAT2_ALL")){ vars=allvars; nv=91; }
    else if(n>8000000){ vars=bigvars; nv=2; }
    else if(g_tier==1){ vars=dp_off?oldfast:fastvars; nv=5; }
    else if(g_tier==2){ vars=dp_off?oldedit:editvars; nv=3; }
    if(only>=0){ vars=allvars; nv=91; }
    uint8_t *best=NULL; size_t best_len=0; int best_var=-1;
    for(int vi=0;vi<nv;vi++){
        int var=vars[vi];
        if(only>=0&&var!=only)continue;
        if(only<0&&(var==44||var==117)&&g_flat2_uniq_hint>0&&g_flat2_uniq_hint<=4096
           &&!getenv("HP_FLAT2_ALL")){
            fprintf(stderr," flat2 skip var44 uniq=%d\n",g_flat2_uniq_hint);
            continue; }
        size_t len; uint8_t *p=flat2_encode_var(px,w,h,var,&len);
        if(!p)continue;
        if(getenv("HP_DEBUG")) fprintf(stderr," flat2 cand var%d %zu\n",var,len);
        if(!best||len<best_len){ free(best); best=p; best_len=len; best_var=var; }
        else free(p);
    }
    *out_len=best_len; if(var_out)*var_out=best_var; return best;
}
static int flat2_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){
    size_t n=(size_t)w*h;
    AnsPayload ap; if(!ans_parse(data,len,&ap)) return 1;
    const uint8_t *cs=ap.cache;
    if(ap.cache_len<4) return 1;
    int var=cs[0]; static uint8_t *csbuf=NULL;
    if(var&128){ uint32_t ol; memcpy(&ol,cs+1,4);
        if(ol>64u*1024*1024||ap.cache_len<5) return 1;
        csbuf=realloc(csbuf,ol+1); csbuf[0]=var&127;
        if(ZSTD_isError(ZSTD_decompress(csbuf+1,ol,cs+5,ap.cache_len-5))) return 1;
        cs=csbuf; var&=127; }
    int np=cs[1]|(cs[2]<<8);
    if(np>16384) return 1;
    uint32_t *pal=malloc(sizeof(uint32_t)*(np?np:1));
    if(var==30||var==66||var==100||var==107||var==108){
        for(int k=0;k<np;k++)pal[k]=0;
        size_t op=3;
        for(int ch=0;ch<4;ch++){ int prev=0;
            for(int k=0;k<np;k++){ prev=(prev+cs[op++])&0xFF;
                pal[k]|=(uint32_t)prev<<(8*ch); } }
    } else memcpy(pal,cs+3,(size_t)np*4);
    int ndelta=cs[3+(size_t)np*4];
    const int8_t *deltas=(const int8_t*)(cs+3+(size_t)np*4+1);
    if(ndelta>63) return 1;
    /* color -> idx hash for MTF sync after delta/literal */
    int pcap=1024; while(pcap<np*4)pcap*=2;
    int pshift=32-__builtin_ctz((unsigned)pcap);
    uint32_t *pkeys=malloc(pcap*4); int *ppos=malloc(pcap*4);
    uint8_t *pused=calloc(pcap,1);
    for(int k=0;k<np;k++){ int s=(int)((uint32_t)((pal[k]^(pal[k]>>18))*0x9E3779B1u)>>pshift);
        while(pused[s])s=(s+1)&(pcap-1);
        pused[s]=1; pkeys[s]=pal[k]; ppos[s]=k; }
    uint16_t *idx=malloc(n*2);
    RDec rd; rans_dec_init(&rd,ap.ans,ap.ans_len);
    BitRd br={ap.extra,0};
    #define F2_DEC(ctx) rans_dec_sym(&rd,&ap.hists[ap.assign[ctx]])
    #define F2_HYB(ctx) hyb_decode(F2_DEC(ctx),&br)
    int mtf[64]; int mtf_n=0; for(int k=0;k<64;k++)mtf[k]=-1;
    int prevtok=3;
    size_t i=0;
    while(i<n){
        int x=(int)(i%w), y=(int)(i/w);
        int a=x?idx[i-1]:(y?idx[i-w]:0);
        int bb=y?idx[i-w]:a;
        int c=(x&&y)?idx[i-w-1]:bb;
        int d=(y&&x+1<w)?idx[i-w+1]:bb;
        int ww=x>1?idx[i-2]:a;
        int nn=y>1?idx[i-2*w]:bb;
        int eq6=((a==bb)?1:0)|((a==c)?2:0)|((a==d)?4:0)|((a==ww)?8:0)|((bb==c)?16:0)|((bb==nn)?32:0);
        int eq3=((a==bb)?1:0)|((a==c)?2:0)|((bb==c)?4:0);
        uint32_t leftpx=x?px[i-1]:(y?px[i-w]:0);
        int aclass=((leftpx>>24)==0)?0:(((leftpx>>24)==255)?2:1);
        int ctx=f2_ctx_of(var,eq6,aclass,prevtok,x,y,a,bb,c,d,ww,nn,idx,i,w);
        int tok=F2_DEC(ctx);
        size_t adv=1;
        if(tok>=0&&tok<=5){
            int candpos[6];
            candpos[0]=x?(int)i-1:(y?(int)i-w:-1);
            candpos[1]=y?(int)i-w:candpos[0];
            candpos[2]=(x&&y)?(int)i-w-1:candpos[1];
            candpos[3]=(y&&x+1<w)?(int)i-w+1:candpos[1];
            candpos[4]=x>1?(int)i-2:candpos[0];
            candpos[5]=y>1?(int)i-2*w:candpos[1];
            if(candpos[tok]<0){ free(pal);free(idx); return 1; }
            px[i]=px[candpos[tok]]; idx[i]=idx[candpos[tok]];
        } else if(tok==6){
            int ep=var==86?(a==0xFFFF?0:a):var==87?((a==0xFFFF?0:a)+(bb==0xFFFF?0:bb)-(c==0xFFFF?0:c)):med(a==0xFFFF?0:a,bb==0xFFFF?0:bb,c==0xFFFF?0:c);
            int ictx=F2_CTX_IDXRES+((var==54||var==55||var==62||var==63)?eq6*3+aclass:eq6);
            if(ictx>=F2_CTX_LIT)ictx=F2_CTX_IDXRES+eq6;
            int v=ep+zz_dec(F2_HYB(ictx));
            if(v<0||v>=np){ free(pal);free(idx); return 1; }
            idx[i]=(uint16_t)v; px[i]=pal[v];
        } else if(tok==7){
            uint32_t pa=x?px[i-1]:(y?px[i-w]:0);
            uint32_t pb=y?px[i-w]:pa;
            uint32_t pc=(x&&y)?px[i-w-1]:pb;
            uint32_t v=0;
            for(int ch=0;ch<4;ch++){
                int va=(pa>>(8*ch))&0xFF, vb=(pb>>(8*ch))&0xFF, vc=(pc>>(8*ch))&0xFF;
                int nv=med(va,vb,vc)+zz_dec(F2_HYB(F2_CTX_LIT+ch*8+eq3));
                v|=(uint32_t)(nv&0xFF)<<(8*ch);
            }
            px[i]=v; idx[i]=0xFFFF;
            int s=(int)((uint32_t)((v^(v>>18))*0x9E3779B1u)>>pshift);
            while(pused[s]&&pkeys[s]!=v)s=(s+1)&(pcap-1);
            if(pused[s])idx[i]=(uint16_t)ppos[s];
        } else if(tok==8||tok==9){
            int L=1+F2_HYB(F2_CTX_LEN+(tok==8?0:8)+eq3);
            if(L<1||i+L>n){ free(pal);free(idx); return 1; }
            if(tok==8){ if(!x){ free(pal);free(idx); return 1; }
                for(int k=0;k<L;k++){ idx[i+k]=idx[i-1]; px[i+k]=px[i-1]; } }
            else { if(!y){ free(pal);free(idx); return 1; }
                for(int k=0;k<L;k++){ idx[i+k]=idx[i+k-w]; px[i+k]=px[i+k-w]; } }
            adv=L;
        } else if(tok==10){
            int rank=F2_DEC(F2_CTX_MTF+eq3);
            if(rank<0||rank>=mtf_n){ free(pal);free(idx); return 1; }
            idx[i]=(uint16_t)mtf[rank]; px[i]=pal[mtf[rank]];
        } else if(tok==11){
            int L=1+F2_HYB(F2_CTX_LEN+16+eq3);
            int dy=F2_HYB(F2_CTX_LZ+eq3);
            int dx=zz_dec(F2_HYB(F2_CTX_LZ+8+eq3));
            long dist=(long)dy*w+dx;
            if(L<1||dist<1||(size_t)dist>i||i+L>n){ free(pal);free(idx); return 1; }
            for(int k=0;k<L;k++){ idx[i+k]=idx[i+k-dist]; px[i+k]=px[i+k-dist]; }
            adv=L;
        } else if(tok==12){
            int didx=F2_DEC(F2_CTX_DELTA+eq3);
            if(didx<0||didx>=ndelta){ free(pal);free(idx); return 1; }
            uint32_t v=0;
            for(int ch=0;ch<4;ch++){
                int nv=((leftpx>>(8*ch))&0xFF)+deltas[didx*4+ch];
                v|=(uint32_t)(nv&0xFF)<<(8*ch);
            }
            px[i]=v; idx[i]=0xFFFF;
            int s=(int)((uint32_t)((v^(v>>18))*0x9E3779B1u)>>pshift);
            while(pused[s]&&pkeys[s]!=v)s=(s+1)&(pcap-1);
            if(pused[s])idx[i]=(uint16_t)ppos[s];
        } else { free(pal);free(idx); return 1; }
        if(idx[i]!=0xFFFF){
            int v=idx[i],pos=-1;
            for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
            if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
            for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
            mtf[0]=v;
        }
        prevtok=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:(tok==10||tok==11)?2:3;
        i+=adv;
    }
    free(pal); free(idx); free(pkeys); free(ppos); free(pused);
    return 0;
    #undef F2_DEC
    #undef F2_HYB
}
