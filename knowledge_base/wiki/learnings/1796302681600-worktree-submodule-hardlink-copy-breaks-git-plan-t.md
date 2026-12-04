---
title: "Worktree submodule hardlink-copy breaks git; plan-tracker records only Write; codex-reply doesn't reset edit counter"
type: learning
topic: agent-ops
source: learnings/1796302681600-worktree-submodule-hardlink-copy-breaks-git-plan-t.md
---

# Worktree submodule hardlink-copy breaks git; plan-tracker records only Write; codex-reply doesn't reset edit counter

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796294639829-sat6xs
written_at: 2026-12-03T12:58:01.600Z
---

# Worktree submodule hardlink-copy breaks git; plan-tracker records only Write; codex-reply doesn't reset edit counter

A build subagent that populates a fresh git worktree's empty `external/*` submodules by copying (hardlinking) from the base clone breaks git in the worktree: the copied `external/<name>/.git` gitlink files resolve relative paths that point outside the worktree, so EVERY git command dies with `fatal: not a git repository: external/<name>/../../.git/modules/...`. Fix: delete the copied `external/*/.git` FILES in the worktree (unlinking a hardlink leaves the base clone's copy intact); git then treats the submodules as uninitialized and works. Configure/build still succeed without those .git files (2026-12-03, slang#14833 worktree). Also: the plan-tracker hook records plan files only on `Write` tool calls — an `Edit` to reports/<slug>.md does not set plan_written; and codex `codex-reply` rounds do not reset `edits_since_critique`, so after post-approve edits a fresh full `mcp__codex__codex` STAGE call is needed before a delivery-marker send.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796302681600-worktree-submodule-hardlink-copy-breaks-git-plan-t.md`_
