#!/usr/bin/env python3
"""Apply holes lane (hdr26) in place to holopress6.c (merge8 chain:
after patch_kodak3.py; lane original read pristine base.c).
Asserted replacements; atomic write."""
import os, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'holopress6.c')).read()
def rep(old, new, cnt=1):
    global src
    assert src.count(old) == cnt, (src.count(old), old[:120])
    src = src.replace(old, new)

# LmPatch extended + holes globals/forward decls
rep("typedef struct { int i,rw,hh,dist; } LmPatch;",
    "typedef struct { int i,rw,hh,dist; uint8_t delta[4];\n"
    "                 int8_t shear; uint8_t mirror; } LmPatch;")
rep("static _Thread_local int g_lm_patch_on=0;",
    "static _Thread_local int g_lm_patch_on=0;\n"
    "static _Thread_local int g_holes_patch=0;\n"
    "static _Thread_local uint8_t *g_patch_covered=NULL;\n"
    "static uint8_t *holes_extract_patches(uint32_t*px,uint16_t*idx,int w,int h);\n"
    "static int holes_enabled(void);\n"
    "static uint8_t *holes_wrap_flat2(uint8_t*p,size_t len,const uint8_t*blob,size_t blob_len,size_t*out_len);\n"
    "static int holes_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h);")

# f2dp_prep mask extraction: holes variant
rep("""        p->mask=lm_extract_patches(px,w,h);""",
    """        p->mask=g_holes_patch?holes_extract_patches(px,idx,w,h)
                               :lm_extract_patches(px,w,h);""")

# flat2 var125 = base101 + holes patches
rep("""        static const int dpbase[]={74,101,100,103,43,20,44,103,20,74,
                                   101,100,103,101};
        if(var>124) return NULL;
        g_lm_patch_on=(var_in==124);""",
    """        static const int dpbase[]={74,101,100,103,43,20,44,103,20,74,
                                   101,100,103,101,101};
        if(var>125) return NULL;
        g_lm_patch_on=(var_in==124||var_in==125);
        g_holes_patch=(var_in==125);""")
# cseq: var125 archive 6 iters like lm (g_lm set by caller)
# patch blob v2 for var125
rep("""        if(var_in==124&&g_lm_npatches>0&&best){""",
    """        if(var_in==125&&g_lm_npatches>0&&best){
            int exact=hp_env_int("HP_HOLES_EXACT",0);
            size_t mask_bytes=0;
            if(!exact) for(int k=0;k<g_lm_npatches;k++)
                mask_bytes+=(size_t)(g_lm_patches[k].rw*
                    g_lm_patches[k].hh+7)/8;
            size_t bl=3+(size_t)g_lm_npatches*20+mask_bytes;
            uint8_t *blob=malloc(bl);
            blob[0]=g_lm_npatches&0xFF; blob[1]=(g_lm_npatches>>8)&0xFF;
            blob[2]=exact?3:2;
            for(int k=0;k<g_lm_npatches;k++){
                LmPatch *P=&g_lm_patches[k];
                int x=P->i%w, y=P->i/w;
                int dy=P->dist/w, dx=P->dist%w;
                if(dx>w/2){dx-=w;dy++;}
                uint16_t v[6]={(uint16_t)x,(uint16_t)y,(uint16_t)P->rw,
                    (uint16_t)P->hh,(uint16_t)(int16_t)dx,(uint16_t)dy};
                uint8_t *rec=blob+3+(size_t)k*20;
                memcpy(rec,v,12);
                memcpy(rec+12,P->delta,4);
                rec[16]=(uint8_t)P->shear; rec[17]=P->mirror;
                rec[18]=0; rec[19]=0;
            }
            if(!exact){
                uint8_t *mb=blob+3+(size_t)g_lm_npatches*20;
                memset(mb,0,mask_bytes);
                size_t bitpos=0;
                for(int k=0;k<g_lm_npatches;k++){
                    LmPatch *P=&g_lm_patches[k];
                    for(int r=0;r<P->hh;r++)
                        for(int q=0;q<P->rw;q++){
                            if(pre->mask&&pre->mask[P->i+(size_t)r*w+q])
                                mb[bitpos>>3]|=1<<(bitpos&7);
                            bitpos++;
                        }
                    bitpos=(bitpos+7)&~(size_t)7;
                }
            }
            free(g_lm_patch_blob);
            g_lm_patch_blob=blob; g_lm_patch_blob_len=bl;
        }
        if(var_in==124&&g_lm_npatches>0&&best){""")

# flat2_encode: HP_FLAT2_ONLY=125 isolation pool
rep("""    if(only>=121){ vars=lmdefvars; nv=6; }""",
    """    static const int holesvars[]={125};
    if(only==125){ vars=holesvars; nv=1; }
    else if(only>=121){ vars=lmdefvars; nv=6; }""")

# flat2_decode covered mask from holes blob (exact px only)
rep("""    uint8_t *covered=NULL; int32_t *patch_start=NULL;""",
    """    uint8_t *covered=NULL; int32_t *patch_start=NULL;
    int32_t *patch_of=NULL;""")
rep("""        covered=calloc(n,1);
        patch_start=malloc(sizeof(int32_t)*n);
        for(size_t q=0;q<n;q++)patch_start[q]=-1;""",
    """        covered=calloc(n,1);
        if(g_patch_covered) memcpy(covered,g_patch_covered,n);
        patch_start=malloc(sizeof(int32_t)*n);
        patch_of=malloc(sizeof(int32_t)*n);
        for(size_t q=0;q<n;q++){ patch_start[q]=-1; patch_of[q]=-1; }""")
rep("""            patch_start[P->i]=k;
            for(int r=0;r<P->hh;r++){
                size_t base=(size_t)P->i+(size_t)r*w;
                if(base+P->rw>n){ free(covered);free(patch_start);
                                  return 1; }
                memset(covered+base,1,P->rw);
            }""",
    """            patch_start[P->i]=k;
            for(int r=0;r<P->hh;r++){
                size_t base=(size_t)P->i+(size_t)r*w;
                if(base+P->rw>n){ free(covered);free(patch_start);
                                  return 1; }
                if(!g_patch_covered) memset(covered+base,1,P->rw);
                for(int q=0;q<P->rw;q++) patch_of[base+q]=k;
            }""")
# flat2_decode patch fill: per covered pixel in raster order
# (source index < dest index, so source is already decoded/filled;
# filling the whole rect at top-left would read future token px)
rep("""    while(i<n){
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
            }""",
    """    while(i<n){
        if(covered&&covered[i]){
            int pk=patch_of?patch_of[i]:-1;
            if(pk>=0){
                LmPatch *P=&g_lm_patches[pk];
                int r=y-P->i/w, q=x-P->i%w;
                long src=(long)P->i-P->dist+(long)r*w+
                         (long)P->shear*r+(P->mirror?P->rw-1-q:q);
                if(src<0||src>=(long)i){
                    free(pal);free(idx); return 1; }
                uint32_t v=px[src];
                if(P->delta[0]|P->delta[1]|P->delta[2]|P->delta[3]){
                    uint32_t nv=0;
                    for(int ch=0;ch<4;ch++)
                        nv|=(uint32_t)((((v>>(8*ch))&0xFF)+
                             P->delta[ch])&0xFF)<<(8*ch);
                    v=nv;
                }
                px[i]=v;
                int s=(int)((uint32_t)((v^(v>>18))*0x9E3779B1u)>>pshift);
                while(pused[s]&&pkeys[s]!=v)s=(s+1)&(pcap-1);
                idx[i]=pused[s]?(uint16_t)ppos[s]:0xFFFF;
            }""")

# include holes.inc.c after flat2_decode (before photo include)
rep('#include "photo.inc.c"',
    '#include "holes.inc.c"\n#include "photo.inc.c"', cnt=1)

# --only-holes flag
rep("int only_jcasc=0, only_cath=0, only_mixg=0, only_lm=0;",
    "int only_jcasc=0, only_cath=0, only_mixg=0, only_lm=0, only_holes=0;")
rep('if(!strcmp(argv[i],"--only-longmatch"))only_lm=1;',
    'if(!strcmp(argv[i],"--only-longmatch"))only_lm=1;\n'
    '            if(!strcmp(argv[i],"--only-holes"))only_holes=1;')
rep("""        if(only_mixg){""",
    """        if(only_holes){
            g_lm=1;
            free(g_lm_patch_blob); g_lm_patch_blob=NULL;
            g_lm_patch_blob_len=0;
            size_t len=0;
            uint8_t *p=flat2_encode_var(px,w,h,125,&len);
            if(!p){ fprintf(stderr,"only-holes failed\\n"); return 2; }
            size_t wlen=0;
            uint8_t *wp=holes_wrap_flat2(p,len,g_lm_patch_blob,
                                         g_lm_patch_blob_len,&wlen);
            free(p); free(g_lm_patch_blob); g_lm_patch_blob=NULL;
            g_lm_patch_blob_len=0; g_lm=0;
            uint8_t hdr[9]={'H','P','6',26,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(wp,1,wlen,stdout);
            fprintf(stderr,"only-holes size %zu\\n",wlen+9);
            return 0;
        }
        if(only_mixg){""")

# tournament candidate after escmix block, before final selection
rep("""            int ca0=const_alpha(px,n);""",
    """            if(holes_enabled()&&g_tier!=2){
                /* holes (work-holes, hdr26): delta/mirror/shear
                   rect-copy patches + mismatch holes in flat2 DP
                   host var125; min-selection, never-worse. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                double hit=0; flat2_scout(px,w,h,&hit);
                int hitmin=hp_env_int("HP_HOLES_HIT",40);
                /* host is flat2 var125: measured gain over flat2
                   host <=~1%, so skip when flat2 host is >12%
                   behind cur_best; unknown host (scout closed)
                   only for small high-hit items (helix class) */
                int go=(getenv("HP_HOLES_FORCE")!=NULL||
                        (cur_best*64>n&&
                         (g_host_len[13]
                            ? g_host_len[13]<=cur_best*112/100
                            : (hit*100>=hitmin&&n<=1048576))))&&
                       n<=(hp_tier_env()==0?16000000:4000000)&&
                       w<=32767&&h<=65535;
                fprintf(stderr,"cand holes gate cur=%zu n=%zu hit=%.3f go=%d\\n",
                        cur_best+9,n,hit,go);
                if(go){
                    int sv_lm=g_lm; g_lm=1;
                    free(g_lm_patch_blob); g_lm_patch_blob=NULL;
                    g_lm_patch_blob_len=0;
                    size_t len=0;
                    uint8_t *p=flat2_encode_var(px,w,h,125,&len);
                    uint8_t *blob=g_lm_patch_blob;
                    size_t blob_len=g_lm_patch_blob_len;
                    g_lm_patch_blob=NULL; g_lm_patch_blob_len=0;
                    g_lm=sv_lm;
                    size_t wlen=0; uint8_t *wp=NULL;
                    if(p) wp=holes_wrap_flat2(p,len,blob,blob_len,&wlen);
                    fprintf(stderr,"cand holes size=%zu\\n",wp?wlen+9:0);
                    hp_prof("cand-holes");
                    free(p); free(blob);
                    if(wp&&(!cand||wlen<cand_len)){
                        free(cand); cand=wp; cand_len=wlen;
                        cand_hdr3=26; cand_hdr8=1; cand_name="holes";
                    } else free(wp);
                }
            }
            int ca0=const_alpha(px,n);""")

# decode dispatch hdr26 before hdr23
rep("""        if(hdr[3]==23){ /* long-match (work-longmatch, merge7) */""",
    """        if(hdr[3]==26){ /* holes rect-copy (work-holes) */
            if(holes_decode(data,len,px,w,h)){
                fprintf(stderr,"holes decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==23){ /* long-match (work-longmatch, merge7) */""")

_p=os.path.join(os.path.dirname(os.path.abspath(__file__)),'holopress6.c')
with open(_p+'.tmp','w') as f: f.write(src)
os.replace(_p+'.tmp',_p)
print("patched ok", len(src))
