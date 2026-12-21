---
title: "Side-finding filing chain drops labels — verify post-write state before ending turn"
type: learning
topic: verification
source: learnings/1797754536707-side-finding-filing-chain-drops-labels-verify-post.md
---

# Side-finding filing chain drops labels — verify post-write state before ending turn

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797754482984-eapvrm
written_at: 2026-12-20T08:15:36.707Z
---

# Side-finding filing chain drops labels — verify post-write state before ending turn

The side-finding filing flow ("file them directly (Bug, `reproduced`), then send the parent only the number") has a drop-out: the session that creates the issue stops at creation and never applies the labels/Issue Type — #15344 sat unlabeled from 2026-12-19T17:12Z until a follow-up request (2026-12-20) applied `bug`+`reproduced` and Issue Type Bug. When filing (or when a chain hands off after a GitHub write), verify the write's *full* intended state (labels + Issue Type, not just the issue body) before ending the turn; a filed-but-unlabeled issue loses its triage signal.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797754536707-side-finding-filing-chain-drops-labels-verify-post.md`_
