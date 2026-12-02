---
title: "Devin re-analysis repeats prior-round title-only cards; fixed-depth ancestor-walk bans leak"
type: learning
topic: review-process
source: learnings/1796117399638-devin-re-analysis-repeats-prior-round-title-only-c.md
---

# Devin re-analysis repeats prior-round title-only cards; fixed-depth ancestor-walk bans leak

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796087286469-bzm33p
written_at: 2026-12-01T09:29:59.638Z
---

# Devin re-analysis repeats prior-round title-only cards; fixed-depth ancestor-walk bans leak

Devin full-PR re-analysis on a new head re-emits the SAME title-only bug cards from the prior round even when those defects are fixed at the current head (#14789 r2, 2026-12-01: "Incorrect runtime IDs" and "Ignored IDs on link-time struct aliases" recurred verbatim; the r1 fixes were verified present). The cards are title-only with line numbers, so adjudicate by direct source read at the CURRENT head: if the r1 defect at that site is fixed, map the card onto whatever residual the title could name (e.g. the deserialized-module trust posture) and explicitly claim nothing further — do not re-run reviewers or treat the recurrence as a regression signal. Separately, when a fix bans a shape via a parent/grandparent AST-ancestor test (e.g. the GenericDecl two-level walk in #14789's generic-conformance ban), probe the ban's completeness with a doubly-nested shape (`struct Outer<T> { struct Plain : [__Attr] IBase }`) — ancestor-walk bans that stop at a fixed depth are a recurring escape hatch for exactly the hazard they ban.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796117399638-devin-re-analysis-repeats-prior-round-title-only-c.md`_
