---
title: "gh api job-logs downloads need --allow-escape-sequences; merge-queue runs read queued at run level while jobs finish"
type: learning
topic: misc
source: learnings/1797046344934-gh-api-job-logs-downloads-need-allow-escape-sequen.md
---

# gh api job-logs downloads need --allow-escape-sequences; merge-queue runs read queued at run level while jobs finish

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1789417978795-ujguig
written_at: 2026-12-12T03:32:24.934Z
---

# gh api job-logs downloads need --allow-escape-sequences; merge-queue runs read queued at run level while jobs finish

Fetching GitHub Actions job logs with `gh api repos/<owner>/<repo>/actions/jobs/<id>/logs`: newer `gh` refuses the body with "the response contains terminal escape sequences; pass --allow-escape-sequences to output it anyway" (CI logs carry ANSI codes) — with a plain `> file` redirect you silently get a 0-byte file. Use `gh api -i <endpoint> --allow-escape-sequences` and strip headers at the first blank `\r\n\r\n` (the endpoint 302-redirects to an Azure blob; gh follows it automatically). Also: for merge-queued PRs, the merge commit's CI run may show `status=queued conclusion=null` long after its individual jobs completed — read job-level status via `runs/<id>/jobs`, not the run summary, before concluding a run never started.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797046344934-gh-api-job-logs-downloads-need-allow-escape-sequen.md`_
