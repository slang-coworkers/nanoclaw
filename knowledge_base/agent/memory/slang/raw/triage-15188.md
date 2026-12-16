---
type: triage
title: "Triage: slang#15188 — &local of interface type reports E30019"
description: Verified mechanism: unary & resolves via generic operator&(__ref T); ResolveInvoke opens the existential arg, binds T to main..d.This, restores the arg expr but not the type binding. Recommended: re-bind specialization for ref-mode params.
---

# Triage: shader-slang/slang#15188 — Taking the address of a local variable of an interface type reports E30019
Date: 2026-12-15 | bug | severity medium | P2 | frontend (overload resolution) | no duplicate (related: #14995 error shape, #14152 storage/typeflow sibling)

## What's broken
`&d` where `d` is an interface-typed local is rejected with 2× E30019:
1. `expected 'main..d.This', got 'IFoo'`
2. `expected 'Ptr<IFoo, ReadWrite, Device, DefaultDataLayout>', got 'Ptr<main..d.This, ...>'`
Expected: `&d : IFoo*`; program prints 1 then 2. Reported by csyonghe (maintainer) on master ee5122670, Windows; found while working on #15110.

## Repro (VERIFIED on rebuilt master 12cd7048a, Release, Linux)
`slangc repro.slang -target executable -o repro.exe` — both errors reproduced identically (subagent rebuild + my re-run of scratch/15188/repro.slang). `slangc` was rebuilt first (base clone binary was stale — verified-fresh per lesson).
Variant experiments (all by subagent, verified):
- Repro WITHOUT the prior `d.method()` call → identical errors ⇒ opening happens at the `&d` site, not leaked from earlier use.
- `__getAddress(d)` (AddressOfExpr path) → compiles clean, yields `Ptr<IFoo>`, end-to-end executable works ⇒ the bug is in the `operator&` path, not in address-of semantics for existentials.

## Codebase digest (file:line pointers, verified first-hand)
- Unary `&` parses as `PrefixExpr` (OpBitAnd) — source/slang/parser/slang-parser.cpp:10717; NOT AddressOfExpr.
- Resolves as a call to the generic intrinsic `__prefix Ptr<T, Access::ReadWrite, AddressSpace::Device> operator&(__ref T value)` — source/slang/core.meta.slang:3133 (from #7848; capability-guarded).
- `ResolveInvoke` opens EVERY existential argument pre-resolution: `arg = maybeOpenExistential(arg)` — source/slang/semantic-checking/slang-check-overload.cpp:3615.
- `openExistential` creates `ExtractExistentialType`/`ExtractExistentialValueExpr` (the `main..d.This` type) — source/slang/semantic-checking/slang-check-expr.cpp:266-277; name printed as `<var>.This` (slang-ast-type.cpp:1998-2002).
- By-ref restore: after selection, ref-mode params get the ORIGINAL arg expression back (`arg = openedArg->originalExpr;`) — slang-check-overload.cpp:4066 — but the candidate's specialization is NOT re-bound: `T` stays `main..d.This` (DeepWiki confirms: restore replaces the expression only, never re-infers T).
- E30019 #1: final coercion of original `d` (IFoo) against specialized param `__ref main..d.This` in TryCheckOverloadCandidateTypes (:955, driven by CompleteOverloadCandidate :1516) → `_failedCoercion` — slang-check-conversion.cpp:1571.
- E30019 #2: `Ptr<main..d.This,Device>` → `Ptr<IFoo,...>` coercion rejected (value types not bit-equivalent: concrete struct vs packed existential) — slang-check-conversion.cpp:3017 (+notes :3020, :3026-3040).
- Correct-semantics reference path: `visitAddressOfExpr` (check-expr.cpp:7934) + `getValidTypeForAddressOf` (:7721) — works today for `__getAddress(d)`.

## Candidate approaches
### Approach A: re-bind specialization for ref-mode args on restore (RECOMMENDED)
- Where: slang-check-overload.cpp around :4066 / CompleteOverloadCandidate (and/or the inference path for ref-mode params).
- Behaviour delta: when an argument was opened for inference and then restored for a ref-mode (`__ref`/inout/out) param, re-infer that param's type from the ORIGINAL expression (T := IFoo), so `operator&` returns `Ptr<IFoo>` and the `__ref` coercion passes. Fixes the whole class: any generic called with an existential arg through a by-ref param.
- Tradeoffs: touches generic-inference plumbing; must keep by-value params using the opened type (opening exists so inference sees conformances) and must not disturb the `openedReflectionArgs` machinery (:4052-4064) that does exactly this kind of per-param exception for reflection placeholders.
- Risk: moderate — inference is load-bearing; needs the full test suite.
- Prior art of the same class: #14995 (same E30019 "expected <fn>..This, got IFoo" shape via the same open-then-restore dance).
### Approach B: desugar unary `&` on an addressable lvalue into the AddressOfExpr path
- Where: parser PrefixExpr handling or checker; route to visitAddressOfExpr/getValidTypeForAddressOf instead of operator& resolution.
- Behaviour delta: `&x` on an lvalue behaves like `__getAddress(x)` (verified to work end-to-end for `d`).
- Tradeoffs: diverges from the deliberate #7848 design making `&` an overloadable, capability-guarded intrinsic; user overloads of `operator&` would stop being selected; changes behavior of every `&`, not just interface locals.
- Risk: broad blast radius; rejected as the primary fix, plausibly a long-term design question for maintainers.
### Approach C: allow Ptr<This> → Ptr<IFoo> coercion
- Rejected: wrong semantics — the diagnostic's own note ("pointed-to data layouts are not bit equivalent") is correct; a pointer to the opened temp is NOT a pointer to `d`'s existential storage. Consumer-side patching.

## Recommended path
Approach A. Mechanism VERIFIED by repro + discriminating variants (`__getAddress` works; errors absent/present per path) — not a hypothesis.
- Suspected files: source/slang/semantic-checking/slang-check-overload.cpp:3615, :4066, :955, :1516.
- Repro: `slangc scratch/15188/repro.slang -target executable -o repro.exe` (both E30019s at line 15).
- Accept when: repro compiles; executable prints `1` then `2`; `&d` has type `IFoo*`; a `//TEST:EXECUTABLE` regression test lands (cf. tests/cpu-program/ interface-lvalue neighbors); suite green.
- Size: ~30-80 lines, single PR (no stack needed).
- Deciding experiment for the fixer: after re-binding, confirm the emitted code takes the address of `d`'s actual existential storage (IRAddressOf on the restored `d`), not of the opened temp — else the fix only fixes the types and silently changes semantics.

## Sources
- Local: subagent trace on fresh HEAD 12cd7048a (repro + 2 variant experiments; scratch in /workspace/agent/scratch/15188/).
- DeepWiki Q1: `&e` = PrefixExpr → generic `operator&` (capability-guarded, from #7848); `__getAddress(e)` = AddressOfExpr → visitAddressOfExpr/getValidTypeForAddressOf.
- DeepWiki Q2: existentials opened pre-resolution so inference sees the concrete type + conformance; by-ref restore replaces the argument expression ONLY, never re-binds the specialized T.
- Recall: #14995 learning (same open/restore E30019 shape), #14152 (interface storage address retyping — sibling, typeflow), address-of whitelist learning (getValidTypeForAddressOf).
- gh search: no duplicate issues.

## Closure (2026-12-15)

Terminal: csyonghe closed the issue as not_planned (2026-12-15T09:28:41Z, cmt 7730076435). The prefix `&` address-of operator is being removed from the language (deprecated; error from Slang 2026, see #10206), so interface-typed `&d` will not be supported; marshalling gets a separate mechanism. No fix request was ever made; triage stands down. Archived in supervisor-state.json.
