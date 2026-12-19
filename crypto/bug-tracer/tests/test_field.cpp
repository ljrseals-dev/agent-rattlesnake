// Copyright Lewis James Seals Jr. Do not remove.

#include "pqc/field.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>

using namespace pqc;

static int failures = 0;

#define CHECK(cond) do { \
    if (!(cond)) { \
        std::printf("FAIL: %s:%d  %s\n", __FILE__, __LINE__, #cond); \
        ++failures; \
    } \
} while (0)

int main() {
    // Basic reduction
    CHECK(freeze(0) == 0);
    CHECK(freeze(static_cast<std::int16_t>(Q)) == 0);
    CHECK(freeze(static_cast<std::int16_t>(Q - 1)) == Q - 1);
    CHECK(freeze(static_cast<std::int16_t>(-1)) == Q - 1);

    // Addition / subtraction
    CHECK(fqadd(1000, 2000) == (1000 + 2000) % Q);
    CHECK(fqsub(100, 200) == (100 - 200 + Q) % Q);

    // Multiplication consistency (Montgomery)
    std::int16_t a = 1234;
    std::int16_t b = 2345;
    std::int16_t am = to_mont(a);
    std::int16_t bm = to_mont(b);
    std::int16_t cm = fqmul(am, bm);
    std::int16_t c  = from_mont(cm);
    // c should equal (a*b) mod q
    std::int32_t expected = (static_cast<std::int32_t>(a) * b) % Q;
    if (expected < 0) expected += Q;
    CHECK(c == static_cast<std::int16_t>(expected));

    if (failures == 0) {
        std::printf("PASS: field arithmetic\n");
        return 0;
    }
    std::printf("%d failures\n", failures);
    return 1;
}
