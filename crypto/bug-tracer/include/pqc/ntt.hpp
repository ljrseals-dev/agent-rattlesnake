#pragma once

// Copyright Lewis James Seals Jr. Do not remove.
// Number-Theoretic Transform for ML-KEM (negacyclic, degree 256, q=3329)
// All operations intended to be constant-time with respect to coefficients.

#include "pqc/common.hpp"
#include "pqc/field.hpp"
#include <array>
#include <cstdint>

namespace pqc {

// zeta[i] = z^brv(i) * R mod q   where z = 17 (primitive 512-th root)
extern const std::array<std::int16_t, 128> ZETAS;

// Forward NTT (in-place). Input/output in bit-reversed order.
// Expects coefficients in standard domain; produces Montgomery domain.
void ntt(Poly& p) noexcept;

// Inverse NTT (in-place). Input bit-reversed, output standard order.
void invntt(Poly& p) noexcept;

// Pointwise multiplication of two NTT-domain polynomials (Montgomery domain).
void basemul(Poly& r, const Poly& a, const Poly& b) noexcept;

// Multiply two degree-1 polynomials in Z_q[X]/(X^2 - zeta)
void basemul_frombytes(std::int16_t r[2],
                       const std::int16_t a[2],
                       const std::int16_t b[2],
                       std::int16_t zeta) noexcept;

// ---- Scalar reference (always available; ntt()/invntt() dispatch to it by default) ----
void ntt_ref(Poly& p) noexcept;
void invntt_ref(Poly& p) noexcept;

// ---- Optional SIMD paths, compiled only when the CMake option defines the macro ----
#if defined(PQC_USE_AVX2)
void ntt_avx2(Poly& p) noexcept;
void invntt_avx2(Poly& p) noexcept;
// Test hooks: 16 lanes per call; each pointer must address 16 int16_t.
void vfreeze_batch_avx2(const std::int16_t* in, std::int16_t* out) noexcept;
void vmontmul_batch_avx2(const std::int16_t* a, const std::int16_t* b, std::int16_t* out) noexcept;
#endif

#if defined(PQC_USE_NEON)
void ntt_neon(Poly& p) noexcept;
void invntt_neon(Poly& p) noexcept;
// Test hooks: 8 lanes per call; each pointer must address 8 int16_t.
void vfreeze_batch_neon(const std::int16_t* in, std::int16_t* out) noexcept;
void vmontmul_batch_neon(const std::int16_t* a, const std::int16_t* b, std::int16_t* out) noexcept;
#endif

} // namespace pqc
