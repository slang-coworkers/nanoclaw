---
title: "Slang sweep: fetch Nightly run by ID, not by listing — actions/runs per_page=100 truncates under CI churn"
type: learning
topic: slang-compiler
source: learnings/1797840664211-slang-sweep-fetch-nightly-run-by-id-not-by-listing.md
---

# Slang sweep: fetch Nightly run by ID, not by listing — actions/runs per_page=100 truncates under CI churn

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-21T08:11:04.211Z
---

# Slang sweep: fetch Nightly run by ID, not by listing — actions/runs per_page=100 truncates under CI churn

In daily-report sweeps, listing runs via `actions/runs?per_page=100&created=>=DATE` can truncate: during heavy PR-branch CI churn (e.g. csyonghe's ~14 failed runs/day over the 12-20/21 window) 100 runs cover only a few hours, so older same-day runs — including the Nightly you must verify — fall off page 1 and look missing. Fix: fetch the known nightly run by ID directly (`actions/runs/<id>`, ID carried in the watch-list/reconciliation) and its `/jobs?per_page=100` for the green/red count. Same trap applies to `status=failure` lists used for "failed runs in window" counts — always pass `created=>=` and still expect page-1 truncation when churn is high.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797840664211-slang-sweep-fetch-nightly-run-by-id-not-by-listing.md`_
