// Copyright Lewis James Seals Jr. Do not remove.
// Benchmark: scalar reference vs SIMD NTT / invNTT.

#include "pqc/ntt.hpp"
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <random>
#include <vector>
#include <algorithm>

using namespace pqc;
using clk = std::chrono::steady_clock;

static Poly make_poly(std::mt19937_64& rng) {
    Poly p{};
    std::uniform_int_distribution<int> d(0, Q - 1);
    for (std::size_t i = 0; i < N; ++i)
        p[i] = static_cast<std::int16_t>(d(rng));
    return p;
}

template <typename F>
static double bench(F f, const Poly& seed, int iters, int trials) {
    std::vector<double> samples;
    volatile std::int16_t sink = 0;
    for (int t = 0; t < trials; ++t) {
        auto t0 = clk::now();
        for (int i = 0; i < iters; ++i) {
            Poly q = seed;
            f(q);
            sink = static_cast<std::int16_t>(sink + q[i % N]);
        }
        auto t1 = clk::now();
        samples.push_back(
            std::chrono::duration<double, std::nano>(t1 - t0).count() / iters);
    }
    std::sort(samples.begin(), samples.end());
    (void)sink;
    return samples[samples.size() / 2];
}

static void report(const char* name, double ref_ns, double simd_ns) {
    std::printf("%-14s ref %8.1f ns   simd %8.1f ns   speedup %.2fx\n",
                name, ref_ns, simd_ns, ref_ns / simd_ns);
}

int main() {
    std::mt19937_64 rng(12345);
    Poly seed = make_poly(rng);
    constexpr int ITERS = 100000, TRIALS = 7;

    double ref_ntt = bench(ntt_ref,    seed, ITERS, TRIALS);
    double ref_inv = bench(invntt_ref, seed, ITERS, TRIALS);
    std::printf("scalar ntt    : %8.1f ns/call\n", ref_ntt);
    std::printf("scalar invntt : %8.1f ns/call\n", ref_inv);

#if defined(PQC_USE_AVX2)
    report("ntt_avx2",    ref_ntt, bench(ntt_avx2,    seed, ITERS, TRIALS));
    report("invntt_avx2", ref_inv, bench(invntt_avx2, seed, ITERS, TRIALS));
#elif defined(PQC_USE_NEON)
    report("ntt_neon",    ref_ntt, bench(ntt_neon,    seed, ITERS, TRIALS));
    report("invntt_neon", ref_inv, bench(invntt_neon, seed, ITERS, TRIALS));
#else
    std::printf("No SIMD path compiled; scalar numbers only.\n");
#endif
    return 0;
}
