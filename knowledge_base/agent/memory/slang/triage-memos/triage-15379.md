---
type: triage
---
# Triage: shader-slang/slang#15379 — findFieldIndexByName SIGSEGV on struct-with-base (e.g. TextureFootprint2D)
Date: 2026-12-24 | Category: bug | Severity: high | Priority: P2 | Component: frontend (reflection API)

## What's broken
`slang::TypeLayoutReflection::findFieldIndexByName` SIGSEGVs on any struct type layout
that has an inherited base field (`$base`), for every queried name (hit or miss).
Triggered by built-in `TextureFootprint2D` (inherits a struct) — no user inheritance needed.
Public API crash; no GPU involved. `ProgramLayout::findVarByNameInType` is safe (AST lookup).

## Repro (verified on local master, rebuilt 2026-12-24 at 1b2fae8b)
Reporter's repro.cpp (link in issue) linked against build/Release/lib/libslang-compiler.so:
- control: lists field 0: `$base`, field 1: `_isSingleLevel`, exits 0
- `findFieldIndexByName("_isSingleLevel")` → SIGSEGV (exit 139)
- `findFieldIndexByName("nosuch")` → SIGSEGV (exit 139)
Matches reporter exactly (their tarballs v2026.23.1 / v2026.24.2). Regression status:
unconfirmed — no evidence it ever worked since matchName landed in #9483; do NOT label regression.

## Codebase digest (file:line, verified on current checkout)
- Crash site: `source/slang/slang-reflection-api.cpp:1518` — `matchName(field->getVariable(), name)`; no null guard.
- matchName: same file :1458-1498; deref at :1480 `getReflectionName(varDecl)`.
- getReflectionName: `source/slang/semantic-checking/slang-check-shader.cpp:3085-3091` — derefs varDecl unconditionally.
- Null source: `source/slang/layout-and-binding/slang-type-layout.h:875-878` — `getVariable() { return varDecl.as<VarDeclBase>().getDecl(); }` → nullptr when varDecl holds an InheritanceDecl.
- $base field producer (INTENTIONAL shape): `source/slang/layout-and-binding/slang-type-layout.cpp:5971-5979` (`_createTypeLayout` StructDecl arm, "Add all base fields first") stores the InheritanceDecl as the field's varDecl.
- $base-aware precedent: `slang-reflection-api.cpp:3253-3257` (`spReflectionVariable_GetName`: `if (as<InheritanceDecl>(var)) return "$base";`) and `spReflectionVariable_GetType` — the C API deliberately names/types the synthetic field.
- matchName has exactly ONE caller (:1518). `spReflection_FindVarByNameInType` (:1117-1144) uses semantic AST lookup → safe. JSON reflection goes through guarded public `getName()` → safe.

## Input-shape audit (why fix at the consumer, not the producer)
The VarLayout-with-InheritanceDecl shape is canonical and intentionally produced
(type-layout.cpp:5979) and intentionally consumed by spReflectionVariable_GetName/GetType.
So this is genuinely valid input at matchName; the fix belongs at
findFieldIndexByName/matchName, not in changing the layout shape.

## Candidate approaches
### Approach A: make matchName/lookup $base-aware (RECOMMENDED)
- Where: `slang-reflection-api.cpp:1518` (and matchName :1458-1498)
- Delta: iterate fields comparing each field's *public reflected name* — for a field whose
  getVariable() is null, treat the name as "$base" (mirroring spReflectionVariable_GetName),
  or skip; cleanest: change the call to pass the raw Decl (`field->varDecl`) into a matchName
  overload taking Decl*, where `as<InheritanceDecl>` matches lastPart=="$base" and the
  qualifier parent-walk still works (InheritanceDecl's parent is the struct).
- Tradeoffs: none of substance; keeps one source of truth for the "$base" spelling —
  consider extracting the shared `getReflectionName`-vs-"$base" logic into one helper used by
  both spReflectionVariable_GetName and the lookup, per the one-source-of-truth rule.
- Risk: low. Small diff (~10-20 lines, one file).
### Approach B: null-skip only (reporter's minimal suggestion)
- Where: `slang-reflection-api.cpp:1518`
- Delta: `auto v = field->getVariable(); if (v && matchName(v, name)) return f;` — or skip null.
- Tradeoffs: `findFieldIndexByName("$base")` returns -1 while `getFieldByIndex(0)->getName()`
  returns "$base" — an internal inconsistency between the two lookup paths of the same API.
- Risk: low, but leaves a semantic wart; A is barely bigger.
### Approach C: recursive look-through (find inherited member names in the base layout)
- Where: same loop, recursing into the $base field's type layout for misses.
- Delta: `findFieldIndexByName("x")` on `struct S : B { float y; }` would return 0 ($base index).
- Tradeoffs: behavior expansion beyond the crash; policy question (return $base's index?
  flatten offsets?) no one has asked for; mirror of findVarByNameInType semantics is debatable.
- Risk: medium (API contract change). NOT part of the fix; note as possible follow-up for
  maintainer direction. Scope to the demonstrated behavior (crash).

## Recommended path
Mechanism (verified by repro on rebuilt master + code read): findFieldIndexByName passes the
$base field's VarLayout to matchName; VarLayout::getVariable() nulls on InheritanceDecl;
matchName → getReflectionName derefs null. The $base layout shape is intentional, so fix at
the lookup: Approach A — $base-aware name comparison in findFieldIndexByName/matchName.
Size: ~10-20 lines in source/slang/slang-reflection-api.cpp (single file). Not stack-worthy.
Acceptance: repro returns 1 for "_isSingleLevel", -1 for "nosuch", and -1-or-0 for "$base"
per chosen A variant (recommend 0 = consistent with getName), no crash for user-struct
inheritance cases incl. ConstantBuffer<S>/StructuredBuffer<S> element layouts. A regression
test should cover findFieldIndexByName on a struct-with-base layout (tests/ reflection area
or a unit test under tools/slang-unit-test).

## Sources
- Issue #15379 (reporter's analysis confirmed correct at every cited line).
- DeepWiki: confirms only spReflectionVariable_GetName/GetType special-case $base; no
  documented public contract for name lookup on inherited fields.
- Related: #9483 (introduced matchName), #12463 (different crash, struct-base entry param,
  fixed by #14490), #9438. Not duplicates.
- Shared learnings: closest prior art is the #13348 ICE (InheritanceDecl flowing into
  VarDecl-only consumers) — same failure class, different site.
