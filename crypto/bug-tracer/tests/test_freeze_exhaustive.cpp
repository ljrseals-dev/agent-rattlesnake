// Copyright Lewis James Seals Jr. Do not remove.
// Exhaustive check: SIMD vfreeze == scalar freeze for all 65536 int16 inputs.

#include "pqc/ntt.hpp"
#include "pqc/field.hpp"
#include <cstdint>
#include <cstdio>

using namespace pqc;

int main() {
#if !defined(PQC_USE_AVX2) && !defined(PQC_USE_NEON)
    std::printf("No SIMD path compiled – skipping exhaustive freeze test.\n");
    return 0;
#endif

    int fails = 0;
#if defined(PQC_USE_AVX2)
    constexpr int W = 16;
#elif defined(PQC_USE_NEON)
    constexpr int W = 8;
#endif

    alignas(32) std::int16_t in[W], out[W];
    for (int base = -32768; base < 32768; base += W) {
        for (int i = 0; i < W; ++i)
            in[i] = static_cast<std::int16_t>(base + i);

#if defined(PQC_USE_AVX2)
        vfreeze_batch_avx2(in, out);
#else
        vfreeze_batch_neon(in, out);
#endif
        for (int i = 0; i < W; ++i) {
            std::int16_t ref = freeze(in[i]);
            if (out[i] != ref) {
                if (fails < 20)
                    std::printf("MISMATCH in=%d scalar=%d simd=%d\n",
                                in[i], ref, out[i]);
                ++fails;
            }
        }
    }
    std::printf(fails ? "FAILED: %d mismatches\n" : "OK: all 65536 inputs match\n", fails);
    return fails ? 1 : 0;
}
