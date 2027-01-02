#!/usr/bin/env python3
"""HoloPress photoalpha candidate on pristine merge15.
HP_PHOTOALPHA=1 implies HP_MERGE15=1. Two appended tournament trial
families, min-selected after bitmix => never-worse vs merge15:
 (1) alpha-route hdr39: alpha values whose RGB is unique image-wide
     (count>=64, K<=32, coverage gate) are signaled as A->RGB map;
     routed RGB replaced by a constant and the transformed image is
     coded by an inner host (mixg/fitpred/photo/alpha2); decoder
     restores RGB from the map. Exact incl. hidden RGB.
 (2) photo extra trials (HP_PA_PHOTO mask, archive): extra Mode P
     fitted preps (feat2/regimes/irls/ctx) + mixg ext trials not in
     the merge15 set, gated const-alpha + >0.5B/px.
Env knobs are screening-only; defaults are the shipped candidate.
Creator: Joshua Garrett Watts / Holowatts. Clean-room."""
import os
BASE=os.path.dirname(os.path.abspath(__file__))
def patch(fname,pairs):
    p=os.path.join(BASE,fname);s=open(p).read()
    for old,new in pairs:
        assert s.count(old)==1,(fname,old[:80],s.count(old))
        s=s.replace(old,new)
    tmp=p+'.tmp'
    with open(tmp,'w') as f:f.write(s)
    os.replace(tmp,p);print('patched',fname,len(pairs))

helpers=r'''
/* ---- work-photoalpha: alpha-route hdr39 + photo extra trials ---- */
static int pa_enabled(void){ const char*e=getenv("HP_PHOTOALPHA");
    return e&&atoi(e)!=0; }
/* Alpha-route: find alpha values with a unique RGB (count>=64).
   Returns wrapped payload (hdr39) or NULL (gate closed / no win
   possible). Inner hosts mask HP_PA_HOSTS: 1 mixg 2 fitpred
   4 photo 8 alpha2 16 bitmix-archive 32 bitmixlite-id/lit
   64 bitmixlite-lit-cfg (default 96=32|64). Transform HP_PA_TMODE:
   0 RGB=0, 1 RGB=128 gray, 2 RGB=A gray. */
static uint8_t *pa_alpha_route(uint32_t*px,int w,int h,size_t cur_best,
                               size_t*out_len){
    size_t n=(size_t)w*h; *out_len=0;
    if(n<4096||n>16000000) return NULL;
    int cnt[256]={0}; uint32_t rgb1[256]={0}; int uniq[256];
    for(int i=0;i<256;i++)uniq[i]=1;
    for(size_t i=0;i<n;i++){ int a=(int)(px[i]>>24); cnt[a]++;
        uint32_t rgb=px[i]&0xFFFFFFu;
        if(cnt[a]==1)rgb1[a]=rgb; else if(rgb1[a]!=rgb)uniq[a]=0; }
    /* candidates sorted by count desc, cap K=32 */
    int cand_a[256],nc=0;
    for(int a=0;a<256;a++)if(uniq[a]&&cnt[a]>=64)cand_a[nc++]=a;
    for(int i=0;i<nc;i++)for(int j=i+1;j<nc;j++)
        if(cnt[cand_a[j]]>cnt[cand_a[i]]){
            int t=cand_a[i];cand_a[i]=cand_a[j];cand_a[j]=t; }
    int K=nc>32?32:nc; size_t cov=0;
    for(int i=0;i<K;i++)cov+=(size_t)cnt[cand_a[i]];
    int covmin=hp_env_int("HP_PA_COV",300); /* permille */
    fprintf(stderr,"cand photoalpha route K=%d cov=%zu/%zu gate=%d\n",
            K,cov,n,covmin);
    if(!K||cov*1000<(size_t)covmin*n){
        if(!getenv("HP_PA_FORCE"))return NULL; }
    int tmode=hp_env_int("HP_PA_TMODE",0);
    if(tmode<0||tmode>2)tmode=0;
    int inmap[256]={0};
    for(int i=0;i<K;i++)inmap[cand_a[i]]=1;
    uint32_t*tx=malloc(n*4); if(!tx)return NULL;
    for(size_t i=0;i<n;i++){ uint32_t p=px[i]; int a=(int)(p>>24);
        if(inmap[a]){ uint32_t g=tmode==0?0:tmode==1?128u:(uint32_t)a;
            p=(p&0xFF000000u)|(g<<16)|(g<<8)|g; }
        tx[i]=p; }
    int hosts=hp_env_int("HP_PA_HOSTS",g_tier==0?0:96);
    uint8_t*best=NULL; size_t best_len=0; int best_hdr=0;
    size_t saved_photo_best=g_photo_cur_best; g_photo_cur_best=0;
    for(int hi=0;hi<7;hi++){
        if(!(hosts&(1<<hi)))continue;
        size_t len=0; uint8_t*p=NULL; int ihdr=0;
        if(hi==0){ p=mix_encode(tx,w,h,&len); ihdr=21; }
        else if(hi==1){ p=fp_encode(tx,w,h,&len); ihdr=18; }
        else if(hi==2){ p=ph_encode(tx,w,h,&len); ihdr=17; }
        else if(hi==3){ p=alpha2_encode(tx,w,h,&len); ihdr=20; }
        else if(hi==4){ int bh=30;
            p=bitmix_encode3(tx,w,h,&len,&bh,cur_best); ihdr=bh; }
        else if(hi==5){ p=bitmix_encode_lite(tx,w,h,cur_best,&len,2);
            ihdr=33; }
        else { static const int tr_lit[10]={1,15,255,0,9,0,36,233,96,0};
            p=bitmix_encode_cfg(tx,w,h,tr_lit[0],tr_lit[1],tr_lit[2],
                tr_lit[3],tr_lit[4],tr_lit[5],tr_lit[6],tr_lit[7],
                tr_lit[8],0,0,0,0x800f70fdu,cur_best,&len,1);
            ihdr=33; }
        fprintf(stderr,"cand photoalpha inner hdr%d size=%zu\n",
                ihdr,p?len+9+4+(size_t)K*4:0);
        if(p&&(!best||len<best_len)){ free(best);best=p;best_len=len;
            best_hdr=ihdr; } else free(p);
        /* exact-ish early exit: cannot beat cur_best by much more
           after two hosts; keep simple, hosts are gated narrow */
        (void)cur_best;
    }
    g_photo_cur_best=saved_photo_best;
    free(tx);
    if(!best)return NULL;
    size_t total=4+(size_t)K*4+best_len;
    uint8_t*out=malloc(total); if(!out){free(best);return NULL;}
    out[0]=(uint8_t)K; out[1]=(uint8_t)tmode;
    out[2]=(uint8_t)best_hdr; out[3]=0;
    for(int i=0;i<K;i++){ int a=cand_a[i];
        out[4+i*4]=(uint8_t)a;
        out[5+i*4]=(uint8_t)(rgb1[a]&0xFF);
        out[6+i*4]=(uint8_t)((rgb1[a]>>8)&0xFF);
        out[7+i*4]=(uint8_t)((rgb1[a]>>16)&0xFF); }
    memcpy(out+4+(size_t)K*4,best,best_len); free(best);
    *out_len=total; return out;
}
static int pa_decode(const uint8_t*data,size_t len,uint32_t*px,
                     int w,int h){
    if(len<8)return 1;
    int K=data[0],tmode=data[1],ihdr=data[2];
    if(K<1||K>32||tmode>2||data[3]!=0)return 1;
    if(len<4+(size_t)K*4)return 1;
    int seen[256]={0}; uint32_t maprgb[256]={0};
    for(int i=0;i<K;i++){ int a=data[4+i*4];
        if(seen[a])return 1; seen[a]=1;
        maprgb[a]=(uint32_t)data[5+i*4]|((uint32_t)data[6+i*4]<<8)|
                  ((uint32_t)data[7+i*4]<<16); }
    const uint8_t*inner=data+4+(size_t)K*4;
    size_t ilen=len-4-(size_t)K*4; int rc=1;
    if(ihdr==21){ g_mix_hdr3=21; rc=mix_decode(inner,ilen,px,w,h); }
    else if(ihdr==18)rc=fp_decode(inner,ilen,px,w,h);
    else if(ihdr==17)rc=ph_decode(inner,ilen,px,w,h);
    else if(ihdr==20)rc=alpha2_decode(inner,ilen,px,w,h);
    else if(ihdr>=30&&ihdr<=36)
        rc=bitmix_decode2(inner,ilen,px,w,h,ihdr-30);
    else return 1;
    if(rc)return 1;
    size_t n=(size_t)w*h;
    for(size_t i=0;i<n;i++){ int a=(int)(px[i]>>24);
        if(seen[a])px[i]=(px[i]&0xFF000000u)|maprgb[a]; }
    return 0;
}
/* One extra Mode P prep+finish trial. Returns payload hdr17. */
static uint8_t *pa_photo_prep(uint32_t*px,int w,int h,int xf,
    int regimes,int feat2,int ctxmode,int irls,int ridge,
    size_t*out_len){
    PhCfg c=ph_cfg_default(); c.xf=xf; c.regimes=regimes;
    c.feat2=feat2; c.ctxmode=ctxmode; c.irls=irls; c.ridge=ridge;
    c.passes=3; c.K=0;
    PhPrep p; ph_prepare(px,w,h,&c,&p);
    double est=0; uint8_t*out=ph_finish(&p,&c,out_len,&est);
    fprintf(stderr,"cand photoalpha ph xf%d reg%d feat2=%d ctx%d "
            "irls%d ridge%d est=%.0f size=%zu\n",xf,regimes,feat2,
            ctxmode,irls,ridge,est,out?*out_len+9:0);
    ph_prep_free(&p); return out;
}
/* One extra mixg trial via env-cfg single-trial path (as k3). */
static uint8_t *pa_mix_trial2(uint32_t*px,int w,int h,int xf,int flags,
                             int ext,int passes,int lr,int adapt,
                             size_t*out_len){
    char buf[96];
    snprintf(buf,sizeof(buf),"%d,0,1,128,10,0,%d,65535,1,%d,1,%d,%d",
             xf,lr,adapt,flags,ext);
    const char*sv=getenv("HP_MIXG_CFG"); char svbuf[128]={0};
    if(sv)snprintf(svbuf,sizeof(svbuf),"%s",sv);
    const char*svp=getenv("HP_MIXG_PASSES"); char svpbuf[32]={0};
    if(svp)snprintf(svpbuf,sizeof(svpbuf),"%s",svp);
    setenv("HP_MIXG_CFG",buf,1);
    char pb[16]; snprintf(pb,sizeof(pb),"%d",passes);
    setenv("HP_MIXG_PASSES",pb,1);
    uint8_t*p=mix_encode(px,w,h,out_len);
    if(sv)setenv("HP_MIXG_CFG",svbuf,1); else unsetenv("HP_MIXG_CFG");
    if(svp)setenv("HP_MIXG_PASSES",svpbuf,1);
    else unsetenv("HP_MIXG_PASSES");
    fprintf(stderr,"cand photoalpha mix xf%d flags%d ext%d passes%d "
            "lr%d adapt%d size=%zu\n",xf,flags,ext,passes,lr,adapt,
            p?*out_len+9:0);
    return p;
}
static uint8_t *pa_mix_trial(uint32_t*px,int w,int h,int xf,int flags,
                             int ext,int passes,size_t*out_len){
    return pa_mix_trial2(px,w,h,xf,flags,ext,passes,16,0,out_len);
}
'''
patch('holopress6.c',[
# helpers before main
("int main(int argc,char**argv){",helpers+"\nint main(int argc,char**argv){"),
# env implication
("""    if(argc<2){ fprintf(stderr,"usage: holopress6 e W H [--tier=archive|fast|edit] | d\\n"); return 1; }""",
 """    if(argc<2){ fprintf(stderr,"usage: holopress6 e W H [--tier=archive|fast|edit] | d\\n"); return 1; }
    /* photoalpha: HP_PHOTOALPHA=1 = merge15 + alpha-route hdr39
       + photo extra trials. Explicit lane env wins. */
    if(getenv("HP_PHOTOALPHA")&&atoi(getenv("HP_PHOTOALPHA"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }"""),
# tournament trials after bitmix block, before final selection
("""            int ca0=const_alpha(px,n);
            if(cand&&(cand_len<best_len||getenv("HP_SEARCH_FORCE"))""",
 """            if(pa_enabled()&&g_tier!=2){
                /* work-photoalpha appended trials: min-selection
                   vs merge15 incumbent => never-worse. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                if(g_tier==0){
                    /* bitmix cfg-stack trials (exact abort vs
                       cur_best, min-selected). Const-alpha: T4
                       flathost cfg + cfg12 (tempgen covers
                       T8/T7/T6 only). Varying-alpha: T9 winner
                       cfg perturbations. HP_PA_BM mask bits:
                       0 T4c12=59 1 T4c12=27 2 T4c12=11
                       3 T9mtf2 4 T9mtf1 5 T9cfg9=40 */
                    int bmmask=hp_env_int("HP_PA_BM",63);
                    static const int pa_bm[6][13]={
                        {1,11,253,0,9,64,36,255,104,255,0,59,36},
                        {1,11,253,0,9,64,36,255,104,255,0,27,36},
                        {1,11,253,0,9,64,36,255,104,255,0,11,35},
                        {10,11,253,0,9,64,36,255,104,255,0,0,32},
                        {6,11,253,0,9,64,36,255,104,255,0,0,32},
                        {2,11,253,0,9,64,36,255,40,255,0,0,32}};
                    int ca=const_alpha(px,n)>=0;
                    if(bmmask&&cur_best*2<=n*5&&n<=16000000)
                    for(int t=0;t<6;t++){
                        if(!(bmmask&(1<<t)))continue;
                        if((t<3)!=ca)continue;
                        size_t lim=cand&&cand_len<best_len?cand_len:best_len;
                        size_t len=0;
                        uint8_t*p=bitmix_encode_cfg(px,w,h,
                            pa_bm[t][0],pa_bm[t][1],pa_bm[t][2],pa_bm[t][3],
                            pa_bm[t][4],pa_bm[t][5],pa_bm[t][6],pa_bm[t][7],
                            pa_bm[t][8],pa_bm[t][9],pa_bm[t][10],pa_bm[t][11],
                            0xFFFFFFFFu,lim,&len,0);
                        fprintf(stderr,"cand photoalpha bm t%d size=%zu "
                                "lim=%zu\\n",t,p?len+9:0,lim+9);
                        hp_prof("cand-pa-bm");
                        if(p&&(!cand||len<cand_len)){ free(cand);cand=p;
                            cand_len=len;cand_hdr3=pa_bm[t][12];
                            cand_hdr8=1;cand_name="photoalpha-bm"; }
                        else free(p);
                    }
                    cur_best=cand&&cand_len<best_len?cand_len:best_len;
                }
                if(const_alpha(px,n)>=0&&cur_best>n&&
                   hp_env_int("HP_PA_FP",1)){
                    /* fitpred scout gate skips const-alpha; at
                       >1 B/px it wins photo-dev (072). */
                    size_t len=0;uint8_t*p=fp_encode(px,w,h,&len);
                    fprintf(stderr,"cand photoalpha fitpred size=%zu "
                            "cur=%zu\\n",p?len+9:0,cur_best+9);
                    hp_prof("cand-pa-fitpred");
                    if(p&&(!cand||len<cand_len)){ free(cand);cand=p;
                        cand_len=len;cand_hdr3=18;cand_hdr8=0;
                        cand_name="photoalpha-fitpred"; }
                    else free(p);
                    cur_best=cand&&cand_len<best_len?cand_len:best_len;
                }
                if(const_alpha(px,n)<0){
                    size_t len=0;
                    uint8_t*p=pa_alpha_route(px,w,h,cur_best,&len);
                    fprintf(stderr,"cand photoalpha route size=%zu cur=%zu\\n",
                            p?len+9:0,cur_best+9); hp_prof("cand-pa-route");
                    if(p&&(!cand||len<cand_len)){ free(cand);cand=p;
                        cand_len=len;cand_hdr3=39;cand_hdr8=1;
                        cand_name="photoalpha-route"; }
                    else free(p);
                } else {
                    int mask=hp_env_int("HP_PA_PHOTO",5120); /* bits10+12 */
                    int go=mask&&cur_best*2>n&&n>=16384&&n<=4194304&&
                        (g_tier==1||hp_env_int("HP_PA_PHOTO_ARCH",0));
                    fprintf(stderr,"cand photoalpha photo gate cur=%zu "
                            "n=%zu mask=%d go=%d\\n",cur_best+9,n,mask,go);
                    if(go){
                        int xf=g_mix_best_xf>=0&&g_mix_best_xf<=2
                               ?g_mix_best_xf:1;
                        int xf01=xf<=1?xf:0;
                        for(int bit=0;bit<13;bit++){
                            if(!(mask&(1<<bit)))continue;
                            size_t len=0; uint8_t*p=NULL; int hdr3=17;
                            if(bit==0)p=pa_photo_prep(px,w,h,xf,8,15,29,0,60,&len);
                            else if(bit==1)p=pa_photo_prep(px,w,h,xf,16,7,29,0,10,&len);
                            else if(bit==2)p=pa_photo_prep(px,w,h,xf,8,7,29,2,60,&len);
                            else if(bit==3){p=pa_mix_trial(px,w,h,xf01,8288,131,4,&len);hdr3=28;}
                            else if(bit==4){p=pa_mix_trial(px,w,h,xf01,96,3,4,&len);hdr3=27;}
                            else if(bit==5){p=pa_mix_trial(px,w,h,xf01,96,6,4,&len);hdr3=27;}
                            else if(bit==6)p=pa_photo_prep(px,w,h,xf,8,31,29,0,60,&len);
                            else if(bit==7)p=pa_photo_prep(px,w,h,xf,8,7,42,0,60,&len);
                            else if(bit==8){p=pa_mix_trial(px,w,h,1-xf01,8288,130,4,&len);hdr3=28;}
                            else if(bit==9){p=pa_mix_trial(px,w,h,xf01,96,130,4,&len);hdr3=28;}
                            else if(bit==10){p=pa_mix_trial2(px,w,h,xf01,96,130,4,16,1,&len);hdr3=28;}
                            else if(bit==11){p=pa_mix_trial2(px,w,h,xf01,8288,130,4,16,1,&len);hdr3=28;}
                            else if(bit==12){p=pa_mix_trial2(px,w,h,1-xf01,8288,130,4,16,1,&len);hdr3=28;}
                            hp_prof("cand-pa-photo");
                            if(p&&(!cand||len<cand_len)){ free(cand);
                                cand=p;cand_len=len;cand_hdr3=hdr3;
                                cand_hdr8=hdr3==17?0:1;
                                cand_name="photoalpha-photo"; }
                            else free(p);
                        }
                    }
                }
            }
            int ca0=const_alpha(px,n);
            if(cand&&(cand_len<best_len||getenv("HP_SEARCH_FORCE"))"""),
# decode hdr39 before >36 reject
("""        if(hdr[3]>36){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);""",
 """        if(hdr[3]==39){ /* photoalpha alpha-route wrapper */
            if(pa_decode(data,len,px,w,h)){
                fprintf(stderr,"photoalpha decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]>36){ fprintf(stderr,"unknown hdr3 %d\\n",hdr[3]);"""),
])
print('done')
