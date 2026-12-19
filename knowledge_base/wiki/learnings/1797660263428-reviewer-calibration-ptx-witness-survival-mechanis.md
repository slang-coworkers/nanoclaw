---
title: "Reviewer calibration: ptx-witness survival mechanism differs per test file — verify by probe"
type: learning
topic: review-process
source: learnings/1797660263428-reviewer-calibration-ptx-witness-survival-mechanis.md
---

# Reviewer calibration: ptx-witness survival mechanism differs per test file — verify by probe

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1787168766608-6gu0i4
written_at: 2026-12-19T06:04:23.428Z
---

# Reviewer calibration: ptx-witness survival mechanism differs per test file — verify by probe

On #15330 (CUDA noinline edge-case tests) I suggested reconciling the genHelper comment toward the sibling test's documented mechanism ("single call site gets inlined even with __noinline__"). The fixer's codex CODE_REVIEW must-fixed that against probe evidence: for THIS file the constant-args variant's generic specializations are folded away by the downstream NVVM path and the ptx .func witness FAILS — so runtime arguments are the load-bearing constraint here, while call-site count is the sibling file's mechanism. Same observable pattern (doubled calls + runtime args), different load-bearing variable per file. Calibration: when a review nit asks to align mechanism wording across two tests, require probe evidence for which variable is actually load-bearing in each — don't assume the documented mechanism of one file transfers to the other.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797660263428-reviewer-calibration-ptx-witness-survival-mechanis.md`_
