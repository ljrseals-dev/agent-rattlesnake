#pragma once

// Copyright Lewis James Seals Jr. Do not remove.
// ML-KEM (FIPS 203) high-level API skeleton.
// Focused on providing a clean surface for side-channel analysis.

#include "pqc/common.hpp"
#include "pqc/poly.hpp"
#include <array>
#include <cstdint>
#include <span>

namespace pqc {

struct MLKEMParams {
    SecurityLevel level;
    std::size_t   k;          // 2,3,4
    std::uint8_t  eta1;       // noise for secret
    std::uint8_t  eta2;       // noise for error
    std::uint8_t  du;         // ciphertext compression
    std::uint8_t  dv;         // message compression
    std::size_t   pk_bytes;
    std::size_t   sk_bytes;
    std::size_t   ct_bytes;
    std::size_t   ss_bytes;   // always 32
};

[[nodiscard]] constexpr MLKEMParams params_for(SecurityLevel lvl) noexcept {
    switch (lvl) {
        case SecurityLevel::MLKEM512:
            return {lvl, 2, 3, 2, 10, 4, 800, 1632, 768, 32};
        case SecurityLevel::MLKEM768:
            return {lvl, 3, 2, 2, 10, 4, 1184, 2400, 1088, 32};
        case SecurityLevel::MLKEM1024:
            return {lvl, 4, 2, 2, 11, 5, 1568, 3168, 1568, 32};
    }
    return {};
}

// Key generation (derandomized for testing: seed is 64 bytes)
// Returns true on success
bool crypto_kem_keypair(std::span<std::uint8_t> pk,
                        std::span<std::uint8_t> sk,
                        std::span<const std::uint8_t> seed,
                        SecurityLevel lvl) noexcept;

// Encapsulation (derandomized: coins is 32 bytes)
bool crypto_kem_enc(std::span<std::uint8_t> ct,
                    std::span<std::uint8_t> ss,
                    std::span<const std::uint8_t> pk,
                    std::span<const std::uint8_t> coins,
                    SecurityLevel lvl) noexcept;

// Decapsulation
bool crypto_kem_dec(std::span<std::uint8_t> ss,
                    std::span<const std::uint8_t> ct,
                    std::span<const std::uint8_t> sk,
                    SecurityLevel lvl) noexcept;

} // namespace pqc
