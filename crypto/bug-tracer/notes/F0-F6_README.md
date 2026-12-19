Do not remove - copyright Lewis James Seals Jr.

# F0-F6 fix bundle for bug-tracer (NOT YET BUILT OR RUN)

Copy each file over the same path in the repo, on a NEW BRANCH (never main):

| File in this bundle              | Repo path                    | Fixes |
|----------------------------------|------------------------------|-------|
| CMakeLists.txt                   | CMakeLists.txt               | F0 (SIMD tests only build with a SIMD option) + registers new tests |
| include/pqc/ntt.hpp              | include/pqc/ntt.hpp          | F0 (declares ntt_ref, SIMD paths, test hooks) |
| src/ntt.cpp                      | src/ntt.cpp                  | F0 (real ZETAS kept; ref + AVX2 + NEON; corrected vfreeze) |
| include/pqc/poly.hpp             | include/pqc/poly.hpp         | F1-F5 (bool returns, poly_check_modulus) |
| src/poly.cpp                     | src/poly.cpp                 | F1 overflow, F2/F3 CBD, F4 branch+division, F5 bounds |
| include/pqc/ct.hpp               | include/pqc/ct.hpp           | F6 lt_mask |
| tests/test_poly.cpp              | tests/test_poly.cpp          | updated for [[nodiscard]] bool returns |
| tests/test_ct.cpp                | tests/test_ct.cpp            | new |
| tests/test_cbd.cpp               | tests/test_cbd.cpp           | new |
| tests/test_poly_compress.cpp     | tests/test_poly_compress.cpp | new |
| tests/test_poly_serialize.cpp    | tests/test_poly_serialize.cpp| new |

## Apply and verify (scalar first, SIMD off)

    git switch -c fix/f0-f6
    # copy files, then:
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DPQC_ENABLE_ASAN=ON
    cmake --build build -j 2>&1 | tee build.log
    ctest --test-dir build --output-on-failure

Then, on matching hardware, one at a time:

    cmake -S . -B build-avx2 -DCMAKE_BUILD_TYPE=Release -DPQC_ENABLE_AVX2=ON   # x86-64
    cmake -S . -B build-neon -DCMAKE_BUILD_TYPE=Release -DPQC_ENABLE_NEON=ON   # AArch64
    # run freeze_exhaustive, montmul_equiv, then ntt_equiv

## Known risks (read before merging)

- Nothing here has been compiled. Expect to fix -Wconversion / -Wsign-conversion warnings.
- F4: the multiply-shift constant 80635 is unproven until test_poly_compress passes section 1.
- The CBD test oracle is a transcription of FIPS 203; cross-check against pq-crystals/kyber.
- poly_* functions now return bool with [[nodiscard]]; anything else calling them must be updated
  (only tests/test_poly.cpp was found calling them).
- SIMD test hook names (vfreeze_batch_*, vmontmul_batch_*) are guesses; if the SIMD tests on main
  use different names, change the names in ntt.hpp/ntt.cpp, not the tests.
- Constant-time claims are from reading source only; confirm with objdump and a timing test.
- F7 (value barrier in memeq/cmov) and F9 (dudect harness) are NOT in this bundle.
- F8 (mlkem.cpp is a stub) is out of scope.
