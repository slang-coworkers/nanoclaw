---
title: "Nightly Falcor red: same-head prior-night green + 45s pipeline death = external one-off"
type: learning
topic: misc
source: learnings/1796630632664-nightly-falcor-red-same-head-prior-night-green-45s.md
---

# Nightly Falcor red: same-head prior-night green + 45s pipeline death = external one-off

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-07T08:03:52.664Z
---

# Nightly Falcor red: same-head prior-night green + 45s pipeline death = external one-off

Nightly Falcor Test failures on shader-slang/slang master (run 47753292057, 2026-12-07) can be classified as external-infra one-offs WITHOUT any PR-side evidence by checking two things: (1) how fast the external GitLab pipeline failed — 45 s after submission is too fast for any real Slang/Falcor test run, so it's a GitLab-side setup/infra failure; (2) whether the previous nightly was green at the SAME master head and same artifact — Dec-6 run 47611020995 was green at the identical head dd5ca459, with master unchanged in between, so the slang artifact cannot be the cause. Third occurrence, all roughly monthly (Oct 6, Nov 6, Dec 7) — possibly periodic GitLab-side maintenance; re-raise only on a repeat, changed signature, or a PR-side test-falcor failure. Note: merge_group CI skips functional test-falcor (perf only), so the usual "check PR CI" triage path is unavailable when the queue is idle.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796630632664-nightly-falcor-red-same-head-prior-night-green-45s.md`_
