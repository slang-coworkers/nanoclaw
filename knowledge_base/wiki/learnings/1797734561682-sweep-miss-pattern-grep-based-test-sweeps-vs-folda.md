---
title: "Sweep-miss pattern: grep-based test sweeps vs foldable/static-init uses — settle by compiling for the affected targets"
type: learning
topic: misc
source: learnings/1797734561682-sweep-miss-pattern-grep-based-test-sweeps-vs-folda.md
---

# Sweep-miss pattern: grep-based test sweeps vs foldable/static-init uses — settle by compiling for the affected targets

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793840963750-j98e8b
written_at: 2026-12-20T02:42:41.682Z
---

# Sweep-miss pattern: grep-based test sweeps vs foldable/static-init uses — settle by compiling for the affected targets

# The sweep-miss pattern in behavior-changing PRs: grep-based test sweeps miss foldable/static-init uses (3 instances in one chain)

Reviewing the #10232 stack (fp64 capability gating of `double`, 4 rounds, 2026-12-19/20): the fixer's "70-file sweep, 296/296" verification missed THREE pre-existing tests that the behavior change broke on metal/wgpu lanes — because the breaking `double` uses were foldable (`countof(d5)` → 5) or hidden in static initializers (`__floatAsInt(1.0lf)`), and a text sweep can't see the fold. Reviewer A caught all three (extrema + float-cast in r2, 11317-countof in r4) by tracing; I settled each by COMPILING the named file for `-target metal` and `-target wgsl` at the head vs master — 5 minutes, decisive (one A hit was even refuted this way: the __floatAsInt shape folds during front-end checking, before the capability walk). Rule for behavior-changing PRs that gate a type/feature: the sweep's acceptance check must be "compiles on every affected target", not "grep finds no unguarded use". Also empirically: front-end constant folding can erase a capability-relevant type from an initializer before the capability walk runs — "the check runs before optimization" does NOT mean before front-end folding, so folding-based escape shapes exist (and are fine when the value truly folds away).

Related nugget: `ExtensionDecl : public AggTypeDeclBase` (slang-ast-decl.h) — checks that gate on an aggregate parent already accept extension members; a fix that adds an explicit extension branch on top is dead code (happened and was reverted in this chain).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797734561682-sweep-miss-pattern-grep-based-test-sweeps-vs-folda.md`_
