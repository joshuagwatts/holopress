#!/usr/bin/env python3
"""Oracle instrumentation: per-tile-channel realized cascade delta
(Q8 bits saved vs residual-only) at tile 32/64/128 + cheap scout
proxy stats (local pair-repeat) per tile64. Env HP_TG_ORACLE=1.
Diagnostic only; gated, no stream change.
Merge4 chain step 4a: patches CURRENT cascade.inc.c (after
flatdp+jcasc+cascgctx); oracle delta comes from casc_decide
out-param (jcasc split decide/encode), sampled in enc_sample2."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(BASE, "cascade.inc.c")).read()
def rep(old, new):
    global src
    assert src.count(old) == 1, old[:80]
    src = src.replace(old, new)

rep("""/* cheaper-of decision shared by encode + stats simulation */""",
"""/* ---- tilegate oracle diagnostics (HP_TG_ORACLE) ---- */
static int g_tg_oracle=0, g_tg_x=0, g_tg_y=0, g_tg_w=0, g_tg_h=0;
static const int tg_sizes[3]={32,64,128};
static long long *tg_delta[3]={0,0,0}; static long *tg_hits[3]={0,0,0};
static void tg_oracle_init(int w,int h){
    g_tg_oracle=getenv("HP_TG_ORACLE")!=NULL; g_tg_w=w; g_tg_h=h;
    if(!g_tg_oracle) return;
    for(int s=0;s<3;s++){
        int tw=(w+tg_sizes[s]-1)/tg_sizes[s], th=(h+tg_sizes[s]-1)/tg_sizes[s];
        free(tg_delta[s]); free(tg_hits[s]);
        tg_delta[s]=calloc((size_t)4*tw*th,8);
        tg_hits[s]=calloc((size_t)4*tw*th,sizeof(long));
    }
}
static void tg_oracle_sample(int ch,int delta_q8,int hit){
    for(int s=0;s<3;s++){
        int t=tg_sizes[s], tw=(g_tg_w+t-1)/t;
        size_t idx=((size_t)ch*((g_tg_h+t-1)/t)+g_tg_y/t)*tw+g_tg_x/t;
        tg_delta[s][idx]+=delta_q8; tg_hits[s][idx]+=hit;
    }
}
static void tg_oracle_dump(uint32_t*px,int w,int h,const CascCfg*c){
    if(!g_tg_oracle) return;
    for(int s=0;s<3;s++){
        int t=tg_sizes[s], tw=(w+t-1)/t, th=(h+t-1)/t;
        long long tot=0, neg=0; int nneg=0, ntiles=0;
        long long chtot[4]={0,0,0,0}, chneg[4]={0,0,0,0};
        for(int ch=0;ch<4;ch++)for(int i=0;i<tw*th;i++){
            long long d=tg_delta[s][(size_t)ch*tw*th+i];
            tot+=d; chtot[ch]+=d; ntiles++;
            if(d<0){ neg+=d; chneg[ch]+=d; nneg++; }
        }
        fprintf(stderr,"oracle tile%d host%d key%d delta_bytes=%.1f "
            "neg_tiles=%d/%d oracle_off_gain_bytes=%.1f "
            "ch_delta=%.0f,%.0f,%.0f,%.0f ch_neg=%.0f,%.0f,%.0f,%.0f\\n",
            t,c->host,c->key,tot/2048.0,nneg,ntiles,-neg/2048.0,
            chtot[0]/2048.0,chtot[1]/2048.0,chtot[2]/2048.0,chtot[3]/2048.0,
            -chneg[0]/2048.0,-chneg[1]/2048.0,-chneg[2]/2048.0,-chneg[3]/2048.0);
    }
    /* scout proxy per tile64/ch: local (left/top) exact pair repeat,
       pair=(exact key,val); res approx |val-left| log bits */
    {
        int t=64, tw=(w+t-1)/t, th=(h+t-1)/t;
        long *rep=calloc((size_t)4*tw*th,sizeof(long));
        long *cnt=calloc((size_t)4*tw*th,sizeof(long));
        double *resb=calloc((size_t)4*tw*th,8);
        double *repb=calloc((size_t)4*tw*th,8);
        int *prevpair=malloc((size_t)w*4*4), *prevval=malloc((size_t)w*4*4);
        int16_t *aplane=malloc((size_t)w*h*2);
        for(size_t i=0;i<(size_t)w*h;i++) aplane[i]=(px[i]>>24)&255;
        for(int y=0;y<h;y++){
            int leftpair[4]={-2,-2,-2,-2}, leftval[4]={0,0,0,0};
            for(int x=0;x<w;x++){
                size_t i=(size_t)y*w+x; uint32_t p=px[i];
                int cur[4]={(int)(p>>24)&255,(int)(p>>8)&255,0,0};
                cur[2]=((int)p&255)-cur[1];
                cur[3]=((int)(p>>16)&255)-cur[1];
                int gb=casc_gb(aplane,w,x,y,i);
                size_t ti=(size_t)(y/t)*tw+x/t;
                for(int ch=0;ch<4;ch++){
                    int kv=casc_keyval(c,0,ch,cur,gb);
                    int pair=kv<0?-1:kv*1024+(cur[ch]+256);
                    size_t idx=(size_t)ch*tw*th+ti;
                    cnt[idx]++;
                    int r=abs(cur[ch]-leftval[ch]);
                    double rb=r==0?0.2:0.5+log2(1.0+r);
                    resb[idx]+=rb;
                    if(pair>=0&&(pair==leftpair[ch]||
                        (y&&pair==prevpair[(size_t)x*4+ch]))){
                        rep[idx]++; repb[idx]+=rb;
                    }
                    prevpair[(size_t)x*4+ch]=pair;
                    prevval[(size_t)x*4+ch]=cur[ch];
                    leftpair[ch]=pair; leftval[ch]=cur[ch];
                }
            }
        }
        for(int ch=0;ch<4;ch++)for(int ty=0;ty<th;ty++)for(int tx=0;tx<tw;tx++){
            size_t idx=(size_t)ch*tw*th+ty*tw+tx;
            fprintf(stderr,"tile64 ch%d tx%d ty%d n=%ld delta_b=%.1f "
                "hits=%ld rep=%.3f resb=%.2f repb=%.2f\\n",ch,tx,ty,cnt[idx],
                tg_delta[1][idx]/2048.0,tg_hits[1][idx],
                cnt[idx]?(double)rep[idx]/cnt[idx]:0,
                cnt[idx]?resb[idx]/cnt[idx]:0,
                cnt[idx]?repb[idx]/cnt[idx]:0);
        }
        free(rep);free(cnt);free(resb);free(repb);free(prevpair);
        free(prevval);free(aplane);
    }
}
/* cheaper-of decision shared by encode + stats simulation */""")

rep("""                       int*clsE_out,int*clsC_out,int*eE_out,int*eC_out,
                       int*bestidx_out,""",
"""                       int*clsE_out,int*clsC_out,int*eE_out,int*eC_out,
                       int*bestidx_out,int*delta_out,""")
rep("""    *clsE_out=clsE; *clsC_out=clsC; *eE_out=eE; *eC_out=eC;
    *bestidx_out=bestidx;""",
"""    *clsE_out=clsE; *clsC_out=clsC; *eE_out=eE; *eC_out=eC;
    *bestidx_out=bestidx; *delta_out=res_cost-bestcost;""")
rep("""    int clsE,clsC,eE,eC,bestidx,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,
                         esc_prop,&clsE,&clsC,&eE,&eC,&bestidx,
                         &nonemptyE,&nonemptyC);""",
"""    int clsE,clsC,eE,eC,bestidx,delta,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,
                         esc_prop,&clsE,&clsC,&eE,&eC,&bestidx,&delta,
                         &nonemptyE,&nonemptyC);""")
rep("""    int clsE,clsC,eE,eC,bestidx,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,0,
                         &clsE,&clsC,&eE,&eC,&bestidx,
                         &nonemptyE,&nonemptyC);""",
"""    int clsE,clsC,eE,eC,bestidx,delta,nonemptyE,nonemptyC;
    int best=casc_decide(s,c,P,flag_prob,mult,r,m,val,ch,cur,gb,xf,0,
                         &clsE,&clsC,&eE,&eC,&bestidx,&delta,
                         &nonemptyE,&nonemptyC);""")
rep("""    else if(c->warm&1){ img3_residual_adapt(P,m);
        if(mult>1) img3_prob_adapt(flag_prob,div); }
    s->samp[ch]++;
    if(best==1)s->hitE[ch]++; else if(best==2)s->hitC[ch]++;
    else s->escp[ch]++;""",
"""    else if(c->warm&1){ img3_residual_adapt(P,m);
        if(mult>1) img3_prob_adapt(flag_prob,div); }
    s->samp[ch]++;
    if(best==1)s->hitE[ch]++; else if(best==2)s->hitC[ch]++;
    else s->escp[ch]++;
    if(g_tg_oracle) tg_oracle_sample(ch,delta,best!=0);""")

# set x/y globals in both hosts
rep("""            int cur[4]={s.planes[0][i],s.planes[1][i],
                        s.planes[2][i],s.planes[3][i]};
            int gb=casc_gb(s.planes[0],w,x,y,i);
            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,host_adapt,
                            esc_prop);""",
"""            int cur[4]={s.planes[0][i],s.planes[1][i],
                        s.planes[2][i],s.planes[3][i]};
            int gb=casc_gb(s.planes[0],w,x,y,i);
            g_tg_x=x; g_tg_y=y;
            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,host_adapt,
                            esc_prop);""")
rep("""            uint16_t *P=&s.probs[(size_t)ctx*NBIT];
            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,s.host_adapt,0);""",
"""            uint16_t *P=&s.probs[(size_t)ctx*NBIT];
            g_tg_x=x; g_tg_y=y;
            casc_enc_sample(cs,c,&ed,P,m,val,ch,cur,gb,s.host_adapt,0);""")

rep("""    if(!casc_cfg_valid(c)||c->xfsplit){ *out_len=0; return NULL; }
    size_t len=0;""",
"""    if(!casc_cfg_valid(c)||c->xfsplit){ *out_len=0; return NULL; }
    tg_oracle_init(w,h);
    size_t len=0;""")
rep("""    memcpy(out+hdrlen,body,len); free(body);""",
"""    tg_oracle_dump(px,w,h,c);
    memcpy(out+hdrlen,body,len); free(body);""")
_t=os.path.join(BASE,"cascade.inc.c.tmp")
open(_t,"w").write(src); os.replace(_t,os.path.join(BASE,"cascade.inc.c"))
print("patched oracle")
