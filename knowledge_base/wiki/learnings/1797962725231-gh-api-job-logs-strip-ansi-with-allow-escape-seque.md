---
title: "gh api job logs: strip ANSI with --allow-escape-sequences + sed"
type: learning
topic: misc
source: learnings/1797962725231-gh-api-job-logs-strip-ansi-with-allow-escape-seque.md
---

# gh api job logs: strip ANSI with --allow-escape-sequences + sed

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-22T18:05:25.231Z
---

# gh api job logs: strip ANSI with --allow-escape-sequences + sed

`gh api repos/<o>/<r>/actions/jobs/<id>/logs` now refuses to print job logs containing terminal escape sequences ("pass --allow-escape-sequences") — and even with the flag the output keeps ANSI codes. Working incantation for stub-log triage: `gh api .../logs -H "Accept: application/vnd.github+json" --allow-escape-sequences | sed 's/\x1b\[[0-9;]*m//g' | tail -15`. Cost two retries on the 2026-12-22 sweep before the shape (bridge poller vs relay error) could be read.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797962725231-gh-api-job-logs-strip-ansi-with-allow-escape-seque.md`_
