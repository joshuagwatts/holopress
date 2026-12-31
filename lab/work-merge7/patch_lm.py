#!/usr/bin/env python3
"""Long-match lane patch: merge6 -> work-longmatch candidate.
Asserted replacements, atomic writes. HP_LONGMATCH=1 enables;
without it encoder paths are merge6-identical (new code gated).
hdr22 payload: byte0 subformat (0=flat2-lm, 1=mixg-lm)."""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(fname, pairs):
    path = os.path.join(BASE, fname)
    src = open(path).read()
    for old, new in pairs:
        if src.count(old) != 1:
            sys.exit(f"{fname}: anchor count {src.count(old)} != 1:\n{old[:200]}")
        src = src.replace(old, new)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(src)
    os.replace(tmp, path)
    print(fname, "patched", len(pairs))

HP = []
# ---- globals ----
HP.append((r"""static _Thread_local int g_wp_tile=0;""",
r"""static _Thread_local int g_wp_tile=0;
/* ---- long-match lane (work-longmatch, hdr22) ----
   g_lm: encoder candidate generation + DP offers upgraded.
   g_lm_dict: frequent far distances coded by index (mixg-lm).
   g_lm_mtfpx: flat2-lm decoder MTF updates every covered pixel. */
static _Thread_local int g_lm=0;
static _Thread_local int g_lm_mtfpx=0;
static _Thread_local int g_lm_dict[16];
static _Thread_local int g_lm_ndict=0;
static int lm_enabled(void){
    const char*e=getenv("HP_LONGMATCH");
    if(e) return atoi(e)!=0;
    const char*c=getenv("HP_CAND");
    return c&&strstr(c,"longmatch")!=NULL; }
static int lm_dict_idx(int dist){
    for(int i=0;i<g_lm_ndict;i++) if(g_lm_dict[i]==dist) return i;
    return -1; }
static float lm_dist_cost_est(int dist,int w){
    if(lm_dict_idx(dist)>=0) return 6.0f;
    int dy=dist/w, dx=dist%w; if(dx>w/2){dx-=w;dy+=1;}
    float c=8.0f;
    if(dy) c+=2.0f*(31-__builtin_clz((unsigned)dy));
    if(dx) c+=2.0f*(31-__builtin_clz((unsigned)(dx<0?-2*dx-1:2*dx)));
    return c; }"""))

# ---- GPrep cand stride ----
HP.append((r"""    uint16_t *cand_len; /* n*3 */
    int *cand_dist;/* n*3 */""",
r"""    uint16_t *cand_len; /* n*cand_stride */
    int *cand_dist;/* n*cand_stride */
    int cand_stride;"""))
HP.append((r"""static _Thread_local uint16_t *g_shared_cl=NULL;
static _Thread_local int *g_shared_cd=NULL;""",
r"""static _Thread_local uint16_t *g_shared_cl=NULL;
static _Thread_local int *g_shared_cd=NULL;
static _Thread_local int g_shared_stride=3;"""))
HP.append((r"""    g_shared_cidx=NULL; g_shared_cidx11=NULL; g_shared_mtf=NULL;
    g_shared_cl=NULL; g_shared_cd=NULL;""",
r"""    g_shared_cidx=NULL; g_shared_cidx11=NULL; g_shared_mtf=NULL;
    g_shared_cl=NULL; g_shared_cd=NULL; g_shared_stride=3;"""))
HP.append((r"""    else { g->cidx=malloc(sizeof(int16_t)*n); g->mtf=malloc(sizeof(int16_t)*n);
           g->cand_len=calloc(n*3,sizeof(uint16_t)); g->cand_dist=calloc(n*3,sizeof(int)); }""",
r"""    else { g->cidx=malloc(sizeof(int16_t)*n); g->mtf=malloc(sizeof(int16_t)*n);
           g->cand_stride=g_lm?8:3;
           g->cand_len=calloc(n*g->cand_stride,sizeof(uint16_t));
           g->cand_dist=calloc(n*g->cand_stride,sizeof(int)); }
    if(shared) g->cand_stride=g_shared_stride;"""))

# ---- match candidate generation: lm branch ----
old_cand = r"""    /* match candidates: hash chains + explicit near checks */
    #define GHBITS 16"""
new_cand = r"""    if(g_lm){
    /* long-match candidates: 4px hash, full window, adaptive chain,
       up to 8 Pareto (len, dist-cost) slots; slot0=near best,
       slot1=far best score (copy-predict slots keep meaning).
       Dict distances checked explicitly. */
    int HB=n>262144?20:18;
    int32_t *head=malloc((size_t)(1<<HB)*4), *prev=malloc(n*4);
    for(int i=0;i<(1<<HB);i++) head[i]=-1;
    int chain_lim=hp_env_int("HP_LM_CHAIN",hp_tier_env()==0?(n>1048576?128:512):64);
    for(size_t i=0;i<n;i++){
        int cl[40],cd[40],nc=0;
        if(i+3<n){
            size_t maxlen=n-i; if(maxlen>8192)maxlen=8192;
            for(int k=0;k<10;k++){
                int dist=g_near_dists[k];
                if(dist<1||(size_t)dist>i) continue;
                if(px[i-dist]!=px[i]||px[i-dist+1]!=px[i+1]) continue;
                size_t len=match_len(px,i-dist,i,maxlen);
                if(len>=2&&nc<40){ cl[nc]=(int)len; cd[nc]=dist; nc++; }
            }
            for(int k=0;k<g_lm_ndict;k++){
                int dist=g_lm_dict[k];
                if(dist<1||(size_t)dist>i) continue;
                if(px[i-dist]!=px[i]||px[i-dist+1]!=px[i+1]||
                   px[i-dist+2]!=px[i+2]||px[i-dist+3]!=px[i+3]) continue;
                size_t len=match_len(px,i-dist,i,maxlen);
                if(len>=4&&nc<40){ cl[nc]=(int)len; cd[nc]=dist; nc++; }
            }
            uint32_t hh=(px[i]*0x9E3779B1u^px[i+1]*0x85EBCA6Bu^
                         px[i+2]*0xC2B2AE35u^px[i+3]*0x27D4EB2Fu)>>(32-HB);
            int best=0; for(int k=0;k<nc;k++) if(cl[k]>best)best=cl[k];
            int32_t cand=best>=512?-1:head[hh]; int steps=0;
            while(cand>=0){
                int lim=chain_lim;
                if(best>=64)lim>>=3; else if(best>=32)lim>>=2;
                else if(best>=16)lim>>=1;
                if(steps>=lim)break;
                if(px[cand]==px[i]&&px[cand+1]==px[i+1]&&
                   px[cand+2]==px[i+2]&&px[cand+3]==px[i+3]&&
                   (best>=(int)maxlen||px[cand+best]==px[i+best])){
                    size_t len=match_len(px,cand,i,maxlen);
                    if(len>=4){
                        if((int)len>best)best=(int)len;
                        if(nc<40){ cl[nc]=(int)len; cd[nc]=(int)(i-cand); nc++; }
                        if(len>=512)break;
                    }
                }
                cand=prev[cand]; steps++;
            }
            prev[i]=head[hh]; head[hh]=(int32_t)i;
        }
        /* select slots: dedupe dist (keep max len), Pareto prune,
           rank by len - distcost/4 (lit ~4b/px prior) */
        int ul[40],ud[40],nu=0; float uc[40];
        for(int a=0;a<nc;a++){
            int f=-1; for(int b=0;b<nu;b++) if(ud[b]==cd[a]){f=b;break;}
            if(f>=0){ if(cl[a]>ul[f])ul[f]=cl[a]; }
            else { ul[nu]=cl[a]; ud[nu]=cd[a]; nu++; }
        }
        float sc[40];
        for(int a=0;a<nu;a++){ uc[a]=lm_dist_cost_est(ud[a],w);
            sc[a]=ul[a]-uc[a]*0.25f; }
        int kept[40],nk=0;
        for(int a=0;a<nu;a++){
            int dom=0;
            for(int b=0;b<nu;b++) if(b!=a&&ul[b]>=ul[a]&&
                uc[b]<=uc[a]&&(ul[b]>ul[a]||uc[b]<uc[a]))
                dom=1;
            if(!dom)kept[nk++]=a;
        }
        /* sort kept by score desc (insertion, nk small) */
        for(int a=1;a<nk;a++){ int t=kept[a],b=a-1;
            while(b>=0&&sc[kept[b]]<sc[t]){kept[b+1]=kept[b];b--;}
            kept[b+1]=t; }
        int S=g->cand_stride;
        for(int s2=0;s2<S;s2++){
            g->cand_len[i*S+s2]=0; g->cand_dist[i*S+s2]=0; }
        /* slot0: best near; slot1: best far score; rest: Pareto order */
        int used[40]={0};
        int bnear=-1,bfar=-1;
        for(int a=0;a<nk;a++){ int q=kept[a];
            if(g_dist_class(ud[q],w)<10){
                if(bnear<0||ul[q]>ul[bnear])bnear=q; }
            else if(bfar<0)bfar=q; }
        int slot=0;
        if(bnear>=0){ g->cand_len[i*S]=ul[bnear];
                      g->cand_dist[i*S]=ud[bnear]; used[bnear]=1; }
        slot=1;
        if(bfar>=0){ g->cand_len[i*S+1]=ul[bfar];
                     g->cand_dist[i*S+1]=ud[bfar]; used[bfar]=1; }
        slot=2;
        for(int a=0;a<nk&&slot<S;a++){ int q=kept[a];
            if(used[q])continue;
            g->cand_len[i*S+slot]=ul[q]; g->cand_dist[i*S+slot]=ud[q];
            slot++; }
    }
    free(head); free(prev);
    } else {
    /* match candidates: hash chains + explicit near checks */
    #define GHBITS 16"""
HP.append((old_cand, new_cand))
HP.append((r"""        g->cand_len[i*3]=bl[0]; g->cand_dist[i*3]=bd[0];
        g->cand_len[i*3+1]=bl[1]; g->cand_dist[i*3+1]=bd[1];
        g->cand_len[i*3+2]=bl[2]; g->cand_dist[i*3+2]=bd[2];
    }
    free(head); free(prev);""",
r"""        g->cand_len[i*3]=bl[0]; g->cand_dist[i*3]=bd[0];
        g->cand_len[i*3+1]=bl[1]; g->cand_dist[i*3+1]=bd[1];
        g->cand_len[i*3+2]=bl[2]; g->cand_dist[i*3+2]=bd[2];
    }
    free(head); free(prev);
    } /* end non-lm candidates */"""))
HP.append((r"""    g_shared_cidx=g->cidx; g_shared_mtf=g->mtf;
    g_shared_cl=g->cand_len; g_shared_cd=g->cand_dist;
    }""",
r"""    g_shared_cidx=g->cidx; g_shared_mtf=g->mtf;
    g_shared_cl=g->cand_len; g_shared_cd=g->cand_dist;
    g_shared_stride=g->cand_stride;
    }"""))
# copy-prep dist access
HP.append((r"""            int dist=k<2?g->cand_dist[i*3+k]:g->copy_dist[k];""",
r"""            int dist=k<2?g->cand_dist[i*g->cand_stride+k]:g->copy_dist[k];"""))

# ---- g_dist_cost dict ----
HP.append((r"""static float g_dist_cost(GCosts *gc,int dist,int w){
    int cls=g_dist_class(dist,w);""",
r"""static float g_dist_cost(GCosts *gc,int dist,int w){
    if(g_lm&&lm_dict_idx(dist)>=0) return 6.0f;
    int cls=g_dist_class(dist,w);"""))

# ---- DP match loop stride + finer lengths when lm ----
HP.append((r"""        for(int k=0;k<3;k++){
            int ml=g->cand_len[ii*3+k], dist=g->cand_dist[ii*3+k];
            if(ml<2) continue;
            int cls=g_dist_class(dist,g->w);
            float base=g_dist_cost(gc,dist,g->w);
            float *ltab=cls<10?gc->len_near:gc->len_far;
            int lim=ml<48?ml:48;
            if(matchstep&&ml>24) lim=24;""",
r"""        for(int k=0;k<g->cand_stride;k++){
            int ml=g->cand_len[ii*g->cand_stride+k],
                dist=g->cand_dist[ii*g->cand_stride+k];
            if(ml<2) continue;
            int cls=g_dist_class(dist,g->w);
            float base=g_dist_cost(gc,dist,g->w);
            float *ltab=cls<10?gc->len_near:gc->len_far;
            int lim=ml<48?ml:48;
            if(g_lm) lim=ml<64?ml:64;
            if(matchstep&&ml>24) lim=24;"""))
HP.append((r"""            int dist=k<2?g->cand_dist[ii*3+k]:g->copy_dist[k];""",
r"""            int dist=k<2?g->cand_dist[ii*g->cand_stride+k]:g->copy_dist[k];"""))
HP.append((r"""            int L=(bc>>3)&0x1FFFFF, k=(bc>>24)&3;
            ev[nev].len=L; ev[nev].dist=g->cand_dist[i*3+k];""",
r"""            int L=(bc>>3)&0x1FFFFF, k=(bc>>24)&7;
            ev[nev].len=L; ev[nev].dist=g->cand_dist[i*g->cand_stride+k];"""))
HP.append((r"""            ev[nev].dist=k<2?g->cand_dist[i*3+k]:g->copy_dist[k];""",
r"""            ev[nev].dist=k<2?g->cand_dist[i*g->cand_stride+k]:g->copy_dist[k];"""))

# ---- flat2 DP: lz stride field ----
HP.append((r"""    uint8_t *lz_n; uint16_t *lz_len; uint32_t *lz_dist; /* 4 per px */""",
r"""    uint8_t *lz_n; uint16_t *lz_len; uint32_t *lz_dist; /* lz_stride/px */
    int lz_stride;"""))

# flat2 LZ candidate generation: lm branch
old_f2lz = r"""    if(want_lz){
        p->lz_n=calloc(n,1);
        p->lz_len=malloc(sizeof(uint16_t)*4*n);
        p->lz_dist=malloc(sizeof(uint32_t)*4*n);"""
new_f2lz = r"""    if(want_lz){
        p->lz_stride=g_lm?6:4;
        p->lz_n=calloc(n,1);
        p->lz_len=malloc(sizeof(uint16_t)*p->lz_stride*n);
        p->lz_dist=malloc(sizeof(uint32_t)*p->lz_stride*n);
        if(g_lm){
        /* long-match: 4px hash, full window, adaptive chain,
           Pareto by (len, dy/dx cost), up to 6, min len 3 */
        int HB=n>262144?20:18;
        int32_t *head=malloc((size_t)(1<<HB)*4);
        for(int k=0;k<(1<<HB);k++)head[k]=-1;
        int32_t *prev=malloc(sizeof(int32_t)*n);
        int chain_lim=hp_env_int("HP_LM_FCHAIN",hp_tier_env()==0?512:64);
        for(size_t i=0;i+3<n;i++){
            uint32_t hh=(px[i]*0x9E3779B1u^px[i+1]*0x85EBCA6Bu^
                         px[i+2]*0xC2B2AE35u^px[i+3]*0x27D4EB2Fu)>>(32-HB);
            int cl[40],cd[40],nc=0,best=0;
            int32_t cand=head[hh]; int steps=0;
            while(cand>=0){
                int lim=chain_lim;
                if(best>=64)lim>>=3; else if(best>=32)lim>>=2;
                else if(best>=16)lim>>=1;
                if(steps>=lim)break;
                if(px[cand]==px[i]&&px[cand+1]==px[i+1]&&
                   px[cand+2]==px[i+2]&&px[cand+3]==px[i+3]&&
                   (best>=(int)(n-i)||px[cand+best]==px[i+best])){
                    size_t maxl=n-i; if(maxl>8192)maxl=8192;
                    size_t L=match_len(px,cand,i,maxl);
                    if(L>=3){
                        if((int)L>best)best=(int)L;
                        if(nc<40){ cl[nc]=(int)L; cd[nc]=(int)(i-cand); nc++; }
                        if(L>=512)break;
                    }
                }
                cand=prev[cand]; steps++;
            }
            prev[i]=head[hh]; head[hh]=(int32_t)i;
            float uc[40];
            for(int a=0;a<nc;a++)uc[a]=lm_dist_cost_est(cd[a],w);
            int kept=0;
            for(int a=0;a<nc&&kept<p->lz_stride;a++){
                int dom=0;
                for(int b=0;b<nc;b++)
                    if(b!=a&&cl[b]>=cl[a]&&uc[b]<=uc[a]&&
                       (cl[b]>cl[a]||uc[b]<uc[a]))
                        dom=1;
                if(!dom){ p->lz_len[i*p->lz_stride+kept]=(uint16_t)cl[a];
                          p->lz_dist[i*p->lz_stride+kept]=(uint32_t)cd[a];
                          kept++; }
            }
            p->lz_n[i]=(uint8_t)kept;
        }
        free(head); free(prev);
        } else {"""
HP.append((old_f2lz, new_f2lz))
# close the else in f2dp_prep lz block: original ends with free(head);free(prev); }
HP.append((r"""        #undef F2DP_HASH
        free(head); free(prev);
    }
    return p;
}""",
r"""        #undef F2DP_HASH
        free(head); free(prev);
        } /* end non-lm lz prep */
    }
    return p;
}"""))

# flat2 DP LZ offer: stride + finer steps + min len
HP.append((r"""            if(use_lz&&p->lz_n&&p->lz_n[i]){
                for(int q=0;q<p->lz_n[i];q++){
                    int maxl=p->lz_len[i*4+q]; int dist=(int)p->lz_dist[i*4+q];""",
r"""            if(use_lz&&p->lz_n&&p->lz_n[i]){
                for(int q=0;q<p->lz_n[i];q++){
                    int maxl=p->lz_len[i*p->lz_stride+q];
                    int dist=(int)p->lz_dist[i*p->lz_stride+q];"""))
HP.append((r"""                    for(int L=4;;){
                        float cc=co[11]+cdist
                            +cost[(size_t)(F2_CTX_LEN+16+eq3)*256+len_tok[L-1]]
                            +len_nb[L-1];
                        F2DP_RELAX(i+L,11,cc,dist);
                        if(L>=maxl)break;
                        int nl=L<8?L+1:L+(L>>1);
                        if(nl>maxl)nl=maxl;
                        L=nl;
                    }""",
r"""                    for(int L=g_lm?3:4;;){
                        if(L>maxl)break;
                        float cc=co[11]+cdist
                            +cost[(size_t)(F2_CTX_LEN+16+eq3)*256+len_tok[L-1]]
                            +len_nb[L-1];
                        F2DP_RELAX(i+L,11,cc,dist);
                        if(L>=maxl)break;
                        int nl=(g_lm&&L<24)?L+1:L<8?L+1:L+(L>>1);
                        if(nl>maxl)nl=maxl;
                        if(g_lm){ int rb=w-dx_;
                            if(rb>L&&rb<nl&&rb<=maxl)nl=rb; }
                        L=nl;
                    }"""))

# flat2 vars 121-123 + offers + iter/cost defaults
HP.append((r"""        static const int dpbase[]={74,101,100,103,43,20,44,103,20,74};
        if(var>120) return NULL;
        dp=1; var=dpbase[var-111];
        dp_vm=(var_in==118); dp_lz=(var_in==119); dp_delta=(var_in==120);""",
r"""        static const int dpbase[]={74,101,100,103,43,20,44,103,20,74,
                                   101,100,103,101};
        if(var>124) return NULL;
        g_lm_patch_on=(var_in==124);
        dp=1; var=dpbase[var-111];
        dp_vm=(var_in==118||var_in>=121);
        dp_lz=(var_in==119||var_in>=121);
        dp_delta=(var_in==120);"""))
HP.append((r"""        const char *cseq=getenv("HP_FLATDP_COSTSEQ");
        if(!cseq||!cseq[0])cseq=g_tier==0?"0101":g_tier==1?"01":"0";
        int iter=hp_env_int("HP_FLATDP_ITER",(int)strlen(cseq));
        if(iter<1)iter=1; if(iter>6)iter=6;""",
r"""        const char *cseq=getenv("HP_FLATDP_COSTSEQ");
        if(!cseq||!cseq[0])cseq=(g_lm&&var_in>=121&&g_tier==0)?"010101":
                                g_tier==0?"0101":g_tier==1?"01":"0";
        int iter=hp_env_int("HP_FLATDP_ITER",(int)strlen(cseq));
        if(iter<1)iter=1; if(iter>8)iter=8;"""))
HP.append((r"""        int mtf_offer=(dp_vm||dp_lz)?0:hp_env_int("HP_FLATDP_MTF",64);""",
r"""        /* lm vars: decoder MTF is per-pixel (hdr22), so MTF can be
           offered alongside LZ/VM; prep rank is per-pixel exact */
        int mtf_offer=(dp_vm||dp_lz)&&var_in<121?0:
                      hp_env_int("HP_FLATDP_MTF",64);"""))
# discard greedy payload for lm vars (greedy MTF is per-token)
HP.append((r"""    if(dp){
        const char *cseq=getenv("HP_FLATDP_COSTSEQ");""",
r"""    if(dp&&var_in>=121){ free(best); best=NULL; best_len=0; }
    if(dp){
        const char *cseq=getenv("HP_FLATDP_COSTSEQ");"""))

# flat2 pool: add lm vars when enabled
HP.append((r"""    static const int scoutdefvars[]={20,112,113,114};""",
r"""    static const int scoutdefvars[]={20,112,113,114};
    static const int lmdefvars[]={20,112,113,114,121,124};
    static const int lmfastvars[]={20,111,112,114,121};"""))
HP.append((r"""    else if(g_tier==1){ vars=dp_off?oldfast:
        (hp_scout_gate("FLAT2VARS",1)?scoutfastvars:fastvars);
        nv=dp_off?5:(hp_scout_gate("FLAT2VARS",1)?4:5); }
    else if(g_tier==0&&!dp_off&&hp_scout_gate("FLAT2VARS",2)){
        vars=scoutdefvars; nv=4; }""",
r"""    else if(g_tier==1){ vars=dp_off?oldfast:
        (hp_scout_gate("FLAT2VARS",1)?scoutfastvars:fastvars);
        nv=dp_off?5:(hp_scout_gate("FLAT2VARS",1)?4:5);
        if(lm_enabled()&&!dp_off){ vars=lmfastvars; nv=5; } }
    else if(g_tier==0&&!dp_off&&hp_scout_gate("FLAT2VARS",2)){
        vars=scoutdefvars; nv=4;
        if(lm_enabled()&&n<=3000000){ vars=lmdefvars; nv=6; } }
    else if(g_tier==0&&!dp_off&&lm_enabled()&&n<=3000000){
        vars=lmdefvars; nv=6; }"""))
# g_lm must be on during flat2 lm var encode
HP.append((r"""        size_t len; uint8_t *p=flat2_encode_var(px,w,h,var,&len);""",
r"""        size_t len; int sv_lm=g_lm; if(var>=121)g_lm=1;
        uint8_t *p=flat2_encode_var(px,w,h,var,&len); g_lm=sv_lm;"""))

# flat2 decode MTF per-pixel
HP.append((r"""        if(idx[i]!=0xFFFF){
            int v=idx[i],pos=-1;
            for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
            if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
            for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
            mtf[0]=v;
        }
        prevtok=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:(tok==10||tok==11)?2:3;
        i+=adv; x+=(int)adv;""",
r"""        if(g_lm_mtfpx){
            for(size_t q=0;q<adv;q++) if(idx[i+q]!=0xFFFF){
                int v=idx[i+q],pos=-1;
                for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
                if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
                for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
                mtf[0]=v;
            }
        } else if(idx[i]!=0xFFFF){
            int v=idx[i],pos=-1;
            for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
            if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
            for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
            mtf[0]=v;
        }
        prevtok=(tok==0||tok==8)?0:(tok>=1&&tok<=5)||tok==9?1:(tok==10||tok==11)?2:3;
        i+=adv; x+=(int)adv;"""))

# ---- tournament: wrap flat2 lm var; lm candidate after mixg ----
HP.append((r"""                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=13; cand_hdr8=0;
                        cand_name="flat2"; } else free(p);""",
r"""                    if(p&&fvar>=121){
                        uint8_t *wp=malloc(len+1); wp[0]=0;
                        memcpy(wp+1,p,len); free(p); p=wp; len++;
                        if(!cand||len<cand_len){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=22; cand_hdr8=1;
                            cand_name="longmatch-flat2"; } else free(p);
                    }
                    else if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=13; cand_hdr8=0;
                        cand_name="flat2"; } else free(p);"""))
HP.append((r"""            if(hp_search()&&g_tier!=2){""",
r"""            if(lm_enabled()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gate_pct=hp_env_int("HP_LM_GATE",35);
                int go=getenv("HP_LM_NOGATE")!=NULL||
                       (cur_best*64>n&&cur_best*2<=n*3&&
                        n<=(hp_tier_env()==0?16000000:4000000)&&
                        ansG_len<=(size_t)-1/4&&
                        ansG_len<=cur_best*(100+gate_pct)/100);
                fprintf(stderr,"cand longmatch gate cur=%zu n=%zu go=%d\n",
                        cur_best+9,n,go);
                if(go){
                    size_t len=0;
                    uint8_t *p=lm_encode(px,w,h,&len);
                    fprintf(stderr,"cand longmatch size=%zu\n",p?len+9:0);
                    hp_prof("cand-longmatch");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=22; cand_hdr8=1;
                        cand_name="longmatch"; }
                    else free(p);
                }
            }
            if(hp_search()&&g_tier!=2){"""))

# ---- --only-longmatch ----
HP.append((r"""        int only_jcasc=0, only_cath=0, only_mixg=0;""",
r"""        int only_jcasc=0, only_cath=0, only_mixg=0, only_lm=0;"""))
HP.append((r"""            if(!strcmp(argv[i],"--only-mixg"))only_mixg=1;""",
r"""            if(!strcmp(argv[i],"--only-mixg"))only_mixg=1;
            if(!strcmp(argv[i],"--only-longmatch"))only_lm=1;"""))
HP.append((r"""        if(only_mixg){""",
r"""        if(only_lm){
            setenv("HP_LONGMATCH","1",1);
            size_t len=0; uint8_t *p=lm_encode(px,w,h,&len);
            /* also flat2-lm vars, keep min (subformat 0) */
            if(!getenv("HP_LM_NOF2")){
                int fvar=-1; size_t flen=0;
                uint8_t *fp=flat2_encode(px,w,h,&flen,&fvar);
                fprintf(stderr,"only-longmatch flat2 var%d size %zu\n",
                        fvar,fp?flen+10:0);
                if(fp&&fvar>=121&&(!p||flen+1<len)){
                    uint8_t *wp=malloc(flen+1); wp[0]=0;
                    memcpy(wp+1,fp,flen); free(fp); free(p);
                    p=wp; len=flen+1;
                } else free(fp);
            }
            if(!p){ fprintf(stderr,"only-longmatch failed\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',22,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-longmatch size %zu\n",len+9);
            return 0;
        }
        if(only_mixg){"""))

# ---- decode hdr22 ----
HP.append((r"""        if(hdr[3]==21){ /* context mixing in G (work-mixg) */""",
r"""        if(hdr[3]==22){ /* long-match (work-longmatch) */
            if(len<1){ fprintf(stderr,"longmatch decode failed\n"); return 1; }
            int rc;
            if(data[0]==0){ g_lm_mtfpx=1;
                rc=flat2_decode(data+1,len-1,px,w,h); g_lm_mtfpx=0; }
            else if(data[0]==1) rc=mix_decode(data+1,len-1,px,w,h);
            else rc=1;
            if(rc){ fprintf(stderr,"longmatch decode failed\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==21){ /* context mixing in G (work-mixg) */"""))


HP.append((r"""    if(only>=0){ vars=allvars; nv=91; }""",
r"""    if(only>=121){ vars=lmdefvars; nv=6; }
    else if(only>=0){ vars=allvars; nv=91; }"""))
patch("holopress6.c", HP)

# ================= mixg.inc.c =================
MX = []
# collect best-pass events for dict building
MX.append((r"""/* one config trial: prep, parse (heuristic -> rANS costs -> mixer""",
r"""static _Thread_local GEvent *g_lm_ev=NULL;
static _Thread_local size_t g_lm_nev=0;
static _Thread_local int g_lm_collect=0;
/* one config trial: prep, parse (heuristic -> rANS costs -> mixer"""))
MX.append((r"""        free(ev);
        if(!best||len<best_len){ free(best); best=p; best_len=len; }
        else free(p);""",
r"""        if(!best||len<best_len){ free(best); best=p; best_len=len;
            if(g_lm_collect){ free(g_lm_ev); g_lm_ev=ev; g_lm_nev=nev; }
            else free(ev); }
        else { free(p); free(ev); }"""))
# ev freed after; guard NULL (free(NULL) ok) - check original: free(ev) before this? see below

# dict coding in mix_encode_events match branch
MX.append((r"""        if(E->type==0||E->type==4){
            int cls=g_dist_class(E->dist,w);
            int far=cls==10;
            if(gc_assumed) assumed+=gc_assumed->distcls[cls]
                +hyb_cost(far?gc_assumed->len_far:gc_assumed->len_near,
                          gc_assumed->a_len,E->len-1);
            mix_at_bit(&s,&s.val,5*64+0,&e,NULL,&far,&oc);
            if(!far){ int node=1;
                for(int b=3;b>=0;b--){ int bit=(cls>>b)&1;
                    mix_at_bit(&s,&s.val,5*64+node,&e,NULL,&bit,&oc);
                    node=node*2+bit; } }
            int lv=E->len-1;
            mix_value(&s,far?1:0,&e,NULL,&lv,&oc);
            if(far){""",
r"""        if(E->type==0||E->type==4){
            int cls=g_dist_class(E->dist,w);
            int didx=(cfg->flags&512)?lm_dict_idx(E->dist):-1;
            int far=cls==10&&didx<0;
            if(gc_assumed) assumed+=gc_assumed->distcls[cls]
                +hyb_cost(far?gc_assumed->len_far:gc_assumed->len_near,
                          gc_assumed->a_len,E->len-1);
            if(cfg->flags&512){
                int kind=didx>=0?2:(far?1:0);
                int b0=kind!=0;
                mix_at_bit(&s,&s.val,5*64+0,&e,NULL,&b0,&oc);
                if(b0){ int b1=kind==2;
                    mix_at_bit(&s,&s.val,5*64+16,&e,NULL,&b1,&oc);
                    if(b1){ int node=1;
                        for(int b=3;b>=0;b--){ int bit=(didx>>b)&1;
                            mix_at_bit(&s,&s.val,6*64+node,&e,NULL,&bit,&oc);
                            node=node*2+bit; } } }
                else { int node=1;
                    for(int b=3;b>=0;b--){ int bit=(cls>>b)&1;
                        mix_at_bit(&s,&s.val,5*64+node,&e,NULL,&bit,&oc);
                        node=node*2+bit; } }
            } else {
            mix_at_bit(&s,&s.val,5*64+0,&e,NULL,&far,&oc);
            if(!far){ int node=1;
                for(int b=3;b>=0;b--){ int bit=(cls>>b)&1;
                    mix_at_bit(&s,&s.val,5*64+node,&e,NULL,&bit,&oc);
                    node=node*2+bit; } }
            }
            int lv=E->len-1;
            mix_value(&s,far?1:0,&e,NULL,&lv,&oc);
            if(far){"""))

# payload header: dict after cfg
MX.append((r"""    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    size_t tile_len=cfg->tilepred?(size_t)tw*th:0;
    size_t ad_len=cfg->adapter?32:0;
    size_t total=16+tile_len+ad_len+e.out_len;""",
r"""    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    size_t tile_len=cfg->tilepred?(size_t)tw*th:0;
    size_t ad_len=cfg->adapter?32:0;
    size_t dict_len=(cfg->flags&512)?(size_t)(1+g_lm_ndict*4):0;
    size_t total=16+dict_len+tile_len+ad_len+e.out_len;"""))
MX.append((r"""    out[12]=cfg->wsh; out[13]=cfg->flags&0xFF;
    out[14]=(cfg->flags>>8)&0xFF; out[15]=0;
    if(tile_len) memcpy(out+16,g_tilemap,tile_len);
    if(ad_len){ uint8_t*q=out+16+tile_len;""",
r"""    out[12]=cfg->wsh; out[13]=cfg->flags&0xFF;
    out[14]=(cfg->flags>>8)&0xFF; out[15]=0;
    if(dict_len){ out[16]=(uint8_t)g_lm_ndict;
        for(int k=0;k<g_lm_ndict;k++){
            uint32_t d=(uint32_t)g_lm_dict[k];
            memcpy(out+17+k*4,&d,4); } }
    if(tile_len) memcpy(out+16+dict_len,g_tilemap,tile_len);
    if(ad_len){ uint8_t*q=out+16+dict_len+tile_len;"""))
MX.append((r"""    memcpy(out+16+tile_len+ad_len,e.out,e.out_len);""",
r"""    memcpy(out+16+dict_len+tile_len+ad_len,e.out,e.out_len);"""))

patch("mixg.inc.c", MX)
print("phase1 done")

# ---- mix_decode dict + lm_encode (appended phase) ----
MX2 = []
MX2.append((r"""    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    size_t tile_len=cfg.tilepred?(size_t)tw*th:0;
    size_t ad_len=cfg.adapter?32:0;
    if(len<16+tile_len+ad_len) return 1;""",
r"""    int tw=(w+TILEP-1)/TILEP, th=(h+TILEP-1)/TILEP;
    size_t tile_len=cfg.tilepred?(size_t)tw*th:0;
    size_t ad_len=cfg.adapter?32:0;
    size_t dict_len=0; int dict[16]; int ndict=0;
    if(cfg.flags&512){
        if(len<17) return 1;
        ndict=data[16]; if(ndict>16) return 1;
        dict_len=1+(size_t)ndict*4;
        if(len<16+dict_len) return 1;
        for(int k=0;k<ndict;k++){
            uint32_t d; memcpy(&d,data+17+k*4,4);
            if(d<1||d>(uint32_t)w*h) return 1;
            dict[k]=(int)d; }
    }
    if(len<16+dict_len+tile_len+ad_len) return 1;"""))
MX2.append((r"""    if(tile_len){ g_tilemap=malloc(tile_len);
        memcpy(g_tilemap,data+16,tile_len); g_tilemap_len=tile_len;""",
r"""    if(tile_len){ g_tilemap=malloc(tile_len);
        memcpy(g_tilemap,data+16+dict_len,tile_len); g_tilemap_len=tile_len;"""))
MX2.append((r"""    if(ad_len){ const uint8_t*q=data+16+tile_len;""",
r"""    if(ad_len){ const uint8_t*q=data+16+dict_len+tile_len;"""))
MX2.append((r"""    Dec d; dec_init(&d,data+16+tile_len+ad_len,len-16-tile_len-ad_len);""",
r"""    Dec d; dec_init(&d,data+16+dict_len+tile_len+ad_len,
                    len-16-dict_len-tile_len-ad_len);"""))
MX2.append((r"""        if(tok==0||tok==4){
            int far=0;
            mix_at_bit(&s,&s.val,5*64+0,NULL,&d,&far,NULL);
            int cls=10;
            if(!far){ int node=1; cls=0;
                for(int b=3;b>=0;b--){ int bit=0;
                    mix_at_bit(&s,&s.val,5*64+node,NULL,&d,&bit,NULL);
                    node=node*2+bit; cls=(cls<<1)|bit; }
                if(cls>9) goto done; }
            int lv=0;
            if(mix_value(&s,far?1:0,NULL,&d,&lv,NULL)) goto done;
            int mlen=lv+1;
            if(mlen<1||i+(size_t)mlen>n) goto done;
            int dist;
            if(far){""",
r"""        if(tok==0||tok==4){
            int far=0, didx=-1;
            mix_at_bit(&s,&s.val,5*64+0,NULL,&d,&far,NULL);
            int cls=10;
            if(cfg.flags&512){
                if(far){ int b1=0;
                    mix_at_bit(&s,&s.val,5*64+16,NULL,&d,&b1,NULL);
                    if(b1){ int node=1; didx=0;
                        for(int b=3;b>=0;b--){ int bit=0;
                            mix_at_bit(&s,&s.val,6*64+node,NULL,&d,&bit,NULL);
                            node=node*2+bit; didx=(didx<<1)|bit; }
                        if(didx>=ndict) goto done;
                        far=0; }
                } else { int node=1; cls=0;
                    for(int b=3;b>=0;b--){ int bit=0;
                        mix_at_bit(&s,&s.val,5*64+node,NULL,&d,&bit,NULL);
                        node=node*2+bit; cls=(cls<<1)|bit; }
                    if(cls>9) goto done; }
            } else if(!far){ int node=1; cls=0;
                for(int b=3;b>=0;b--){ int bit=0;
                    mix_at_bit(&s,&s.val,5*64+node,NULL,&d,&bit,NULL);
                    node=node*2+bit; cls=(cls<<1)|bit; }
                if(cls>9) goto done; }
            int lv=0;
            if(mix_value(&s,far?1:0,NULL,&d,&lv,NULL)) goto done;
            int mlen=lv+1;
            if(mlen<1||i+(size_t)mlen>n) goto done;
            int dist;
            if(didx>=0) dist=dict[didx];
            else if(far){"""))
# lm_encode appended at end of mixg.inc.c
MX2.append((r"""    rc=0;
done:
    mix_state_free(&s);
    for(int c=0;c<NCH;c++) free(planes[c]);
    return rc; }""",
r"""    rc=0;
done:
    mix_state_free(&s);
    for(int c=0;c<NCH;c++) free(planes[c]);
    return rc; }

/* ---------- long-match candidate (work-longmatch, hdr22 sub=1) ----
   mixg host + lm candidate generation (8 Pareto slots, full window)
   + dictionary distances: frequent far (dy,dx) from the best parse
   re-coded by 4-bit index (flags 512), candidates re-generated with
   dict dists checked explicitly, DP dist cost = 6 bits (true mixer
   reparse still arbitrates). Tournament min vs merge6 candidates. */
static int lm_build_dict(GEvent*ev,size_t nev,int w){
    /* count far dists, score = count * (est cost - 6) */
    int cap=1024; while(cap<(int)nev*2&&cap<1<<20)cap*=2;
    int *keys=calloc(cap,4), *cnt=calloc(cap,4);
    for(size_t e=0;e<nev;e++){
        if(ev[e].type!=0&&ev[e].type!=4)continue;
        int d=ev[e].dist;
        if(g_dist_class(d,w)<10)continue;
        unsigned hh=(unsigned)(d*0x9E3779B1u)>>(32-__builtin_ctz((unsigned)cap));
        while(keys[hh]&&keys[hh]!=d)hh=(hh+1)&(cap-1);
        keys[hh]=d; cnt[hh]++;
    }
    g_lm_ndict=0;
    for(int k=0;k<16;k++){
        int best=-1; double bs=200; /* min saving bits */
        for(int i=0;i<cap;i++) if(keys[i]&&cnt[i]>=4){
            int dup=0;
            for(int q=0;q<g_lm_ndict;q++) if(g_lm_dict[q]==keys[i])dup=1;
            if(dup)continue;
            double s=cnt[i]*(lm_dist_cost_est(keys[i],w)-6.0);
            if(s>bs){bs=s;best=i;}
        }
        if(best<0)break;
        g_lm_dict[g_lm_ndict++]=keys[best];
    }
    free(keys); free(cnt);
    return g_lm_ndict;
}
static uint8_t *lm_encode(uint32_t*px,int w,int h,size_t*out_len){
    int sv_xf=g_xform,sv_pred=g_pred,sv_mtf=g_mtf_size,sv_cb=g_cache_bits;
    int sv_tpw=g_tilepred_want,sv_tp=g_tilepred,sv_tpc=g_tilepred_ch;
    int sv_trw=g_tree_want,sv_tr=g_tree,sv_gctx=g_gctx,sv_fold=g_gctx_fold;
    int sv_cs=g_copy_sep,sv_nb=g_nbucket,sv_ac=g_allow_copy;
    int sv_aw=g_adapter_want,sv_ad=g_adapter,sv_pal=g_palette;
    uint8_t *sv_tilemap=g_tilemap; size_t sv_tilemap_len=g_tilemap_len;
    int sv_adapter_w[4][7]; memcpy(sv_adapter_w,g_adapter_w,sizeof(sv_adapter_w));
    hp_g_shared_reset();
    g_tilemap=NULL; g_tilemap_len=0;
    g_lm=1; g_lm_ndict=0; g_lm_collect=1;
    free(g_lm_ev); g_lm_ev=NULL; g_lm_nev=0;
    static const MixCfg trials[]={
        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,96},
        {1,0,1,128,10,0,16,0xFFFF,1,0,0,1,96},
        {2,0,1,128,10,0,16,0xFFFF,1,0,0,1,96},
    };
    int present=0; MixCfg env_cfg=mix_cfg_env(&present);
    int ntr=present?1:hp_env_int("HP_LM_TRIALS",
                                 hp_tier_env()==0?3:1);
    if(ntr<1)ntr=1; if(ntr>3)ntr=3;
    uint8_t *best=NULL; size_t best_len=0;
    MixCfg best_cfg=trials[0];
    GEvent *best_ev=NULL; size_t best_nev=0;
    for(int ti=0;ti<ntr;ti++){
        const MixCfg*c=present?&env_cfg:&trials[ti];
        if(!mix_cfg_valid(c))continue;
        hp_g_shared_reset();
        size_t len=0;
        uint8_t *p=mix_encode_cfg(px,w,h,c,&len);
        fprintf(stderr,"cand longmatch trial%d xf%d size=%zu\n",
                ti,c->xf,p?len+10:0);
        if(p&&(!best||len<best_len)){
            free(best); best=p; best_len=len; best_cfg=*c;
            free(best_ev); best_ev=g_lm_ev; best_nev=g_lm_nev;
            g_lm_ev=NULL; g_lm_nev=0;
        } else { free(p); free(g_lm_ev); g_lm_ev=NULL; g_lm_nev=0; }
    }
    /* dictionary-distance rounds */
    int rounds=hp_env_int("HP_LM_DICT",2);
    for(int r=0;r<rounds&&best_ev;r++){
        int nd=lm_build_dict(best_ev,best_nev,w);
        fprintf(stderr,"cand longmatch dict round%d ndict=%d",r,nd);
        for(int k=0;k<nd;k++)fprintf(stderr," %d",g_lm_dict[k]);
        fprintf(stderr,"\n");
        if(nd<2)break;
        MixCfg c=best_cfg; c.flags|=512;
        hp_g_shared_reset();
        size_t len=0;
        uint8_t *p=mix_encode_cfg(px,w,h,&c,&len);
        fprintf(stderr,"cand longmatch dict size=%zu\n",p?len+10:0);
        if(p&&len<best_len){
            free(best); best=p; best_len=len; best_cfg=c;
            free(best_ev); best_ev=g_lm_ev; best_nev=g_lm_nev;
            g_lm_ev=NULL; g_lm_nev=0;
        } else { free(p); free(g_lm_ev); g_lm_ev=NULL; g_lm_nev=0;
                 break; }
    }
    free(best_ev);
    g_lm=0; g_lm_ndict=0; g_lm_collect=0;
    hp_g_shared_reset();
    free(g_tilemap);
    g_xform=sv_xf; g_pred=sv_pred; g_mtf_size=sv_mtf; g_cache_bits=sv_cb;
    g_tilepred_want=sv_tpw; g_tilepred=sv_tp; g_tilepred_ch=sv_tpc;
    g_tree_want=sv_trw; g_tree=sv_tr; g_gctx=sv_gctx; g_gctx_fold=sv_fold;
    g_copy_sep=sv_cs; g_nbucket=sv_nb; g_allow_copy=sv_ac;
    g_adapter_want=sv_aw; g_adapter=sv_ad; g_palette=sv_pal;
    g_tilemap=sv_tilemap; g_tilemap_len=sv_tilemap_len;
    memcpy(g_adapter_w,sv_adapter_w,sizeof(sv_adapter_w));
    memset(color_cache,0,sizeof(color_cache));
    if(!best){ *out_len=0; return NULL; }
    uint8_t *out=malloc(best_len+1); out[0]=1;
    memcpy(out+1,best,best_len); free(best);
    *out_len=best_len+1;
    return out; }"""))
patch("mixg.inc.c", MX2)
print("phase2 done")

# ================= phase3: delta-match + fixes =================
HP3=[]
HP3.append((r"""    if(dp&&var_in>=121){ free(best); best=NULL; best_len=0; }""",
r"""    if(dp&&var_in>=121){ free(best); best=NULL; best_len=(size_t)-1; }"""))
HP3.append((r"""static _Thread_local int g_lm_ndict=0;""",
r"""static _Thread_local int g_lm_ndict=0;
static _Thread_local float g_lm_match_pen=0;
static _Thread_local float g_lm_dpen=0;
static _Thread_local int g_mix_best_xf=-1;"""))
HP3.append((r"""                dist=g->cand_dist[ii*g->cand_stride+k];
            if(ml<2) continue;
            int cls=g_dist_class(dist,g->w);
            float base=g_dist_cost(gc,dist,g->w);""",
r"""                dist=g->cand_dist[ii*g->cand_stride+k];
            if(ml<2) continue;
            int cls=g_dist_class(dist,g->w);
            float base=g_dist_cost(gc,dist,g->w)+(g_lm?g_lm_match_pen:0);"""))
HP3.append((r"""    int cand_stride;""",
r"""    int cand_stride;
    uint16_t *dcand_len; int *dcand_dist; /* n*2 delta-match */"""))
HP3.append((r"""    g->lit_cost=malloc(sizeof(float)*n);""",
r"""    g->lit_cost=malloc(sizeof(float)*n);
    g->dcand_len=calloc(n*2,sizeof(uint16_t));
    g->dcand_dist=calloc(n*2,sizeof(int));"""))
HP3.append((r"""    free(head); free(prev);
    } else {
    /* match candidates: hash chains + explicit near checks */""",
r"""    free(head); free(prev);
    /* delta matches: diff-sequence hash; px[i+k]-px[cand+k] const
       vector => copy-delta token exact after first pixel.
       Only xf1/xf2 (linear transforms): xf0 YCoCg shifts make a
       constant RGB delta non-constant in planes (fast helix FAIL). */
    if(g_xform!=0){
    int HB2=n>262144?20:18;
    int32_t *head2=malloc((size_t)(1<<HB2)*4), *prev2=malloc(n*4);
    for(int i=0;i<(1<<HB2);i++)head2[i]=-1;
    int chain2=hp_env_int("HP_LM_DCHAIN",hp_tier_env()==0?(n>1048576?64:256):32);
    #define LM_DIFFHASH(i) ((((uint32_t)(px[i+1]-px[i])*0x9E3779B1u)^ \
        ((uint32_t)(px[i+2]-px[i+1])*0x85EBCA6Bu)^ \
        ((uint32_t)(px[i+3]-px[i+2])*0xC2B2AE35u))>>(32-HB2))
    for(size_t i=0;i+3<n;i++){
        uint32_t hh=LM_DIFFHASH(i);
        int bl2[2]={0,0},bd2[2]={0,0};
        int32_t cand=head2[hh]; int steps=0;
        while(cand>=0&&steps<chain2){
            if(px[cand+1]-px[cand]==px[i+1]-px[i]&&
               px[cand+2]-px[cand+1]==px[i+2]-px[i+1]&&
               px[cand+3]-px[cand+2]==px[i+3]-px[i+2]){
                int dch[4];
                for(int ch=0;ch<4;ch++)
                    dch[ch]=(int)((px[i]>>(8*ch))&255)-
                           (int)((px[cand]>>(8*ch))&255);
                if(dch[0]||dch[1]||dch[2]||dch[3]){
                    size_t maxl=n-i; if(maxl>8192)maxl=8192;
                    size_t L=4;
                    while(L<maxl){
                        int ok=1;
                        for(int ch=0;ch<4;ch++)
                            if((int)((px[i+L]>>(8*ch))&255)-
                               (int)((px[cand+L]>>(8*ch))&255)!=dch[ch])
                                { ok=0; break; }
                        if(!ok)break;
                        L++;
                    }
                    int dist=(int)(i-cand);
                    if((int)L>bl2[0]){ bl2[1]=bl2[0];bd2[1]=bd2[0];
                                       bl2[0]=(int)L;bd2[0]=dist; }
                    else if((int)L>bl2[1]&&dist!=bd2[0]){
                        bl2[1]=(int)L;bd2[1]=dist; }
                    if(L>=256)break;
                }
            }
            cand=prev2[cand]; steps++;
        }
        prev2[i]=head2[hh]; head2[hh]=(int32_t)i;
        g->dcand_len[i*2]=bl2[0]; g->dcand_dist[i*2]=bd2[0];
        g->dcand_len[i*2+1]=bl2[1]; g->dcand_dist[i*2+1]=bd2[1];
    }
    #undef LM_DIFFHASH
    free(head2); free(prev2);
    }
    } else {
    /* match candidates: hash chains + explicit near checks */"""))
HP3.append((r"""        tc[5]=1e30f; tbc[5]=5; tc[6]=1e30f; tbc[6]=6;""",
r"""        if(g_lm) for(int k=0;k<2;k++){
            int ml=g->dcand_len[ii*2+k], dist=g->dcand_dist[ii*2+k];
            if(ml<4||dist<1) continue;
            int cls=g_dist_class(dist,g->w);
            float fc=g->lit_cost[ii];
            if(g->planes[0]){
                fc=0;
                for(int ch=0;ch<4;ch++){
                    int d=g->planes[ch][ii]-g->planes[ch][ii-dist];
                    int ad=d<0?-d:d;
                    fc+=ad==0?0.3f:2.0f+(31-__builtin_clz((unsigned)ad));
                }
            }
            float base=g_dist_cost(gc,dist,g->w)+g_lm_match_pen
                      +fc+g_lm_dpen;
            int lim=ml<64?ml:64;
            for(int L=4;L<=lim;L++){
                float c=base+(cls<10?lenc_near:lenc_far)[L]
                        +dp[((ii+L)&(DPRING-1))*7+4];
                if(c<tc[4]){tc[4]=c;tbc[4]=4|(L<<3)|((8+k)<<24);}
            }
            if(ml>64){
                static const int dsteps[]={80,96,128,160,192,256,320,384,
                    512,640,768,1024,1536,2048,3072,4096,6144};
                for(int q=0;q<17;q++){ int L=dsteps[q]; if(L>=ml)break;
                    float c=base+(cls<10?lenc_near:lenc_far)[L]
                            +dp[((ii+L)&(DPRING-1))*7+4];
                    if(c<tc[4]){tc[4]=c;tbc[4]=4|(L<<3)|((8+k)<<24);}
                }
                int Ls[2]={ml,ml-1};
                for(int q=0;q<2;q++){ int L=Ls[q];
                    float c=base+(cls<10?lenc_near:lenc_far)[L]
                            +dp[((ii+L)&(DPRING-1))*7+4];
                    if(c<tc[4]){tc[4]=c;tbc[4]=4|(L<<3)|((8+k)<<24);}
                }
            }
        }
        tc[5]=1e30f; tbc[5]=5; tc[6]=1e30f; tbc[6]=6;"""))
HP3.append((r"""            ev[nev].dist=k<2?g->cand_dist[i*g->cand_stride+k]:g->copy_dist[k];""",
r"""            ev[nev].dist=k>=8?g->dcand_dist[i*2+(k-8)]:
                         k<2?g->cand_dist[i*g->cand_stride+k]:g->copy_dist[k];"""))
HP3.append((r"""    free(g.m); free(g.ctx); free(g.gb); free(g.lit_cost); free(g.m_copy); free(g.copy_prefix); free(g.leaf); free(g.m_sym); free(g.sym_prefix); free(g.prop);
    *out_len=best_len;""",
r"""    free(g.m); free(g.ctx); free(g.gb); free(g.lit_cost); free(g.m_copy); free(g.copy_prefix); free(g.leaf); free(g.m_sym); free(g.sym_prefix); free(g.prop);
    free(g.dcand_len); free(g.dcand_dist);
    *out_len=best_len;"""))
patch("holopress6.c", HP3)

MX3=[]
MX3.append((r"""            if(E->type==4){
                for(int k=0;k<E->len;k++){
                    size_t i=pos+k; double pc=0; int prev_r=0;
                    for(int ch=0;ch<NCH;ch++){
                        int sign; mix_lit_residual(cfg,g->planes,w,h,i,ch,&sign);
                        int base=g->planes[ch][i-E->dist];
                        int r=(g->planes[ch][i]-base)*sign;""",
r"""            if(E->type==4){
                int delta[4]={0,0,0,0};
                if(cfg->flags&1024) for(int ch=0;ch<NCH;ch++)
                    delta[ch]=g->planes[ch][pos]-g->planes[ch][pos-E->dist];
                for(int k=0;k<E->len;k++){
                    size_t i=pos+k; double pc=0; int prev_r=0;
                    for(int ch=0;ch<NCH;ch++){
                        int sign; mix_lit_residual(cfg,g->planes,w,h,i,ch,&sign);
                        int base=g->planes[ch][i-E->dist]+(k?delta[ch]:0);
                        int r=(g->planes[ch][i]-base)*sign;"""))
MX3.append((r"""                    if(lit_cost_out) lit_cost_out[i]=(float)pc;
                    mix_ema_update(&s,g->planes,w,h,i,g->px); } }""",
r"""                    if(lit_cost_out) lit_cost_out[i]=g_lm?-2.0f:(float)pc;
                    mix_ema_update(&s,g->planes,w,h,i,g->px); } }"""))
MX3.append((r"""                if(lit_cost_out) lit_cost_out[i]=(float)pc;
                mix_ema_update(&s,g->planes,w,h,i,g->px); }
            pos+=E->len;
        } else { /* literal */""",
r"""                if(lit_cost_out) lit_cost_out[i]=g_lm?-2.0f:(float)pc;
                mix_ema_update(&s,g->planes,w,h,i,g->px); }
            pos+=E->len;
        } else { /* literal */"""))
MX3.append((r"""            if(dist<1||(size_t)dist>i) goto done;
            for(int k=0;k<mlen;k++){""",
r"""            if(dist<1||(size_t)dist>i) goto done;
            int delta4[4]={0,0,0,0};
            for(int k=0;k<mlen;k++){"""))
MX3.append((r"""                        planes[ch][i]=(int16_t)(tmpbuf[ch]+r*sign);
                        prev_r=r; }
                    px[i]=planes_to_px_x(planes,i,cfg.xf);
                }
                color_cache[cache_idx_of(px[i])]=px[i];""",
r"""                        int base=tmpbuf[ch]+
                            ((cfg.flags&1024)&&k?delta4[ch]:0);
                        planes[ch][i]=(int16_t)(base+r*sign);
                        if(k==0)delta4[ch]=planes[ch][i]-tmpbuf[ch];
                        prev_r=r; }
                    px[i]=planes_to_px_x(planes,i,cfg.xf);
                }
                color_cache[cache_idx_of(px[i])]=px[i];"""))
MX3.append((r"""            double d=tok_delta[t]/tok_cnt[t];
            if(d<-2)d=-2; if(d>4)d=4;""",
r"""            double d=tok_delta[t]/tok_cnt[t];
            double lo=g_lm?-4:-2, hi=g_lm?12:4;
            if(d<lo)d=lo; if(d>hi)d=hi;"""))
MX3.append((r"""    free(g.m); free(g.ctx); free(g.gb); free(g.lit_cost);
    free(g.m_copy); free(g.copy_prefix); free(g.leaf);
    free(g.m_sym); free(g.sym_prefix); free(g.prop);
    *out_len=best_len;
    return best; }

static uint8_t *mix_encode""",
r"""    free(g.m); free(g.ctx); free(g.gb); free(g.lit_cost);
    free(g.m_copy); free(g.copy_prefix); free(g.leaf);
    free(g.m_sym); free(g.sym_prefix); free(g.prop);
    free(g.dcand_len); free(g.dcand_dist);
    *out_len=best_len;
    return best; }

static uint8_t *mix_encode"""))
MX3.append((r"""        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
        /* shared match/cache candidates are pixel-only: keep across""",
r"""        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            g_mix_best_xf=c->xf; }
        else free(p);
        /* shared match/cache candidates are pixel-only: keep across"""))
MX3.append((r"""    static const MixCfg trials[]={
        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,96},
        {1,0,1,128,10,0,16,0xFFFF,1,0,0,1,96},
        {2,0,1,128,10,0,16,0xFFFF,1,0,0,1,96},
    };
    int present=0; MixCfg env_cfg=mix_cfg_env(&present);
    int ntr=present?1:hp_env_int("HP_LM_TRIALS",
                                 hp_tier_env()==0?3:1);
    if(ntr<1)ntr=1; if(ntr>3)ntr=3;""",
r"""    g_lm_match_pen=(float)hp_env_int("HP_LM_MATCHPEN",0);
    g_lm_dpen=(float)hp_env_int("HP_LM_DPEN",8);
    MixCfg trials[3]={
        {0,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024},
        {1,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024},
        {2,0,1,128,10,0,16,0xFFFF,1,0,0,1,96+1024},
    };
    int present=0; MixCfg env_cfg=mix_cfg_env(&present);
    if(present)env_cfg.flags|=1024;
    int ntr=present?1:hp_env_int("HP_LM_TRIALS",1);
    if(ntr<1)ntr=1; if(ntr>3)ntr=3;
    if(!present&&g_mix_best_xf>=0&&g_mix_best_xf<=2){
        MixCfg t0=trials[g_mix_best_xf];
        trials[g_mix_best_xf]=trials[0]; trials[0]=t0; }"""))
MX3.append((r"""        if(p&&len<best_len){
            free(best); best=p; best_len=len; best_cfg=c;""",
r"""        if(p&&len<best_len){
            size_t gain=best_len-len;
            free(best); best=p; best_len=len; best_cfg=c;
            if(gain<32){ free(g_lm_ev); g_lm_ev=NULL; g_lm_nev=0;
                         break; }"""))
patch("mixg.inc.c", MX3)
print("phase3 done")

# phase4: delta slot k=8/9 extraction mask
patch("holopress6.c", [(r"""        } else if(type==4){
            int L=(bc>>3)&0x1FFFFF, k=(bc>>24)&3;""",
r"""        } else if(type==4){
            int L=(bc>>3)&0x1FFFFF, k=(bc>>24)&15;""")])
print("phase4 done")

# phase5: delta token exact after first pixel (no residual bits k>0)
patch("mixg.inc.c", [
(r"""                for(int k=0;k<E->len;k++){
                    size_t i=pos+k; double pc=0; int prev_r=0;
                    for(int ch=0;ch<NCH;ch++){
                        int sign; mix_lit_residual(cfg,g->planes,w,h,i,ch,&sign);
                        int base=g->planes[ch][i-E->dist]+(k?delta[ch]:0);""",
r"""                for(int k=0;k<E->len;k++){
                    size_t i=pos+k; double pc=0; int prev_r=0;
                    if((cfg->flags&1024)&&k>0){
                        if(lit_cost_out) lit_cost_out[i]=-2.0f;
                        mix_ema_update(&s,g->planes,w,h,i,g->px);
                        continue; }
                    for(int ch=0;ch<NCH;ch++){
                        int sign; mix_lit_residual(cfg,g->planes,w,h,i,ch,&sign);
                        int base=g->planes[ch][i-E->dist]+(k?delta[ch]:0);"""),
(r"""                    px_to_planes_x(px[i-dist],tmp,0,cfg.xf);
                    int prev_r=0;
                    for(int ch=0;ch<NCH;ch++){""",
r"""                    px_to_planes_x(px[i-dist],tmp,0,cfg.xf);
                    if((cfg.flags&1024)&&k>0){
                        for(int ch=0;ch<NCH;ch++)
                            planes[ch][i]=(int16_t)(tmpbuf[ch]+delta4[ch]);
                        px[i]=planes_to_px_x(planes,i,cfg.xf);
                    } else {
                    int prev_r=0;
                    for(int ch=0;ch<NCH;ch++){"""),
(r"""                        if(k==0)delta4[ch]=planes[ch][i]-tmpbuf[ch];
                        prev_r=r; }
                    px[i]=planes_to_px_x(planes,i,cfg.xf);
                }""",
r"""                        if(k==0)delta4[ch]=planes[ch][i]-tmpbuf[ch];
                        prev_r=r; }
                    px[i]=planes_to_px_x(planes,i,cfg.xf);
                    }
                }"""),
])
print("phase5 done")

# phase6b: wrapper + decoder patches
HP6B=[]
HP6B.append((r"""static int hp_cand(const char*name){""",
r"""/* hdr22 sub0 wrapper: [0]=0 [1]=patchflag(0 none,1 raw,2 zstd)
   [u32 blob_len][blob][flat2 payload] */
static uint8_t *lm_wrap_flat2(uint8_t*p,size_t len,size_t*out_len){
    if(!g_lm_patch_blob||!g_lm_patch_blob_len){
        uint8_t *out=malloc(len+2); out[0]=0; out[1]=0;
        memcpy(out+2,p,len); *out_len=len+2; return out;
    }
    size_t bl=g_lm_patch_blob_len;
    size_t zcap=ZSTD_compressBound(bl);
    uint8_t *zb=malloc(zcap);
    size_t zl=ZSTD_compress(zb,zcap,g_lm_patch_blob,bl,19);
    int flag=1; const uint8_t *blob=g_lm_patch_blob; size_t blob_len=bl;
    if(!ZSTD_isError(zl)&&zl<bl){ flag=2; blob=zb; blob_len=zl; }
    uint8_t *out=malloc(len+2+4+blob_len);
    out[0]=0; out[1]=(uint8_t)flag;
    uint32_t v=(uint32_t)blob_len; memcpy(out+2,&v,4);
    memcpy(out+6,blob,blob_len);
    memcpy(out+6+blob_len,p,len);
    free(zb);
    *out_len=len+6+blob_len;
    return out;
}
static int hp_cand(const char*name){"""))
# tournament wrap
HP6B.append((r"""                    if(p&&fvar>=121){
                        uint8_t *wp=malloc(len+1); wp[0]=0;
                        memcpy(wp+1,p,len); free(p); p=wp; len++;""",
r"""                    if(p&&fvar>=121){
                        size_t wlen=0;
                        uint8_t *wp=lm_wrap_flat2(p,len,&wlen);
                        free(p); p=wp; len=wlen;"""))
# only-longmatch wrap
HP6B.append((r"""                if(fp&&fvar>=121&&(!p||flen+1<len)){
                    uint8_t *wp=malloc(flen+1); wp[0]=0;
                    memcpy(wp+1,fp,flen); free(fp); free(p);
                    p=wp; len=flen+1;
                } else free(fp);""",
r"""                if(fp&&fvar>=121){
                    size_t wlen=0;
                    uint8_t *wp=lm_wrap_flat2(fp,flen,&wlen); free(fp);
                    if(!p||wlen<len){ free(p); p=wp; len=wlen; }
                    else free(wp);
                } else free(fp);"""))
# decode hdr22 sub0 parse
HP6B.append((r"""            int rc;
            if(data[0]==0){ g_lm_mtfpx=1;
                rc=flat2_decode(data+1,len-1,px,w,h); g_lm_mtfpx=0; }""",
r"""            int rc;
            if(data[0]==0){
                if(len<2) return 1;
                int flag=data[1]; size_t off=2;
                free(g_lm_patches); g_lm_patches=NULL; g_lm_npatches=0;
                if(flag){
                    if(len<6) return 1;
                    uint32_t bl; memcpy(&bl,data+2,4); off=6;
                    if(off+bl>len) return 1;
                    uint8_t *blob=NULL; size_t blob_len=0;
                    if(flag==2){
                        unsigned long long ol=
                            ZSTD_getFrameContentSize(data+off,bl);
                        if(ol>64u*1024*1024) return 1;
                        blob=malloc(ol?ol:1);
                        if(ZSTD_isError(ZSTD_decompress(blob,ol,
                                            data+off,bl))) return 1;
                        blob_len=(size_t)ol;
                    } else { blob=malloc(bl?bl:1);
                             memcpy(blob,data+off,bl); blob_len=bl; }
                    off+=bl;
                    if(blob_len<2) return 1;
                    int np=blob[0]|(blob[1]<<8);
                    if(blob_len<2+(size_t)np*12) return 1;
                    g_lm_patches=malloc(sizeof(LmPatch)*(np?np:1));
                    g_lm_npatches=np;
                    for(int k=0;k<np;k++){
                        uint16_t v[6]; memcpy(v,blob+2+k*12,12);
                        int dx=(int16_t)v[4], dy=v[5];
                        g_lm_patches[k]=(LmPatch){
                            v[1]*w+v[0],v[2],v[3],dy*w+dx};
                    }
                    free(blob);
                }
                g_lm_mtfpx=1;
                rc=flat2_decode(data+off,len-off,px,w,h);
                g_lm_mtfpx=0;
                free(g_lm_patches); g_lm_patches=NULL; g_lm_npatches=0;
            }"""))
# flat2_decode covered handling: build arrays after idx alloc
HP6B.append((r"""    uint16_t *idx=malloc(n*2);
    RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;""",
r"""    uint16_t *idx=malloc(n*2);
    uint8_t *covered=NULL; int32_t *patch_start=NULL;
    if(g_lm_npatches>0){
        covered=calloc(n,1);
        patch_start=malloc(sizeof(int32_t)*n);
        for(size_t q=0;q<n;q++)patch_start[q]=-1;
        for(int k=0;k<g_lm_npatches;k++){
            LmPatch *P=&g_lm_patches[k];
            if(P->i<0||(size_t)P->i>=n||P->rw<1||P->hh<1||
               P->dist<1||P->dist>P->i){ free(covered);free(patch_start);
                                         return 1; }
            patch_start[P->i]=k;
            for(int r=0;r<P->hh;r++){
                size_t base=(size_t)P->i+(size_t)r*w;
                if(base+P->rw>n){ free(covered);free(patch_start);
                                  return 1; }
                memset(covered+base,1,P->rw);
            }
        }
    }
    RDec rd; if(!rans_dec_init(&rd,ap.ans,ap.ans_len,ap.lanes)) return 1;"""))
HP6B.append((r"""    int prevtok=3;
    size_t i=0; int x=0, y=0;
    while(i<n){""",
r"""    int prevtok=3;
    size_t i=0; int x=0, y=0;
    while(i<n){
        if(covered&&covered[i]){
            int pk=patch_start[i];
            if(pk>=0){
                LmPatch *P=&g_lm_patches[pk];
                for(int r=0;r<P->hh;r++)
                    for(int q=0;q<P->rw;q++){
                        size_t dst=(size_t)P->i+(size_t)r*w+q;
                        size_t src=dst-(size_t)P->dist;
                        px[dst]=px[src]; idx[dst]=idx[src];
                    }
            }
            if(idx[i]!=0xFFFF){
                int v=idx[i],pos=-1;
                for(int k=0;k<mtf_n;k++) if(mtf[k]==v){pos=k;break;}
                if(pos<0){ if(mtf_n<64)mtf_n++; pos=mtf_n-1; }
                for(int k=pos;k>0;k--)mtf[k]=mtf[k-1];
                mtf[0]=v;
            }
            i++; x++; if(x>=w){x-=w;y++;}
            continue;
        }"""))
patch("holopress6.c", HP6B)
print("phase6b done")

# ================= phase6: flat2 rect patches =================
HP6=[]
HP6.append((r"""static _Thread_local float g_lm_dpen=0;""",
r"""static _Thread_local float g_lm_dpen=0;
typedef struct { int i,rw,hh,dist; } LmPatch;
static _Thread_local LmPatch *g_lm_patches=NULL;
static _Thread_local int g_lm_npatches=0;
static _Thread_local uint8_t *g_lm_patch_blob=NULL;
static _Thread_local size_t g_lm_patch_blob_len=0;
static _Thread_local int g_lm_patch_on=0;"""))
# F2DP mask fields
HP6.append((r"""    int lz_stride;
} F2DP;""",
r"""    int lz_stride;
    uint8_t *mask; uint16_t *maskrun;
} F2DP;"""))
HP6.append((r"""    free(p->lz_n);free(p->lz_len);free(p->lz_dist);free(p);""",
r"""    free(p->lz_n);free(p->lz_len);free(p->lz_dist);
    free(p->mask);free(p->maskrun);free(p);"""))
# patch extraction before f2dp_prep
HP6.append((r"""static F2DP *f2dp_prep(uint32_t*px,uint16_t*idx,int w,int h,int var,
                       int use_delta,int ndelta,int8_t deltas[63][4],
                       int want_vm,int want_lz){""",
r"""typedef struct { int i,rw,hh,dist,score; } LmPCand;
static int lm_pcand_cmp(const void*A,const void*B){
    return ((const LmPCand*)B)->score-((const LmPCand*)A)->score; }
/* Greedy exact rect patches (2D long match): source fully above
   dest (dy>=hh), weighted by expensive-pixel integral image.
   Sets g_lm_patches + returns mask (caller owns) or NULL. */
static uint8_t *lm_extract_patches(uint32_t*px,int w,int h){
    size_t n=(size_t)w*h;
    free(g_lm_patches); g_lm_patches=NULL; g_lm_npatches=0;
    if(getenv("HP_LM_PATCH")&&!atoi(getenv("HP_LM_PATCH"))) return NULL;
    /* integral image of expensive weight (px != W and px != N) */
    int32_t *integ=calloc((size_t)(w+1)*(h+1),4);
    for(int y=0;y<h;y++){
        int32_t rowsum=0;
        for(int x=0;x<w;x++){
            size_t i=(size_t)y*w+x;
            int exp8=(x&&y&&px[i]!=px[i-1]&&px[i]!=px[i-w])?8:1;
            rowsum+=exp8;
            integ[(size_t)(y+1)*(w+1)+x+1]=integ[(size_t)y*(w+1)+x+1]+rowsum;
        }
    }
    #define LM_RECTSUM(x,y,rw,hh) (integ[(size_t)((y)+(hh))*(w+1)+(x)+(rw)] \
        -integ[(size_t)(y)*(w+1)+(x)+(rw)] \
        -integ[(size_t)((y)+(hh))*(w+1)+(x)] \
        +integ[(size_t)(y)*(w+1)+(x)])
    int HB=n>262144?20:18;
    int32_t *head=malloc((size_t)(1<<HB)*4), *prev=malloc(n*4);
    for(int i=0;i<(1<<HB);i++)head[i]=-1;
    LmPCand *cs=NULL; size_t nc=0,cap=0;
    int thresh=hp_env_int("HP_LM_PATCH_THRESH",256);
    for(size_t i=0;i+3<n;i++){
        uint32_t hh=(px[i]*0x9E3779B1u^px[i+1]*0x85EBCA6Bu^
                     px[i+2]*0xC2B2AE35u^px[i+3]*0x27D4EB2Fu)>>(32-HB);
        int x=(int)(i%w), y=(int)(i/w);
        if(x>0&&px[i]==px[i-1]){ prev[i]=head[hh]; head[hh]=(int32_t)i;
                                 continue; }
        int32_t cand=head[hh]; int steps=0,bestscore=0;
        LmPCand best={0,0,0,0,0};
        while(cand>=0&&steps<128){
            if(px[cand]==px[i]&&px[cand+1]==px[i+1]&&
               px[cand+2]==px[i+2]&&px[cand+3]==px[i+3]){
                size_t maxl=n-i; if(maxl>512)maxl=512;
                size_t L=match_len(px,cand,i,maxl);
                int dist=(int)(i-cand);
                int dy=dist/w,dx=dist%w; if(dx>w/2){dx-=w;dy++;}
                if(dy>=2&&L>=8){
                    int rw=(int)L; if(rw>w-x)rw=w-x; if(rw>256)rw=256;
                    for(int trial=0;trial<2;trial++){
                        int r2=trial?rw/2:rw; if(r2<8)continue;
                        int hh2=1;
                        while(y+hh2<h&&hh2<dy&&hh2<128){
                            if(memcmp(px+i+(size_t)hh2*w,
                                      px+cand+(size_t)hh2*w,
                                      (size_t)r2*4))break;
                            hh2++;
                        }
                        if(hh2>=2){
                            int score=LM_RECTSUM(x,y,r2,hh2)/8;
                            if(score>bestscore){ bestscore=score;
                                best=(LmPCand){(int)i,r2,hh2,dist,score}; }
                        }
                    }
                }
                if(L>=256)break;
            }
            cand=prev[cand]; steps++;
        }
        prev[i]=head[hh]; head[hh]=(int32_t)i;
        if(bestscore>=thresh){
            if(nc>=cap){ cap=cap?cap*2:65536;
                         cs=realloc(cs,cap*sizeof(LmPCand)); }
            cs[nc++]=best;
        }
    }
    free(head); free(prev); free(integ);
    #undef LM_RECTSUM
    if(!nc){ free(cs); return NULL; }
    qsort(cs,nc,sizeof(LmPCand),lm_pcand_cmp);
    uint8_t *mask=calloc(n,1);
    LmPatch *patches=NULL; int np=0,pcap=0;
    long covered=0;
    for(size_t k=0;k<nc;k++){
        LmPCand c=cs[k]; int ok=1;
        for(int r=0;r<c.hh&&ok;r++)
            for(int q=0;q<c.rw;q++)
                if(mask[c.i+(size_t)r*w+q]){ ok=0; break; }
        if(!ok)continue;
        for(int r=0;r<c.hh;r++)
            memset(mask+c.i+(size_t)r*w,1,c.rw);
        if(np>=pcap){ pcap=pcap?pcap*2:256;
                      patches=realloc(patches,pcap*sizeof(LmPatch)); }
        patches[np++]=(LmPatch){c.i,c.rw,c.hh,c.dist};
        covered+=(long)c.rw*c.hh;
    }
    free(cs);
    if(!np){ free(mask); free(patches); return NULL; }
    /* sort patches by position for decoder/wrapper */
    for(int a=1;a<np;a++){ LmPatch t=patches[a]; int b=a-1;
        while(b>=0&&patches[b].i>t.i){ patches[b+1]=patches[b]; b--; }
        patches[b+1]=t; }
    g_lm_patches=patches; g_lm_npatches=np;
    fprintf(stderr,"cand longmatch patches np=%d covered=%ld (%.3f)\n",
            np,covered,(double)covered/(double)n);
    return mask;
}
static F2DP *f2dp_prep(uint32_t*px,uint16_t*idx,int w,int h,int var,
                       int use_delta,int ndelta,int8_t deltas[63][4],
                       int want_vm,int want_lz){"""))
# prep: extract mask when lm (var121 signaled via g_lm + want_lz + env var)
HP6.append((r"""    int runlen=0,uprun=0;""",
r"""    if(g_lm&&want_lz&&g_lm_patch_on){
        p->mask=lm_extract_patches(px,w,h);
        if(p->mask){
            p->maskrun=malloc(sizeof(uint16_t)*n);
            int run=0;
            for(size_t ii=n;ii-- >0;){
                if(p->mask[ii])run=0; else run++;
                p->maskrun[ii]=(uint16_t)(run>8192?8192:run);
            }
        }
    }
    int runlen=0,uprun=0;"""))
# DP run: masked transition + caps
HP6.append((r"""    int dx_=0;
    for(size_t i=0;i<n;i++){
        if(dx_==w)dx_=0;""",
r"""    int dx_=0;
    for(size_t i=0;i<n;i++){
        if(dx_==w)dx_=0;
        if(p->mask&&p->mask[i]){
            for(int s=0;s<S;s++){
                float cur=dp[i*S+s];
                if(cur<dp[(i+1)*S+s]){
                    dp[(i+1)*S+s]=cur;
                    back_from[(i+1)*S+s]=(int32_t)i;
                    back_tp[(i+1)*S+s]=-2;
                    if(back_aux)back_aux[(i+1)*S+s]=0;
                }
            }
            dx_++; continue;
        }"""))
HP6.append((r"""        int runmax=(use_run&&p->runmax[i]>=2&&
                    (dx_<=1||px[i-2]!=px[i]))?p->runmax[i]:0;
        int vmmax=(use_vm&&p->vmmax&&p->vmmax[i]>=2&&
                   (dx_==0||px[i-1]!=px[i-1-w]))?p->vmmax[i]:0;""",
r"""        int runmax=(use_run&&p->runmax[i]>=2&&
                    (dx_<=1||px[i-2]!=px[i]))?p->runmax[i]:0;
        int vmmax=(use_vm&&p->vmmax&&p->vmmax[i]>=2&&
                   (dx_==0||px[i-1]!=px[i-1-w]))?p->vmmax[i]:0;
        if(p->maskrun){
            if(runmax>p->maskrun[i])runmax=p->maskrun[i];
            if(vmmax>p->maskrun[i])vmmax=p->maskrun[i];
        }"""))
HP6.append((r"""                    int maxl=p->lz_len[i*p->lz_stride+q];
                    int dist=(int)p->lz_dist[i*p->lz_stride+q];""",
r"""                    int maxl=p->lz_len[i*p->lz_stride+q];
                    if(p->maskrun&&maxl>p->maskrun[i])maxl=p->maskrun[i];
                    int dist=(int)p->lz_dist[i*p->lz_stride+q];"""))
# backtrack masked
HP6.append((r"""    size_t ntok=0;
    for(size_t pos=n;pos>0;){ int tp=back_tp[pos*S+bs];
        if(tp<0){ fprintf(stderr,"flatdp backtrack broken at %zu\n",pos); exit(2); }
        size_t from=(size_t)back_from[pos*S+bs];
        bs=tp&3; pos=from; ntok++; }""",
r"""    size_t ntok=0;
    for(size_t pos=n;pos>0;){ int tp=back_tp[pos*S+bs];
        if(tp==-2){ pos=(size_t)back_from[pos*S+bs]; continue; }
        if(tp<0){ fprintf(stderr,"flatdp backtrack broken at %zu\n",pos); exit(2); }
        size_t from=(size_t)back_from[pos*S+bs];
        bs=tp&3; pos=from; ntok++; }"""))
HP6.append((r"""    size_t ti=ntok;
    for(size_t pos=n;pos>0;){
        int tp=back_tp[pos*S+bs]; int t=tp>>2; int ps=tp&3;""",
r"""    size_t ti=ntok;
    for(size_t pos=n;pos>0;){
        int tp=back_tp[pos*S+bs];
        if(tp==-2){ pos=(size_t)back_from[pos*S+bs]; continue; }
        int t=tp>>2; int ps=tp&3;"""))
# serialize patch blob after DP in flat2_encode_var: hook at free(cost);f2dp_free
HP6.append((r"""        free(cost); f2dp_free(pre);
    }""",
r"""        free(cost);
        if(var_in==124&&g_lm_npatches>0&&best){
            size_t bl=2+(size_t)g_lm_npatches*12;
            uint8_t *blob=malloc(bl);
            blob[0]=g_lm_npatches&0xFF; blob[1]=(g_lm_npatches>>8)&0xFF;
            for(int k=0;k<g_lm_npatches;k++){
                LmPatch *P=&g_lm_patches[k];
                int x=P->i%w, y=P->i/w;
                int dy=P->dist/w, dx=P->dist%w;
                if(dx>w/2){dx-=w;dy++;}
                uint16_t v[6]={(uint16_t)x,(uint16_t)y,(uint16_t)P->rw,
                    (uint16_t)P->hh,(uint16_t)(int16_t)dx,(uint16_t)dy};
                memcpy(blob+2+k*12,v,12);
            }
            free(g_lm_patch_blob);
            g_lm_patch_blob=blob; g_lm_patch_blob_len=bl;
        }
        f2dp_free(pre);
    }"""))
# flat2_encode: capture blob for best var
HP6.append((r"""        size_t len; int sv_lm=g_lm; if(var>=121)g_lm=1;
        uint8_t *p=flat2_encode_var(px,w,h,var,&len); g_lm=sv_lm;""",
r"""        size_t len; int sv_lm=g_lm; if(var>=121)g_lm=1;
        free(g_lm_patch_blob); g_lm_patch_blob=NULL;
        g_lm_patch_blob_len=0;
        uint8_t *p=flat2_encode_var(px,w,h,var,&len); g_lm=sv_lm;
        uint8_t *blob=g_lm_patch_blob; size_t blob_len=g_lm_patch_blob_len;
        g_lm_patch_blob=NULL; g_lm_patch_blob_len=0;"""))
HP6.append((r"""        if(!best||len<best_len){ free(best); best=p; best_len=len; best_var=var; }
        else free(p);
    }
    *out_len=best_len; if(var_out)*var_out=best_var; return best;""",
r"""        if(!best||len<best_len){ free(best); best=p; best_len=len; best_var=var;
            free(best_blob); best_blob=blob; best_blob_len=blob_len; }
        else { free(p); free(blob); }
    }
    free(g_lm_patch_blob);
    g_lm_patch_blob=best_blob; g_lm_patch_blob_len=best_blob_len;
    *out_len=best_len; if(var_out)*var_out=best_var; return best;"""))
HP6.append((r"""    uint8_t *best=NULL; size_t best_len=0; int best_var=-1;
    int dp_pick=-1;""",
r"""    uint8_t *best=NULL; size_t best_len=0; int best_var=-1;
    uint8_t *best_blob=NULL; size_t best_blob_len=0;
    int dp_pick=-1;"""))
# wrapper with patch blob (tournament + only-longmatch share helper)
HP6.append((r"""static int lm_enabled(void){""",
r"""static uint8_t *lm_wrap_flat2(uint8_t*p,size_t len,size_t*out_len);
static int lm_enabled(void){"""))
patch("holopress6.c", HP6)
print("phase6a done")

# phase7: wrapped-size adoption in flat2 pool + bpp gate for mixg-lm
HP7=[]
HP7.append((r"""        if(!best||len<best_len){ free(best); best=p; best_len=len; best_var=var;
            free(best_blob); best_blob=blob; best_blob_len=blob_len; }
        else { free(p); free(blob); }""",
r"""        size_t eff=len;
        if(var>=121){
            eff=len+2;
            if(blob&&blob_len){
                size_t zcap=ZSTD_compressBound(blob_len);
                uint8_t *zb=malloc(zcap);
                size_t zl=ZSTD_compress(zb,zcap,blob,blob_len,19);
                free(zb);
                eff=len+6+((!ZSTD_isError(zl)&&zl<blob_len)?zl:blob_len);
            }
        }
        if(!best||eff<best_eff){ free(best); best=p; best_len=len;
            best_eff=eff; best_var=var;
            free(best_blob); best_blob=blob; best_blob_len=blob_len; }
        else { free(p); free(blob); }"""))
HP7.append((r"""    uint8_t *best_blob=NULL; size_t best_blob_len=0;""",
r"""    uint8_t *best_blob=NULL; size_t best_blob_len=0;
    size_t best_eff=(size_t)-1;"""))
HP7.append((r"""                int go=getenv("HP_LM_NOGATE")!=NULL||
                       (cur_best*64>n&&cur_best*2<=n*3&&""",
r"""                int go=getenv("HP_LM_NOGATE")!=NULL||
                       (cur_best*64>n&&cur_best*8<=n*5&&"""))
patch("holopress6.c", HP7)
print("phase7 done")
