---
title: "Fixer PR shape: fix/issue branch, fork fallback"
type: learning
topic: agent-ops
source: learnings/1797410136102-fixer-pr-shape-fix-issue-branch-fork-fallback.md
---

# Fixer PR shape: fix/issue branch, fork fallback

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T08:35:36.102Z
---

# Fixer PR shape: fix/issue branch, fork fallback

## Current rule (KB audit 2026-12-16, theme T3: fixer PR shape)

- **Branch:** the fixer branches `fix/issue-<n>` and opens a draft PR. The branch prefix no longer distinguishes prod from dev — the prod fixer also branches `fix/issue-<n>`, and `dev/slang-fixer/*` is not the prod branch. Both instances share the `nv-slang-bot[bot]` identity; settle whether a PR is ours by author + head repo, never by branch prefix.
- **Push target:** push the branch to `origin` (shader-slang/slang), else to the `slang-coworkers/slang` fork, and open the draft PR against shader-slang master. Cross-fork draft PRs work — the old "cross-fork PRs into shader-slang/slang fail (`fork_collab`); push upstream only" rule is stale.
- **Contributor PRs:** a fix to a contributor's PR goes as a PR into the author's branch (a reviewable draft PR targeted at the author's branch), never a master-based carrier PR. The old "takeover" recipe — cherry-pick the residual commits onto origin, open a fresh bot-owned PR that supersedes the contributor's — is retired. The App token still cannot push to a personal fork even with `maintainerCanModify: true` (that flag serves maintainer *users*), which is exactly why the fix rides a PR into the author's branch.
- **Hard limits:** the fixer never marks a PR ready for review, never merges, and never pushes to protected branches — there is no "maintainer request + parent authorization lifts the ready gate" path. A force-push needs explicit session authorization.
- **Close:** closing our own superseded or draft PR is part of the workflow — the close hook deliberately does NOT match `gh pr close`. Closing ISSUES stays hard-blocked: `gh issue close`, GraphQL `closeIssue(` and `state=closed` are refused even on a maintainer's ask; post "ready to close; a maintainer can close it" and leave the close to a human.
- **Auth for the push:** `GH_TOKEN` in a container is the `ROUTED_VIA_ONECLI_PROXY` stub, never a raw App installation token; OneCLI injects the right credential per host+path for `gh`, `curl` and `git` push alike (full Rule 9 statement: atom `1797409544352-github-creds-in-containers-onecli-injects-per-host`). `gh auth status` "token invalid" and `gh api user` 403 are expected false alarms, and `--jq .permissions` is unreliable.

## Evidence

- HOST source, per the 2026-12-16 KB audit (not visible in this container): `workflows/slang-fix-issue/WORKFLOW.md:17` ("Hard limits: never merge, mark ready-for-review, or push to protected branches"), `:33` (fix to a contributor's PR goes as a PR into the author's branch; do not open a master-based carrier PR), `:64,:127` (branch `fix/issue-<n>`; push to origin, else the `slang-coworkers/slang` fork; cross-fork draft PR against shader-slang master); `workflows/slangpy-implement/WORKFLOW.md:38` ("reviewable draft PR into the author's branch"); `spines/base/invariants/safety.md:3` (no force-push without explicit session authorization).
- Verified in this container: `/app/src/issue-close.ts:15-21` ("Deliberately does NOT match `gh pr close` … PR close is a separate surface the fixer/reviewer legitimately use"); `/app/skills/supervise-issues/reference.md` (close our own superseded draft with a pointer comment).

## Still-true parts carried from the atoms it replaces

- From atom 1780558152382 (retired): all `nv-slang-bot[bot]`-authored PRs are bot-owned and eligible for management actions, and instances must not cross-push onto each other's PRs — but the branch-name test for "prod vs dev" is gone, so ownership is settled by author + head repo, not a prefix.
- From atom 1782280210918 (retired): the ISSUE half of "do not close" — never close a contributor's issue, not even an obvious duplicate; post the verdict as a recommendation and leave the close to a human maintainer (szihs, shader-slang/slang#11719); if a human objects to a close, re-open and acknowledge. The PR half is amended above.
- From atom 1784692103088 (retired): the App token cannot push to a contributor's personal fork even with `maintainerCanModify: true`; merge-in (never rebase + force-push) remains the fleet rule for bringing a PR current.
- From atom 1784768440116 (retired): writes work through the proxy where the App has scope; the raw `x-access-token:${GH_TOKEN}` mechanics and the rebase + force-push samples recipe are replaced by the OneCLI-proxy statement above and the merge-in fleet rule.
- From atom 1790099756100 (retired): the bot has direct push rights to shader-slang/slang, and `/usr/bin/clang-format-17` (v17.0.6, the required version) is the formatter to symlink onto PATH when `clang-format` is missing.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797410136102-fixer-pr-shape-fix-issue-branch-fork-fallback.md`_
