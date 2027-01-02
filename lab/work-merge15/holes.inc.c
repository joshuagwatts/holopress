/* ---------- holes lane (work-holes, hdr[3]=26) ----------
   Structural rect-copy patches in the flat2 DP host (base var101
   NN palette + LZ/VM/MTF, like longmatch var121), distinct from
   var124 rect patches: candidates are delta-invariant (constant
   per-channel delta), optionally mirrored or sheared (+-1 source
   x-shift per row, helix twist), mismatch pixels inside a rect
   stay unmasked "holes" coded by the host DP, and selection is
   net-score (expensive-pixel weight minus mismatch penalty and
   fixed patch cost) with disjoint rects. Covered exact pixels
   are skipped by the DP (mask) and filled by the decoder at the
   patch top-left; host contexts/MTF see original neighbor idx
   (decoder idx = palette lookup of the filled color).
   Payload: [flag][u32 blob_len if flag][blob][flat2 payload],
   flag 0 none / 1 raw / 2 zstd. Blob: u16 np, u8 ver (2 = records
   + covered-mask bitmap per patch, 3 = exact rects, no mask),
   np x 20B records {u16 x,y,rw,hh; i16 dx; u16 dy; u8 delta[4];
   i8 shear; u8 mirror}. dist = dy*w+dx = dest_i - src_base_i.
   Clean-room integer; no fm4/PAQ/libjxl/GPL code. */
static uint32_t holes_diffpx(uint32_t a,uint32_t b){
    uint32_t r=0;
    for(int c=0;c<4;c++)
        r|=(uint32_t)(((a>>(8*c))&0xFF)-((b>>(8*c))&0xFF)&0xFF)<<(8*c);
    return r; }
static int holes_enabled(void){
    const char*e=getenv("HP_HOLES");
    if(e) return atoi(e)!=0;
    const char*c=getenv("HP_CAND");
    return c&&strstr(c,"holes")!=NULL; }
static uint32_t holes_add_delta(uint32_t v,const uint8_t d[4]){
    uint32_t r=0;
    for(int c=0;c<4;c++)
        r|=(uint32_t)(((v>>(8*c))&0xFF)+d[c]&0xFF)<<(8*c);
    return r; }
static void holes_delta_of(uint32_t dst,uint32_t src,uint8_t d[4]){
    for(int c=0;c<4;c++)
        d[c]=(uint8_t)(((dst>>(8*c))&0xFF)-((src>>(8*c))&0xFF)); }
typedef struct { int i,rw,hh,dist,score,key; uint8_t delta[4];
                 int8_t shear; uint8_t mirror; } HCand;
static int holes_cand_cmp(const void*A,const void*B){
    return ((const HCand*)B)->key-((const HCand*)A)->key; }
/* evaluate one seed candidate; append best trial to cs if net>0.
   mirror: src_base depends on rw (segment end fixed at j+3). */
static void holes_eval(uint32_t*px,const uint8_t*ew,int w,int h,
                       int i,int j,int mirror,const uint8_t delta[4],
                       int rw_max,HCand**cs,size_t*nc,size_t*cap){
    int x=i%w, y=i/w;
    int thresh=hp_env_int("HP_HOLES_THRESH",128);
    int pen=hp_env_int("HP_HOLES_PEN",4);
    int area_pen=hp_env_int("HP_HOLES_AREA_PEN",1);
    int dy=y-j/w;
    int shears[3]={0,1,-1}; int nshear=(dy>=1&&!mirror)?3:1;
    if(getenv("HP_HOLES_SHEAR")&&!atoi(getenv("HP_HOLES_SHEAR")))
        nshear=1;
    int rws[6]={rw_max,rw_max*3/4,rw_max/2,64,32,16};
    HCand best; int have=0;
    for(int si=0;si<nshear;si++){
        int shear=shears[si];
        for(int ti=0;ti<6;ti++){
            int rw=rws[ti];
            if(rw<8||rw>rw_max) continue;
            int dup=0; for(int q=0;q<ti;q++) if(rws[q]==rw)dup=1;
            if(dup) continue;
            int dist;
            if(mirror){
                int src_base=(j/w)*w+((j%w)+3-(rw-1));
                if(src_base<0||(j%w)+3>=w) continue;
                dist=i-src_base;
            } else dist=i-j;
            if(dist<1) continue;
            if(shear>0&&dist<=shear*127) continue;
            int score=0,exact=0,mism=0,hh=0;
            int hhcap=hp_env_int("HP_HOLES_HHCAP",128);
            if(mirror&&hhcap>dy)hhcap=dy;
            for(int r=0;r<hhcap&&y+r<h;r++){
                int row_ew=0,row_ex=0,row_mi=0,bad=0;
                size_t dst0=(size_t)i+(size_t)r*w;
                long src0=(long)i-dist+(long)r*w+(long)shear*r;
                for(int q=0;q<rw;q++){
                    long src=src0+(mirror?rw-1-q:q);
                    if(src<0||src>=(long)w*h){ bad=1; break; }
                    size_t dst=dst0+q;
                    if(px[dst]==holes_add_delta(px[src],delta)){
                        row_ex++; row_ew+=ew[dst];
                    } else row_mi++;
                }
                if(bad) break;
                int row_score=row_ew-pen*row_mi;
                if(hp_env_int("HP_HOLES_EXACT",0)&&row_mi) break;
                if(r>0&&row_score<=0) break;
                if(r==0&&row_ex<8) break;
                score+=row_score; exact+=row_ex; mism+=row_mi;
                hh=r+1;
            }
            if(hh<2) continue;
            int area=rw*hh;
            if(exact<32||exact*20<area*9) continue; /* >=45% exact */
            int key=score-thresh-area_pen*area;
            if(key<=0) continue;
            if(!have||key>best.key){
                have=1;
                best=(HCand){i,rw,hh,dist,score,key,
                             {delta[0],delta[1],delta[2],delta[3]},
                             (int8_t)shear,(uint8_t)mirror};
            }
        }
    }
    if(have){
        if(*nc>=*cap){ *cap=*cap?*cap*2:65536;
                       *cs=realloc(*cs,*cap*sizeof(HCand)); }
        (*cs)[(*nc)++]=best;
    }
}
static uint8_t *holes_extract_patches(uint32_t*px,uint16_t*idx,
                                      int w,int h){
    size_t n=(size_t)w*h;
    free(g_lm_patches); g_lm_patches=NULL; g_lm_npatches=0;
    if(w>32767||h>65535) return NULL;
    uint8_t *ew=malloc(n);
    for(int y=0;y<h;y++) for(int x=0;x<w;x++){
        size_t i=(size_t)y*w+x;
        int exp8=(x&&y&&px[i]!=px[i-1]&&px[i]!=px[i-w]);
        ew[i]=exp8?(idx&&idx[i]==0xFFFF?12:8):0;
    }
    int HB=n>262144?20:18;
    int32_t *head=malloc((size_t)(1<<HB)*4), *prev=malloc(n*4);
    for(int i=0;i<(1<<HB);i++)head[i]=-1;
    HCand *cs=NULL; size_t nc=0,cap=0;
    int chain_lim=hp_env_int("HP_HOLES_CHAIN",
                             hp_tier_env()==0?64:32);
    int use_mirror=hp_env_int("HP_HOLES_MIRROR",1);
    int use_delta=hp_env_int("HP_HOLES_DELTA",1);
    #define HOLES_DIFF(a,b) holes_diffpx((a),(b))
    for(size_t i=0;i+3<n;i++){
        int x=(int)(i%w), y=(int)(i/w);
        if(x+4>w){ prev[i]=-1; continue; }
        uint32_t d1=HOLES_DIFF(px[i+1],px[i]);
        uint32_t d2=HOLES_DIFF(px[i+2],px[i]);
        uint32_t d3=HOLES_DIFF(px[i+3],px[i]);
        uint32_t hh=(d1*0x9E3779B1u^d2*0x85EBCA6Bu^
                     d3*0xC2B2AE35u)>>(32-HB);
        int seed=!(x&&px[i]==px[i-1]);
        if(seed){
            int ewsum=0,lim=x+8<=w?8:w-x;
            for(int q=0;q<lim;q++)ewsum+=ew[i+q];
            if(ewsum<20) seed=0;
        }
        if(seed&&nc<400000){
            int32_t cand=head[hh]; int steps=0;
            while(cand>=0&&steps<chain_lim){
                int jx=cand%w;
                if(jx+4<=w){
                    uint8_t delta[4];
                    holes_delta_of(px[i],px[cand],delta);
                    if(use_delta||!(delta[0]|delta[1]|delta[2]|delta[3])){
                        int ok=1;
                        for(int k=1;k<4;k++)
                            if(px[i+k]!=holes_add_delta(px[cand+k],delta))
                                ok=0;
                        if(ok){
                            int rw=4;
                            while(x+rw<w&&jx+rw<w&&rw<256&&
                                  px[i+rw]==holes_add_delta(px[cand+rw],delta))
                                rw++;
                            if(rw>=8)
                                holes_eval(px,ew,w,h,(int)i,cand,0,
                                           delta,rw,&cs,&nc,&cap);
                        }
                    }
                }
                cand=prev[cand]; steps++;
            }
            if(use_mirror&&y>=2){
                uint32_t r1=HOLES_DIFF(px[i+2],px[i+3]);
                uint32_t r2=HOLES_DIFF(px[i+1],px[i+3]);
                uint32_t r3=HOLES_DIFF(px[i],px[i+3]);
                uint32_t rh=(r1*0x9E3779B1u^r2*0x85EBCA6Bu^
                             r3*0xC2B2AE35u)>>(32-HB);
                int32_t cand=head[rh]; int steps=0;
                while(cand>=0&&steps<chain_lim){
                    int jx=cand%w, jy=cand/w;
                    if(jx+4<=w&&y-jy>=2){
                        uint8_t delta[4];
                        holes_delta_of(px[i],px[cand+3],delta);
                        if(use_delta||!(delta[0]|delta[1]|delta[2]|delta[3])){
                            int ok=1;
                            for(int k=1;k<4;k++)
                                if(px[i+k]!=holes_add_delta(px[cand+3-k],delta))
                                    ok=0;
                            if(ok){
                                int rw=4;
                                while(x+rw<w&&jx-(rw-3)>=0&&rw<256&&
                                      px[i+rw]==holes_add_delta(
                                          px[cand-(rw-3)],delta))
                                    rw++;
                                if(rw>=8)
                                    holes_eval(px,ew,w,h,(int)i,cand,1,
                                               delta,rw,&cs,&nc,&cap);
                            }
                        }
                    }
                    cand=prev[cand]; steps++;
                }
            }
        }
        prev[i]=head[hh]; head[hh]=(int32_t)i;
    }
    #undef HOLES_DIFF
    free(head); free(prev);
    if(!nc){ free(cs); free(ew); return NULL; }
    qsort(cs,nc,sizeof(HCand),holes_cand_cmp);
    uint8_t *used=calloc(n,1);
    LmPatch *patches=NULL; int np=0,pcap=0;
    long covered=0,exp_covered=0;
    int maxnp=hp_env_int("HP_HOLES_MAXNP",8192);
    for(size_t k=0;k<nc&&np<maxnp;k++){
        HCand c=cs[k]; int x=c.i%w, y=c.i/w, ok=1;
        if(x+c.rw>w||y+c.hh>h) continue;
        for(int r=0;r<c.hh&&ok;r++)
            for(int q=0;q<c.rw;q++)
                if(used[c.i+(size_t)r*w+q]){ ok=0; break; }
        if(!ok) continue;
        for(int r=0;r<c.hh;r++)
            memset(used+c.i+(size_t)r*w,1,c.rw);
        if(np>=pcap){ pcap=pcap?pcap*2:256;
                      patches=realloc(patches,pcap*sizeof(LmPatch)); }
        LmPatch *P=&patches[np++];
        memset(P,0,sizeof(*P));
        P->i=c.i; P->rw=c.rw; P->hh=c.hh; P->dist=c.dist;
        memcpy(P->delta,c.delta,4);
        P->shear=c.shear; P->mirror=c.mirror;
    }
    free(cs); free(used);
    if(!np){ free(patches); free(ew); return NULL; }
    for(int a=1;a<np;a++){ LmPatch t=patches[a]; int b=a-1;
        while(b>=0&&patches[b].i>t.i){ patches[b+1]=patches[b]; b--; }
        patches[b+1]=t; }
    uint8_t *mask=calloc(n,1);
    for(int k=0;k<np;k++){
        LmPatch *P=&patches[k];
        for(int r=0;r<P->hh;r++) for(int q=0;q<P->rw;q++){
            size_t dst=(size_t)P->i+(size_t)r*w+q;
            long src=(long)P->i-P->dist+(long)r*w+(long)P->shear*r+
                     (P->mirror?P->rw-1-q:q);
            if(src>=0&&src<(long)n&&
               px[dst]==holes_add_delta(px[src],P->delta)){
                mask[dst]=1; covered++;
                if(ew[dst]>=8)exp_covered++;
            }
        }
    }
    free(ew);
    g_lm_patches=patches; g_lm_npatches=np;
    fprintf(stderr,"cand holes patches np=%d covered=%ld (%.3f) "
            "exp_covered=%ld\n",np,covered,(double)covered/(double)n,
            exp_covered);
    return mask;
}
static uint8_t *holes_wrap_flat2(uint8_t*p,size_t len,
                                 const uint8_t*blob,size_t blob_len,
                                 size_t*out_len){
    if(!blob||!blob_len){
        uint8_t *out=malloc(len+1); out[0]=0;
        memcpy(out+1,p,len); *out_len=len+1; return out;
    }
    size_t zcap=ZSTD_compressBound(blob_len);
    uint8_t *zb=malloc(zcap);
    size_t zl=ZSTD_compress(zb,zcap,blob,blob_len,19);
    int flag=1; const uint8_t *b=blob; size_t bl=blob_len;
    if(!ZSTD_isError(zl)&&zl<bl){ flag=2; b=zb; bl=zl; }
    uint8_t *out=malloc(len+5+bl);
    out[0]=(uint8_t)flag;
    uint32_t v=(uint32_t)bl; memcpy(out+1,&v,4);
    memcpy(out+5,b,bl);
    memcpy(out+5+bl,p,len);
    free(zb);
    *out_len=len+5+bl;
    return out;
}
static int holes_decode(const uint8_t*data,size_t len,
                        uint32_t*px,int w,int h){
    size_t n=(size_t)w*h;
    if(len<1) return 1;
    int flag=data[0]; size_t off=1;
    free(g_lm_patches); g_lm_patches=NULL; g_lm_npatches=0;
    if(flag){
        if(flag>2||len<5) return 1;
        uint32_t bl; memcpy(&bl,data+1,4); off=5;
        if(off+bl>len) return 1;
        uint8_t *blob=NULL; size_t blob_len=0;
        if(flag==2){
            unsigned long long ol=
                ZSTD_getFrameContentSize(data+off,bl);
            if(ol>64u*1024*1024||ol<3) return 1;
            blob=malloc(ol);
            if(ZSTD_isError(ZSTD_decompress(blob,ol,data+off,bl))){
                free(blob); return 1; }
            blob_len=(size_t)ol;
        } else { blob=malloc(bl?bl:1);
                 memcpy(blob,data+off,bl); blob_len=bl; }
        off+=bl;
        if(blob_len<3||(blob[2]!=2&&blob[2]!=3)){
            free(blob); return 1; }
        int ver=blob[2];
        int np=blob[0]|(blob[1]<<8);
        if(np>8192||blob_len<3+(size_t)np*20){ free(blob); return 1; }
        g_lm_patches=malloc(sizeof(LmPatch)*(np?np:1));
        uint8_t *rect_used=calloc(n?n:1,1);
        for(int k=0;k<np;k++){
            const uint8_t *rec=blob+3+(size_t)k*20;
            uint16_t v[6]; memcpy(v,rec,12);
            int x=v[0],y=v[1],rw=v[2],hh=v[3];
            int dx=(int16_t)v[4], dy=v[5];
            int shear=(int8_t)rec[16], mirror=rec[17];
            long dist=(long)dy*w+dx;
            long src_base=(long)y*w+x-dist;
            int bad=rw<1||hh<1||rw>512||hh>256||x+rw>w||y+hh>h||
                    dist<1||shear<-1||shear>1||mirror>1||
                    (mirror&&(src_base<0||src_base/w+hh>y||
                              src_base%w+rw>w))||(mirror&&shear!=0);
            long i=(long)y*w+x;
            if(!bad){
                for(int r=0;r<hh&&!bad;r++){
                    long src0=i-dist+(long)r*w+(long)shear*r;
                    long lo=src0, hi=src0+rw-1;
                    if(lo<0||hi>=(long)n) bad=1;
                    /* source must be decoded before dest pixel:
                       src index < dest index for every q (mirror
                       exempt: dy>=hh puts source rows above) */
                    if(!mirror&&src0>=i+(long)r*w) bad=1;
                    for(int q=0;q<rw;q++)
                        if(rect_used[i+(long)r*w+q]) bad=1;
                }
            }
            if(bad){ if(getenv("HP_HOLES_DEBUG"))
                fprintf(stderr,"holes bad patch k=%d x=%d y=%d rw=%d hh=%d dx=%d dy=%d dist=%ld shear=%d mirror=%d\n",k,x,y,rw,hh,dx,dy,dist,shear,mirror);
                     free(blob); free(rect_used);
                     free(g_lm_patches); g_lm_patches=NULL;
                     return 1; }
            for(int r=0;r<hh;r++)
                memset(rect_used+i+(size_t)r*w,1,rw);
            LmPatch *P=&g_lm_patches[k];
            memset(P,0,sizeof(*P));
            P->i=(int)i; P->rw=rw; P->hh=hh; P->dist=(int)dist;
            memcpy(P->delta,rec+12,4);
            P->shear=(int8_t)shear; P->mirror=(uint8_t)mirror;
        }
        free(rect_used);
        g_lm_npatches=np;
        if(ver==2){
            const uint8_t *mb=blob+3+(size_t)np*20;
            size_t need=0;
            for(int k=0;k<np;k++)
                need+=(size_t)(g_lm_patches[k].rw*
                        g_lm_patches[k].hh+7)/8;
            if(blob_len<3+(size_t)np*20+need){
                free(blob); free(g_lm_patches); g_lm_patches=NULL;
                g_lm_npatches=0; return 1; }
            g_patch_covered=calloc(n?n:1,1);
            size_t bitpos=0;
            for(int k=0;k<np;k++){
                LmPatch *P=&g_lm_patches[k];
                for(int r=0;r<P->hh;r++)
                    for(int q=0;q<P->rw;q++){
                        if((mb[bitpos>>3]>>(bitpos&7))&1)
                            g_patch_covered[P->i+(size_t)r*w+q]=1;
                        bitpos++;
                    }
                bitpos=(bitpos+7)&~(size_t)7;
            }
        }
        free(blob);
    }
    g_lm_mtfpx=1;
    int rc=flat2_decode(data+off,len-off,px,w,h);
    g_lm_mtfpx=0;
    free(g_lm_patches); g_lm_patches=NULL; g_lm_npatches=0;
    free(g_patch_covered); g_patch_covered=NULL;
    return rc;
}
