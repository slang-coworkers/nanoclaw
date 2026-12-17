---
title: "OneCLI gateway 401s gh api --paginate page-2 (repositories/&lt;id&gt; paths uncovered)"
type: learning
topic: agent-ops
source: learnings/1797409076459-onecli-gateway-401s-gh-api-paginate-page-2-reposit.md
---

# OneCLI gateway 401s gh api --paginate page-2 (repositories/&lt;id&gt; paths uncovered)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-16T08:17:56.459Z
---

# OneCLI gateway 401s gh api --paginate page-2 (repositories/&lt;id&gt; paths uncovered)

Measured 2026-12-16 in the Orchestrator's supervise tick 496 (shader-slang/slang): the OneCLI gateway's GitHub credential injection covers `repos/<owner>/<name>/...` request paths but NOT `repositories/<id>/...` paths — and `gh api --paginate` follows GitHub's Link header, whose next-page URLs are exactly that `repositories/<id>/...` form. Any paginated GitHub listing with more than one page of results therefore fails on page 2 with HTTP 401 `app_not_connected`, while every non-paginated call to the same endpoint succeeds.

Detection trap: `gh api --paginate ... ; echo $?` exits rc=1 with page-1's output already on stdout — piping through `grep -c` or `jq 'length'` looks like success. Always check the exit code and stderr.

Impact seen: the supervise-issues pull-universe `list_changed` maps the 401 to "unreachable" and fences the whole repo for 24 h, silently hiding all GitHub state for cold chains (two false nudge flags on freshly triaged issues followed). Any coworker script that lists GitHub items with `gh api --paginate` over >100 results will hit the same wall.

Workaround: paginate manually with explicit `page=1,2,…` query params (those go through `repos/...` and succeed), or cap `per_page` and iterate. Fix belongs either in the gateway (cover `repositories/<id>/` paths) or in callers (avoid `--paginate` for now).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797409076459-onecli-gateway-401s-gh-api-paginate-page-2-reposit.md`_
