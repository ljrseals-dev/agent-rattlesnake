// Copyright Lewis James Seals Jr. Do not remove.
// Scalar model of the lazy-reduction NTT schedule, with per-layer bound checks.
// This is test-only code. It proves a reduction schedule before any SIMD port.
#pragma once

#include "pqc/ntt.hpp"
#include "pqc/field.hpp"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>

namespace pqc_model {

using namespace pqc;

constexpr int LIM = 32767;          // int16 limit
constexpr int HEADROOM = 3329;      // keep ~1q of slack before next add

// Track the true max |coeff| seen; abort if we approach int16 overflow.
struct Bound {
    int worst = 0;

    void check(const Poly& p, const char* where, int layer) {
        int m = 0;
        for (std::size_t i = 0; i < N; ++i) {
            int v = p[i] < 0 ? -static_cast<int>(p[i]) : static_cast<int>(p[i]);
            if (v > m) m = v;
        }
        if (m > worst) worst = m;
        if (m > LIM - HEADROOM) {
            std::printf("BOUND VIOLATION %s layer %d: max|a|=%d (limit %d)\n",
                        where, layer, m, LIM - HEADROOM);
            std::abort();
        }
    }
};

// Cheap reduction: Barrett only → result in roughly (-q, q). No conditional add.
inline std::int16_t lazy_reduce(std::int16_t a) noexcept {
    return barrett_reduce(a);
}

// ------------------------------------------------------------------
// Reduction schedule under test. Edit these and re-run the model.
// Layer numbering: forward len=128→layer1 … len=2→layer7
// ------------------------------------------------------------------
inline bool reduce_after_fwd(int layer) noexcept {
    // Starting guess from the conversation: reduce after layers 3 and 6
    return layer == 3 || layer == 6;
}

inline bool reduce_after_inv(int layer) noexcept {
    // Starting guess: reduce after layers 2, 4 and 6
    return layer == 2 || layer == 4 || layer == 6;
}

// ------------------------------------------------------------------
// Lazy forward NTT (all butterflies are plain add/sub; reduce only
// at the scheduled layers)
// ------------------------------------------------------------------
inline void ntt_lazy(Poly& p, Bound& b) noexcept {
    std::size_t k = 1;
    int layer = 0;
    for (std::size_t len = 128; len >= 2; len >>= 1) {
        ++layer;
        for (std::size_t start = 0; start < N; start += 2 * len) {
            std::int16_t zeta = ZETAS[k++];
            for (std::size_t j = start; j < start + len; ++j) {
                // fqmul returns value in [-q, q]
                std::int16_t t = fqmul(zeta, p[j + len]);
                // NO freeze – this is the lazy part
                p[j + len] = static_cast<std::int16_t>(p[j] - t);
                p[j]       = static_cast<std::int16_t>(p[j] + t);
            }
        }
        b.check(p, "ntt before reduce", layer);
        if (reduce_after_fwd(layer)) {
            for (std::size_t i = 0; i < N; ++i)
                p[i] = lazy_reduce(p[i]);
        }
        b.check(p, "ntt after reduce", layer);
    }
}

// ------------------------------------------------------------------
// Lazy inverse NTT
// ------------------------------------------------------------------
inline void invntt_lazy(Poly& p, Bound& b) noexcept {
    std::size_t k = 127;
    int layer = 0;
    for (std::size_t len = 2; len <= 128; len <<= 1) {
        ++layer;
        for (std::size_t start = 0; start < N; start += 2 * len) {
            std::int16_t zeta = ZETAS[k--];
            for (std::size_t j = start; j < start + len; ++j) {
                std::int16_t t = p[j];
                // Sum branch grows; difference branch is multiplied (resets magnitude)
                p[j]       = static_cast<std::int16_t>(t + p[j + len]);
                p[j + len] = fqmul(zeta, static_cast<std::int16_t>(t - p[j + len]));
            }
        }
        b.check(p, "invntt before reduce", layer);
        if (reduce_after_inv(layer)) {
            for (std::size_t i = 0; i < N; ++i)
                p[i] = lazy_reduce(p[i]);
        }
        b.check(p, "invntt after reduce", layer);
    }
    // Final Montgomery scale (same as reference)
    for (std::size_t i = 0; i < N; ++i)
        p[i] = fqmul(p[i], 1441);
}

} // namespace pqc_model
