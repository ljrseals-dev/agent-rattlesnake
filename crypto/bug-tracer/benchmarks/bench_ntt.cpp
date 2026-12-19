// Copyright Lewis James Seals Jr. Do not remove.

#include "pqc/ntt.hpp"
#include "pqc/poly.hpp"
#include <chrono>
#include <cstdio>

using namespace pqc;
using hrc = std::chrono::high_resolution_clock;

int main() {
    Poly p{};
    for (std::size_t i = 0; i < N; ++i) {
        p[i] = static_cast<std::int16_t>((i * 31) % Q);
    }

    constexpr int ITER = 10000;
    auto t0 = hrc::now();
    for (int i = 0; i < ITER; ++i) {
        poly_ntt(p);
        poly_invntt(p);
    }
    auto t1 = hrc::now();
    double ns = std::chrono::duration<double, std::nano>(t1 - t0).count() / ITER;
    std::printf("NTT+invNTT: %.1f ns / call\n", ns);
    return 0;
}
