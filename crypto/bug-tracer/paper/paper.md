# Exact Compress_d for ML-KEM by Fixed-Point Reciprocal Multiplication: Why 80635/2²⁸ Fails and 2580335/2³³ Does Not

*Lewis James Seals Jr. — bug-tracer (PQC Implementation Hardening Agent), finding F4*

*Copyright Lewis James Seals Jr. Do not remove.*

## Abstract

ML-KEM polynomial compression must avoid secret-dependent division, so implementations replace the division by q = 3329 with a multiply-and-shift. This note analyses the two multiplier constants used for that replacement in bug-tracer. The original constant 80635 with shift 28 produces wrong outputs for d = 5, 10 and 11 (1, 8 and 16 mismatching coefficients). The replacement 2580335 with shift 33 matches exact rounding for every coefficient at every width ML-KEM uses. We give a one-line sufficient condition that explains both outcomes, and we flag how thin the margin is at d = 11.

## 1. Definition

For u in [0, q) the specification defines Compress_d(u) as round(2ᵈ·u / q) mod 2ᵈ, with halves rounded up. ML-KEM uses d ∈ {1, 4, 5, 10, 11}. Division is variable-time on some targets, so the hardened code computes the result as:

```cpp
c = (((u << d) * M) + (1 << (s-1))) >> s;
c &= (1 << d) - 1;
```

where M is a fixed-point approximation of 2ˢ/q.

## 2. Sufficient condition for exactness

Let x = 2ᵈ·u/q + ½. The exact result is floor(x). Because x = (2·2ᵈ·u + q) / (2q), it is a multiple of 1/(2q). So whenever x is not an integer, it lies at least 1/(2q) ≈ 1.502×10⁻⁴ below the next integer.

The approximation computes x + δ with δ = 2ᵈ·u·(M/2ˢ − 1/q). If M/2ˢ ≥ 1/q (so δ ≥ 0) and δ < 1/(2q) for every u, the floor is unchanged. Since u < q, the worst case is δ ≈ 2ᵈ · (q·|M/2ˢ − 1/q|), i.e. 2ᵈ times the relative error of the constant.

## 3. The two constants

| Constant | Rel. error | Bound at d=11 | Mismatches d=5 / 10 / 11 | Verdict |
|---|---|---|---|---|
| 80635 / 2²⁸ | 5.74×10⁻⁶ | 1.2×10⁻² | 1 / 8 / 16 | Incorrect |
| 2580335 / 2³³ | 7.25×10⁻⁸ | 1.485×10⁻⁴ | 0 / 0 / 0 | Exact (margin ≈ 1%) |

**Old constant.** 2²⁸/q = 80635.46, so M = 80635 rounds down. The bound 2ᵈ × 5.74×10⁻⁶ gives 9.2×10⁻⁵ at d = 4 (under 1.502×10⁻⁴, safe), 1.84×10⁻⁴ at d = 5 (over, fails), and about 1.2×10⁻² at d = 11. This matches the observed pattern: zero errors at d = 1 and 4, failures at d = 5, 10 and 11.

A concrete case is d = 5, u = 3277: the exact value 32·3277/3329 + ½ = 32.0003, so the correct output is 32 mod 32 = 0, but the under-estimating constant yields 31.

**New constant.** 2³³/q = 2580334.81, so M = 2580335 rounds up by 0.187 (3329 × 2580335 − 2³³ = 623). The relative error is 7.25×10⁻⁸, and the positive sign satisfies the one-sided requirement. The d = 11 bound is 1.485×10⁻⁴ against a limit of 1.502×10⁻⁴.

## 4. Verification

Both constants were checked by exhaustive enumeration of all 3329 inputs at d ∈ {1, 4, 5, 10, 11} against exact integer rounding, using a short Python script. The old constant reproduces the reported mismatches exactly (first failures: d = 5, u = 3277; d = 10, u = 1237; d = 11, u = 1033). The new constant has zero mismatches.

## 5. Practical notes

**Range.** The largest product is 3328 · 2¹¹ · 2580335 ≈ 1.76×10¹³, which needs a 64-bit multiply but fits comfortably. There are no branches, divisions or secret-indexed lookups, so the operation is constant-time on typical targets (confirm the compiler does not emit a variable-time 64-bit multiply on 32-bit cores).

**Margin.** The d = 11 bound clears the limit by only about 1%. Any change to the constant, the rounding offset or the set of widths should be re-run through the exhaustive test before merging. Treat the constant as a derived value with a test, never as a magic number.

## 6. Scope and limits

This note covers only the compress multiplier constants. It was checked with an independent script, not with the repository's own `test_poly_compress`, and the bug-tracer source was not compiled or run. The other F0–F6 changes described in earlier work are outside this analysis; no weights or model parameters are involved.
