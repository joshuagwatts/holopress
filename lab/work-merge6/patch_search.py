#!/usr/bin/env python3
"""work-search: WP-in-G (pred 18/19) + scout-scored search allocation.
Generates holopress6.c from stage holopress6.c (merge6 chain: decode2+mixg applied to merge5 base.c). Asserted, atomic."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(BASE, "holopress6.c")).read()  # merge6: stage input (decode2+mixg applied), not base.c

def rep(old, new, cnt=1):
    global src
    assert src.count(old) == cnt, (src.count(old), old[:80])
    src = src.replace(old, new)

rep("   never-worse vs merge3 by construction. Plain and\n   HP_MERGE3-only encode byte-identical to merge3. */",
    "   never-worse vs merge3 by construction. Plain and\n   HP_MERGE3-only encode byte-identical to merge3.\n"
    "   search round (work-search): weighted predictor inside Mode G\n"
    "   as pred 18/19 (own clean-room integer design: sub-predictor\n"
    "   blend, weights from neighbor sub-predictor errors, decoder-\n"
    "   reproducible, no transmitted params) + scout-scored trial\n"
    "   ordering / archive deep search (HP_SEARCH=1, extra G trials\n"
    "   after the merge5 tournament, gap-gated, min wins so never-\n"
    "   worse vs merge5 by construction; HP_SEARCH_PRUNE=1 scout-\n"
    "   prunes the archive G sweep rank phase, measured separately).\n"
    "   Default off = merge5 byte-identical. */")

# hp_search helpers after hp_tier_env
rep('static int hp_tier_env(void){ const char*t=getenv("HP_TIER");\n'
    '    return (t&&!strcmp(t,"fast"))?1:(t&&!strcmp(t,"edit"))?2:0; }',
    'static int hp_tier_env(void){ const char*t=getenv("HP_TIER");\n'
    '    return (t&&!strcmp(t,"fast"))?1:(t&&!strcmp(t,"edit"))?2:0; }\n'
    'static int hp_search(void){ const char*e=getenv("HP_SEARCH");\n'
    '    return e&&atoi(e)!=0; }\n'
    'static int hp_search_prune(void){ const char*e=getenv("HP_SEARCH_PRUNE");\n'
    '    return e&&atoi(e)!=0; }\n'
    'static _Thread_local int g_wp_tile=0;')

# ---- predict_at with WP 18/19, after predict_var_ch ----
anchor = "/* distance classes: 0:1 1:w-1 2:w 3:w+1 4:other(slot+extra) */"
wp = r'''/* ---- weighted predictor in G (work-search, own design) ----
   pred 18: 9 sub-predictors {MED,planar,abd,GAP,W,N,lin5,3W,3N},
     weights 2^24/(E+1)^3, E = sum |sub error| at W and N.
   pred 19: 6 sub-predictors {MED,planar,abd,GAP,W,N},
     weights 2^20/(E+4)^2, E over W,N,NW,NE.
   All inputs are already-decoded plane values (neighbor sub errors
   need only rows above / same row left), integer-only, no params
   transmitted; pred id rides the existing G blob / tilemap byte. */
static void wp_neigh(const int16_t*pl,int w,int x,int y,int v[6]){
    size_t i=(size_t)y*w+x;
    v[0]=x?pl[i-1]:0; v[1]=y?pl[i-w]:0;
    v[2]=(x&&y)?pl[i-w-1]:0; v[3]=(y&&x+1<w)?pl[i-w+1]:v[1];
    v[4]=y>1?pl[i-2*w]:v[1]; v[5]=x>1?pl[i-2]:v[0];
}
static int predict_at(int pred,int ch,const int16_t*pl,int w,int x,int y){
    int v[6]; wp_neigh(pl,w,x,y,v);
    if(pred<18) return predict_var_ch(pred,ch,v[0],v[1],v[2],v[3],v[4],v[5]);
    static const int subs18[9]={0,16,4,1,6,7,5,8,9};
    static const int subs19[6]={0,16,4,1,6,7};
    const int *subs=pred==18?subs18:subs19;
    int ns=pred==18?9:6;
    int P[9], E[9]={0};
    for(int k=0;k<ns;k++)
        P[k]=predict_var_ch(subs[k],ch,v[0],v[1],v[2],v[3],v[4],v[5]);
    /* neighbor positions whose true value + sub errors are known */
    int qx[4],qy[4],nq=0;
    if(x>0){ qx[nq]=x-1; qy[nq]=y; nq++; }
    if(y>0){ qx[nq]=x; qy[nq]=y-1; nq++; }
    if(pred==19&&x>0&&y>0){ qx[nq]=x-1; qy[nq]=y-1; nq++; }
    if(pred==19&&y>0&&x+1<w){ qx[nq]=x+1; qy[nq]=y-1; nq++; }
    for(int q=0;q<nq;q++){
        int u[6]; wp_neigh(pl,w,qx[q],qy[q],u);
        int truth=pl[(size_t)qy[q]*w+qx[q]];
        for(int k=0;k<ns;k++){
            int e=truth-predict_var_ch(subs[k],ch,u[0],u[1],u[2],u[3],u[4],u[5]);
            E[k]+=e<0?-e:e;
        }
    }
    long long num=0, den=0;
    for(int k=0;k<ns;k++){
        long long wt;
        if(pred==18){ long long d=E[k]+1; wt=(1LL<<24)/(d*d*d); }
        else { long long d=E[k]+4; wt=(1LL<<20)/(d*d); }
        if(wt<1)wt=1;
        num+=wt*P[k]; den+=wt;
    }
    if(num>=0) return (int)((num+den/2)/den);
    return -(int)((-num+den/2)/den);
}

'''
rep(anchor, wp + anchor)

# ---- G call sites -> predict_at ----
rep("            int res=(pl[i]-predict_var_ch(g_pred,ch,a,b,c,d,e2,f2))*sign;",
    "            int res=(pl[i]-predict_at(g_pred,ch,pl,w,x,y))*sign;")
rep("""                for(int p=0;p<tp_n;p++){
                    int res=pl[i]-predict_var_ch(p==14?17:p,ch,a,b,c,d,e2,f2);""",
    """                for(int p=0;p<tp_n;p++){
                    int res=pl[i]-predict_at(p==14?17:p==15?18:p==16?19:p,ch,pl,w,x,y);""")
# tilepred tp_n extension + map store
rep("        int tp_n=hp_env_int(\"HP_TILEPRED_N\",g_fast?14:15);",
    "        int tp_n=hp_env_int(\"HP_TILEPRED_N\",(g_fast?14:15)+(g_wp_tile?2:0));")
rep("                g_tilemap[t*nch2+cc]=(uint8_t)(bp==14?17:bp);",
    "                g_tilemap[t*nch2+cc]=(uint8_t)(bp==14?17:bp==15?18:bp==16?19:bp);")
# tilepred refill (in g_prep) and g_tile_rechoose refill share text x2
rep("                int res=(pl[i]-predict_var_ch(p,ch,a,b,c,d,e2,f2))*sign;",
    "                int res=(pl[i]-predict_at(p,ch,pl,w,x,y))*sign;", cnt=2)
rep("            int res=(pl[i]-predict_var_ch(p,ch,a,b,c,d,e2,f2))*sign;",
    "            int res=(pl[i]-predict_at(p,ch,pl,w,x,y))*sign;")
# decoder sites
rep("        int res=(pl[i]-predict_var_ch(predids[ch],ch,a,b,c,dd,e2,f2))*sign;",
    "        int res=(pl[i]-predict_at(predids[ch],ch,pl,w,x,y))*sign;")
rep("                        int lres=(pl[i]-predict_var_ch(PRED_AT(jx,jy,ch),ch,a,b,c,dd,e2,f2))*sign;",
    "                        int lres=(pl[i]-predict_at(PRED_AT(jx,jy,ch),ch,pl,w,jx,jy))*sign;", cnt=2)
rep("                pl[i]=predict_var_ch(PRED_AT(x,y,ch),ch,a,b,c,dd,e2,f2)+res*sign;",
    "                pl[i]=predict_at(PRED_AT(x,y,ch),ch,pl,w,x,y)+res*sign;")

# ---- scout scorer + prune-aware rank phase ----
scout = r'''
/* ---- scout scorer (work-search): sampled residual heuristic cost
   for (xf,pred) combos, used to order/prune G trials. Sampled rows
   (<=32) x strided columns (~24k px), band planes per xf. Encoder
   only; float ok. Returns count, fills xf/pred/score sorted asc. */
typedef struct { int xf,pred; double score; } ScoutVar;
static int search_scout(uint32_t*px,int w,int h,ScoutVar*out,int maxout){
    static const int preds[4]={0,18,19,1};
    int nrows=h<32?h:32;
    int xstep=1; while((long)(w/xstep)*nrows>24576&&xstep<w) xstep++;
    int nv=0;
    for(int xf=0;xf<3;xf++) for(int pi=0;pi<4;pi++){
        out[nv].xf=xf; out[nv].pred=preds[pi]; out[nv].score=0; nv++;
    }
    int16_t *band[4];
    for(int c=0;c<4;c++) band[c]=malloc(sizeof(int16_t)*(size_t)w*3);
    for(int xf=0;xf<3;xf++){
        for(int r=0;r<nrows;r++){
            int y=nrows==1?0:(int)((long)r*(h-1)/(nrows-1));
            int y0=y>2?y-2:0; int yy=y-y0;
            for(int rr=0;rr<3;rr++){
                int sy=y0+rr; if(sy>=h)sy=h-1;
                int16_t *tmp[4];
                for(int c=0;c<4;c++) tmp[c]=band[c]+(size_t)rr*w;
                for(int x=0;x<w;x++)
                    px_to_planes_x(px[(size_t)sy*w+x],tmp,x,xf);
            }
            for(int x=0;x<w;x+=xstep){
                for(int ch=0;ch<4;ch++){
                    int16_t*pl=band[ch];
                    int a=x?pl[yy*w+x-1]:0, b=yy?pl[(yy-1)*w+x]:0,
                        c=(x&&yy)?pl[(yy-1)*w+x-1]:0,
                        d=(yy&&x+1<w)?pl[(yy-1)*w+x+1]:b;
                    int sign; context_of(a,b,c,d,&sign);
                    int truth=pl[yy*w+x];
                    for(int pi=0;pi<4;pi++){
                        int res=(truth-predict_at(preds[pi],ch,pl,w,x,yy))*sign;
                        int m=res>=0?res*2:-res*2-1;
                        double cost=m==0?0.3:
                            1.0+1.2*(31-__builtin_clz((unsigned)m));
                        out[xf*4+pi].score+=cost;
                    }
                }
            }
        }
    }
    for(int c=0;c<4;c++) free(band[c]);
    if(nv>maxout)nv=maxout;
    for(int i=0;i<nv;i++) for(int j=i+1;j<nv;j++)
        if(out[j].score<out[i].score){ ScoutVar t=out[i]; out[i]=out[j]; out[j]=t; }
    return nv;
}
'''
rep("static uint8_t *g_encode_inner(uint32_t *px,int w,int h,size_t *out_len){",
    scout + "static uint8_t *g_encode_inner(uint32_t *px,int w,int h,size_t *out_len){")

# rank phase: prune variant replaces 21 full 1-iter ranks with scout top-6
old_rank = """    typedef struct { int xf,pred; size_t len; } Var;
    Var vars[21]; int nv=0;
    int saved_mtf=g_mtf_size;
    static const int rank_preds[7]={0,1,2,3,4,5,17};
    for(int xf=0;xf<3;xf++) for(int pi=0;pi<7;pi++){ int pred=rank_preds[pi];
        g_xform=xf; g_pred=pred; g_mtf_size=64;
        size_t len; uint8_t *p=g_encode_variant(px,w,h,1,&len); free(p);
        vars[nv].xf=xf; vars[nv].pred=pred; vars[nv].len=len; nv++;
        if(getenv("HP_DEBUG")) fprintf(stderr,"  G variant xf=%d pred=%d 1iter=%zu\\n",xf,pred,len);
    }"""
new_rank = """    typedef struct { int xf,pred; size_t len; } Var;
    Var vars[21]; int nv=0;
    int saved_mtf=g_mtf_size;
    static const int rank_preds[7]={0,1,2,3,4,5,17};
    if(hp_search_prune()){
        /* scout-scored ordering: rank only scout top-6 (incl WP
           preds) with a real 1-iter encode, refine top-3 as usual.
           Skips 15 of 21 rank encodes; size effect measured. */
        ScoutVar sv[12]; int nsv=search_scout(px,w,h,sv,12);
        int take=hp_env_int("HP_SEARCH_PRUNE_N",6); if(take>nsv)take=nsv;
        for(int i=0;i<take;i++){
            g_xform=sv[i].xf; g_pred=sv[i].pred; g_mtf_size=64;
            size_t len; uint8_t *p=g_encode_variant(px,w,h,1,&len); free(p);
            vars[nv].xf=sv[i].xf; vars[nv].pred=sv[i].pred;
            vars[nv].len=len; nv++;
            fprintf(stderr,"search prune rank xf=%d pred=%d scout=%.0f 1iter=%zu\\n",
                    sv[i].xf,sv[i].pred,sv[i].score,len);
        }
    } else
    for(int xf=0;xf<3;xf++) for(int pi=0;pi<7;pi++){ int pred=rank_preds[pi];
        g_xform=xf; g_pred=pred; g_mtf_size=64;
        size_t len; uint8_t *p=g_encode_variant(px,w,h,1,&len); free(p);
        vars[nv].xf=xf; vars[nv].pred=pred; vars[nv].len=len; nv++;
        if(getenv("HP_DEBUG")) fprintf(stderr,"  G variant xf=%d pred=%d 1iter=%zu\\n",xf,pred,len);
    }"""
rep(old_rank, new_rank)

# ---- deep search after g_encode ----
deep = r'''
/* ---- archive deep search / fast extra trial (work-search) ----
   Runs AFTER the merge5 tournament: extra Mode G trials (WP preds,
   xf variants, gctx, tree) that merge5 never tries in this tier,
   ordered by scout score, budget allocated by how close G already
   is to the tournament best (gap) and by size. Min-only vs the
   merge5 result => never-worse by construction. Sequential stop:
   archive keeps going while trials improve; fast caps at 2. */
static uint8_t *search_deep(uint32_t*px,int w,int h,size_t cur_best,
                            size_t ansG_len,size_t *out_len){
    int tier=hp_tier_env();
    if(tier==2) return NULL;
    size_t n=(size_t)w*h;
    if(n>12582912) return NULL;
    double gap=cur_best?(double)ansG_len/(double)cur_best:99;
    if(gap>(tier==0?1.03:1.005)) return NULL; /* v2: no scout spend */
    ScoutVar sv[12]; int nsv=search_scout(px,w,h,sv,12);
    double base=0; for(int i=0;i<nsv;i++)
        if(sv[i].xf==0&&sv[i].pred==0) base=sv[i].score;
    double gain=base>0?1.0-sv[0].score/base:0;
    int budget;
    if(tier==0){ /* archive deep */
        budget=gap<=1.005?6:gap<=1.03?2:0; /* v2: measured v1 waste */
    } else {     /* fast: one, two only if G nearly winning */
        budget=gap<=1.005?2:0; /* v2 */
        if(n>4194304&&budget>1)budget=1;
    }
    budget=hp_env_int("HP_SEARCH_BUDGET",budget);
    fprintf(stderr,"search scout top xf=%d pred=%d gain=%.3f gap=%.3f budget=%d\n",
            sv[0].xf,sv[0].pred,gain,gap,budget);
    if(budget<=0) return NULL;
    /* menu: (xf,pred,tilepred,gctx,tree) scout-ordered families */
    typedef struct { int xf,pred,tp,gctx,tree; } Trial;
    Trial menu[8]; int nm=0;
    menu[nm++]=(Trial){sv[0].xf,sv[0].pred,1,0,0};
    if(getenv("HP_SEARCH_FORCE_PRED"))
        menu[0]=(Trial){0,atoi(getenv("HP_SEARCH_FORCE_PRED")),0,0,0};
    if(tier==0) menu[nm++]=(Trial){sv[0].xf,sv[0].pred,1,4,0};
    for(int i=1;i<nsv&&nm<3;i++) if(sv[i].xf!=sv[0].xf){
        menu[nm++]=(Trial){sv[i].xf,sv[i].pred,1,0,0}; break; }
    menu[nm++]=(Trial){sv[0].xf,sv[0].pred,0,0,0};
    if(tier==0){
        menu[nm++]=(Trial){sv[0].xf,sv[0].pred,1,0,1};
        menu[nm++]=(Trial){sv[0].xf,sv[0].pred,1,2,0};
        for(int i=1;i<nsv&&nm<8;i++) if(sv[i].pred!=sv[0].pred){
            menu[nm++]=(Trial){sv[i].xf,sv[i].pred,1,4,0}; break; }
    }
    int sv_xf=g_xform,sv_pred=g_pred,sv_mtf=g_mtf_size,
        sv_tp=g_tilepred_want,sv_tree=g_tree_want,sv_cb=g_cache_bits,
        sv_g=g_gctx,sv_f=g_gctx_fold,sv_k=g_gctx_k,sv_band=g_g_banded;
    hp_g_shared_reset(); g_wp_tile=1;
    uint8_t *best=NULL; size_t best_len=0;
    int done=0;
    for(int i=0;i<nm&&done<budget;i++){
        Trial t=menu[i];
        /* fast merge5 G is already xf0/pred0/tilepred: skip dup */
        if(tier==1&&t.xf==0&&t.pred==0&&t.tp&&!t.gctx&&!t.tree) continue;
        g_xform=t.xf; g_pred=t.pred; g_mtf_size=128;
        g_tilepred_want=t.tp; g_tree_want=t.tree; g_cache_bits=10;
        g_gctx=t.gctx; g_gctx_fold=0; g_gctx_k=0; g_g_banded=0;
        size_t len=0;
        uint8_t *p=g_encode_variant(px,w,h,tier==0?8:2,&len);
        done++;
        fprintf(stderr,"search trial xf=%d pred=%d tp=%d gctx=%d tree=%d size=%zu cur=%zu\n",
                t.xf,t.pred,t.tp,t.gctx,t.tree,p?len+9:0,cur_best+9);
        int improved=p&&(!best||len<best_len);
        if(improved){ free(best); best=p; best_len=len; }
        else free(p);
        /* allocation: stop spending once clearly winning and the
           last family added nothing (archive), or winning big */
        if(best&&best_len<cur_best*0.99&&done>=2&&!improved) break;
        if(tier==1&&best&&best_len<cur_best*0.99) break;
        if(tier==0&&best&&best_len<cur_best*0.97&&done>=3) break;
        if(done>=3&&best&&best_len>ansG_len&&best_len>cur_best) break;
    }
    hp_g_shared_reset(); g_wp_tile=0;
    g_xform=sv_xf; g_pred=sv_pred; g_mtf_size=sv_mtf;
    g_tilepred_want=sv_tp; g_tree_want=sv_tree; g_cache_bits=sv_cb;
    g_gctx=sv_g; g_gctx_fold=sv_f; g_gctx_k=sv_k; g_g_banded=sv_band;
    if(!best) return NULL;
    *out_len=best_len;
    return best;
}
'''
rep("/* ---------- flat/logo mode (work-flat, hdr[3]=3) ----------",
    deep + "\n/* ---------- flat/logo mode (work-flat, hdr[3]=3) ----------")

# ---- insert deep candidate before final decision ----
rep("""            int ca0=const_alpha(px,n);
            if(cand&&cand_len<best_len""",
    """            if(hp_search()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                size_t slen=0;
                uint8_t *sp=search_deep(px,w,h,cur_best,ansG_len,&slen);
                hp_prof("cand-search");
                if(sp&&(!cand||slen<cand_len||getenv("HP_SEARCH_FORCE"))){ free(cand); cand=sp;
                    cand_len=slen; cand_hdr3=0; cand_hdr8=2;
                    cand_name="search"; } else free(sp);
            }
            int ca0=const_alpha(px,n);
            if(cand&&(cand_len<best_len||getenv("HP_SEARCH_FORCE"))""")

tmp = os.path.join(BASE, "holopress6.c.tmp")
open(tmp, "w").write(src)
os.replace(tmp, os.path.join(BASE, "holopress6.c"))
print("ok", len(src))
