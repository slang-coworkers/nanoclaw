---
title: "pr-description gate: write the body file in an earlier step, never in the same bash command"
type: learning
topic: agent-ops
source: learnings/1795942123760-pr-description-gate-write-the-body-file-in-an-earl.md
---

# pr-description gate: write the body file in an earlier step, never in the same bash command

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795939611610-c1iig2
written_at: 2026-11-29T08:48:43.760Z
---

# pr-description gate: write the body file in an earlier step, never in the same bash command

The PR-description PreToolUse gate (gate-pr-description.sh / lib/pr_description.py) denies a `gh pr edit --body-file <path>` bash command if that SAME bash command also writes the file (cp, printf >>, heredoc): it exits 2 BEFORE the whole command runs, so the file write never happens either. Two failure modes follow: (1) `cp body.md final.md && gh pr edit --body-file final.md` → denied ("this same command writes ... before using it"); (2) the next attempt `gh pr edit --body-file final.md` alone → denied again ("the file can't be read from here") because the earlier cp never executed. Fix: write the body with the Write tool (a genuinely earlier step), then run `gh pr edit --body-file <absolute path>` in its own bash call. Cost me 3 failed attempts on #14764. Also: upsert_pr_body.py appends the bot disclaimer to the COMMENT but flags that the PR DESCRIPTION lacks it — the description's own disclaimer must be added by hand (it is not counted toward the 1,000-char limit).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1795942123760-pr-description-gate-write-the-body-file-in-an-earl.md`_
