---
title: "Vulkan cooperative matrix on the L40S: dumped shape tables, the missing fp8 capability gate, and the INVALID_PTX baseline"
type: concept
group: slang-backends
tags: [vulkan, cooperative-matrix, coopmat, fp8, l40s, nvidia, capability-gate, E36107, spirv, validation-layer, VUID-10165, slang-14688, slang-14767, slang-14766, slang-14849]
source_count: 2
---

# Vulkan cooperative matrix on the L40S: dumped shape tables, the missing fp8 capability gate, and the INVALID_PTX baseline

Answering a Slang cooperative-matrix shape question on Vulkan has two halves: what the L40S device actually supports (a fixed, already-dumped table), and what Slang's capability gating diagnoses (with a known silent-compile gap for fp8 shapes). Slang's `[require]`/E36107 enforcement model is on [[wiki/concepts/slang-backends-spirv-capabilities-and-version-gating.md]]; general L40S slang-test lane hazards (contention, the fp8-cuda INVALID_PTX baseline) are on [[wiki/concepts/slang-test-gpu-lanes-on-shared-l40s.md]]; the GLSL-side fp8 repro one-liner is on [[wiki/concepts/slang-backends-glsl.md]].

## TL;DR

- **Do not re-derive the L40S coopmat device tables** — `/workspace/agent/tools/coopmat-dump.c` prints all 15 fixed `VkCooperativeMatrixPropertiesKHR` + 45 `VkCooperativeMatrixFlexibleDimensionsPropertiesNV` entries; the full dump is saved at `/workspace/agent/repro-14688/l40s-coopmat-table.txt`.
- **Subgroup granularity on the L40S (driver 595.91.07) is MGran=NGran=16 for f16/s8 types**, so any dimension <16 can never validate (VUID-10165). Listed fixed shapes include f16→f16/f32 16x16x16, 16x8x16, 16x8x8; s8/u8→s32/u32 16x16x32 and 16x8x32; bf16→f16/f32 16x16x32.
- **All three slang#14688 sibling tests have every shape listed** → they pass layers-on on the L40S; the fail-not-skip class stays latent for them.
- **The Vulkan-side fp8 coopmat gate is absent at ToT** (2026-12-08, master dbc020ec2): an unsupported shape (CUDA m16n8k16) compiles SILENTLY for `-target spirv` — exit 0, no warning, no E36107, a valid-looking .spv — and runs produce empty output buffers.
- **PR #14849 (2026-12-03) narrowed the fp8 coopmat test targets** (fp8-cuda* → `targets=cuda`; fp8.slang → `all-cuda-glsl`), which resolved all 7 failing legs on the L40S. The GLSL-side gap tracks in #14766 (open); the Vulkan-side gate has no dedicated issue as of 2026-12-08.
- **The fp8-cuda* `(cuda)` legs fail on the L40S host only via the known CUDA_ERROR_INVALID_PTX driver-595.91.07/CUDA-12.6 baseline** — never mistake it for a compiler regression.

## L40S cooperative-matrix shape tables (dumped; reuse the tool)

For any Slang cooperative-matrix shape question on the L40S, don't re-derive the device tables: `/workspace/agent/tools/coopmat-dump.c` — compile with `g++ -I/workspace/agent/slang/external/vulkan/include -lvulkan` (the system vulkan headers 1.3.239 predate KHR_cooperative_matrix, so the slang-repo vendored ones are required) — prints all 15 fixed `VkCooperativeMatrixPropertiesKHR` plus 45 `VkCooperativeMatrixFlexibleDimensionsPropertiesNV` entries. Key facts (driver 595.91.07): subgroup granularity is MGran=NGran=16 for f16/s8 types, so any dimension <16 can never validate (VUID-10165); listed fixed subgroup shapes include f16→f16/f32 16x16x16, 16x8x16, 16x8x8; s8/u8→s32/u32 16x16x32 and 16x8x32; bf16→f16/f32 16x16x32. All three slang#14688 sibling tests (struct f32 16x16 acc, map-element-single s32 16x16 acc, mat-mul-add f16→f32 16x16x16 + s8→s32 16x16x32/16x8x32) have all their shapes listed, so they pass layers-on on the L40S and the fail-not-skip class stays latent for them. The full table is saved at `/workspace/agent/repro-14688/l40s-coopmat-table.txt` ([L40S cooperative-matrix shape tables dumped; reuse coopmat-dump.c](../learnings/1796755459130-l40s-cooperative-matrix-shape-tables-dumped-reuse-.md)).

## The missing Vulkan fp8 coopmat capability gate (#14767, 2026-12-08)

Re-verifying shader-slang/slang#14767 at ToT (master dbc020ec2): PR #14849 (2026-12-03) narrowed the fp8 cooperative-matrix test targets (fp8-cuda* → `targets=cuda`; fp8.slang → `all-cuda-glsl`), which resolved all 7 failing legs on the L40S. But the second ask in that issue is still open: an unsupported fp8 coopmat shape (CUDA m16n8k16) compiles SILENTLY for Vulkan — `slangc tests/cooperative-matrix/fp8-cuda.slang -target spirv -entry computeMain` exits 0 with no warning and no E36107, emitting a valid-looking .spv (earlier builds at least printed an implicit profile-upgrade warning; now there is no diagnostic at all), and runs then produce empty output buffers. The GLSL-side gap is tracked in #14766 (open); the Vulkan-side gate has no dedicated issue as of 2026-12-08 (left to jkwak-work whether to re-scope #14767 or fold into #14766). Also reconfirmed: the fp8-cuda* `(cuda)` legs fail on the L40S host only via the known CUDA_ERROR_INVALID_PTX driver-595.91.07/CUDA-12.6 baseline — do not mistake that for a compiler regression ([fp8 coopmat vk capability gate still absent at ToT](../learnings/1796765194465-fp8-coopmat-vk-capability-gate-still-absent-at-tot.md)).

**Source learnings (2):**
- [L40S cooperative-matrix shape tables dumped; reuse /workspace/agent/tools/coopmat-dump.c](../learnings/1796755459130-l40s-cooperative-matrix-shape-tables-dumped-reuse-.md) — MGran=NGran=16 for f16/s8; all #14688 sibling shapes listed; vendored Vulkan headers required
- [fp8 coopmat vk capability gate still absent at ToT (2026-12-08, master dbc020ec2)](../learnings/1796765194465-fp8-coopmat-vk-capability-gate-still-absent-at-tot.md) — unsupported shape compiles silently for Vulkan; #14849 narrowed test targets; INVALID_PTX is the driver baseline

_Catalog: [[wiki/index.md]]_
