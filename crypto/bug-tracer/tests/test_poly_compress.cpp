// Copyright Lewis James Seals Jr. Do not remove.
// F1 (bounds / overflow) and F4 (multiply-shift == exact division, packing).

#include "pqc/poly.hpp"
#include "pqc/field.hpp"
#include <array>
#include <cstdint>
#include <cstdio>
#include <random>
#include <vector>

using namespace pqc;

static std::uint32_t spec_compress(std::uint32_t u, unsigned d) {
    return static_cast<std::uint32_t>((((std::uint64_t)u << d) + (Q / 2)) / Q) & ((1u << d) - 1u);
}

static std::vector<std::uint8_t> ref_pack(const Poly& p, unsigned d) {
    std::vector<std::uint8_t> tmp((N * 11 + 7) / 8 + 8, 0);
    std::size_t idx = 0;
    for (std::size_t i = 0; i < N; ++i) {
        const std::uint32_t t = spec_compress(static_cast<std::uint32_t>(freeze(p[i])), d);
        for (unsigned b = 0; b < d; ++b) {
            if ((t >> b) & 1u) tmp[idx / 8] |= static_cast<std::uint8_t>(1u << (idx % 8));
            ++idx;
        }
    }
    tmp.resize((N * d + 7) / 8);
    return tmp;
}

int main() {
    int fails = 0;

    // 1. multiply-shift vs exact division, every u in [0,q), EVERY d poly_compress accepts (1..11).
    for (unsigned d = 1; d <= 11; ++d)
        for (std::uint32_t u = 0; u < Q; ++u) {
            const std::uint64_t t = ((std::uint64_t)u << d) * 2580335ull;
            const std::uint32_t got = static_cast<std::uint32_t>(((t + (1ull << 32)) >> 33) & ((1u << d) - 1u));
            if (got != spec_compress(u, d)) {
                if (fails < 20) std::printf("FAIL mulshift d=%u u=%u got=%u want=%u\n", d, u, got, spec_compress(u, d));
                ++fails;
            }
        }

    // 2. exact output size, guard bytes untouched (F1).
    for (std::uint8_t d : {1, 4, 5, 10, 11}) {
        const std::size_t need = (N * d + 7) / 8;
        constexpr std::uint8_t G = 0xA7;
        std::vector<std::uint8_t> buf(need + 64, G);
        Poly p;
        for (std::size_t i = 0; i < N; ++i) p[i] = static_cast<std::int16_t>((i * 13) % Q);
        if (!poly_compress(std::span<std::uint8_t>(buf.data(), need), p, d)) { std::printf("FAIL d=%u rejected\n", d); ++fails; }
        for (std::size_t i = need; i < buf.size(); ++i)
            if (buf[i] != G) { std::printf("FAIL d=%u wrote past %zu\n", d, need); ++fails; break; }
    }

    // 3. rejection paths leave output untouched.
    {
        std::vector<std::uint8_t> small(100, 0xEE);
        Poly p{};
        if (poly_compress(std::span<std::uint8_t>(small.data(), small.size()), p, 11)) { std::printf("FAIL short buffer accepted\n"); ++fails; }
        for (auto b : small) if (b != 0xEE) { std::printf("FAIL short buffer written\n"); ++fails; break; }
        std::vector<std::uint8_t> big(512, 0xEE);
        for (std::uint8_t bad : {0, 12, 255})
            if (poly_compress(std::span<std::uint8_t>(big.data(), big.size()), p, bad)) { std::printf("FAIL d=%u accepted\n", bad); ++fails; }
        for (auto b : big) if (b != 0xEE) { std::printf("FAIL invalid d wrote output\n"); ++fails; break; }
    }

    // 4. whole-poly output equals the old bit-by-bit packer with exact division.
    std::mt19937_64 rng(33);
    for (unsigned d : {1u, 4u, 5u, 10u, 11u}) {
        const std::size_t need = (N * d + 7) / 8;
        for (int it = 0; it < 2000; ++it) {
            Poly p;
            for (auto& c : p) c = static_cast<std::int16_t>(rng() % Q);
            std::vector<std::uint8_t> out(need, 0);
            const auto want = ref_pack(p, d);
            if (!poly_compress(std::span<std::uint8_t>(out.data(), out.size()), p, static_cast<std::uint8_t>(d)) || out != want) {
                std::printf("FAIL pack d=%u iter=%d\n", d, it); ++fails; break;
            }
        }
    }

    // 5. unreduced / negative inputs go through freeze.
    for (unsigned d : {4u, 10u, 11u}) {
        Poly p;
        for (std::size_t i = 0; i < N; ++i) p[i] = static_cast<std::int16_t>((int)(i * 37) - 3000);
        std::vector<std::uint8_t> out((N * d + 7) / 8, 0);
        const auto want = ref_pack(p, d);
        if (!poly_compress(std::span<std::uint8_t>(out.data(), out.size()), p, static_cast<std::uint8_t>(d)) || out != want) {
            std::printf("FAIL negative-input d=%u\n", d); ++fails;
        }
    }

    std::printf(fails ? "FAILED: %d\n" : "OK\n", fails);
    return fails ? 1 : 0;
}
