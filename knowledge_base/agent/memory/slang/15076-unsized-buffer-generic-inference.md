---
type: chain
title: "slang#15076 — generic inference fails for sized-to-unsized structured-buffer args"
description: Triaged+parked frontend bug; TryUnifyTypes never consults implicit-conversion ctors so the StructuredBuffer→__UnsizedStructuredBuffer bridge can't seed T; fix = ctor-driven unification hint in TryUnifyTypes (Approach A) or a targeted pair hint (Approach B). Awaiting maintainer fix request.
tags: [slang, generics, inference, triaged, parked, unsized-buffers]
---

# slang#15076 — `first(input)` fails E30439 when `first<T>(__UnsizedStructuredBuffer<T>)`

**State (2026-12-12):** TRIAGED + PARKED. No fix request yet — event-driven (a maintainer
`bot-fix` label or `@nv-slang-bot fix` comment arrives as a webhook). On fix request: send to the
live slang-triager session on `gh-issue-shader-slang/slang-15076` — "send the `[Triage handoff]` now."

## Facts (triager-verified, reproduced on master `2fe4b3bdc` with rebuilt slangc; Main verified the GitHub artifacts)

- bug / medium / frontend (generic inference / semantic checking) / P2. Filed by pdeayton-nv
  (NV-internal; self-assigned — not a stand-down). NOT a duplicate. Triager applied `reproduced`
  label + Issue Type `Bug` (both previously blank, no human triage had touched it).
- Symptom: `StructuredBuffer<uint>` passed to `__UnsizedStructuredBuffer<T>` param →
  `error[E30439]: generic parameter could not be inferred` naming `T`; `first<uint>(input)`
  compiles clean, so the sized→unsized coercion exists but unification can't see through it.
- Root cause (triager): the only sized→unsized bridge is the unsized type's user-defined
  implicit-conversion ctor `__intrinsic_op(kIROp_SizedBufferToUnsizedBuffer)
  __implicit_conversion(kConversionCost_GenericParamUpcast) __init(StructuredBuffer<T,L> buffer)`
  (hlsl.meta.slang:6701-6705) — NOT a subtype witness (no inheritance edge: the unsized sibling
  deliberately drops `: IArray<T>`, the `$(unsized ? "" : " : IArray<T>")` splice at :6695).
  `TryUnifyTypesByStructuralMatch` (slang-check-constraint.cpp:3922) only walks declared
  inheritance facets → false → T unsolved. Implicit conversions are never consulted during
  unification — TODO already flagged at slang-check-overload.cpp:3026-3036. Machinery landed in
  e3e5e4a15 (#14630, 2026-11-20); not a regression.
- **Recommended fix (Approach A, ~80-150 lines):** in `TryUnifyTypes`
  (slang-check-constraint.cpp:~4680), as a last-resort before `return false`, unify the argument
  type against the parameter type's `__implicit_conversion` ctors' parameter types —
  hint-semantics like the vector/scalar (:4579-4618) and uniform-group (:4620-4631) hints;
  post-inference coercion still validates. Fixes the whole class (StructuredBuffer,
  __UnsizedByteAddressBuffer, future bridges) with the declared conversion as single source of
  truth. Fallback (Approach B, ~40-60 lines): targeted `HLSLUnsizedStructuredBufferType` pair
  hint. Approach C (inheritance edge) ruled out — reintroduces the `IArray<T>` shape the design
  excludes.
- Acceptance: repro infers `T = uint`; `first<uint>(input)` still compiles; existing
  unsized-buffers + generics suites pass; new regression test
  `tests/language-feature/unsized-buffers/generic-inference.slang` (+ ByteAddressBuffer variant).
- Triage comment 7640032988 posted by nv-slang-bot (2026-12-12, verified via API); 👀 reaction
  posted. Live triager session: the one dispatched on the canonical thread at webhook arrival.

## Sources

- [Triage memo](triage-memos/triage-15076.md) (full codebase digest + code trace)
- Issue: https://github.com/shader-slang/slang/issues/15076
