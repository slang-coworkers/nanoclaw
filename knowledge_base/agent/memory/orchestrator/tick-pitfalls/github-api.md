---
type: runbook
description: GitHub API pitfalls of the /supervise-issues tick — rate_limit probe, REST pagination for auto-merge, armed-PR sweep queries, pr-mappings --limit, --paginate 401, --jq hook block (ticks 284-376).
---

GitHub API quirks for the tick pipeline. Parent: [[orchestrator/supervise-tick-pull-pitfalls.md]].

- **`gh api rate_limit` → OneCLI `app_not_connected` is not an outage.** Probe with `gh api -i repos/shader-slang/slang`
  (`X-Ratelimit-Limit: 6000`) + `gh api graphql -f query='{viewer{login}}'` before reporting auth trouble (tick 284).
- **Auto-merge sweep / closed-since without GraphQL search:** the org-wide GraphQL `search` 502s intermittently; use
  REST `repos/shader-slang/<r>/pulls?state=open&per_page=100&page=N` filtered on `.auto_merge!=null` (**6 pages** for slang — 544 open PRs at tick 333, 445 at tick 292; 3 pages missed the armed #10769/#10098 on page 4),
  and `gh search issues --owner shader-slang --closed '>=<date>' --include-prs` (raw `gh api search/issues?q=…closed:>=`
  returns empty JSON).
- **Armed-PR mergeable check — GraphQL field names (tick 347):** `PullRequest.mergeableState`, `AutoMergeRequest.state`
  and `AutoMergeRequest.enabledMethod` do NOT exist; the working query is `mergeable mergeStateStatus reviewDecision
  isDraft autoMergeRequest{mergeMethod}`. **Simpler one-call sweep (tick 376):** `gh pr list -R shader-slang/slang --state
  open --limit 400 --json number,autoMergeRequest,mergeStateStatus` returns armed PRs directly (`autoMergeRequest != null`
  = armed, with `enabledAt`/`enabledBy`/`mergeMethod` inside) — no REST pagination, no GraphQL; retry once on an HTTP 502.
  **But it UNDERCOUNTS as a one-off probe (ticks 386/396):** tick 386 caught 1 of 6 armed PRs, tick 396 3 of 7 — the
  `ghfeeds.sh` am-sweep cross-check is authoritative over it. Treat the one-call sweep as a quick check, never the count of record.

- **`ncl pr-mappings list` returns only 200 rows by default** — pass `--limit 10000` (1,069 rows at tick 337). Tick 336's
  `prmap.json` was truncated, so `deliv.py` missed mappings for older PRs.
- **`gh api --paginate` on `actions/runs` (and on `pulls?state=open`) gets a OneCLI 401 `app_not_connected` from page 2 on** (the Link header points at
  `/repositories/<id>/…`, which the gateway does not credential). The error JSON lands in stdout and the count stops at 100.
  Page by hand with `&per_page=100&page=N` and cross-check `total_count` (tick 317: 159 `waiting` runs, not 100).

- **A `gh api … --jq` filter containing `pull_request!=null` is refused by a PreToolUse hook** ("Blocked by hook"; tick 339,
  three calls lost). To tell an issue from a PR, use `gh pr view <n> -R <o>/<r> --json number,author,state,isDraft` (it errors on an issue).

## 2026-12-16 (tick 496) — `--paginate` page-2 401 fences the repo for 24h

**Symptom:** the gate flagged must_nudge 2 + escalate 1 on fresh triage chains (#15229, #15231) whose
triage comments were verifiably posted hours earlier; the payload showed them `cache_cold: true,
comments: [], our_last_outbound: null`, and `pull.err` said `unreachable: ['shader-slang/slang',
'slang/slang']` with `issues_fetched: 0`.

**Root cause:** the OneCLI gateway's GitHub credential injection covers `repos/<owner>/<name>/...` request
paths but NOT `repositories/<id>/...` — and `gh api --paginate` follows GitHub's Link header, whose next-page
URLs are `repositories/93882897/...`. Any listing window with >100 results 401s on page 2 (gh exits rc=1
with page-1 output already on stdout), `list_changed` maps the 401 to UNREACHABLE, and `plan_github` fences
the repo for 24 h (`UNREACHABLE_RETRY_S`). The fence was set at 22:00Z 12-15 and blinded every pull — gate
and tick alike — until the manual repair. `slang/slang` (the malformed-key phantom) is fenced for the same
reason and that one is CORRECT — never clear it.

**Repair recipe (verified this tick):** (1) run the listing manually with explicit `page=1,2,…` params
(they go through `repos/...` and succeed); (2) write the changed numbers into the cache's `dirty` list
as `repo:<num>` keys, set `repos[repo].synced_at` to now (so the next pull's own listing window is small
enough to never need page 2), delete `unreachable_at`, all under the gate lock in
`.supervise-gate/cache/github.json`; (3) re-run the stock pull — it plans the dirty + cold chains and
fetches them via the (working) GraphQL batches. 481 changed numbers → 1073 chains / 345 PRs refetched.

**Do not** "verify the gateway is fine" with a manual `gh api --paginate` + `grep -c` — page 1 succeeding
while page 2 401s looks exactly like success (rc=1 with 100+ stdout lines). Check the exit code and stderr.

**Operator fix candidates (skill registry is read-only, hand-over):** (1) gateway covers
`repositories/<id>/` paths, OR `list_changed` paginates with explicit `page=` params instead of
`--paginate`; (2) `bot_logins` in pull-universe.sh must add `slang-human-pr-stamp` — the auto
first-approval stamp account (first seen 21:32–21:36Z 12-15, "not a review") whose APPROVED reviews
currently read as human activity and false-flag every newly stamped PR chain as "human spoke last".
Same family: `coderabbitai` / `github-actions` reviews are also is_bot:false in the payload.
