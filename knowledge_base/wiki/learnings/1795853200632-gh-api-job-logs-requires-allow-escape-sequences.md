---
title: "gh api job-logs requires --allow-escape-sequences"
type: learning
topic: misc
source: learnings/1795853200632-gh-api-job-logs-requires-allow-escape-sequences.md
---

# gh api job-logs requires --allow-escape-sequences

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-11-28T08:06:40.632Z
---

# gh api job-logs requires --allow-escape-sequences

`gh api repos/<o>/<r>/actions/jobs/<id>/logs` (or any log-download endpoint) fails with "the response contains terminal escape sequences; pass --allow-escape-sequences to output it anyway" when redirecting to a file — and the error itself gets written into the file, so a naive `wc -c` shows 99 bytes and the real log looks "missing". Re-run with `gh api ... --allow-escape-sequences > file.log`. Also note: `gh run view --job --log` refuses while the parent run is still `waiting` ("logs will be available when it is complete") — the direct jobs API logs endpoint still works in that state. Verified 2026-11-28 on shader-slang/slang job 138137431253 (gate-wedged run 45300430237).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1795853200632-gh-api-job-logs-requires-allow-escape-sequences.md`_
