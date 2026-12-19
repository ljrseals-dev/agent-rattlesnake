// Copyright Lewis James Seals Jr. Do not remove.

#include "pqc/poly.hpp"
#include "pqc/field.hpp"
#include "pqc/ct.hpp"
#include <array>
#include <cstdint>
#include <cstring>

namespace pqc {

void poly_add(Poly& r, const Poly& a, const Poly& b) noexcept {
    for (std::size_t i = 0; i < N; ++i) {
        r[i] = fqadd(a[i], b[i]);
    }
}

void poly_sub(Poly& r, const Poly& a, const Poly& b) noexcept {
    for (std::size_t i = 0; i < N; ++i) {
        r[i] = fqsub(a[i], b[i]);
    }
}

void poly_reduce(Poly& p) noexcept {
    for (std::size_t i = 0; i < N; ++i) {
        p[i] = barrett_reduce(p[i]);
    }
}

void poly_tomont(Poly& p) noexcept {
    for (std::size_t i = 0; i < N; ++i) {
        p[i] = to_mont(p[i]);
    }
}

// 12-bit serialization (FIPS 203 ByteEncode_12)
bool poly_tobytes(std::span<std::uint8_t> out, const Poly& p) noexcept {
    if (out.size() < 384) { return false; }
    for (std::size_t i = 0; i < N / 2; ++i) {
        const std::uint16_t t0 = static_cast<std::uint16_t>(freeze(p[2 * i]));
        const std::uint16_t t1 = static_cast<std::uint16_t>(freeze(p[2 * i + 1]));
        out[3 * i + 0] = static_cast<std::uint8_t>(t0);
        out[3 * i + 1] = static_cast<std::uint8_t>((t0 >> 8) | (t1 << 4));
        out[3 * i + 2] = static_cast<std::uint8_t>(t1 >> 4);
    }
    return true;
}

bool poly_frombytes(Poly& p, std::span<const std::uint8_t> in) noexcept {
    if (in.size() < 384) { return false; }
    for (std::size_t i = 0; i < N / 2; ++i) {
        p[2 * i]     = static_cast<std::int16_t>(in[3 * i + 0] | ((in[3 * i + 1] & 0x0F) << 8));
        p[2 * i + 1] = static_cast<std::int16_t>((in[3 * i + 1] >> 4) | (in[3 * i + 2] << 4));
    }
    return true;
}

bool poly_check_modulus(const Poly& p) noexcept {
    // bad |= (coeff >= q), without branching on the data. A negative int16 reinterprets
    // as a large uint16 and is flagged, which is correct for a decoded coefficient.
    std::uint32_t bad = 0;
    for (std::size_t i = 0; i < N; ++i) {
        const std::uint32_t v = static_cast<std::uint32_t>(static_cast<std::uint16_t>(p[i]));
        const std::uint32_t diff = v - static_cast<std::uint32_t>(Q);   // bit 31 set iff v < q
        bad |= (~diff >> 31) & 1u;
    }
    return bad == 0;
}

// Compress: map coefficients to d bits (FIPS 203 Compress_d, little-endian bit packing).
// No branch on coefficient data and no division: round(2^d * u / q) is computed as
// ((u << d) * 2580335 + 2^32) >> 33.  2580335 = round(2^33 / 3329).
// The earlier 80635 / 2^28 pair is NOT exact: it mismatches for d=5 (1), d=10 (8), d=11 (16).
// 2^33 is the smallest shift in [20,40) that matches exact division for every u in [0,q) and
// every d in 1..11 (exhaustive check). tests/test_poly_compress.cpp re-checks this.
bool poly_compress(std::span<std::uint8_t> out, const Poly& p, std::uint8_t d) noexcept {
    if (d < 1 || d > 11) { return false; }
    const std::size_t nbytes = (static_cast<std::size_t>(N) * d + 7) / 8;
    if (out.size() < nbytes) { return false; }

    constexpr std::size_t kMaxCompressedBytes = (N * 11 + 7) / 8;   // 352, du = 11
    std::array<std::uint8_t, kMaxCompressedBytes> tmp{};

    std::uint64_t acc = 0;
    unsigned      nacc = 0;
    std::size_t   pos = 0;
    const std::uint32_t mask = (1u << d) - 1u;

    for (std::size_t i = 0; i < N; ++i) {
        const std::uint64_t u = static_cast<std::uint64_t>(static_cast<std::uint16_t>(freeze(p[i])));
        std::uint64_t t = (u << d) * 2580335ull;
        t = ((t + (1ull << 32)) >> 33) & mask;

        acc |= t << nacc;
        nacc += d;
        while (nacc >= 8) {            // trip count depends only on d (public)
            tmp[pos++] = static_cast<std::uint8_t>(acc & 0xFFu);
            acc >>= 8;
            nacc -= 8;
        }
    }
    if (nacc > 0) { tmp[pos++] = static_cast<std::uint8_t>(acc & 0xFFu); }

    std::memcpy(out.data(), tmp.data(), nbytes);
    return true;
}

bool poly_decompress(Poly& p, std::span<const std::uint8_t> in, std::uint8_t d) noexcept {
    if (d < 1 || d > 11) { return false; }
    const std::size_t need = (static_cast<std::size_t>(N) * d + 7) / 8;
    if (in.size() < need) { return false; }

    std::size_t idx = 0;
    for (std::size_t i = 0; i < N; ++i) {
        std::uint32_t t = 0;
        for (std::uint8_t b = 0; b < d; ++b) {
            t |= static_cast<std::uint32_t>((in[idx / 8] >> (idx % 8)) & 1u) << b;
            ++idx;
        }
        // (t * q + 2^{d-1}) / 2^d
        p[i] = static_cast<std::int16_t>(((t * Q) + (1u << (d - 1))) >> d);
    }
    return true;
}

// CBD sampling (eta = 2 or 3), FIPS 203 Algorithm 8.
bool poly_cbd(Poly& p, std::span<const std::uint8_t> buf, std::uint8_t eta) noexcept {
    if (eta == 2) {
        if (buf.size() < (N * 4) / 8) { return false; }          // 128 bytes
        for (std::size_t i = 0; i < N / 8; ++i) {
            // 4 bytes -> 32 bits -> 8 coefficients, 4 bits each.
            const std::uint32_t t = static_cast<std::uint32_t>(buf[4 * i + 0])
                                  | (static_cast<std::uint32_t>(buf[4 * i + 1]) << 8)
                                  | (static_cast<std::uint32_t>(buf[4 * i + 2]) << 16)
                                  | (static_cast<std::uint32_t>(buf[4 * i + 3]) << 24);
            for (std::size_t j = 0; j < 8; ++j) {
                const std::int16_t a = static_cast<std::int16_t>(
                    ((t >> (4 * j)) & 0x1u) + ((t >> (4 * j + 1)) & 0x1u));
                const std::int16_t b = static_cast<std::int16_t>(
                    ((t >> (4 * j + 2)) & 0x1u) + ((t >> (4 * j + 3)) & 0x1u));
                p[8 * i + j] = static_cast<std::int16_t>(a - b);
            }
        }
        return true;
    }
    if (eta == 3) {
        if (buf.size() < (N * 6) / 8) { return false; }          // 192 bytes
        for (std::size_t i = 0; i < N / 4; ++i) {
            const std::uint32_t t = static_cast<std::uint32_t>(buf[3 * i])
                                  | (static_cast<std::uint32_t>(buf[3 * i + 1]) << 8)
                                  | (static_cast<std::uint32_t>(buf[3 * i + 2]) << 16);
            for (std::size_t j = 0; j < 4; ++j) {
                const std::uint32_t x = (t >> (6 * j)) & 0x7u;
                const std::uint32_t y = (t >> (6 * j + 3)) & 0x7u;
                const std::int16_t a = static_cast<std::int16_t>((x & 1u) + ((x >> 1) & 1u) + ((x >> 2) & 1u));
                const std::int16_t b = static_cast<std::int16_t>((y & 1u) + ((y >> 1) & 1u) + ((y >> 2) & 1u));
                p[4 * i + j] = static_cast<std::int16_t>(a - b);
            }
        }
        return true;
    }
    return false;
}

} // namespace pqc
