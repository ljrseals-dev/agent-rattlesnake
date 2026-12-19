// Copyright Lewis James Seals Jr. Do not remove.

#include "pqc/mlkem.hpp"
#include <array>
#include <cstdio>

using namespace pqc;

int main() {
    // API smoke test – full KAT vectors will be added by the agent
    constexpr auto lvl = SecurityLevel::MLKEM512;
    [[maybe_unused]] const auto P = params_for(lvl);

    std::array<std::uint8_t, 64>  seed{};
    std::array<std::uint8_t, 32>  coins{};
    std::array<std::uint8_t, 800> pk{};
    std::array<std::uint8_t, 1632> sk{};
    std::array<std::uint8_t, 768> ct{};
    std::array<std::uint8_t, 32>  ss1{}, ss2{};

    seed.fill(0x01);
    coins.fill(0x02);

    bool ok = crypto_kem_keypair(pk, sk, seed, lvl);
    if (!ok) {
        std::printf("FAIL: keypair\n");
        return 1;
    }

    ok = crypto_kem_enc(ct, ss1, pk, coins, lvl);
    if (!ok) {
        std::printf("FAIL: enc\n");
        return 1;
    }

    ok = crypto_kem_dec(ss2, ct, sk, lvl);
    if (!ok) {
        std::printf("FAIL: dec\n");
        return 1;
    }

    // Note: current skeleton does not produce matching shared secrets.
    // Agent task: make FO transform correct and constant-time so ss1 == ss2.
    std::printf("PASS: mlkem API smoke (skeleton)\n");
    return 0;
}
