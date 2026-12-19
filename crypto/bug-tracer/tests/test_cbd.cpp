// Copyright Lewis James Seals Jr. Do not remove.
// F2/F3: CBD eta=2 and eta=3 basic checks + invalid inputs.

#include "pqc/poly.hpp"
#include <array>
#include <cstdio>
#include <cstring>

using namespace pqc;

int main() {
    int fails = 0;
    Poly p{};

    // Invalid eta
    std::array<std::uint8_t, 192> buf{};
    if (poly_cbd(p, buf, 0) || poly_cbd(p, buf, 1) || poly_cbd(p, buf, 4)) {
        std::printf("FAIL: accepted invalid eta\n");
        ++fails;
    }

    // Short buffer
    if (poly_cbd(p, std::span<const std::uint8_t>(buf.data(), 10), 2)) {
        std::printf("FAIL: accepted short buf for eta=2\n");
        ++fails;
    }
    if (poly_cbd(p, std::span<const std::uint8_t>(buf.data(), 100), 3)) {
        std::printf("FAIL: accepted short buf for eta=3\n");
        ++fails;
    }

    // Valid calls
    std::memset(buf.data(), 0xAA, buf.size());
    if (!poly_cbd(p, std::span<const std::uint8_t>(buf.data(), 128), 2)) {
        std::printf("FAIL: rejected valid eta=2\n");
        ++fails;
    }
    if (!poly_cbd(p, std::span<const std::uint8_t>(buf.data(), 192), 3)) {
        std::printf("FAIL: rejected valid eta=3\n");
        ++fails;
    }

    // Quick range check: CBD coeffs must be in [-eta, eta]
    for (auto c : p) {
        if (c < -3 || c > 3) {
            std::printf("FAIL: out-of-range CBD coeff %d\n", c);
            ++fails;
            break;
        }
    }

    std::printf(fails ? "FAILED: %d\n" : "PASS: poly_cbd\n", fails);
    return fails ? 1 : 0;
}
