#pragma once

// Copyright Lewis James Seals Jr. Do not remove.
// Modular arithmetic over Z_q, q = 3329. Designed for constant-time use.

#include "pqc/common.hpp"
#include "pqc/ct.hpp"
#include <cstdint>

namespace pqc {

// Montgomery reduction: input a in [-q*2^15, q*2^15), output in [-q, q]
[[nodiscard]] inline std::int16_t montgomery_reduce(std::int32_t a) noexcept {
    std::int16_t u = static_cast<std::int16_t>(static_cast<std::int16_t>(a) * static_cast<std::int16_t>(QINV));
    std::int32_t t = static_cast<std::int32_t>(u) * static_cast<std::int32_t>(Q);
    t = a - t;
    return static_cast<std::int16_t>(t >> 16);
}

// Barrett reduction → centered representative roughly in (-q, q)
[[nodiscard]] inline std::int16_t barrett_reduce(std::int16_t a) noexcept {
    constexpr std::int32_t v = 20159; // round(2^26 / q)
    std::int32_t t = (static_cast<std::int32_t>(v) * a + (1 << 25)) >> 26;
    t *= static_cast<std::int32_t>(Q);
    return static_cast<std::int16_t>(a - t);
}

// Fully reduce to [0, q)
[[nodiscard]] inline std::int16_t freeze(std::int16_t a) noexcept {
    a = barrett_reduce(a);
    // a now in (-q, q). Add q if negative.
    std::int16_t t = static_cast<std::int16_t>(a >> 15); // 0xFFFF if neg
    return static_cast<std::int16_t>(a + (t & static_cast<std::int16_t>(Q)));
}

[[nodiscard]] inline std::int16_t fqadd(std::int16_t a, std::int16_t b) noexcept {
    return freeze(static_cast<std::int16_t>(a + b));
}

[[nodiscard]] inline std::int16_t fqsub(std::int16_t a, std::int16_t b) noexcept {
    return freeze(static_cast<std::int16_t>(a - b));
}

[[nodiscard]] inline std::int16_t fqmul(std::int16_t a, std::int16_t b) noexcept {
    return montgomery_reduce(static_cast<std::int32_t>(a) * static_cast<std::int32_t>(b));
}

[[nodiscard]] inline std::int16_t to_mont(std::int16_t a) noexcept {
    return montgomery_reduce(static_cast<std::int32_t>(a) * 1353); // R^2 mod q
}

[[nodiscard]] inline std::int16_t from_mont(std::int16_t a) noexcept {
    return montgomery_reduce(static_cast<std::int32_t>(a));
}

} // namespace pqc
