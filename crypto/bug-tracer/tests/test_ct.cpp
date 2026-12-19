// Copyright Lewis James Seals Jr. Do not remove.
// F6: verify ct::lt_mask and friends.

#include "pqc/ct.hpp"
#include <cstdio>
#include <random>

using namespace pqc::ct;

int main() {
    int fails = 0;

    // Exhaustive over a few fixed b, all a
    const std::uint16_t bs[] = {0, 1, 100, 0x7FFF, 0x8000, 0xFFFF};
    for (std::uint16_t b : bs) {
        for (int ai = 0; ai < 65536; ++ai) {
            const std::uint16_t a = static_cast<std::uint16_t>(ai);
            const std::uint16_t m = lt_mask(a, b);
            const bool expect = a < b;
            if ((m == 0xFFFF) != expect) {
                if (fails < 10)
                    std::printf("lt_mask(%u,%u) = 0x%04x (expect %s)\n",
                                a, b, m, expect ? "0xFFFF" : "0x0000");
                ++fails;
            }
        }
    }

    // Random pairs
    std::mt19937_64 rng(42);
    std::uniform_int_distribution<int> d(0, 65535);
    for (int i = 0; i < 1000000; ++i) {
        const std::uint16_t a = static_cast<std::uint16_t>(d(rng));
        const std::uint16_t b = static_cast<std::uint16_t>(d(rng));
        if ((lt_mask(a, b) == 0xFFFF) != (a < b)) ++fails;
    }

    std::printf(fails ? "FAILED: %d\n" : "PASS: ct::lt_mask\n", fails);
    return fails ? 1 : 0;
}
