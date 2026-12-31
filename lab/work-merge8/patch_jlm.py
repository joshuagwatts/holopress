#!/usr/bin/env python3
"""work-jlm: long-match copy tokens INSIDE Mode J (hdr[3]=24).
Merge8 chain: in place on holopress6.c after kodak3/holes/pixbit
(lane original read pristine holopress6.c.orig; only holopress6.c
changes). Asserted anchors, atomic write.
Clean-room integer design; no fm4/PAQ/libjxl/GPL/AGPL/Grok code."""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(BASE, "holopress6.c")).read()

def rep(old, new, cnt=1):
    global src
    assert src.count(old) == cnt, (old[:80], src.count(old))
    src = src.replace(old, new)

# ---- 1. globals + enabled() after longmatch helpers ----
rep("""static float lm_dist_cost_est(int dist,int w){""",
"""/* ---- work-jlm: long-match inside Mode J (hdr24, HP_JLM=1) ----
   Copy tokens interleaved in Mode J's pixel-major arith stream:
   per uncovered pixel a copy-flag bit (context from decoded
   neighbors / prev-covered / suffix-seen), then length (adaptive
   exp) + distance (repeat-last / dictionary index / vertical /
   general 2D dy,dx adaptive exp). Covered pixels skip residual
   coding but still update predictor error state exactly as
   literals, so contexts/probs evolve identically enc/dec.
   Plan: DP over literal-cost proxy vs token cost, hash-chain
   exact RGBA matches. Tournament candidate only, never-worse. */
static int g_jlm_trial=0;          /* encode: plan active */
static int g_jlm_decode=0;         /* decode: hdr24 payload */
static int g_jlm_fctx=1;           /* flag ctx mode (in J hdr) */
static int32_t *g_jlm_cover=NULL;  /* plan: source idx or -1 */
static int32_t *g_jlm_tokdist=NULL,*g_jlm_toklen=NULL;
static int32_t *g_jlm_tokdelta=NULL; /* packed int8 dr,dg,db,da */
static int32_t *g_jlm_coverdelta=NULL;
static int g_jlm_dict[16]; static int g_jlm_ndict=0;
static double *g_jlm_meter=NULL;
static double g_jlm_m_flag,g_jlm_m_tok,g_jlm_m_lit,g_jlm_m_covlit,
              g_jlm_m_tile;
static int g_jlm_meter_class=0;
static int g_jlm_meter_on=0;
static double *g_jlm_litbits=NULL; /* true per-pixel lit bits */
static int jlm_enabled(void){
    const char*e=getenv("HP_JLM");
    if(e) return atoi(e)!=0;
    const char*c=getenv("HP_CAND");
    return c&&strstr(c,"jlm")!=NULL; }
static float lm_dist_cost_est(int dist,int w){""")

rep("""HP_INLINE void enc_bit(Enc*e, uint16_t *prob, int bit){
    if(g_esc_on){ esc_bit_enc(e,prob,bit,g_adapt_shift,g_adapt_num,g_prob_floor); return; }""",
"""HP_INLINE void enc_bit(Enc*e, uint16_t *prob, int bit){
    if(g_jlm_meter){ double p=*prob/4096.0;
        *g_jlm_meter+=-log2(bit?p:1.0-p); }
    if(g_esc_on){ esc_bit_enc(e,prob,bit,g_adapt_shift,g_adapt_num,g_prob_floor); return; }""")

# ---- 2. JLM block before cj_pass ----
JLM = r'''
/* ---------- work-jlm plan + token coding (inside Mode J) ---------- */
typedef struct {
    uint16_t flagp[256], lenp[24], dyp[24], dxp[24];
    uint32_t *seenset; int since_cov; int32_t mix_w[16];
    uint16_t p_delta, delta_prob[4][24]; int32_t delta;
    uint16_t p_rep,p_dict,p_vert, dictp[15];
    int lastdist; long remain; int dist; int prev_cov;
    uint8_t *seen; /* suffix-pair seen counts, fctx modes 1/2 */
} JlmTok;
static JlmTok g_jlm_tok;
static void jlm_tok_reset(void){
    memset(&g_jlm_tok,0,sizeof(g_jlm_tok));
    for(int i=0;i<256;i++)g_jlm_tok.flagp[i]=2048;
    g_jlm_tok.since_cov=999;
    { static const int32_t w0[16]={-1800,600,300,500,0,0,-200,200,
          400,-300,-200,-200,-400,0,0,0};
      memcpy(g_jlm_tok.mix_w,w0,sizeof(w0)); }
    if(g_jlm_fctx>=4)
        g_jlm_tok.seenset=calloc(1<<21,4);
    for(int i=0;i<24;i++)g_jlm_tok.lenp[i]=g_jlm_tok.dyp[i]=
        g_jlm_tok.dxp[i]=2048;
    for(int i=0;i<15;i++)g_jlm_tok.dictp[i]=2048;
    g_jlm_tok.p_rep=g_jlm_tok.p_dict=g_jlm_tok.p_vert=2048;
    g_jlm_tok.p_delta=1024; g_jlm_tok.delta=0;
    for(int i=0;i<4;i++)for(int j=0;j<24;j++)
        g_jlm_tok.delta_prob[i][j]=2048;
    if(g_jlm_fctx==1||g_jlm_fctx==2)
        g_jlm_tok.seen=calloc(1<<16,1);
}
static int jlm_flag_ctx(uint32_t pw,uint32_t pn,uint32_t pnw,
                        uint32_t ppw,int x){
    int seen=0;
    if(g_jlm_tok.seen&&x>=2){
        uint32_t hh=(ppw*0x9E3779B1u)^(pw*0x85EBCA6Bu);
        seen=g_jlm_tok.seen[(hh>>16)&0xFFFF]>0;
    }
    if(g_jlm_fctx==3) return 0;
    if(g_jlm_fctx==2)
        return g_jlm_tok.prev_cov*4+(pw==pn)*2+seen;
    if(g_jlm_fctx==1)
        return seen*16+g_jlm_tok.prev_cov*8+(pw==pn)*4+(pn==pnw)*2
               +(pw==pnw);
    return g_jlm_tok.prev_cov*8+(pw==pn)*4+(pn==pnw)*2+(pw==pnw);
}
static void jlm_seen_insert(uint32_t ppw,uint32_t pw,int x){
    if(g_jlm_tok.seen&&x>=2){
        uint32_t hh=(ppw*0x9E3779B1u)^(pw*0x85EBCA6Bu);
        uint8_t *c=&g_jlm_tok.seen[(hh>>16)&0xFFFF];
        if(*c<255)(*c)++;
    }
}
static uint32_t jlm_gram_hash(uint32_t a,uint32_t b,uint32_t c,int tag){
    uint32_t hh=(a*0x9E3779B1u)^(b*0x85EBCA6Bu)^(c*0xC2B2AE35u)
                ^(uint32_t)(tag*0x27D4EB2Fu);
    hh^=hh>>16; hh*=0x85EBCA6Bu; hh^=hh>>13;
    return hh?hh:1;
}
static int jlm_seenset_query(uint32_t key,int insert){
    if(!g_jlm_tok.seenset) return 0;
    int cap=1<<21, sl=(int)(key&(cap-1));
    while(g_jlm_tok.seenset[sl]&&g_jlm_tok.seenset[sl]!=key)
        sl=(sl+1)&(cap-1);
    int found=g_jlm_tok.seenset[sl]==key;
    if(insert&&!found)g_jlm_tok.seenset[sl]=key;
    return found;
}
/* flag features, decoder-computable; also inserts seen grams */
static void jlm_flag_feats(uint32_t pw,uint32_t pn,uint32_t pnw,
                           uint32_t ppw,uint32_t pppw,int x,int f[16]){
    int seen2=0,seen3=0;
    if(g_jlm_tok.seenset){
        if(x>=2)seen2=jlm_seenset_query(
            jlm_gram_hash(ppw,pw,0,2),1);
        if(x>=3)seen3=jlm_seenset_query(
            jlm_gram_hash(pppw,ppw,pw,3),1);
    }
    int ed=0;
    for(int ch=0;ch<4;ch++)
        ed+=abs((int)((pw>>(8*ch))&255)-(int)((pn>>(8*ch))&255));
    f[0]=1; f[1]=g_jlm_tok.prev_cov; f[2]=seen2; f[3]=seen3;
    f[4]=pw==pn; f[5]=pn==pnw; f[6]=pw==pnw; f[7]=pw!=ppw;
    f[8]=g_jlm_tok.since_cov<=2; f[9]=g_jlm_tok.since_cov>32;
    f[10]=x==0; f[11]=ed>64; f[12]=(pw==pn&&pn==pnw);
    f[13]=ed==0; f[14]=seen3&&pw!=pn; f[15]=g_jlm_tok.since_cov<=8;
}
static int jlm_flag_ctx4(int f[16]){
    int eq=f[4]*4+f[5]*2+f[6];
    int eb=f[13]?0:f[11]?3:f[4]?1:2;
    return ((f[1]*2+f[3])*8+eq)*4+eb;
}
static uint16_t jlm_mix_prob(int f[16]){
    int score=0;
    for(int k=0;k<16;k++) if(f[k])score+=g_jlm_tok.mix_w[k];
    int p=2048+score;
    if(p<16)p=16; if(p>4080)p=4080;
    return (uint16_t)p;
}
static void jlm_mix_update(int f[16],int bit,uint16_t p){
    int err=(bit<<12)-(int)p;
    static int lr=-1; if(lr<0)lr=hp_env_int("HP_JLM_MIXLR",6);
    for(int k=0;k<16;k++) if(f[k])
        g_jlm_tok.mix_w[k]+=(err>>lr);
}
static void jlm_enc_flag(Enc*enc,int bit,uint32_t pw,uint32_t pn,
                         uint32_t pnw,uint32_t ppw,uint32_t pppw,int x){
    if(g_jlm_fctx>=4){
        int f[16]; jlm_flag_feats(pw,pn,pnw,ppw,pppw,x,f);
        if(g_jlm_fctx==4){
            if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_flag;
            enc_bit(enc,&g_jlm_tok.flagp[jlm_flag_ctx4(f)],bit);
            g_jlm_meter=NULL;
        } else {
            uint16_t p=jlm_mix_prob(f);
            if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_flag;
            enc_bit(enc,&p,bit);
            g_jlm_meter=NULL;
            jlm_mix_update(f,bit,p);
        }
    } else {
        if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_flag;
        enc_bit(enc,&g_jlm_tok.flagp[
            jlm_flag_ctx(pw,pn,pnw,ppw,x)],bit);
        g_jlm_meter=NULL;
    }
}
static int jlm_dec_flag(Dec*dec,uint32_t pw,uint32_t pn,
                        uint32_t pnw,uint32_t ppw,uint32_t pppw,int x){
    if(g_jlm_fctx>=4){
        int f[16]; jlm_flag_feats(pw,pn,pnw,ppw,pppw,x,f);
        if(g_jlm_fctx==4)
            return dec_bit(dec,&g_jlm_tok.flagp[jlm_flag_ctx4(f)]);
        uint16_t p=jlm_mix_prob(f);
        int bit=dec_bit(dec,&p);
        jlm_mix_update(f,bit,p);
        return bit;
    }
    return dec_bit(dec,&g_jlm_tok.flagp[
        jlm_flag_ctx(pw,pn,pnw,ppw,x)]);
}
static int jlm_dict_idx(int dist){
    for(int i=0;i<g_jlm_ndict;i++) if(g_jlm_dict[i]==dist) return i;
    return -1;
}
static int32_t g_jlm_enc_delta=0; static int g_jlm_enc_isdelta=0;
static void jlm_enc_token(Enc*enc,int dist,int len,int w){
    enc_exp(enc,g_jlm_tok.lenp,len-3);
    enc_bit(enc,&g_jlm_tok.p_delta,g_jlm_enc_isdelta);
    if(g_jlm_tok.lastdist>0){
        int rep=dist==g_jlm_tok.lastdist;
        enc_bit(enc,&g_jlm_tok.p_rep,rep);
        if(rep) return;
    }
    int di=jlm_dict_idx(dist);
    if(g_jlm_ndict>0){
        enc_bit(enc,&g_jlm_tok.p_dict,di>=0);
        if(di>=0){
            int node=0;
            for(int b=3;b>=0;b--){
                int bit=(di>>b)&1;
                enc_bit(enc,&g_jlm_tok.dictp[node],bit);
                node=node*2+1+bit;
            }
            g_jlm_tok.lastdist=dist; return;
        }
    }
    int vert=dist==w;
    enc_bit(enc,&g_jlm_tok.p_vert,vert);
    if(!vert){
        int dy=dist/w, dx=dist%w;
        if(dx>w/2){ dx-=w; dy+=1; }
        enc_exp(enc,g_jlm_tok.dyp,dy+1);
        int zz=dx>=0?2*dx:-2*dx-1;
        enc_exp(enc,g_jlm_tok.dxp,zz+1);
    }
    g_jlm_tok.lastdist=dist;
    if(g_jlm_enc_isdelta){
        for(int ch=0;ch<4;ch++){
            int d=(int8_t)((g_jlm_enc_delta>>(8*ch))&255);
            int zz=d>=0?2*d:-2*d-1;
            enc_exp(enc,g_jlm_tok.delta_prob[ch],zz+1);
        }
    }
}
static int jlm_dec_token(Dec*dec,int w,size_t i,size_t n,
                         int*dist_out,int*len_out){
    int len=dec_exp(dec,g_jlm_tok.lenp)+3;
    if(len<4||(size_t)len>n-i) return -1;
    int isdelta=dec_bit(dec,&g_jlm_tok.p_delta);
    int dist;
    if(g_jlm_tok.lastdist>0&&dec_bit(dec,&g_jlm_tok.p_rep)){
        dist=g_jlm_tok.lastdist;
    } else if(g_jlm_ndict>0&&dec_bit(dec,&g_jlm_tok.p_dict)){
        int node=0,di=0;
        for(int b=3;b>=0;b--){
            int bit=dec_bit(dec,&g_jlm_tok.dictp[node]);
            di=(di<<1)|bit; node=node*2+1+bit;
        }
        if(di>=g_jlm_ndict) return -1;
        dist=g_jlm_dict[di];
    } else if(dec_bit(dec,&g_jlm_tok.p_vert)){
        dist=w;
    } else {
        int dy=dec_exp(dec,g_jlm_tok.dyp)-1;
        int zz=dec_exp(dec,g_jlm_tok.dxp)-1;
        if(dy<0||dy>100000||zz<0||zz>200000) return -1;
        int dx=(zz&1)?-((zz+1)/2):zz/2;
        dist=dy*w+dx;
    }
    if(dist<1||(size_t)dist>i) return -1;
    g_jlm_tok.lastdist=dist;
    g_jlm_tok.delta=0;
    if(isdelta){
        int32_t pk=0;
        for(int ch=0;ch<4;ch++){
            int zz=dec_exp(dec,g_jlm_tok.delta_prob[ch])-1;
            if(zz<0||zz>510) return -1;
            int d=(zz&1)?-((zz+1)/2):zz/2;
            pk|=(int32_t)(d&255)<<(8*ch);
        }
        g_jlm_tok.delta=pk;
    }
    *dist_out=dist; *len_out=len;
    return 0;
}
static uint32_t jlm_recon(uint32_t src,int32_t delta){
    if(!delta) return src;
    uint32_t out=0;
    for(int ch=0;ch<4;ch++){
        int v=(int)((src>>(8*ch))&255)+(int8_t)((delta>>(8*ch))&255);
        out|=(uint32_t)(v&255)<<(8*ch);
    }
    return out;
}
/* virtual adaptation: covered pixels update residual probs
   exactly as if coded (decoder knows values, no bits emitted),
   so literal contexts evolve identically to plain Mode J */
static void jlm_sim_bit(uint16_t*prob,int bit){
    int p=*prob;
    if(g_jlm_meter){ double pp=p/4096.0;
        *g_jlm_meter+=-log2(bit?pp:1.0-pp); }
    p+=(int)((((bit<<12)-p)*g_adapt_num)>>g_adapt_shift);
    if(p<g_prob_floor)p=g_prob_floor;
    if(p>4096-g_prob_floor)p=4096-g_prob_floor;
    *prob=(uint16_t)p;
}
static void jlm_sim_residual(uint16_t*P,int m){
    if(m==0){ jlm_sim_bit(&P[0],0); return; }
    jlm_sim_bit(&P[0],1);
    int exp=0; while((1<<(exp+1))<=m)exp++;
    for(int i=0;i<exp;i++)jlm_sim_bit(&P[1+(i<10?i:10)],1);
    jlm_sim_bit(&P[1+(exp<10?exp:10)],0);
    for(int i=exp-1;i>=0;i--)
        jlm_sim_bit(&P[12+(i<11?i:11)],(m>>i)&1);
}
/* literal-cost proxy (bits): xf1 MED residuals, calibrated scale */
static float *jlm_lit_cost(uint32_t*px,int w,int h){
    size_t n=(size_t)w*h;
    float *lit=malloc(n*sizeof(float));
    double scale=hp_env_int("HP_JLM_LITSCALE",100)/100.0;
    double zc=hp_env_int("HP_JLM_ZCOST",35)/100.0;
    static double lg[1024]; static int lg_init=0;
    if(!lg_init){ lg_init=1; for(int i=0;i<1024;i++)lg[i]=log2(1.0+i); }
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x;
        uint32_t P[4]={px[i],x?px[i-1]:(y?px[i-w]:0),
                       y?px[i-w]:(x?px[i-1]:0),
                       (x&&y)?px[i-w-1]:(y?px[i-w]:0)};
        int V[4][4];
        for(int k=0;k<4;k++){ uint32_t p=P[k];
            int r=p&255,g=(p>>8)&255,b=(p>>16)&255;
            V[k][0]=(p>>24)&255; V[k][1]=g; V[k][2]=r-g; V[k][3]=b-g; }
        double c=0;
        for(int ch=0;ch<4;ch++){
            int r=abs(V[0][ch]-med(V[1][ch],V[2][ch],V[3][ch]));
            c+=r==0?(ch==0?0.02:zc):1.2+lg[r<1023?r:1023];
        }
        if(c>26)c=26;
        lit[i]=(float)(c*scale);
    }
    return lit;
}
static float jlm_dist_cost(int dist,int w,int lastdist){
    if(dist==lastdist&&dist>0) return 1.5f;
    if(jlm_dict_idx(dist)>=0) return 6.5f;
    if(dist==w) return 3.0f;
    int dy=dist/w, dx=dist%w;
    if(dx>w/2){ dx-=w; dy+=1; }
    int zz=dx>=0?2*dx:-2*dx-1;
    float c=4.0f;
    c+=dy?1.6f*(31-__builtin_clz((unsigned)dy))+1.0f:1.0f;
    c+=zz?1.6f*(31-__builtin_clz((unsigned)zz))+1.0f:1.0f;
    return c*hp_env_int("HP_JLM_DISTSCALE",100)/100.0f;
}
#define JLM_HASH(px,i) ((((px[i]*0x9E3779B1u)^(px[i+1]*0x85EBCA6Bu)^ \
    (px[i+2]*0xC2B2AE35u)^(px[i+3]*0x27D4EB2Fu))>>12)&((1<<20)-1))
static int32_t jlm_px_delta(uint32_t a,uint32_t b){
    int32_t pk=0;
    for(int ch=0;ch<4;ch++){
        int d=(int)((a>>(8*ch))&255)-(int)((b>>(8*ch))&255);
        if(d<-127||d>127) return 0; /* not representable: no match
                                       unless exact (d=0 all ch) */
        pk|=(int32_t)(d&255)<<(8*ch);
    }
    return pk;
}
static int jlm_diff_hash(uint32_t*px,size_t i){
    /* uint32-sub signature: cheap, collisions filtered by
       exact per-channel delta extension */
    uint32_t hh=((px[i+1]-px[i])*0x9E3779B1u)^
                ((px[i+2]-px[i+1])*0x85EBCA6Bu)^
                ((px[i+3]-px[i+2])*0xC2B2AE35u);
    return (int)((hh>>12)&((1<<20)-1));
}
/* Build plan into g_jlm_cover/tokdist/toklen + dict.
   Returns token count, or -1 on alloc failure. */
static long jlm_build_plan(uint32_t*px,int w,int h){
    size_t n=(size_t)w*h;
    int minlen=hp_env_int("HP_JLM_MINLEN",4);
    if(minlen<4)minlen=4; if(minlen>64)minlen=64;
    int maxlen=hp_env_int("HP_JLM_MAXLEN",4096);
    int chain=hp_env_int("HP_JLM_CHAIN",hp_tier_env()==0?128:48);
    float flagtok=hp_env_int("HP_JLM_FLAGTOK",400)/100.0f;
    float flaglit=hp_env_int("HP_JLM_FLAGLIT",30)/100.0f;
    float pen=hp_env_int("HP_JLM_PEN",700)/100.0f;
    float *lit;
    if(g_jlm_litbits){
        lit=malloc(n*sizeof(float));
        double sc=hp_env_int("HP_JLM_LITSCALE",100)/100.0;
        for(size_t i2=0;i2<n;i2++)lit[i2]=(float)(g_jlm_litbits[i2]*sc);
    } else lit=jlm_lit_cost(px,w,h);
    int32_t *head=malloc((1<<20)*4),*prev=malloc(n*4);
    int32_t *head2=malloc((1<<20)*4),*prev2=malloc(n*4);
    int use_delta=hp_env_int("HP_JLM_DELTA",1);
    float dpen=hp_env_int("HP_JLM_DPEN",1600)/100.0f;
    float *dp=malloc((n+1)*sizeof(float));
    int32_t *pred=calloc(n+1,4),*pred_dist=calloc(n+1,4);
    int32_t *pred_delta=calloc(n+1,4);
    int32_t *lastd=calloc(n+1,4);
    if(!lit||!head||!prev||!head2||!prev2||!dp||!pred||!pred_dist||
       !pred_delta||!lastd) return -1;
    /* greedy pre-pass for dictionary distances */
    g_jlm_ndict=0;
    if(hp_env_int("HP_JLM_DICT",1)){
        for(int i=0;i<(1<<20);i++)head[i]=-1;
        /* freq via open addressing on dist */
        int fcap=1<<15; int *fkey=calloc(fcap,4),*fcnt=calloc(fcap,4);
        size_t ins=0,i=0;
        while(i<n){
            while(ins<i){ if(ins+3<n){ int hh=JLM_HASH(px,ins);
                prev[ins]=head[hh]; head[hh]=(int32_t)ins; } ins++; }
            int bl=0,bd=0;
            if(i+3<n){ int chn=0;
                for(int32_t j=head[JLM_HASH(px,i)];j>=0&&chn<32;
                    j=prev[j],chn++){
                    if(memcmp(px+i,px+j,16))continue;
                    size_t ml=n-i; if(ml>(size_t)maxlen)ml=maxlen;
                    size_t l=4; while(l<ml&&px[i+l]==px[j+l])l++;
                    if((int)l>bl){ bl=(int)l; bd=(int)(i-j); }
                } }
            if(bl>=minlen){
                int s=(bd*2654435761u>>17)&(fcap-1);
                while(fkey[s]&&fkey[s]!=bd)s=(s+1)&(fcap-1);
                fkey[s]=bd; fcnt[s]++;
                i+=bl;
            } else i++;
        }
        for(int k=0;k<16;k++){
            int best=-1,bc=2; /* need >=3 uses */
            for(int s=0;s<fcap;s++)
                if(fkey[s]&&fcnt[s]>bc){ bc=fcnt[s]; best=fkey[s]; }
            if(best<0)break;
            g_jlm_dict[g_jlm_ndict++]=best;
            int s=(best*2654435761u>>17)&(fcap-1);
            while(fkey[s]!=best)s=(s+1)&(fcap-1);
            fcnt[s]=0;
        }
        free(fkey); free(fcnt);
    }
    /* DP */
    for(int i=0;i<(1<<20);i++)head[i]=head2[i]=-1;
    for(size_t i=0;i<=n;i++)dp[i]=1e30f;
    dp[0]=0;
    size_t ins=0;
    int cand_d[12],cand_l[12]; int32_t cand_delta[12];
    for(size_t i=0;i<n;i++){
        while(ins<i){ if(ins+3<n){ int hh=JLM_HASH(px,ins);
            prev[ins]=head[hh]; head[hh]=(int32_t)ins;
            if(use_delta){ int hh2=jlm_diff_hash(px,ins);
                prev2[ins]=head2[hh2]; head2[hh2]=(int32_t)ins; }
            } ins++; }
        if(dp[i]>=1e29f) continue;
        float litc=dp[i]+lit[i]+flaglit;
        if(litc<dp[i+1]){ dp[i+1]=litc; pred[i+1]=(int32_t)i;
                          pred_dist[i+1]=0; lastd[i+1]=lastd[i]; }
        if(i+3>=n) continue;
        int nc=0,chn=0;
        for(int32_t j=head[JLM_HASH(px,i)];j>=0&&chn<chain;
            j=prev[j],chn++){
            if(memcmp(px+i,px+j,16))continue;
            size_t ml=n-i; if(ml>(size_t)maxlen)ml=maxlen;
            size_t l=4; while(l<ml&&px[i+l]==px[j+l])l++;
            if((int)l<minlen)continue;
            int dist=(int)(i-j);
            float dc=jlm_dist_cost(dist,w,lastd[i]);
            int dom=0;
            for(int k=0;k<nc;k++)
                if(cand_l[k]>=(int)l&&
                   jlm_dist_cost(cand_d[k],w,lastd[i])+
                   (cand_delta[k]?dpen:0)<=dc){dom=1;break;}
            if(dom)continue;
            int m=0;
            for(int k=0;k<nc;k++)
                if(!((int)l>=cand_l[k]&&dc<=
                      jlm_dist_cost(cand_d[k],w,lastd[i])+
                      (cand_delta[k]?dpen:0))){
                    cand_d[m]=cand_d[k]; cand_l[m]=cand_l[k];
                    cand_delta[m]=cand_delta[k]; m++; }
            nc=m;
            if(nc<12){ cand_d[nc]=dist; cand_l[nc]=(int)l;
                       cand_delta[nc]=0; nc++; }
            if((int)l>=maxlen)break;
        }
        if(use_delta){
            int chn=0;
            for(int32_t j=head2[jlm_diff_hash(px,i)];j>=0&&
                chn<chain/2;j=prev2[j],chn++){
                int32_t delta=jlm_px_delta(px[i],px[j]);
                if(!delta) continue; /* exact handled above */
                size_t ml=n-i; if(ml>(size_t)maxlen)ml=maxlen;
                size_t l=1;
                while(l<ml&&jlm_px_delta(px[i+l],px[j+l])==delta)l++;
                if((int)l<minlen)continue;
                int dist=(int)(i-j);
                float dc=jlm_dist_cost(dist,w,lastd[i])+dpen;
                int dom=0;
                for(int k=0;k<nc;k++)
                    if(cand_l[k]>=(int)l&&
                       jlm_dist_cost(cand_d[k],w,lastd[i])+
                       (cand_delta[k]?dpen:0)<=dc){dom=1;break;}
                if(dom)continue;
                int m=0;
                for(int k=0;k<nc;k++)
                    if(!((int)l>=cand_l[k]&&dc<=
                          jlm_dist_cost(cand_d[k],w,lastd[i])+
                          (cand_delta[k]?dpen:0))){
                        cand_d[m]=cand_d[k]; cand_l[m]=cand_l[k];
                        cand_delta[m]=cand_delta[k]; m++; }
                nc=m;
                if(nc<12){ cand_d[nc]=dist; cand_l[nc]=(int)l;
                           cand_delta[nc]=delta; nc++; }
            }
        }
        for(int k=0;k<nc;k++){
            float dc=jlm_dist_cost(cand_d[k],w,lastd[i])+
                     (cand_delta[k]?dpen:0);
            int L=cand_l[k];
            int opts[8]={L,L*3/4,L/2,64,32,16,8,minlen};
            for(int o=0;o<8;o++){
                int l=opts[o];
                if(l<minlen||l>L)continue;
                int dup=0; for(int q=0;q<o;q++)if(opts[q]==l)dup=1;
                if(dup)continue;
                float lc=1.0f+1.6f*(31-__builtin_clz((unsigned)(l-3)));
                float c=dp[i]+flagtok+pen+dc+lc;
                if(c<dp[i+l]){
                    dp[i+l]=c; pred[i+l]=(int32_t)i;
                    pred_dist[i+l]=cand_d[k];
                    pred_delta[i+l]=cand_delta[k];
                    lastd[i+l]=cand_d[k];
                }
            }
        }
    }
    /* backtrack via predecessor arrays */
    free(g_jlm_cover); free(g_jlm_tokdist); free(g_jlm_toklen);
    g_jlm_cover=malloc(n*4); g_jlm_tokdist=calloc(n,4);
    g_jlm_toklen=calloc(n,4);
    free(g_jlm_tokdelta); free(g_jlm_coverdelta);
    g_jlm_tokdelta=calloc(n,4); g_jlm_coverdelta=calloc(n,4);
    for(size_t i=0;i<n;i++)g_jlm_cover[i]=-1;
    long ntok=0,cov=0;
    size_t i=n;
    while(i>0){
        size_t s=(size_t)pred[i];
        if(s>=i) s=i-1; /* safety, should not happen */
        if(pred_dist[i]>0){
            int l=(int)(i-s);
            g_jlm_tokdist[s]=pred_dist[i];
            g_jlm_toklen[s]=l;
            g_jlm_tokdelta[s]=pred_delta[i];
            for(int k=0;k<l;k++){
                g_jlm_cover[s+k]=(int32_t)(s+k-pred_dist[i]);
                g_jlm_coverdelta[s+k]=pred_delta[i];
            }
            ntok++; cov+=l;
        }
        i=s;
    }
    if(getenv("HP_JLM_DUMP")){
        FILE*df=fopen(getenv("HP_JLM_DUMP"),"wb");
        if(df){ fwrite(lit,4,n,df); fwrite(g_jlm_tokdist,4,n,df);
                fwrite(g_jlm_toklen,4,n,df); fclose(df); }
    }
    fprintf(stderr,"jlm plan tok=%ld cov=%.3f ndict=%d dpbytes=%.0f\n",
            ntok,(double)cov/n,g_jlm_ndict,dp[n]/8.0);
    free(lit); free(head); free(prev); free(head2); free(prev2);
    free(dp);
    free(pred); free(pred_dist); free(pred_delta); free(lastd);
    return ntok;
}
static void jlm_free_plan(void){
    free(g_jlm_cover); free(g_jlm_tokdist); free(g_jlm_toklen);
    free(g_jlm_tokdelta); free(g_jlm_coverdelta);
    g_jlm_cover=NULL; g_jlm_tokdist=NULL; g_jlm_toklen=NULL;
    g_jlm_tokdelta=NULL; g_jlm_coverdelta=NULL;
    free(g_jlm_tok.seen); g_jlm_tok.seen=NULL;
    free(g_jlm_tok.seenset); g_jlm_tok.seenset=NULL;
}

'''
rep("/* One pixel-major pass. mode 0=stats, 1=encode, 2=decode,",
    JLM + "/* One pixel-major pass. mode 0=stats, 1=encode, 2=decode,")

# ---- 3. cj_pass: token state reset ----
rep("""    int niter=c->chmajor?4:1;""",
"""    int jlm_on=(g_jlm_trial||g_jlm_decode)&&!c->chmajor;
    if(jlm_on&&(mode==1||mode==2)) jlm_tok_reset();
    int niter=c->chmajor?4:1;""")

# ---- 4. cj_pass: per-pixel copy decision before channel loop ----
rep("""            int prev_res=0;
            int casc_gbv=0;""",
"""            int prev_res=0;
            int casc_gbv=0;
            int jlm_cov=0; int jlm_srcv[4]={0,0,0,0};
            if(!jlm_on&&g_jlm_meter_class&&mode==1)
                jlm_cov=g_jlm_cover&&g_jlm_cover[i]>=0;
            if(jlm_on){
                uint32_t ppw=x>=2?px[i-2]:pw;
                uint32_t pppw=x>=3?px[i-3]:ppw;
                if(mode==1){
                    if(g_jlm_tokdist&&g_jlm_tokdist[i]>0){
                        jlm_enc_flag(enc,1,pw,pn,pnw,ppw,pppw,x);
                        g_jlm_enc_isdelta=g_jlm_tokdelta&&
                            g_jlm_tokdelta[i]!=0;
                        g_jlm_enc_delta=g_jlm_tokdelta?
                            g_jlm_tokdelta[i]:0;
                        g_jlm_meter=&g_jlm_m_tok;
                        jlm_enc_token(enc,g_jlm_tokdist[i],
                                      g_jlm_toklen[i],w);
                        g_jlm_meter=NULL;
                    } else if(!(g_jlm_cover&&g_jlm_cover[i]>=0)){
                        jlm_enc_flag(enc,0,pw,pn,pnw,ppw,pppw,x);
                    }
                    jlm_cov=g_jlm_cover&&g_jlm_cover[i]>=0;
                    if(jlm_cov) cj_xf_fwd(xf,jlm_recon(
                        px[g_jlm_cover[i]],
                        g_jlm_coverdelta?g_jlm_coverdelta[i]:0),
                        jlm_srcv);
                } else if(mode==2){
                    if(g_jlm_tok.remain>0){
                        jlm_cov=1; g_jlm_tok.remain--;
                    } else if(jlm_dec_flag(dec,pw,pn,pnw,ppw,pppw,x)){
                        int dd=0,ll=0;
                        if(jlm_dec_token(dec,w,i,s->n,&dd,&ll))
                            goto casc_fail;
                        g_jlm_tok.dist=dd;
                        g_jlm_tok.remain=ll-1;
                        jlm_cov=1;
                    }
                    if(jlm_cov)
                        cj_xf_fwd(xf,jlm_recon(px[i-g_jlm_tok.dist],
                                               g_jlm_tok.delta),
                                  jlm_srcv);
                } else {
                    jlm_cov=g_jlm_cover&&g_jlm_cover[i]>=0;
                    if(jlm_cov) cj_xf_fwd(xf,jlm_recon(
                        px[g_jlm_cover[i]],
                        g_jlm_coverdelta?g_jlm_coverdelta[i]:0),
                        jlm_srcv);
                }
                if(mode==1||mode==2){
                    jlm_seen_insert(ppw,pw,x);
                    if(g_jlm_fctx>=4&&jlm_cov){
                        int f[16];
                        jlm_flag_feats(pw,pn,pnw,ppw,pppw,x,f);
                    }
                    g_jlm_tok.prev_cov=jlm_cov;
                    g_jlm_tok.since_cov=jlm_cov?0:
                        g_jlm_tok.since_cov+1;
                }
            }""")

# ---- 5. cj_pass: covered channel handling ----
rep("""                int res_coded;
                if(mode==3){""",
"""                int res_coded;
                if(jlm_cov&&jlm_on&&(mode==1||mode==2)){
                    cur[ch]=jlm_srcv[ch];
                    res_coded=(cur[ch]-pred)*sign;
                    /* virtual prob adaptation (no bits) */
                    int pctx=s->assign&&!c->clmode?s->assign[ctx]:ctx;
                    if(s->touched&&!s->touched[pctx]){
                        s->touched[pctx]=1;
                        for(int q=0;q<24;q++)
                            s->probs[(size_t)pctx*24+q]=2048;
                    }
                    uint16_t*P=&s->probs[(size_t)pctx*24];
                    int r=res_coded-off;
                    if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_covlit;
                    if(mult>1){
                        int div=!(r%mult);
                        int q=div?r/mult:r;
                        jlm_sim_residual(P,q>=0?q*2:-q*2-1);
                        jlm_sim_bit(&s->flag_prob[leaf],div);
                    } else
                        jlm_sim_residual(P,r>=0?r*2:-r*2-1);
                    g_jlm_meter=NULL;
                } else if(mode==3){""")

# ---- 6. cj_encode_cfg: build plan, force cfg ----
rep("""    if(cfg.sub<0)cfg.sub=0; if(cfg.sub>5)cfg.sub=0;
    JCState s; memset(&s,0,sizeof(s));
    s.cfg=cfg; s.w=w; s.h=h; s.n=(size_t)w*h;""",
"""    if(cfg.sub<0)cfg.sub=0; if(cfg.sub>5)cfg.sub=0;
    g_jlm_meter_on=getenv("HP_JLM_METER")!=NULL;
    if(g_jlm_meter_on&&!g_jlm_trial&&!g_jlm_litbits){
        g_jlm_meter_class=1;
        if(!g_jlm_cover) jlm_build_plan(px,w,h);
    }
    if(g_jlm_trial){
        cfg.chmajor=0; cfg.casc_key=0;
        g_jlm_fctx=hp_env_int("HP_JLM_FCTX",5);
        if(g_jlm_fctx<0||g_jlm_fctx>5)g_jlm_fctx=5;
        if(!g_jlm_cover){
            if(hp_env_int("HP_JLM_TRUECOST",1)&&!g_esc_on){
                /* metered plain-J pass: exact per-pixel literal
                   bits (virtual adaptation makes them exact in
                   the final stream too) */
                g_jlm_trial=0;
                g_jlm_litbits=calloc((size_t)w*h,8);
                size_t l2=0;
                uint8_t *p2=cj_encode_cfg(px,w,h,mask_dflt,
                                          prevmode_ovr,&l2);
                free(p2);
                g_jlm_trial=1;
                fprintf(stderr,"jlm truecost plain size %zu\\n",l2+9);
            }
            if(jlm_build_plan(px,w,h)<0) g_jlm_trial=0;
            free(g_jlm_litbits); g_jlm_litbits=NULL;
        }
    }
    JCState s; memset(&s,0,sizeof(s));
    s.cfg=cfg; s.w=w; s.h=h; s.n=(size_t)w*h;""")

# ---- 7. blob: dict at tail ----
rep("""    if(s.assign&&clinit_q)blob_raw_len+=(size_t)s.Kc*24;""",
"""    if(s.assign&&clinit_q)blob_raw_len+=(size_t)s.Kc*24;
    if(g_jlm_trial)blob_raw_len+=1+(size_t)g_jlm_ndict*4;""")
rep("""    if(s.assign&&clinit_q){ memcpy(blob_raw+bp,clinit_q,(size_t)s.Kc*24);
                            bp+=(size_t)s.Kc*24; }""",
"""    if(s.assign&&clinit_q){ memcpy(blob_raw+bp,clinit_q,(size_t)s.Kc*24);
                            bp+=(size_t)s.Kc*24; }
    if(g_jlm_trial){
        blob_raw[bp++]=(uint8_t)g_jlm_ndict;
        for(int k=0;k<g_jlm_ndict;k++){
            uint32_t v=(uint32_t)g_jlm_dict[k];
            memcpy(blob_raw+bp,&v,4); bp+=4;
        }
    }""")

# ---- 8. J header bits: out[9] bit6=jlm, out[10] bits3-5=fctx ----
rep("""    out[9]=(uint8_t)(cfg.corr|(cfg.emode<<1)|(cfg.tile<<3)|
                     (cfg.leafpred<<4)|(cfg.tree<<5));
    out[10]=(uint8_t)(cfg.leafmode|(cfg.clmode<<1)|(cfg.chmajor<<2));""",
"""    out[9]=(uint8_t)(cfg.corr|(cfg.emode<<1)|(cfg.tile<<3)|
                     (cfg.leafpred<<4)|(cfg.tree<<5)|
                     (g_jlm_trial?64:0));
    out[10]=(uint8_t)(cfg.leafmode|(cfg.clmode<<1)|(cfg.chmajor<<2)|
                      (g_jlm_trial?(g_jlm_fctx<<3):0));""")

# ---- 9. decode: parse jlm bit + dict ----
rep("""    cfg.leafmode=data[10]&1; cfg.clmode=(data[10]>>1)&1;
    cfg.chmajor=(data[10]>>2)&1;""",
"""    cfg.leafmode=data[10]&1; cfg.clmode=(data[10]>>1)&1;
    cfg.chmajor=(data[10]>>2)&1;
    int jlm_hdr=(data[9]>>6)&1;
    if(jlm_hdr){
        if(cfg.chmajor||cfg.casc_key>0) return -1;
        g_jlm_decode=1; g_jlm_fctx=(data[10]>>3)&7;
        g_jlm_ndict=0;
    }""")
rep("""    free(blob);
    s.nprob_ctx=(s.assign&&!cfg.clmode)?Kc:nctx;""",
"""    if(jlm_hdr){
        if(bp>=blob_raw_len){ free(blob); return -1; }
        g_jlm_ndict=blob[bp++];
        if(g_jlm_ndict>16||bp+(size_t)g_jlm_ndict*4>blob_raw_len){
            free(blob); return -1; }
        for(int k=0;k<g_jlm_ndict;k++){
            uint32_t v; memcpy(&v,blob+bp,4); bp+=4;
            if(v<1||v>(uint32_t)s.n){ free(blob); return -1; }
            g_jlm_dict[k]=(int)v;
        }
    }
    free(blob);
    s.nprob_ctx=(s.assign&&!cfg.clmode)?Kc:nctx;""")
# clinit parse must advance bp for dict tail (was not advanced)
rep("""            clinit_q=malloc((size_t)Kc*24);
            memcpy(clinit_q,blob+bp,(size_t)Kc*24);""",
"""            clinit_q=malloc((size_t)Kc*24);
            memcpy(clinit_q,blob+bp,(size_t)Kc*24);
            bp+=(size_t)Kc*24;""")
# decode cleanup: reset g_jlm_decode at cj_decode_casc return
rep("""    free(clinit_q); free(s.rct); free(s.tmodes); free(s.tnodes);
    free(s.leaf_modes); free(s.leaf_off); free(s.leaf_mult);
    free(s.assign); free(s.probs); free(s.touched); free(s.flag_prob);
    cj_planes_free(&s);
    return rc;
}""",
"""    free(clinit_q); free(s.rct); free(s.tmodes); free(s.tnodes);
    free(s.leaf_modes); free(s.leaf_off); free(s.leaf_mult);
    free(s.assign); free(s.probs); free(s.touched); free(s.flag_prob);
    cj_planes_free(&s);
    if(jlm_hdr){ g_jlm_decode=0;
        free(g_jlm_tok.seen); g_jlm_tok.seen=NULL;
        free(g_jlm_tok.seenset); g_jlm_tok.seenset=NULL; }
    return rc;
}""")

# ---- 10. --only-jlm ----
rep("""        if(only_cjxl){""",
"""        if(getenv("HP_ONLY_JLM")){
            int ci=hp_env_int("HP_JLM_CI",1);
            g_jlm_trial=1;
            size_t len=0;
            uint8_t *p=cj_encode_cfg(px,w,h,63,ci,&len);
            g_jlm_trial=0; jlm_free_plan();
            if(!p){ fprintf(stderr,"only-jlm failed\\n"); return 2; }
            uint8_t *out=malloc(len+2); out[0]=1; out[1]=(uint8_t)ci;
            memcpy(out+2,p,len); free(p);
            uint8_t hdr[9]={'H','P','6',24,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(out,1,len+2,stdout);
            fprintf(stderr,"only-jlm ci%d size %zu\\n",ci,len+11);
            return 0;
        }
        if(only_cjxl){""")

# ---- 11. tournament candidate after escmix block ----
rep("""            int ca0=const_alpha(px,n);""",
"""            if(jlm_enabled()&&g_tier!=2){
                /* work-jlm hdr24: long-match inside Mode J.
                   Gate: literal-heavy enough, J host plausibly
                   near cur_best (winner/host-len/scout), size cap.
                   HP_JLM_FORCE bypasses gate (isolation). */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int winner=cand&&cand_len<best_len?cand_hdr3:-1;
                int go=0;
                if(getenv("HP_JLM_FORCE")) go=1;
                else if(cur_best*64>n&&cur_best<=2*n&&n<=8000000){
                    /* measured jlm gain over plain J ~0.4% on
                       target; host must be near cur to win.
                       Scout path only for >=1MP (fast flat-art:
                       no J trial, scout over-reads 1.65x) */
                    if(winner==10) go=1;
                    else if(g_host_len[10]&&
                            g_host_len[10]<=cur_best*101/100) go=1;
                    else if(!g_host_len[10]&&n>=1000000){
                        double est=cj_scout_est_bytes(px,w,h);
                        go=est<cur_best*1.75;
                        fprintf(stderr,"cand jlm scout est=%.0f "
                                "cur=%zu go=%d\\n",est,cur_best+9,go);
                    }
                }
                fprintf(stderr,"cand jlm gate cur=%zu winner=%d go=%d\\n",
                        cur_best+9,winner,go);
                if(go){
                    int ncis=g_tier==0?2:1;
                    for(int t=0;t<ncis;t++){
                        int ci=g_tier==0?(t==0?1:0)
                            :hp_env_int("HP_JLM_CI",1);
                        g_jlm_trial=1;
                        size_t len=0;
                        uint8_t *p=cj_encode_cfg(px,w,h,63,ci,&len);
                        g_jlm_trial=0;
                        fprintf(stderr,"cand jlm ci%d size=%zu\\n",
                                ci,p?len+11:0);
                        hp_prof("cand-jlm");
                        if(p&&(!cand||len+2<cand_len)){
                            uint8_t *wp=malloc(len+2);
                            wp[0]=1; wp[1]=(uint8_t)ci;
                            memcpy(wp+2,p,len); free(p); free(cand);
                            cand=wp; cand_len=len+2; cand_hdr3=24;
                            cand_hdr8=1; cand_name="jlm";
                        } else free(p);
                        if(t==0&&g_tier==0&&
                           cand&&cand_hdr3==24) break;
                    }
                    jlm_free_plan();
                }
            }
            int ca0=const_alpha(px,n);""")

# ---- 12. decode hdr24 ----
rep("""        if(hdr[3]==21){ /* context mixing in G (work-mixg) */""",
"""        if(hdr[3]==24){ /* long-match in Mode J (work-jlm) */
            if(len<2||data[0]!=1){
                fprintf(stderr,"jlm decode failed\\n"); return 1; }
            if(cj_decode(data+2,len-2,px,w,h)){
                fprintf(stderr,"jlm decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==21){ /* context mixing in G (work-mixg) */""")


# ---- 13. bit meter (HP_JLM_METER, encoder-only diagnostics) ----
rep("""                        } else if(mult>1){
                            int div=!(r%mult);
                            int q=div?r/mult:r;
                            enc_residualD2(enc,P,q>=0?q*2:-q*2-1);
                            enc_bit(enc,&s->flag_prob[leaf],div);
                        } else
                            enc_residualD2(enc,P,r>=0?r*2:-r*2-1);""",
"""                        } else if(mult>1){
                            int div=!(r%mult);
                            int q=div?r/mult:r;
                            if(g_jlm_litbits)
                                g_jlm_meter=&g_jlm_litbits[i];
                            else if(g_jlm_meter_on)
                                g_jlm_meter=jlm_cov?&g_jlm_m_covlit
                                                   :&g_jlm_m_lit;
                            enc_residualD2(enc,P,q>=0?q*2:-q*2-1);
                            enc_bit(enc,&s->flag_prob[leaf],div);
                            g_jlm_meter=NULL;
                        } else {
                            if(g_jlm_litbits)
                                g_jlm_meter=&g_jlm_litbits[i];
                            else if(g_jlm_meter_on)
                                g_jlm_meter=jlm_cov?&g_jlm_m_covlit
                                                   :&g_jlm_m_lit;
                            enc_residualD2(enc,P,r>=0?r*2:-r*2-1);
                            g_jlm_meter=NULL;
                        }""")
rep("""        cj_modes_enc(&s,&enc,mp); }""",
"""        if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_tile;
        cj_modes_enc(&s,&enc,mp); g_jlm_meter=NULL; }""")
rep('    fprintf(stderr,"cjxl mask=%d',
    '    if(g_jlm_meter_on)\n'
    '        fprintf(stderr,"jlm meter flag=%.0f tok=%.0f lit=%.0f "\n'
    '                "covlit=%.0f tile=%.0f bytes\\n",\n'
    '                g_jlm_m_flag/8,g_jlm_m_tok/8,g_jlm_m_lit/8,\n'
    '                g_jlm_m_covlit/8,g_jlm_m_tile/8);\n'
    '    fprintf(stderr,"cjxl mask=%d')



# ---- 14. delta token: no early return before delta values ----
rep("""        enc_bit(enc,&g_jlm_tok.p_rep,rep);
        if(rep) return;""",
"""        enc_bit(enc,&g_jlm_tok.p_rep,rep);
        if(rep) goto jlm_delta_out;""")
rep("""            g_jlm_tok.lastdist=dist; return;""",
"""            goto jlm_delta_out;""")
rep("""    g_jlm_tok.lastdist=dist;
    if(g_jlm_enc_isdelta){""",
"""jlm_delta_out:
    g_jlm_tok.lastdist=dist;
    if(g_jlm_enc_isdelta){""")

out = os.path.join(BASE, "holopress6.c")
tmp = out + ".tmp"
open(tmp, "w").write(src)
os.replace(tmp, out)
print("patched holopress6.c", len(src))
