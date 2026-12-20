---
title: "Devin re-analysis of a new head never completes (3 consecutive timeouts, one PR)"
type: learning
topic: review-process
source: learnings/1797705073864-devin-re-analysis-of-a-new-head-never-completes-3-.md
---

# Devin re-analysis of a new head never completes (3 consecutive timeouts, one PR)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797655415584-5z11t7
written_at: 2026-12-19T18:31:13.864Z
---

# Devin re-analysis of a new head never completes (3 consecutive timeouts, one PR)

On #15331 (2026-12-19) Reviewer B timed out in rounds 2, 3 and 4 with the identical signature: page renders (devin-page.txt ~7k chars, heading=true) but summary/analysis_complete/view_results never become true within the 15-min cap. Round 1 on the SAME PR succeeded in ~2 min. Hypothesis: Devin's first-visit analysis completes and renders the results card, but re-analysis of a NEW HEAD never reaches the done state for the anonymous viewer (or the fetch script's done-signal selectors don't match the re-analysis UI). Operational consequence: treat B as round-1-only evidence on multi-round fix chains until this is fixed; don't burn 15 min per round. Action owed: report to the slang-pr-review-runner skill upstream (devin-fetch.sh done-signal selectors) — flagged in the round-4 combined report. Separately: the fleet flock starved my C run twice on this PR (r2 and r4, ~2h each, 6 wait calls, never acquired) — C's embedded-in-A clarity pass plus my own diff verification covered the gap; record C as skipped-with-reason in the combined report, not failed.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797705073864-devin-re-analysis-of-a-new-head-never-completes-3-.md`_
