/* HoloPress learned trunk upstream: pure-integer C skeleton.
   Creator: Joshua Garrett Watts / Holowatts.
   Spec: SPEC_TRUNK_UPSTREAM.md. Mirrors trunk_int.py exactly:
   integer features -> int8 matmuls (Q31 multiplier requant) ->
   per-column recurrent state + EMA -> integer adjust -> Q12
   mixture params (SPEC_TRUNK_CDF.md interface). No float, no libm.
   Decode shape is per-pixel serial: EMA_h feature at x+1 depends
   on the residual at x, so a row cannot batch (see spec §6).
   Modes:
     ./trunk hash W H    read W*H*3 RGB bytes stdin, print FNV-1a64
                         of oadj_q12 (int32 LE, raster) + final state
     ./trunk bench W H R synthetic image, R reps, ns/px + hash */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>
#include "trunk_const.h"

#define NF 76
#define HID 80
#define S 32
#define UD 14
#define Q20 (1 << 20)

static int32_t round_shift32(int32_t v, int sh) {  /* round(v/2^sh) half away */
    int32_t half = 1 << (sh - 1);
    return v >= 0 ? (v + half) >> sh : -((-v + half) >> sh);
}
static int64_t round_div(int64_t a, int64_t den) {
    int64_t q = (2 * (a >= 0 ? a : -a) + den) / (2 * den);
    return a >= 0 ? q : -q;
}
static int32_t requant(int32_t acc, int32_t M, int sh) {
    int64_t v = (int64_t)acc * M;
    int64_t half = 1LL << (sh - 1);
    return (int32_t)(v >= 0 ? (v + half) >> sh : -((-v + half) >> sh));
}
static int32_t floor_shr8(int32_t v) {  /* floor(v/256) */
    return v >= 0 ? v >> 8 : -(((-v) + 255) >> 8);
}
static int32_t clamp32(int32_t v, int32_t lo, int32_t hi) {
    return v < lo ? lo : v > hi ? hi : v;
}
static uint32_t sig_q20(int32_t t_q14) {
    if (t_q14 <= -262144) return SIG_LUT[0];
    if (t_q14 >= 262144) return SIG_LUT[2048];
    uint32_t u = (uint32_t)(t_q14 + 262144);
    uint32_t i = u >> 8, f = u & 255;
    uint32_t a = SIG_LUT[i], b = SIG_LUT[i + 1];
    return a + (uint32_t)(((uint64_t)(b - a) * f + 128) >> 8);
}
static int32_t tanh_q12_R6(int32_t R) {  /* tanh(R/6) Q12 */
    int32_t arg = (int32_t)round_div((int64_t)R * 16384, 3);
    return round_shift32(2 * (int32_t)sig_q20(arg) - Q20, 8);
}
static int32_t med3(int32_t a, int32_t b, int32_t c) {
    int32_t lo = a < b ? a : b, hi = a > b ? a : b;
    int32_t m = a + b - c;
    return m < lo ? lo : m > hi ? hi : m;
}
static int32_t floor_div(int32_t a, int32_t b) {  /* b>0 */
    return a >= 0 ? a / b : -(((-a) + b - 1) / b);
}
static int32_t gap_pred1(int32_t W, int32_t N, int32_t NW, int32_t NE,
                         int32_t WW, int32_t NN, int32_t NNE) {
    int32_t dh = abs(W - WW) + abs(N - NW) + abs(NE - N);
    int32_t dv = abs(W - NW) + abs(N - NN) + abs(NE - NNE);
    int32_t d = dh - dv;
    int32_t base = floor_div(W + N, 2) + floor_div(NE - NW, 4);
    int32_t lo = W < N ? W : N, hi = W > N ? W : N;
    base = clamp32(base, lo, hi);
    if (d > 80) return N;
    if (d > 32) return floor_div(W + 3 * N, 4);
    if (d > 8) return floor_div(3 * W + 5 * N, 8);
    if (d < -80) return W;
    if (d < -32) return floor_div(3 * W + N, 4);
    if (d < -8) return floor_div(5 * W + 3 * N, 8);
    return base;
}

/* matvec: acc[j] = sum_i in[i] * W[i*out+j]; then requant+bias */
static void matvec_requant(const int32_t *in, int nin, const int8_t *W,
                           const int32_t *M, const int8_t *SH,
                           const int32_t *bias, int nout, int32_t *out) {
    int32_t acc[HID];
    for (int j = 0; j < nout; j++) acc[j] = 0;
    for (int i = 0; i < nin; i++) {
        int32_t v = in[i];
        if (!v) continue;
        const int8_t *wrow = W + (size_t)i * nout;
        for (int j = 0; j < nout; j++) acc[j] += v * wrow[j];
    }
    for (int j = 0; j < nout; j++)
        out[j] = requant(acc[j], M[j], SH[j]) + (bias ? bias[j] : 0);
}

typedef struct {
    int W, H;
    int16_t *T;    /* SG image H*W*3 (decode: 3-row ring suffices) */
    int16_t *Rmap; /* residuals H*W*3 (decode: 2-row ring + left) */
    int32_t *h_prev, *h_next;      /* W*S, /127 grid */
    int32_t *ema_v, *ema_va;       /* W*3, scale16 */
    uint64_t hash;
} Trunk;

/* Causal fetch (PRECOMMIT amendment 1): clamp; current-row
   undecoded -> (y,x-1); x=0 -> (y-1,0); (0,0) -> constant. */
static int causal_idx(const Trunk *t, int cy, int cx, int dy, int dx,
                      int *oy, int *ox) {
    int y = clamp32(cy + dy, 0, t->H - 1);
    int x = clamp32(cx + dx, 0, t->W - 1);
    if (y == cy && x >= cx) x = cx - 1;
    if (x < 0) { y -= 1; x = 0; }
    if (y < 0) return 0;  /* constant */
    *oy = y; *ox = x; return 1;
}
static int32_t T_at(const Trunk *t, int cy, int cx, int dy, int dx, int ch) {
    int y, x;
    if (!causal_idx(t, cy, cx, dy, dx, &y, &x))
        return ch == 0 ? 128 : 0;
    return t->T[((size_t)y * t->W + x) * 3 + ch];
}
static int32_t R_at(const Trunk *t, int cy, int cx, int dy, int dx, int ch) {
    int y, x;
    if (!causal_idx(t, cy, cx, dy, dx, &y, &x)) return 0;
    return t->Rmap[((size_t)y * t->W + x) * 3 + ch];
}
static void hash_i32(Trunk *t, int32_t v) {
    uint32_t u = (uint32_t)v;
    for (int i = 0; i < 4; i++) {
        t->hash ^= (u >> (8 * i)) & 0xFF;
        t->hash *= 1099511628211ULL;
    }
}
static int32_t put_feat(int32_t a, int32_t den) {
    return clamp32((int32_t)round_div((int64_t)a * 127, den), -127, 127);
}

/* Process one known RGB image; oadj_q12 hashed (and optionally
   stored if out != NULL, H*W*36). Returns final-state hash too. */
static void trunk_image(Trunk *t, const uint8_t *rgb, int32_t *out) {
    int W = t->W, H = t->H;
    for (int i = 0; i < W * H; i++) {
        int32_t r = rgb[3 * i], g = rgb[3 * i + 1], b = rgb[3 * i + 2];
        t->T[3 * i] = (int16_t)g;
        t->T[3 * i + 1] = (int16_t)(r - g);
        t->T[3 * i + 2] = (int16_t)(b - g);
    }
    /* residuals need MED pred per pixel (causal neighbors only) */
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++)
            for (int ch = 0; ch < 3; ch++) {
                int32_t pred = med3(T_at(t, y, x, 0, -1, ch),
                                    T_at(t, y, x, -1, 0, ch),
                                    T_at(t, y, x, -1, -1, ch));
                t->Rmap[((size_t)y * W + x) * 3 + ch] =
                    (int16_t)(t->T[((size_t)y * W + x) * 3 + ch] - pred);
            }
    memset(t->h_prev, 0, (size_t)W * S * 4);
    memset(t->ema_v, 0, (size_t)W * 3 * 4);
    memset(t->ema_va, 0, (size_t)W * 3 * 4);
    t->hash = 1469598103934665603ULL;
    for (int y = 0; y < H; y++) {
        int32_t ema_h[3] = {0, 0, 0}, ema_ha[3] = {0, 0, 0};
        for (int x = 0; x < W; x++) {
            int32_t nb[8][3];  /* W,N,NW,NE,WW,NN,NNE,NWW */
            static const int dy[8] = {0, -1, -1, -1, 0, -2, -2, -1};
            static const int dx[8] = {-1, 0, -1, 1, -2, 0, 1, -2};
            for (int i = 0; i < 8; i++)
                for (int ch = 0; ch < 3; ch++)
                    nb[i][ch] = T_at(t, y, x, dy[i], dx[i], ch);
            int32_t pred[3], R[3], NR[3][4], cand[3][6];
            int32_t rW[3], rN[3], rNW[3], rNE[3];
            for (int ch = 0; ch < 3; ch++) {
                pred[ch] = med3(nb[0][ch], nb[1][ch], nb[2][ch]);
                R[ch] = t->Rmap[((size_t)y * W + x) * 3 + ch];
                rW[ch] = R_at(t, y, x, 0, -1, ch);
                rN[ch] = R_at(t, y, x, -1, 0, ch);
                rNW[ch] = R_at(t, y, x, -1, -1, ch);
                rNE[ch] = R_at(t, y, x, -1, 1, ch);
                NR[ch][0] = clamp32(rW[ch], -64, 64);
                NR[ch][1] = clamp32(rN[ch], -64, 64);
                NR[ch][2] = clamp32(rNW[ch], -64, 64);
                NR[ch][3] = clamp32(rNE[ch], -64, 64);
            }
            int32_t Gcur = pred[0];  /* Gfeat: feature candidates only */
            for (int i = 0; i < 6; i++) {
                cand[0][i] = nb[i][0] - pred[0];
                cand[1][i] = (nb[i][1] + nb[i][0] - Gcur) - pred[1];
                cand[2][i] = (nb[i][2] + nb[i][0] - Gcur) - pred[2];
            }
            int32_t setsize[3], mincand[3], dh[3], dv[3];
            for (int ch = 0; ch < 3; ch++) {
                int32_t uniq = 0, mn = 1 << 30;
                for (int i = 0; i < 6; i++) {
                    int seen = 0;
                    for (int j = 0; j < i; j++)
                        if (cand[ch][j] == cand[ch][i]) seen = 1;
                    if (!seen) uniq++;
                    if (abs(cand[ch][i]) < mn) mn = abs(cand[ch][i]);
                }
                setsize[ch] = uniq; mincand[ch] = mn;
                dh[ch] = abs(nb[0][ch] - nb[4][ch]) + abs(nb[1][ch] - nb[2][ch])
                       + abs(nb[3][ch] - nb[1][ch]);
                dv[ch] = abs(nb[0][ch] - nb[2][ch]) + abs(nb[1][ch] - nb[5][ch])
                       + abs(nb[3][ch] - nb[6][ch]);
            }
            int32_t act_sum = 0, maxr = 0, absR_sum = 0;
            for (int ch = 0; ch < 3; ch++) {
                act_sum += abs(rW[ch]) + abs(rN[ch]);
                int32_t m = abs(rW[ch]) > abs(rN[ch]) ? abs(rW[ch]) : abs(rN[ch]);
                if (m > maxr) maxr = m;
                absR_sum += abs(R[ch]);
            }
            int32_t Xq[NF], Uq[UD];
            int j = 0;
            for (int ch = 0; ch < 3; ch++) {
                for (int i = 0; i < 8; i++) Xq[j++] = put_feat(nb[i][ch] - pred[ch], 72);
                Xq[j++] = put_feat(rW[ch], 36);
                Xq[j++] = put_feat(rN[ch], 36);
                Xq[j++] = put_feat(rNW[ch], 36);
                Xq[j++] = put_feat(rNE[ch], 36);
                Xq[j++] = put_feat(abs(nb[0][ch] - nb[2][ch]), 72);
                Xq[j++] = put_feat(abs(nb[1][ch] - nb[2][ch]), 72);
                Xq[j++] = put_feat(abs(nb[3][ch] - nb[1][ch]), 72);
            }
            Xq[45] = clamp32((int32_t)round_div((int64_t)(2 * pred[0] - 255) * 127, 765), -51, 51);
            Xq[46] = clamp32((int32_t)round_div((int64_t)pred[1] * 127, 384), -85, 85);
            Xq[47] = clamp32((int32_t)round_div((int64_t)pred[2] * 127, 384), -85, 85);
            Xq[48] = put_feat(act_sum, 108);
            Xq[49] = put_feat(maxr, 36);
            Xq[50] = put_feat(dh[0], 192);
            Xq[51] = put_feat(dv[0], 192);
            for (int ch = 0; ch < 3; ch++) {
                int32_t gp = gap_pred1(nb[0][ch], nb[1][ch], nb[2][ch], nb[3][ch],
                                       nb[4][ch], nb[5][ch], nb[6][ch]);
                Xq[52 + ch] = put_feat(gp - pred[ch], 36);
            }
            Xq[55] = nb[0][0] == nb[1][0] ? 42 : 0;
            Xq[56] = nb[0][0] == nb[2][0] ? 42 : 0;
            Xq[57] = nb[1][0] == nb[3][0] ? 42 : 0;
            for (int ch = 0; ch < 3; ch++) {
                Xq[58 + ch] = put_feat(ema_h[ch], 576);
                Xq[61 + ch] = put_feat(ema_ha[ch], 576);
                Xq[64 + ch] = put_feat(t->ema_v[x * 3 + ch], 576);
                Xq[67 + ch] = put_feat(t->ema_va[x * 3 + ch], 576);
            }
            for (int ch = 0; ch < 3; ch++) {
                Xq[70 + ch] = (int32_t)round_div((int64_t)setsize[ch] * 127, 18);
                Xq[73 + ch] = put_feat(mincand[ch], 36);
            }
            for (int ch = 0; ch < 3; ch++) {
                Uq[ch] = clamp32(R[ch] * 4, -192, 192);
                Uq[3 + ch] = clamp32(abs(R[ch]) * 4, 0, 192);
            }
            Uq[6] = clamp32((int32_t)round_div((int64_t)act_sum * 16, 9), 0, 192);
            Uq[7] = clamp32(dh[0], 0, 192);
            Uq[8] = clamp32(dv[0], 0, 192);
            Uq[9] = nb[0][0] == nb[1][0] ? 64 : 0;
            Uq[10] = (int32_t)round_div((int64_t)setsize[0] * 32, 3);
            Uq[11] = clamp32((int32_t)round_div((int64_t)mincand[0] * 16, 3), 0, 192);
            Uq[12] = x == 0 ? 64 : 0;
            Uq[13] = clamp32((int32_t)round_div((int64_t)absR_sum * 16, 9), 0, 192);
            /* trunk matmuls */
            int32_t pre1[HID], rec[HID], a1q[HID], pre2[HID], a2q[HID], oadj[36];
            matvec_requant(Xq, NF, W1_Q, W1_M, W1_SH, B1_Q12, HID, pre1);
            matvec_requant(t->h_prev + (size_t)x * S, S, Wrec_Q, Wrec_M,
                           Wrec_SH, NULL, HID, rec);
            for (int k = 0; k < HID; k++) {
                int32_t v = pre1[k] + rec[k];
                a1q[k] = clamp32(requant(v > 0 ? v : 0, A1_M[0], A1_SH[0]), 0, 127);
            }
            matvec_requant(a1q, HID, W2_Q, W2_M, W2_SH, B2_Q12, HID, pre2);
            for (int k = 0; k < HID; k++)
                a2q[k] = clamp32(requant(pre2[k] > 0 ? pre2[k] : 0, A2_M[0], A2_SH[0]), 0, 127);
            matvec_requant(a2q, HID, W3_Q, W3_M, W3_SH, B3_Q12, 36, oadj);
            /* integer adjust */
            for (int ch = 0; ch < 3; ch++) {
                int32_t shift = 0;
                for (int k = 0; k < 4; k++) shift += NR[ch][k] * LIN_INT[ch * 4 + k];
                shift *= 8;
                oadj[ch * 12] += shift;
                oadj[ch * 12 + 2] += shift;
            }
            int32_t t0 = tanh_q12_R6(R[0]), t1 = tanh_q12_R6(R[1]);
            int32_t m0 = abs(R[0]) < 32 ? abs(R[0]) : 32;
            int32_t m1 = abs(R[1]) < 32 ? abs(R[1]) : 32;
            int32_t dmu1 = round_shift32(EXTRA_INT[0] * t0, 6);
            int32_t dls1 = EXTRA_INT[1] * m0 * 2;
            int32_t dmu2 = round_shift32(EXTRA_INT[2] * t0 + EXTRA_INT[3] * t1, 6);
            int32_t dls2 = EXTRA_INT[4] * m0 * 2 + EXTRA_INT[5] * m1 * 2;
            oadj[12] += dmu1; oadj[14] += dmu1;
            oadj[13] += dls1; oadj[15] += dls1;
            oadj[24] += dmu2; oadj[26] += dmu2;
            oadj[25] += dls2; oadj[27] += dls2;
            for (int k = 0; k < 36; k++) {
                hash_i32(t, oadj[k]);
                if (out) out[((size_t)y * W + x) * 36 + k] = oadj[k];
            }
            /* state update (uses h_prev[x], writes h_next[x]) */
            int32_t prez[S], preu[S];
            matvec_requant(Uq, UD, Wz_Q, Wz_M, Wz_SH, BZ_Q12, S, prez);
            matvec_requant(Uq, UD, Wu_Q, Wu_M, Wu_SH, BU_Q12, S, preu);
            for (int k = 0; k < S; k++) {
                int32_t hp = t->h_prev[(size_t)x * S + k];
                int32_t z = clamp32(round_shift32((int32_t)sig_q20(prez[k] << 2), 12), 0, 256);
                int32_t pu = preu[k] + (int32_t)round_div(
                    (int64_t)hp * DECAY_INT[k] * 16, 127);
                int32_t cand_h = round_shift32(
                    (2 * (int32_t)sig_q20(pu * 8) - Q20) * 127, 20);
                t->h_next[(size_t)x * S + k] = clamp32(
                    round_shift32((256 - z) * hp + z * cand_h, 8), -127, 127);
            }
            /* EMA updates after pixel */
            for (int ch = 0; ch < 3; ch++) {
                int32_t r16 = R[ch] * 16;
                ema_h[ch] = floor_shr8(154 * ema_h[ch] + 102 * r16);
                ema_ha[ch] = floor_shr8(154 * ema_ha[ch] + 102 * abs(r16));
                t->ema_v[x * 3 + ch] = floor_shr8(154 * t->ema_v[x * 3 + ch] + 102 * r16);
                t->ema_va[x * 3 + ch] = floor_shr8(154 * t->ema_va[x * 3 + ch] + 102 * abs(r16));
            }
        }
        int32_t *tmp = t->h_prev; t->h_prev = t->h_next; t->h_next = tmp;
    }
    for (int i = 0; i < W * S; i++) hash_i32(t, t->h_prev[i]);
}

static Trunk *trunk_new(int W, int H) {
    Trunk *t = calloc(1, sizeof(Trunk));
    t->W = W; t->H = H;
    t->T = malloc((size_t)W * H * 3 * 2);
    t->Rmap = malloc((size_t)W * H * 3 * 2);
    t->h_prev = malloc((size_t)W * S * 4);
    t->h_next = malloc((size_t)W * S * 4);
    t->ema_v = malloc((size_t)W * 3 * 4);
    t->ema_va = malloc((size_t)W * 3 * 4);
    return t;
}

int main(int argc, char **argv) {
    if (argc > 3 && !strcmp(argv[1], "hash")) {
        int W = atoi(argv[2]), H = atoi(argv[3]);
        uint8_t *rgb = malloc((size_t)W * H * 3);
        if (fread(rgb, 1, (size_t)W * H * 3, stdin) != (size_t)W * H * 3) {
            fprintf(stderr, "short input\n"); return 1;
        }
        Trunk *t = trunk_new(W, H);
        trunk_image(t, rgb, NULL);
        printf("%016llx\n", (unsigned long long)t->hash);
        return 0;
    }
    if (argc > 3 && !strcmp(argv[1], "dump")) {
        int W = atoi(argv[2]), H = atoi(argv[3]);
        uint8_t *rgb = malloc((size_t)W * H * 3);
        if (fread(rgb, 1, (size_t)W * H * 3, stdin) != (size_t)W * H * 3)
            return 1;
        Trunk *t = trunk_new(W, H);
        int32_t *out = malloc((size_t)W * H * 36 * 4);
        trunk_image(t, rgb, out);
        fwrite(out, 4, (size_t)W * H * 36, stdout);
        fwrite(t->h_prev, 4, (size_t)W * S, stdout);
        return 0;
    }
    if (argc > 4 && !strcmp(argv[1], "bench")) {
        int W = atoi(argv[2]), H = atoi(argv[3]), reps = atoi(argv[4]);
        uint8_t *rgb = malloc((size_t)W * H * 3);
        uint32_t s = 12345;
        for (int i = 0; i < W * H * 3; i++) {  /* deterministic texture */
            s = s * 1664525u + 1013904223u;
            rgb[i] = (uint8_t)((s >> 24) ^ (i & 0x3F));
        }
        Trunk *t = trunk_new(W, H);
        struct timespec a, b;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (int r = 0; r < reps; r++) trunk_image(t, rgb, NULL);
        clock_gettime(CLOCK_MONOTONIC, &b);
        double ns = (b.tv_sec - a.tv_sec) * 1e9 + (b.tv_nsec - a.tv_nsec);
        printf("hash %016llx ns_per_px %.1f Mpx_per_s %.2f\n",
               (unsigned long long)t->hash, ns / ((double)W * H * reps),
               (double)W * H * reps / ns * 1000.0);
        return 0;
    }
    fprintf(stderr, "usage: trunk hash W H | bench W H reps\n");
    return 1;
}
