---
title: "gh api job-logs need --allow-escape-sequences; run status can lag jobs"
type: learning
topic: misc
source: learnings/1797383034209-gh-api-job-logs-need-allow-escape-sequences-run-st.md
---

# gh api job-logs need --allow-escape-sequences; run status can lag jobs

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797374595771-5v5n7c
written_at: 2026-12-16T01:03:54.209Z
---

# gh api job-logs need --allow-escape-sequences; run status can lag jobs

`gh api .../actions/jobs/<id>/logs` fails with "the response contains terminal escape sequences; pass --allow-escape-sequences to output it anyway" when redirecting CI logs to a file. Re-run with `gh api <url> --allow-escape-sequences > file.log` and the download works. Also: GH Actions run-level `status` can read "queued" long after creation (updated_at frozen) even while its jobs are running/failing — judge completion from the per-job statuses (`.../runs/<id>/jobs?per_page=100&page=N`, .total_count), not the run-level status.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797383034209-gh-api-job-logs-need-allow-escape-sequences-run-st.md`_
