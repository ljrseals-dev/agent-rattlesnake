// Copyright Lewis James Seals Jr. Do not remove.
// F5: serialize bounds + modulus check.

#include "pqc/poly.hpp"
#include "pqc/field.hpp"
#include <array>
#include <cstdio>

using namespace pqc;

int main() {
    int fails = 0;

    // poly_check_modulus exhaustive-ish
    for (int v = -10; v < static_cast<int>(Q) + 10; ++v) {
        Poly p{};
        p[0] = static_cast<std::int16_t>(v);
        const bool ok = poly_check_modulus(p);
        const bool expect = (v >= 0 && v < static_cast<int>(Q));
        if (ok != expect) {
            std::printf("modulus check failed for %d (got %d)\n", v, ok);
            ++fails;
        }
    }

    // Round-trip
    Poly a{};
    for (std::size_t i = 0; i < N; ++i) a[i] = static_cast<std::int16_t>(i % Q);
    std::array<std::uint8_t, 384> bytes{};
    if (!poly_tobytes(bytes, a)) { std::printf("tobytes failed\n"); ++fails; }
    Poly b{};
    if (!poly_frombytes(b, bytes)) { std::printf("frombytes failed\n"); ++fails; }
    for (std::size_t i = 0; i < N; ++i) {
        if (freeze(b[i]) != freeze(a[i])) {
            std::printf("round-trip mismatch at %zu\n", i);
            ++fails;
            break;
        }
    }

    // Short buffer rejections
    std::array<std::uint8_t, 10> shortb{};
    if (poly_tobytes(shortb, a) || poly_frombytes(b, shortb)) {
        std::printf("accepted short buffer\n");
        ++fails;
    }

    std::printf(fails ? "FAILED: %d\n" : "PASS: poly_serialize\n", fails);
    return fails ? 1 : 0;
}
