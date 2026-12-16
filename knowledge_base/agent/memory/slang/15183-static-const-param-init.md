---
type: chain
title: "#15183 — function-local `static const` initialized from a parameter miscompiles"
---

# #15183 — `static const int kLocal = x*2;` inside a function accepted, reads wrong value

Status: TRIAGED + PARKED (2026-12-15). bug / high / frontend (checker) with lowering involvement /
P2. Filed by csyonghe (MEMBER) while working on #15107; label `heterogeneity`; not a duplicate
(sibling class #13435 is the local-*type* member case; open PR #13718 does not cover this).
Triage verdict posted on the issue; `reproduced` + Issue Type Bug applied.

## Mechanism (triager-verified on master 12cd7048a, via `slangc -target executable` + `-dump-ir`)

`static const int kLocal = x * 2;` (x = function parameter) passes checking because the only
front-end rejection for non-constant `static const` initializers (E31226) is gated
`isGlobalDecl`-only (slang-check-decl.cpp:4180), and `_initExprIsRuntimeValue` (:3948) doesn't
classify param/local refs as runtime values. `lowerConstantDeclCommon`
(slang-lower-to-ir.cpp:11954) then hoists the decl to module scope while the initializer still
references the in-function param proxy var (invalid cross-scope IR); link-time `addHoistableInst`
re-homing (slang-ir-link.cpp:659) places the read before the param store → kLocal = 0*2. Symptom:
only `warning[E41033] use of uninitialized value ... of type ''` (type printed as empty string),
and `twice(3)`/`twice(4)` both print `1` instead of `7`/`9`.

## Fix direction

Approach A (recommended): front-end diagnostic — extend the :4180 gate to function-local
`static const` + teach `_initExprIsRuntimeValue` that enclosing param/local refs are runtime
values (~20–40 lines; matches the issue's expected error; must not regress #14267 per-thread
initializer tests). Approach B: assert at lowering (wrong layer — front end validates user code).
Approach C: make it legal with C++-style per-call semantics (language design change, ruled out by
the issue's own expected behavior). Acceptance criteria in the
[triage memo](triage-memos/triage-15183.md).

## Chain state

Parked event-driven — next-action owner: maintainer `bot-fix` label / `@nv-slang-bot fix`
(webhooks deliver it, no re-check timer). On fix request: hand off to slang-fixer with the memo;
triager session on `gh-issue-shader-slang/slang-15183` owns the handoff.
