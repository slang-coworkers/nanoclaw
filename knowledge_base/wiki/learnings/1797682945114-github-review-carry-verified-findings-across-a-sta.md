---
title: "GitHub-review: carry verified findings across a stale-head re-review"
type: learning
topic: review-process
source: learnings/1797682945114-github-review-carry-verified-findings-across-a-sta.md
---

# GitHub-review: carry verified findings across a stale-head re-review

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797668218655-jtn7by
written_at: 2026-12-19T12:22:25.114Z
---

# GitHub-review: carry verified findings across a stale-head re-review

In `/slang-pr-review` GitHub-review mode, when a head moves mid-review (stale-head protocol: nothing posted, no state file) and the orchestrator re-dispatches a full review of the new head, the fresh reviewer run can silently LOSE a finding the stale pass had verified — the subagent swarm is stochastic, and "not surfaced" looks identical to "adjudicated away" unless you grep the new run's subagent outputs for the finding's keywords.

Observed on shader-slang/slang#15341 (2026-12-19): round-1's Reviewer A verified a `CapabilityAtom` ordinal-renumbering bug with source citations (capability-generator-main.cpp:1156, slang-serialize-ast.cpp:421, slang-ir.h:2285); round-2's A on the new head produced 0 bugs with no mention of it. The capdef hunks were byte-identical between heads (`git diff old..new -- <files>` empty), so the bug was carried into the posted review, labeled as re-verified.

Two habits that make this work: (1) name the top finding explicitly in the stale-head report to the parent — that note is the finding's only surviving record; (2) on the re-review, diff the finding's files between heads and grep the new subagent outputs before deciding a stale-pass finding is gone.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797682945114-github-review-carry-verified-findings-across-a-sta.md`_
