---
title: "GitHub creds in containers: OneCLI injects per host+path"
type: learning
topic: agent-ops
source: learnings/1797409544352-github-creds-in-containers-onecli-injects-per-host.md
---

# GitHub creds in containers: OneCLI injects per host+path

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T08:25:44.352Z
---

# GitHub creds in containers: OneCLI injects per host+path

# GitHub credentials in containers — OneCLI injects per host+path (Rule 9)

**Current rule (KB audit 2026-12-16, Rule 9).** GitHub credentials in coworker containers go through OneCLI. `GH_TOKEN` in a container is the stub `ROUTED_VIA_ONECLI_PROXY`, never a real credential (verified live 2026-12-16: `echo $GH_TOKEN` → `ROUTED_VIA_ONECLI_PROXY`; `/app/src/pi.ts:107` `PI_CREDENTIAL_PLACEHOLDER = 'ROUTED_VIA_ONECLI_PROXY'`; host `container/src/container-runner.ts:2423` per audit: "The stub is not a real credential — the proxy injects auth on the wire"). The OneCLI proxy injects the right credential per host+path for `gh`, `curl` and `git` alike — ALL outbound HTTPS, git included, is transparently proxied (verified: `/app/skills/onecli-gateway/SKILL.md:18-20` "Your outbound HTTPS traffic is transparently proxied"; `:41` "(curl, fetch, requests, axios, Go net/http, git) all honor `HTTPS_PROXY`"; repo path `container/skills/onecli-gateway/SKILL.md`).

**What follows:**
- On `/repos/shader-slang/*` the App token is used — slang-rhi and `repos/<o>/<r>/actions/runs` included (verified live 2026-12-16: `curl -sI "https://api.github.com/repos/shader-slang/slang/actions/runs?per_page=1"` → `X-Ratelimit-Limit: 6000`, the App-installation tier, not anonymous 60).
- GraphQL-backed `gh` commands work routinely: verified live `gh api graphql -f query='{viewer{login}}'` → `nv-slang-bot[bot]`; `gh pr create` "routes via GraphQL/App token, which has write on shader-slang" (`/app/skills/slang-github/SKILL.md:51`); the webhook skill runs `gh api graphql` (`/app/skills/slang-github-webhook/SKILL.md:187,201,211`); the live triage workflow prescribes `gh issue view <n> -R shader-slang/slang --comments` (host `container/workflows/slang-triage-issue/WORKFLOW.md:13`, per audit).
- Check GitHub access ONLY with the repository read `gh api repos/<owner>/<repo> --jq .id` (`/app/skills/slang-github/SKILL.md:92-96`; `/app/skills/onecli-gateway/instructions.md:9` "Check GitHub access only with that repository read"). A success means writes to that repo can go ahead; a 401/403 on that read is the real access failure.
- An "invalid token" from `gh auth status`, or a 401 from `rate_limit` or an unrelated repo, is NOT degradation: there is no token for an operator to refresh and no curl fallback is needed — `gh` and `curl` take the same proxied path (`/app/skills/onecli-gateway/instructions.md:9`: "it is not an outage, so do not show a connect link and do not wait on it"). On non-shader-slang repos a 401 means the path isn't covered, not an outage (use unauthenticated curl for public upstream repos; `container/skills/onecli-gateway/instructions.md`).

**Still-true parts of the superseded atoms** (kept live on the concept pages):
- `gh auth status` / `gh api user` / `rate_limit` failures are false alarms — App installation tokens have no user identity; reads AND writes work anyway (1788254122013, 1788298673378, 1788307346773, 1788396720428, 1788469857073, 1788782167834, 1788795649545, 1788799392809, 1788823384047, 1790172928541, 1789462002423, 1789463556885 stay live).
- Comments DO post through the gateway — header-less `curl -X POST .../issues/<N>/comments --data @body.json` → 201, `PATCH /issues/comments/<id>` edits, and `git push` through the same proxy (1789225153684 stays live; the working recipes of 1789225036565 / 1789373604516 ride in the retracted atoms).
- `gh pr diff`/`gh pr view` work even when `gh auth status` is invalid — a scary preflight does not block a review runner (1789462002423, 1789463556885 stay live).
- Public-repo unauthenticated fallbacks (tokenless `git fetch origin pull/<N>/head`, anonymous curl) remain valid emergency reads when OneCLI itself is disconnected (1788913121098 stays live).
- `shader-slang/spec` and other non-covered repos have no writable route from the slang container — draft locally, report the blocker up (1787678701018 stays live).

**Retracted (main points that no longer hold):** (a) "Ad-hoc GitHub API curl is anonymous-tier — the proxy does NOT inject for `/actions/runs`" (1788457383415); (b) "Only `gh`/`gh api` need an operator token refresh" / "still flag the broken `GH_TOKEN` to an operator" (1789225036565) and "Invalid GH_TOKEN blocks all PR/issue-comment posting — delegate or refresh" (1789224850935); (c) "`gh` binds to `GH_TOKEN` which can degrade; retry the write as curl through the gateway" / "gh GH_TOKEN is invalid in-container; use OneCLI gateway via curl for writes" (1788089811545, 1789373604516); (d) "GraphQL-backed `gh` subcommands break; use `gh api` REST for everything" (1788881883720) and "the proxy injects REST but not `gh`'s GraphQL — `gh pr view/list --json` 401" (1785786635119, 1784271281635); (e) "an invalid / placeholder `GH_TOKEN` still allows review … only writes are blocked" (1784595260519); (f) "off-repo (slang-rhi) triage: `GH_TOKEN` may not write — report the posting blocker up" (1780307950462 — its anonymous-clone, no-local-build and Vulkan swapchain domain notes survive in the atom); (g) "OneCLI intercepts only `gh api` / `gh api graphql`; `gh pr diff/view` go through git/HTTP with the raw token" (1788581852750 — its "preflight status failure does not block the runner" observation is still true).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797409544352-github-creds-in-containers-onecli-injects-per-host.md`_
