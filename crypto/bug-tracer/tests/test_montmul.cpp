// Copyright Lewis James Seals Jr. Do not remove.
// SIMD vmontmul vs scalar fqmul: extremes + random pairs.

#include "pqc/ntt.hpp"
#include "pqc/field.hpp"
#include <cstdint>
#include <cstdio>
#include <random>
#include <vector>

using namespace pqc;

#if defined(PQC_USE_AVX2)
  constexpr int W = 16;
  static void simd_mul(const std::int16_t* a, const std::int16_t* b, std::int16_t* o) {
      vmontmul_batch_avx2(a, b, o);
  }
#elif defined(PQC_USE_NEON)
  constexpr int W = 8;
  static void simd_mul(const std::int16_t* a, const std::int16_t* b, std::int16_t* o) {
      vmontmul_batch_neon(a, b, o);
  }
#else
  constexpr int W = 0;
#endif

int main() {
#if !defined(PQC_USE_AVX2) && !defined(PQC_USE_NEON)
    std::printf("No SIMD path compiled – skipping montmul test.\n");
    return 0;
#endif

    int fails = 0;
    alignas(32) std::int16_t a[W], b[W], o[W];

    auto check_block = [&]() {
        simd_mul(a, b, o);
        for (int i = 0; i < W; ++i) {
            std::int16_t ref = fqmul(a[i], b[i]);
            if (o[i] != ref) {
                if (fails < 20)
                    std::printf("MISMATCH a=%d b=%d scalar=%d simd=%d\n",
                                a[i], b[i], ref, o[i]);
                ++fails;
            }
        }
    };

    // Extremes
    const std::vector<std::int16_t> ext = {
        -32768, -32767, -3329, -3328, -1665, -1, 0, 1, 1665,
         3328, 3329, 32766, 32767, 1441, 1353, -1044, 1493
    };
    for (auto x : ext)
        for (auto y : ext) {
            for (int i = 0; i < W; ++i) { a[i] = x; b[i] = y; }
            check_block();
        }

    // Sweep one operand against fixed zetas
    for (int y : {1, -1, 3328, -3328, 1441, 1353, 17, -1044, 1493}) {
        for (int base = -32768; base < 32768; base += W) {
            for (int i = 0; i < W; ++i) {
                a[i] = static_cast<std::int16_t>(base + i);
                b[i] = static_cast<std::int16_t>(y);
            }
            check_block();
        }
    }

    // Random (realistic magnitude)
    std::mt19937_64 rng(0xBADC0DE);
    std::uniform_int_distribution<int> d(-2 * Q, 2 * Q);
    for (long it = 0; it < 1000000; ++it) {
        for (int i = 0; i < W; ++i) {
            a[i] = static_cast<std::int16_t>(d(rng));
            b[i] = static_cast<std::int16_t>(d(rng));
        }
        check_block();
    }

    std::printf(fails ? "FAILED: %d mismatches\n" : "OK: montmul equivalence\n", fails);
    return fails ? 1 : 0;
}
