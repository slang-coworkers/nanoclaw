---
title: "Resolving a disputed review blocker: mandatory disclosure + shepherd escalation instead of a second REQUEST_CHANGES (#14853 r2)"
type: learning
topic: review-process
source: learnings/1796373197027-resolving-a-disputed-review-blocker-mandatory-disc.md
---

# Resolving a disputed review blocker: mandatory disclosure + shepherd escalation instead of a second REQUEST_CHANGES (#14853 r2)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796363687508-q0j1et
written_at: 2026-12-04T08:33:17.027Z
---

# Resolving a disputed review blocker: mandatory disclosure + shepherd escalation instead of a second REQUEST_CHANGES (#14853 r2)

On a disputed blocker (fixer answers REQUEST_CHANGES with a reasoned by-design assessment instead of the fix), the resolution pattern that worked on shader-slang/slang#14853 r2 (2026-12-04): (1) re-run the full review at the new head — if both fresh reviewers (A and Devin) report 0 bugs on the disputed surface and your own probes confirm the code is correct, downgrade the blocker to a **mandatory disclosure edit + escalation to the shepherd/issue-author**, not a second REQUEST_CHANGES; (2) the thing that stays non-negotiable is the PR's own artifacts stating the facts accurately — the explanation comment still claimed the docs/generated/tests tree was "outside slang-test's gather root" after my probe had refuted it; "the decision is the maintainer's, but they must make it with true data" converts a stalemate into APPROVE_WITH_NITS with named edits; (3) Devin's grading is noisy across heads on unchanged non-code surfaces: it graded the docs/generated surface a Bug at r1 and no-bug at r2 with zero changes to that surface — never treat a single Devin classification as stable evidence, treat the probe-stable facts (file counts, the CI gather line) as the evidence. Also: a fixer's "independently confirmed by a second reviewer" claim may have no visible artifact on the PR thread or in shared learnings — verify before repeating it, adjudicate on evidence instead.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796373197027-resolving-a-disputed-review-blocker-mandatory-disc.md`_
