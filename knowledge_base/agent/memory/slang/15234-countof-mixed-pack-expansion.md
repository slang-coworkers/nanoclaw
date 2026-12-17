---
type: issue-chain
title: "slang#15234 — countof miscounted on mixed concrete+expand value pack"
description: Triage chain for shader-slang/slang#15234; root cause verified, parked awaiting maintainer fix request
---

# slang#15234 — countof of a value pack miscounted when expansion follows another argument

Filed 2026-12-16 by csyonghe (MEMBER). Bug (pre-set) / medium / frontend (AST Val constant
fold) / P2. `Dims<A, expand (each B) + 1>` — struct specialization emits `int data[3]`
(call-site path correct) but field access `result.data` inside the generic body gets type
`int[2]` → invalid SPIR-V (OpAccessChain result/base type mismatch, E99999). The expansion
term is counted as ONE element (= stored operand count of the pack literal).

## Verified mechanism (triager, fresh master 6f7b313fa, Linux Release)

`CountOfIntVal::tryFoldOrNull`'s `ConcreteIntValPack` branch (source/slang/ast/slang-ast-val.cpp:2948-2951)
folds `countof` to the pack's stored operand count with NO abstractness guard. Its
`ConcreteTypePack` sibling (:2928-2943) has exactly that guard, and `isAbstractValuePack`
(:3395-3411, classifies `ExpandIntValPack` etc.) is never consulted. The count is baked at
check time (`-dump-ir`: first LOWER-TO-IR block already has `get_field_addr : Ptr(Array(Int,2))`
while the struct field is `Array(Int, countOf(%D))` — dump at
`/workspace/agent/repro-15234/all-passes.txt`), so no IR pass can repair it. Call-site path
is right because substitution flattens the pack once `B` is concrete
(ConcreteIntValPack::_substituteImplOverride :3067-3091, ExpandIntValPack :3318-3360).
Producer of the mixed shape: `tryConstantFoldExpr` (slang-check-expr.cpp:3172-3224) — the
shape is the DESIGNED representation, not an accident.

## Recommended fix (triager Approach A)

Mirror the TypePack guard in the ConcreteIntValPack fold branch: skip folding while any
element `isAbstractValuePack` → countof stays symbolic and folds to 3 at specialization,
exactly like the already-correct loop bound `countof(B)+1` (IR side already bails correctly:
maybeSpecializeCountOf, slang-ir-specialize.cpp:1163-1169 — the #14297 fix). ~10-15 lines +
regression test next to tests/language-feature/generics/variadic-value-pack-compute.slang.
Rejected: B (reshape checker's pack-arg fold — mixed shape is canonical), C (IR repair —
count baked pre-IR). Guard-suffices is the labeled hypothesis; deciding experiment = rebuild
+ rerun repro.

## Follow-up flagged (NOT this fix)

Same eager-fold pattern in ASTBuilder getFirst/getLast/getTrimFirst/getTrimLast
(slang-ast-builder.cpp:1128-1206, 1315-1375) — e.g. `getLastElement` on a mixed pack
returns the `ExpandIntValPack` itself. Related open: #14318, #14296, #14320. NOT dupes:
#14297 (fixed, IR side), #15233 (same reporter/day, struct-type identity, different root
cause). #15037 explicitly leaves this case alone.

## State

- 12-16: dispatched on webhook (issue_opened), 👀 posted, triaged same day.
  `reproduced` (verified on master) + Type Bug applied by triager; author's `bug` label untouched.
- Triage comment posted with analysis + fix sketch + bot-fix invite.
- **PARKED event-driven** — next-action owner: maintainer fix request (`bot-fix` label or
  `@nv-slang-bot fix`); the live triager session on the canonical thread
  `gh-issue-shader-slang/slang-15234` owns the [Triage handoff] to slang-fixer.
  No re-check timer (fix request arrives as a GitHub event).

## References

- [Triage memo](triage-memos/triage-15234.md) — full digest, approaches, acceptance criteria
- Issue: https://github.com/shader-slang/slang/issues/15234
- Repro: `/workspace/agent/repro-15234/repro.slang`
