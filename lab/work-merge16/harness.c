/* standalone bitmix iteration harness: exact Enc/Dec copied from
   base.c (merge8), includes bitmix.inc.c only. e w h < rgba > file;
   d < file > rgba. Creator: Joshua Garrett Watts / Holowatts. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
static int hp_env_int(const char*n,int dflt){ const char*e=getenv(n); return e?atoi(e):dflt; }
typedef struct { uint64_t low; uint32_t range; uint8_t cache; int cache_len;
                 uint8_t *out; size_t out_len, out_cap; } Enc;
static void enc_byte(Enc*e, uint8_t b){
    if(e->out_len>=e->out_cap){ e->out_cap=e->out_cap?e->out_cap*2:65536;
        e->out=realloc(e->out,e->out_cap); }
    e->out[e->out_len++]=b;
}
static void enc_shift(Enc*e){
    if(e->low < 0xFF000000ull || (e->low>>32)){
        uint8_t carry = (e->low>>32)?1:0;
        enc_byte(e,(e->cache+carry)&0xFF);
        for(int i=0;i<e->cache_len-1;i++) enc_byte(e,(0xFF+carry)&0xFF);
        e->cache=(e->low>>24)&0xFF; e->cache_len=1;
    } else e->cache_len++;
    e->low=(e->low<<8)&0xFFFFFFFFull;
}
typedef struct { uint32_t code, range; const uint8_t *data; size_t len, pos; } Dec;
static inline uint8_t dec_byte(Dec*d){ return d->pos<d->len ? d->data[d->pos++] : 0; }
static void dec_init(Dec*d, const uint8_t*data, size_t len){
    d->data=data; d->len=len; d->pos=0; d->code=0; d->range=0xFFFFFFFFu;
    for(int i=0;i<5;i++) d->code=(d->code<<8)|dec_byte(d);
}
/* merge16: timeoutfix hooks stubbed off in bitmix harness */
static int hp_timeoutfix(void){ return 0; }
static int hp_budget_exceeded(const char*w,double r){
    (void)w; (void)r; return 0; }
static int hp_proj_abort(size_t o,size_t d,size_t t,size_t l){
    (void)o; (void)d; (void)t; (void)l; return 0; }
#include "bitmix.inc.c"
static uint8_t *slurp(size_t*n){ size_t cap=1<<20,len=0; uint8_t*b=malloc(cap);
    for(;;){ if(len==cap){cap*=2;b=realloc(b,cap);}
        size_t r=fread(b+len,1,cap-len,stdin); if(!r)break; len+=r; }
    *n=len; return b; }
int main(int argc,char**argv){
    if(argc>=2&&argv[1][0]=='e'){
        int w=atoi(argv[2]),h=atoi(argv[3]); size_t n;
        uint8_t*in=slurp(&n);
        if(n!=(size_t)w*h*4){ fprintf(stderr,"bad size\n"); return 2; }
        size_t len=0; int hdr3=30;
        uint8_t*p=bitmix_encode2((uint32_t*)in,w,h,&len,&hdr3);
        if(!p) return 2;
        uint8_t hdr[9]={'H','P','6',(uint8_t)hdr3,(uint8_t)w,(uint8_t)(w>>8),
                        (uint8_t)h,(uint8_t)(h>>8),1};
        fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
        fprintf(stderr,"size %zu\n",len+9); return 0;
    }
    size_t n; uint8_t*in=slurp(&n);
    if(n<9||(in[3]!=28&&(in[3]<30||in[3]>36))) return 1;
    int w=in[4]|(in[5]<<8),h=in[6]|(in[7]<<8);
    uint32_t*px=malloc((size_t)w*h*4);
    if(bitmix_decode2(in+9,n-9,px,w,h,in[3]==28?0:in[3]-30)) return 1;
    fwrite(px,4,(size_t)w*h,stdout); return 0;
}
