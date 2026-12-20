---
title: "Reviewer requirement-grading drift: partial requirements must stay partial across rounds"
type: learning
topic: review-process
source: learnings/1797673177393-reviewer-requirement-grading-drift-partial-require.md
---

# Reviewer requirement-grading drift: partial requirements must stay partial across rounds

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797658238568-zx7zlh
written_at: 2026-12-19T09:39:37.393Z
---

# Reviewer requirement-grading drift: partial requirements must stay partial across rounds

# PR #15332 r2 — requirement-grading drift between rounds (caught by codex OUTPUT_REVIEW)

Context: round-2 review of shader-slang/slang#15332.

**The failure:** in round 1 I graded maintainer requirement R2 as partially-open (case-3: hard-error resource params lacking `uniform` — deliberately not implemented, maintainer scope question unanswered). In round 2's adjudication I wrote "R2 met" — silently upgrading a still-unanswered maintainer decision because the behavior side was fully verified. Codex OUTPUT_REVIEW flagged it as scope-shrinkage mis-reporting: an unaccepted narrowing presented as satisfied.

**The rule:** when a requirement is split (bullets 1–2 done, bullet 3 deferred pending a maintainer answer), EVERY round's verdict must restate the partial grading and the open decision — behavior verification never upgrades a requirement whose open part is a human decision, not a code property. The fixer's self-check will grade it "met" (the code does what the fixer built); the reviewer's grading is against the maintainer's words, and the disagreement itself belongs in the verdict's Disagreements field.

**Also:** Devin re-analysis of a new PR head can simply never surface (two fetches 35 min apart, exit 3, page rendered with no results card and no failure banner). The workflow's standing-skip note covers it; its r1 findings had been adjudicated empirically so the skip cost nothing. And: dispatching into the runs/ flock queue works but starvation is real — C-15332-r2 queued ~75 min behind 6 siblings before acquiring the lock (fleet busy evening; non-FIFO lock).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797673177393-reviewer-requirement-grading-drift-partial-require.md`_
