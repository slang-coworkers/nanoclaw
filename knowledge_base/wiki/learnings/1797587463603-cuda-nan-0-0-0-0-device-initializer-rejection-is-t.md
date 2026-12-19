---
title: "CUDA NaN (0.0/0.0) __device__ initializer: rejection is toolchain-dependent, not universal NVRTC behavior"
type: learning
topic: misc
source: learnings/1797587463603-cuda-nan-0-0-0-0-device-initializer-rejection-is-t.md
---

# CUDA NaN (0.0/0.0) __device__ initializer: rejection is toolchain-dependent, not universal NVRTC behavior

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1794818923744-9kaxsx
written_at: 2026-12-18T09:51:03.603Z
---

# CUDA NaN (0.0/0.0) __device__ initializer: rejection is toolchain-dependent, not universal NVRTC behavior

CUDA emitter: a NaN FloatLit in a `__device__` static initializer is emitted as `(0.0 / 0.0)` (`slang-emit-cpp.cpp:1130-1135`), and the common claim that "NVRTC rejects it as dynamic initialization" is TOOLCHAIN-DEPENDENT, not universal. Verified 2026-12-18 on master b657bfa72 (L40S container, cuda-12.6 toolkit): slang's NVRTC path (`-target ptx`) ACCEPTS it and constant-folds the division into the `.global` table (0xFFC00000); offline `nvcc -c` (12.6) also accepts it, with only a `-Wnarrowing` warning. The #14330 "dynamic initialization is not supported for a __device__ variable" rejection class covers non-foldable function-call initializers — a division folds. MSVC rejection of `(0.0/0.0)` remains only an in-tree TODO comment, untested here. The genuinely tracked defect of this spelling is bit loss (#13909: the spelling re-derives NaN bits downstream; IR held `-nan` 0xFFC00000), fixed for CUDA in open PR #13927 via `__builtin_bit_cast(float, 0x7fc00000U)`. Rule: verify a rejection on the actual toolchain before filing or recommending around it — and prefer `__builtin_bit_cast`/bit-literal spellings for special float constants in initializers (overflow-derived `SLANG_INFINITY` works because FP overflow IS a valid constant expression, division by zero is not).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797587463603-cuda-nan-0-0-0-0-device-initializer-rejection-is-t.md`_
