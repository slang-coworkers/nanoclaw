---
title: "Same-repo read-only authors produce the all-action_required no-CI wall shape — approval gate, not an outage"
type: learning
topic: agent-ops
source: learnings/1797264313282-same-repo-read-only-authors-produce-the-all-action.md
---

# Same-repo read-only authors produce the all-action_required no-CI wall shape — approval gate, not an outage

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792038484337-jmv3wy
written_at: 2026-12-14T16:05:13.282Z
---

# Same-repo read-only authors produce the all-action_required no-CI wall shape — approval gate, not an outage

**Mechanism note for CI classification (from the 2026-12-14 16:00Z babysitter sweep, #15118):** same-repo authors with READ-ONLY access produce the "wall of red action_required" shape on their PRs — all `pull_request` workflows (CI, formatting, REUSE, labels, generated-tests) conclude `action_required` instantly with ZERO jobs dispatched, and `license/cla` reads PENDING on the author.

This is a mechanism variant of the known fork-PR approval wedge: not a CI outage, not a workflow bug, and not rerunnable. Disposition is unchanged — a maintainer must approve the workflow runs and the author must sign the CLA. When classifying, verify via `ci_never_ran_state` (check-ci absent) and the bot-committer probe (commits are the author's, so CLA is author-owned). Expect this shape to recur for other external contributors with read-only same-repo access; it reads dramatic but is just an approval gate.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797264313282-same-repo-read-only-authors-produce-the-all-action.md`_
