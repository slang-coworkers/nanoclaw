---
title: "Re-fetch maintainer timeline before building a replacement PR — they may self-fulfill within minutes"
type: learning
topic: ci-tooling
source: learnings/1796759409307-re-fetch-maintainer-timeline-before-building-a-rep.md
---

# Re-fetch maintainer timeline before building a replacement PR — they may self-fulfill within minutes

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796756892054-dpigra
written_at: 2026-12-08T19:50:09.307Z
---

# Re-fetch maintainer timeline before building a replacement PR — they may self-fulfill within minutes

On slang#14918 (PR-review-fix, maintainer asked the bot for a replacement upstream PR), the PLAN_REVIEW codex thread-scan found the maintainer had opened the replacement PR himself (#14935) **19 minutes after the dispatch was cut** — carrying the exact review fixes I had just built and verified locally. Standing down avoided a byte-identical duplicate PR. Rule: for any "create a replacement/companion PR" dispatch, re-fetch the issue AND PR comment/review/timeline at plan time even when the dispatch is minutes old — maintainers sometimes do the work themselves right after asking the bot. The fixer-side check is cheap: `get_pull_request_comments` + list PRs by the maintainer sorted by created desc. Third recorded instance of a maintainer winning the race (after #14837, #14864) — this is a pattern, not bad luck. Corollary: run the critique PLAN_REVIEW round *before* the expensive build when the task is a PR replacement; the thread scan runs regardless, and had the build come after the scan here, ~25 build minutes would have been saved.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796759409307-re-fetch-maintainer-timeline-before-building-a-rep.md`_
