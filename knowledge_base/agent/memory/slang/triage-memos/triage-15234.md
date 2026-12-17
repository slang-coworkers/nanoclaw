---
type: triage
title: "Triage: shader-slang/slang#15234 — countof miscounted when a generic argument list has an expansion after another argument"
description: Root cause, approaches, and recommended fix for the countof mixed-pack miscount (ConcreteIntValPack eager fold).
---

# Triage: shader-slang/slang#15234 — countof of a value pack miscounted when an expansion follows another argument

Date: 2026-12-16 | Category: bug | Severity: medium | Priority: P2 | Component: frontend (AST Val fold)
Reporter: csyonghe (MEMBER). Labels: `bug` (pre-set) + `reproduced` (us, verified on master). Issue Type: `Bug` (us, was blank).
Duplicate: no. Related family, not dupes: #14297 (same bug class, IR side, fixed by PR #14313/#14314); #14318 (pack queries on mixed tuples, open); #14296, #14320; #15233 (same reporter, same day — struct-type identity across expansion vs written-out spellings, different root cause); #15037 (in-progress work that explicitly leaves this case alone).

## What's broken

`countof` of a variadic value parameter substituted with a mixed pack — written-out arg followed by an expansion, e.g. `Dims<A, expand (each B) + 1>` — is miscounted as the *stored operand count* of the pack literal (2) instead of the *expanded cardinality* (1 + countof(B) = 3). The specialized struct is emitted with `int data[3]` (call-site path is correct), but the field access inside the generic body has type `int[2]` → invalid SPIR-V (OpAccessChain type mismatch), wrong code on targets that don't spell field-access types (HLSL happens to be correct only by accident of the mismatch being between two `int[N]` spellings that pass through).

## Repro (verified on fresh master build 6f7b313fa, Linux Release, 2026-12-16)

`/workspace/agent/repro-15234/repro.slang` = issue's reproducer. Command:
```
SLANG_RUN_SPIRV_VALIDATION=1 build/Release/bin/slangc repro.slang -target spirv -entry computeMain -stage compute -o repro.spv
```
→ `error: line 70: OpAccessChain result type <id> '38[%_arr_int_int_2]' does not match ... '15[%_arr_int_int_3]'` + E99999, exit 2. Identical to the report.

## Codebase digest (file:line)

- `source/slang/ast/slang-ast-val.cpp:2948-2951` — **the bug**: `CountOfIntVal::tryFoldOrNull`, `ConcreteIntValPack` branch returns `valPack->getCount()` (stored operand count) with **no abstractness check**.
- `source/slang/ast/slang-ast-val.cpp:2928-2943` — sibling `ConcreteTypePack` branch of the same function **does** guard: refuses to fold while any element `isAbstractTypePack`. The asymmetry is the tell.
- `source/slang/ast/slang-ast-val.cpp:3395-3411` — `isAbstractValuePack(Val*)` already exists and classifies `ExpandIntValPack`, `TrimFirst/LastIntValPack`, `ShapeTransformIntValPack`, and `DeclRefIntVal` of a `GenericValuePackParamDecl` as abstract. It is simply not consulted by the `ConcreteIntValPack` fold.
- `source/slang/semantic-checking/slang-check-expr.cpp:3172-3224` — `tryConstantFoldExpr`: PackExpr folds each written arg to one element (:3172-3185); the `expand (each B) + 1` arg folds to a single `ExpandIntValPack` element (:3206-3224). So `D`'s substitution inside `prepend`'s body is `ConcreteIntValPack[ A, ExpandIntValPack(each B + 1) ]` — 2 stored elements. This shape is the **designed** representation (an unexpanded term cannot be flattened while `B` is still generic).
- `source/slang/ast/slang-ast-val.cpp:2962-2976` — `CountOfIntVal::_substituteImplOverride` → `tryFold`: the field type `int[countof(D)]` folds to `int[2]` **at check time** inside the generic body. Dump evidence: the first `### LOWER-TO-IR` block already contains `let %212 : Ptr(Array(Int, 2)) = get_field_addr(%result, %data)` while the struct field is `Array(Int, countOf(%D))`; no IR pass ever repairs the 2 (`/workspace/agent/repro-15234/all-passes.txt`).
- `source/slang/ast/slang-ast-val.cpp:3067-3091, 3318-3360` — why the call site is RIGHT: `ConcreteIntValPack::_substituteImplOverride` splices nested packs and `ExpandIntValPack::_substituteImplOverride` expands the now-concrete captured pack `B=(1,2)` → `makeValuePack(7,2,3)` → struct `Array(Int,3)`. Two paths, one guarded-by-concreteness, one not.
- `source/slang/ir-passes/slang-ir-specialize.cpp:1115-1178` — `maybeSpecializeCountOf` (the #14297 fix) already bails correctly while any element is abstract (:1163-1169). The loop bound `countof(B)+1` stays symbolic in IR and folds correctly to 3 — proof the symbolic path works end to end.
- DeepWiki confirms the intended invariant: fold `countof` only when the pack's **total cardinality** is known, not merely because the outer node has a finite operand count.

## Candidate approaches

### Approach A: guard the eager fold in CountOfIntVal::tryFoldOrNull (RECOMMENDED)
- Where: `source/slang/ast/slang-ast-val.cpp:2948-2951` — mirror the `ConcreteTypePack` guard (:2928-2943): iterate `valPack` elements, skip folding (return nullptr → `tryFold` keeps a symbolic `CountOfIntVal`) while any element `isAbstractValuePack`.
- Behaviour delta: `countof` of a mixed pack stays symbolic inside generic bodies, lowers to IR `countOf(makeValuePack(A, expand ...))`, and folds to the true count at specialization — exactly the path the loop bound already takes (works today).
- Tradeoffs: none identified; makes the IntVal fold obey the invariant its TypePack sibling and the IR specialization pass already enforce.
- Risk: low. Input-shape audit: the `ConcreteIntValPack` containing an `ExpandIntValPack` element is canonical, intentionally allowed (it is how an unexpanded term must be represented while captures are generic) — so this is the right layer, not a consumer-side patch. Deciding experiment: apply guard, rebuild, rerun repro — `result.data` must be `int[3]` in LOWER-TO-IR and SPIR-V validation must pass.
- Size: ~10-15 lines + regression test. Single PR, no stack.

### Approach B: change the pack-arg fold producer (rejected)
- Where: `slang-check-expr.cpp:3172-3224` — stop wrapping `ExpandIntValPack` inside `ConcreteIntValPack` at check time.
- Rejected because the stored shape IS the designed representation; every substitution/flatten consumer already handles it, and re-shaping it would touch all of them for no invariant gain.

### Approach C: IR-side repair pass (rejected)
- Rejected: the wrong `2` is baked at check time into the checked AST type and survives to LOWER-TO-IR unchanged; no IR pass can recover the intended count. Same producer-over-repair-pass lesson as #14872 (memory: producer-over-repair-pass).

## Recommended path

**Approach A.** Mechanism: `CountOfIntVal::tryFoldOrNull`'s `ConcreteIntValPack` branch (slang-ast-val.cpp:2948-2951) folds `countof` to the stored operand count of a pack whose element is an unexpanded `ExpandIntValPack` — verified by `-dump-ir` (literal `Array(Int,2)` present in the first LOWER-TO-IR block, `/workspace/agent/repro-15234/all-passes.txt`) plus first-hand source read of the unguarded branch and its guarded TypePack sibling. That the guard yields a correct fold-to-3 is the (high-confidence) hypothesis; deciding experiment = rebuild with guard + rerun repro.

- Suspected files: `source/slang/ast/slang-ast-val.cpp:2948-2951` (fix); test next to `tests/language-feature/generics/variadic-value-pack-compute.slang` / `variadic-value-pack-forward-multiple.slang:12-15` (which already spells `Dims<A, expand (each B)+1>` but never folds countof inside the generic body).
- Repro command: `SLANG_RUN_SPIRV_VALIDATION=1 build/Release/bin/slangc repro.slang -target spirv -entry computeMain -stage compute -o repro.spv` (must exit 0 with valid SPIR-V; `result.data` type `int[3]`).
- Acceptance criteria: repro compiles+validates for SPIR-V and compiles for HLSL/GLSL; `tests/language-feature/generics/variadic-value-pack-*` and `tests/language-feature/tuple/` suites pass; new regression test added covering `countof` over a mixed (concrete + expand) pack inside a generic body.
- Follow-up scope to flag in the issue (NOT this fix): sibling eager-fold sites with the same pattern — `ASTBuilder::getFirstElement/getLastElement/getTrimFirstPack/getTrimLastPack(Val*)` (slang-ast-builder.cpp:1315-1375) and their `Type*` variants (:1128-1206) treat `Concrete(Int)TypePack` as fully concrete; e.g. `getLastElement` on a mixed pack returns the `ExpandIntValPack` itself instead of the last expanded element. DeepWiki independently flagged these. Related open issues: #14318, #14296, #14320.

## Sources

- Local dump: `/workspace/agent/repro-15234/all-passes.txt` (LOWER-TO-IR block, `get_field_addr : Ptr(Array(Int,2))`).
- Subagent code-reads (front end + IR), cross-checked first-hand at the cited lines.
- DeepWiki Q&A x2 (2026-12-16): countof invariant for mixed packs; confirmed the ConcreteIntValPack fold gap + sibling builder sites.
- Shared wiki: `/workspace/shared/wiki/concepts/slang-language-variadic-packs-expand-and-each.md` (#14297 prior art, IR-side bail-out lists).
- Related issues: #14297, #14318, #14296, #14320, #15233, #15037.
