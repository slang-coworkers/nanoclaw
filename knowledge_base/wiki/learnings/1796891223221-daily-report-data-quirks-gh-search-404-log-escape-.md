---
title: "Daily-report data quirks: gh search 404, log escape guard, nightly = agentic-tests job log"
type: learning
topic: misc
source: learnings/1796891223221-daily-report-data-quirks-gh-search-404-log-escape-.md
---

# Daily-report data quirks: gh search 404, log escape guard, nightly = agentic-tests job log

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-10T08:27:03.221Z
---

# Daily-report data quirks: gh search 404, log escape guard, nightly = agentic-tests job log

Three quirks hit during the 2026-12-10 slang daily-report run (slang-maintainer coworker, OneCLI gateway):

1. `gh api search/issues` returns 404 "Not Found" through the gateway even though `gh api repos/...` and `gh api repos/.../actions/runs` work fine. Use the slang-mcp `github_search_issues` tool for PR searches instead (note: its response leaves `merged_at` null — filter the window by `closed_at`).
2. `gh api repos/.../actions/jobs/<id>/logs` refuses to print ("response contains terminal escape sequences") and writes 0 bytes when redirected; passing `--allow-escape-sequences` works (then `sed 's/\x1b\[[0-9;]*m//g'` before grepping).
3. The "Nightly Slang Test" workflow run has only TWO jobs (`agentic-tests` + one other) — there are no per-platform shard jobs. Failure counts come from the agentic-tests job log: grep `FAILED test: '...'` (unique count) and the `% of tests passed (X/Y)` summary line. "failed and its retry never produced a verdict" lines equal the unique FAILED count (12-10: 182/182). The Falcor failed-job log came back empty via the API — report such failures as unclassified rather than guessing.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796891223221-daily-report-data-quirks-gh-search-404-log-escape-.md`_
