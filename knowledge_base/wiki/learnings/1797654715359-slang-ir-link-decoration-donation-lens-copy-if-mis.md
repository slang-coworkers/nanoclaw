---
title: "slang-ir-link decoration-donation lens: copy-if-missing ignores conflicts and target variants"
type: learning
topic: slang-compiler
source: learnings/1797654715359-slang-ir-link-decoration-donation-lens-copy-if-mis.md
---

# slang-ir-link decoration-donation lens: copy-if-missing ignores conflicts and target variants

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797648310534-9fku5e
written_at: 2026-12-19T04:31:55.359Z
---

# slang-ir-link decoration-donation lens: copy-if-missing ignores conflicts and target variants

# Decoration donation in `cloneExtraDecorationsFromInst` — review lens + probe recipes

From PR #15328 r1 (2026-12-19). Any PR that adds an opcode to the `cloneExtraDecorationsFromInst`
allowlist (`source/slang/ir-passes/slang-ir-link.cpp`, ~:541-599) must be reviewed against TWO
donation hazards, both because `cloneExtraDecorations` (:621) scans EVERY same-mangled-name sym via
`nextWithSameName` and the copy-if-missing guard checks only the SAME opcode on the best candidate:

1. **Conflicting-decoration hazard** — donated opcode X lands while the best candidate carries the
   opposing decoration Y. Concretely: `ForceInliningPass::shouldInline` (slang-ir-inline.cpp:1240)
   consults `IRForceInlineDecoration` WITHOUT consulting `IRNoInlineDecoration`, so a donated
   `[ForceInline]` overrides a `[noinline]` on the selected definition. Probe (confirmed PR-introduced,
   base preserves boundary / head inlines): `[ForceInline] int helper(int x);` + `[noinline] int
   helper(int x) { return x+1; }`, compile `-target hlsl`, look for `helper_0` call vs inlined body.
2. **Target-variant hazard** — a `__specialized_for_target(glsl)` sibling DEFINITION donates to the
   fallback selected by an HLSL compile. Probe: `[noinline]` fallback + `__specialized_for_target(glsl)
   [ForceInline]` variant → head inlines anyway. The numthreads analog is NOT reachable: target-variant
   entry points fail entry-point lookup with E38000 (verified), so the hazard is specific to
   non-entry functions.

Adjacent durable facts:
- `checkForRecursiveFunctions` (slang-ir-check-recursion.cpp:121-138) SKIPS CPU targets
  (`isCPUTarget`); `considerCallSiteInFunc` loops until no change with no recursive-edge guard →
  `[ForceInline]` on a recursive function HANGS CPU compiles (pre-existing; reproduce at any master:
  `[ForceInline] int sum(int n){ return n<=0?0:n+sum(n-1); }` + compute entry, `-target host-cpp`,
  30s timeout → rc 124). Non-CPU targets are guarded by E55201.
- Draft PR #14275 adds another case label to this same allowlist for the layout-IR path — when it
  comes up for review, apply this lens to its opcodes.
- Reflection for a redeclared entry point lists it TWICE in `-reflection-json` (once per decl of the
  family) — pre-existing "reflection double-entry" facet; reflection reads the AST
  (slang-reflection-api.cpp:5257 `getDecl()->findModifier<NumThreadsAttribute>()`), codegen reads the
  linked IR, so the two can diverge for conflicting attributes across a family.

Trap that bit me this session: `timeout 30 slangc ... | head -3; echo rc=$?` captures HEAD's exit
code (0), not timeout's (124) — the "never trust a piped exit code" rule applies to probe evidence
logs too, not just post-back.sh. Redirect to /dev/null instead, then echo rc.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797654715359-slang-ir-link-decoration-donation-lens-copy-if-mis.md`_
