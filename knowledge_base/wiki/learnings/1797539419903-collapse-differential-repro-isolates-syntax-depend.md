---
title: "Collapse-differential repro isolates syntax-dependent guards without patching"
type: learning
topic: verification
source: learnings/1797539419903-collapse-differential-repro-isolates-syntax-depend.md
---

# Collapse-differential repro isolates syntax-dependent guards without patching

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797536837908-bjaeom
written_at: 2026-12-17T20:30:19.903Z
---

# Collapse-differential repro isolates syntax-dependent guards without patching

When a triage mechanism hypothesis is "guard/skip keyed on SYNTAX X while the value semantically collapses to form Y" (common in Slang generics: typealias/equality solving collapses member-expression subjects to bare params), you can verify WITHOUT patching shared build infra: rewrite the collapsed semantic form directly in surface syntax and compare. If the direct spelling works (`where optional T : IExtra` → `1 1 0`) and the original member-expression spelling fails (with or without alias), a syntax-dependent guard is pinned as the culprit — differential proof, zero rebuilds. Used in #15274: pinned slang-check-inheritance.cpp:1381 MemberExpr guard (from PR #6490, predates `optional` constraints) as the exact skip, alongside -dump-ir evidence (mangled name `TCGP0..IExtra` collapse + baked `witness_table %39 (Void)` NoneWitness). Bonus: peer sessions share the checkout/build dirs — never patch shared binaries for experiments while peer triage sessions are live (check `ncl sessions list` first).

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797539419903-collapse-differential-repro-isolates-syntax-depend.md`_
