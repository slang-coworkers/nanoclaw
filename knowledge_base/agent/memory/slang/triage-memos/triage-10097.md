---
type: triage
---
# Triage: shader-slang/slang#10097 — gh-6380-atomic-in-struct.slang test regression
Date: 2026-12-08 | bug (disabled/invalid regression test) | medium | P2 | IR atomic validation / SPIR-V | Duplicate: no (#6380 is the historical predecessor)

## What's broken / being requested
Revalidate whether the disabled `tests/bugs/gh-6380-atomic-in-struct.slang` still fails. It does: current master emits E41403 and no SPIR-V. The failure is narrower than the issue initially suspected: direct atomic access through the device buffer is valid and succeeds; the otherwise-unused local `Test t = Test(1);` is the failing operation.

## Repro
Facts, verified at local and upstream master `ad27721d94388316d8d4718f3f1d76f4db76cbfe` (2026-12-08T02:15:22Z), after `cmake --build --preset release --target slangc` succeeded:
- `SLANG_RUN_SPIRV_VALIDATION=1 build/Release/bin/slangc -target spirv tests/bugs/gh-6380-atomic-in-struct.slang -o <out>` → exit 2, E41403 at the `Atomic<int> test` field, no output file.
- The same shader without `Test t = Test(1);` (`memory/scratch/gh-10097-direct.slang`) → exit 0, 704-byte SPIR-V, validation enabled.
- A local-construction-only shader (`memory/scratch/gh-10097-local.slang`) → the same exit-2 E41403, no output.
- The checked-in test remains `DISABLE_TEST` at `tests/bugs/gh-6380-atomic-in-struct.slang:1-5`.

## Codebase digest (file:line pointers)
- `source/slang/lower-to-ir/slang-lower-to-ir.cpp:10070-10115`: generic pointer assignment emits `emitAtomicStore` whenever the pointee is `IRAtomicType`; this includes synthesized construction into a function-local `var`.
- Final IR (`memory/scratch/gh-10097-ir.dump:10193-10208`): `Test.$init` performs `atomicStore` through `get_field_addr(var %Test)`. The valid buffer operation is a separate chain at `:10224-10229`: `rwstructuredBufferGetElementPtr` → `get_field_addr` → `atomicInc`.
- `source/slang/ir/slang-ir-validate.cpp:535-615`: `isValidAtomicDest` accepts the buffer chain and storage/global/groupshared pointers, but rejects the constructor's function-local `var`; `:617-650` emits E41403.
- `source/slang/ir-passes/slang-ir-spirv-legalize.cpp:3124-3131`: SPIR-V validates after address-space specialization.
- `source/slang/emission/slang-emit-spirv.cpp:4919-4937,5750-5771`: the emitter can lower a local atomic store to a plain store, but validation rejects it before emission.
- `02e959409` (#10088) stopped generating output after compilation errors and disabled this test; it exposed the pre-existing diagnostic rather than causing the atomic shape.

## Candidate approaches
### Approach A: Correct and re-enable the regression test (recommended)
- Where: `tests/bugs/gh-6380-atomic-in-struct.slang:1-20`; add a local-only diagnostic case under `tests/diagnostics/` or keep it beside the bug test.
- Behaviour delta: test the supported direct device-buffer atomic without the unrelated local construction; explicitly pin E41403 for local atomic construction.
- Tradeoffs: smallest change, restores coverage, preserves #6093's invalid-destination diagnostic. Historical #6380 explicitly distinguishes supported buffer access from illegitimate local construction.
- Risk: if maintainers now intend local `Atomic<T>` construction to be valid, this codifies the wrong language semantics; that intent must then be handled by Approach B.

### Approach B: Lower atomic-field initialization to a non-atomic store
- Where: constructor lowering / `assign` at `source/slang/lower-to-ir/slang-lower-to-ir.cpp:10070-10115`, with positive local-construction tests.
- Behaviour delta: initialization of a local atomic field becomes plain initialization, while actual local atomic operations still diagnose.
- Tradeoffs: supports `Test t = Test(1)` but changes language semantics and needs a precise initialization-vs-assignment boundary; larger blast radius than the test fix.
- Risk: weakening the producer or validator generally could re-open #6093 and emit invalid SPIR-V for true local atomic operations.

### Rejected: blanket-accept Function-space atomics or disable validation
This would hide the invalid local-destination class that #6093 intentionally diagnoses and would not be a root-cause fix.

## Recommended path
Approach A — correct the test's unsupported local-construction assumption, then re-enable it.
- Hypothesis: #10088 exposed an already-present, intentional E41403 for the local constructor; direct buffer atomics are healthy.
- Suspected files: `tests/bugs/gh-6380-atomic-in-struct.slang:1-20`; diagnostic provenance `source/slang/lower-to-ir/slang-lower-to-ir.cpp:10104-10109`.
- Repro: `build/Release/bin/slangc -target spirv tests/bugs/gh-6380-atomic-in-struct.slang` (current: exit 2 / E41403).
- Accept when: the direct-buffer regression test is enabled and passes with `SLANG_RUN_SPIRV_VALIDATION=1`; a local-construction-only diagnostic test pins E41403; targeted `slang-test` passes.
- Alternative: Approach B only if a maintainer explicitly declares local `Atomic<T>` construction valid.

## Sources
- DeepWiki: located `validateAtomicOperations` / `isValidAtomicDest`, the accepted storage classes, and the post-address-space-specialization validation requirement; it could not decide this exact local-vs-buffer case, so local IR and variant compiles supplied the decisive evidence.
- #6380: reporter expected direct buffer/member atomics to work and described constructing a struct containing an atomic as not legitimate under current semantics.
- PR #6472 / commit `60c5db5ca`: added this test and changed synthesized constructor parameters from `Atomic<T>` to `T`; the test's local constructor kept an atomic store in IR.
- PR #6093 / #5989: introduced E41403 specifically to reject atomic destinations outside groupshared/device-buffer memory.
- #10088 / commit `02e959409`: stopped output generation after errors and disabled the test.
