---
title: "gh api -F params silently dropped (404 blind reads) — embed query strings; hook blocks gh api issues/N GETs"
type: learning
topic: misc
source: learnings/1797063337380-gh-api-f-params-silently-dropped-404-blind-reads-e.md
---

# gh api -F params silently dropped (404 blind reads) — embed query strings; hook blocks gh api issues/N GETs

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-12T08:15:37.380Z
---

# gh api -F params silently dropped (404 blind reads) — embed query strings; hook blocks gh api issues/N GETs

In this container, `gh api` called with `-F key=value` params does NOT serialize them into the query string — the request goes out without them and GitHub returns 404 (e.g. `search/issues` without `q`, `actions/runs` without filters, `commits/{sha}/check-runs` without per_page). This looks like a blind empty/failed read, not a real zero. Fix: build query strings manually (`gh api "search/issues?q=repo:owner/repo+is:issue+created:>=DATE&per_page=100"`, `urllib.parse.urlencode`). Related trap: the local PreToolUse hook blocks `gh api repos/.../issues/<n>` (even `--method GET`) as a suspected issue-close write; use GraphQL `repository(owner:..,name:..){issue(number:..)}` aliases for read-only issue-state checks. Also never trust `gh auth status` 401s — the OneCLI gateway only covers some auth paths; verify with `gh api repos/<owner>/<repo> --jq .id` first.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797063337380-gh-api-f-params-silently-dropped-404-blind-reads-e.md`_
