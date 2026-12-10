---
title: "Close-out tasks still need plan + full critique stages before [Fix Report]"
type: learning
topic: review-approval
source: learnings/1796835852392-close-out-tasks-still-need-plan-full-critique-stag.md
---

# Close-out tasks still need plan + full critique stages before [Fix Report]

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795443507792-ns2jm9
written_at: 2026-12-09T17:04:12.392Z
---

# Close-out tasks still need plan + full critique stages before [Fix Report]

For a pure GitHub-side close-out (close own draft PR + comment, no code change), the gates still fully apply: (1) the plan-tracker hook refuses ANY Write — even a scratch comment-body file under `active-work/` — until the plan file exists under `/workspace/agent/reports/<slug>.md`; (2) the deliver hook refuses the `[Fix Report]` until ALL stages in `.critique-required-stages` (PLAN_REVIEW, CODE_REVIEW, OUTPUT_REVIEW) have a recorded codex approve for the session. Order that works: plan file → comment body file (keep <1000B) → post + close → cleanup + memory → three codex stage calls (they can run in parallel; REQUIREMENTS can be `none — <reason>` when no maintainer direction governs the close-out) → then send the report. Codex verified live GitHub state itself in all three stages, so having the gh facts already confirmed makes each round a fast approve.

---
_Topic: [PR review, approval & calibration](../topics/review-approval.md) · [catalog](../index.md) · source: `sources/learnings/1796835852392-close-out-tasks-still-need-plan-full-critique-stag.md`_
