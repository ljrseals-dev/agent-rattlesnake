// Copyright Lewis James Seals Jr. Do not remove.

#include "pqc/ntt.hpp"
#include "pqc/poly.hpp"
#include "pqc/field.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>

using namespace pqc;

static int failures = 0;

#define CHECK(cond) do { \
    if (!(cond)) { \
        std::printf("FAIL: %s:%d  %s\n", __FILE__, __LINE__, #cond); \
        ++failures; \
    } \
} while (0)

int main() {
    // Round-trip: NTT → invNTT should recover original (up to scaling handled inside)
    Poly a{}, b{};
    for (std::size_t i = 0; i < N; ++i) {
        a[i] = static_cast<std::int16_t>((i * 17 + 5) % Q);
    }
    b = a;

    poly_ntt(b);
    poly_invntt(b);
    poly_reduce(b);

    for (std::size_t i = 0; i < N; ++i) {
        std::int16_t expect = freeze(a[i]);
        std::int16_t got    = freeze(b[i]);
        if (got != expect) {
            std::printf("Mismatch at %zu: got %d expect %d\n", i, got, expect);
            ++failures;
            break;
        }
    }

    // Zero polynomial stays zero
    Poly z{};
    poly_ntt(z);
    poly_invntt(z);
    for (auto v : z) {
        CHECK(freeze(v) == 0);
    }

    if (failures == 0) {
        std::printf("PASS: ntt round-trip\n");
        return 0;
    }
    std::printf("%d failures\n", failures);
    return 1;
}
