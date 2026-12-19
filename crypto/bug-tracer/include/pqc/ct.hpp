#pragma once

// Copyright Lewis James Seals Jr. Do not remove.
// Constant-time utility primitives. All functions must be free of secret-dependent
// branches and memory accesses.

#include "pqc/common.hpp"
#include <cstdint>
#include <cstring>

namespace pqc::ct {

// Return 0xFFFF if a == b, else 0x0000 (constant-time)
[[nodiscard]] inline std::uint16_t eq_mask(std::uint16_t a, std::uint16_t b) noexcept {
    std::uint16_t x = static_cast<std::uint16_t>(a ^ b);
    // x == 0 → mask = 0xFFFF
    x = static_cast<std::uint16_t>(~x);
    x &= static_cast<std::uint16_t>(x >> 8);
    x &= static_cast<std::uint16_t>(x >> 4);
    x &= static_cast<std::uint16_t>(x >> 2);
    x &= static_cast<std::uint16_t>(x >> 1);
    return static_cast<std::uint16_t>(-(static_cast<std::int16_t>(x & 1)));
}

// Return 0xFFFF if a < b, else 0x0000
[[nodiscard]] inline std::uint16_t lt_mask(std::uint16_t a, std::uint16_t b) noexcept {
    // Widen to 32 bits so the borrow lands in bit 31, then smear it into a mask.
    const std::uint32_t d = static_cast<std::uint32_t>(a) - static_cast<std::uint32_t>(b);
    return static_cast<std::uint16_t>(0u - (d >> 31));
}

// Conditional select: return a if mask==0xFFFF, b if mask==0x0000
[[nodiscard]] inline std::uint16_t select(std::uint16_t mask, std::uint16_t a, std::uint16_t b) noexcept {
    return static_cast<std::uint16_t>((mask & a) | (~mask & b));
}

// Conditional move into dest
inline void cmov(std::uint8_t* dest, const std::uint8_t* src, std::size_t len, std::uint8_t mask) noexcept {
    // mask must be 0x00 or 0xFF
    for (std::size_t i = 0; i < len; ++i) {
        dest[i] = static_cast<std::uint8_t>(dest[i] ^ (mask & (dest[i] ^ src[i])));
    }
}

// Constant-time comparison of two equal-length buffers
// Returns 0xFF if equal, 0x00 otherwise
[[nodiscard]] inline std::uint8_t memeq(const std::uint8_t* a, const std::uint8_t* b, std::size_t len) noexcept {
    std::uint8_t r = 0;
    for (std::size_t i = 0; i < len; ++i) {
        r |= static_cast<std::uint8_t>(a[i] ^ b[i]);
    }
    // r == 0 → 0xFF
    r = static_cast<std::uint8_t>(~r);
    r &= static_cast<std::uint8_t>(r >> 4);
    r &= static_cast<std::uint8_t>(r >> 2);
    r &= static_cast<std::uint8_t>(r >> 1);
    return static_cast<std::uint8_t>(-static_cast<std::int8_t>(r & 1));
}

// Barrett reduction helpers live in field.hpp; keep ct layer pure.

} // namespace pqc::ct
