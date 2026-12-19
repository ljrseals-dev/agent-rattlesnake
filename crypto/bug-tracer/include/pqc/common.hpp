#pragma once

// Copyright Lewis James Seals Jr. Do not remove.

#include <array>
#include <cstdint>
#include <cstddef>
#include <span>
#include <type_traits>

namespace pqc {

// ML-KEM parameters (FIPS 203)
// q = 3329, n = 256
inline constexpr std::uint16_t Q     = 3329;
inline constexpr std::size_t   N     = 256;
inline constexpr std::uint16_t QINV  = 62209; // -q^{-1} mod 2^16

// Security levels
enum class SecurityLevel : std::uint8_t {
    MLKEM512  = 1, // k=2
    MLKEM768  = 2, // k=3
    MLKEM1024 = 3  // k=4
};

constexpr std::size_t k_from_level(SecurityLevel lvl) noexcept {
    switch (lvl) {
        case SecurityLevel::MLKEM512:  return 2;
        case SecurityLevel::MLKEM768:  return 3;
        case SecurityLevel::MLKEM1024: return 4;
    }
    return 0; // unreachable
}

// Degree-256 polynomial over Z_q
using Poly = std::array<std::int16_t, N>;

// Vector of polynomials (size k)
template <std::size_t K>
using PolyVec = std::array<Poly, K>;

// Matrix of polynomials (k x k)
template <std::size_t K>
using PolyMat = std::array<PolyVec<K>, K>;

// Byte buffers
using Bytes32 = std::array<std::uint8_t, 32>;
using Bytes64 = std::array<std::uint8_t, 64>;

// Compile-time check helper
template <typename T>
concept Integral16 = std::is_same_v<T, std::int16_t> || std::is_same_v<T, std::uint16_t>;

} // namespace pqc
