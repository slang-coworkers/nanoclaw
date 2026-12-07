---
type: triage
---

# Triage: shader-slang/slang#14891 — Feat: Full type emission for -reflection-json
Date: 2026-12-06 | feature-request | Severity: low | Priority: P3 | Component: reflection (JSON emission) | Duplicate: no

## What's being requested
`-reflection-json` (and `ProgramLayout::toJson()`) emits struct types with only their base name
(`"name": "Wrapper"` for both `Wrapper<float3x3>` and `Wrapper<uint>`) and resource types with no
name at all. The C++ API has `TypeReflection::getFullName()`. Reporter's build tool reflects an
entry point from JSON and re-generates a wrapper that needs each parameter's exact type.

## Repro (VERIFIED on local build, matches issue exactly)
`slangc i14891.slang -target spirv-asm -o o.spv -reflection-json o.json` with the issue's shader:
- `p_wrapped` → `"kind": "resource", "baseShape": "structuredBuffer", "resultType": {"kind": "struct", "name": "Wrapper", ...}` — no generic args
- `p_sampled` → `"kind": "resource"` with no name anywhere
- `p_data` → `"kind": "struct", "name": "Wrapper"` — indistinguishable from the `float3x3` instance
Confirmed current output: /workspace/agent/scratch/i14891/ (scratch/i14891.slang + o.json).

## Codebase digest (verified @ HEAD, post-#14514 layout)
- `source/slang/slang-reflection-json.cpp` is pure public-API layer (uses `slang::TypeReflection*` handles only).
- `emitReflectionTypeInfoJSON` (:613) — `TypeReflection` path, per-kind switch. Resource case :626-656
  emits kind/baseShape/access + nested `resultType`, **no name**. Struct name comes only via the
  TypeLayout path: `emitReflectionTypeLayoutKindInfoJSON` :978-988 emits `structTypeLayout->getName()`
  → base name only.
- Uniform wrappers that would host a per-object field: `emitReflectionTypeJSON` :1169-1180,
  `emitReflectionTypeLayoutJSON` :1156-1167.
- Full names exist and are public: `slang::TypeReflection::getFullName(ISlangBlob**)` (include/slang.h:2730)
  → `spReflectionType_GetFullName` (source/slang/slang-reflection-api.cpp:981) → `Type::toText`, which
  prints generic args (`GenericAppDeclRef::_toTextOverride`, slang-ast-decl-ref.cpp:928). Works for all
  type shapes (unit tests: unit-test-type-full-name.cpp, unit-test-matrix-type-full-name.cpp).
- Versioning precedent: `"version": "1.1"` field introduced by PR #12310 (Aug 2026, scope objects);
  absence ⇒ implicit "1.0" (slang-reflection-json.cpp:1491-1492). An additive field ⇒ "1.2".
- Dedup interplay: `ReflectionTracker` (#13190) dedups repeated pointee layouts by `TypeReflection*`
  and repeats emit only the type name — the repeat-emission site must also emit `fullName` so
  deduped repeats stay self-describing (and the self-recursion guard must survive).
- Tests: `//TEST:REFLECTION` drives slang-reflection-test (NOT slangc); golden `.expected` files under
  tests/reflection/ pin current shape (e.g. structured-buffer.slang.expected: `"kind": "resource"` no
  name, `"kind": "struct", "name": "S"`). tests/reflection/scope/ (from #12310) is the model for a new test.
- Docs: no JSON schema; docs/user-guide/09-reflection.md "JSON Reflection Output" (~:1678, versioning
  semantics :1734) would need a `fullName` mention.

## Candidate approaches
### A: Uniform per-object `fullName` field (RECOMMENDED)
- Where: emit once in `emitReflectionTypeJSON`/`emitReflectionTypeLayoutJSON` wrappers (or top of
  `emitReflectionTypeInfoJSON`), value from `type->getFullName()` / `typeLayout->getType()->getFullName()`.
  Keep the existing struct base `name` untouched (backwards compat). Bump version → "1.2".
- Behaviour delta: every type object gains `"fullName": "RWStructuredBuffer<Wrapper<matrix<float,3,3>>>"` /
  `"Wrapper<uint>"` / `"vector<float,3>"`; resource types become nameable for the first time.
- Tradeoffs: field also appears on scalar/vector/matrix where structure is already explicit (mild
  verbosity, but consumers can rely on the field being universally present). Golden .expected files
  regenerate.
- Risk: low — additive; one dedup repeat-site to cover; golden-test churn is mechanical.

### B: `fullName` only on struct + resource kinds
- Where: struct case :978-988 and resource case :626.
- Tradeoffs: two special cases instead of one uniform rule; consumers can't rely on field presence.
- Risk: medium — inconsistent surface invites follow-up issues. Ruled out for non-uniformity.

### C: No JSON change; consumers use the C++ API getFullName
- Rejected: JSON is the serialization/persistence surface precisely for tooling; the reporter's tool
  consumes the CLI JSON, not the C API.

## Recommended path (pending maintainer sign-off)
Approach A. Open design points for the maintainer:
1. `fullName` on ALL type kinds (uniform) vs only struct+resource (targeted)?
2. Version bump 1.1 → 1.2?
3. Should deduped repeat types (PR #13190 path) also emit `fullName`?
Acceptance criteria: issue's shader reflects with `"fullName": "Wrapper<uint>"` and
`"fullName": "RWStructuredBuffer<Wrapper<matrix<float,3,3>>>"`; existing fields byte-identical; a
//TEST:REFLECTION golden/FileCheck test under tests/reflection/ pins it; version field updated.

## Why PARKED (not handed to fixer)
Feature request from an external reporter (author assoc NONE), no maintainer endorsement yet.
Repo doctrine on this exact surface: output-shape changes go through maintainer design-first
(#12307 $Globals gap → parked design proposal (triage-11135 memo) → maintainer-directed #12310,
merged with a version field). Shared-wiki concept page (slang-language-reflection-api.md) states
"Output-shape changes → maintainer PARK". Hand to slang-fixer on a maintainer's sign-off.

## Sources
- Local code reading (subagent digest, spot-verified: :613/:626/:978/:1156/:1169, api.cpp:981, slang.h:2730, version :1492)
- Live repro on local build (scratch/i14891)
- /workspace/shared/wiki/concepts/slang-language-reflection-api.md (output-shape PARK doctrine, #13190 dedup)
- memory/issues/triage-11135-json-reflection-global-scope.md (#12307→#12310 history)
- git log slang-reflection-json.cpp: 56f423ff1 = #12310 (scope + version 1.1); 31d233607 = #14514 reorg
- Duplicate search: none (reflection-json fullName / full type name queries)
