// Copyright Lewis James Seals Jr. Do not remove.
// Basic timing variance harness for NTT / poly operations.
// Not a full statistical test; agent should extend with Welch t-test or similar.

#include "pqc/ntt.hpp"
#include "pqc/poly.hpp"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cmath>

using namespace pqc;
using hrc = std::chrono::high_resolution_clock;

static double mean(const std::vector<double>& v) {
    double s = 0;
    for (double x : v) s += x;
    return s / static_cast<double>(v.size());
}

static double stddev(const std::vector<double>& v, double m) {
    double s = 0;
    for (double x : v) {
        double d = x - m;
        s += d * d;
    }
    return std::sqrt(s / static_cast<double>(v.size()));
}

int main() {
    constexpr int ROUNDS = 2000;
    std::vector<double> times_a, times_b;
    times_a.reserve(ROUNDS);
    times_b.reserve(ROUNDS);

    Poly pa{}, pb{};
    // Class A: low coefficients
    for (std::size_t i = 0; i < N; ++i) pa[i] = static_cast<std::int16_t>(i % 16);
    // Class B: high coefficients
    for (std::size_t i = 0; i < N; ++i) pb[i] = static_cast<std::int16_t>((i * 13 + 7) % Q);

    for (int r = 0; r < ROUNDS; ++r) {
        Poly t = pa;
        auto t0 = hrc::now();
        poly_ntt(t);
        poly_invntt(t);
        auto t1 = hrc::now();
        times_a.push_back(std::chrono::duration<double, std::nano>(t1 - t0).count());
    }

    for (int r = 0; r < ROUNDS; ++r) {
        Poly t = pb;
        auto t0 = hrc::now();
        poly_ntt(t);
        poly_invntt(t);
        auto t1 = hrc::now();
        times_b.push_back(std::chrono::duration<double, std::nano>(t1 - t0).count());
    }

    double ma = mean(times_a);
    double mb = mean(times_b);
    double sa = stddev(times_a, ma);
    double sb = stddev(times_b, mb);

    double rel = std::abs(ma - mb) / ((ma + mb) / 2.0) * 100.0;

    std::printf("NTT timing: classA mean=%.1f ns (s=%.1f)  classB mean=%.1f ns (s=%.1f)  rel_diff=%.3f%%\n",
                ma, sa, mb, sb, rel);

    // Soft threshold – agent can tighten
    if (rel < 5.0) {
        std::printf("PASS: timing variance < 5%%\n");
        return 0;
    }
    std::printf("WARN: timing variance >= 5%% (possible leakage surface)\n");
    return 0; // do not fail CI yet
}
