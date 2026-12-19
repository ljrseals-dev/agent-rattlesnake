# bug-tracer

**PQC implementation hardening research project — C++20**  
**Copyright Lewis James Seals Jr. Do not remove.**

## Purpose

`bug-tracer` is a research and engineering workspace for examining implementation bugs and side-channel risks in post-quantum cryptography (PQC), with an initial focus on ML-KEM (Kyber) arithmetic and implementation boundaries.

The project is not a production cryptographic library and must not be used to protect real keys, messages, or systems. Its current ML-KEM high-level API is explicitly a skeleton: key generation, encapsulation, decapsulation, and SHAKE/XOF contain placeholders and do **not** implement FIPS 203 or provide cryptographic security. Passing the repository's current tests does not establish ML-KEM conformance, constant-time behavior, or production readiness.

The hardening workflow is guided by [`MASTER_PROMPT.md`](MASTER_PROMPT.md). The prompt requires reading the relevant specification and source before changing cryptographic code, addressing one vulnerability class per round, and supplying a reproducible test for each proposed fix.

## Current scope

The repository contains C++20 implementation work and tests around:

- finite-field arithmetic and NTT / inverse NTT;
- polynomial operations, compression, decompression, and serialization;
- constant-time helper routines and CBD sampling;
- high-level ML-KEM API scaffolding;
- timing-oriented tests and NTT benchmarks.

The agent's planned investigation rounds are:

1. NTT / inverse NTT: inspect secret-dependent branches and memory accesses.
2. Polynomial compression / decompression: inspect packing, rounding, and division.
3. CBD sampling: inspect bit extraction and data-dependent behavior.
4. Decapsulation FO check: implement and verify constant-time ciphertext comparison and selection.
5. Matrix expansion / XOF: implement the required FIPS 202 SHAKE behavior.
6. ML-KEM conformance: implement the complete FIPS 203 flow and verify against official known-answer test vectors (KATs).

These are investigation and implementation goals, not claims that the listed work is complete. In particular, the high-level KEM and XOF are currently placeholders.

## Repository layout

```text
include/pqc/       Public C++ headers
src/               C++ implementation
tests/             Unit, arithmetic, serialization, CBD, and timing tests
benchmarks/        NTT benchmarks
docs/              Specification and design references
paper/             Research notes, including F4 compression constants
notes/             Agent run records and blocked-work notes
MASTER_PROMPT.md   Hardening-agent instructions
harness.py         Experimental Anthropic-backed agent harness
```

See the source tree for the authoritative list of files and targets.

## Build and test

Requirements:

- CMake 3.20 or newer;
- a C++20-capable compiler;
- a working native build environment.

From the repository root:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

Optional AddressSanitizer build:

```sh
cmake -S . -B build-asan \
  -DCMAKE_BUILD_TYPE=Debug \
  -DPQC_ENABLE_ASAN=ON
cmake --build build-asan --parallel
ctest --test-dir build-asan --output-on-failure
```

Optional SIMD configurations are controlled by CMake options:

- `-DPQC_ENABLE_AVX2=ON`
- `-DPQC_ENABLE_NEON=ON`

Enable at most one of these options in a build. SIMD-specific tests and benchmark targets are conditional on the selected configuration. Build and test each supported target architecture separately; a passing scalar build does not validate SIMD code.

To build the NTT benchmark targets, leave the default `PQC_BUILD_BENCH=ON` setting enabled. Benchmarks are measurements, not correctness or side-channel proofs.

## Test interpretation

The CTest suite currently registers tests for field arithmetic, NTT, polynomial operations, the ML-KEM API scaffold, timing, the scalar lazy-reduction model, constant-time helpers, CBD sampling, polynomial compression, and serialization. SIMD equivalence tests are added when a SIMD path is enabled.

A green CTest run means only that the tests which were built and registered passed in that configuration. It does **not** mean:

- the implementation passes official ML-KEM KATs;
- the KEM is a valid or secure implementation of FIPS 203;
- all secret-dependent control flow or memory access has been eliminated;
- timing tests prove constant-time execution on every compiler, CPU, or deployment;
- untested build configurations are correct.

For cryptographic claims, record the exact compiler, version, build flags, CPU, test-vector source, test command, and result. Inspect generated assembly where constant-time behavior depends on compiler output. Do not describe timing measurements alone as proof of constant-time behavior.

## Hardening principles

Changes to cryptographic code should follow these rules:

1. **Read before modifying.** Read the applicable specification (currently FIPS 203 for ML-KEM), relevant source, and existing tests first.
2. **One vulnerability class per change.** Keep each round narrow enough to review and reproduce.
3. **Test the defect.** Add a test that fails on the vulnerable behavior and passes after the fix. Preserve existing regression coverage.
4. **Preserve portability.** Use portable C++20 by default. Any architecture-specific implementation must be explicitly guarded and independently tested.
5. **Avoid new dynamic allocation in the cryptographic core.** Treat allocation behavior as part of the review, not as a guarantee established by a text search.
6. **Do not guess.** If constant-time behavior is uncertain, inspect compiler output and document the limits of the evidence.
7. **Report limitations honestly.** Separate source inspection, unit-test results, KAT results, benchmarks, and assembly review.

The detailed agent response contract and escalation rules are in [`MASTER_PROMPT.md`](MASTER_PROMPT.md).

## Experimental agent harness

`harness.py` is an experimental script that sends repository source to the Anthropic Messages API, requests a patch, applies it, then attempts a build and test before committing.

**Do not run the current harness against a working checkout.** The current version has important safety and verification defects: its build/test pipelines can mask command failures; it does not create an isolated branch or worktree; its rollback can discard existing tracked and untracked work; and `git add -A` can include unrelated files. It also sends the tracked `include`, `src`, and `tests` contents to the configured external API. Review and replace those behaviors before use, and do not provide an API key until the source-disclosure policy is understood and accepted.

The harness is not a trusted security boundary. Its text-based checks cannot establish that a patch is allocation-free, constant-time, portable, or cryptographically correct.

## Research note

[`paper/F4_compress_constants.docx`](paper/F4_compress_constants.docx) is included as a research note on F4 compression constants. Its presence in the repository is not, by itself, evidence that the derivation has been independently verified or that the implementation matches the relevant specification. Review the document, source, and exhaustive tests together before relying on its conclusions.

## License and ownership

This repository is marked proprietary. Copyright notice:

**Copyright Lewis James Seals Jr. Do not remove.**

No permission to redistribute, sublicense, or use this code commercially is granted by this README.
