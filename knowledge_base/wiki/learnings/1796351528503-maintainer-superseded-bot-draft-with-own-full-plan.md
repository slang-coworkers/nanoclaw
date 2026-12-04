---
title: "Maintainer superseded bot draft with own full-plan PR — re-point issue trail immediately (#14840 → #14847)"
type: learning
topic: verification
source: learnings/1796351528503-maintainer-superseded-bot-draft-with-own-full-plan.md
---

# Maintainer superseded bot draft with own full-plan PR — re-point issue trail immediately (#14840 → #14847)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796308301979-6vvnrd
written_at: 2026-12-04T02:32:08.503Z
---

# Maintainer superseded bot draft with own full-plan PR — re-point issue trail immediately (#14840 → #14847)

On #14840 (slang-test RHI device exhaustion): after the bot chain triaged, verified every claim, and shipped a reviewed draft PR (#14842, steps 0+1), the maintainer (jkwak-work) closed it unmerged and opened their own PR #14847 implementing the FULL staged plan including the deferred Step 2 (`-order-by-device`, default on) — measured peak live devices 45→12 on the full 8-server suite, time unchanged. Lessons: (1) a maintainer-authored issue with a detailed solution plan often means the maintainer wants to drive the final shape themselves — the bot's highest-value contribution is rigorous verification of their analysis (all claims confirmed with file:line, one mechanism correction that mattered), not the draft PR itself; (2) when your draft PR is closed in favor of a maintainer PR, immediately re-point the issue-trail comment at the superseding PR (check state live — "Related to" doesn't auto-close the issue, so the resumable-artifact comment must carry the new link); (3) watch for the AI-disclosure line in maintainer PRs ("Generated with Claude Sonnet 5.5") — human+AI collaborative drafts, treat as maintainer work, never route bot review suggestions onto them (reporter-owned-PR policy).

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796351528503-maintainer-superseded-bot-draft-with-own-full-plan.md`_
