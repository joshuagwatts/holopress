/* HoloPress v3 B value-set layer: C decode costing (SPEC.md).
 * Creator: Joshua Garrett Watts / Holowatts.
 * Implements ONLY the set-layer decode step (store lookup, P_V freq sum,
 * in-set CDF build / escape hole adjustment, range decode, eps update,
 * insert) fed synthetic CDF tables, plus the matching encoder to make
 * the streams and a naive single-CDF variant for comparison.
 * Build: gcc -O3 -march=native -o bench_set bench_set.c -lm
 * Usage: ./bench_set [TOT]   (default 32768)
 *        ./bench_set testvec (range-coder cross-check vector)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <time.h>

static uint32_t TOT = 32768;
#define CAP 16
#define EPS_SCALE 16384
static const uint16_t EPS_INIT[4] = {14746, 10650, 5734, 1638};

/* ---------------- rng ---------------- */
static uint64_t rng_state = 0x9E3779B97F4A7C15ULL;
static inline uint64_t rng64(void) {
    uint64_t x = rng_state;
    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
    rng_state = x;
    return x * 0x2545F4914F6CDD1DULL;
}
static inline uint32_t rng_below(uint32_t n) { return (uint32_t)(rng64() % n); }
static inline double rng_unit(void) { return (rng64() >> 11) * (1.0 / 9007199254740992.0); }

/* ---------------- range coder (same algorithm as intset.py) ---------------- */
#define TOPV (1u << 24)
typedef struct {
    uint64_t low; uint32_t range; uint8_t cache; uint64_t cache_size;
    uint8_t *out; size_t len, cap;
} REnc;
static void renc_init(REnc *e, size_t cap) {
    e->low = 0; e->range = 0xFFFFFFFFu; e->cache = 0; e->cache_size = 1;
    e->out = malloc(cap); e->len = 0; e->cap = cap;
}
static inline void renc_byte(REnc *e, uint8_t b) {
    if (e->len == e->cap) { e->cap *= 2; e->out = realloc(e->out, e->cap); }
    e->out[e->len++] = b;
}
static inline void renc_shift_low(REnc *e) {
    if (e->low < 0xFF000000ULL || (e->low >> 32)) {
        uint32_t carry = (uint32_t)(e->low >> 32);
        renc_byte(e, (uint8_t)(e->cache + carry));
        for (uint64_t i = 1; i < e->cache_size; i++)
            renc_byte(e, (uint8_t)(0xFF + carry));
        e->cache = (uint8_t)(e->low >> 24);
        e->cache_size = 0;
    }
    e->cache_size++;
    e->low = (uint32_t)(e->low << 8);
}
static inline void renc_encode(REnc *e, uint32_t cum, uint32_t freq, uint32_t total) {
    uint32_t q = e->range / total;
    e->low += (uint64_t)q * cum;
    e->range = q * freq;
    while (e->range < TOPV) { e->range <<= 8; renc_shift_low(e); }
}
static inline void renc_encode_q(REnc *e, uint32_t q, uint32_t cum, uint32_t freq) {
    e->low += (uint64_t)q * cum;
    e->range = q * freq;
    while (e->range < TOPV) { e->range <<= 8; renc_shift_low(e); }
}
static inline void renc_encode_pow2(REnc *e, uint32_t cum, uint32_t freq, int shift) {
    uint32_t q = e->range >> shift;
    e->low += (uint64_t)q * cum;
    e->range = q * freq;
    while (e->range < TOPV) { e->range <<= 8; renc_shift_low(e); }
}
static void renc_finish(REnc *e) { for (int i = 0; i < 5; i++) renc_shift_low(e); }

typedef struct {
    const uint8_t *data; size_t len, pos;
    uint32_t range, code;
} RDec;
static inline uint8_t rdec_next(RDec *d) {
    return d->pos < d->len ? d->data[d->pos++] : (d->pos++, 0);
}
static void rdec_init(RDec *d, const uint8_t *data, size_t len) {
    d->data = data; d->len = len; d->pos = 0; d->range = 0xFFFFFFFFu; d->code = 0;
    for (int i = 0; i < 5; i++) d->code = (d->code << 8) | rdec_next(d);
}
static inline void rdec_norm(RDec *d) {
    while (d->range < TOPV) {
        d->code = (d->code << 8) | rdec_next(d);
        d->range <<= 8;
    }
}
static inline uint32_t rdec_cum(RDec *d, uint32_t total) {
    uint32_t q = d->range / total;
    uint32_t c = d->code / q;
    return c >= total ? total - 1 : c;
}
static inline void rdec_update_q(RDec *d, uint32_t q, uint32_t cum, uint32_t freq) {
    d->code -= q * cum;
    d->range = q * freq;
    rdec_norm(d);
}

/* ---------------- eps / buckets ---------------- */
static inline int eps_update(int e, int y) {
    int delta = (y ? EPS_SCALE : 0) - e;
    int step = (abs(delta) + 32) >> 6;
    e += delta < 0 ? -step : step;
    return e < 64 ? 64 : e > 16320 ? 16320 : e;
}
static inline int pv_bucket(uint32_t pv) {
    if (5 * pv < TOT) return 0;
    if (2 * pv < TOT) return 1;
    if (5 * pv < 4 * TOT) return 2;
    return 3;
}
static inline int nv_bucket(int nv) {
    return nv == 1 ? 0 : nv == 2 ? 1 : nv <= 4 ? 2 : nv <= 8 ? 3 : 4;
}
static void eps_reset(uint16_t eps[20]) {
    for (int vb = 0; vb < 5; vb++)
        for (int pv = 0; pv < 4; pv++) eps[vb * 4 + pv] = EPS_INIT[pv];
}

/* ---------------- stores ---------------- */
/* Direct: exact (R,G) key space is 65536. state 0=unseen 1..16=count 17=overflow */
static uint8_t *direct_state;          /* [65536] */
static uint8_t (*direct_vals)[16];     /* [65536][16] sorted */
/* Hash: open addressing, for generalized keys up to ~1M distinct */
typedef struct { uint32_t key; uint8_t n; uint8_t vals[16]; uint8_t pad[3]; } HEntry;
static HEntry *hash_tab;
static uint32_t hash_cap, hash_mask;
static uint32_t *hash_touched; static size_t hash_touched_n;
#define HEMPTY 0xFFFFFFFFu

static void store_alloc(void) {
    direct_state = calloc(65536, 1);
    direct_vals = malloc(65536 * 16);
}
static void hash_alloc(uint32_t cap_pow2) {
    free(hash_tab); free(hash_touched);
    hash_cap = cap_pow2; hash_mask = cap_pow2 - 1;
    hash_tab = malloc((size_t)hash_cap * sizeof(HEntry));
    hash_touched = malloc((size_t)hash_cap * sizeof(uint32_t));
    for (uint32_t i = 0; i < hash_cap; i++) { hash_tab[i].key = HEMPTY; hash_tab[i].n = 0; }
    hash_touched_n = 0;
}
static void direct_reset(void) { memset(direct_state, 0, 65536); }
static void hash_reset(void) {
    for (size_t i = 0; i < hash_touched_n; i++) {
        hash_tab[hash_touched[i]].key = HEMPTY;
        hash_tab[hash_touched[i]].n = 0;
    }
    hash_touched_n = 0;
}
static inline uint32_t hash_slot(uint32_t key) {
    uint32_t h = key * 2654435761u;
    uint32_t i = h >> (32 - __builtin_ctz(hash_cap));
    while (hash_tab[i].key != HEMPTY && hash_tab[i].key != key)
        i = (i + 1) & hash_mask;
    return i;
}

/* Insert B into store entry identified by slot/idx with current count n.
 * STORE: 0=direct 1=hash. For hash unseen, slot is the empty claim slot. */
#define STORE_INSERT(STORE, slot, n, key, B) do { \
    if ((n) == 0) { \
        if (STORE) { hash_tab[slot].key = (key); hash_tab[slot].n = 1; \
                     hash_tab[slot].vals[0] = (B); \
                     hash_touched[hash_touched_n++] = (slot); } \
        else { direct_state[slot] = 1; direct_vals[slot][0] = (B); } \
    } else if ((n) <= CAP) { \
        uint8_t *v = (STORE) ? hash_tab[slot].vals : direct_vals[slot]; \
        int i_ = 0; while (i_ < (n) && v[i_] < (B)) i_++; \
        if (i_ >= (n) || v[i_] != (B)) { \
            if ((n) >= CAP) { if (STORE) hash_tab[slot].n = 17; else direct_state[slot] = 17; } \
            else { memmove(v + i_ + 1, v + i_, (n) - i_); v[i_] = (B); \
                   if (STORE) hash_tab[slot].n = (n) + 1; else direct_state[slot] = (n) + 1; } \
        } \
    } \
} while (0)

/* ---------------- codec (macro-generated variants) ---------------- */
/* CODEC 0 = escape+conditional (SPEC), 1 = naive single-CDF rescale.
 * Data: keys[N] uint32, B[N] uint8, cdfidx[N] uint8 into pool[64][257]. */
static uint32_t cdf_pool[64][257];
static uint32_t recip_tab[32769];
static long stat_applied, stat_hits, stat_nv;
static inline uint32_t recip_q(uint32_t range, uint32_t total) {
    return (uint32_t)(((uint64_t)range * recip_tab[total]) >> 32);
}

#define GEN_CODEC(NAME, STORE, CODEC) \
static size_t NAME##_encode(const uint32_t *keys, const uint8_t *B, \
                            const uint8_t *cdfidx, size_t N, uint8_t **out) { \
    uint16_t eps[20]; eps_reset(eps); \
    if (STORE) hash_reset(); else direct_reset(); \
    REnc e; renc_init(&e, N * 2 + 64); \
    for (size_t i = 0; i < N; i++) { \
        uint32_t key = keys[i]; uint8_t b = B[i]; \
        const uint32_t *cdf = cdf_pool[cdfidx[i]]; \
        uint32_t slot; int n; const uint8_t *v; \
        if (STORE) { slot = hash_slot(key); n = hash_tab[slot].n; v = hash_tab[slot].vals; } \
        else { slot = key & 0xFFFF; n = direct_state[slot]; v = direct_vals[slot]; } \
        if (n >= 1 && n <= CAP) { \
            uint32_t freqs[16]; uint32_t pv = 0; \
            for (int j = 0; j < n; j++) { freqs[j] = cdf[v[j] + 1] - cdf[v[j]]; pv += freqs[j]; } \
            int ctx = nv_bucket(n) * 4 + pv_bucket(pv); \
            int eq = eps[ctx]; \
            int iB = 0; while (iB < n && v[iB] < b) iB++; \
            int hit = iB < n && v[iB] == b; \
            stat_applied++; stat_hits += hit; stat_nv += n; \
            if (CODEC == 0 || CODEC == 2) { \
                if (hit) { \
                    renc_encode_pow2(&e, 0, EPS_SCALE - eq, 14); \
                    uint32_t cum = 0; for (int j = 0; j < iB; j++) cum += freqs[j]; \
                    if (CODEC == 2) renc_encode_q(&e, recip_q(e.range, pv), cum, freqs[iB]); \
                    else renc_encode(&e, cum, freqs[iB], pv); \
                } else { \
                    renc_encode_pow2(&e, EPS_SCALE - eq, eq, 14); \
                    uint32_t sub = 0; for (int j = 0; j < iB; j++) sub += freqs[j]; \
                    if (CODEC == 2) renc_encode_q(&e, recip_q(e.range, TOT - pv), cdf[b] - sub, cdf[b + 1] - cdf[b]); \
                    else renc_encode(&e, cdf[b] - sub, cdf[b + 1] - cdf[b], TOT - pv); \
                } \
            } else { \
                uint32_t C[257]; build_naive_cdf(cdf, v, n, pv, eq, C); \
                renc_encode_pow2(&e, C[b], C[b + 1] - C[b], 15); \
            } \
            eps[ctx] = eps_update(eq, hit ? 0 : 1); \
        } else { \
            renc_encode_pow2(&e, cdf[b], cdf[b + 1] - cdf[b], 15); \
        } \
        STORE_INSERT(STORE, slot, n, key, b); \
    } \
    renc_finish(&e); *out = e.out; return e.len; \
} \
static void NAME##_decode(const uint8_t *data, size_t len, const uint32_t *keys, \
                          const uint8_t *cdfidx, size_t N, uint8_t *Bout) { \
    uint16_t eps[20]; eps_reset(eps); \
    if (STORE) hash_reset(); else direct_reset(); \
    RDec d; rdec_init(&d, data, len); \
    for (size_t i = 0; i < N; i++) { \
        uint32_t key = keys[i]; \
        const uint32_t *cdf = cdf_pool[cdfidx[i]]; \
        uint32_t slot; int n; const uint8_t *v; \
        if (STORE) { slot = hash_slot(key); n = hash_tab[slot].n; v = hash_tab[slot].vals; } \
        else { slot = key & 0xFFFF; n = direct_state[slot]; v = direct_vals[slot]; } \
        uint8_t b; \
        if (n >= 1 && n <= CAP) { \
            uint32_t freqs[16]; uint32_t pv = 0; \
            for (int j = 0; j < n; j++) { freqs[j] = cdf[v[j] + 1] - cdf[v[j]]; pv += freqs[j]; } \
            int ctx = nv_bucket(n) * 4 + pv_bucket(pv); \
            int eq = eps[ctx]; \
            if (CODEC == 0 || CODEC == 2) { \
                uint32_t q = d.range >> 14; \
                uint32_t bound = q * (EPS_SCALE - eq); \
                if (d.code < bound) { \
                    d.range = bound; rdec_norm(&d); \
                    eps[ctx] = eps_update(eq, 0); \
                    uint32_t q2 = CODEC == 2 ? recip_q(d.range, pv) : d.range / pv; \
                    uint32_t acc = 0; b = v[n - 1]; uint32_t bacc = pv - freqs[n - 1], bfreq = freqs[n - 1]; \
                    for (int j = 0; j < n; j++) { \
                        if (d.code < q2 * (acc + freqs[j])) { b = v[j]; bacc = acc; bfreq = freqs[j]; break; } \
                        acc += freqs[j]; \
                    } \
                    rdec_update_q(&d, q2, bacc, bfreq); \
                } else { \
                    d.code -= bound; d.range = q * eq; rdec_norm(&d); \
                    eps[ctx] = eps_update(eq, 1); \
                    uint32_t total = TOT - pv; \
                    uint32_t q2 = CODEC == 2 ? recip_q(d.range, total) : d.range / total; \
                    uint32_t prefix[17]; prefix[0] = 0; \
                    for (int j = 0; j < n; j++) prefix[j + 1] = prefix[j] + freqs[j]; \
                    int lo = 0, hi = 255; \
                    while (lo < hi) { \
                        int mid = (lo + hi) >> 1; \
                        int k = 0; while (k < n && v[k] <= mid) k++; \
                        if (q2 * (cdf[mid + 1] - prefix[k]) > d.code) hi = mid; else lo = mid + 1; \
                    } \
                    b = (uint8_t)lo; \
                    { int k = 0; while (k < n && v[k] < b) k++; \
                      while (k < n && v[k] == b) { b--; k = 0; while (k < n && v[k] < b) k++; } \
                      rdec_update_q(&d, q2, cdf[b] - prefix[k], cdf[b + 1] - cdf[b]); } \
                } \
            } else { \
                uint32_t C[257]; build_naive_cdf(cdf, v, n, pv, eq, C); \
                uint32_t q2 = d.range >> 15; \
                int lo = 0, hi = 255; \
                while (lo < hi) { int mid = (lo + hi) >> 1; \
                    if (q2 * C[mid + 1] > d.code) hi = mid; else lo = mid + 1; } \
                b = (uint8_t)lo; \
                rdec_update_q(&d, q2, C[b], C[b + 1] - C[b]); \
                int hit = 0; for (int j = 0; j < n; j++) if (v[j] == b) hit = 1; \
                eps[ctx] = eps_update(eq, hit ? 0 : 1); \
            } \
        } else { \
            uint32_t q2 = d.range >> 15; \
            int lo = 0, hi = 255; \
            while (lo < hi) { int mid = (lo + hi) >> 1; \
                if (q2 * cdf[mid + 1] > d.code) hi = mid; else lo = mid + 1; } \
            b = (uint8_t)lo; \
            rdec_update_q(&d, q2, cdf[b], cdf[b + 1] - cdf[b]); \
        } \
        Bout[i] = b; \
        STORE_INSERT(STORE, slot, n, key, b); \
    } \
}

/* Naive single-CDF: C[b] = (b+1) + floor((TOT-256) * CDF_set(b)) with
 * CDF_set from branch rescaling, via precomputed fixed-point multipliers.
 * Monotone clamp + cap guarantee freq>=1, C[256]=TOT. */
static void build_naive_cdf(const uint32_t *cdf, const uint8_t *v, int n,
                            uint32_t pv, int eq, uint32_t C[257]) {
    uint64_t min_ = ((uint64_t)(TOT - 256) * (EPS_SCALE - eq) << 32) /
                    ((uint64_t)EPS_SCALE * pv);
    uint64_t mout = ((uint64_t)(TOT - 256) * eq << 32) /
                    ((uint64_t)EPS_SCALE * (TOT - pv));
    uint32_t A = 0; int j = 0;
    C[0] = 0;
    for (int b = 0; b < 256; b++) {
        if (j < n && v[j] == b) { A += cdf[b + 1] - cdf[b]; j++; }
        uint32_t D = cdf[b + 1] - A;
        uint32_t c = (uint32_t)(b + 1) + (uint32_t)(((uint64_t)A * min_ + (uint64_t)D * mout) >> 32);
        uint32_t lo_c = C[b] + 1, hi_c = TOT - (255 - b);
        if (c < lo_c) c = lo_c;
        if (c > hi_c) c = hi_c;
        C[b + 1] = c;
    }
    C[256] = TOT;
}

GEN_CODEC(direct_esc, 0, 0)
GEN_CODEC(hash_esc, 1, 0)
GEN_CODEC(direct_esc_recip, 0, 2)
GEN_CODEC(direct_naive, 0, 1)
GEN_CODEC(hash_naive, 1, 1)

/* ---------------- synthetic data ---------------- */
static void build_pool(void) {
    for (int t = 0; t < 64; t++) {
        double center = t * 4 + 2;
        double scale = 1.5 + (t % 4) * 3.0;
        double p[256], F = 0, tot = 0;
        for (int b = 0; b < 256; b++) { p[b] = exp(-fabs(b - center) / scale) + 1e-5; tot += p[b]; }
        cdf_pool[t][0] = 0;
        for (int b = 0; b < 256; b++) {
            F += p[b] / tot;
            uint32_t c = (uint32_t)(b + 1) + (uint32_t)floor((TOT - 256) * (b == 255 ? 1.0 : F));
            cdf_pool[t][b + 1] = c;
        }
        cdf_pool[t][256] = TOT;
    }
}

/* realistic: K distinct 16-bit keys, locality, B mostly key-determined */
static void gen_realistic(size_t N, int K, uint32_t *keys, uint8_t *B, uint8_t *cdfidx, double p_base) {
    uint16_t *kval = malloc(K * 2);
    uint8_t *kbase = malloc(K);
    for (int i = 0; i < K; i++) { kval[i] = rng_below(65536); kbase[i] = rng_below(256); }
    int cur = 0;
    for (size_t i = 0; i < N; i++) {
        double u = rng_unit();
        if (u < 0.55) { /* stay */ }
        else if (u < 0.85) cur = (cur + 1 + rng_below(8)) % K;
        else { double w = rng_unit(); cur = (int)(K * w * w) % K; }
        keys[i] = kval[cur];
        int b;
        double r = rng_unit();
        if (r < p_base) b = kbase[cur];
        else if (r < p_base + 0.15) b = kbase[cur] + (int)rng_below(5) - 2;
        else b = rng_below(256);
        b = b < 0 ? 0 : b > 255 ? 255 : b;
        B[i] = b;
        int ci = (b + (int)rng_below(17) - 8) >> 2;
        cdfidx[i] = ci < 0 ? 0 : ci > 63 ? 63 : ci;
    }
    free(kval); free(kbase);
}

/* stress: D distinct 32-bit keys, shuffled, repeated; B key-determined */
static void gen_stress(size_t N, uint32_t D, uint32_t *keys, uint8_t *B, uint8_t *cdfidx) {
    uint32_t *perm = malloc((size_t)D * 4);
    for (uint32_t i = 0; i < D; i++) perm[i] = i * 2654435761u; /* bijection: D distinct */
    for (uint32_t i = D - 1; i > 0; i--) {
        uint32_t j = rng_below(i + 1);
        uint32_t t = perm[i]; perm[i] = perm[j]; perm[j] = t;
    }
    for (size_t i = 0; i < N; i++) {
        uint32_t k = perm[i % D];
        keys[i] = k;
        int b = (int)((k * 40503u) >> 8) & 0xFF;
        if (rng_unit() < 0.10) b = (b + 1 + rng_below(3)) & 0xFF;
        B[i] = b;
        int ci = b >> 2; cdfidx[i] = ci > 63 ? 63 : ci;
    }
    free(perm);
}

static double now_s(void) {
    /* thread CPU time: excludes preemption by other tenants on this
     * shared VM; wall clock here is dominated by contention */
    struct timespec ts; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts);
    return ts.tv_sec + ts.tv_nsec * 1e-9;
}
static int cmp_double(const void *a, const void *b) {
    double x = *(const double *)a, y = *(const double *)b;
    return x < y ? -1 : x > y ? 1 : 0;
}

typedef size_t (*EncFn)(const uint32_t *, const uint8_t *, const uint8_t *, size_t, uint8_t **);
typedef void (*DecFn)(const uint8_t *, size_t, const uint32_t *, const uint8_t *, size_t, uint8_t *);

static void bench(const char *label, EncFn enc, DecFn dec,
                  const uint32_t *keys, const uint8_t *B, const uint8_t *cdfidx,
                  size_t N, int reps) {
    uint8_t *stream = NULL;
    stat_applied = stat_hits = stat_nv = 0;
    double t0 = now_s();
    size_t slen = enc(keys, B, cdfidx, N, &stream);
    double enc_s = now_s() - t0;
    uint8_t *Bout = malloc(N);
    double times[16];
    for (int r = 0; r < reps; r++) {
        t0 = now_s();
        dec(stream, slen, keys, cdfidx, N, Bout);
        times[r] = now_s() - t0;
        if (memcmp(Bout, B, N) != 0) {
            printf("%s ROUNDTRIP FAIL rep %d\n", label, r);
            exit(1);
        }
    }
    qsort(times, reps, sizeof(double), cmp_double);
    double med = times[reps / 2], best = times[0];
    printf("%-28s stream %8zu B (%5.3f b/px) applied %.3f hit %.3f mean|V| %.2f enc %6.1f ns/px | "
           "dec median %6.2f ns/px  best %6.2f  %6.1f Mpx/s  %6.1f MB/s(B) %6.1f MB/s(RGB)  PASS\n",
           label, slen, 8.0 * slen / N,
           (double)stat_applied / N,
           stat_applied ? (double)stat_hits / stat_applied : 0.0,
           stat_applied ? (double)stat_nv / stat_applied : 0.0,
           enc_s / N * 1e9,
           med / N * 1e9, best / N * 1e9, N / med / 1e6, N / med / 1e6, 3 * N / med / 1e6);
    free(stream); free(Bout);
}

int main(int argc, char **argv) {
    setvbuf(stdout, NULL, _IOLBF, 0);
    if (argc > 1 && strcmp(argv[1], "testvec") == 0) {
        /* fixed symbol list; Python intset must produce identical bytes */
        static const uint32_t syms[][3] = {
            {0, 3000, 4096}, {0, 17, 12345}, {12344, 1, 12345},
            {0, 1, 32768}, {32767, 1, 32768}, {100, 200, 999},
            {0, 4080, 4096}, {4080, 16, 4096}, {5000, 5000, 32768},
            {0, 65535, 65536}, {65535, 1, 65536}, {3, 7, 16}};
        REnc e; renc_init(&e, 64);
        for (size_t i = 0; i < sizeof(syms) / sizeof(syms[0]); i++)
            renc_encode(&e, syms[i][0], syms[i][1], syms[i][2]);
        renc_finish(&e);
        for (size_t i = 0; i < e.len; i++) printf("%02x", e.out[i]);
        printf("\n");
        return 0;
    }
    if (argc > 1) TOT = strtoul(argv[1], NULL, 10);
    if (TOT != 32768) { fprintf(stderr, "bench hardcodes TOT=32768 pow2 shifts\n"); return 2; }
    printf("TOT=%u  sizeof(HEntry)=%zu\n", TOT, sizeof(HEntry));
    for (int t = 2; t <= 32768; t++) recip_tab[t] = (uint32_t)((1ULL << 32) / t);
    build_pool();
    store_alloc();

    size_t N = 1000000;
    uint32_t *keys = malloc(2000000 * 4);
    uint8_t *B = malloc(2000000), *cdfidx = malloc(2000000);

    printf("-- realistic: N=%zu, 14000 distinct 16-bit keys, locality, hit-heavy --\n", N);
    gen_realistic(N, 14000, keys, B, cdfidx, 0.80);
    bench("direct escape+cond", direct_esc_encode, direct_esc_decode, keys, B, cdfidx, N, 7);
    hash_alloc(32768);
    bench("hash32k escape+cond", hash_esc_encode, hash_esc_decode, keys, B, cdfidx, N, 7);
    bench("direct esc+cond recip-q", direct_esc_recip_encode, direct_esc_recip_decode, keys, B, cdfidx, N, 7);
    bench("direct naive-CDF256", direct_naive_encode, direct_naive_decode, keys, B, cdfidx, N, 3);

    printf("-- realistic small-key: 1500 distinct keys (Kodak-like density) --\n");
    gen_realistic(N, 1500, keys, B, cdfidx, 0.80);
    bench("direct escape+cond", direct_esc_encode, direct_esc_decode, keys, B, cdfidx, N, 7);
    N = 2000000;

    printf("-- realistic low-|V|: 14000 keys, B=key-base 97%% (val-like mean|V|~2.5) --\n");
    gen_realistic(N, 14000, keys, B, cdfidx, 0.97);
    bench("direct escape+cond", direct_esc_encode, direct_esc_decode, keys, B, cdfidx, N, 7);
    bench("direct esc+cond recip-q", direct_esc_recip_encode, direct_esc_recip_decode, keys, B, cdfidx, N, 7);

    printf("-- stress: N=%zu, 1000000 distinct 32-bit keys x2 passes --\n", N);
    gen_stress(N, 1000000, keys, B, cdfidx);
    hash_alloc(1 << 21);
    bench("hash2M escape+cond", hash_esc_encode, hash_esc_decode, keys, B, cdfidx, N, 5);
    bench("hash2M naive-CDF256", hash_naive_encode, hash_naive_decode, keys, B, cdfidx, N, 3);

    printf("-- memory --\n");
    printf("direct table: state 65536 B + vals %d B = %.3f MB (exact key space max)\n",
           65536 * 16, (65536 + 65536 * 16) / 1048576.0);
    printf("coarse direct: %.3f MB (16384 keys)\n", (16384 + 16384 * 16) / 1048576.0);
    for (int cap = 1 << 20; cap <= (1 << 22); cap <<= 1)
        printf("hash cap %d (load %.2f at 1M keys): table %.1f MB + touched %.1f MB\n",
               cap, 1000000.0 / cap, cap * sizeof(HEntry) / 1048576.0,
               cap * 4 / 1048576.0);
    printf("cdf pool (bench only): %.3f MB; per-pixel CDF buffer 257x4=%d B\n",
           sizeof(cdf_pool) / 1048576.0, 257 * 4);
    /* reset cost */
    double t0 = now_s();
    for (int i = 0; i < 1000; i++) direct_reset();
    printf("direct reset (memset 64KB state): %.2f us/image\n", (now_s() - t0) / 1000 * 1e6);
    return 0;
}
