/* HoloPress work-learn6 integer eval helper. Creator: Joshua Garrett Watts / Holowatts.
   CDF core copied from work-learn4/cdf_eval.c (mirrors cdf_int.py ChanParams);
   set layer mirrors work-v3int intset (cap16, eps Q14). TOT=65536.
   Stdin: 192B records (oadj36 i32, cand18 i16, R3 i16, rgb3 u8, pad3).
   Stdout: one JSON line of ideal integer bits. */
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include "cdf_tables.h"

#define Q20 (1u << 20)

static uint32_t sig_q20(int32_t t_q14) {
    if (t_q14 <= -262144) return SIG_LUT[0];
    if (t_q14 >= 262144) return SIG_LUT[2048];
    uint32_t u = (uint32_t)(t_q14 + 262144);
    uint32_t i = u >> 8, f = u & 255;
    uint32_t a = SIG_LUT[i], b = SIG_LUT[i + 1];
    return a + (uint32_t)(((uint64_t)(b - a) * f + 128) >> 8);
}
static uint32_t exp_q20(int32_t d_q12) {
    if (d_q12 <= -65536) return 0;
    if (d_q12 >= 0) return Q20;
    uint32_t u = (uint32_t)(d_q12 + 65536);
    uint32_t i = u >> 5, f = u & 31;
    uint32_t a = EXP_LUT[i], b = EXP_LUT[i + 1];
    return f ? a + (uint32_t)(((uint64_t)(b - a) * f + 16) >> 5) : a;
}
static uint32_t inv_s_q24(int32_t ls_q12) {
    int32_t ls = ls_q12 < -6144 ? -6144 : ls_q12 > 20480 ? 20480 : ls_q12;
    int32_t hi = ls >> 4;              /* arithmetic shift = floor for negatives in gcc/clang; spec: floor div */
    int32_t lo = ls - (hi << 4);       /* 0..15 */
    uint32_t a = INV_S_LUT[hi + 384], b = INV_S_LUT[hi + 385];
    return lo ? a + (uint32_t)(((int64_t)((int32_t)b - (int32_t)a) * lo + 8) >> 4) : a;
}
static int64_t round_shift(int64_t v, int sh) {
    int64_t half = 1LL << (sh - 1);
    return v >= 0 ? (v + half) >> sh : -((-v + half) >> sh);
}
static int32_t clamp32(int32_t v, int32_t lo, int32_t hi) {
    return v < lo ? lo : v > hi ? hi : v;
}

typedef struct {
    int32_t mu1, mu2, rmin, tot;
    uint32_t inv1, inv2, w, a, wv[6];
    int32_t sat1, sat2;
    int32_t cand[6];
    uint32_t mix_lo;
    uint64_t recip;
    /* neighbor cumulative points, sorted by value index */
    int32_t nb_b[6]; uint32_t nb_cum[6]; int nb_n;
} Chan;

static uint32_t sig_comp(int32_t dx, uint32_t inv, int32_t sat) {
    if (dx >= sat) return Q20;
    if (dx <= -sat) return 0;
    return sig_q20((int32_t)round_shift((int64_t)dx * inv, 22));
}
static uint32_t mix_cdf_q20(const Chan *c, int32_t x_q12) {
    uint32_t s1 = sig_comp(x_q12 - c->mu1, c->inv1, c->sat1);
    uint32_t s2 = sig_comp(x_q12 - c->mu2, c->inv2, c->sat2);
    return (uint32_t)(((uint64_t)c->w * s1 + (uint64_t)(Q20 - c->w) * s2 + Q20 / 2) >> 20);
}
static uint32_t nb_q20(const Chan *c, int32_t b) {
    uint32_t acc = 0;
    for (int i = 0; i < c->nb_n; i++)
        if (c->nb_b[i] <= b) acc = c->nb_cum[i];
    return acc;
}
static uint32_t num_q20(const Chan *c, int32_t b) {
    uint32_t mix = mix_cdf_q20(c, (c->rmin + b) * 4096 + 2048);
    uint32_t dmix = mix > c->mix_lo ? mix - c->mix_lo : 0;
    uint32_t t1 = (uint32_t)(((uint64_t)(Q20 - c->a) * dmix + Q20 / 2) >> 20);
    uint32_t t2 = (uint32_t)(((uint64_t)c->a * nb_q20(c, b) + Q20 / 2) >> 20);
    return t1 + t2 + (uint32_t)(b + 1) * 16;
}
static void chan_init(Chan *c, int32_t mu1, int32_t ls1, int32_t mu2, int32_t ls2,
                      int32_t w_logit, int32_t a_logit, const int32_t wv_logits[6],
                      const int32_t cand[6], int32_t rmin, int32_t tot) {
    c->tot = tot; c->rmin = rmin;
    c->mu1 = clamp32(mu1, -262144, 262144);
    c->mu2 = clamp32(mu2, -262144, 262144);
    c->inv1 = inv_s_q24(ls1); c->inv2 = inv_s_q24(ls2);
    c->w = sig_q20(clamp32(w_logit, -49152, 49152) << 2);
    uint32_t sa = sig_q20(clamp32(a_logit, -49152, 49152) << 2);
    c->a = (9 * sa + 5) / 10;
    int32_t wl[6], mx = -2147483647;
    for (int j = 0; j < 6; j++) {
        wl[j] = clamp32(wv_logits[j], -524288, 524287);
        if (wl[j] > mx) mx = wl[j];
        c->cand[j] = cand[j];
    }
    uint32_t e[6], E = 0;
    for (int j = 0; j < 6; j++) { e[j] = exp_q20(wl[j] - mx); E += e[j]; }
    uint64_t recip_e = (1ULL << 40) / E;
    for (int j = 0; j < 6; j++)
        c->wv[j] = (uint32_t)(((uint64_t)e[j] * recip_e) >> 20);
    c->sat1 = (int32_t)(((1ULL << 40) + c->inv1 - 1) / c->inv1);
    c->sat2 = (int32_t)(((1ULL << 40) + c->inv2 - 1) / c->inv2);
    /* neighbor points sorted by value index (insertion sort, <=6) */
    c->nb_n = 0;
    for (int j = 0; j < 6; j++) {
        int32_t bj = cand[j] - rmin;
        if (bj < 0 || bj > 255) continue;
        int i = c->nb_n++;
        while (i > 0 && c->nb_b[i - 1] > bj) {
            c->nb_b[i] = c->nb_b[i - 1]; c->nb_cum[i] = c->nb_cum[i - 1]; i--;
        }
        c->nb_b[i] = bj; c->nb_cum[i] = c->wv[j];
    }
    uint32_t acc = 0;
    for (int i = 0; i < c->nb_n; i++) { acc += c->nb_cum[i]; c->nb_cum[i] = acc; }
    c->mix_lo = mix_cdf_q20(c, rmin * 4096 - 2048);
    uint32_t denom = num_q20(c, 255);
    c->recip = (1ULL << 40) / denom;
}
static uint32_t cdf_at(const Chan *c, int32_t k) {
    if (k <= 0) return 0;
    if (k >= 256) return (uint32_t)c->tot;
    uint64_t f = ((uint64_t)num_q20(c, k - 1) * c->recip) >> 20;
    if (f > Q20) f = Q20;
    return (uint32_t)k + (uint32_t)(((uint64_t)(c->tot - 256) * f) >> 20);
}

/* ---- work-learn6 eval main: stream records, integer bits ---- */
#include <math.h>
#define TOTV 65536
#define EPS_SCALE 16384
typedef struct { int32_t oadj[36]; int16_t cand[18]; int16_t R[3];
                 uint8_t rgb[3]; uint8_t pad[3]; } Rec;
typedef struct { uint8_t n; uint8_t v[16]; } VSet; /* n=17 overflow */
static VSet sets_exact[65536];
static VSet sets_coarse[16384];
static int eps_exact[20], eps_coarse[20];
static void eps_init_all(int *eps) {
    static const int init[4] = {14746, 10650, 5734, 1638};
    for (int i = 0; i < 20; i++) eps[i] = init[i & 3];
}
static int eps_update(int e, int y) {
    int delta = (y ? EPS_SCALE : 0) - e;
    int step = (abs(delta) + 32) >> 6;
    if (delta < 0) step = -step;
    e += step;
    if (e < 64) e = 64;
    if (e > 16320) e = 16320;
    return e;
}
static int pv_bucket(uint32_t pv) {
    if (5u * pv < TOTV) return 0;
    if (2u * pv < TOTV) return 1;
    if (5u * pv < 4u * TOTV) return 2;
    return 3;
}
static int nv_bucket(int nv) {
    return nv == 1 ? 0 : nv == 2 ? 1 : nv <= 4 ? 2 : nv <= 8 ? 3 : 4;
}
/* B set-mode bits for one pixel; updates eps/applied/hits, not insert */
static double set_bits(VSet *s, int *eps, const Chan *c, int Bv,
                       uint32_t freqB, long *applied, long *hits) {
    if (s->n == 0 || s->n > 16)
        return -log2((double)freqB / TOTV);
    uint32_t freqs[16]; uint32_t pv = 0; int hit_i = -1;
    for (int i = 0; i < s->n; i++) {
        freqs[i] = cdf_at(c, s->v[i] + 1) - cdf_at(c, s->v[i]);
        pv += freqs[i];
        if (s->v[i] == Bv) hit_i = i;
    }
    int ctx = nv_bucket(s->n) * 4 + pv_bucket(pv);
    int e = eps[ctx];
    (*applied)++;
    double bits;
    if (hit_i >= 0) {
        (*hits)++;
        bits = -log2((double)(EPS_SCALE - e) / EPS_SCALE)
               - log2((double)freqs[hit_i] / pv);
        eps[ctx] = eps_update(e, 0);
    } else {
        bits = -log2((double)e / EPS_SCALE)
               - log2((double)freqB / (TOTV - pv));
        eps[ctx] = eps_update(e, 1);
    }
    return bits;
}
static void set_insert(VSet *s, int Bv) {
    if (s->n > 16) return;
    int i = 0;
    while (i < s->n && s->v[i] < Bv) i++;
    if (i < s->n && s->v[i] == Bv) return;
    if (s->n >= 16) { s->n = 17; return; }
    memmove(&s->v[i + 1], &s->v[i], s->n - i);
    s->v[i] = (uint8_t)Bv; s->n++;
}
int main(void) {
    eps_init_all(eps_exact); eps_init_all(eps_coarse);
    double bits_ch[3] = {0, 0, 0}, b_exact = 0, b_coarse = 0;
    long npx = 0, ex_app = 0, ex_hit = 0, co_app = 0, co_hit = 0;
    static Rec buf[8192];
    size_t got;
    while ((got = fread(buf, sizeof(Rec), 8192, stdin)) > 0) {
        for (size_t i = 0; i < got; i++) {
            Rec *r = &buf[i];
            int Rv = r->rgb[0], Gv = r->rgb[1], Bv = r->rgb[2];
            int vals[3] = {Gv, Rv, Bv};
            for (int ch = 0; ch < 3; ch++) {
                int32_t *o = &r->oadj[ch * 12];
                int32_t cand[6];
                for (int j = 0; j < 6; j++) cand[j] = r->cand[ch * 6 + j];
                Chan c;
                chan_init(&c, o[0], o[1], o[2], o[3], o[4], o[5],
                          &o[6], cand, r->R[ch] - vals[ch], TOTV);
                uint32_t freq = cdf_at(&c, vals[ch] + 1) - cdf_at(&c, vals[ch]);
                if (freq < 1) { fprintf(stderr, "freq<1\n"); return 2; }
                bits_ch[ch] += -log2((double)freq / TOTV);
                if (ch == 2) {
                    VSet *se = &sets_exact[(Rv << 8) | Gv];
                    VSet *sc = &sets_coarse[((Rv >> 1) << 7) | (Gv >> 1)];
                    b_exact += set_bits(se, eps_exact, &c, Bv, freq,
                                        &ex_app, &ex_hit);
                    b_coarse += set_bits(sc, eps_coarse, &c, Bv, freq,
                                         &co_app, &co_hit);
                    set_insert(se, Bv);
                    set_insert(sc, Bv);
                }
            }
            npx++;
        }
    }
    long ex_keys = 0, co_keys = 0;
    for (int i = 0; i < 65536; i++) if (sets_exact[i].n) ex_keys++;
    for (int i = 0; i < 16384; i++) if (sets_coarse[i].n) co_keys++;
    printf("{\"npx\": %ld, \"bits_ch\": [%.10f, %.10f, %.10f], "
           "\"b_none\": %.10f, \"b_exact\": %.10f, \"b_coarse\": %.10f, "
           "\"exact_applied\": %ld, \"exact_hits\": %ld, \"exact_keys\": %ld, "
           "\"coarse_applied\": %ld, \"coarse_hits\": %ld, "
           "\"coarse_keys\": %ld}\n",
           npx, bits_ch[0], bits_ch[1], bits_ch[2], bits_ch[2],
           b_exact, b_coarse, ex_app, ex_hit, ex_keys,
           co_app, co_hit, co_keys);
    return 0;
}
