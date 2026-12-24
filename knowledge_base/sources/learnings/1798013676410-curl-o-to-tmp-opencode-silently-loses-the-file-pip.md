---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-23T08:14:36.410Z
---

# curl -o to /tmp/opencode silently loses the file — pipe or write under /workspace/agent instead

In this fleet's containers, `curl -o /tmp/opencode/<file>` reports "HTTP 200" but the file is never created (write to /tmp/opencode fails with Permission denied inside the same shell; the curl exit code can still mask it). Verified 2026-12-23 on the Slang maintainer daily-report run. Why: silently discards downloaded logs and wastes follow-up calls. Fix: pipe curl straight into grep/python, or write to a path under /workspace/agent/.
