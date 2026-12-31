#!/usr/bin/env python3
"""Scout2 round 2: jcasc gate fix, archive G-sweep scout, photo sample scout."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
def patch(fname, pairs):
    p = os.path.join(BASE, fname); s = open(p).read()
    for old, new in pairs:
        if new in s: continue
        assert old in s, (fname, old[:90])
        assert s.count(old) == 1, (fname, "multi", old[:90])
        s = s.replace(old, new)
    tmp = p + ".tmp"; open(tmp, "w").write(s); os.replace(tmp, p)
    print("patched", fname)

patch("holopress6.c", [
    # jcasc: vs2 present is the separator (cur includes tg win)
    ('''                   !(vs2_cand_len&&vs2_cand_len<=cur_best)){''',
     '''                   !vs2_cand_len){'''),
    # G sweep hint global
    ('''static size_t g_photo_cur_best=0; /* scout photo est gate hint */''',
     '''static size_t g_photo_cur_best=0; /* scout photo est gate hint */
static size_t g_g_sweep_hint=0; /* best non-G mode len, archive G scout */'''),
    # archive G: fast config first, sweep only if it already wins
    ('''    if(getenv("HP_GONLY")){
        g_xform=0; g_pred=0; g_mtf_size=128;
        uint8_t *p=g_encode_variant(px,w,h,getenv("HP_ITER")?atoi(getenv("HP_ITER")):8,out_len);
        free(g_shared_cidx); free(g_shared_cidx11); g_shared_cidx11=NULL; free(g_shared_mtf); free(g_shared_cl); free(g_shared_cd);
        g_shared_cidx=NULL; g_pred=0; g_xform=0;
        return p;
    }''',
     '''    if(getenv("HP_GONLY")){
        g_xform=0; g_pred=0; g_mtf_size=128;
        uint8_t *p=g_encode_variant(px,w,h,getenv("HP_ITER")?atoi(getenv("HP_ITER")):8,out_len);
        free(g_shared_cidx); free(g_shared_cidx11); g_shared_cidx11=NULL; free(g_shared_mtf); free(g_shared_cl); free(g_shared_cd);
        g_shared_cidx=NULL; g_pred=0; g_xform=0;
        return p;
    }
    /* scout2 archive: G sweep is ~64% of archive CPU on <=0.5MP.
       Run fast G (iter2) first; full sweep only if fast G already
       beats every other mode (sweep wins final only then, corpus;
       ansG gate effects permissive-checked in RESULTS). */
    uint8_t *scout_gfast=NULL; size_t scout_gfast_len=0;
    if(hp_scout_gate("GSWEEP",2)&&g_g_sweep_hint){
        /* merge5 fix: save/restore g_mtf_size -- sweep captures
           saved_mtf after this branch, so leaking 128 changed
           downstream flat2 bytes (flat-shapes archive +1B) */
        int scout_saved_mtf=g_mtf_size;
        g_xform=0; g_pred=0; g_mtf_size=128;
        scout_gfast=g_encode_variant(px,w,h,2,&scout_gfast_len);
        hp_g_shared_reset(); g_pred=0; g_xform=0;
        g_mtf_size=scout_saved_mtf;
        fprintf(stderr,"scout2 G fast=%zu hint=%zu sweep=%d\\n",
                scout_gfast_len,g_g_sweep_hint,
                scout_gfast_len<g_g_sweep_hint);
        if(scout_gfast_len>=g_g_sweep_hint){
            *out_len=scout_gfast_len; return scout_gfast; }
    }'''),
    ('''    g_tilepred_want=0; g_cache_bits=10; g_tree_want=0;
    g_mtf_size=saved_mtf; g_pred=0; g_xform=0;
    free(g_shared_cidx); free(g_shared_cidx11); g_shared_cidx11=NULL; free(g_shared_mtf); free(g_shared_cl); free(g_shared_cd);
    g_shared_cidx=NULL;
    *out_len=best_len;
    return best;''',
     '''    g_tilepred_want=0; g_cache_bits=10; g_tree_want=0;
    g_mtf_size=saved_mtf; g_pred=0; g_xform=0;
    free(g_shared_cidx); free(g_shared_cidx11); g_shared_cidx11=NULL; free(g_shared_mtf); free(g_shared_cl); free(g_shared_cd);
    g_shared_cidx=NULL;
    if(scout_gfast&&scout_gfast_len<best_len){
        free(best); *out_len=scout_gfast_len; return scout_gfast; }
    free(scout_gfast);
    *out_len=best_len;
    return best;'''),
    # set sweep hint before G in main
    ('''        hp_prof("modes-AE-B-C-EF");
        size_t ansG_len=0; uint8_t *ansG=hp_mode('G')?g_encode(px,w,h,&ansG_len):NULL;''',
     '''        hp_prof("modes-AE-B-C-EF");
        { size_t hint=d_best_len;
          if(e.out_len<hint)hint=e.out_len;
          if(!ZSTD_isError(zlen)&&zlen<hint)hint=zlen;
          if(ec.out_len<hint)hint=ec.out_len;
          if(ansE_len<hint)hint=ansE_len;
          if(ansF_len<hint)hint=ansF_len;
          g_g_sweep_hint=hint; }
        size_t ansG_len=0; uint8_t *ansG=hp_mode('G')?g_encode(px,w,h,&ansG_len):NULL;'''),
    # photo sample scout function before hp_cand
    ('''static int hp_cand(const char*name){''',
     '''/* scout2 photo pre-scout: sampled MED residual entropy (subtract-
   green + alpha), bytes/px estimate. Photo prep is the expensive
   part; fitted predictor beats MED entropy by a bounded factor on
   photo-class content, while cascade/G-class content sits far
   below MED entropy. Gate factor from corpus separation. */
static double hp_photo_sample_bpp(uint32_t*px,int w,int h,int ca){
    int ystep=h>128?h/128:1;
    static long hist[4][511];
    memset(hist,0,sizeof(hist));
    long cnt=0;
    for(int y=0;y<h;y+=ystep)for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x;
        int cur[4],a[4],b[4],c[4];
        const size_t idx[4]={i,x?i-1:i,y?i-w:i,(x&&y)?i-w-1:(y?i-w:i)};
        int *dst[4]={cur,a,b,c};
        for(int k=0;k<4;k++){ uint32_t p=px[idx[k]];
            int G=(p>>8)&255;
            dst[k][0]=G; dst[k][1]=((int)(p&255))-G;
            dst[k][2]=((int)(p>>16)&255)-G; dst[k][3]=(p>>24)&255; }
        for(int ch=0;ch<4;ch++){
            if(ch==3&&ca>=0) continue;
            int r=cur[ch]-med(a[ch],b[ch],c[ch]);
            if(r<-255)r=-255; if(r>255)r=255;
            hist[ch][r+255]++;
        }
        cnt++;
    }
    double bits=0;
    for(int ch=0;ch<4;ch++){
        if(ch==3&&ca>=0) continue;
        for(int k=0;k<511;k++) if(hist[ch][k]){
            double p=(double)hist[ch][k]/cnt;
            bits-=p*log2(p);
        }
    }
    return bits/8.0;
}
static int hp_cand(const char*name){'''),
    # photo gate: sample scout
    ('''                int go=getenv("HP_PHOTO_NOGATE")!=NULL||
                       cur_best*(g_tier==0?4:2)>n;
                fprintf(stderr,"cand photo gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);''',
     '''                int go=getenv("HP_PHOTO_NOGATE")!=NULL||
                       cur_best*(g_tier==0?4:2)>n;
                fprintf(stderr,"cand photo gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);
                if(go&&hp_scout_gate("PHOTOSAMPLE",1)&&
                   !getenv("HP_PHOTO_NOGATE")){
                    double est=hp_photo_sample_bpp(px,w,h,
                                                   const_alpha(px,n));
                    double cur_bpp=(double)cur_best/n;
                    double f=hp_env_int("HP_SCOUT2_PHOTOSAMPLE_F",190)/100.0;
                    fprintf(stderr,"scout2 photo sample est_bpp=%.3f cur_bpp=%.3f ratio=%.3f f=%.2f\\n",
                            est,cur_bpp,est/cur_bpp,f);
                    hp_prof("photo-sample");
                    if(est>cur_bpp*f) go=0;
                }'''),
])
print("done")
