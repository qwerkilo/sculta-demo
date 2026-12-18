#pragma once
// MSVC compatibility shim for ericflo/webgpu-virtual-mesh tools/vgm-builder.
//
// Upstream builds with `g++ -O3 -std=c++20 -fopenmp` (package.json
// "build:compiler"). On Windows there is no g++, and MSVC rejects two things:
//
//   1. `__builtin_clz` - one call site (cluster_dag.hpp, VMZ8 UV predictor).
//   2. OpenMP `for` loops whose index is `size_t`/`uint32_t` - MSVC's OpenMP 2.0
//      front end requires a signed loop variable (C3016). GCC accepts both.
//
// So the Windows build force-includes this header (/FI) and drops -fopenmp:
// the #pragma omp lines become no-ops and the builder runs single-threaded.
// That costs wall-clock time only - the .vgm bytes are unaffected.
#include <cstdint>
#include <intrin.h>

static inline unsigned int vgm_msvc_clz(unsigned int x) {
    if (x == 0u) return 32u;
    unsigned long idx = 0;
    _BitScanReverse(&idx, x);
    return 31u - static_cast<unsigned int>(idx);
}

#define __builtin_clz(x) vgm_msvc_clz(static_cast<unsigned int>(x))
