/* HoloPress v7 video: motion-compensated residuals with intra contexts.
   Keyframe: MED + gradient contexts. Inter: 16x16 blocks, split to 8x8,
   modes SKIP / COPY(MV exact) / MC(MV+residual) / INTRA(MED residual).
   Residuals in YCoCg-R + alpha planes, adaptive binary arithmetic,
   contexts = channel x pred-gradient bucket x neighbor-residual bucket.
   Entropy defaults (measured on alpha24, see HP_* env toggles):
   probs persist across frames (reset on keyframe), intra/MC separate
   residual contexts, sign ctx = left/top/diag/top-right neighbor residual
   signs (+abs>1 split), remainder ctx per (exp,bit-pos), magnitude ctx
   split by sign, grad12 x res8 buckets (nr=max neighbor), nonzero-pattern
   ctx, neighbor-alpha ctx, abs==1 flag, adapt rate 1/16, MV pred-mag +
   neighbor MV ctx, mode/split neighbor-mode ctx. All packed in header.
   Alpha exact by default; --visual zeroes RGB under alpha=0 (FAILs exact
   hash by design, like WebP). Usage:
     holopress7 e W H [--visual] < raw.rgba.frames > out.hp7
     holopress7 d < in.hp7 > raw.rgba.frames
   gcc -O3 -march=native -o holopress7 holopress7.c -lm */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#define INL static inline __attribute__((always_inline))

static int W,H,SW,SH,VISUAL=0;
static int MINB=4; static int TOPB=32; static int GOP=0;
static int XFORM=1; /*1=subtract-green 0=YCoCg-R*/ static int PAETH=1; /* min block size, env HP_MINB */

/* ---------- adaptive binary range coder ---------- */
typedef struct{ uint8_t*buf; size_t cap,len; uint64_t low; uint32_t range; int cache,cache_n; }Enc;
static void enc_init(Enc*e){ e->cap=1<<20; e->buf=malloc(e->cap); e->len=0; e->low=0; e->range=0xFFFFFFFFu; e->cache=0; e->cache_n=1; }
INL void enc_byte(Enc*e,uint8_t b){ if(e->len>=e->cap){e->cap*=2;e->buf=realloc(e->buf,e->cap);} e->buf[e->len++]=b; }
static void enc_shift(Enc*e){
  if(e->low<0xFF000000u || (e->low>>32)){
    uint8_t temp=e->cache;
    do{ enc_byte(e,(uint8_t)(temp+(e->low>>32))); temp=0xFF; }while(--e->cache_n!=0);
    e->cache=(e->low>>24)&0xFF;
  }
  e->cache_n++;
  e->low=(e->low&0xFFFFFFu)<<8;
}
static int RATE=4; /* winner defaults below; env HP_* overrides, header flags mirror to decoder */ static int RATEV=0; static int RZ=0,RS=0,RE=0; /* per-model rates, 0=RATE */
INL int upd_amt_r(int p,int rate){ int a=p>>rate; if(rate==RATE&&RATEV){ if(RATEV==1)a+=(p>>(RATE+2)); else if(RATEV==2)a-=(p>>(RATE+3)); else if(RATEV==3)a+=(p>>(RATE+1)); if(a<1)a=1; } if(a>p-1)a=p>1?p-1:0; return a; }
INL void enc_bit_r(Enc*e,uint16_t*prob,int bit,int rate){
  uint32_t bound=(e->range>>11)*(*prob);
  if(bit){ e->low+=bound; e->range-=bound; *prob-=upd_amt_r(*prob,rate); }
  else { e->range=bound; *prob+=upd_amt_r(2048-*prob,rate); }
  while(e->range<0x01000000u){ e->range<<=8; enc_shift(e); }
}
static void enc_flush(Enc*e){ for(int i=0;i<5;i++) enc_shift(e); }
static void enc_bit(Enc*e,uint16_t*prob,int bit){ enc_bit_r(e,prob,bit,RATE); }
typedef struct{ const uint8_t*data; size_t len,pos; uint32_t low,range,code; }Dec;
INL uint8_t dec_byte(Dec*d){ return d->data[d->pos++]; } /* buf zero-padded by caller */
static void dec_init(Dec*d,const uint8_t*data,size_t len){ d->data=data;d->len=len;d->pos=0;d->low=0;d->range=0xFFFFFFFFu;d->code=0; for(int i=0;i<5;i++)d->code=(d->code<<8)|dec_byte(d); }
INL int dec_bit_r(Dec*d,uint16_t*prob,int rate){
  uint32_t bound=(d->range>>11)*(*prob);
  int bit;
  if(d->code-d->low>=bound){ bit=1; d->low+=bound; d->range-=bound; *prob-=upd_amt_r(*prob,rate); }
  else { bit=0; d->range=bound; *prob+=upd_amt_r(2048-*prob,rate); }
  while(d->range<0x01000000u){ d->range<<=8; d->low<<=8; d->code=(d->code<<8)|dec_byte(d); }
  return bit;
}

static int dec_bit(Dec*d,uint16_t*prob){ return dec_bit_r(d,prob,RATE); }
/* ---------- probability models ---------- */
#define NCH 4
/* entropy levers (env HP_* on encode, packed in hdr[3]>>8 for decoder) */
static int PERSIST=1,SEP=1,REM=3,SIGNCTX=4,FINE=3,MVCTX=1,ANCTX=1,ONE=1,RICE=0,INITB=0,NZCTX=1,SIGNMAG=1,REMX=0,EXPSIGN=1,SIGNRED=0,ONECTX=0,MODECTX=1,MVX2=1,SPLITCTX=1,NRMAX=1,GMAX=0;
static int ACTX=1; static int RESPRED=0;
static int NG=8,NRB=4,NAC=3;
static int NZF=4,S_C=0,S_G=0,S_R=0;
static uint16_t*PROB=0; static int CST=0,O_ONE=1,O_SIGN=0,O_EXP=0,O_REM=0,SDIM=162,ODIM=1,RDIM=320;
static uint8_t GTAB[1025],RTAB[1025];
static int grad_bucket2_slow(int g);
static int res_bucket2_slow(int r);
static void ctx_dims(void){ NG=(FINE==1||FINE==3)?12:FINE==2?16:8; NRB=FINE==1?6:(FINE==2||FINE==3)?8:4; NAC=ANCTX==2?12:ANCTX?6:3;
  NZF=NZCTX==2?8:NZCTX?4:1; S_R=NAC*NZF; S_G=NRB*S_R; S_C=NG*S_G;
  for(int i=0;i<1025;i++){GTAB[i]=grad_bucket2_slow(i);RTAB[i]=res_bucket2_slow(i);}
  SDIM=SIGNCTX==5?486:162; ODIM=ONECTX?81:1; RDIM=REMX?512:(EXPSIGN?320:64);
  O_ONE=1; O_SIGN=1+ODIM; O_EXP=O_SIGN+SDIM; O_REM=O_EXP+24; CST=O_REM+RDIM;
  free(PROB); PROB=malloc((size_t)(3*NCH*S_C)*CST*2); }
#define NCTX_MAX (3*4*12*8*12*4) /* combos exceeding this abort in make_ctx */
/* interleaved per-ctx probs: [zero|one[ODIM]|sign[SDIM]|exp[24]|rem[RDIM]] */
#define PZ(ctx) (&PROB[(ctx)*CST])
#define PONE(ctx,i) (&PROB[(ctx)*CST+O_ONE+(i)])
#define PSIGN(ctx,i) (&PROB[(ctx)*CST+O_SIGN+(i)])
#define PEXP(ctx,i) (&PROB[(ctx)*CST+O_EXP+(i)])
#define PREM(ctx,i) (&PROB[(ctx)*CST+O_REM+(i)])
static int BIAS_A[NCTX_MAX],BIAS_N[NCTX_MAX]; static int USEBIAS=0;
static int RICE_A[NCTX_MAX],RICE_N[NCTX_MAX];
static uint16_t P_mode[16][3],P_split[12],P_mv[64][12],P_mvsign[256],P_mvzero[256],P_mvrem[64][12],P_resflag[2];
static uint16_t P_splittype[8][2],P_merge[8],P_mergeidx[2];
static void probs_init(void){
  int nctx=3*NCH*S_C; if(nctx>NCTX_MAX)nctx=NCTX_MAX;
  uint16_t iz=INITB?1400:1024;
  { size_t tot=(size_t)nctx*CST; uint32_t*p32=(uint32_t*)PROB;
    for(size_t i=0;i<tot/2;i++)p32[i]=0x04000400u;
    if(tot&1)PROB[tot-1]=1024;
    if(iz!=1024)for(int i=0;i<nctx;i++)PROB[(size_t)i*CST]=iz; }
  if(USEBIAS){memset(BIAS_A,0,nctx*4);memset(BIAS_N,0,nctx*4);}
  if(RICE)for(int i=0;i<nctx;i++){RICE_A[i]=2;RICE_N[i]=2;}
  for(int i=0;i<64;i++)for(int j=0;j<12;j++){P_mv[i][j]=1024;P_mvrem[i][j]=1024;} for(int i=0;i<256;i++){P_mvsign[i]=1024;P_mvzero[i]=1024;}
  for(int i=0;i<16;i++)for(int j=0;j<3;j++)P_mode[i][j]=1024;
  for(int i=0;i<12;i++)P_split[i]=1024;
  for(int i=0;i<8;i++){P_splittype[i][0]=P_splittype[i][1]=1024;P_merge[i]=1024;}
  P_mergeidx[0]=P_mergeidx[1]=1024;
  P_resflag[0]=P_resflag[1]=1024;
}
INL int sgn(int v){ return (v>0)-(v<0); }
INL int rice_k(int ctx){
  int mean=RICE_N[ctx]?RICE_A[ctx]/RICE_N[ctx]:0;
  if(RICE==2)mean=(mean*3)/2; if(RICE==3)mean/=2;
  int k=0; while(k<7&&((1<<(k+1))<=mean))k++; return k;
}
INL void rice_update(int ctx,int v){ RICE_A[ctx]+=v; if(++RICE_N[ctx]==128){RICE_A[ctx]>>=1;RICE_N[ctx]=64;} }
/* residual: 0 flag, [abs==1 flag], sign, magnitude (exp-golomb or Rice) */
INL int bias_corr(int ctx){ if(!USEBIAS||BIAS_N[ctx]==0)return 0; int n=BIAS_N[ctx]; int a=BIAS_A[ctx]; return a>=0?(a+n/2)/n:-((-a+n/2)/n); }
INL void bias_update(int ctx,int r){ if(!USEBIAS)return; BIAS_A[ctx]+=r; if(++BIAS_N[ctx]==64){BIAS_A[ctx]>>=1;BIAS_N[ctx]=32;} }
INL void enc_mag(Enc*e,int ctx,int v,int neg){ /* v>=0 */ int eo=(EXPSIGN&&neg)?12:0, ro=(EXPSIGN&&neg)?256:0;
  if(RICE){
    int k=rice_k(ctx); int q=v>>k;
    for(int i=0;i<q;i++)enc_bit_r(e,PEXP(ctx,eo+(i<11?i:11)),1,RE?RE:RATE);
    enc_bit_r(e,PEXP(ctx,eo+(q<11?q:11)),0,RE?RE:RATE);
    for(int i=k-1;i>=0;i--)enc_bit_r(e,PREM(ctx,ro+(REM==2?(k-1-i):i)),(v>>i)&1,RE?RE:RATE);
    rice_update(ctx,v); return;
  }
  int m=v+1, exp=0; while((1<<(exp+1))<=m)exp++;
  for(int i=0;i<exp;i++)enc_bit_r(e,PEXP(ctx,eo+(i<11?i:11)),1,RE?RE:RATE);
  enc_bit_r(e,PEXP(ctx,eo+(exp<11?exp:11)),0,RE?RE:RATE);
  int rem=m-(1<<exp);
  for(int i=exp-1;i>=0;i--){
    uint16_t*pr=REM?PREM(ctx,ro+(REM==1?i:REM==3?(REMX?((exp<15?exp:15)*16+(i<15?i:15)):((exp<7?exp:7)*8+(i<7?i:7))):(exp-1-i))):PEXP(ctx,eo+11);
    enc_bit_r(e,pr,(rem>>i)&1,RE?RE:RATE);
  }
}
INL int dec_mag(Dec*d,int ctx,int neg){ int eo=(EXPSIGN&&neg)?12:0, ro=(EXPSIGN&&neg)?256:0;
  if(RICE){
    int k=rice_k(ctx); int q=0;
    while(dec_bit_r(d,PEXP(ctx,eo+(q<11?q:11)),RE?RE:RATE))q++;
    int rem=0; for(int i=k-1;i>=0;i--)rem=(rem<<1)|dec_bit_r(d,PREM(ctx,ro+(REM==2?(k-1-i):i)),RE?RE:RATE);
    int v=(q<<k)|rem; rice_update(ctx,v); return v;
  }
  int exp=0; while(dec_bit_r(d,PEXP(ctx,eo+(exp<11?exp:11)),RE?RE:RATE))exp++;
  int rem=0;
  for(int i=exp-1;i>=0;i--){
    uint16_t*pr=REM?PREM(ctx,ro+(REM==1?i:REM==3?(REMX?((exp<15?exp:15)*16+(i<15?i:15)):((exp<7?exp:7)*8+(i<7?i:7))):(exp-1-i))):PEXP(ctx,eo+11);
    rem=(rem<<1)|dec_bit_r(d,pr,RE?RE:RATE);
  }
  return (1<<exp)+rem-1;
}
INL int sign_idx(int ls,int ts,int ds,int trs){ if(SIGNCTX==1)return (ls+1)*3+(ts+1); if(SIGNCTX==2)return ls+ts+2; if(SIGNCTX==3)return ((ls+1)*3+(ts+1))*3+(ds+1); if(SIGNCTX==4)return (((ls+1)*3+(ts+1))*3+(ds+1))*3+(trs+1); return 0; }
INL int grad_bucket2(int); static int res_bucket2(int);
INL int sign_ctx_red(int cls,int c,int g,int nr,int ac){ int b=(cls*NCH+c)*NAC+ac; if(SIGNRED==1)return b; if(SIGNRED==2)return b*NRB+res_bucket2(nr); if(SIGNRED==3)return b*NG+grad_bucket2(g); return 0; }
INL void enc_res(Enc*e,int ctx,int sctx,int r0,int ls,int ts,int ds,int trs,int ls2,int ts2){
  int r=r0-bias_corr(ctx); bias_update(ctx,r0);
  if(r==0){ enc_bit_r(e,PZ(ctx),0,RZ?RZ:RATE); return; }
  enc_bit_r(e,PZ(ctx),1,RZ?RZ:RATE);
  int m=r<0?-r:r;
  if(ONE)enc_bit_r(e,PONE(ctx,ONECTX?sign_idx(ls,ts,ds,trs):0),m==1,RZ?RZ:RATE);
  { int si=SIGNCTX==5?(((((ls+1)*3+(ts+1))*3+(ds+1))*3+(trs+1))*3+(ls2+1)):sign_idx(ls,ts,ds,trs); if(SIGNCTX==5&&ts2)si+=0; enc_bit_r(e,PSIGN(SIGNRED?sctx:ctx,si+((SIGNMAG&&ONE&&m>1)?(SIGNCTX==5?243:81):0)),r<0,RS?RS:RATE); }
  if(ONE&&m==1)return;
  enc_mag(e,ctx,ONE?m-2:m-1,r<0);
}
INL int dec_res(Dec*d,int ctx,int sctx,int ls,int ts,int ds,int trs,int ls2,int ts2){
  int corr=bias_corr(ctx);
  if(!dec_bit_r(d,PZ(ctx),RZ?RZ:RATE)){ bias_update(ctx,corr); return corr; }
  int isone=ONE?dec_bit_r(d,PONE(ctx,ONECTX?sign_idx(ls,ts,ds,trs):0),RZ?RZ:RATE):0;
  int si=SIGNCTX==5?(((((ls+1)*3+(ts+1))*3+(ds+1))*3+(trs+1))*3+(ls2+1)):sign_idx(ls,ts,ds,trs); int neg=dec_bit_r(d,PSIGN(SIGNRED?sctx:ctx,si+((SIGNMAG&&ONE&&!isone)?(SIGNCTX==5?243:81):0)),RS?RS:RATE);
  int m=isone?1:(dec_mag(d,ctx,neg)+(ONE?2:1));
  int r=(neg?-m:m)+corr; bias_update(ctx,r); return r;
}
INL void enc_mvcomp(Enc*e,int ctx,int zctx,int sctx,int v){
  if(v==0){enc_bit(e,MVX2?&P_mvzero[zctx]:&P_mv[ctx][0],0);return;}
  enc_bit(e,MVX2?&P_mvzero[zctx]:&P_mv[ctx][0],1);
  enc_bit(e,&P_mvsign[sctx],v<0);
  int m=v<0?-v:v,exp=0;while((1<<(exp+1))<=m)exp++;
  for(int i=0;i<exp;i++)enc_bit(e,&P_mv[ctx][1+(i<10?i:10)],1);
  enc_bit(e,&P_mv[ctx][1+(exp<10?exp:10)],0);
  int rem=m-(1<<exp);
  for(int i=exp-1;i>=0;i--){
    uint16_t*pr=REM?&P_mvrem[ctx][REM==1?i:(exp-1-i)]:&P_mv[ctx][11];
    enc_bit(e,pr,(rem>>i)&1);
  }
}
INL int dec_mvcomp(Dec*d,int ctx,int zctx,int sctx){
  if(!dec_bit(d,MVX2?&P_mvzero[zctx]:&P_mv[ctx][0]))return 0;
  int neg=dec_bit(d,&P_mvsign[sctx]);
  int exp=0;while(dec_bit(d,&P_mv[ctx][1+(exp<10?exp:10)]))exp++;
  int rem=0;
  for(int i=exp-1;i>=0;i--){
    uint16_t*pr=REM?&P_mvrem[ctx][REM==1?i:(exp-1-i)]:&P_mv[ctx][11];
    rem=(rem<<1)|dec_bit(d,pr);
  }
  int m=(1<<exp)+rem;return neg?-m:m;
}
INL int mv_ctx(int comp,int predcomp,int predmag,int depth){
  if(!MVCTX)return (predmag>8?1:0)+(comp?2:0);
  int a=predcomp<0?-predcomp:predcomp;
  int b=a==0?0:a<=2?1:a<=8?2:a<=32?3:4;
  if(MVCTX==1)return comp*8+b;
  return (depth<3?depth:3)*16+comp*8+b;
}

/* ---------- planes: YCoCg-R + A ---------- */
static void to_planes(const uint8_t*rgba,int16_t*pl[NCH]){
  if(SW==W){ /* fast path, rows padded by edge replication below if SH>H */
    for(int y=0;y<H;y++){ const uint8_t*p=rgba+(size_t)y*W*4; size_t o=(size_t)y*SW;
      int16_t*__restrict p0=pl[0]+o,*__restrict p1=pl[1]+o,*__restrict p2=pl[2]+o,*__restrict p3=pl[3]+o;
      if(XFORM==1)for(int x=0;x<W;x++){int r=p[4*x],g=p[4*x+1],b=p[4*x+2],a=p[4*x+3];
        if(VISUAL&&a==0){r=g=b=0;} p0[x]=g;p1[x]=r-g;p2[x]=b-g;p3[x]=a;}
      else for(int x=0;x<W;x++){int r=p[4*x],g=p[4*x+1],b=p[4*x+2],a=p[4*x+3];
        if(VISUAL&&a==0){r=g=b=0;} int co=r-b,t=b+(co>>1),cg=g-t;p0[x]=t+(cg>>1);p1[x]=co;p2[x]=cg;p3[x]=a;}
    }
    for(int y=H;y<SH;y++)for(int c=0;c<NCH;c++)memcpy(pl[c]+(size_t)y*SW,pl[c]+(size_t)(H-1)*SW,SW*2);
    return;
  }
  for(int y=0;y<SH;y++)for(int x=0;x<SW;x++){
    int sx=x<W?x:W-1, sy=y<H?y:H-1;
    const uint8_t*p=rgba+((size_t)sy*W+sx)*4;
    int r=p[0],g=p[1],b=p[2],a=p[3];
    if(VISUAL&&a==0){r=g=b=0;}
    size_t i=(size_t)y*SW+x;
    if(XFORM==1){ pl[0][i]=g; pl[1][i]=r-g; pl[2][i]=b-g; }
    else { int co=r-b, t=b+(co>>1), cg=g-t, yy=t+(cg>>1);
      pl[0][i]=yy; pl[1][i]=co; pl[2][i]=cg; }
    pl[3][i]=a;
  }
}
static void from_planes(int16_t*pl[NCH],uint8_t*rgba){
  if(SW==W){
    for(int y=0;y<H;y++){ uint8_t*p=rgba+(size_t)y*W*4; size_t o=(size_t)y*SW;
      const int16_t*__restrict p0=pl[0]+o,*__restrict p1=pl[1]+o,*__restrict p2=pl[2]+o,*__restrict p3=pl[3]+o;
      if(XFORM==1)for(int x=0;x<W;x++){int g=p0[x];p[4*x]=g+p1[x];p[4*x+1]=g;p[4*x+2]=g+p2[x];p[4*x+3]=p3[x];}
      else for(int x=0;x<W;x++){int yy=p0[x],co=p1[x],cg=p2[x];int t=yy-(cg>>1);int b=t-(co>>1);
        p[4*x]=b+co;p[4*x+1]=cg+t;p[4*x+2]=b;p[4*x+3]=p3[x];}
    }
    return;
  }
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){
    size_t i=(size_t)y*SW+x;
    int a=pl[3][i],r,g,b;
    if(XFORM==1){ g=pl[0][i]; r=g+pl[1][i]; b=g+pl[2][i]; }
    else { int yy=pl[0][i],co=pl[1][i],cg=pl[2][i];
      int t=yy-(cg>>1); g=cg+t; b=t-(co>>1); r=b+co; }
    uint8_t*p=rgba+((size_t)y*W+x)*4;
    p[0]=r; p[1]=g; p[2]=b; p[3]=a;
  }
}
INL int med3(int a,int b,int c){ int mn=a<b?a:b,mx=a>b?a:b; return c<mn?mn:(c>mx?mx:c); }
INL int ipred(int a,int b,int cc){ if(!PAETH)return med3(a,b,cc);
  int p=a+b-cc,pa=abs(p-a),pb=abs(p-b),pc=abs(p-cc);
  return (pa<=pb&&pa<=pc)?a:(pb<=pc?b:cc); }
INL int grad_bucket(int g){ return g==0?0:g==1?1:g<=3?2:g<=6?3:g<=12?4:g<=24?5:g<=48?6:7; }
INL int res_bucket(int r){ return r==0?0:r<=2?1:r<=8?2:3; }
static int grad_bucket2_slow(int g){
  if(FINE==1||FINE==3)return g==0?0:g==1?1:g==2?2:g<=4?3:g<=7?4:g<=11?5:g<=17?6:g<=26?7:g<=40?8:g<=64?9:g<=110?10:11;
  if(FINE==2)return g==0?0:g==1?1:g==2?2:g==3?3:g<=5?4:g<=8?5:g<=12?6:g<=18?7:g<=27?8:g<=40?9:g<=60?10:g<=90?11:g<=140?12:g<=220?13:g<=340?14:15;
  return grad_bucket(g);
}
static int res_bucket2_slow(int r){
  if(FINE==1)return r==0?0:r==1?1:r<=3?2:r<=7?3:r<=15?4:5;
  if(FINE==2||FINE==3)return r==0?0:r==1?1:r==2?2:r<=4?3:r<=7?4:r<=12?5:r<=24?6:7;
  return res_bucket(r);
}
INL int grad_bucket2(int g){ return GTAB[g>1024?1024:g]; }
INL int res_bucket2(int r){ return RTAB[r>1024?1024:r]; }
/* ac dimension: baseline = current-alpha class (RGB only).
   ANCTX: 6 classes incl. neighbor alpha; alpha channel gets neighbor ctx. */
INL int alpha_ctx(int c,int curA,int la,int ta){
  if(!ANCTX)return (ACTX&&c<3)?(curA==0?0:(curA==255?2:1)):0;
  if(ANCTX==2){
    if(c==3){
      if(la==0&&ta==0)return 0; if(la==255&&ta==255)return 1;
      if((la==0&&ta==255)||(la==255&&ta==0))return 2;
      if(la==0||ta==0)return 3; if(la==255||ta==255)return 4;
      if(la==ta)return 8;
      return (la<128&&ta<128)?5:(la>=128&&ta>=128)?6:7;
    }
    if(curA==0)return (la==0&&ta==0)?0:7;
    if(curA==255)return (la==255&&ta==255)?1:(la==0||ta==0)?8:2;
    if(la==0&&ta==0)return 9; if(la==255&&ta==255)return 10;
    return curA<64?3:curA<128?4:curA<192?5:6;
  }
  if(c==3){
    if(la==0&&ta==0)return 0;
    if(la==255&&ta==255)return 1;
    if(la==0||ta==0)return 2;
    if(la==255||ta==255)return 3;
    return (la+ta<256)?4:5;
  }
  if(curA==0)return (la==0&&ta==0)?0:5;
  if(curA==255)return (la==255&&ta==255)?2:1;
  return curA<128?3:4;
}
INL int make_ctx(int cls,int c,int g,int nr,int ac,int nz){
  return (cls*NCH+c)*S_C+grad_bucket2(g)*S_G+res_bucket2(nr)*S_R+ac*NZF+(NZCTX==2?nz:NZCTX?(nz&3):0);
}

/* residual cost estimate table (bits x16) */
static float RCOST[1024]; static int RCOSTI[1024];
static float RC0=0.25f,RC1=1.6f,RCL=1.0f;
static void rcost_init(void){ for(int i=0;i<1024;i++){ RCOST[i]= i==0?RC0:RC1+RCL*log2f((float)i); RCOSTI[i]=(int)(RCOST[i]*16+0.5f);} }
static float res_cost(int r){ int a=r<0?-r:r; return a<1024?RCOST[a]:RC1+RCL*log2f((float)a); }
static inline int res_costi(int r){ int a=r<0?-r:r; return a<1024?RCOSTI[a]:(int)((RC1+RCL*log2f((float)a))*16); }

/* ---------- intra frame ---------- */
static void enc_intra(Enc*e,int16_t*pl[NCH]){
  int16_t *res[NCH]; for(int c=0;c<NCH;c++)res[c]=calloc((size_t)SW*SH,2);
  for(int y=0;y<SH;y++)for(int x=0;x<SW;x++){
    size_t i=(size_t)y*SW+x;
    for(int cidx=0;cidx<NCH;cidx++){ int c=(cidx==0?3:cidx-1);
      int a=x?pl[c][i-1]:0, b=y?pl[c][i-SW]:0, cc=(x&&y)?pl[c][i-SW-1]:0;
      int pred=(x&&y)?ipred(a,b,cc):(x?a:(y?b:0));
      int r=pl[c][i]-pred; res[c][i]=r;
      int g=GMAX?(abs(a-b)>abs(b-cc)?abs(a-b):abs(b-cc)):abs(a-b)+abs(b-cc);
      int nrl=x?abs(res[c][i-1]):0,nrt=y?abs(res[c][i-SW]):0; int nr=NRMAX?(nrl>nrt?nrl:nrt):nrl+nrt;
      int la=x?pl[3][i-1]:(c<3?pl[3][i]:0), ta=y?pl[3][i-SW]:(c<3?pl[3][i]:0);
      int ac=alpha_ctx(c,(c<3)?pl[3][i]:0,la,ta);
      int cls=(SEP==2||SEP==3)?2:(SEP==1?1:0);
      int ctx=make_ctx(cls,c,g,nr,ac,(x&&res[c][i-1]!=0)+2*(y&&res[c][i-SW]!=0)+4*((x&&y)&&res[c][i-SW-1]!=0));
      enc_res(e,ctx,sign_ctx_red(cls,c,g,nr,ac),r,sgn(x?res[c][i-1]:0),sgn(y?res[c][i-SW]:0),sgn((x&&y)?res[c][i-SW-1]:0),sgn((y&&x+1<SW)?res[c][i-SW+1]:0),sgn(x>=2?res[c][i-2]:0),0);
    }
  }
  for(int c=0;c<NCH;c++)free(res[c]);
}
static void dec_intra(Dec*d,int16_t*pl[NCH]){
  int16_t *res[NCH]; for(int c=0;c<NCH;c++)res[c]=calloc((size_t)SW*SH,2);
  for(int y=0;y<SH;y++)for(int x=0;x<SW;x++){
    size_t i=(size_t)y*SW+x;
    for(int cidx=0;cidx<NCH;cidx++){ int c=(cidx==0?3:cidx-1);
      int a=x?pl[c][i-1]:0, b=y?pl[c][i-SW]:0, cc=(x&&y)?pl[c][i-SW-1]:0;
      int pred=(x&&y)?ipred(a,b,cc):(x?a:(y?b:0));
      int g=GMAX?(abs(a-b)>abs(b-cc)?abs(a-b):abs(b-cc)):abs(a-b)+abs(b-cc);
      int nrl=x?abs(res[c][i-1]):0,nrt=y?abs(res[c][i-SW]):0; int nr=NRMAX?(nrl>nrt?nrl:nrt):nrl+nrt;
      int la=x?pl[3][i-1]:0, ta=y?pl[3][i-SW]:0;
      if(c<3){ if(!x)la=pl[3][i]; if(!y)ta=pl[3][i]; }
      int ac=alpha_ctx(c,(c<3)?pl[3][i]:0,la,ta);
      int cls=(SEP==2||SEP==3)?2:(SEP==1?1:0);
      int ctx=make_ctx(cls,c,g,nr,ac,(x&&res[c][i-1]!=0)+2*(y&&res[c][i-SW]!=0)+4*((x&&y)&&res[c][i-SW-1]!=0));
      int r=dec_res(d,ctx,sign_ctx_red(cls,c,g,nr,ac),sgn(x?res[c][i-1]:0),sgn(y?res[c][i-SW]:0),sgn((x&&y)?res[c][i-SW-1]:0),sgn((y&&x+1<SW)?res[c][i-SW+1]:0),sgn(x>=2?res[c][i-2]:0),0); res[c][i]=r; pl[c][i]=pred+r;
    }
  }
  for(int c=0;c<NCH;c++)free(res[c]);
}

/* ---------- inter frame ---------- */
static int16_t *CUR[NCH],*PREV[NCH],*RES[NCH];
static int *MVX,*MVY; /* per 8x8 cell */
static int8_t *MODECELL;
static int CW,CHh; /* cells */
static int gmvx,gmvy; /* median MV of prev frame */

static float block_sad(int bx,int by,int bs,int mvx,int mvy,int step){
  float s=0;
  static const float wgt[NCH]={2,1,1,2};
  for(int y=0;y<bs;y+=step){
    int cy=by+y, py=cy+mvy; if(py<0)py=0; if(py>=SH)py=SH-1;
    for(int x=0;x<bs;x+=step){
      int cx=bx+x, px=cx+mvx; if(px<0)px=0; if(px>=SW)px=SW-1;
      size_t ci=(size_t)cy*SW+cx, pi=(size_t)py*W+px;
      for(int c=0;c<NCH;c++) s+=wgt[c]*abs(CUR[c][ci]-PREV[c][pi]);
    }
  }
  return s;
}
static float block_res_cost(int bx,int by,int bs,int mvx,int mvy,int intra){
  float s=0;
  for(int y=0;y<bs;y++)for(int x=0;x<bs;x++){
    int cx=bx+x, cy=by+y; size_t ci=(size_t)cy*SW+cx;
    for(int c=0;c<NCH;c++){
      int pred;
      if(intra){
        int a=cx?CUR[c][ci-1]:0,b=cy?CUR[c][ci-SW]:0,cc=(cx&&cy)?CUR[c][ci-SW-1]:0;
        pred=(cx&&cy)?ipred(a,b,cc):(cx?a:(cy?b:0));
      } else {
        int px=cx+mvx,py=cy+mvy; if(px<0)px=0;if(px>=SW)px=SW-1;if(py<0)py=0;if(py>=SH)py=SH-1;
        pred=PREV[c][(size_t)py*W+px];
      }
      s+=res_cost(CUR[c][ci]-pred);
    }
  }
  return s;
}
static int block_exact(int bx,int by,int bs,int mvx,int mvy){
  for(int y=0;y<bs;y++)for(int x=0;x<bs;x++){
    int cx=bx+x,cy=by+y,px=cx+mvx,py=cy+mvy;
    if(px<0||px>=SW||py<0||py>=SH)return 0;
    size_t ci=(size_t)cy*SW+cx,pi=(size_t)py*W+px;
    for(int c=0;c<NCH;c++)if(CUR[c][ci]!=PREV[c][pi])return 0;
  }
  return 1;
}
static void mv_predictor(int bx,int by,int bs,int*px,int*py){
  int cx=bx/8,cy=by/8;
  int cand[3][2]; int n=0;
  if(cx>0){cand[n][0]=MVX[cy*CW+cx-1];cand[n][1]=MVY[cy*CW+cx-1];n++;}
  if(cy>0){cand[n][0]=MVX[(cy-1)*CW+cx];cand[n][1]=MVY[(cy-1)*CW+cx];n++;}
  if(cy>0&&cx+bs/8<CW){cand[n][0]=MVX[(cy-1)*CW+cx+bs/8];cand[n][1]=MVY[(cy-1)*CW+cx+bs/8];n++;}
  if(n==0){*px=gmvx;*py=gmvy;return;}
  if(n<3){*px=cand[0][0];*py=cand[0][1];return;}
  int xs[3]={cand[0][0],cand[1][0],cand[2][0]},ys[3]={cand[0][1],cand[1][1],cand[2][1]};
  *px=med3(xs[0],xs[1],xs[2]); *py=med3(ys[0],ys[1],ys[2]);
}
/* diamond search around best candidate */
static void motion_search(int bx,int by,int bs,int*omvx,int*omvy){
  int px,py; mv_predictor(bx,by,bs,&px,&py);
  int cand[][2]={{0,0},{px,py},{gmvx,gmvy}};
  int bxv=0,byv=0; float bsad=1e30f;
  for(int i=0;i<3;i++){
    float s=block_sad(bx,by,bs,cand[i][0],cand[i][1],2);
    if(s<bsad){bsad=s;bxv=cand[i][0];byv=cand[i][1];}
  }
  /* coarse grid +-32 step 8 if still bad */
  if(bsad>bs*bs*2.0f){
    for(int dy=-32;dy<=32;dy+=8)for(int dx=-32;dx<=32;dx+=8){
      float s=block_sad(bx,by,bs,dx,dy,2);
      if(s<bsad){bsad=s;bxv=dx;byv=dy;}
    }
  }
  static const int dia[][2]={{0,-2},{-2,0},{2,0},{0,2},{-1,-1},{1,-1},{-1,1},{1,1}};
  for(int iter=0;iter<24;iter++){
    int improved=0;
    int step=(iter<8)?4:(iter<16?2:1);
    for(int i=0;i<8;i++){
      int nx=bxv+dia[i][0]*step/2, ny=byv+dia[i][1]*step/2;
      if(nx==bxv&&ny==byv)continue;
      float s=block_sad(bx,by,bs,nx,ny,2);
      if(s<bsad){bsad=s;bxv=nx;byv=ny;improved=1;}
    }
    if(!improved&&step==1)break;
  }
  *omvx=bxv;*omvy=byv;
}

enum{M_SKIP=0,M_COPY=1,M_MC=2,M_INTRA=3};
typedef struct{int mode,mvx,mvy;float cost;}BDec;
static BDec decide_block(int bx,int by,int bs){
  BDec d; d.mvx=d.mvy=0;
  float best=1e30f; int bmode=M_INTRA;
  if(block_exact(bx,by,bs,0,0)){ d.mode=M_SKIP;d.cost=1;return d; }
  int mvx,mvy; motion_search(bx,by,bs,&mvx,&mvy);
  d.mvx=mvx;d.mvy=mvy;
  int px,py; mv_predictor(bx,by,bs,&px,&py);
  float mvcost=2.0f+res_cost(mvx-px)*0.7f+res_cost(mvy-py)*0.7f;
  if((mvx||mvy)&&block_exact(bx,by,bs,mvx,mvy)){ d.mode=M_COPY;d.cost=2+mvcost;return d; }
  float mc=mvcost+block_res_cost(bx,by,bs,mvx,mvy,0);
  float intra=2.0f+block_res_cost(bx,by,bs,0,0,1);
  /* zero-MV residual (no MV bits) */
  float z=1.5f+block_res_cost(bx,by,bs,0,0,0);
  best=mc;bmode=M_MC;
  if(intra<best){best=intra;bmode=M_INTRA;}
  if(z<best){best=z;bmode=M_MC;d.mvx=0;d.mvy=0;}
  d.mode=bmode;d.cost=best;
  if(bmode==M_INTRA){d.mvx=0;d.mvy=0;}
  return d;
}
static void enc_residual_block(Enc*e,int bx,int by,int bs,int mvx,int mvy,int intra){
  for(int y=0;y<bs;y++)for(int x=0;x<bs;x++){
    int cx=bx+x,cy=by+y; size_t ci=(size_t)cy*SW+cx;
    for(int cidx=0;cidx<NCH;cidx++){ int c=(cidx==0?3:cidx-1);
      int pred,g;
      if(intra){
        int a=cx?CUR[c][ci-1]:0,b=cy?CUR[c][ci-SW]:0,cc=(cx&&cy)?CUR[c][ci-SW-1]:0;
        pred=(cx&&cy)?ipred(a,b,cc):(cx?a:(cy?b:0));
        g=GMAX?(abs(a-b)>abs(b-cc)?abs(a-b):abs(b-cc)):abs(a-b)+abs(b-cc);
      }else{
        int px=cx+mvx,py=cy+mvy; if(px<0)px=0;if(px>=SW)px=SW-1;if(py<0)py=0;if(py>=SH)py=SH-1;
        size_t pi=(size_t)py*W+px;
        pred=PREV[c][pi];
        int a=px?PREV[c][pi-1]:pred, b=py?PREV[c][pi-SW]:pred;
        g=GMAX?(abs(a-pred)>abs(b-pred)?abs(a-pred):abs(b-pred)):abs(a-pred)+abs(b-pred);
      }
      if(RESPRED)pred+=(((cx?RES[c][ci-1]:0)+(cy?RES[c][ci-SW]:0))+2)>>2;
      int r=CUR[c][ci]-pred; RES[c][ci]=r;
      int nrl=cx?abs(RES[c][ci-1]):0,nrt=cy?abs(RES[c][ci-SW]):0; int nr=NRMAX?(nrl>nrt?nrl:nrt):nrl+nrt;
      int la=cx?CUR[3][ci-1]:(c<3?CUR[3][ci]:0), ta=cy?CUR[3][ci-SW]:(c<3?CUR[3][ci]:0);
      int ac=alpha_ctx(c,(c<3)?CUR[3][ci]:0,la,ta);
      int cls=SEP==3?(intra?2:((mvx||mvy)?1:0)):(intra?(SEP?1:0):0);
      int ctx=make_ctx(cls,c,g,nr,ac,(cx&&RES[c][ci-1]!=0)+2*(cy&&RES[c][ci-SW]!=0)+4*((cx&&cy)&&RES[c][ci-SW-1]!=0));
      enc_res(e,ctx,sign_ctx_red(cls,c,g,nr,ac),r,sgn(cx?RES[c][ci-1]:0),sgn(cy?RES[c][ci-SW]:0),sgn((cx&&cy)?RES[c][ci-SW-1]:0),sgn((cy&&cx+1<SW)?RES[c][ci-SW+1]:0),sgn(cx>=2?RES[c][ci-2]:0),0);
    }
  }
}
INL int mode_ctx(int bx,int by,int depth){
  int d=depth<3?depth:3; if(!MODECTX)return d;
  int cx=bx/8,cy=by/8,nc=0;
  int lm=cx>0?MODECELL[cy*CW+cx-1]:-1, tm=cy>0?MODECELL[(cy-1)*CW+cx]:-1;
  int m=lm>=0?lm:tm;
  if(m>=0)nc=(m<=1?0:m==2?1:2)+1;
  return d+4*nc;
}
INL void mv_nb_ctx(int bx,int by,int comp,int pred,int base,int*zctx,int*sctx){
  *zctx=base; *sctx=base; if(!MVX2)return;
  int cx=bx/8,cy=by/8;
  int lv=cx>0?(comp?MVY[cy*CW+cx-1]:MVX[cy*CW+cx-1]):pred;
  int tv=cy>0?(comp?MVY[(cy-1)*CW+cx]:MVX[(cy-1)*CW+cx]):pred;
  int eq=(lv==pred)+(tv==pred);
  *zctx=base+16*eq;
  int ds=sgn(lv-pred)+sgn(tv-pred);
  *sctx=base+16*(ds+2);
}
INL int split_ctx(int bx,int by,int depth){
  int d=depth<2?depth:2; if(!SPLITCTX)return d;
  int cx=bx/8,cy=by/8,nc=0;
  int lm=cx>0?MODECELL[cy*CW+cx-1]:-1, tm=cy>0?MODECELL[(cy-1)*CW+cx]:-1;
  int m=lm>=0?lm:tm; if(m>=0)nc=(m<=1?0:m==2?1:2)+1;
  return d+3*nc;
}
static void enc_block(Enc*e,int bx,int by,int bs,int depth){
  BDec d;
  if(bs>MINB){
    BDec whole=decide_block(bx,by,bs);
    float sub=0;
    for(int dy=0;dy<bs;dy+=bs/2)for(int dx=0;dx<bs;dx+=bs/2)
      sub+=decide_block(bx+dx,by+dy,bs/2).cost+1.0f;
    if(sub<whole.cost){
      enc_bit(e,&P_split[split_ctx(bx,by,depth)],1);
      for(int dy=0;dy<bs;dy+=bs/2)for(int dx=0;dx<bs;dx+=bs/2)
        enc_block(e,bx+dx,by+dy,bs/2,depth+1);
      return;
    }
    enc_bit(e,&P_split[split_ctx(bx,by,depth)],0);
    d=whole;
  } else d=decide_block(bx,by,bs);
  int mctx=mode_ctx(bx,by,depth);
  enc_bit(e,&P_mode[mctx][0],d.mode>=2);
  if(d.mode>=2)enc_bit(e,&P_mode[mctx][1],d.mode==3);
  else enc_bit(e,&P_mode[mctx][2],d.mode==1);
  int px,py; mv_predictor(bx,by,bs,&px,&py);
  if(getenv("HP_DEBUG"))fprintf(stderr,"E %d %d bs%d mode%d mv%d,%d pred%d,%d\n",bx,by,bs,d.mode,d.mvx,d.mvy,px,py);
  for(int cy=by/8;cy<(by+bs)/8;cy++)for(int cx=bx/8;cx<(bx+bs)/8;cx++){
    MVX[cy*CW+cx]=d.mvx; MVY[cy*CW+cx]=d.mvy; MODECELL[cy*CW+cx]=d.mode;
  }
  if(d.mode==M_SKIP){ for(int c=0;c<NCH;c++)for(int y=0;y<bs;y++)memset(&RES[c][(size_t)(by+y)*SW+bx],0,bs*2); return; }
  if(d.mode==M_COPY||d.mode==M_MC){
    int pmag=abs(px)+abs(py); int zx,sx,zy,sy;
    mv_nb_ctx(bx,by,0,px,mv_ctx(0,px,pmag,depth),&zx,&sx);
    mv_nb_ctx(bx,by,1,py,mv_ctx(1,py,pmag,depth),&zy,&sy);
    enc_mvcomp(e,mv_ctx(0,px,pmag,depth),zx,sx,d.mvx-px);
    enc_mvcomp(e,mv_ctx(1,py,pmag,depth),zy,sy,d.mvy-py);
    if(d.mode==M_COPY){ for(int c=0;c<NCH;c++)for(int y=0;y<bs;y++)memset(&RES[c][(size_t)(by+y)*SW+bx],0,bs*2); return; }
    enc_residual_block(e,bx,by,bs,d.mvx,d.mvy,0);
  } else {
    enc_residual_block(e,bx,by,bs,0,0,1);
  }
}
static void dec_residual_block(Dec*d,int bx,int by,int bs,int mvx,int mvy,int intra){
  for(int y=0;y<bs;y++)for(int x=0;x<bs;x++){
    int cx=bx+x,cy=by+y; size_t ci=(size_t)cy*SW+cx;
    for(int cidx=0;cidx<NCH;cidx++){ int c=(cidx==0?3:cidx-1);
      int pred,g;
      if(intra){
        int a=cx?CUR[c][ci-1]:0,b=cy?CUR[c][ci-SW]:0,cc=(cx&&cy)?CUR[c][ci-SW-1]:0;
        pred=(cx&&cy)?ipred(a,b,cc):(cx?a:(cy?b:0));
        g=GMAX?(abs(a-b)>abs(b-cc)?abs(a-b):abs(b-cc)):abs(a-b)+abs(b-cc);
      }else{
        int px=cx+mvx,py=cy+mvy; if(px<0)px=0;if(px>=SW)px=SW-1;if(py<0)py=0;if(py>=SH)py=SH-1;
        size_t pi=(size_t)py*W+px;
        pred=PREV[c][pi];
        int a=px?PREV[c][pi-1]:pred, b=py?PREV[c][pi-SW]:pred;
        g=GMAX?(abs(a-pred)>abs(b-pred)?abs(a-pred):abs(b-pred)):abs(a-pred)+abs(b-pred);
      }
      int nrl=cx?abs(RES[c][ci-1]):0,nrt=cy?abs(RES[c][ci-SW]):0; int nr=NRMAX?(nrl>nrt?nrl:nrt):nrl+nrt;
      int la=cx?CUR[3][ci-1]:0, ta=cy?CUR[3][ci-SW]:0;
      if(c<3){ if(!cx)la=CUR[3][ci]; if(!cy)ta=CUR[3][ci]; }
      int ac=alpha_ctx(c,(c<3)?CUR[3][ci]:0,la,ta);
      int cls=SEP==3?(intra?2:((mvx||mvy)?1:0)):(intra?(SEP?1:0):0);
      int ctx=make_ctx(cls,c,g,nr,ac,(cx&&RES[c][ci-1]!=0)+2*(cy&&RES[c][ci-SW]!=0)+4*((cx&&cy)&&RES[c][ci-SW-1]!=0));
      if(RESPRED)pred+=(((cx?RES[c][ci-1]:0)+(cy?RES[c][ci-SW]:0))+2)>>2;
      int r=dec_res(d,ctx,sign_ctx_red(cls,c,g,nr,ac),sgn(cx?RES[c][ci-1]:0),sgn(cy?RES[c][ci-SW]:0),sgn((cx&&cy)?RES[c][ci-SW-1]:0),sgn((cy&&cx+1<SW)?RES[c][ci-SW+1]:0),sgn(cx>=2?RES[c][ci-2]:0),0); RES[c][ci]=r; CUR[c][ci]=pred+r;
    }
  }
}
static void dec_block(Dec*d,int bx,int by,int bs,int depth){
  if(bs>MINB){
    if(dec_bit(d,&P_split[split_ctx(bx,by,depth)])){
      for(int dy=0;dy<bs;dy+=bs/2)for(int dx=0;dx<bs;dx+=bs/2)
        dec_block(d,bx+dx,by+dy,bs/2,depth+1);
      return;
    }
  }
  int mctx=mode_ctx(bx,by,depth);
  int mode;
  if(dec_bit(d,&P_mode[mctx][0])) mode=dec_bit(d,&P_mode[mctx][1])?M_INTRA:M_MC;
  else mode=dec_bit(d,&P_mode[mctx][2])?M_COPY:M_SKIP;
  int mvx=0,mvy=0;
  if(mode==M_COPY||mode==M_MC){
    int px,py; mv_predictor(bx,by,bs,&px,&py);
    int pmag=abs(px)+abs(py); int zx,sx,zy,sy;
    mv_nb_ctx(bx,by,0,px,mv_ctx(0,px,pmag,depth),&zx,&sx);
    mv_nb_ctx(bx,by,1,py,mv_ctx(1,py,pmag,depth),&zy,&sy);
    mvx=px+dec_mvcomp(d,mv_ctx(0,px,pmag,depth),zx,sx);
    mvy=py+dec_mvcomp(d,mv_ctx(1,py,pmag,depth),zy,sy);
  }
  if(getenv("HP_DEBUG"))fprintf(stderr,"D %d %d bs%d mode%d mv%d,%d\n",bx,by,bs,mode,mvx,mvy);
  for(int cy=by/8;cy<(by+bs)/8;cy++)for(int cx=bx/8;cx<(bx+bs)/8;cx++){
    MVX[cy*CW+cx]=mvx; MVY[cy*CW+cx]=mvy; MODECELL[cy*CW+cx]=mode;
  }
  if(mode==M_SKIP||mode==M_COPY){
    if(SW==W&&bx+mvx>=0&&by+mvy>=0&&bx+bs+mvx<=SW&&by+bs+mvy<=SH){
      for(int c=0;c<NCH;c++)for(int y=0;y<bs;y++){
        memcpy(&CUR[c][(size_t)(by+y)*SW+bx],&PREV[c][(size_t)(by+y+mvy)*SW+bx+mvx],bs*2);
        memset(&RES[c][(size_t)(by+y)*SW+bx],0,bs*2);
      }
      return;
    }
    for(int y=0;y<bs;y++)for(int x=0;x<bs;x++){
      int cx=bx+x,cy=by+y,px=cx+mvx,py=cy+mvy;
      if(px<0)px=0;if(px>=SW)px=SW-1;if(py<0)py=0;if(py>=SH)py=SH-1;
      size_t ci=(size_t)cy*SW+cx,pi=(size_t)py*W+px;
      for(int c=0;c<NCH;c++){CUR[c][ci]=PREV[c][pi];RES[c][ci]=0;}
    }
    return;
  }
  dec_residual_block(d,bx,by,bs,mvx,mvy,mode==M_INTRA);
}
static int kth(int*a,int n,int k){ /* quickselect, returns a[k] as if sorted */
  int lo=0,hi=n-1;
  while(lo<hi){ int piv=a[(lo+hi)/2]; int i=lo,j=hi;
    while(i<=j){ while(a[i]<piv)i++; while(a[j]>piv)j--;
      if(i<=j){int t=a[i];a[i]=a[j];a[j]=t;i++;j--;} }
    if(k<=j)hi=j; else if(k>=i)lo=i; else break;
  }
  return a[k];
}
static int *PMVX=0,*PMVY=0; /* prev-frame MV grid (motion9 merge), half units */
static void update_gmv(void){
  int n=CW*CHh; int*tmp=malloc(n*4);
  memcpy(tmp,MVX,n*4); gmvx=kth(tmp,n,n/2);
  memcpy(tmp,MVY,n*4); gmvy=kth(tmp,n,n/2);
  free(tmp);
  if(PMVX){memcpy(PMVX,MVX,n*4);memcpy(PMVY,MVY,n*4);}
}
static void alloc_planes(int16_t*pl[NCH]){ for(int c=0;c<NCH;c++)pl[c]=malloc((size_t)SW*SH*2); }


/* ---------- motion9: DP partition tree merged from work-img lab ----------
   Quad + rect (H/V) splits, half-pel MVs (bilinear), min block 2, merge
   MV candidates (left/top/top-right/prev-frame), RD candidate selection.
   MVs in half units internally; coded diff /2 when !HALF. Grid cell 4x4.
   Residuals use v8 contexts/transform/Paeth. Enabled by HP9_MOTION=1,
   signaled hdr[2] bit31 + extra header word. Default off = v8 stream. */
static int MOTION9=0,HALF=1,RECT=1,MERGE=1,MAXASP=32,MODECTX9=0;
static int METRIC=1,CANDRD=1,PREVMV=1,COARSE=1,COARSEC=0,CRANGE=32,CSTEP=8,SSTEP=2,SMALLSTEP1=1,STEP1AREA=256,CANDNB=0,STATS9=0,SEARCHMIN=0;
static float SEARCHSKIP=8,SSKIPSAD=0; /* skip diamond/coarse if cand cost/px/ch < this (x16 units) */
static float MERGEBITS=2.5f,SIGSCALE=2.0f,SPLITPEN=16.0f,RECTPEN=8.0f,MVSCALE=1.0f,INTRABIAS=0,COARSETHR=-1,SADW=2.0f;
static float PRUNE=1; /* PRUNE: skip split search if leaf cost/px < PRUNE (0=off) */
static int PRUNESKIP=1;
static float envf9(const char*n,float d){const char*s=getenv(n);return s?atof(s):d;}
static int envi9(const char*n,int d){const char*s=getenv(n);return s?atoi(s):d;}
static long long *II_INTRA=0,*II_ZERO=0;
static void build_integrals(void){
  int W1=SW+1;
  if(!II_INTRA){II_INTRA=malloc((size_t)W1*(SH+1)*8);II_ZERO=malloc((size_t)W1*(SH+1)*8);}
  for(int x=0;x<=SW;x++){II_INTRA[x]=0;II_ZERO[x]=0;}
  for(int y=0;y<SH;y++){
    long long ri=0,rz=0;
    II_INTRA[(size_t)(y+1)*W1]=0;II_ZERO[(size_t)(y+1)*W1]=0;
    for(int x=0;x<SW;x++){
      size_t i=(size_t)y*SW+x; int si=0,sz=0;
      for(int c=0;c<NCH;c++){
        int a=x?CUR[c][i-1]:0,b=y?CUR[c][i-SW]:0,cc=(x&&y)?CUR[c][i-SW-1]:0;
        int pred=(x&&y)?ipred(a,b,cc):(x?a:(y?b:0));
        si+=res_costi(CUR[c][i]-pred);
        sz+=res_costi(CUR[c][i]-PREV[c][i]);
      }
      ri+=si;rz+=sz;
      II_INTRA[(size_t)(y+1)*W1+x+1]=II_INTRA[(size_t)y*W1+x+1]+ri;
      II_ZERO[(size_t)(y+1)*W1+x+1]=II_ZERO[(size_t)y*W1+x+1]+rz;
    }
  }
}
static float ii_rect(long long*II,int bx,int by,int bw,int bh){
  int W1=SW+1;
  long long v=II[(size_t)(by+bh)*W1+bx+bw]-II[(size_t)by*W1+bx+bw]-II[(size_t)(by+bh)*W1+bx]+II[(size_t)by*W1+bx];
  return (float)v/16.0f;
}
static inline int fdiv2(int v){ return v>=0?v/2:-((-v+1)/2); }
static inline int pred_val(int c,int cx,int cy,int mvx,int mvy){
  int px2=2*cx+mvx, py2=2*cy+mvy;
  if(px2<0)px2=0; if(px2>2*(SW-1))px2=2*(SW-1);
  if(py2<0)py2=0; if(py2>2*(SH-1))py2=2*(SH-1);
  int x0=px2>>1, y0=py2>>1, fx=px2&1, fy=py2&1;
  const int16_t*P=PREV[c]; size_t i=(size_t)y0*SW+x0;
  if(!fx&&!fy)return P[i];
  int x1=x0+((fx&&x0+1<SW)?1:0), y1=y0+((fy&&y0+1<SH)?1:0);
  if(fx&&!fy)return (P[i]+P[(size_t)y0*SW+x1]+1)>>1;
  if(!fx&&fy)return (P[i]+P[(size_t)y1*SW+x0]+1)>>1;
  return (P[i]+P[(size_t)y0*SW+x1]+P[(size_t)y1*SW+x0]+P[(size_t)y1*SW+x1]+2)>>2;
}
static void mv_predictor9(int bx,int by,int bw,int bh,int*px,int*py){
  (void)bh;
  int cx=bx/4,cy=by/4;
  int cand[3][2]; int n=0;
  if(cx>0){cand[n][0]=MVX[cy*CW+cx-1];cand[n][1]=MVY[cy*CW+cx-1];n++;}
  if(cy>0){cand[n][0]=MVX[(cy-1)*CW+cx];cand[n][1]=MVY[(cy-1)*CW+cx];n++;}
  if(cy>0&&cx+bw/4<CW){cand[n][0]=MVX[(cy-1)*CW+cx+bw/4];cand[n][1]=MVY[(cy-1)*CW+cx+bw/4];n++;}
  if(n==0){*px=gmvx;*py=gmvy;return;}
  if(n<3){*px=cand[0][0];*py=cand[0][1];return;}
  *px=med3(cand[0][0],cand[1][0],cand[2][0]);
  *py=med3(cand[0][1],cand[1][1],cand[2][1]);
}
static void commit_mv9(int bx,int by,int bw,int bh,int mvx,int mvy,int mode){
  for(int cy=by/4;cy<=(by+bh-1)/4;cy++)for(int cx=bx/4;cx<=(bx+bw-1)/4;cx++){
    MVX[cy*CW+cx]=mvx; MVY[cy*CW+cx]=mvy; MODECELL[cy*CW+cx]=mode;
  }
}
static int size_class9(int bw,int bh){
  int area=bw*bh, lg=0; while((1<<(lg+1))<=area)lg++;
  int sc=(10-lg)/2; if(sc<0)sc=0; if(sc>7)sc=7; return sc;
}
static float mv_bits9(int mvx,int mvy,int px,int py){
  int dx=mvx-px, dy=mvy-py;
  if(!HALF){dx/=2;dy/=2;}
  return MVSCALE*(res_cost(dx)+res_cost(dy));
}
static int block_search_cost9(int bx,int by,int bw,int bh,int mvx,int mvy,int step,int best){
  long s=0;
  if(!(mvx&1)&&!(mvy&1)){
    int dx=mvx/2, dy=mvy/2;
    if(bx+dx>=0&&by+dy>=0&&bx+bw+dx<=SW&&by+bh+dy<=SH){
      int w0=(int)(SADW*2), w1=2;
      for(int y=0;y<bh;y+=step){
        size_t ci=(size_t)(by+y)*SW+bx, pi=(size_t)(by+y+dy)*SW+bx+dx;
        if(METRIC){
          for(int x=0;x<bw;x+=step){
            s+=res_costi(CUR[0][ci+x]-PREV[0][pi+x])+res_costi(CUR[1][ci+x]-PREV[1][pi+x])
              +res_costi(CUR[2][ci+x]-PREV[2][pi+x])+res_costi(CUR[3][ci+x]-PREV[3][pi+x]);
          }
        }else{
          for(int x=0;x<bw;x+=step){
            s+=(long)w0*abs(CUR[0][ci+x]-PREV[0][pi+x])+(long)w1*abs(CUR[1][ci+x]-PREV[1][pi+x])
              +(long)w1*abs(CUR[2][ci+x]-PREV[2][pi+x])+(long)w0*abs(CUR[3][ci+x]-PREV[3][pi+x]);
          }
        }
        if(s>best)return best+1;
      }
      return (int)s;
    }
  }
  {
    int dx0=fdiv2(mvx),dy0=fdiv2(mvy),fx=mvx&1,fy=mvy&1;
    if(bx+dx0>=0&&by+dy0>=0&&bx+bw+dx0+fx<=SW&&by+bh+dy0+fy<=SH){
      int w0=(int)(SADW*2), w1=2; int wgt[4]; wgt[0]=w0;wgt[1]=w1;wgt[2]=w1;wgt[3]=w0;
      for(int y=0;y<bh;y+=step){
        size_t ci=(size_t)(by+y)*SW+bx, pi=(size_t)(by+y+dy0)*SW+bx+dx0;
        for(int x=0;x<bw;x+=step){
          for(int c=0;c<NCH;c++){
            const int16_t*P=PREV[c]; size_t j=pi+x; int pred;
            if(fx&&fy)pred=(P[j]+P[j+1]+P[j+SW]+P[j+SW+1]+2)>>2;
            else if(fx)pred=(P[j]+P[j+1]+1)>>1;
            else if(fy)pred=(P[j]+P[j+SW]+1)>>1;
            else pred=P[j];
            int d=CUR[c][ci+x]-pred;
            s+=METRIC?res_costi(d):(long)wgt[c]*abs(d);
          }
        }
        if(s>best)return best+1;
      }
      return (int)s;
    }
  }
  int w0=(int)(SADW*2), w1=2;
  for(int y=0;y<bh;y+=step){
    int cy=by+y;
    for(int x=0;x<bw;x+=step){
      int cx=bx+x; size_t ci=(size_t)cy*SW+cx;
      if(METRIC){
        for(int c=0;c<NCH;c++) s+=res_costi(CUR[c][ci]-pred_val(c,cx,cy,mvx,mvy));
      }else{
        s+= (long)w0*abs(CUR[0][ci]-pred_val(0,cx,cy,mvx,mvy))
          + (long)w1*abs(CUR[1][ci]-pred_val(1,cx,cy,mvx,mvy))
          + (long)w1*abs(CUR[2][ci]-pred_val(2,cx,cy,mvx,mvy))
          + (long)w0*abs(CUR[3][ci]-pred_val(3,cx,cy,mvx,mvy));
      }
      if(s>best)return best+1;
    }
  }
  return (int)s;
}
static float block_res_cost_lim9(int bx,int by,int bw,int bh,int mvx,int mvy,int intra,int step,float limit){
  if(step==1&&II_INTRA){
    if(intra)return ii_rect(II_INTRA,bx,by,bw,bh);
    if(mvx==0&&mvy==0)return ii_rect(II_ZERO,bx,by,bw,bh);
  }
  long s=0;
  if(!intra&&!(mvx&1)&&!(mvy&1)){
    int dx=mvx/2, dy=mvy/2;
    if(bx+dx>=0&&by+dy>=0&&bx+bw+dx<=SW&&by+bh+dy<=SH){
      long slim=limit>1e9f?(long)4e18:(long)(limit*16.0f/(step*step)); long ns=0;
      for(int y=0;y<bh;y+=step){
        size_t ci=(size_t)(by+y)*SW+bx, pi=(size_t)(by+y+dy)*SW+bx+dx;
        for(int x=0;x<bw;x+=step){ns++;
          s+=res_costi(CUR[0][ci+x]-PREV[0][pi+x])+res_costi(CUR[1][ci+x]-PREV[1][pi+x])
            +res_costi(CUR[2][ci+x]-PREV[2][pi+x])+res_costi(CUR[3][ci+x]-PREV[3][pi+x]);}
        if(s>slim&&s>ns*4*RCOSTI[0])return limit+1;
      }
      return (float)s/16.0f*(step*step);
    }
  }
  if(!intra){
    int dx0=fdiv2(mvx),dy0=fdiv2(mvy),fx=mvx&1,fy=mvy&1;
    if(bx+dx0>=0&&by+dy0>=0&&bx+bw+dx0+fx<=SW&&by+bh+dy0+fy<=SH){
      long slim=limit>1e9f?(long)4e18:(long)(limit*16.0f/(step*step)); long ns=0;
      for(int y=0;y<bh;y+=step){
        size_t ci=(size_t)(by+y)*SW+bx, pi=(size_t)(by+y+dy0)*SW+bx+dx0;
        for(int x=0;x<bw;x+=step){ns++;
          for(int c=0;c<NCH;c++){
            const int16_t*P=PREV[c]; size_t j=pi+x; int pred;
            if(fx&&fy)pred=(P[j]+P[j+1]+P[j+SW]+P[j+SW+1]+2)>>2;
            else if(fx)pred=(P[j]+P[j+1]+1)>>1;
            else if(fy)pred=(P[j]+P[j+SW]+1)>>1;
            else pred=P[j];
            s+=res_costi(CUR[c][ci+x]-pred);
          }
        }
        if(s>slim&&s>ns*4*RCOSTI[0])return limit+1;
      }
      return (float)s/16.0f*(step*step);
    }
  }
  { long slim=limit>1e9f?(long)4e18:(long)(limit*16.0f/(step*step)); long ns=0;
  for(int y=0;y<bh;y+=step){for(int x=0;x<bw;x+=step){ns++;
    int cx=bx+x, cy=by+y; size_t ci=(size_t)cy*SW+cx;
    for(int c=0;c<NCH;c++){
      int pred;
      if(intra){
        int a=cx?CUR[c][ci-1]:0,b=cy?CUR[c][ci-SW]:0,cc=(cx&&cy)?CUR[c][ci-SW-1]:0;
        pred=(cx&&cy)?ipred(a,b,cc):(cx?a:(cy?b:0));
      }else pred=pred_val(c,cx,cy,mvx,mvy);
      s+=res_costi(CUR[c][ci]-pred);
    }
  } if(s>slim&&s>ns*4*RCOSTI[0])return limit+1; }
  }
  return (float)s/16.0f*(step*step);
}
static float block_res_cost9(int bx,int by,int bw,int bh,int mvx,int mvy,int intra,int step){
  return block_res_cost_lim9(bx,by,bw,bh,mvx,mvy,intra,step,1e30f);
}
static int block_exact9(int bx,int by,int bw,int bh,int mvx,int mvy){
  if(!(mvx&1)&&!(mvy&1)){
    int dx=mvx/2, dy=mvy/2;
    if(bx+dx>=0&&by+dy>=0&&bx+bw+dx<=SW&&by+bh+dy<=SH){
      for(int c=0;c<NCH;c++)for(int y=0;y<bh;y++)
        if(memcmp(&CUR[c][(size_t)(by+y)*SW+bx],&PREV[c][(size_t)(by+y+dy)*SW+bx+dx],bw*2))return 0;
      return 1;
    }
  }
  for(int y=0;y<bh;y++)for(int x=0;x<bw;x++){
    int cx=bx+x,cy=by+y; size_t ci=(size_t)cy*SW+cx;
    for(int c=0;c<NCH;c++)if(CUR[c][ci]!=pred_val(c,cx,cy,mvx,mvy))return 0;
  }
  return 1;
}
static int last_int_mvx,last_int_mvy;
static void motion_search9(int bx,int by,int bw,int bh,int px,int py,int*omvx,int*omvy){
  int step=(SMALLSTEP1&&bw*bh<=STEP1AREA)?1:SSTEP;
  int cand[8][2]; int nc=0;
  cand[nc][0]=0;cand[nc][1]=0;nc++;
  cand[nc][0]=px;cand[nc][1]=py;nc++;
  cand[nc][0]=gmvx;cand[nc][1]=gmvy;nc++;
  if(PREVMV){int ci=(by/4)*CW+bx/4;cand[nc][0]=PMVX[ci];cand[nc][1]=PMVY[ci];nc++;}
  int cx=bx/4,cy=by/4;
  if(cx>0){cand[nc][0]=MVX[cy*CW+cx-1];cand[nc][1]=MVY[cy*CW+cx-1];nc++;}
  if(cy>0){cand[nc][0]=MVX[(cy-1)*CW+cx];cand[nc][1]=MVY[(cy-1)*CW+cx];nc++;}
  int bxv=0,byv=0,best=0x7fffffff;
  for(int i=0;i<nc;i++){
    int dup=0; for(int j=0;j<i;j++)if(cand[j][0]==cand[i][0]&&cand[j][1]==cand[i][1])dup=1;
    if(dup)continue;
    int s=block_search_cost9(bx,by,bw,bh,cand[i][0],cand[i][1],step,best);
    if(s<best){best=s;bxv=cand[i][0];byv=cand[i][1];}
  }
  if(SEARCHMIN&&bw*bh<=SEARCHMIN){last_int_mvx=bxv;last_int_mvy=byv;*omvx=bxv;*omvy=byv;return;}
  if(SEARCHSKIP>0&&METRIC&&best<SEARCHSKIP*bw*bh*4/(step*step)){last_int_mvx=bxv;last_int_mvy=byv;*omvx=bxv;*omvy=byv;return;}
  if(SSKIPSAD>0&&!METRIC&&best<SSKIPSAD*bw*bh/(step*step)){last_int_mvx=bxv;last_int_mvy=byv;*omvx=bxv;*omvy=byv;return;}
  float thr=(COARSETHR>=0?COARSETHR:(METRIC?16.0f:2.0f));
  long thrval=(long)(bw*bh*thr*(METRIC?1.0f:2.0f)*4.0f/(step*step));
  if(COARSE==2||(COARSE==1&&best>thrval)){
    int ccx=COARSEC==1?px:(COARSEC==2?bxv:0);
    int ccy=COARSEC==1?py:(COARSEC==2?byv:0);
    for(int dy=-CRANGE;dy<=CRANGE;dy+=CSTEP)for(int dx=-CRANGE;dx<=CRANGE;dx+=CSTEP){
      int nx=ccx+dx*2, ny=ccy+dy*2;
      int s=block_search_cost9(bx,by,bw,bh,nx,ny,step,best);
      if(s<best){best=s;bxv=nx;byv=ny;}
    }
  }
  static const int nb[8][2]={{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
  for(int scale=8;scale>=2;scale>>=1){
    for(int iter=0;iter<16;iter++){
      int improved=0;
      for(int i=0;i<8;i++){
        int nx=bxv+nb[i][0]*scale, ny=byv+nb[i][1]*scale;
        int s=block_search_cost9(bx,by,bw,bh,nx,ny,step,best-1);
        if(s<best){best=s;bxv=nx;byv=ny;improved=1;}
      }
      if(!improved)break;
    }
  }
  last_int_mvx=bxv;last_int_mvy=byv;
  if(HALF){
    for(int iter=0;iter<4;iter++){
      int improved=0;
      for(int i=0;i<8;i++){
        int nx=bxv+nb[i][0], ny=byv+nb[i][1];
        int s=block_search_cost9(bx,by,bw,bh,nx,ny,step,best-1);
        if(s<best){best=s;bxv=nx;byv=ny;improved=1;}
      }
      if(!improved)break;
    }
  }
  *omvx=bxv;*omvy=byv;
}
enum{S_NONE=0,S_QUAD=1,S_H=2,S_V=3};
typedef struct Node9{
  int bx,by,bw,bh,mode,mvx,mvy,split,nchild,merge;
  float cost;
  struct Node9*child[4];
}Node9;
static Node9 pool9[262144]; static int pool9_n;
static Node9*pool9_alloc(void){ if(pool9_n>=262144){fprintf(stderr,"pool9 full\n");exit(1);} Node9*n=&pool9[pool9_n++]; memset(n,0,sizeof(*n)); return n; }
static long stat9_mode[4],stat9_leaf[8],stat9_split[4];

static Node9*decide_leaf9(int bx,int by,int bw,int bh){
  Node9*d=pool9_alloc(); d->merge=-1; d->bx=bx;d->by=by;d->bw=bw;d->bh=bh;d->split=S_NONE;
  if(block_exact9(bx,by,bw,bh,0,0)){ d->mode=M_SKIP;d->cost=1.0f*SIGSCALE;commit_mv9(bx,by,bw,bh,0,0,M_SKIP);return d; }
  int px,py; mv_predictor9(bx,by,bw,bh,&px,&py);
  int mvx,mvy; motion_search9(bx,by,bw,bh,px,py,&mvx,&mvy);
  int cand[40][2]; int nc=0;
  cand[nc][0]=mvx;cand[nc][1]=mvy;nc++;
  if(HALF){cand[nc][0]=last_int_mvx;cand[nc][1]=last_int_mvy;nc++;}
  if(CANDRD){
    cand[nc][0]=px;cand[nc][1]=py;nc++;
    cand[nc][0]=0;cand[nc][1]=0;nc++;
    cand[nc][0]=gmvx;cand[nc][1]=gmvy;nc++;
    if(PREVMV){int ci=(by/4)*CW+bx/4;cand[nc][0]=PMVX[ci];cand[nc][1]=PMVY[ci];nc++;}
    {int cx=bx/4,cy=by/4;
     if(cx>0){cand[nc][0]=MVX[cy*CW+cx-1];cand[nc][1]=MVY[cy*CW+cx-1];nc++;}
     if(cy>0){cand[nc][0]=MVX[(cy-1)*CW+cx];cand[nc][1]=MVY[(cy-1)*CW+cx];nc++;}
     if(cy>0&&cx+bw/4<CW){cand[nc][0]=MVX[(cy-1)*CW+cx+bw/4];cand[nc][1]=MVY[(cy-1)*CW+cx+bw/4];nc++;}
     {int ci=cy*CW+cx;cand[nc][0]=PMVX[ci];cand[nc][1]=PMVY[ci];nc++;}}
    if(CANDNB){static const int nb[4][2]={{2,0},{-2,0},{0,2},{0,-2}};
      for(int i=0;i<4;i++){cand[nc][0]=mvx+nb[i][0];cand[nc][1]=mvy+nb[i][1];nc++;}
      if(CANDNB>=2){static const int hb[8][2]={{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
        for(int i=0;i<8;i++){cand[nc][0]=mvx+hb[i][0];cand[nc][1]=mvy+hb[i][1];nc++;}}}
  }else{
    cand[nc][0]=0;cand[nc][1]=0;nc++;
  }
  int estep=(bw*bh>64)?2:1;
  float best=1e30f; int bmode=M_MC,bmvx=mvx,bmvy=mvy,bmerge=-1;
  int nbv[4][2]; int nbok[4]={0,0,0,0};
  {int cx=bx/4,cy=by/4;
   if(cx>0){nbv[0][0]=MVX[cy*CW+cx-1];nbv[0][1]=MVY[cy*CW+cx-1];nbok[0]=1;}
   if(cy>0){nbv[1][0]=MVX[(cy-1)*CW+cx];nbv[1][1]=MVY[(cy-1)*CW+cx];nbok[1]=1;}
   if(cy>0&&cx+bw/4<CW){nbv[2][0]=MVX[(cy-1)*CW+cx+bw/4];nbv[2][1]=MVY[(cy-1)*CW+cx+bw/4];nbok[2]=1;}
   nbv[3][0]=PMVX[cy*CW+cx];nbv[3][1]=PMVY[cy*CW+cx];nbok[3]=1;}
  for(int i=0;i<nc;i++){
    int dup=0;for(int j=0;j<i;j++)if(cand[j][0]==cand[i][0]&&cand[j][1]==cand[i][1])dup=1;
    if(dup)continue;
    int cxv=cand[i][0],cyv=cand[i][1];
    float mb=mv_bits9(cxv,cyv,px,py);
    int mg=-1;
    if(MERGE)for(int k=0;k<4;k++)if(nbok[k]&&nbv[k][0]==cxv&&nbv[k][1]==cyv){mg=k;break;}
    float sig=mb*SIGSCALE; int usemerge=-1;
    if(mg>=0&&MERGEBITS<mb){sig=MERGEBITS*SIGSCALE;usemerge=mg;}
    float est=block_res_cost_lim9(bx,by,bw,bh,cxv,cyv,0,estep,best-2.0f*SIGSCALE-sig);
    float c=2.0f*SIGSCALE+sig+est;
    if(est<=bw*bh*4*RC0+0.01f && (cxv||cyv) && block_exact9(bx,by,bw,bh,cxv,cyv)){
      c=2.0f*SIGSCALE+sig;
      if(c<best){best=c;bmode=M_COPY;bmvx=cxv;bmvy=cyv;bmerge=usemerge;}
      continue;
    }
    if(c<best){
      float full=(estep>1)?block_res_cost_lim9(bx,by,bw,bh,cxv,cyv,0,1,best-2.0f*SIGSCALE-sig):est;
      float cf=2.0f*SIGSCALE+sig+full;
      if(cf<best){best=cf;bmode=M_MC;bmvx=cxv;bmvy=cyv;bmerge=usemerge;}
      else if(best>=1e29f){best=cf;bmode=M_MC;bmvx=cxv;bmvy=cyv;bmerge=usemerge;}
    }
  }
  float intra=(2.0f+INTRABIAS)*SIGSCALE+block_res_cost9(bx,by,bw,bh,0,0,1,1);
  if(intra<best){best=intra;bmode=M_INTRA;bmvx=0;bmvy=0;bmerge=-1;}
  d->mode=bmode;d->mvx=bmvx;d->mvy=bmvy;d->cost=best;d->merge=bmerge;
  commit_mv9(bx,by,bw,bh,bmvx,bmvy,bmode);
  return d;
}
static void commit_tree9(Node9*n){
  if(n->split==S_NONE){commit_mv9(n->bx,n->by,n->bw,n->bh,n->mvx,n->mvy,n->mode);return;}
  for(int i=0;i<n->nchild;i++)commit_tree9(n->child[i]);
}
typedef struct{int stamp,px,py;Node9*node;}CacheEnt9;
static CacheEnt9 cache9[64*64*7*7]; static int cache9_stamp=0,top9_bx,top9_by;
static int log2i9(int v){int l=0;while((1<<(l+1))<=v)l++;return l;}

static Node9*evaluate9(int bx,int by,int bw,int bh){
  int px,py; mv_predictor9(bx,by,bw,bh,&px,&py);
  int use_cache=(TOPB<=64);
  int ci=0;
  if(use_cache){
    int lx=bx-top9_bx, ly=by-top9_by;
    ci=((lx*64+ly)*7+log2i9(bw))*7+log2i9(bh);
    if(RECT&&cache9[ci].stamp==cache9_stamp&&cache9[ci].px==px&&cache9[ci].py==py){
      commit_tree9(cache9[ci].node);
      return cache9[ci].node;
    }
  }
  int cx0=bx/4,cy0=by/4,cw=(bx+bw-1)/4-cx0+1,ch=(by+bh-1)/4-cy0+1;
  int snapx[1024],snapy[1024]; int8_t snapm[1024];
  for(int y=0;y<ch;y++)for(int x=0;x<cw;x++){snapx[y*cw+x]=MVX[(cy0+y)*CW+cx0+x];snapy[y*cw+x]=MVY[(cy0+y)*CW+cx0+x];snapm[y*cw+x]=MODECELL[(cy0+y)*CW+cx0+x];}
  #define RESTORE9() for(int y=0;y<ch;y++)for(int x=0;x<cw;x++){MVX[(cy0+y)*CW+cx0+x]=snapx[y*cw+x];MVY[(cy0+y)*CW+cx0+x]=snapy[y*cw+x];MODECELL[(cy0+y)*CW+cx0+x]=snapm[y*cw+x];}
  Node9*leaf=decide_leaf9(bx,by,bw,bh);
  Node9*best=leaf;
  int prune=(PRUNESKIP&&(leaf->mode==M_SKIP||leaf->mode==M_COPY))
            ||(PRUNE>0&&leaf->cost<PRUNE*bw*bh);
  if(!prune){
    int canq=(bw>=2*MINB&&bh>=2*MINB);
    int canh=RECT&&bh>=2*MINB&&bw>=MINB&&bw<=MAXASP*(bh/2);
    int canv=RECT&&bw>=2*MINB&&bh>=MINB&&bh<=MAXASP*(bw/2);
    struct{int type;int rect[4][4];int n;}opts[3]; int no=0;
    if(canq){opts[no].type=S_QUAD;opts[no].n=4;
      opts[no].rect[0][0]=bx;opts[no].rect[0][1]=by;opts[no].rect[0][2]=bw/2;opts[no].rect[0][3]=bh/2;
      opts[no].rect[1][0]=bx+bw/2;opts[no].rect[1][1]=by;opts[no].rect[1][2]=bw/2;opts[no].rect[1][3]=bh/2;
      opts[no].rect[2][0]=bx;opts[no].rect[2][1]=by+bh/2;opts[no].rect[2][2]=bw/2;opts[no].rect[2][3]=bh/2;
      opts[no].rect[3][0]=bx+bw/2;opts[no].rect[3][1]=by+bh/2;opts[no].rect[3][2]=bw/2;opts[no].rect[3][3]=bh/2;no++;}
    if(canh){opts[no].type=S_H;opts[no].n=2;
      opts[no].rect[0][0]=bx;opts[no].rect[0][1]=by;opts[no].rect[0][2]=bw;opts[no].rect[0][3]=bh/2;
      opts[no].rect[1][0]=bx;opts[no].rect[1][1]=by+bh/2;opts[no].rect[1][2]=bw;opts[no].rect[1][3]=bh/2;no++;}
    if(canv){opts[no].type=S_V;opts[no].n=2;
      opts[no].rect[0][0]=bx;opts[no].rect[0][1]=by;opts[no].rect[0][2]=bw/2;opts[no].rect[0][3]=bh;
      opts[no].rect[1][0]=bx+bw/2;opts[no].rect[1][1]=by;opts[no].rect[1][2]=bw/2;opts[no].rect[1][3]=bh;no++;}
    for(int o=0;o<no;o++){
      RESTORE9();
      Node9*sn=pool9_alloc(); sn->bx=bx;sn->by=by;sn->bw=bw;sn->bh=bh;sn->split=opts[o].type;sn->nchild=opts[o].n;
      float c=(opts[o].type==S_QUAD?SPLITPEN:(RECTPEN>=0?RECTPEN:SPLITPEN/2));
      for(int i=0;i<opts[o].n;i++){
        sn->child[i]=evaluate9(opts[o].rect[i][0],opts[o].rect[i][1],opts[o].rect[i][2],opts[o].rect[i][3]);
        c+=sn->child[i]->cost;
        if(c>=best->cost)break; /* remaining children only add cost */
      }
      sn->cost=c;
      if(c<best->cost&&sn->child[opts[o].n-1])best=sn;
    }
  }
  RESTORE9();
  commit_tree9(best);
  if(use_cache&&RECT){cache9[ci].stamp=cache9_stamp;cache9[ci].px=px;cache9[ci].py=py;cache9[ci].node=best;}
  #undef RESTORE9
  return best;
}

static void enc_residual_block9(Enc*e,int bx,int by,int bw,int bh,int mvx,int mvy,int intra){
  for(int y=0;y<bh;y++)for(int x=0;x<bw;x++){
    int cx=bx+x,cy=by+y; size_t ci=(size_t)cy*SW+cx;
    for(int cidx=0;cidx<NCH;cidx++){ int c=(cidx==0?3:cidx-1);
      int pred,g;
      if(intra){
        int a=cx?CUR[c][ci-1]:0,b=cy?CUR[c][ci-SW]:0,cc=(cx&&cy)?CUR[c][ci-SW-1]:0;
        pred=(cx&&cy)?ipred(a,b,cc):(cx?a:(cy?b:0));
        g=GMAX?(abs(a-b)>abs(b-cc)?abs(a-b):abs(b-cc)):abs(a-b)+abs(b-cc);
      }else{
        pred=pred_val(c,cx,cy,mvx,mvy);
        int px2=2*cx+mvx,py2=2*cy+mvy;
        if(px2<0)px2=0;if(px2>2*(SW-1))px2=2*(SW-1);
        if(py2<0)py2=0;if(py2>2*(SH-1))py2=2*(SH-1);
        int px=px2>>1,py=py2>>1; size_t pi=(size_t)py*SW+px;
        int base=PREV[c][pi];
        int a=px?PREV[c][pi-1]:base, b=py?PREV[c][pi-SW]:base;
        g=GMAX?(abs(a-base)>abs(b-base)?abs(a-base):abs(b-base)):abs(a-base)+abs(b-base);
      }
      if(RESPRED)pred+=(((cx?RES[c][ci-1]:0)+(cy?RES[c][ci-SW]:0))+2)>>2;
      int r=CUR[c][ci]-pred; RES[c][ci]=r;
      int nrl=cx?abs(RES[c][ci-1]):0,nrt=cy?abs(RES[c][ci-SW]):0; int nr=NRMAX?(nrl>nrt?nrl:nrt):nrl+nrt;
      int la=cx?CUR[3][ci-1]:(c<3?CUR[3][ci]:0), ta=cy?CUR[3][ci-SW]:(c<3?CUR[3][ci]:0);
      int ac=alpha_ctx(c,(c<3)?CUR[3][ci]:0,la,ta);
      int cls=SEP==3?(intra?2:((mvx||mvy)?1:0)):(intra?(SEP?1:0):0);
      int ctx=make_ctx(cls,c,g,nr,ac,(cx&&RES[c][ci-1]!=0)+2*(cy&&RES[c][ci-SW]!=0)+4*((cx&&cy)&&RES[c][ci-SW-1]!=0));
      enc_res(e,ctx,sign_ctx_red(cls,c,g,nr,ac),r,sgn(cx?RES[c][ci-1]:0),sgn(cy?RES[c][ci-SW]:0),sgn((cx&&cy)?RES[c][ci-SW-1]:0),sgn((cy&&cx+1<SW)?RES[c][ci-SW+1]:0),sgn(cx>=2?RES[c][ci-2]:0),0);
    }
  }
}
static int can_split_any9(int bw,int bh){
  if(bw>=2*MINB&&bh>=2*MINB)return 1;
  if(RECT&&((bh>=2*MINB&&bw>=MINB&&bw<=MAXASP*(bh/2))||(bw>=2*MINB&&bh>=MINB&&bh<=MAXASP*(bw/2))))return 1;
  return 0;
}
static int mode_ctx9(int bx,int by,int sc){
  if(!MODECTX9)return sc;
  int cx=bx/4,cy=by/4,nc=0;
  int lm=cx>0?MODECELL[cy*CW+cx-1]:-1, tm=cy>0?MODECELL[(cy-1)*CW+cx]:-1;
  int m=lm>=0?lm:tm;
  if(m>=0)nc=(m<=1?0:m==2?1:2)+1;
  return sc+8*nc; /* P_mode has 16 rows: sc<8, nc<=3 -> up to 31: clamp */
}
static void mv_nb_ctx9(int bx,int by,int comp,int pred,int base,int*zctx,int*sctx){
  *zctx=base; *sctx=base; if(!MVX2)return;
  int cx=bx/4,cy=by/4;
  int lv=cx>0?(comp?MVY[cy*CW+cx-1]:MVX[cy*CW+cx-1]):pred;
  int tv=cy>0?(comp?MVY[(cy-1)*CW+cx]:MVX[(cy-1)*CW+cx]):pred;
  int eq=(lv==pred)+(tv==pred);
  *zctx=base+16*eq;
  int ds=sgn(lv-pred)+sgn(tv-pred);
  *sctx=base+16*(ds+2);
}
static void enc_tree9(Enc*e,Node9*n){
  int sc=size_class9(n->bw,n->bh);
  if(can_split_any9(n->bw,n->bh)){
    enc_bit(e,&P_split[sc],n->split!=S_NONE);
    if(n->split!=S_NONE){
      stat9_split[n->split]++;
      if(RECT){
        int canq=(n->bw>=2*MINB&&n->bh>=2*MINB);
        int canh=(n->bh>=2*MINB&&n->bw>=MINB&&n->bw<=MAXASP*(n->bh/2));
        int canv=(n->bw>=2*MINB&&n->bh>=MINB&&n->bh<=MAXASP*(n->bw/2));
        int ntypes=canq+canh+canv;
        if(ntypes>1){
          if(canq){
            enc_bit(e,&P_splittype[sc][0],n->split!=S_QUAD);
            if(n->split!=S_QUAD)enc_bit(e,&P_splittype[sc][1],n->split==S_V);
          }else{
            enc_bit(e,&P_splittype[sc][1],n->split==S_V);
          }
        }
      }
      for(int i=0;i<n->nchild;i++)enc_tree9(e,n->child[i]);
      return;
    }
  }
  stat9_mode[n->mode]++; stat9_leaf[sc]++;
  int mctx=mode_ctx9(n->bx,n->by,sc); if(mctx>15)mctx=15;
  enc_bit(e,&P_mode[mctx][0],n->mode>=2);
  if(n->mode>=2)enc_bit(e,&P_mode[mctx][1],n->mode==3);
  else enc_bit(e,&P_mode[mctx][2],n->mode==1);
  int px,py; mv_predictor9(n->bx,n->by,n->bw,n->bh,&px,&py);
  /* merge validation must read neighbor cells before own commit overwrites
     cells this leaf covers (left/top/top-right cells are outside, but be safe) */
  int merge_ok=-1;
  if((n->mode==M_COPY||n->mode==M_MC)&&MERGE&&n->merge>=0){
    int cx=n->bx/4,cy=n->by/4,nx=0,ny=0,ok=0;
    if(n->merge==0&&cx>0){nx=MVX[cy*CW+cx-1];ny=MVY[cy*CW+cx-1];ok=1;}
    else if(n->merge==1&&cy>0){nx=MVX[(cy-1)*CW+cx];ny=MVY[(cy-1)*CW+cx];ok=1;}
    else if(n->merge==2&&cy>0&&cx+n->bw/4<CW){nx=MVX[(cy-1)*CW+cx+n->bw/4];ny=MVY[(cy-1)*CW+cx+n->bw/4];ok=1;}
    else if(n->merge==3){nx=PMVX[cy*CW+cx];ny=PMVY[cy*CW+cx];ok=1;}
    if(ok&&nx==n->mvx&&ny==n->mvy)merge_ok=n->merge;
  }
  commit_mv9(n->bx,n->by,n->bw,n->bh,n->mvx,n->mvy,n->mode);
  if(n->mode==M_SKIP){ for(int c=0;c<NCH;c++)for(int y=0;y<n->bh;y++)memset(&RES[c][(size_t)(n->by+y)*SW+n->bx],0,n->bw*2); return; }
  if(n->mode==M_COPY||n->mode==M_MC){
    if(MERGE){
      enc_bit(e,&P_merge[sc],merge_ok>=0);
      if(merge_ok>=0){
        enc_bit(e,&P_mergeidx[0],merge_ok>=2);
        enc_bit(e,&P_mergeidx[1],merge_ok&1);
        if(n->mode==M_COPY){ for(int c=0;c<NCH;c++)for(int y=0;y<n->bh;y++)memset(&RES[c][(size_t)(n->by+y)*SW+n->bx],0,n->bw*2); return; }
        enc_residual_block9(e,n->bx,n->by,n->bw,n->bh,n->mvx,n->mvy,0);
        return;
      }
    }
    int pmag=abs(px)+abs(py); int zx,sx,zy,sy;
    /* mv_nb_ctx9 reads neighbor cells; own commit may have overwritten the
       left/top cell only if leaf covers it (it doesn't). Decoder mirrors
       by computing contexts before commit. */
    mv_nb_ctx9(n->bx,n->by,0,px,mv_ctx(0,px,pmag,sc),&zx,&sx);
    mv_nb_ctx9(n->bx,n->by,1,py,mv_ctx(1,py,pmag,sc),&zy,&sy);
    int dx=n->mvx-px, dy=n->mvy-py;
    if(!HALF){dx/=2;dy/=2;}
    enc_mvcomp(e,mv_ctx(0,px,pmag,sc),zx,sx,dx);
    enc_mvcomp(e,mv_ctx(1,py,pmag,sc),zy,sy,dy);
    if(n->mode==M_COPY){ for(int c=0;c<NCH;c++)for(int y=0;y<n->bh;y++)memset(&RES[c][(size_t)(n->by+y)*SW+n->bx],0,n->bw*2); return; }
    enc_residual_block9(e,n->bx,n->by,n->bw,n->bh,n->mvx,n->mvy,0);
  }else{
    enc_residual_block9(e,n->bx,n->by,n->bw,n->bh,0,0,1);
  }
}
static void dec_residual_block9(Dec*d,int bx,int by,int bw,int bh,int mvx,int mvy,int intra){
  for(int y=0;y<bh;y++)for(int x=0;x<bw;x++){
    int cx=bx+x,cy=by+y; size_t ci=(size_t)cy*SW+cx;
    for(int cidx=0;cidx<NCH;cidx++){ int c=(cidx==0?3:cidx-1);
      int pred,g;
      if(intra){
        int a=cx?CUR[c][ci-1]:0,b=cy?CUR[c][ci-SW]:0,cc=(cx&&cy)?CUR[c][ci-SW-1]:0;
        pred=(cx&&cy)?ipred(a,b,cc):(cx?a:(cy?b:0));
        g=GMAX?(abs(a-b)>abs(b-cc)?abs(a-b):abs(b-cc)):abs(a-b)+abs(b-cc);
      }else{
        pred=pred_val(c,cx,cy,mvx,mvy);
        int px2=2*cx+mvx,py2=2*cy+mvy;
        if(px2<0)px2=0;if(px2>2*(SW-1))px2=2*(SW-1);
        if(py2<0)py2=0;if(py2>2*(SH-1))py2=2*(SH-1);
        int px=px2>>1,py=py2>>1; size_t pi=(size_t)py*SW+px;
        int base=PREV[c][pi];
        int a=px?PREV[c][pi-1]:base, b=py?PREV[c][pi-SW]:base;
        g=GMAX?(abs(a-base)>abs(b-base)?abs(a-base):abs(b-base)):abs(a-base)+abs(b-base);
      }
      int nrl=cx?abs(RES[c][ci-1]):0,nrt=cy?abs(RES[c][ci-SW]):0; int nr=NRMAX?(nrl>nrt?nrl:nrt):nrl+nrt;
      int la=cx?CUR[3][ci-1]:0, ta=cy?CUR[3][ci-SW]:0;
      if(c<3){ if(!cx)la=CUR[3][ci]; if(!cy)ta=CUR[3][ci]; }
      int ac=alpha_ctx(c,(c<3)?CUR[3][ci]:0,la,ta);
      int cls=SEP==3?(intra?2:((mvx||mvy)?1:0)):(intra?(SEP?1:0):0);
      int ctx=make_ctx(cls,c,g,nr,ac,(cx&&RES[c][ci-1]!=0)+2*(cy&&RES[c][ci-SW]!=0)+4*((cx&&cy)&&RES[c][ci-SW-1]!=0));
      if(RESPRED)pred+=(((cx?RES[c][ci-1]:0)+(cy?RES[c][ci-SW]:0))+2)>>2;
      int r=dec_res(d,ctx,sign_ctx_red(cls,c,g,nr,ac),sgn(cx?RES[c][ci-1]:0),sgn(cy?RES[c][ci-SW]:0),sgn((cx&&cy)?RES[c][ci-SW-1]:0),sgn((cy&&cx+1<SW)?RES[c][ci-SW+1]:0),sgn(cx>=2?RES[c][ci-2]:0),0); RES[c][ci]=r; CUR[c][ci]=pred+r;
    }
  }
}
static void dec_block9(Dec*d,int bx,int by,int bw,int bh){
  int sc=size_class9(bw,bh);
  if(can_split_any9(bw,bh)&&dec_bit(d,&P_split[sc])){
    int split=S_QUAD;
    if(RECT){
      int canq=(bw>=2*MINB&&bh>=2*MINB);
      int canh=(bh>=2*MINB&&bw>=MINB&&bw<=MAXASP*(bh/2));
      int canv=(bw>=2*MINB&&bh>=MINB&&bh<=MAXASP*(bw/2));
      int ntypes=canq+canh+canv;
      if(ntypes==1)split=canq?S_QUAD:(canh?S_H:S_V);
      else if(canq){
        if(!dec_bit(d,&P_splittype[sc][0]))split=S_QUAD;
        else split=dec_bit(d,&P_splittype[sc][1])?S_V:S_H;
      }else split=dec_bit(d,&P_splittype[sc][1])?S_V:S_H;
    }
    if(split==S_QUAD){
      dec_block9(d,bx,by,bw/2,bh/2); dec_block9(d,bx+bw/2,by,bw/2,bh/2);
      dec_block9(d,bx,by+bh/2,bw/2,bh/2); dec_block9(d,bx+bw/2,by+bh/2,bw/2,bh/2);
    }else if(split==S_H){
      dec_block9(d,bx,by,bw,bh/2); dec_block9(d,bx,by+bh/2,bw,bh/2);
    }else{
      dec_block9(d,bx,by,bw/2,bh); dec_block9(d,bx+bw/2,by,bw/2,bh);
    }
    return;
  }
  int mctx=mode_ctx9(bx,by,sc); if(mctx>15)mctx=15;
  int mode;
  if(dec_bit(d,&P_mode[mctx][0])) mode=dec_bit(d,&P_mode[mctx][1])?M_INTRA:M_MC;
  else mode=dec_bit(d,&P_mode[mctx][2])?M_COPY:M_SKIP;
  int mvx=0,mvy=0;
  if(mode==M_COPY||mode==M_MC){
    int px,py; mv_predictor9(bx,by,bw,bh,&px,&py);
    if(MERGE&&dec_bit(d,&P_merge[sc])){
      int idx=(dec_bit(d,&P_mergeidx[0])?2:0)+(dec_bit(d,&P_mergeidx[1])?1:0);
      int cx=bx/4,cy=by/4;
      if(idx==0&&cx>0){mvx=MVX[cy*CW+cx-1];mvy=MVY[cy*CW+cx-1];}
      else if(idx==1&&cy>0){mvx=MVX[(cy-1)*CW+cx];mvy=MVY[(cy-1)*CW+cx];}
      else if(idx==2&&cy>0&&cx+bw/4<CW){mvx=MVX[(cy-1)*CW+cx+bw/4];mvy=MVY[(cy-1)*CW+cx+bw/4];}
      else if(idx==3){mvx=PMVX[cy*CW+cx];mvy=PMVY[cy*CW+cx];}
      commit_mv9(bx,by,bw,bh,mvx,mvy,mode);
      if(mode==M_COPY){
        for(int y=0;y<bh;y++)for(int x=0;x<bw;x++){
          int ccx=bx+x,ccy=by+y; size_t ci=(size_t)ccy*SW+ccx;
          for(int c=0;c<NCH;c++){CUR[c][ci]=pred_val(c,ccx,ccy,mvx,mvy);RES[c][ci]=0;}
        }
        return;
      }
      dec_residual_block9(d,bx,by,bw,bh,mvx,mvy,0);
      return;
    }
    int pmag=abs(px)+abs(py); int zx,sx,zy,sy;
    mv_nb_ctx9(bx,by,0,px,mv_ctx(0,px,pmag,sc),&zx,&sx);
    mv_nb_ctx9(bx,by,1,py,mv_ctx(1,py,pmag,sc),&zy,&sy);
    int dx=dec_mvcomp(d,mv_ctx(0,px,pmag,sc),zx,sx);
    int dy=dec_mvcomp(d,mv_ctx(1,py,pmag,sc),zy,sy);
    if(!HALF){dx*=2;dy*=2;}
    mvx=px+dx; mvy=py+dy;
  }
  commit_mv9(bx,by,bw,bh,mvx,mvy,mode);
  if(mode==M_SKIP||mode==M_COPY){
    if(!(mvx&1)&&!(mvy&1)&&bx+mvx/2>=0&&by+mvy/2>=0&&bx+bw+mvx/2<=SW&&by+bh+mvy/2<=SH){
      for(int c=0;c<NCH;c++)for(int y=0;y<bh;y++){
        memcpy(&CUR[c][(size_t)(by+y)*SW+bx],&PREV[c][(size_t)(by+y+mvy/2)*SW+bx+mvx/2],bw*2);
        memset(&RES[c][(size_t)(by+y)*SW+bx],0,bw*2);
      }
      return;
    }
    for(int y=0;y<bh;y++)for(int x=0;x<bw;x++){
      int cx=bx+x,cy=by+y; size_t ci=(size_t)cy*SW+cx;
      for(int c=0;c<NCH;c++){CUR[c][ci]=pred_val(c,cx,cy,mvx,mvy);RES[c][ci]=0;}
    }
    return;
  }
  dec_residual_block9(d,bx,by,bw,bh,mvx,mvy,mode==M_INTRA);
}

int main(int argc,char**argv){
  setvbuf(stdin,0,_IOFBF,1<<20); setvbuf(stdout,0,_IOFBF,1<<20);
  const char*mb=getenv("HP_MINB"); if(mb)MINB=atoi(mb);
  if(getenv("HP_NOACTX"))ACTX=0;
  if(getenv("HP_BIAS"))USEBIAS=1;
  if(getenv("HP_RESPRED"))RESPRED=1;
  const char*tb=getenv("HP_TOPB"); if(tb)TOPB=atoi(tb);
  const char*gp=getenv("HP_GOP"); if(gp)GOP=atoi(gp);
  if(getenv("HP_XFORM"))XFORM=atoi(getenv("HP_XFORM"));
  if(getenv("HP_PAETH"))PAETH=atoi(getenv("HP_PAETH"));
  { const char*v;
    if((v=getenv("HP_PERSIST")))PERSIST=atoi(v);
    if((v=getenv("HP_SEP")))SEP=atoi(v);
    if((v=getenv("HP_REM")))REM=atoi(v);
    if((v=getenv("HP_SIGN")))SIGNCTX=atoi(v);
    if((v=getenv("HP_FINE")))FINE=atoi(v);
    if((v=getenv("HP_MVCTX")))MVCTX=atoi(v);
    if((v=getenv("HP_ANCTX")))ANCTX=atoi(v);
    if((v=getenv("HP_RATE")))RATE=atoi(v);
    if((v=getenv("HP_ONE")))ONE=atoi(v);
    if((v=getenv("HP_RICE")))RICE=atoi(v);
    if((v=getenv("HP_INIT")))INITB=atoi(v);
    if((v=getenv("HP_NZCTX")))NZCTX=atoi(v);
    if((v=getenv("HP_RATEV")))RATEV=atoi(v);
    if((v=getenv("HP_RZ")))RZ=atoi(v);
    if((v=getenv("HP_RS")))RS=atoi(v);
    if((v=getenv("HP_RE")))RE=atoi(v);
    if((v=getenv("HP_SIGNMAG")))SIGNMAG=atoi(v);
    if((v=getenv("HP_REMX")))REMX=atoi(v);
    if((v=getenv("HP_EXPSIGN")))EXPSIGN=atoi(v);
    if((v=getenv("HP_SIGNRED")))SIGNRED=atoi(v);
    if((v=getenv("HP_ONECTX")))ONECTX=atoi(v);
    if((v=getenv("HP_MODECTX")))MODECTX=atoi(v);
    if((v=getenv("HP_MVX2")))MVX2=atoi(v);
    if((v=getenv("HP_SPLITCTX")))SPLITCTX=atoi(v);
    if((v=getenv("HP_NRMAX")))NRMAX=atoi(v);
    if((v=getenv("HP_GMAX")))GMAX=atoi(v);
  }
  MOTION9=envi9("HP9_MOTION",0);
  if(MOTION9){
    HALF=envi9("HP9_HALF",1); RECT=envi9("HP9_RECT",1); MERGE=envi9("HP9_MERGE",1);
    MAXASP=envi9("HP9_MAXASP",32); MODECTX9=envi9("HP9_MODECTX",1);
    METRIC=envi9("HP9_METRIC",1); CANDRD=envi9("HP9_CANDRD",1); PREVMV=envi9("HP9_PREVMV",1);
    COARSE=envi9("HP9_COARSE",1); COARSEC=envi9("HP9_COARSEC",0);
    CRANGE=envi9("HP9_CRANGE",32); CSTEP=envi9("HP9_CSTEP",8);
    SSTEP=envi9("HP9_SSTEP",2); SMALLSTEP1=envi9("HP9_SMALLSTEP1",1); STEP1AREA=envi9("HP9_STEP1AREA",256);
    CANDNB=envi9("HP9_CANDNB",0); STATS9=envi9("HP9_STATS",0); PRUNESKIP=envi9("HP9_PRUNESKIP",1);
    SEARCHMIN=envi9("HP9_SEARCHMIN",0); SEARCHSKIP=envf9("HP9_SEARCHSKIP",8); SSKIPSAD=envf9("HP9_SSKIPSAD",0);
    MERGEBITS=envf9("HP9_MERGEBITS",2.5f); SIGSCALE=envf9("HP9_SIGSCALE",2.0f);
    SPLITPEN=envf9("HP9_SPLITPEN",16.0f); RECTPEN=envf9("HP9_RECTPEN",8.0f);
    MVSCALE=envf9("HP9_MVSCALE",1.0f); INTRABIAS=envf9("HP9_INTRABIAS",0);
    COARSETHR=envf9("HP9_COARSETHR",-1); SADW=envf9("HP9_SADW",2.0f); PRUNE=envf9("HP9_PRUNE",1);
    RC0=envf9("HP9_RC0",0.25f); RC1=envf9("HP9_RC1",1.6f); RCL=envf9("HP9_RCL",1.0f);
    if(!getenv("HP_TOPB"))TOPB=64;
    if(!getenv("HP_MINB"))MINB=2;
  }
  ctx_dims(); rcost_init();
  if(argc<2){fprintf(stderr,"usage: holopress7 e W H [--visual] | d\n");return 1;}
  if(argv[1][0]=='e'){
    W=atoi(argv[2]);H=atoi(argv[3]);
    for(int i=4;i<argc;i++)if(!strcmp(argv[i],"--visual"))VISUAL=1;
    fwrite("HPV8",1,4,stdout);
    uint32_t eflags=PERSIST|(SEP<<1)|(REM<<3)|(SIGNCTX<<5)|(FINE<<7)|(MVCTX<<9)|((ANCTX&1)<<11)|((RATE-3)<<12)|(ONE<<14)|(RICE<<15)|(INITB<<17)|((NZCTX&1)<<18)|(RATEV<<19)|((SIGNCTX>>2)<<21)|(((RZ?RZ:RATE)-3)<<22); /* RS/RE/SIGNMAG in hdr[2] free bits: eflags<<8 has only 24 bits */
    uint32_t hdr[4]={W,H,VISUAL|(ACTX<<8)|(TOPB<<16)|(USEBIAS<<24)|(RESPRED<<25)|(((RS?RS:RATE)-3)<<26)|(((RE?RE:RATE)-3)<<28)|(SIGNMAG<<30)|(REMX<<1)|(EXPSIGN<<2)|(((NZCTX>>1)&1)<<3)|(SIGNRED<<4)|(((ANCTX>>1)&1)<<6)|(ONECTX<<7)|(MODECTX<<9)|(MVX2<<10)|(SPLITCTX<<11)|(NRMAX<<12)|(GMAX<<13)|(XFORM<<14)|(PAETH<<15)|((uint32_t)MOTION9<<31),(uint32_t)MINB|(eflags<<8)}; fwrite(hdr,4,4,stdout);
    if(MOTION9){ uint32_t x=HALF|(RECT<<1)|(MERGE<<2)|((uint32_t)log2i9(MAXASP)<<3)|(MODECTX9<<6); fwrite(&x,4,1,stdout); }
    if(MOTION9){SW=((W+TOPB-1)/TOPB)*TOPB;SH=((H+TOPB-1)/TOPB)*TOPB;CW=SW/4;CHh=SH/4;}
    else{SW=(W+31)&~31;SH=(H+31)&~31;CW=SW/8;CHh=SH/8;}
    MVX=calloc(CW*CHh,4);MVY=calloc(CW*CHh,4);MODECELL=malloc(CW*CHh);
    if(MOTION9){PMVX=calloc(CW*CHh,4);PMVY=calloc(CW*CHh,4);}
    alloc_planes(CUR);alloc_planes(PREV);alloc_planes(RES);
    size_t fsz=(size_t)W*H*4; uint8_t*raw=malloc(fsz);
    int first=1; long fidx=0;
    while(fread(raw,1,fsz,stdin)==fsz){
      to_planes(raw,CUR);
      Enc e; enc_init(&e); if(!PERSIST||first||(GOP&&fidx%GOP==0))probs_init();
      if(first||(GOP&&fidx%GOP==0)){ enc_byte(&e,0); enc_intra(&e,CUR); first=0;
        for(int c=0;c<NCH;c++)memset(RES[c],0,(size_t)SW*SH*2);
        if(MOTION9){memset(PMVX,0,CW*CHh*4);memset(PMVY,0,CW*CHh*4);gmvx=gmvy=0;} }
      else if(MOTION9){
        enc_byte(&e,1);
        build_integrals();
        memset(MVX,0,CW*CHh*4);memset(MVY,0,CW*CHh*4);memset(MODECELL,-1,CW*CHh);
        for(int by=0;by<SH;by+=TOPB)for(int bx=0;bx<SW;bx+=TOPB){
          pool9_n=0; top9_bx=bx; top9_by=by; cache9_stamp++;
          Node9*tree=evaluate9(bx,by,TOPB,TOPB);
          for(int cy=by/4;cy<(by+TOPB)/4;cy++)for(int cx=bx/4;cx<(bx+TOPB)/4;cx++){
            MVX[cy*CW+cx]=0;MVY[cy*CW+cx]=0;MODECELL[cy*CW+cx]=-1;
          }
          enc_tree9(&e,tree);
        }
        update_gmv();
      }
      else{
        enc_byte(&e,1);
        memset(MVX,0,CW*CHh*4);memset(MVY,0,CW*CHh*4);memset(MODECELL,-1,CW*CHh);
        for(int by=0;by<SH;by+=TOPB)for(int bx=0;bx<SW;bx+=TOPB)
          enc_block(&e,bx,by,TOPB,0);
        /* right/bottom strips (<16) as intra residual rows */
        /* handled: W,H multiples of 16 assumed; assert below */
        update_gmv();
      }
      enc_flush(&e);
      uint32_t len=e.len; fwrite(&len,4,1,stdout); fwrite(e.buf,1,e.len,stdout);
      free(e.buf);
      for(int c=0;c<NCH;c++){int16_t*t=PREV[c];PREV[c]=CUR[c];CUR[c]=t;}
      fidx++;
    }
    if(STATS9)fprintf(stderr,"modes skip=%ld copy=%ld mc=%ld intra=%ld leaves_sc=%ld,%ld,%ld,%ld,%ld,%ld,%ld,%ld splits quad=%ld h=%ld v=%ld\n",
      stat9_mode[0],stat9_mode[1],stat9_mode[2],stat9_mode[3],
      stat9_leaf[0],stat9_leaf[1],stat9_leaf[2],stat9_leaf[3],stat9_leaf[4],stat9_leaf[5],stat9_leaf[6],stat9_leaf[7],
      stat9_split[1],stat9_split[2],stat9_split[3]);
  }else{
    char magic[4]; if(fread(magic,1,4,stdin)!=4)return 1;
    uint32_t hdr[4]; if(fread(hdr,4,4,stdin)!=4)return 1;
    W=hdr[0];H=hdr[1];VISUAL=hdr[2]&1;ACTX=(hdr[2]>>8)&1;TOPB=(hdr[2]>>16)&255;USEBIAS=(hdr[2]>>24)&1;RESPRED=(hdr[2]>>25)&1;MINB=hdr[3]&255;
    { uint32_t f=hdr[3]>>8; PERSIST=f&1;SEP=(f>>1)&3;REM=(f>>3)&3;SIGNCTX=(f>>5)&3;FINE=(f>>7)&3;MVCTX=(f>>9)&3;ANCTX=(f>>11)&1;RATE=((f>>12)&3)+3;ONE=(f>>14)&1;RICE=(f>>15)&3;INITB=(f>>17)&1;NZCTX=(f>>18)&1;RATEV=(f>>19)&3;SIGNCTX|=((f>>21)&1)<<2;RZ=((f>>22)&3)+3;RS=((hdr[2]>>26)&3)+3;RE=((hdr[2]>>28)&3)+3;SIGNMAG=(hdr[2]>>30)&1;REMX=(hdr[2]>>1)&1;EXPSIGN=(hdr[2]>>2)&1;NZCTX|=((hdr[2]>>3)&1)<<1;SIGNRED=(hdr[2]>>4)&3;ANCTX|=((hdr[2]>>6)&1)<<1;ONECTX=(hdr[2]>>7)&1;MODECTX=(hdr[2]>>9)&1;MVX2=(hdr[2]>>10)&1;SPLITCTX=(hdr[2]>>11)&1;NRMAX=(hdr[2]>>12)&1;GMAX=(hdr[2]>>13)&1; XFORM=(hdr[2]>>14)&1; PAETH=(hdr[2]>>15)&1; MOTION9=(hdr[2]>>31)&1; }
    if(MOTION9){ uint32_t x; if(fread(&x,4,1,stdin)!=1)return 1; HALF=x&1;RECT=(x>>1)&1;MERGE=(x>>2)&1;MAXASP=1<<((x>>3)&7);MODECTX9=(x>>6)&1; }
    ctx_dims();
    if(MOTION9){SW=((W+TOPB-1)/TOPB)*TOPB;SH=((H+TOPB-1)/TOPB)*TOPB;CW=SW/4;CHh=SH/4;}
    else{SW=(W+31)&~31;SH=(H+31)&~31;CW=SW/8;CHh=SH/8;}
    MVX=calloc(CW*CHh,4);MVY=calloc(CW*CHh,4);MODECELL=malloc(CW*CHh);
    if(MOTION9){PMVX=calloc(CW*CHh,4);PMVY=calloc(CW*CHh,4);}
    alloc_planes(CUR);alloc_planes(PREV);alloc_planes(RES);
    size_t fsz=(size_t)W*H*4; uint8_t*raw=malloc(fsz);
    uint32_t len; uint8_t*buf=0; size_t bufcap=0; int first=1;
    while(fread(&len,4,1,stdin)==1){
      if(len+16>bufcap){bufcap=(len+16)*2;buf=realloc(buf,bufcap);}
      if(fread(buf,1,len,stdin)!=len)return 1;
      memset(buf+len,0,16);
      Dec d;
      int type=buf[0];
      if(!PERSIST||type==0||first)probs_init();
      first=0;
      dec_init(&d,buf+1,len-1);
      if(type==0){dec_intra(&d,CUR); for(int c=0;c<NCH;c++)memset(RES[c],0,(size_t)SW*SH*2); if(MOTION9){memset(PMVX,0,CW*CHh*4);memset(PMVY,0,CW*CHh*4);gmvx=gmvy=0;}}
      else if(MOTION9){
        memset(MVX,0,CW*CHh*4);memset(MVY,0,CW*CHh*4);memset(MODECELL,-1,CW*CHh);
        for(int by=0;by<SH;by+=TOPB)for(int bx=0;bx<SW;bx+=TOPB)
          dec_block9(&d,bx,by,TOPB,TOPB);
        update_gmv();
      }
      else{
        memset(MVX,0,CW*CHh*4);memset(MVY,0,CW*CHh*4);memset(MODECELL,-1,CW*CHh);
        for(int by=0;by<SH;by+=TOPB)for(int bx=0;bx<SW;bx+=TOPB)
          dec_block(&d,bx,by,TOPB,0);
        update_gmv();
      }
      from_planes(CUR,raw);
      fwrite(raw,1,fsz,stdout);
      for(int c=0;c<NCH;c++){int16_t*t=PREV[c];PREV[c]=CUR[c];CUR[c]=t;}
    }
  }
  return 0;
}
