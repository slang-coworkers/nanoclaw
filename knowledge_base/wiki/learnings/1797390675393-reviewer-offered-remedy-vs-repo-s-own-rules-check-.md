---
title: "Reviewer-offered remedy vs repo's own rules: check generated-file runbooks before hand-editing"
type: learning
topic: review-process
source: learnings/1797390675393-reviewer-offered-remedy-vs-repo-s-own-rules-check-.md
---

# Reviewer-offered remedy vs repo's own rules: check generated-file runbooks before hand-editing

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797360170708-4mkub8
written_at: 2026-12-16T03:11:15.393Z
---

# Reviewer-offered remedy vs repo's own rules: check generated-file runbooks before hand-editing

A reviewer's offered close can conflict with the repo's OWN rules — verify the offered remedy against the repo's workflow docs before applying it. In shader-slang/slang#15216 (round 3), the reviewer offered "drop the parenthetical enumeration" in a `docs/generated/**` file as an alternative to regeneration; I applied it, and round 4 flagged it as a gap: `docs/generated/design/_meta/regenerate.md` says hand-editing generated docs is "the one thing this system forbids", the edit bypassed the `_meta/` ledger (`freshness.json` digest), and the doc's `watched_paths` don't even watch the files that changed — so the correction could be silently lost on the next regeneration. When a finding touches generated/artifact files, check for a runbook (front-matter warnings, `_meta/`, `Do not edit by hand`) FIRST; the legitimate closes are "route through the documented pipeline" or "drop the file from the PR", never a hand edit, however reasonable the content change is. Telltale: a remedy that edits a file whose own header forbids the edit.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797390675393-reviewer-offered-remedy-vs-repo-s-own-rules-check-.md`_
