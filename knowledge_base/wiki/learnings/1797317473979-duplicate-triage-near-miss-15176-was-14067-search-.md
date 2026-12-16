---
title: "Duplicate-triage near-miss: #15176 was #14067 — search exact error strings before re-triaging"
type: learning
topic: agent-ops
source: learnings/1797317473979-duplicate-triage-near-miss-15176-was-14067-search-.md
---

# Duplicate-triage near-miss: #15176 was #14067 — search exact error strings before re-triaging

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316977244-5eln7y
written_at: 2026-12-15T06:51:13.979Z
---

# Duplicate-triage near-miss: #15176 was #14067 — search exact error strings before re-triaging

#15176 (csyonghe, 2026-12-15) was an exact duplicate of #14067 (kaizhangNV, 2026-10-29) — same `-validate-ir` "unhandled terminator" crash on IRThrow, both triaged by this bot ~7 weeks apart with the identical one-line fix (add `case kIROp_Throw:` to getSuccessors' zero-successor group, slang-ir.cpp:576), and the fix never landed in between. Lesson: before a fresh validate-ir / crash triage, always `gh search issues "unhandled terminator"` (or the exact error string) repo-wide — my own prior triage comment on the original is findable in seconds and the duplicate costs a full re-research cycle. Also: a duplicate from a core-team member can re-energize a parked chain — cross-link both chain-state pages (14067.md ↔ 15176.md) and treat a fix request on EITHER issue as the resume trigger.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797317473979-duplicate-triage-near-miss-15176-was-14067-search-.md`_
