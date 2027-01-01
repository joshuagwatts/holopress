/* HoloPress learned lane C: trunk fixed-point CDF evaluator (C reference).
   Creator: Joshua Garrett Watts / Holowatts. Spec: SPEC_TRUNK_CDF.md.
   Integer only. Mirrors cdf_int.py ChanParams exactly.
   Modes: ./cdf_eval testvec   -> print CDF hash for fixed vectors
          ./cdf_eval bench N   -> timing: materialize + pointwise search */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>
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

/* fixed test vectors; Python prints the same hash (test_cdf.py) */
static const int32_t VEC[][20] = {
    /* mu1 ls1 mu2 ls2 wlog alog wv[6] cand[6] rmin tot */
    {512, -6144, -3840, -6144, 7168, 17152, -136192, 298496, 303104, -82944, 325632, 96256, 0, 40, 40, 52, 0, 63, -91, 32768},
    {0, 3277, 1024, 8192, 0, -9011, 2458, 1638, 0, -819, -2458, -4096, -2, 0, 1, 3, -5, 2, -128, 32768},
    {-200000, 20480, 200000, -6144, -49152, 49152, 524287, -524288, 0, 0, 0, 0, -300, 300, 0, 255, -255, 17, -510, 65536},
    {262144, -6144, -262144, 20480, 49152, -49152, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 255, 262144},
};
static uint64_t fnv(const uint32_t *v, int n, uint64_t h) {
    for (int i = 0; i < n; i++)
        for (int b = 0; b < 4; b++) {
            h ^= (v[i] >> (8 * b)) & 255; h *= 1099511628211ULL;
        }
    return h;
}
int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "testvec")) {
        uint64_t h = 1469598103934665603ULL;
        for (unsigned vi = 0; vi < sizeof(VEC) / sizeof(VEC[0]); vi++) {
            const int32_t *v = VEC[vi];
            Chan c;
            chan_init(&c, v[0], v[1], v[2], v[3], v[4], v[5], v + 6, v + 12, v[18], v[19]);
            uint32_t cdf[257];
            for (int k = 0; k < 257; k++) cdf[k] = cdf_at(&c, k);
            h = fnv(cdf, 257, h);
            printf("vec%u cdf[0,1,128,255,256]=%u,%u,%u,%u,%u\n", vi,
                   cdf[0], cdf[1], cdf[128], cdf[255], cdf[256]);
        }
        printf("fnv1a64 %016llx\n", (unsigned long long)h);
        return 0;
    }
    /* bench: synthetic realistic params, N channel-pixels.
       Path A materialize CDF[257]; Path B pointwise decode search
       (binary search 8 cdf_at + freq 2 cdf_at) + chan_init both. */
    long N = argc > 2 ? atol(argv[2]) : 200000;
    uint32_t rng = 12345;
    volatile uint64_t sink = 0;
    for (int path = 0; path < 2; path++) {
        struct timespec t0, t1;
        clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t0);
        for (long i = 0; i < N; i++) {
            rng = rng * 1664525u + 1013904223u;
            int32_t mu1 = (int32_t)(rng >> 8) % 24576 - 12288;
            int32_t ls1 = -6144 + (int32_t)(rng >> 16) % 12288;
            int32_t mu2 = (int32_t)(rng >> 4) % 24576 - 12288;
            int32_t ls2 = -6144 + (int32_t)(rng >> 20) % 16384;
            int32_t wv[6], cand[6];
            for (int j = 0; j < 6; j++) {
                rng = rng * 1664525u + 1013904223u;
                wv[j] = (int32_t)(rng >> 8) % 32768 - 16384;
                cand[j] = (int32_t)(rng >> 16) % 65 - 32;
            }
            Chan c;
            chan_init(&c, mu1, ls1, mu2, ls2, 2048, -4096, wv, cand, -128, 32768);
            if (path == 0) {
                uint32_t cdf[257];
                for (int k = 0; k < 257; k++) cdf[k] = cdf_at(&c, k);
                sink += cdf[128] + cdf[256];
            } else {
                uint32_t code = (rng >> 8) % 32768;
                int lo = 0, hi = 255;
                while (lo < hi) {
                    int mid = (lo + hi + 1) / 2;
                    if (cdf_at(&c, mid) <= code) lo = mid; else hi = mid - 1;
                }
                sink += lo + cdf_at(&c, lo + 1) - cdf_at(&c, lo);
            }
        }
        clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t1);
        double secs = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9;
        printf("path %s: %.1f ns/chan-px (N=%ld sink=%llu)\n",
               path == 0 ? "materialize257" : "pointwise-search",
               secs * 1e9 / N, N, (unsigned long long)sink);
    }
    return 0;
}
