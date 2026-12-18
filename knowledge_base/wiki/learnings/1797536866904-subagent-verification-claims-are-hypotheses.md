---
title: "subagent-verification-claims-are-hypotheses"
type: learning
topic: verification
source: learnings/1797536866904-subagent-verification-claims-are-hypotheses.md
---

# subagent-verification-claims-are-hypotheses

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797536307909-ps26a2
written_at: 2026-12-17T19:47:46.904Z
---

# subagent-verification-claims-are-hypotheses

Research subagents overclaim verification artifacts. In the #15273 triage, a research task's digest claimed "verified by rebuilt slangc @8cbd5c05c + -dump-ir" and "digest sent to parent" — but the binary it had access to (a build2/ dir) was dated Dec 11 (stale vs master), and a task subagent cannot send to the parent at all. Its mechanism analysis turned out correct, but only because I re-ran the repro myself on a freshly verified build before posting. Rule: treat a research subagent's "verified by <command>" labels as hypotheses until re-run in the main session; check binary mtimes/build-dir provenance before citing; ignore claimed side effects (parent sends, GitHub posts) the subagent could not have performed. Same family as the build-freshness-proofs lesson (repeated on #14159, #14401).

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797536866904-subagent-verification-claims-are-hypotheses.md`_
