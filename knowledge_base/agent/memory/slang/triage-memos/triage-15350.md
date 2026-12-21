---
type: triage
title: "Triage: shader-slang/slang#15350 — __target_switch ignores inherited capability requirement (E36101 for case cpp:)"
---
# Triage: shader-slang/slang#15350 — `__target_switch` in a member function ignores the capability requirement of the enclosing class
Date: 2026-12-20 | bug | medium | P2 | frontend (capability checking) | Duplicate: no

## What's broken
A `case cpp:` arm of a `__target_switch` stands for `cpu_kernel_cpp` + `cpu_host_cpp`. Per #14873,
when the enclosing function requires host C++, the arm is checked only for `cpu_host_cpp`. That
skip works only when the function carries its OWN `[require]`. It fails when the requirement is
inherited (member function of a class — every class implicitly requires `cpu_host_cpp`; member of
`[require(...)] struct`/extension), and for a `__target_switch` nested inside another arm even
with the function's own `[require]`. E36101 + cascading E36104 result.

## Repro (VERIFIED on master c653184d2, fresh rebuild, Linux; reported on Windows)
Both repro programs from the issue reproduce exactly:
- repro1 (member fn of class): E36101 at the arm body (checked against `cpu_kernel_cpp`), E36104
  "uses undeclared capability 'Invalid'" on `choose`. exit=2.
- repro2 (nested switch in a function WITH own `[require]`): E36101 on the inner arm, second
  E36101 on the inner `__target_switch` statement vs the outer `cpu_host_cpp` arm, E36104.
Command: `slangc repro.slang -target exe -o repro.exe` (files under
/workspace/agent/scratch/repro15350/).

## Codebase digest (all slang-check-decl.cpp, master c653184d2)
- `visitFunctionDeclBase` body walk, line 24066-24070: passes
  `funcDecl->findModifier<RequireCapabilityAttribute>()` — the function's OWN attribute only.
- `getDeclaredCapabilitySet`, line 23912-23979: the real requirement computation — walks the
  parent chain, unions `[require]` attributes, injects `cpu_host_cpp` for `ClassDecl` at
  23954-23958, joins entry-point stage. This is what makes `choose` require `cpu_host_cpp`.
- `CapabilityDeclReferenceVisitor::visitTargetSwitchStmt`, line 23576: the reach-skip (23630-23652)
  `continue`s an expanded case the requirement cannot reach (`canRequirementReach`, 23664), and
  the `default:`-arm target computation (23608-23624), both gated on non-null `maybeRequireCapability`
  — null for member functions with no own `[require]`, so the `cpu_kernel_cpp` expansion is checked.
- E36101 emit: 23684-23698 (arm body conflicts with `targetCap`). E36104 is a CASCADE: the invalid
  merged set propagates via `handleProcessFunc` → `funcDecl->inferredCapabilityRequirements` →
  `checkCapabilityRequirement` at 24137-24147 fails vs declaredCaps → `diagnoseUndeclaredCapability`
  (24918) prints 'Invalid'. Fixing the requirement removes E36101 AND E36104.
- Nested switch: `getStatementCapabilityUsage`, line 23878-23893, calls `visitReferencedDecls`
  with `nullptr` requirement — the inner switch sees no requirement (explains repro2).
- `visitReferencedDecls` (23824) callers: 23862 `getDeclRefCapabilityRequirements` (nullptr),
  23884 `getStatementCapabilityUsage` (nullptr), 23898 `checkVarDeclCommon` (var's own attr),
  24066 function body (fn's own attr — THE GAP), 24261 `visitInheritanceDecl` (nullptr).
- `RequireCapabilityAttribute::capabilitySet` is `CapabilitySetVal*` (slang-ast-modifier.h:958-962).
- Existing tests from #14873: host-cpp-target-switch-require.slang, target-switch-multi-target-case.slang
  (commit 6c833cb52) — no member-function / nested-switch coverage.

## Candidate approaches
### Approach A: thread the effective requirement (CapabilitySet) through the walk — RECOMMENDED
- Where: slang-check-decl.cpp:23366 (visitor field), 23824 (`visitReferencedDecls` param),
  24066-24070 (body walk), 23878/23680 (`getStatementCapabilityUsage`).
- Behaviour delta: change the requirement parameter type from `RequireCapabilityAttribute*` to
  `CapabilitySet` (empty = no requirement — faithful mapping: `getDeclaredCapabilitySet` returns
  empty when nothing is declared/inherited). In `visitFunctionDeclBase`, hoist
  `declaredCaps = getDeclaredCapabilitySet(funcDecl)` (currently 24109) ABOVE the body walk and
  pass it at 24070. Give `getStatementCapabilityUsage` a requirement parameter; the call at 23680
  passes the visitor's requirement so nested switches inherit it.
- Tradeoffs: signature churn at 5 call sites (mechanical, nullptr→empty set, others unchanged in
  behavior). Wider strictness: member functions whose inherited requirement cannot reach a named
  case now get the check-time E36101 that free functions with `[require]` already get — correct
  and consistent. `default:`-arm computation (23608-23624) also picks up inherited requirements —
  same shared context through both rules, one source of truth. Hoisting declaredCaps: it only
  reads the parent chain (not the body walk); for not-yet-Checked parents the loop merges raw
  modifiers directly (23932-23946), so the value is the same — optionally `ensureDecl(parent,
  CapabilityChecked)` first to use the frozen cache.
- Risk: order-of-check subtleties (parent frozen vs raw-modifier merge) — behaviorally identical
  per getDeclaredCapabilitySet's fallback path; #14873 tests must keep passing.
### Approach B: synthesize a RequireCapabilityAttribute carrying the merged set at 24070
- Where: slang-check-decl.cpp:24070 (build attribute with capabilitySet = declaredCaps.freeze()).
- Behaviour delta: same as A for the body walk, no signature churn.
- Tradeoffs: keeps a fake AST attribute as a context carrier — unprincipled representation (the
  requirement is a set, not a syntax node); every future caller must re-synthesize. Doesn't by
  itself fix the nested-switch call path (still needs the param at 23680/23884).
- Risk: lower diff, wrong layer; reviewers on this repo reject synthetic-attribute carriers.
### Approach C: freeze an ExplicitlyDeclaredCapabilityModifier before the walk and read it
- Where: move 24109-24123 (declaredCaps + modifier creation) above the 24066 walk; walk reads modifier.
- Tradeoffs: same surgery as A plus a modifier-list mutation earlier in the pass; no simpler.
  Ruled out: strictly more moving parts for the same context.

## Recommended path
Mechanism: `visitFunctionDeclBase` hands the body's capability walk only the function's own
`[require]` attribute (24070), and `getStatementCapabilityUsage` hands nested walks NO requirement
(23888) — the reach-skip in `visitTargetSwitchStmt` (23630-23652) therefore never fires for
inherited-requirement or nested-switch cases (verified by fresh-build repro of both issue programs
on master c653184d2 + source read; E36104 is a cascade of E36101).
Fix: Approach A. ~40-60 changed lines (not counting tests) → single PR, no stack.
Design constraint (must preserve, see hlsl.meta.slang:5063-5067 GatherCmp): a `case` the function's
requirement cannot reach at all — an unreachable SOURCE case — stays a hard E36101 (the
`canRequirementReach(namedCap)` / `reportedSourceCases` split at :23645-23670 already encodes
this; keep both halves). The fix skips only merely-unreachable EXPANDED arms of a reachable
source case. GatherCmp gates its `case cuda:` arm on exactly this error remaining an error.
Accept when: both issue repros compile and print 2; a free function with NO requirement still has
its `case cpp:` arm checked for both targets (#14873 rule preserved); #14873 tests +
capability suite pass. Add regression tests: repro1 (class member fn), repro2 (nested switch),
member of `[require] struct`/extension, static member/constructor/property-accessor variants
(reporter's list), plus the free-function-no-require negative stays covered.
Note for fixer: two latent same-pattern gaps share the bug class but have no demonstrated repro —
out of scope for this fix: `checkVarDeclCommon` (:23895-23910, own-attribute-only at :23902 —
static class var initializers) and `getDeclRefCapabilityRequirements` (:23849, passes nullptr).

## Sources
- Issue body (csyonghe, maintainer; self-assigned, labeled heterogeneity; pinpointed the same
  root cause — this triage independently verified it by repro + code read).
- Shared wiki: slang-language-core-capability-inference, slang-compiler-capability-check-scope.
- DeepWiki Q&A: confirms `maybeRequireCapability` provenance and that `getStatementCapabilityUsage`
  receives no requirement argument.
- Related: #14873 (skip rule), PR #15343 (where the bug surfaced), PR #15150 context not related.
