---
type: chain
title: slang#13634 — WGSL ByteAddressBuffer Load<half> fails with E56103
description: "TERMINAL 10-21: reporter's own PR #13647 merged, issue closed. Root cause: BAB legalizer + lowerBitCast route half through UInt16, which the WGSL emitter rejects (E56103, no source loc). Only open item: operator decision on filing gaps 2/3 (unfiled, asked once 10-15, never re-ask)."
tags: [slang, wgsl, half, byte-address-buffer, e56103, terminal]
---

# slang#13634 — WGSL BAB `Load<half>` → E56103 (TERMINAL)

**Root cause (triager-verified, Main spot-checked).** WGSL sets `lowerBasicTypeOps` +
`useBitCastFromUInt` (slang-emit.cpp:2268-2275). In `emitSimpleLoad`
(slang-ir-byte-address-legalize.cpp:817) the `size < 4` branch builds a u16 intermediate —
`emitCast(getUInt16Type())` → `emitBitCast(half)` — and the WGSL emitter rejects
`kIROp_UInt16Type` via `diagnoseOnce(Int16NotSupportedInWgsl)` (slang-emit-wgsl.cpp:556-559,
also :1082-1087) with no source loc. Second producer: `lowerBitCast` `readObject` maps Half →
UInt16 (slang-ir-lower-bit-cast.cpp:172-179); its same-size fast path (:280) is
`isDirectSpirv`-only, so `bit_cast<half2>(uint)` failed on WGSL too. Recommended fix was
Approach A: native `vec2<f16>`↔`u32` bitcasts in both producers, no u16 on WGSL.

**Outcome.** Reporter albertrodriguezclo fixed it himself in **PR #13647** (adds
`loadHalfFrom32BitWords` BAB option for WGSL; stores deliberately left out). Our fixer stood
down pre-push, never pushed a branch (patch archive `patches/fix-13634.patch`); the only bot
post on the issue was triage cmt 6193510990. **#13647 MERGED 10-21 21:37Z; #13634 closed as
completed.** Post-merge check at master `ffbd1771e5`: both gap producers still present — gap 2
`slang-ir-lower-bit-cast.cpp:211-217` (`readObject` maps Half→UInt16), gap 3
`slang-ir-any-value-marshalling.cpp:422-433` and `:970-1002` — because #13647 kept only the
`vec2`/`vec4<f16>` bitcasts native (`isWGSLHalfVectorBitCast`).

**Unfiled follow-ups — operator call (asked once 10-15, never re-ask; do not re-arm):**
- Gap 1 (defensive nit, moot post-merge): the PR's `emitHalfLoadFrom32BitWord` returned
  element 0 of `bitcast<vec2<f16>>(word >> shift)` without an `& 0xFFFF` mask; under WGSL
  finite-math an Inf/NaN neighbour is spec-indeterminate. GPU re-run on the L40S (Dawn
  node webgpu@0.6.2, Vulkan backend + f16 toggle; 336 cases × 7 targets × 8 neighbours incl.
  ±Inf/qNaN/sNaN) showed NO observable difference — downgraded to defensive nit.
- Gap 2 (separate issue): `bit_cast` to/from a struct with half fields → E56103 on master.
- Gap 3 (separate issue): any-value marshalling of a half-field conformer
  (`StructuredBuffer<IFoo>`) → E56103.
Repros live in the triager's `repro-13634/`. Related: #13661 (Store half of this bug, own
chain — see [13661-wgsl-bab-store-half-atomic-view.md](13661-wgsl-bab-store-half-atomic-view.md));
#13807 (Dawn's pinned build hard-disables ShaderF16 on NVIDIA, so slang-rhi never reports
Half and every `-wgpu -render-feature half` test row is silently ignored, CI's T4 included).

**Routing lesson (durable).** A mid-chain relay with `thread_id` but no pin landed in a
sibling triager session, and the first pin-corrected send still lost to the auto-stamped
`in_reply_to`; the re-send with `in_reply_to=<my webhook row>` plus the pin landed in the
owning session. Detail:
[feedback_in_reply_to_beats_target_session_id_pin](../imported/feedback_in_reply_to_beats_target_session_id_pin.md).
