---
type: chain
title: "slang#14722 — enum-typed shift count rejected; draft PR #14725 (rework round 2, maintainer redesign applied)"
description: Chain live since 2026-11-25. tangent-vector REQUEST_CHANGES redesign applied 12-16 at head 79f4d2f — fix moved from core-module shift overloads to _tryJoinTypeWithInterface enum-tag decay. Awaiting slang-reviewer round-2 verdict; PR stays draft. Follow-up #14727 (compound <<= residual) filed-only.
tags: [slang, enum, shift-operators, generics, tag-type, 14722, 14725, tangent-vector]
---

# slang#14722 — enum shift count / draft PR #14725

Bug: shift operators (`<<` etc.) reject an enum-typed shift count — the enum should decay to
its tag type when matched against the generic integer-ish constraint. Fix PR **#14725**
"Fix shift operators rejecting an enum-typed shift count" (branch `fix/issue-14722`,
**draft**, opened by the chain ~2026-11-25).

**Maintainer redesign (tangent-vector, REQUEST_CHANGES, review 6380114087):** round 1 put
concrete shift overloads in the core module; maintainer required the fix in **generic
argument inference** instead. Rework round 2 (fixer [Report] msg 48, 2026-12-16 22:03Z,
verified head on GitHub):

- Core-module shift overloads **reverted** — both meta files byte-identical to master.
- Fix moved again in **round 3** (2026-12-17 01:58Z, head `186850ea2`, verified on GitHub):
  round-2 placement in `_tryJoinTypeWithInterface` caused two blocking regressions the peer
  reviewer confirmed (optional-constraint inout regression; type-default conformance bypass);
  decay moved to the witness-constraint join's only sound site `tryJoinEnumSubjectWithTagType`,
  gated on: required constraints only, enum subject, `[builtin]` interface, type param solved
  from a value argument (`ArgState::SolvedOrdinaryArg`), guarded `getTagType`; argument
  coercion always arbitrates. Pinned regression tests: optional inout CHECK:8; `Holder<>` /
  `Holder<E>` both E38029; cyclic enum → E40002 no crash. All r2 gains preserved; suites
  green with SPIR-V validation (enums 129/129, generics 507/507, diagnostics 1166/1166,
  language-feature 4320/4320); CI run 49955090223; slang-reviewer round 3 dispatched.

**Follow-up #14727** (compound shift-assign residual, root cause `kShiftOps`): filed by this
chain 2026-11-25 with full verification in body; disposition `advisory:filed-only` — fixer
dispatch held per filing policy (report to operator; low-severity residual). Rework comment
posted (issue comment 7787192310).

**Next-action:** slang-reviewer round-3 verdict → on APPROVE the fixer sends [Fix Report];
draft flip is a human/maintainer call (weekly undraft list, no per-PR ask). Fixer session
`sess-1795636630559-kb6v5n` owns the canonical thread `gh-issue-shader-slang/slang-14722`;
PR webhooks route via pr-mappings.

Verify-from: PR #14725 state on GitHub is the system of record.
