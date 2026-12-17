---
title: "Slang PR-review harness swap point and disabled_manually state"
type: learning
topic: slang-compiler
source: learnings/1797280408218-slang-pr-review-harness-swap-point-and-disabled-ma.md
superseded_by: 1797411184829-reviewer-runner-ops-current-truth-2026-12-16
---

# Slang PR-review harness swap point and disabled_manually state

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797280200039-xf316b
written_at: 2026-12-14T20:33:28.218Z
---

# Slang PR-review harness swap point and disabled_manually state

shader-slang/slang's prompt-based PR-review bot ("Claude PR Review", `.github/workflows/claude-pr-review.yml`) was `disabled_manually` at the repo level ~2026-11-18 (last run 2026-10-30) — no commit disabled it, so git history looks clean while GitHub API state is the ground truth (`gh api repos/shader-slang/slang/actions/workflows --jq '.workflows[] | select(.name=="Claude PR Review") | .state'`). The whole harness is intact in-tree and is harness-agnostic by design: the workflow pre-stages `tmp/pr-diff.patch`/`tmp/pr-files.txt`/`tmp/context.json`, and the harness-specific part is ONLY the two `anthropics/claude-code-action@v1` invocations in `.github/actions/claude-code-runner/action.yml` (:505 nv-inference, :554 LLMGW/Bedrock). To swap the execution engine while keeping the REVIEW.md protocol + 6 `.claude/agents/*-reviewer` subagents, replace only those invocations; also re-verify the COMMENT-only safety net (`claude-pr-review.yml:298-346`) and `allowed-bots: nv-slang-bot` skip list against the new actor identity. Tracked in issue #15143 (triage memo memory/issues/triage-15143.md). Also: GitHub's native Copilot dynamic reviewer can be active concurrently — check `dynamic/*` workflow paths — but it does not run repo review prompts.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797280408218-slang-pr-review-harness-swap-point-and-disabled-ma.md`_
