---
type: triage
title: "Triage: shader-slang/slang#15078 — Float-index reads rejected for unsized structured buffers"
description: Unsized buffer types lack an int-typed subscript candidate, so float indices hit the __BuiltinIntegerType generic constraint with E38029.
tags: [unsized-buffer, subscript, overload-resolution, core-module]
---

# Triage: shader-slang/slang#15078 — Float-index reads are rejected for unsized structured buffers
Date: 2026-12-12 | Category: bug | Severity: medium | Priority: P2 | Component: frontend (core module + overload resolution) | Duplicate: no (siblings #15076/#15077/#15079 cover other aspects of the unsized rollout)

## What's broken / being requested
`__UnsizedStructuredBuffer<uint>` / `__UnsizedRWStructuredBuffer<uint>` reject a `float` subscript index with
`error[E38029]: type argument 'float' does not conform to the required interface '__BuiltinIntegerType'`, while the
sized `StructuredBuffer` / `RWStructuredBuffer` accept the same code (coerce index to `int`, warning E30081).

## Repro
```slang
__UnsizedStructuredBuffer<uint> input;
__UnsizedRWStructuredBuffer<uint> output;
[shader("compute")] [numthreads(1,1,1)]
void main(uint3 tid : SV_DispatchThreadID)
{
    float index = float(tid.x);
    output[0] = input[index] + output[index];
}
```
`slangc repro.slang -target hlsl -entry main` → 2× E38029 (verified on freshly rebuilt master, Release slangc,
2026-12-12; sized variant exits 0 with only E30081 warnings). Scratch: /workspace/agent/scratch/i15078/.

## Codebase digest (file:line pointers)
- Declarations are generated in ONE loop per family, sized+unsized: read-only `source/slang/hlsl.meta.slang:6689-6765`
  (`for (bool unsized : {false, true})`; splice `struct $(unsized ? "__UnsizedStructuredBuffer" : "StructuredBuffer")$(unsized ? "" : " : IArray<T>")`
  at :6695 — sized conforms to `IArray<T>`, unsized deliberately does NOT, because `IArray` requires `getCount()` which an
  unsized buffer cannot implement; DeepWiki confirms this conformance drop is documented design).
- Mutable family: table `kMutableStructuredBufferCases` :7980-7985, struct splice :8007 (sized `: IRWArray<T>`, unsized bare).
- Shared subscript for BOTH variants, read loop :6757-6764 and mutable loop :8088-8099:
  `__generic<TIndex : __BuiltinIntegerType> __subscript(TIndex index) -> T { get; }` (mutable: `{ ref; }`).
- Why sized accepts float: member lookup finds TWO candidates — the intrinsic `TIndex`-generic subscript AND the
  inherited `IArray.__subscript(int)` requirement (core.meta.slang:1040-1043; IRWArray get;set at :1086). float→int is
  an allowed implicit coercion, so the int-param candidate wins (warning E30081).
- Why unsized rejects float: no conformance → the generic subscript is the ONLY candidate;
  `TIndex = float` inferred; `trySolveGenericArguments`/witness check fails; E38029
  (`type-argument-does-not-conform-to-interface`, slang-diagnostics.lua:4987) emitted from
  slang-check-overload.cpp:1323-1326 and CompleteOverloadCandidate :1615-1628.
- Checking path: `visitIndexExpr` (slang-check-expr.cpp:3649) routes ONLY ArrayExpressionType/Vector/Matrix to
  `CheckSimpleSubscriptExpr` (:3506, float-coercing `getMatchingIntType`+`coerce` at :3532-3533); buffer DeclRefTypes
  take the default member-lookup path :3750-3791. No magic-type special list for buffers.
- Introduced by #14630 (commit e3e5e4a15, "Add provisional sized and unsized buffer types", 2026-11-20) — bug is
  as-old-as-the-feature, NOT a regression.

## Candidate approaches
### Approach A: add a plain `__subscript(int index)` overload to the unsized structs (recommended)
- Where: hlsl.meta.slang read loop (inside :6690 loop, next to :6757) and mutable loop (inside :7986 loop, next to :8088).
- Behaviour delta: lookup for an unsized buffer gains an int-param candidate; float/short/etc. indices coerce to int
  with E30081, exactly mirroring sized-buffer behavior. Use `{ ref; }` accessor on the RW variant so float-index
  WRITES also work (avoids the sized-RW wart below).
- Tradeoffs: minimal, local to core-module definitions; matches how the sized types already get their int candidate.
  Risk: two declared subscript overloads on a magic struct is a slightly novel shape (sized types get the int
  candidate via interface requirement, not a second declared subscript) — verify the checker's member-lookup
  collects both; fallback is a single non-generic `__subscript(int index)`.
- Size: ~20-30 lines + regression tests. One PR.
### Approach B: checker-side coercion for buffer subscript indices in visitIndexExpr
- Where: slang-check-expr.cpp:3749ff.
- Behaviour delta: coerce index before member lookup for buffer-ish magic types, like CheckSimpleSubscriptExpr does.
- Tradeoffs: hardcodes a front-end special case in the checker; the sized types already prove ordinary overload
  resolution works when the candidate set is right. Wrong layer per repo methodology. Risk: blast radius across all
  resource types. Rejected.
### Approach C: restore IArray<T>/IRWArray<T> conformance on unsized types
- Impossible without inventing `getCount()` (no length by definition); the conformance drop is documented, deliberate
  design (DeepWiki). Rejected.

## Recommended path
Approach A. Acceptance criteria:
- The repro compiles with `-target hlsl` (and other targets) with only E30081 warnings, identical to the sized variant.
- `int` / `uint` / 64-bit integer indices on unsized buffers still resolve exactly (no new ambiguity errors).
- `__UnsizedRWStructuredBuffer` float-index WRITE works (ref accessor).
- New regression test under `tests/` (e.g. tests/language-feature/buffer/ or near existing unsized-buffer tests from #14630).
Adjacent observation (out of scope, do NOT fix here): sized `RWStructuredBuffer<float> b; b[f] = ...` picks the
getter-only `IArray` requirement for a float index and fails "left of '=' is not an l-value" — same multi-candidate
lookup misbehaving on the sized RW path; worth a separate issue if not already known.

## Sources
- Local: hlsl.meta.slang:6689-6765, :7980-8099; core.meta.slang:1034-1044, :1083-1091; slang-check-expr.cpp:3506, :3532-3533, :3649, :3750-3791; slang-check-overload.cpp:1323-1326, :1615-1628; slang-diagnostics.lua:4987-4992.
- Empirical: rebuilt Release slangc, repro + sized control, 2026-12-12.
- DeepWiki: unsized types intentionally omit getCount/IArray+IRWArray conformance; indexing itself is in-scope design.
- Recall priors: /workspace/shared/wiki/learnings/1784276750681-widening-a-slang-interface-subscript-requirement-t.md (#11990), .../1783415716330-...md (#11967).
- Related not-dupes: #15076 (sized→unsized generic inference), #15077 (descriptor-heap load), #15079 (specialization at -O0), #14630 (introducing PR).
