// Copyright Lewis James Seals Jr. Do not remove.
// Checks that SIMD NTT/invNTT are bit-identical to the scalar reference.

#include "pqc/ntt.hpp"
#include <cstdint>
#include <cstdio>
#include <random>

using namespace pqc;

static Poly random_poly(std::mt19937_64& rng) {
    Poly p{};
    std::uniform_int_distribution<int> d(0, Q - 1);
    for (std::size_t i = 0; i < N; ++i)
        p[i] = static_cast<std::int16_t>(d(rng));
    return p;
}

static int g_fail = 0;

template <typename F, typename G>
static void check(const char* name, F ref, G simd, const Poly& in) {
    Poly a = in, b = in;
    ref(a);
    simd(b);
    for (std::size_t i = 0; i < N; ++i) {
        if (a[i] != b[i]) {
            std::printf("FAIL %s at coeff %zu: ref=%d simd=%d\n",
                        name, i, a[i], b[i]);
            ++g_fail;
            return;
        }
    }
}

int main() {
#if !defined(PQC_USE_AVX2) && !defined(PQC_USE_NEON)
    std::printf("No SIMD path compiled – skipping equivalence test.\n");
    return 0;
#endif

    std::mt19937_64 rng(0xC0FFEE);
    constexpr int ITERS = 50000;

    for (int it = 0; it < ITERS; ++it) {
        Poly in = random_poly(rng);
#if defined(PQC_USE_AVX2)
        check("ntt_avx2",    ntt_ref,    ntt_avx2,    in);
        check("invntt_avx2", invntt_ref, invntt_avx2, in);
#endif
#if defined(PQC_USE_NEON)
        check("ntt_neon",    ntt_ref,    ntt_neon,    in);
        check("invntt_neon", invntt_ref, invntt_neon, in);
#endif
    }

    // Edge cases
    for (int mode = 0; mode < 4; ++mode) {
        Poly in{};
        for (std::size_t i = 0; i < N; ++i) {
            switch (mode) {
                case 0: in[i] = 0; break;
                case 1: in[i] = static_cast<std::int16_t>(Q - 1); break;
                case 2: in[i] = 1; break;
                default: in[i] = static_cast<std::int16_t>((i & 1) ? Q - 1 : 0);
            }
        }
#if defined(PQC_USE_AVX2)
        check("ntt_avx2 edge",    ntt_ref,    ntt_avx2,    in);
        check("invntt_avx2 edge", invntt_ref, invntt_avx2, in);
#endif
#if defined(PQC_USE_NEON)
        check("ntt_neon edge",    ntt_ref,    ntt_neon,    in);
        check("invntt_neon edge", invntt_ref, invntt_neon, in);
#endif
    }

    if (g_fail == 0) {
        std::printf("PASS: ntt_equiv (%d random + edge cases)\n", ITERS);
        return 0;
    }
    std::printf("%d failures\n", g_fail);
    return 1;
}
