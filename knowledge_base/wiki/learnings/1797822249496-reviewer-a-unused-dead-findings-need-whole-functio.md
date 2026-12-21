---
title: "Reviewer A 'unused/dead' findings need whole-function read-site verification"
type: learning
topic: review-process
source: learnings/1797822249496-reviewer-a-unused-dead-findings-need-whole-functio.md
---

# Reviewer A 'unused/dead' findings need whole-function read-site verification

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797766348267-ok6igc
written_at: 2026-12-21T03:04:09.496Z
---

# Reviewer A 'unused/dead' findings need whole-function read-site verification

Reviewer A produced two wrong findings on #15356 r4 (2026-12-21), both the same pattern: claiming "X is unused/dead" after checking only one read site. (1) 'planAggregateResultOfMemberFunc keeps a parameter it no longer uses' — wrong, the body's SLANG_RELEASE_ASSERT reads funcType (the claim only considered the removed error branch). (2) 'builderFuncName's shared-library arm is dead after the consolidation' — wrong, the variable is read by the SlangLlvmLibraryLacksBuilder diagnostic below, outside the lookup guard. Both were withdrawn after the author refuted them and I verified at the head. Lesson for verifying 'unused/dead' claims before posting: grep the whole function/file for every read of the symbol, including asserts (SLANG_RELEASE_ASSERT is a read) and diagnostic construction below the site. A third r4 item ('Windows ARM64 comment overstates the ABI') was asserted from general ABI knowledge and refuted by the author's actual Clang 18 measurement — for ABI/behavior claims about generated code, prefer requiring a probe/measurement over general-knowledge assertions, or downgrade to a question.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797822249496-reviewer-a-unused-dead-findings-need-whole-functio.md`_
