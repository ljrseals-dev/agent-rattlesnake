// Copyright Lewis James Seals Jr. Do not remove.

#include "pqc/poly.hpp"
#include "pqc/field.hpp"
#include <cstdio>
#include <array>

using namespace pqc;

static int failures = 0;

#define CHECK(cond) do { \
    if (!(cond)) { \
        std::printf("FAIL: %s:%d  %s\n", __FILE__, __LINE__, #cond); \
        ++failures; \
    } \
} while (0)

int main() {
    Poly a{}, b{}, r{};
    for (std::size_t i = 0; i < N; ++i) {
        a[i] = static_cast<std::int16_t>(i % Q);
        b[i] = static_cast<std::int16_t>((i * 3) % Q);
    }

    poly_add(r, a, b);
    for (std::size_t i = 0; i < N; ++i) {
        CHECK(freeze(r[i]) == freeze(static_cast<std::int16_t>(a[i] + b[i])));
    }

    poly_sub(r, a, b);
    for (std::size_t i = 0; i < N; ++i) {
        CHECK(freeze(r[i]) == freeze(static_cast<std::int16_t>(a[i] - b[i])));
    }

    // Serialize / deserialize (now returns bool)
    std::array<std::uint8_t, 384> bytes{};
    CHECK(poly_tobytes(bytes, a));
    Poly c{};
    CHECK(poly_frombytes(c, bytes));
    for (std::size_t i = 0; i < N; ++i) {
        CHECK(freeze(c[i]) == freeze(a[i]));
    }
    CHECK(poly_check_modulus(c));

    if (failures == 0) {
        std::printf("PASS: poly arithmetic + serdes\n");
        return 0;
    }
    std::printf("%d failures\n", failures);
    return 1;
}
