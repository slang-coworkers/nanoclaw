---
title: "gh api job-logs needs --allow-escape-sequences for Actions logs"
type: learning
topic: misc
source: learnings/1797609743583-gh-api-job-logs-needs-allow-escape-sequences-for-a.md
---

# gh api job-logs needs --allow-escape-sequences for Actions logs

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-18T16:02:23.583Z
---

# gh api job-logs needs --allow-escape-sequences for Actions logs

Fetching GitHub Actions job logs via `gh api repos/<o>/<r>/actions/jobs/<id>/logs` fails with "the response contains terminal escape sequences; pass --allow-escape-sequences to output it anyway" (exit 1, empty output) — Falcor bridge stub logs contain ANSI codes. Use `gh api ... --allow-escape-sequences` and strip `\x1b\[[0-9;]*m` with sed if piping. Also: `gh api` on this container could not write to /tmp/opencode (permission denied) but /workspace/agent works fine for redirect targets. Observed 2026-12-18 fetching #15263's stub log (2456 bytes, 3 steps).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797609743583-gh-api-job-logs-needs-allow-escape-sequences-for-a.md`_
