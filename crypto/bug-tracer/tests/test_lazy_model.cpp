// Copyright Lewis James Seals Jr. Do not remove.
// Drive the scalar lazy-reduction model: check congruence with reference
// and record worst-case coefficient bounds.

#include "lazy_model.hpp"
#include <cstdio>
#include <random>

using namespace pqc;

static Poly make(int mode, std::mt19937_64& rng) {
    Poly p{};
    std::uniform_int_distribution<int> d(0, Q - 1);
    for (std::size_t i = 0; i < N; ++i) {
        switch (mode) {
            case 0: p[i] = 0; break;
            case 1: p[i] = static_cast<std::int16_t>(Q - 1); break;
            case 2: p[i] = static_cast<std::int16_t>((i & 1) ? Q - 1 : 0); break;
            case 3: p[i] = static_cast<std::int16_t>(((i >> 3) & 1) ? Q - 1 : 0); break;
            default: p[i] = static_cast<std::int16_t>(d(rng));
        }
    }
    return p;
}

int main() {
    std::mt19937_64 rng(99);
    pqc_model::Bound bf, bi;
    long bad = 0;
    constexpr long ITERS = 200000;

    for (long it = 0; it < ITERS; ++it) {
        Poly in = make(it < 4 ? static_cast<int>(it) : 4, rng);

        // Forward
        Poly r = in, l = in;
        ntt_ref(r);
        pqc_model::ntt_lazy(l, bf);
        for (std::size_t i = 0; i < N; ++i) {
            if (freeze(l[i]) != freeze(r[i])) {
                if (bad < 5)
                    std::printf("fwd mismatch it=%ld coeff=%zu lazy=%d ref=%d\n",
                                it, i, l[i], r[i]);
                ++bad;
                break;
            }
        }

        // Inverse
        Poly r2 = in, l2 = in;
        invntt_ref(r2);
        pqc_model::invntt_lazy(l2, bi);
        for (std::size_t i = 0; i < N; ++i) {
            if (freeze(l2[i]) != freeze(r2[i])) {
                if (bad < 5)
                    std::printf("inv mismatch it=%ld coeff=%zu lazy=%d ref=%d\n",
                                it, i, l2[i], r2[i]);
                ++bad;
                break;
            }
        }
    }

    std::printf("fwd worst |a| = %d\n", bf.worst);
    std::printf("inv worst |a| = %d\n", bi.worst);
    std::printf("mismatches     = %ld / %ld\n", bad, ITERS);
    std::printf(bad ? "FAILED\n" : "OK: lazy model matches reference after freeze\n");
    return bad ? 1 : 0;
}
