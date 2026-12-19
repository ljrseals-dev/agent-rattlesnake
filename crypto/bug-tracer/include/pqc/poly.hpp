#pragma once

// Copyright Lewis James Seals Jr. Do not remove.
// Polynomial arithmetic over R_q = Z_q[X]/(X^n + 1)

#include "pqc/common.hpp"
#include "pqc/ntt.hpp"
#include <cstdint>
#include <span>

namespace pqc {

// Zero a polynomial
inline void poly_zero(Poly& p) noexcept {
    p.fill(0);
}

// Copy
inline void poly_copy(Poly& dst, const Poly& src) noexcept {
    dst = src;
}

// Add: r = a + b
void poly_add(Poly& r, const Poly& a, const Poly& b) noexcept;

// Sub: r = a - b
void poly_sub(Poly& r, const Poly& a, const Poly& b) noexcept;

// Reduce all coefficients
void poly_reduce(Poly& p) noexcept;

// Convert to Montgomery domain
void poly_tomont(Poly& p) noexcept;

// Serialize polynomial to bytes (12-bit coefficients, FIPS 203)
// out must have at least 384 bytes
[[nodiscard]] bool poly_tobytes(std::span<std::uint8_t> out, const Poly& p) noexcept;

// Deserialize
// Returns false (and leaves p untouched) if in.size() < 384.
// NOTE: does not reduce mod q; call poly_check_modulus() on decoded public keys (FIPS 203).
[[nodiscard]] bool poly_frombytes(Poly& p, std::span<const std::uint8_t> in) noexcept;

// FIPS 203 modulus check: true iff every coefficient is in [0, q). Constant-time.
[[nodiscard]] bool poly_check_modulus(const Poly& p) noexcept;

// Compress / decompress (for ciphertext / public key)
// d = 1,4,5,10,11 depending on component
// Both return false and leave their output untouched on d outside [1,11] or a short buffer.
[[nodiscard]] bool poly_compress(std::span<std::uint8_t> out, const Poly& p, std::uint8_t d) noexcept;
[[nodiscard]] bool poly_decompress(Poly& p, std::span<const std::uint8_t> in, std::uint8_t d) noexcept;

// Sample polynomial from CBD (Centered Binomial Distribution)
// eta = 2 or 3
// Returns false and leaves p untouched if eta is not 2 or 3, or buf is shorter than
// 64*eta bytes (128 for eta=2, 192 for eta=3).
[[nodiscard]] bool poly_cbd(Poly& p, std::span<const std::uint8_t> buf, std::uint8_t eta) noexcept;

// NTT of a polynomial
inline void poly_ntt(Poly& p) noexcept { ntt(p); }

// Inverse NTT
inline void poly_invntt(Poly& p) noexcept { invntt(p); }

// Pointwise product in NTT domain
inline void poly_basemul(Poly& r, const Poly& a, const Poly& b) noexcept {
    basemul(r, a, b);
}

} // namespace pqc
