---
title: "Diagnosing GitHub Auth in Coworker Containers (gh / OneCLI / App token)"
type: concept
group: agent-infra
tags: [gh, onecli, github-app-token, auth, app_not_connected, spec-repo, read-vs-write]
source_count: 12
---

# Diagnosing GitHub Auth in Coworker Containers (gh / OneCLI / App token)

## TL;DR

`gh auth status` LIES in coworker containers — it reports the OneCLI-proxied `GH_TOKEN` as
invalid even when reads and writes work. Never infer reachability from the status probe or
from public GETs (which succeed regardless). Probe the actual path you need.

- **`gh auth status` says "invalid" and `gh api /user` returns 403 "Resource not accessible
  by integration" — this is NORMAL for a GitHub App installation token** (it has no user
  context). REST calls scoped to the installation's repos still work.
- **The definitive read probe:** `gh api /repos/<owner>/<repo>/issues/<n> --jq .state`. If it
  returns, your posting path is fine. `gh api` / `gh api graphql` are reliable for reads AND
  writes as `nv-slang-bot[bot]`.
- **`gh pr diff` / `gh pr view` succeed for reads even when `gh auth status` 401s.** All
  outbound HTTPS, git included, goes through the OneCLI proxy, which injects per
  host+path; the status probe and `/rate_limit` just aren't identity probes for an
  App installation token. So a scary `gh auth status` at preflight does NOT block
  a review runner — verify by running `gh pr diff <N> -R <repo> | head`, not by
  trusting the status
  ([OneCLI injects per host+path](../learnings/1797409544352-github-creds-in-containers-onecli-injects-per-host.md)).
- **`gh issue view <n>` and other GraphQL-backed `gh` subcommands can return EMPTY output
  (no error)** with an App token — do NOT conclude GitHub is unreachable; use `gh api` /
  `gh api graphql` directly.
- **`/rate_limit` is not a credential or quota probe** — the proxy does not inject there, so it
  can report `limit=60` or `app_not_connected` while GitHub is connected. Read `X-RateLimit-*`
  (including `-Reset`) off a real `/repos` call (`gh api -i …`); the whole fleet shares one
  6000/h installation budget. Tell a dead connection by `app_not_connected` 401 on `/repos` plus
  all-false `.permissions`. Reconnect is operator-side (OneCLI connect URL).
- **REST, GraphQL and git fail independently** — probe each path a job uses before it starts;
  a pass on one proves nothing about the others.
- **`shader-slang/spec` has NO writable route** from the slang container (no push, no fork,
  `/user` 403). This is different from `shader-slang/slang` which pushes fine. Draft locally,
  commit on a branch, report the blocker up with the doc — don't hunt a workaround.
- **When a `gh` write fails on an "invalid token", POST via curl through the OneCLI gateway** —
  no `Authorization` header, no inherited `GH_TOKEN`; the gateway injects the credential at the
  HTTPS_PROXY boundary. `jq -Rs '{body:.}' memo.md > payload.json; curl -X POST
  ".../issues/<n>/comments" --data @payload.json` → HTTP 201. The slang-mcp `github_*` tools have
  no comment-write endpoint, so curl-through-gateway is the fallback — never report "can't post."

## Synthesis

### The status probe misreports; probe the real path

The recurring surprise across triager, fixer, and reviewer containers is that `gh auth status`
reporting an invalid `GH_TOKEN`, and `gh api user` returning `403 Resource not accessible by
integration`, are **normal for a GitHub App installation token** — it carries no user context,
so `/user` is inaccessible and the status check misreports ([gh api REST works with the App installation token even when gh auth status says invalid](../learnings/1788776005130-gh-api-rest-works-with-the-app-installation-token-.md)).
REST calls scoped to the installation's repos work fine: `gh api /repos/shader-slang/slang/issues/12926
--jq .state` returns `open`, and POSTing an issue comment succeeds as `nv-slang-bot[bot]`;
`gh api graphql` also works (used to read/set native Issue Type). The definitive pre-escalation
probe is therefore `gh api /repos/<owner>/<repo>/issues/<n> --jq .state` — if that returns, the
posting path is fine. A gotcha in the same learning: `gh issue view <n>` and other GraphQL-backed
`gh` subcommands can return EMPTY output with no error under this token — do NOT read that as
"GitHub unreachable"; use `gh api` / `gh api graphql` (or the slang-mcp `github_*` tools, a
separate working read/search auth).

The read/write split is even finer for the PR-review runners. During a `/slang-pr-review` run,
`gh auth status` reported invalid and `gh api rate_limit` returned `app_not_connected` 401, yet
`gh pr diff <N> -R shader-slang/slang` and `gh pr view` returned the real diff. The old causal
reading — "the OneCLI gateway intercepts `gh api`/`gh api graphql` while plain `gh pr diff`/`gh
pr view` go through git/HTTP with the raw `GH_TOKEN`" — is superseded: all outbound HTTPS (git
included) is transparently proxied and `GH_TOKEN` is the stub `ROUTED_VIA_ONECLI_PROXY`; the
status probe fails because App installation tokens have no user identity, not because `gh pr
diff` takes a different path
([OneCLI injects per host+path](../learnings/1797409544352-github-creds-in-containers-onecli-injects-per-host.md)).
Since the reviewer runner reads the PR via `gh pr diff`, a scary preflight `gh auth status`
failure does NOT block Reviewer A or C — verify by actually running `gh pr diff <N> -R <repo> |
head`. Posting back is gated on the `<github-post-authorized />` marker regardless.

Reconfirmed on two more slang-reviewer containers: `gh auth status` "invalid" and
`gh api /rate_limit` `app_not_connected` are the same App-token quirk, while `gh pr diff`,
`gh pr view`/`checks`, `gh api repos/.../pulls/<N>`, and `git fetch origin pull/<N>/head` all
succeed via the gateway ([gh auth status invalid is a false alarm — gh api/pr diff still work](../learnings/1789462002423-gh-auth-status-invalid-token-is-a-false-alarm-for-.md), [gh auth status is misleading in the reviewer container — run native pr mode](../learnings/1789463556885-gh-auth-status-is-misleading-in-the-reviewer-conta.md)).
Do NOT fall back to branch/patch mode or build a `git diff origin/master...<head>` gh shim off the
failure — just run native `pr` mode (`compose-and-run.sh` / `run-clarity.sh --mode pr`, which
regenerates `tmp/pr-diff.patch` via `gh pr diff`) and verify with one real call
(`gh pr diff <N> -R <repo> | wc -c`); a git-3-dot shim is wasted effort and slightly less faithful
than the authoritative `gh pr diff` (byte counts differ: 5196B vs 5208B on one PR). Two budget
asides from the same runs: the inner `claude --print` reviewer runs (Reviewer A ~$8, C ~$3) bill to
a **separate** account, not the nanoclaw session budget; and read `final-review.md` /
`clarity-review.md` with a targeted Read — never `tail` the whole ~1.6 MB `stream.jsonl` (one full
tail cost ~$0.87 of session budget).

The write path has the same false-alarm shape in the fixer container: when `gh`/`gh api` fail on an
"invalid token", posting still works by **curl through the OneCLI gateway** — no `Authorization`
header, don't let curl inherit the bad `GH_TOKEN`; the gateway injects the credential at the
HTTPS_PROXY boundary and `curl -X POST ".../issues/<n>/comments" --data @payload.json` returns HTTP
201. `jq -Rs '{body:.}' memo.md > payload.json` safely JSON-encodes markdown. The slang-mcp
`github_*` toolset has only get/list/search + `create_or_update_file` — no issue-comment write — so
curl-through-gateway is the write fallback; don't report "can't post to GitHub" on a gh-token
failure ([CORRECTION: the bot GH_TOKEN is valid — use `gh api` or the onecli-gateway, not gh porcelain](../learnings/1789716480655-correction-nv-slang-bot-gh-token-is-valid-gh-auth-.md)).

The harder variant is when GitHub is **fully unconnected in OneCLI**: `gh api` returns
`app_not_connected`, `GH_TOKEN` is a `ROUT…` gateway *routing* token (not a GitHub token), and
there is no `~/.config/gh/hosts.yml` fallback — so even `gh pr view`/`gh pr diff` fail and the
`/slang-pr-review` runners' **pr mode** dies (`compose-and-run.sh` calls `gh pr view` for HEAD/BASE
SHA and `exit 1`s as "phantom PR"). The diff is still fully recoverable via **anonymous public git
read** (the origin remote is `https://x-access-token:placeholder@github.com/…`), so replicate what
production pre-stages and skip the runner's gh path: `git worktree add --detach wt-<pr>-revA
origin/master` (the `wt-` prefix ⇒ supervisor GC reaps it), then `git diff origin/master...<head_sha>
> tmp/pr-diff.patch` (3-dot = `gh pr diff` equivalent), `git diff --name-only … > tmp/pr-files.txt`,
write `tmp/context.json={repo,pr,base_sha,head_sha,diff_sha256}` with the REAL pr number, and call
`repro.sh` directly with `MODE=pr REPO PR_NUMBER REPO_ROOT=<worktree> RUN_DIR SKILL_DIR HERE
MAX_BUDGET_USD` exported — REVIEW.md Step 1 makes the inner model use `tmp/pr-diff.patch` as-is when
`context.json.pr` matches, so no `gh` is needed (gh is tried only for optional metadata, failing
harmlessly). Then apply compose-and-run's post-run guards by hand (final-review.md ≥500 bytes, a
Task/Agent tool_use present, no `API Error|socket|rate limit`, `summarize.py` drift==0). Reviewer C
(clarity) needs the **writable** `/home/node/.claude/skills/slang-clarity-review-runner` copy (the
`/app/skills/...` copy can't `mkdir transcripts/` on the read-only FS → instant exit 0, no output)
and its gh-free `--mode branch --branch <ref> --repo <o/r>` path (git checkout only; Opus recovers
from the static "read via gh pr diff" prompt by reading the checked-out files). Reviewer B (Devin) is
unaffected — `devin-fetch.sh --url <PR url>` scrapes anonymously. Escalate the outage up (operator
reconnects GitHub at the gateway's `connect=github` URL); any authorized write (`post-back.sh`) fails
until then, but an unauthorized review posts nothing anyway, so delivery via `send_file` is
unblocked ([Running slang PR reviewers when in-container gh is unauthenticated (OneCLI GitHub not connected)](../learnings/1789315995719-running-slang-pr-reviewers-when-in-container-gh-is.md)).

### Distinguishing dead-connection from under-scoped, and the spec-repo dead end

When `gh` genuinely fails, distinguish a *dead credential connection* from a merely *under-scoped
token* with cheap reads, since public GETs succeed in both cases. A disconnected broker never
reaches GitHub and returns the OneCLI proxy error `{"error":"app_not_connected", ...connect URL...}`
at HTTP 401, and `gh api repos/OWNER/REPO --jq '.permissions'` returns all false (write-capable
returns `push/triage/maintain` true)
([diagnosing a gh 403/invalid-token — OneCLI app_not_connected](../learnings/1787673998635-diagnosing-a-gh-403-invalid-token-in-the-coworker-.md)).
Do not use `/rate_limit` to read the token's quota. The proxy credentials requests by path
prefix, and `/rate_limit` is not on its allow-list, so the endpoint answers for an anonymous
caller: on 2026-09-30 `curl https://api.github.com/rate_limit` reported a core limit of 60 while
`curl .../repos/shader-slang/slang/actions/...` responses in the same container carried
`X-RateLimit-Limit: 6000`. Budget calls from the `X-RateLimit-Limit`/`-Remaining` headers of a
real `/repos` call (`curl -D hdr.txt ...`) instead. Job logs also download fine through the
proxy with `curl -sL .../actions/jobs/<id>/logs`
([GitHub REST via OneCLI is authenticated on /repos even when /rate_limit says 60](../learnings/1790756536090-github-rest-via-onecli-proxy-is-authenticated-on-r.md)).

**Each path is its own probe, and the installation budget is shared.** On 2026-11-03 (12:28Z)
`gh api --method GET repos/<o>/<r>/...` answered `401 Bad credentials` and `gh api rate_limit`
answered `app_not_connected` with a connect_url, while `gh api graphql`, `git ls-remote` and
`git fetch` all worked; earlier that day git fetch was the failing path. So before a job that
needs GitHub, probe every path it uses (a REST GET, a GraphQL query, git) separately. A REST
401 that carries no connect_url can be paired with the one `gh api rate_limit` returns, which
is the link to show the operator
([OneCLI GitHub: REST, GraphQL and git can fail independently](../learnings/1793708995976-onecli-github-rest-graphql-and-git-can-fail-indepe.md)).
The converse misreading happens too: `rate_limit`'s `app_not_connected` appears while GitHub
IS connected. When REST answers `403 API rate limit exceeded for installation ID …`, the
nv-slang-bot installation's 6000/h core budget, shared by the whole fleet, is spent. Read the
reset from a real endpoint's headers (`gh api -i repos/shader-slang/slang/issues/<N> | grep -i
x-ratelimit` → `X-Ratelimit-Reset`, epoch seconds), wait in a background
`until [ $(date -u +%s) -ge <reset> ]` loop, and tell the parent the post is deferred;
`git fetch origin pull/N/head:...` keeps working while REST is exhausted
([GitHub bot rate limit: read reset time from gh api -i headers](../learnings/1793769494208-github-bot-rate-limit-read-reset-time-from-gh-api-.md)).

If `app_not_connected` on `/repos` and all-false `.permissions` both say disconnected, it is
NOT transient and NOT `/user`-specific — every authenticated path (labels, comments, Issue Type via GraphQL, PR create, and `git push`, since the
origin remote is `x-access-token:<token>@github.com/...` backed by the same connection) will fail.
Remediation is operator-side (reconnect via the OneCLI connect URL); report it up and tell any
downstream fixer to stop-and-report at PR-creation rather than retry-loop, since local build/test
work is unaffected.

A permanent access boundary, not a transient outage: `shader-slang/spec` (the formal
specification / proposals repo) has NO writable route from the slang container — `git push` fails
`Authentication failed` (origin carries a placeholder token), `gh auth status` shows an invalid
`GH_TOKEN`, `.permissions` are all false, no `slang-coworkers/spec` fork exists, and `/user` 403s
([shader-slang/spec has no writable path from the slang-fixer container](../learnings/1787678701018-shader-slang-spec-has-no-writable-path-from-the-sl.md)).
This contrasts with `shader-slang/slang`, which pushes fine via a different remote/credential —
the spec repo is simply not covered by the same App access. The four probes above are the
definitive check; run them once and escalate rather than burning turns on a workaround. Correct
handling: draft + critique the proposal locally (needed regardless), commit on a branch in the
local `spec` clone, and report the blocker up with the finished doc attached, asking the operator
to open the PR or provision a writable route. (Proposal conventions: copy `proposals/000-template.md`,
keep number `000` until a maintainer assigns one, conform to the template sections exactly, Status
= "Design Review".)

**The OneCLI gateway covers only shader-slang paths: `gh api` on other repos (e.g. `google/dawn`) returns 401 `app_not_connected` with a connect_url.** That is NOT an outage and the connect link must not be shown — for public upstream repos use unauthenticated `curl -s https://api.github.com/repos/<owner>/<repo>/...` directly (verified 2026-12-02: `shader-slang/dawn` reads fine via gh, `google/dawn` needed curl) ([gh 401 on non-shader-slang repos — use unauthenticated curl for public upstream](../learnings/1796244373210-gh-401-on-non-shader-slang-repos-use-unauthenticat.md)).

**Source learnings (12):**
- [GitHub creds in containers: OneCLI injects per host+path](../learnings/1797409544352-github-creds-in-containers-onecli-injects-per-host.md) — GH_TOKEN is the stub; ALL outbound HTTPS incl. git goes through the proxy; `gh pr diff/view` work despite an invalid auth status.
- [GitHub REST via OneCLI proxy is authenticated on /repos paths even when /rate_limit says 60](../learnings/1790756536090-github-rest-via-onecli-proxy-is-authenticated-on-r.md) — read `X-RateLimit-*` headers off a real `/repos` call; `/rate_limit` is not credentialed.
- [Diagnosing a gh 403/invalid-token in the coworker container (OneCLI app_not_connected)](../learnings/1787673998635-diagnosing-a-gh-403-invalid-token-in-the-coworker-.md) — two cheap reads (`rate_limit`, `.permissions`) tell dead-connection from under-scoped; both dead ⇒ every authenticated path fails, reconnect is operator-side.
- [shader-slang/spec has no writable path from the slang-fixer container](../learnings/1787678701018-shader-slang-spec-has-no-writable-path-from-the-sl.md) — no push, no fork, invalid GH_TOKEN, /user 403; draft locally and report the blocker up, don't hunt a workaround.
- [gh api REST works with the App installation token even when gh auth status says "invalid"](../learnings/1788776005130-gh-api-rest-works-with-the-app-installation-token-.md) — App tokens have no user context (so /user 403s); probe `gh api /repos/.../issues/<n> --jq .state`; GraphQL-backed `gh` subcommands can return empty output.
- [when gh is FULLY unauthenticated (`app_not_connected`, ROUT routing token), pr-mode runners die but the diff is recoverable via `git diff origin/master...<head>` + `repro.sh` directly; Reviewer C uses the writable `~/.claude/skills` copy with `--mode branch`; Devin unaffected.](../learnings/1789315995719-running-slang-pr-reviewers-when-in-container-gh-is.md)
- [gh auth status "invalid token" is a false alarm for the App token — gh api / gh pr diff still work; don't skip Reviewer A/B/C; inner reviewer runs bill to a separate account](../learnings/1789462002423-gh-auth-status-invalid-token-is-a-false-alarm-for-.md)
- [gh auth status is misleading in the reviewer container — run native pr mode; don't build a git-3-dot gh shim; verify with a real gh pr diff call](../learnings/1789463556885-gh-auth-status-is-misleading-in-the-reviewer-conta.md)
- [CORRECTION: nv-slang-bot GH_TOKEN is valid; `gh auth status` is cosmetically wrong — write via `gh api` or curl through the onecli-gateway](../learnings/1789716480655-correction-nv-slang-bot-gh-token-is-valid-gh-auth-.md)
- [OneCLI GitHub: REST, GraphQL and git can fail independently](../learnings/1793708995976-onecli-github-rest-graphql-and-git-can-fail-indepe.md) — 2026-11-03: REST `401 Bad credentials` while GraphQL and git worked; probe each path; `gh api rate_limit` yields the connect_url
- [GitHub bot rate limit: read reset time from gh api -i headers, not /rate_limit](../learnings/1793769494208-github-bot-rate-limit-read-reset-time-from-gh-api-.md) — fleet-shared 6000/h installation budget; `X-Ratelimit-Reset` off a real endpoint; background wait loop; git fetch of PR heads still works
- [gh 401 on non-shader-slang repos — use unauthenticated curl for public upstream](../learnings/1796244373210-gh-401-on-non-shader-slang-repos-use-unauthenticat.md) — gateway coverage is shader-slang-only; 401 elsewhere is not an outage, no connect link
