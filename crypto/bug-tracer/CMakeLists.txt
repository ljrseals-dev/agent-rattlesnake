cmake_minimum_required(VERSION 3.20)
project(pqc_hardening LANGUAGES CXX VERSION 0.1.0)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Warnings
if(MSVC)
    add_compile_options(/W4 /permissive-)
else()
    add_compile_options(-Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion)
endif()

# Options
option(PQC_BUILD_TESTS   "Build unit tests"          ON)
option(PQC_BUILD_BENCH   "Build benchmarks"          ON)
option(PQC_ENABLE_ASAN   "Enable AddressSanitizer"   OFF)
option(PQC_ENABLE_AVX2   "Enable AVX2 NTT path"      OFF)
option(PQC_ENABLE_NEON   "Enable NEON NTT path"      OFF)

if(PQC_ENABLE_ASAN)
    add_compile_options(-fsanitize=address -fno-omit-frame-pointer)
    add_link_options(-fsanitize=address)
endif()

# SIMD compile definitions + flags
set(PQC_SIMD_FLAGS "")
set(PQC_SIMD_ENABLED OFF)
if(PQC_ENABLE_AVX2 AND PQC_ENABLE_NEON)
    message(FATAL_ERROR "Enable only one of PQC_ENABLE_AVX2 / PQC_ENABLE_NEON")
endif()
if(PQC_ENABLE_AVX2)
    set(PQC_SIMD_ENABLED ON)
    add_compile_definitions(PQC_USE_AVX2)
    if(NOT MSVC)
        list(APPEND PQC_SIMD_FLAGS -mavx2)
    else()
        list(APPEND PQC_SIMD_FLAGS /arch:AVX2)
    endif()
endif()
if(PQC_ENABLE_NEON)
    set(PQC_SIMD_ENABLED ON)
    add_compile_definitions(PQC_USE_NEON)
    # ARMv8-A already has NEON; no extra flag usually required
endif()

# Library
add_library(pqc_core
    src/field.cpp
    src/ntt.cpp
    src/poly.cpp
    src/mlkem.cpp
    src/ct.cpp
)
target_include_directories(pqc_core
    PUBLIC
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
        $<INSTALL_INTERFACE:include>
)
target_compile_features(pqc_core PUBLIC cxx_std_20)
if(PQC_SIMD_FLAGS)
    target_compile_options(pqc_core PRIVATE ${PQC_SIMD_FLAGS})
endif()

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
if(PQC_BUILD_TESTS)
    enable_testing()

    add_executable(test_field tests/test_field.cpp)
    target_link_libraries(test_field PRIVATE pqc_core)
    add_test(NAME field COMMAND test_field)

    add_executable(test_ntt tests/test_ntt.cpp)
    target_link_libraries(test_ntt PRIVATE pqc_core)
    add_test(NAME ntt COMMAND test_ntt)

    add_executable(test_poly tests/test_poly.cpp)
    target_link_libraries(test_poly PRIVATE pqc_core)
    add_test(NAME poly COMMAND test_poly)

    add_executable(test_mlkem tests/test_mlkem.cpp)
    target_link_libraries(test_mlkem PRIVATE pqc_core)
    add_test(NAME mlkem COMMAND test_mlkem)

    add_executable(test_timing tests/test_timing.cpp)
    target_link_libraries(test_timing PRIVATE pqc_core)
    add_test(NAME timing COMMAND test_timing)

    # SIMD-only tests: built only when a SIMD path is enabled. They call
    # ntt_avx2/ntt_neon and the vector test hooks, which do not exist otherwise.
    if(PQC_SIMD_ENABLED)
        foreach(t IN ITEMS ntt_equiv freeze_exhaustive montmul)
            add_executable(test_${t} tests/test_${t}.cpp)
            target_link_libraries(test_${t} PRIVATE pqc_core)
            if(PQC_SIMD_FLAGS)
                target_compile_options(test_${t} PRIVATE ${PQC_SIMD_FLAGS})
            endif()
        endforeach()
        add_test(NAME ntt_equiv         COMMAND test_ntt_equiv)
        add_test(NAME freeze_exhaustive COMMAND test_freeze_exhaustive)
        add_test(NAME montmul_equiv     COMMAND test_montmul)
    endif()

    # Scalar lazy-reduction model (no SIMD required)
    add_executable(test_lazy_model tests/test_lazy_model.cpp)
    target_link_libraries(test_lazy_model PRIVATE pqc_core)
    add_test(NAME lazy_model COMMAND test_lazy_model)

    # F1-F6 tests
    add_executable(test_ct tests/test_ct.cpp)
    target_link_libraries(test_ct PRIVATE pqc_core)
    add_test(NAME ct COMMAND test_ct)

    add_executable(test_cbd tests/test_cbd.cpp)
    target_link_libraries(test_cbd PRIVATE pqc_core)
    add_test(NAME cbd COMMAND test_cbd)

    add_executable(test_poly_compress tests/test_poly_compress.cpp)
    target_link_libraries(test_poly_compress PRIVATE pqc_core)
    add_test(NAME poly_compress COMMAND test_poly_compress)

    add_executable(test_poly_serialize tests/test_poly_serialize.cpp)
    target_link_libraries(test_poly_serialize PRIVATE pqc_core)
    add_test(NAME poly_serialize COMMAND test_poly_serialize)
endif()

# ---------------------------------------------------------------------------
# Benchmarks
# ---------------------------------------------------------------------------
if(PQC_BUILD_BENCH)
    add_executable(bench_ntt benchmarks/bench_ntt.cpp)
    target_link_libraries(bench_ntt PRIVATE pqc_core)

    add_executable(bench_ntt_simd benchmarks/bench_ntt_simd.cpp)
    target_link_libraries(bench_ntt_simd PRIVATE pqc_core)
    if(PQC_SIMD_FLAGS)
        target_compile_options(bench_ntt_simd PRIVATE ${PQC_SIMD_FLAGS})
    endif()
endif()

# Install
install(TARGETS pqc_core
    ARCHIVE DESTINATION lib
    LIBRARY DESTINATION lib
    RUNTIME DESTINATION bin
)
install(DIRECTORY include/ DESTINATION include)
