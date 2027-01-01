#!/usr/bin/env python3
"""work-jlm2: JLM flag-cost reduction (candidate, HP_JLM2=1).

Applied after the merge8 chain (patch_kodak3/holes/pixbit/jlm/
merge8). Plain and HP_MERGE8=1 encode stay byte-identical to
merge8: every change below is inert unless HP_JLM2=1 (or an
explicit HP_JLM_FCTX=6/7), which selects a new flag format in
the existing hdr24 payload. Format selector is the existing
3-bit fctx field in J header out[10] bits3-5 (values 6/7 were
unused); elide depth 3 uses out[10] bit6 (was unused). Ship
decoder with encoder (hdr[8]=1 guard as hdr24).

- fctx6: richer flag model. 48 binary features (prev-covered,
  exact seen-2/3-gram, neighbor equality, edge buckets, since-
  covered hazard buckets = stretch state, last-token len/dist
  class, alpha change, run/texture) -> integer logistic-style
  mixer, blended with an adaptive table context (prev_cov x
  seen3 x seen2 x equality pattern x since bucket x edge
  bucket). Token header v2: exact-only (no delta bit; delta
  plan forced off, it was merge8 kill), distance first, then
  length exp-coded with probs by distance class x last-len
  bucket. Clean-room integer, decoder-reproducible.
- fctx7: fctx6 + deterministic flag elision. DP candidates are
  restricted to matches whose k pixels before the source equal
  the k pixels before the token start (k=2 default, k=3 with
  HP_JLM2_ELIDE=3). Then a token can only start where the
  decoder-known suffix k-gram has been seen before; where it
  has not, no token is possible and the flag bit is elided
  entirely (decoder forces literal). Coverage cost is bounded:
  a match shifted by k pixels always satisfies the restriction.
- DP defaults under HP_JLM2 retuned by measured sweep
  (PEN/FLAGLIT/FLAGTOK, see RESULTS.md); env knobs still win.
- Meter split (HP_JLM_METER, encoder-only, byte-inert): flag
  bits by bit value, token len vs dist bits, flag/elide counts,
  seen-gram rates.
Asserted, atomic."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(fname, pairs):
    p = os.path.join(BASE, fname)
    s = open(p).read()
    for old, new in pairs:
        assert s.count(old) == 1, (fname, s.count(old), old[:120])
        s = s.replace(old, new)
    open(p + ".tmp", "w").write(s)
    os.replace(p + ".tmp", p)
    print("patched", fname, len(pairs), "hunks")

patch("holopress6.c", [
# ---- globals: elide depth + meter split ----
("""static int g_jlm_fctx=1;           /* flag ctx mode (in J hdr) */""",
 """static int g_jlm_fctx=1;           /* flag ctx mode (in J hdr) */
static int g_jlm_elide=0;          /* jlm2 fctx7: elide depth 2/3 */"""),
("""static double g_jlm_m_flag,g_jlm_m_tok,g_jlm_m_lit,g_jlm_m_covlit,
              g_jlm_m_tile;""",
 """static double g_jlm_m_flag,g_jlm_m_tok,g_jlm_m_lit,g_jlm_m_covlit,
              g_jlm_m_tile;
static double g_jlm_m_flag0,g_jlm_m_flag1,g_jlm_m_toklen,
              g_jlm_m_tokdist;
static long g_jlm_n_flag0,g_jlm_n_flag1,g_jlm_n_elide,
            g_jlm_n_seen2,g_jlm_n_seen3,g_jlm_n_feats;"""),
# ---- JlmTok state: mixer2 + table + token v2 probs ----
("""typedef struct {
    uint16_t flagp[256], lenp[24], dyp[24], dxp[24];
    uint32_t *seenset; int since_cov; int32_t mix_w[16];""",
 """typedef struct {
    uint16_t flagp[2048], lenp[24], dyp[24], dxp[24];
    uint16_t lenp2[8][24], p_rep2[2];
    int32_t mix2_w[48]; int lastlen;
    uint32_t *seenset; int since_cov; int32_t mix_w[16];"""),
("""    memset(&g_jlm_tok,0,sizeof(g_jlm_tok));
    for(int i=0;i<256;i++)g_jlm_tok.flagp[i]=2048;""",
 """    memset(&g_jlm_tok,0,sizeof(g_jlm_tok));
    { int ti=g_jlm_fctx>=6?40:2048; /* table init near token base rate */
      for(int i=0;i<2048;i++)g_jlm_tok.flagp[i]=(uint16_t)ti; }
    for(int i=0;i<8;i++)for(int j=0;j<24;j++)
        g_jlm_tok.lenp2[i][j]=2048;
    g_jlm_tok.p_rep2[0]=g_jlm_tok.p_rep2[1]=2048;
    g_jlm_tok.lastlen=0;
    { static const int32_t w2[48]={
        -2100,700,250,450,0,0,0,-100,300,-400,0,0,0,0,200,-100,
        0,0,0,-100,0,0,0,0,0,0,0,0,0,0,0,0,
        0,0,0,0,0,0,0,-300,0,0,0,0,0,0,0,0};
      memcpy(g_jlm_tok.mix2_w,w2,sizeof(w2)); }
    if(g_jlm_meter_on){
        g_jlm_m_flag=g_jlm_m_flag0=g_jlm_m_flag1=0;
        g_jlm_m_tok=g_jlm_m_toklen=g_jlm_m_tokdist=0;
        g_jlm_n_flag0=g_jlm_n_flag1=g_jlm_n_elide=0;
        g_jlm_n_seen2=g_jlm_n_seen3=g_jlm_n_feats=0;
    }"""),
# ---- feats: seen-rate counting (meter only) ----
("""    f[13]=ed==0; f[14]=seen3&&pw!=pn; f[15]=g_jlm_tok.since_cov<=8;
}""",
 """    f[13]=ed==0; f[14]=seen3&&pw!=pn; f[15]=g_jlm_tok.since_cov<=8;
    if(g_jlm_meter_on){ g_jlm_n_feats++;
        g_jlm_n_seen2+=seen2; g_jlm_n_seen3+=seen3; }
}
/* jlm2 fctx>=6 features; also inserts seen grams exactly once
   per pixel (same call sites as jlm_flag_feats). Returns table
   ctx via *ctx_out, seen flags via seen_out[2]. */
static void jlm_flag_feats2(uint32_t pw,uint32_t pn,uint32_t pnw,
                            uint32_t pne,uint32_t ppw,uint32_t pppw,
                            int x,int f[48],int*ctx_out,
                            int seen_out[2]){
    int seen2=0,seen3=0;
    if(g_jlm_tok.seenset){
        if(x>=2)seen2=jlm_seenset_query(
            jlm_gram_hash(ppw,pw,0,2),1);
        if(x>=3)seen3=jlm_seenset_query(
            jlm_gram_hash(pppw,ppw,pw,3),1);
    }
    int ed=0,edw=0;
    for(int ch=0;ch<4;ch++){
        ed+=abs((int)((pw>>(8*ch))&255)-(int)((pn>>(8*ch))&255));
        edw+=abs((int)((pw>>(8*ch))&255)-(int)((ppw>>(8*ch))&255));
    }
    int sc=g_jlm_tok.since_cov;
    memset(f,0,48*sizeof(int));
    f[0]=1; f[1]=g_jlm_tok.prev_cov; f[2]=seen2; f[3]=seen3;
    f[4]=pw==pn; f[5]=pn==pnw; f[6]=pw==pnw; f[7]=pw!=ppw;
    f[8]=sc<=2; f[9]=sc>32; f[10]=x==0; f[11]=ed>64;
    f[12]=(pw==pn&&pn==pnw); f[13]=ed==0;
    f[14]=seen3&&pw!=pn; f[15]=sc<=8;
    f[16]=seen2&&!seen3; f[17]=pw==ppw; f[18]=pn==pne;
    f[19]=ed>=1&&ed<=8; f[20]=ed>8&&ed<=32;
    f[21]=ed>32&&ed<=64; f[22]=pw!=ppw&&ppw!=pppw;
    f[23]=(pw>>24)!=255; f[24]=(pw>>24)!=(pn>>24);
    f[25]=sc==1; f[26]=sc==2; f[27]=sc>=3&&sc<=4;
    f[28]=sc>=5&&sc<=8; f[29]=sc>=9&&sc<=16;
    f[30]=sc>=17&&sc<=32; f[31]=sc>=33&&sc<=64; f[32]=sc>64;
    f[33]=g_jlm_tok.lastdist>0&&g_jlm_tok.lastlen>=32;
    f[34]=g_jlm_tok.lastdist>0&&g_jlm_tok.lastlen<8;
    f[35]=x<4; f[36]=pw==pn&&pw!=ppw;
    f[37]=seen3&&g_jlm_tok.prev_cov; f[38]=!seen2;
    f[39]=edw>64; f[40]=edw>=1&&edw<=8; f[41]=pn==ppw;
    f[42]=sc>8&&seen3; f[43]=g_jlm_tok.prev_cov&&pw==pn;
    f[44]=seen2&&sc<=2; f[45]=!seen2&&sc>8;
    f[46]=pw==pn&&pn==pne; f[47]=ed==0&&edw==0;
    int eq=f[4]*4+f[5]*2+f[6];
    int sb=sc==0?0:sc==1?1:sc==2?2:sc<=4?3:sc<=8?4:sc<=16?5:
           sc<=32?6:7;
    int eb=ed==0?0:ed<=8?1:ed<=64?2:3;
    *ctx_out=((((g_jlm_tok.prev_cov*2+seen3)*2+seen2)*8+eq)*8+sb)*4+eb;
    seen_out[0]=seen2; seen_out[1]=seen3;
    if(g_jlm_meter_on){ g_jlm_n_feats++;
        g_jlm_n_seen2+=seen2; g_jlm_n_seen3+=seen3; }
}
static uint16_t jlm_mix2_prob(int f[48],int ctx){
    int score=0;
    for(int k=0;k<48;k++) if(f[k])score+=g_jlm_tok.mix2_w[k];
    int p=2048+score;
    if(p<8)p=8; if(p>4088)p=4088;
    int pt=g_jlm_tok.flagp[ctx];
    p+=((pt-p)>>2);
    if(p<8)p=8; if(p>4088)p=4088;
    return (uint16_t)p;
}
static void jlm_mix2_update(int f[48],int ctx,int bit,uint16_t p){
    int err=(bit<<12)-(int)p;
    for(int k=0;k<48;k++) if(f[k])
        g_jlm_tok.mix2_w[k]+=(err>>6);
    int pt=g_jlm_tok.flagp[ctx];
    pt+=(((bit<<12)-pt)>>5);
    if(pt<8)pt=8; if(pt>4088)pt=4088;
    g_jlm_tok.flagp[ctx]=(uint16_t)pt;
}"""),
])

patch("holopress6.c", [
# ---- enc/dec flag rewritten: pne param, fctx>=6, elision, meter split ----
('''static void jlm_enc_flag(Enc*enc,int bit,uint32_t pw,uint32_t pn,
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
}''',
 '''static void jlm_enc_flag(Enc*enc,int bit,uint32_t pw,uint32_t pn,
                         uint32_t pnw,uint32_t pne,uint32_t ppw,
                         uint32_t pppw,int x){
    if(g_jlm_meter_on){
        if(bit)g_jlm_n_flag1++; else g_jlm_n_flag0++; }
    if(g_jlm_fctx>=6){
        int f[48],ctx,seen[2];
        jlm_flag_feats2(pw,pn,pnw,pne,ppw,pppw,x,f,&ctx,seen);
        if(g_jlm_elide&&!seen[g_jlm_elide-2]){
            /* no possible token (DP restriction): flag elided.
               bit must be 0; counted for meter verification. */
            if(g_jlm_meter_on)g_jlm_n_elide++;
            return;
        }
        uint16_t p=jlm_mix2_prob(f,ctx);
        if(g_jlm_meter_on)
            g_jlm_meter=bit?&g_jlm_m_flag1:&g_jlm_m_flag0;
        enc_bit(enc,&p,bit);
        g_jlm_meter=NULL;
        jlm_mix2_update(f,ctx,bit,p);
        return;
    }
    if(g_jlm_fctx>=4){
        int f[16]; jlm_flag_feats(pw,pn,pnw,ppw,pppw,x,f);
        if(g_jlm_fctx==4){
            if(g_jlm_meter_on)
                g_jlm_meter=bit?&g_jlm_m_flag1:&g_jlm_m_flag0;
            enc_bit(enc,&g_jlm_tok.flagp[jlm_flag_ctx4(f)],bit);
            g_jlm_meter=NULL;
        } else {
            uint16_t p=jlm_mix_prob(f);
            if(g_jlm_meter_on)
                g_jlm_meter=bit?&g_jlm_m_flag1:&g_jlm_m_flag0;
            enc_bit(enc,&p,bit);
            g_jlm_meter=NULL;
            jlm_mix_update(f,bit,p);
        }
    } else {
        if(g_jlm_meter_on)
            g_jlm_meter=bit?&g_jlm_m_flag1:&g_jlm_m_flag0;
        enc_bit(enc,&g_jlm_tok.flagp[
            jlm_flag_ctx(pw,pn,pnw,ppw,x)],bit);
        g_jlm_meter=NULL;
    }
}
static int jlm_dec_flag(Dec*dec,uint32_t pw,uint32_t pn,
                        uint32_t pnw,uint32_t pne,uint32_t ppw,
                        uint32_t pppw,int x){
    if(g_jlm_fctx>=6){
        int f[48],ctx,seen[2];
        jlm_flag_feats2(pw,pn,pnw,pne,ppw,pppw,x,f,&ctx,seen);
        if(g_jlm_elide&&!seen[g_jlm_elide-2]) return 0;
        uint16_t p=jlm_mix2_prob(f,ctx);
        int bit=dec_bit(dec,&p);
        jlm_mix2_update(f,ctx,bit,p);
        return bit;
    }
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
}'''),
# call sites gain pne
("jlm_enc_flag(enc,1,pw,pn,pnw,ppw,pppw,x);",
 "jlm_enc_flag(enc,1,pw,pn,pnw,pne,ppw,pppw,x);"),
("jlm_enc_flag(enc,0,pw,pn,pnw,ppw,pppw,x);",
 "jlm_enc_flag(enc,0,pw,pn,pnw,pne,ppw,pppw,x);"),
("} else if(jlm_dec_flag(dec,pw,pn,pnw,ppw,pppw,x)){",
 "} else if(jlm_dec_flag(dec,pw,pn,pnw,pne,ppw,pppw,x)){"),
# covered-pixel seen-gram insertion uses feats2 for fctx>=6
('''                    if(g_jlm_fctx>=4&&jlm_cov){
                        int f[16];
                        jlm_flag_feats(pw,pn,pnw,ppw,pppw,x,f);
                    }''',
 '''                    if(g_jlm_fctx>=6&&jlm_cov){
                        int f[48],ctx,seen[2];
                        jlm_flag_feats2(pw,pn,pnw,pne,ppw,pppw,x,f,
                                        &ctx,seen);
                    } else if(g_jlm_fctx>=4&&jlm_cov){
                        int f[16];
                        jlm_flag_feats(pw,pn,pnw,ppw,pppw,x,f);
                    }'''),
# ---- token header v2 (fctx>=6): dist first, len by class ----
('''static int32_t g_jlm_enc_delta=0; static int g_jlm_enc_isdelta=0;
static void jlm_enc_token(Enc*enc,int dist,int len,int w){
    enc_exp(enc,g_jlm_tok.lenp,len-3);''',
 '''static int32_t g_jlm_enc_delta=0; static int g_jlm_enc_isdelta=0;
/* jlm2 token v2: exact-only (no delta bit), distance first
   (rep/dict/vert/general as before), then length exp-coded
   with probs by distance class x last-len bucket. */
static void jlm_enc_token2(Enc*enc,int dist,int len,int w){
    int cls=-1;
    if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_tokdist;
    if(g_jlm_tok.lastdist>0){
        enc_bit(enc,&g_jlm_tok.p_rep2[g_jlm_tok.lastdist==w],
                dist==g_jlm_tok.lastdist);
        if(dist==g_jlm_tok.lastdist)cls=0;
    }
    if(cls<0){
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
                cls=1;
            }
        }
    }
    if(cls<0){
        enc_bit(enc,&g_jlm_tok.p_vert,dist==w);
        if(dist==w)cls=2;
    }
    if(cls<0){
            int dy=dist/w, dx=dist%w;
            if(dx>w/2){ dx-=w; dy+=1; }
            enc_exp(enc,g_jlm_tok.dyp,dy+1);
            int zz=dx>=0?2*dx:-2*dx-1;
        enc_exp(enc,g_jlm_tok.dxp,zz+1);
        cls=3;
    }
    if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_toklen;
    (void)cls; /* len by dist class measured worse, single lenp */
    enc_exp(enc,g_jlm_tok.lenp,len-3);
    g_jlm_meter=NULL;
    g_jlm_tok.lastdist=dist; g_jlm_tok.lastlen=len;
}
static int jlm_dec_token2(Dec*dec,int w,size_t i,size_t n,
                          int*dist_out,int*len_out){
    int dist,cls;
    if(g_jlm_tok.lastdist>0&&
       dec_bit(dec,&g_jlm_tok.p_rep2[g_jlm_tok.lastdist==w])){
        dist=g_jlm_tok.lastdist; cls=0;
    } else if(g_jlm_ndict>0&&dec_bit(dec,&g_jlm_tok.p_dict)){
        int node=0,di=0;
        for(int b=3;b>=0;b--){
            int bit=dec_bit(dec,&g_jlm_tok.dictp[node]);
            di=(di<<1)|bit; node=node*2+1+bit;
        }
        if(di>=g_jlm_ndict) return -1;
        dist=g_jlm_dict[di]; cls=1;
    } else if(dec_bit(dec,&g_jlm_tok.p_vert)){
        dist=w; cls=2;
    } else {
        int dy=dec_exp(dec,g_jlm_tok.dyp)-1;
        int zz=dec_exp(dec,g_jlm_tok.dxp)-1;
        if(dy<0||dy>100000||zz<0||zz>200000) return -1;
        int dx=(zz&1)?-((zz+1)/2):zz/2;
        dist=dy*w+dx; cls=3;
    }
    if(dist<1||(size_t)dist>i) return -1;
    (void)cls;
    int len=dec_exp(dec,g_jlm_tok.lenp)+3;
    if(len<4||(size_t)len>n-i) return -1;
    g_jlm_tok.lastdist=dist; g_jlm_tok.lastlen=len;
    g_jlm_tok.delta=0;
    *dist_out=dist; *len_out=len;
    return 0;
}
static void jlm_enc_token(Enc*enc,int dist,int len,int w){
    if(g_jlm_fctx>=6){ jlm_enc_token2(enc,dist,len,w); return; }
    if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_toklen;
    enc_exp(enc,g_jlm_tok.lenp,len-3);
    if(g_jlm_meter_on)g_jlm_meter=&g_jlm_m_tokdist;'''),
# old token: lastlen tracking + meter restore at delta_out
('''jlm_delta_out:
    g_jlm_tok.lastdist=dist;''',
 '''jlm_delta_out:
    g_jlm_tok.lastdist=dist; g_jlm_tok.lastlen=len;
    g_jlm_meter=NULL;'''),
('''static int jlm_dec_token(Dec*dec,int w,size_t i,size_t n,
                         int*dist_out,int*len_out){
    int len=dec_exp(dec,g_jlm_tok.lenp)+3;''',
 '''static int jlm_dec_token(Dec*dec,int w,size_t i,size_t n,
                         int*dist_out,int*len_out){
    if(g_jlm_fctx>=6)
        return jlm_dec_token2(dec,w,i,n,dist_out,len_out);
    int len=dec_exp(dec,g_jlm_tok.lenp)+3;'''),
('''    g_jlm_tok.lastdist=dist;
    g_jlm_tok.delta=0;''',
 '''    g_jlm_tok.lastdist=dist; g_jlm_tok.lastlen=len;
    g_jlm_tok.delta=0;'''),
])
print("stage2 ok")

patch("holopress6.c", [
# ---- DP: jlm2 defaults, delta forced off fctx>=6, elide filter ----
('''    float flagtok=hp_env_int("HP_JLM_FLAGTOK",400)/100.0f;
    float flaglit=hp_env_int("HP_JLM_FLAGLIT",30)/100.0f;
    float pen=hp_env_int("HP_JLM_PEN",700)/100.0f;''',
 '''    int jlm2=hp_env_int("HP_JLM2",0);
    float flagtok=hp_env_int("HP_JLM_FLAGTOK",jlm2?400:400)/100.0f;
    float flaglit=hp_env_int("HP_JLM_FLAGLIT",jlm2?0:30)/100.0f;
    float pen=hp_env_int("HP_JLM_PEN",jlm2?350:700)/100.0f;'''),
('''    int use_delta=hp_env_int("HP_JLM_DELTA",0); /* merge8: exact-only default */''',
 '''    int use_delta=hp_env_int("HP_JLM_DELTA",0); /* merge8: exact-only default */
    if(g_jlm_fctx>=6)use_delta=0; /* jlm2 token v2 is exact-only */'''),
# greedy dict pass: elide restriction
('''                for(int32_t j=head[JLM_HASH(px,i)];j>=0&&chn<32;
                    j=prev[j],chn++){
                    if(memcmp(px+i,px+j,16))continue;''',
 '''                for(int32_t j=head[JLM_HASH(px,i)];j>=0&&chn<32;
                    j=prev[j],chn++){
                    if(memcmp(px+i,px+j,16))continue;
                    if(g_jlm_elide&&(j<g_jlm_elide||
                       (int)(i%(size_t)w)<g_jlm_elide||
                       memcmp(px+j-g_jlm_elide,px+i-g_jlm_elide,
                              g_jlm_elide*4)))continue;'''),
# DP exact candidates: elide restriction
('''        for(int32_t j=head[JLM_HASH(px,i)];j>=0&&chn<chain;
            j=prev[j],chn++){
            if(memcmp(px+i,px+j,16))continue;''',
 '''        for(int32_t j=head[JLM_HASH(px,i)];j>=0&&chn<chain;
            j=prev[j],chn++){
            if(memcmp(px+i,px+j,16))continue;
            if(g_jlm_elide&&(j<g_jlm_elide||
               (int)(i%(size_t)w)<g_jlm_elide||
               memcmp(px+j-g_jlm_elide,px+i-g_jlm_elide,
                      g_jlm_elide*4)))continue;'''),
# DP delta candidates: same restriction (delta off in v2, kept safe)
('''                int32_t delta=jlm_px_delta(px[i],px[j]);
                if(!delta) continue; /* exact handled above */''',
 '''                int32_t delta=jlm_px_delta(px[i],px[j]);
                if(!delta) continue; /* exact handled above */
                if(g_jlm_elide&&(j<g_jlm_elide||
                   (int)(i%(size_t)w)<g_jlm_elide||
                   memcmp(px+j-g_jlm_elide,px+i-g_jlm_elide,
                          g_jlm_elide*4)))continue;'''),
# ---- cfg selection: HP_JLM2 -> fctx6/7 + elide depth ----
('''        cfg.chmajor=0; cfg.casc_key=0;
        g_jlm_fctx=hp_env_int("HP_JLM_FCTX",5);
        if(g_jlm_fctx<0||g_jlm_fctx>5)g_jlm_fctx=5;''',
 '''        cfg.chmajor=0; cfg.casc_key=0;
        if(getenv("HP_JLM_FCTX"))
            g_jlm_fctx=hp_env_int("HP_JLM_FCTX",5);
        else if(hp_env_int("HP_JLM2",0))
            g_jlm_fctx=hp_env_int("HP_JLM2_CFG",6);
        else g_jlm_fctx=5;
        if(g_jlm_fctx<0||g_jlm_fctx>7)g_jlm_fctx=5;
        g_jlm_elide=0;
        if(g_jlm_fctx==7){
            g_jlm_elide=hp_env_int("HP_JLM2_ELIDE",2);
            if(g_jlm_elide<2)g_jlm_elide=2;
            if(g_jlm_elide>3)g_jlm_elide=3;
        }'''),
# header out[10] bit6 = elide3
('''    out[10]=(uint8_t)(cfg.leafmode|(cfg.clmode<<1)|(cfg.chmajor<<2)|
                      (g_jlm_trial?(g_jlm_fctx<<3):0));''',
 '''    out[10]=(uint8_t)(cfg.leafmode|(cfg.clmode<<1)|(cfg.chmajor<<2)|
                      (g_jlm_trial?(g_jlm_fctx<<3):0)|
                      (g_jlm_trial&&g_jlm_elide==3?64:0));'''),
# meter print: flag total from split + extra line
('''    if(g_jlm_meter_on)
        fprintf(stderr,"jlm meter flag=%.0f tok=%.0f lit=%.0f "
                "covlit=%.0f tile=%.0f bytes\\n",
                g_jlm_m_flag/8,g_jlm_m_tok/8,g_jlm_m_lit/8,
                g_jlm_m_covlit/8,g_jlm_m_tile/8);''',
 '''    if(g_jlm_meter_on){
        fprintf(stderr,"jlm meter flag=%.0f tok=%.0f lit=%.0f "
                "covlit=%.0f tile=%.0f bytes\\n",
                (g_jlm_m_flag0+g_jlm_m_flag1)/8,
                (g_jlm_m_toklen+g_jlm_m_tokdist)/8,g_jlm_m_lit/8,
                g_jlm_m_covlit/8,g_jlm_m_tile/8);
        fprintf(stderr,"jlm meter2 flag0=%.0f flag1=%.0f "
                "toklen=%.0f tokdist=%.0f nflag0=%ld nflag1=%ld "
                "nelide=%ld seen2=%.3f seen3=%.3f fctx=%d "
                "elide=%d bytes\\n",
                g_jlm_m_flag0/8,g_jlm_m_flag1/8,g_jlm_m_toklen/8,
                g_jlm_m_tokdist/8,g_jlm_n_flag0,g_jlm_n_flag1,
                g_jlm_n_elide,
                g_jlm_n_feats?(double)g_jlm_n_seen2/g_jlm_n_feats:0,
                g_jlm_n_feats?(double)g_jlm_n_seen3/g_jlm_n_feats:0,
                g_jlm_fctx,g_jlm_elide);
    }'''),
# ---- decode: elide depth from header ----
('''        g_jlm_decode=1; g_jlm_fctx=(data[10]>>3)&7;
        g_jlm_ndict=0;''',
 '''        g_jlm_decode=1; g_jlm_fctx=(data[10]>>3)&7;
        g_jlm_elide=g_jlm_fctx==7?((data[10]>>6)&1?3:2):0;
        g_jlm_ndict=0;'''),
])
print("jlm2 patch ok")

patch("holopress6.c", [
# ---- elide-aware match hash: context+4gram, so the hash chain
# is not starved by the context filter (elide2 tok 4936->2320
# with plain 4gram hash, measured). Encoder-only. ----
('''#define JLM_HASH(px,i) ((((px[i]*0x9E3779B1u)^(px[i+1]*0x85EBCA6Bu)^ \\
    (px[i+2]*0xC2B2AE35u)^(px[i+3]*0x27D4EB2Fu))>>12)&((1<<20)-1))''',
 '''#define JLM_HASH(px,i) ((((px[i]*0x9E3779B1u)^(px[i+1]*0x85EBCA6Bu)^ \\
    (px[i+2]*0xC2B2AE35u)^(px[i+3]*0x27D4EB2Fu))>>12)&((1<<20)-1))
/* start i, context k=g_jlm_elide: hash px[i-k..i+3] (i>=k) */
static int jlm_hash_el(uint32_t*px,size_t i){
    uint32_t hh=0x9E3779B1u;
    for(int t=-g_jlm_elide;t<4;t++){
        hh^=px[(size_t)((long)i+t)]*0x85EBCA6Bu;
        hh=(hh<<7)|(hh>>25);
    }
    return (int)((hh>>12)&((1<<20)-1));
}
#define JLM_HASH_AT(px,i) (g_jlm_elide&&(i)>=(size_t)g_jlm_elide? \\
    jlm_hash_el(px,i):JLM_HASH(px,i))'''),
# greedy insert/query use elide hash; starts <k cannot token
('''            while(ins<i){ if(ins+3<n){ int hh=JLM_HASH(px,ins);
                prev[ins]=head[hh]; head[hh]=(int32_t)ins; } ins++; }''',
 '''            while(ins<i){ if(ins+3<n){ int hh=JLM_HASH_AT(px,ins);
                prev[ins]=head[hh]; head[hh]=(int32_t)ins; } ins++; }'''),
('''            if(i+3<n){ int chn=0;
                for(int32_t j=head[JLM_HASH(px,i)];j>=0&&chn<32;''',
 '''            if(i+3<n&&(!g_jlm_elide||i>=(size_t)g_jlm_elide)){
                int chn=0;
                for(int32_t j=head[JLM_HASH_AT(px,i)];j>=0&&chn<32;'''),
# DP insert/query
('''        while(ins<i){ if(ins+3<n){ int hh=JLM_HASH(px,ins);
            prev[ins]=head[hh]; head[hh]=(int32_t)ins;''',
 '''        while(ins<i){ if(ins+3<n){ int hh=JLM_HASH_AT(px,ins);
            prev[ins]=head[hh]; head[hh]=(int32_t)ins;'''),
('''        int nc=0,chn=0;
        for(int32_t j=head[JLM_HASH(px,i)];j>=0&&chn<chain;''',
 '''        int nc=0,chn=0;
        for(int32_t j=(!g_jlm_elide||i>=(size_t)g_jlm_elide)?
                head[JLM_HASH_AT(px,i)]:-1;j>=0&&chn<chain;'''),
])
print("elide hash ok")
