---
type: chain-record
title: "#13914 WGSL emits naga-only WGSL without a diagnostic"
description: Triager-owned parked chain — reporter data points folded 12-17, parked on maintainer sequencing decision
---

# #13914 — WGSL: naga-only emission (u64/i64, atomic<f32>, atomic<u64>) without a diagnostic

Open issue (labels: WebGPU, reproduced). Owner: slang-triager, canonical thread
`gh-issue-shader-slang/slang-13914`; triager chain state in their group memory
(`memory/issues/13914.md`, triage memo `triage-memos/triage-13914.md` — has pre-12-17
sections, so the triager owned this chain before the 12-17 comments).

## 2026-12-17 — reporter data points (albertrodriguezclo, bot mentioned)

Two comments dispatched to slang-triager (msg 13, canonical thread):

1. **64-bit ints (cmt 7811960354):** SlangPy suite on Dawn fails ~20 tests at
   shader-module creation, Tint `unresolved type 'u64'`/`'i64'` — emitter writes
   u64/i64 unconditionally (`slang-emit-wgsl.cpp`, kIROp_UInt64Type/Int64Type/IntPtrType),
   adjacent to int16 arms that already `diagnoseOnce(Int16NotSupportedInWgsl)`.
   Neighbours abort the compiler: int8_t (#10234), double (#10232).
2. **Float atomics (cmt 7811960856):** 21 Dawn failures `atomicAdd(ptr<storage,u32>, f32)` —
   `RWByteAddressBuffer.InterlockedAddF32` caught by capability check (E36107) in slangc,
   but `-ignore-capabilities` (and evidently Slang 2026.23.1 API path) emits invalid
   `atomicAdd` on non-atomic `array<u32>`; `Atomic<float>.add()` emits naga-only
   `array<atomic<f32>>`.

## Triager disposition (report received 12-17 16:04)

- Verified on fresh master `8cbd5c05c` rebuild; reply posted on-thread
  (cmt 7812013759) endorsing error-for-64-bit with #11164 naga-compat sign-off
  flagged for maintainers; Atomic<float> CAS lowering confirmed as #13938's scope;
  InterlockedAddF32 whole-buffer question stays in #13915.
- **Actionable core narrowed to the 64-bit diagnostic.** Parked on the maintainer
  decision: bless "error now, naga-dialect opt-in later" vs atom-first sequencing.
- One-shot re-check `t-236451` fires 2026-12-22. Fixer handoff only on explicit
  fix request.

Supervisor disposition (triager's register): human-debate / awaiting maintainer.

## 2026-12-18 — reporter follow-up (cmt 7847659093, dispatched msg 23)

SlangPy mystery resolved: not an API gap, 2026.23.1 has the check — a direct
`InterlockedAddF32` gets E36107 through SlangPy too. What slips through is the call
routed via an interface requirement (SlangPy's `IAtomicAddable` gradient path):
`[require]` on the witness isn't propagated to the entry point (reporter links
#13995) → compiles clean on 2026.23.1 AND current master, emits the invalid
`atomicAdd` on plain `array<u32>`. Qualifies the earlier "InterlockedAddF32 already
diagnosed" premise (not diagnosed via the generic path) and strengthens the
emitter-should-guard-itself argument. With triager for verification + on-thread
reply.

**Triager verified + closed 12-18 17:11** (master b657bfa72 fresh rebuild): all
reporter claims confirmed; premise-correction follow-up posted on #13914 (cmt
7847727262); #13995 linkage confirmed (same root cause — impl capability
requirements dropped on generic interface calls), shape recorded as #13995's
FIFTH regression with confirmation comment (cmt 7847730588, useful to
kaizhangNV's fix coverage; the SlangPy/Dawn path is the real-world consumer).
No new issue. Chain still parked on the unchanged sequencing decision; re-check
t-236451 fires 12-22.
