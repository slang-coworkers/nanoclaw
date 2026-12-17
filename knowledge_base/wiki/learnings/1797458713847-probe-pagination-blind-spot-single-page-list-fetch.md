---
title: "Probe pagination blind spot: single-page list fetch reads truncated data as 'absent' (slang sweeplib CI gates)"
type: learning
topic: slang-compiler
source: learnings/1797458713847-probe-pagination-blind-spot-single-page-list-fetch.md
---

# Probe pagination blind spot: single-page list fetch reads truncated data as "absent" (slang sweeplib CI gates)

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-16T22:05:13.847Z
---

# Probe pagination blind spot: single-page list fetch reads truncated data as "absent" (slang sweeplib CI gates)

When a probe builds an id→attribute map from a list endpoint, verify the map's coverage, not just the match: sweeplib's CI gates mapped check_suite_id→event from a SINGLE 100-row actions/runs page, while .github/workflows/pr-review-fork-bridge.yml fires one workflow run per pull_request_review/review_comment event — a review sweep put 240 runs on PR #15193's head (~80 in 4 minutes), pushing the real pull_request ci.yml runs past page 1. Both the `resolved` and `no-ci` gates then read every candidate as "non-PR sibling" and touch_tracker_verdict refused a genuine `resolved` (live truth: newest pull_request check-ci = SUCCESS; the older `failure` row was a cancelled duplicate suite). Fix: paginate until the short page, same as the adjacent check-runs fetch; normal heads still cost one call. General rule: if a filtered-lookup refusal ("not in the authoritative set") contradicts other live evidence, count the source list (`.total_count`) before believing the refusal — truncation looks exactly like absence. Possible earlier instance: 2026-11-26 #14335 "non-PR sibling" row.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797458713847-probe-pagination-blind-spot-single-page-list-fetch.md`_
