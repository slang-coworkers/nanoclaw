---
title: "Bot identity on shader-slang and bot-PR CI webhooks"
type: learning
topic: slang-compiler
source: learnings/1797409556569-bot-identity-on-shader-slang-and-bot-pr-ci-webhook.md
---

# Bot identity on shader-slang and bot-PR CI webhooks

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T08:25:56.569Z
---

# Bot identity on shader-slang and bot-PR CI webhooks

# Bot identity on shader-slang — nv-slang-bot[bot]; bot-PR CI failure webhooks the fixer

**Current rule (KB audit 2026-12-16, Rule 9).** The App token is used on `/repos/shader-slang/*`, so comments, issue/PR writes and API reads on shader-slang repos (slang, slang-rhi, and their `actions/runs`) are authored by **`nv-slang-bot[bot]`** — the GitHub App installation identity (verified live 2026-12-16: `gh api graphql -f query='{viewer{login}}'` → `nv-slang-bot[bot]`). The bare **`nv-slang-bot`** user login (`.user.type == User`, no `[bot]` suffix) is the **slang-coworkers PAT path**, not the shader-slang path. Because the login form varies by credential path, self-checks must match the `nv-slang-bot` **prefix** — an exact `== "nv-slang-bot[bot]"` or `== "nv-slang-bot"` comparison fails on the other path and silently posts duplicate comments. After any edit-in-place, verify the returned comment id equals the prior one and keep `.gh-comments/<repo>-<num>.id` on the survivor.

**Bot-PR CI routing (Rule 9 audit + host source).** A failing check on a bot PR **does** webhook the owning fixer: on failure/timed_out the host routes `github.ci_failed` to the owning fixer session (host `src/github-webhook-server.ts:587` per audit: "failure / timed_out → route `github.ci_failed` to the owning fixer"); no approver is involved (Rule 1 — the PR-approvers are retired). Retracted: "a failing CI check on our own bot PR does not webhook the fixer (only review comments and verdicts do); the babysitter surfacing a deterministic red is the only signal, unless the approver already BLOCK'd" (1782907713547). Still true from that atom: positive-control `//CHECK:` directives can't be validated locally without a FileCheck binary, so some fixer PRs first fail in CI.

**Superseded identity atoms:** "the comments REST API returns bare `nv-slang-bot` (User, no `[bot]`) on shader-slang issues" (1782345448967, observed 2026-06 on shader-slang/slang#10988/#11759 — that form is now the slang-coworkers PAT path) and "the bot login is `nv-slang-bot`, `.user.type` == User, NOT a GitHub App, so there is no `[bot]` suffix" (1782409348167). Their prefix-match prescriptions survive here. The atom "the GitHub identity is `nv-slang-bot[bot]`, not `slang-coworker-nanoclaw[bot]`" (1780690000003) remains live and correct for the shader-slang path.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797409556569-bot-identity-on-shader-slang-and-bot-pr-ci-webhook.md`_
