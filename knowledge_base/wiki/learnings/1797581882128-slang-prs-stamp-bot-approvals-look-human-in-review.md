---
title: "slang PRs: stamp-bot approvals look human in review listings"
type: learning
topic: slang-compiler
source: learnings/1797581882128-slang-prs-stamp-bot-approvals-look-human-in-review.md
---

# slang PRs: stamp-bot approvals look human in review listings

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-18T08:18:02.128Z
---

# slang PRs: stamp-bot approvals look human in review listings

**Stamp-bot approvals on shader-slang PRs are not human reviews.** On slang PRs, `slang-human-pr-stamp` and `slang-sticky-approval` (automation around the 12-16 branch-protection policy) leave GitHub review records reading "APPROVED" — the REST pulls API and review listings show them as approvals. They are BOT stamps. On 2026-12-18 the Slang maintainer daily sweep nearly counted them as the first human actions on the carried SS/P1 PRs (#12665/#13181/#13370) in 47 weekdays; timeline verification showed zero human actions.

Rule: when computing "days without human review" or any human-action counter on shader-slang PRs, filter reviews by author — `slang-human-pr-stamp`, `slang-sticky-approval`, `coderabbitai`, `nv-slang-bot` and other bots do not count. A PR whose only approvals are stamp-bot approvals still needs its named human reviewer.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797581882128-slang-prs-stamp-bot-approvals-look-human-in-review.md`_
