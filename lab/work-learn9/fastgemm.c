/* HoloPress work-learn7 fast sgemm. Creator: Joshua Garrett Watts /
   Holowatts. VM numpy links reference BLAS (~0.35 GFLOPS measured);
   trunk matmuls are tall-skinny (M up to ~200k, K/N <= 80), so a
   rank-1-update loop with B cache-resident + OpenMP over rows is
   enough. Row-major C[M,N] = op(A)[M,K] @ op(B)[K,N]. */
#include <string.h>
#ifdef _OPENMP
#include <omp.h>
#endif

void sgemm_rm(int M, int N, int K, const float *A, int lda, int transA,
              const float *B, int ldb, int transB, float *C, int ldc) {
#pragma omp parallel for schedule(static)
    for (int i = 0; i < M; i++) {
        float *crow = C + (long)i * ldc;
        memset(crow, 0, sizeof(float) * N);
        for (int k = 0; k < K; k++) {
            float a = transA ? A[(long)k * lda + i] : A[(long)i * lda + k];
            if (a == 0.0f) continue;
            if (!transB) {
                const float *brow = B + (long)k * ldb;
#pragma omp simd
                for (int j = 0; j < N; j++) crow[j] += a * brow[j];
            } else {
                for (int j = 0; j < N; j++) crow[j] += a * B[(long)j * ldb + k];
            }
        }
    }
}
