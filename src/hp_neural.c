/* HoloPress neural photo mode.
   Integer decoder and encoder. The Python trainer only writes weight files.
   Stream: "HN1" + u16 w + u16 h + u32 payload_len + payload + crc32(rgba).
   Payload starts with adapter bytes, then a range-coded pixel stream.
*/
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>

#define HIDDEN 32
#define STATE 8
#define FEAT 16
#define NSCALE 16

typedef struct {
    int8_t w1[HIDDEN][FEAT];
    int32_t b1[HIDDEN];
    int8_t w2[HIDDEN][HIDDEN + STATE * 4];
    int32_t b2[HIDDEN];
    int8_t wh[3][2][HIDDEN];
    int32_t bh[3][2];
    /* per-image adapter: rank-2 update on layer 2, plus head bias deltas */
    int8_t a2[HIDDEN][2];
    int8_t b2r[2][HIDDEN + STATE * 4];
    int16_t head_bias[3][2];
    int adapter_on;
} Model;

static uint32_t crc32_bytes(const uint8_t *p, size_t n){
    uint32_t c=0xFFFFFFFFu;
    for(size_t i=0;i<n;i++){
        c ^= p[i];
        for(int k=0;k<8;k++) c = (c>>1) ^ (0xEDB88320u & (uint32_t)-(int)(c&1));
    }
    return ~c;
}

/* Integer logistic CDF in Q12. scale index selects steepness. */
static uint16_t logistic_cdf(int v, int mean, int scale_i){
    /* scale grows with index; larger scale => flatter */
    int s = 8 + scale_i * 6;
    int x = ((v - mean) * 256) / s;
    if(x < -1024) return 0;
    if(x > 1024) return 4096;
    /* logistic(x) ~= 0.5 + x/4 / (1 + |x|/4) in a cheap integer form, then to Q12 */
    int ax = x<0 ? -x : x;
    int y = (x * 512) / (256 + ax); /* about [-512,512] */
    int cdf = 2048 + y * 4;
    if(cdf < 1) cdf = 1;
    if(cdf > 4095) cdf = 4095;
    return (uint16_t)cdf;
}

static void freq_table(int mean, int scale_i, uint16_t freq[256], uint16_t cdf[257]){
    cdf[0]=0;
    for(int v=0;v<256;v++){
        int c0 = v==0 ? 0 : logistic_cdf(v, mean, scale_i);
        int c1 = v==255 ? 4096 : logistic_cdf(v+1, mean, scale_i);
        int f = c1-c0;
        if(f<1) f=1;
        freq[v]=(uint16_t)f;
    }
    /* renormalize to 4096 */
    int sum=0;
    for(int v=0;v<256;v++) sum += freq[v];
    int acc=0;
    for(int v=0;v<256;v++){
        int f = (int)freq[v] * 4096 / sum;
        if(f<1) f=1;
        freq[v]=(uint16_t)f;
        acc += f;
    }
    /* fix rounding so total is 4096 */
    int v=0;
    while(acc>4096){ if(freq[v]>1){ freq[v]--; acc--; } v=(v+1)&255; }
    while(acc<4096){ freq[v]++; acc++; v=(v+1)&255; }
    for(int i=0;i<256;i++) cdf[i+1]=cdf[i]+freq[i];
}

typedef struct {
    uint32_t low, high; int pending;
    uint8_t *out; size_t len, cap; uint8_t acc; int nacc;
} REnc;
static void re_put(REnc *e, int bit){
    e->acc=(uint8_t)((e->acc<<1)|bit); e->nacc++;
    if(e->nacc==8){
        if(e->len==e->cap){ e->cap=e->cap?e->cap*2:65536; e->out=realloc(e->out,e->cap); }
        e->out[e->len++]=e->acc; e->acc=0; e->nacc=0;
    }
}
static void re_emit(REnc *e, int bit){
    re_put(e, bit);
    while(e->pending){ re_put(e, bit^1); e->pending--; }
}
static void re_init(REnc *e){
    memset(e,0,sizeof *e); e->high=0xFFFFFFFFu;
}
static void re_bit(REnc *e, int p1, int bit){
    uint64_t span=(uint64_t)e->high-(uint64_t)e->low+1u;
    uint32_t split=e->low + (uint32_t)((span * (uint32_t)p1)/4096u);
    if(bit) e->low=split; else e->high=split-1;
    for(;;){
        if(e->high<0x80000000u) re_emit(e,0);
        else if(e->low>=0x80000000u){ re_emit(e,1); e->low-=0x80000000u; e->high-=0x80000000u; }
        else if(e->low>=0x40000000u && e->high<0xC0000000u){ e->pending++; e->low-=0x40000000u; e->high-=0x40000000u; }
        else break;
        e->low<<=1; e->high=(e->high<<1)|1u;
    }
}
static void re_symbol(REnc *e, const uint16_t cdf[257], int v){
    int lo=0, hi=256;
    while(hi-lo>1){
        int mid=(lo+hi)/2;
        int span=cdf[hi]-cdf[lo];
        int p1= span? ((cdf[hi]-cdf[mid])*4096)/span : 2048;
        if(p1<1) p1=1;
        if(p1>4095) p1=4095;
        int bit=v>=mid;
        re_bit(e, p1, bit);
        if(bit) lo=mid; else hi=mid;
    }
}
static void re_finish(REnc *e){
    e->pending++;
    if(e->low<0x40000000u) re_emit(e,0); else re_emit(e,1);
    if(e->nacc){
        if(e->len==e->cap){ e->cap=e->cap?e->cap*2:65536; e->out=realloc(e->out,e->cap); }
        e->out[e->len++]=(uint8_t)(e->acc<<(8-e->nacc));
    }
}

typedef struct {
    uint32_t low, high, code;
    const uint8_t *data; size_t len, pos; int err;
    uint8_t acc; int nacc;
} RDec;
static int rd_get(RDec *d){
    if(d->nacc==0){
        d->acc = d->pos<d->len ? d->data[d->pos++] : 0;
        if(d->pos>d->len) d->err=1;
        d->nacc=8;
    }
    d->nacc--;
    return (d->acc>>d->nacc)&1;
}
static void rd_init(RDec *d, const uint8_t *data, size_t len){
    memset(d,0,sizeof *d);
    d->data=data; d->len=len; d->high=0xFFFFFFFFu;
    for(int i=0;i<32;i++) d->code=(d->code<<1)| (uint32_t)rd_get(d);
}
static int rd_bit(RDec *d, int p1){
    uint64_t span=(uint64_t)d->high-(uint64_t)d->low+1u;
    uint32_t split=d->low + (uint32_t)((span * (uint32_t)p1)/4096u);
    int bit=d->code>=split;
    if(bit) d->low=split; else d->high=split-1;
    for(;;){
        if(d->high<0x80000000u){}
        else if(d->low>=0x80000000u){ d->low-=0x80000000u; d->high-=0x80000000u; d->code-=0x80000000u; }
        else if(d->low>=0x40000000u && d->high<0xC0000000u){ d->low-=0x40000000u; d->high-=0x40000000u; d->code-=0x40000000u; }
        else break;
        d->low<<=1; d->high=(d->high<<1)|1u;
        d->code=(d->code<<1)|(uint32_t)rd_get(d);
    }
    return bit;
}
static int rd_symbol(RDec *d, const uint16_t cdf[257]){
    int lo=0, hi=256;
    while(hi-lo>1){
        int mid=(lo+hi)/2;
        int span=cdf[hi]-cdf[lo];
        int p1= span? ((cdf[hi]-cdf[mid])*4096)/span : 2048;
        if(p1<1) p1=1;
        if(p1>4095) p1=4095;
        int bit=rd_bit(d, p1);
        if(bit) lo=mid; else hi=mid;
    }
    return lo;
}

static int clamp255(int x){ return x<0?0:x>255?255:x; }
static int med3(int a,int b,int c){
    int mn=a<b?a:b, mx=a>b?a:b;
    if(c>=mx) return mn;
    if(c<=mn) return mx;
    return a+b-c;
}

static void features(const uint8_t *im, int w, int h, int x, int y, int ch, int16_t f[FEAT]){
    #define P(xx,yy,cc) ((xx)<0||(yy)<0||(xx)>=w ? 0 : im[(((yy)*w+(xx))*4)+(cc)])
    int W = x? P(x-1,y,ch):0;
    int N = y? P(x,y-1,ch):0;
    int NW = (x&&y)? P(x-1,y-1,ch):0;
    int NE = (y && x+1<w)? P(x+1,y-1,ch):N;
    int WW = x>1? P(x-2,y,ch):W;
    int NN = y>1? P(x,y-2,ch):N;
    f[0]=(int16_t)W; f[1]=(int16_t)N; f[2]=(int16_t)NW; f[3]=(int16_t)NE;
    f[4]=(int16_t)WW; f[5]=(int16_t)NN;
    f[6]=(int16_t)med3(W,N,NW);
    f[7]=(int16_t)(W-NW); f[8]=(int16_t)(N-NW); f[9]=(int16_t)(N-NE);
    f[10]=(int16_t)(ch>0 ? P(x,y,0):0);
    f[11]=(int16_t)(ch>1 ? P(x,y,1):0);
    f[12]=(int16_t)(ch>0 && x ? P(x-1,y,0):0);
    f[13]=(int16_t)(y ? P(x,y-1,0):0);
    f[14]=(int16_t)ch;
    f[15]=(int16_t)((x*3+y)&255);
    #undef P
}

static void layer(const int8_t *w, const int32_t *b, const int16_t *in, int nin, int nout, uint8_t *out){
    for(int o=0;o<nout;o++){
        int32_t acc=b[o];
        const int8_t *row=w + o*nin;
        for(int i=0;i<nin;i++) acc += (int32_t)row[i] * (int32_t)in[i];
        /* requantize: divide by 64, bias into 0..255 */
        int v = (int)(acc / 64) + 128;
        out[o]=(uint8_t)clamp255(v);
    }
}

static void forward_pixel(Model *m, const uint8_t *im, uint8_t *states, int w, int h, int x, int y, int ch,
                          int *mean, int *scale_i){
    int16_t feat[FEAT];
    features(im,w,h,x,y,ch,feat);
    uint8_t h1[HIDDEN];
    layer(&m->w1[0][0], m->b1, feat, FEAT, HIDDEN, h1);
    int16_t in2[HIDDEN + STATE*4];
    for(int i=0;i<HIDDEN;i++) in2[i]=h1[i];
    int neigh[4][2]={{x-1,y},{x,y-1},{x-1,y-1},{x+1,y-1}};
    for(int n=0;n<4;n++){
        int xx=neigh[n][0], yy=neigh[n][1];
        for(int s=0;s<STATE;s++){
            int v=0;
            if(xx>=0 && yy>=0 && xx<w) v=states[((yy*w+xx)*STATE)+s];
            in2[HIDDEN+n*STATE+s]=(int16_t)v;
        }
    }
    uint8_t h2[HIDDEN];
    layer(&m->w2[0][0], m->b2, in2, HIDDEN+STATE*4, HIDDEN, h2);
    if(m->adapter_on){
        int16_t mid[2]={0,0};
        int nin=HIDDEN+STATE*4;
        for(int r=0;r<2;r++){
            int32_t acc=0;
            for(int i=0;i<nin;i++) acc += (int32_t)m->b2r[r][i] * in2[i];
            mid[r]=(int16_t)(acc/64);
        }
        for(int o=0;o<HIDDEN;o++){
            int32_t acc=0;
            for(int r=0;r<2;r++) acc += (int32_t)m->a2[o][r] * mid[r];
            h2[o]=(uint8_t)clamp255(h2[o] + (int)(acc/64));
        }
    }
    int32_t mean_acc=m->bh[ch][0] + (m->adapter_on? m->head_bias[ch][0]:0);
    int32_t sc_acc=m->bh[ch][1] + (m->adapter_on? m->head_bias[ch][1]:0);
    for(int i=0;i<HIDDEN;i++){
        mean_acc += (int32_t)m->wh[ch][0][i] * h2[i];
        sc_acc += (int32_t)m->wh[ch][1][i] * h2[i];
    }
    int W = x? im[((y*w+x-1)*4)+ch]:0;
    int N = y? im[(((y-1)*w+x)*4)+ch]:0;
    int NW = (x&&y)? im[(((y-1)*w+x-1)*4)+ch]:0;
    int base=med3(W,N,NW);
    *mean = clamp255(base + (int)(mean_acc/256));
    int sc = (int)(sc_acc/256);
    if(sc<0) sc=0;
    if(sc>=NSCALE) sc=NSCALE-1;
    *scale_i=sc;
    if(ch==2){
        /* update state after blue, from hidden and residuals of this pixel */
        int32_t e=0;
        for(int c=0;c<3;c++){
            int Wc = x? im[((y*w+x-1)*4)+c]:0;
            int Nc = y? im[(((y-1)*w+x)*4)+c]:0;
            int NWc = (x&&y)? im[(((y-1)*w+x-1)*4)+c]:0;
            e += im[((y*w+x)*4)+c] - med3(Wc,Nc,NWc);
        }
        for(int s=0;s<STATE;s++){
            int v = h2[s] + (e>>(s&3));
            states[(y*w+x)*STATE+s]=(uint8_t)clamp255(v);
        }
    }
}

static int load_model(const char *path, Model *m){
    memset(m,0,sizeof *m);
    FILE *f=fopen(path,"rb");
    if(!f) return 1;
    size_t need = sizeof(m->w1)+sizeof(m->b1)+sizeof(m->w2)+sizeof(m->b2)+sizeof(m->wh)+sizeof(m->bh);
    uint8_t *buf=malloc(need);
    if(fread(buf,1,need,f)!=need){ fclose(f); free(buf); return 1; }
    fclose(f);
    size_t p=0;
    memcpy(m->w1, buf+p, sizeof m->w1); p+=sizeof m->w1;
    memcpy(m->b1, buf+p, sizeof m->b1); p+=sizeof m->b1;
    memcpy(m->w2, buf+p, sizeof m->w2); p+=sizeof m->w2;
    memcpy(m->b2, buf+p, sizeof m->b2); p+=sizeof m->b2;
    memcpy(m->wh, buf+p, sizeof m->wh); p+=sizeof m->wh;
    memcpy(m->bh, buf+p, sizeof m->bh);
    free(buf);
    return 0;
}

static int adapter_bytes(void){
    return (int)(sizeof(int8_t)*HIDDEN*2 + sizeof(int8_t)*2*(HIDDEN+STATE*4) + sizeof(int16_t)*3*2);
}
static void pack_adapter(Model *m, uint8_t *out){
    size_t p=0;
    memcpy(out+p, m->a2, sizeof m->a2); p+=sizeof m->a2;
    memcpy(out+p, m->b2r, sizeof m->b2r); p+=sizeof m->b2r;
    memcpy(out+p, m->head_bias, sizeof m->head_bias);
}
static int unpack_adapter(Model *m, const uint8_t *in, size_t len){
    if((int)len < adapter_bytes()) return 1;
    size_t p=0;
    memcpy(m->a2, in+p, sizeof m->a2); p+=sizeof m->a2;
    memcpy(m->b2r, in+p, sizeof m->b2r); p+=sizeof m->b2r;
    memcpy(m->head_bias, in+p, sizeof m->head_bias);
    m->adapter_on=1;
    return 0;
}

static int encode_image(Model *m, const uint8_t *rgba, int w, int h, uint8_t **out, size_t *out_len){
    uint8_t *im=calloc((size_t)w*h*4,1);
    uint8_t *states=calloc((size_t)w*h*STATE,1);
    REnc rc; re_init(&rc);
    for(int y=0;y<h;y++) for(int x=0;x<w;x++){
        for(int ch=0;ch<3;ch++){
            int mean, sc;
            forward_pixel(m, im, states, w, h, x, y, ch, &mean, &sc);
            uint16_t freq[256], cdf[257];
            freq_table(mean, sc, freq, cdf);
            int v=rgba[((y*w+x)*4)+ch];
            if(0) fprintf(stderr,"E\n");
            re_symbol(&rc, cdf, v);
            im[((y*w+x)*4)+ch]=(uint8_t)v;
        }
        im[((y*w+x)*4)+3]=rgba[((y*w+x)*4)+3];
    }
    re_finish(&rc);
    int ab = m->adapter_on ? adapter_bytes() : 0;
    size_t total = 1 + (size_t)ab + rc.len;
    uint8_t *buf=malloc(total);
    buf[0]=(uint8_t)(m->adapter_on?1:0);
    if(ab) pack_adapter(m, buf+1);
    memcpy(buf+1+ab, rc.out, rc.len);
    *out=buf; *out_len=total;
    free(rc.out); free(im); free(states);
    return 0;
}

static int decode_image(Model *m, const uint8_t *payload, size_t len, uint8_t *rgba, int w, int h){
    if(len<1) return 1;
    size_t p=0;
    int on=payload[p++];
    if(on){
        if(unpack_adapter(m, payload+p, len-p)) return 1;
        p += (size_t)adapter_bytes();
    } else m->adapter_on=0;
    if(p>len) return 1;
    uint8_t *states=calloc((size_t)w*h*STATE,1);
    memset(rgba,0,(size_t)w*h*4);
    RDec rd; rd_init(&rd, payload+p, len-p);
    for(int y=0;y<h;y++) for(int x=0;x<w;x++){
        for(int ch=0;ch<3;ch++){
            int mean, sc;
            forward_pixel(m, rgba, states, w, h, x, y, ch, &mean, &sc);
            uint16_t freq[256], cdf[257];
            freq_table(mean, sc, freq, cdf);
            int v=rd_symbol(&rd, cdf);
            if(0) fprintf(stderr,"D\n");
            if(rd.err){ free(states); return 1; }
            rgba[((y*w+x)*4)+ch]=(uint8_t)v;
        }
        rgba[((y*w+x)*4)+3]=255;
    }
    free(states);
    return rd.err;
}

int main(int argc, char **argv){
    if(argc<2){ fprintf(stderr,"usage: hpneural e model [adapter] | d model\n"); return 1; }
    if(argv[1][0]=='e'){
        if(argc<5){ fprintf(stderr,"usage: hpneural e W H model [adapter]\n"); return 1; }
        int w=atoi(argv[2]), h=atoi(argv[3]);
        if(w<1||h<1||w>65535||h>65535) return 1;
        Model m;
        if(load_model(argv[4], &m)){ fprintf(stderr,"bad model\n"); return 1; }
        if(argc>=6){
            FILE *f=fopen(argv[5],"rb");
            if(!f) return 1;
            uint8_t buf[4096];
            size_t n=fread(buf,1,sizeof buf,f);
            fclose(f);
            if(unpack_adapter(&m, buf, n)){ fprintf(stderr,"bad adapter\n"); return 1; }
        }
        size_t n=(size_t)w*h;
        uint8_t *rgba=malloc(n*4);
        if(fread(rgba,1,n*4,stdin)!=n*4){ fprintf(stderr,"short input\n"); return 1; }
        /* neural mode codes RGB; alpha must be 255 */
        for(size_t i=0;i<n;i++) if(rgba[i*4+3]!=255){ fprintf(stderr,"alpha not opaque\n"); return 1; }
        uint8_t *payload; size_t plen;
        encode_image(&m, rgba, w, h, &payload, &plen);
        uint8_t hdr[11]={'H','N','1', (uint8_t)w,(uint8_t)(w>>8),(uint8_t)h,(uint8_t)(h>>8),
                         (uint8_t)plen,(uint8_t)(plen>>8),(uint8_t)(plen>>16),(uint8_t)(plen>>24)};
        fwrite(hdr,1,11,stdout);
        fwrite(payload,1,plen,stdout);
        uint32_t crc=crc32_bytes(rgba, n*4);
        uint8_t cb[4]={(uint8_t)crc,(uint8_t)(crc>>8),(uint8_t)(crc>>16),(uint8_t)(crc>>24)};
        fwrite(cb,1,4,stdout);
        free(payload); free(rgba);
        return 0;
    }
    if(argv[1][0]=='d'){
        if(argc<3){ fprintf(stderr,"usage: hpneural d model\n"); return 1; }
        Model m;
        if(load_model(argv[2], &m)){ fprintf(stderr,"bad model\n"); return 1; }
        uint8_t hdr[11];
        if(fread(hdr,1,11,stdin)!=11 || memcmp(hdr,"HN1",3)){ fprintf(stderr,"bad header\n"); return 1; }
        int w=hdr[3]|(hdr[4]<<8), h=hdr[5]|(hdr[6]<<8);
        uint32_t plen=hdr[7]|(hdr[8]<<8)|(hdr[9]<<16)|(hdr[10]<<24);
        if(w<1||h<1||plen> (1u<<28)) return 1;
        uint8_t *payload=malloc(plen);
        if(fread(payload,1,plen,stdin)!=plen) return 1;
        uint8_t cb[4];
        if(fread(cb,1,4,stdin)!=4) return 1;
        size_t n=(size_t)w*h;
        uint8_t *rgba=malloc(n*4);
        if(decode_image(&m, payload, plen, rgba, w, h)){ fprintf(stderr,"decode failed\n"); return 1; }
        uint32_t want=cb[0]|(cb[1]<<8)|(cb[2]<<16)|(cb[3]<<24);
        if(want!=crc32_bytes(rgba,n*4)){ fprintf(stderr,"checksum mismatch\n"); return 1; }
        fwrite(rgba,1,n*4,stdout);
        free(payload); free(rgba);
        return 0;
    }
    return 1;
}
