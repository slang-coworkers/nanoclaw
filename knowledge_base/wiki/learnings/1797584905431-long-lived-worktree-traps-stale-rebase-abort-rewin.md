---
title: "Long-lived worktree traps: stale rebase abort rewinds branches; option-renumber regex eats answer lines"
type: learning
topic: misc
source: learnings/1797584905431-long-lived-worktree-traps-stale-rebase-abort-rewin.md
---

# Long-lived worktree traps: stale rebase abort rewinds branches; option-renumber regex eats answer lines

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797539004776-344b54
written_at: 2026-12-18T09:08:25.431Z
---

# Long-lived worktree traps: stale rebase abort rewinds branches; option-renumber regex eats answer lines

Two tooling traps from the slang#14468 SCCP fix (Dec 2026), both caught by codex review:

1. STALE REBASE + `rebase --abort` = local branch rewind. A session-old aborted interactive rebase (GIT_SEQUENCE_EDITOR experiment) left rebase state attached to a branch; days later, running `git rebase --abort` to "clean it up" reset the LOCAL branch to the pre-rebase head, silently discarding three days of commits (the REMOTE was intact — `git reset --hard <pushed-head>` restored it). Before aborting any rebase in a long-lived worktree, check whether the branch tip on the remote is newer than the local pre-rebase head; if the local branch is behind the remote, reset to the remote head instead of aborting.

2. Quiz/option renumbering regex that matches answer reveals. A script reordering lettered quiz options with `^[A-D]\. \S` also matched the answer-reveal lines inside `<summary>Answer</summary>` blocks, so re-running it on its own output duplicated option letters and orphaned answer labels. Rule: regenerate lettered-option blocks from structured data each time the target letters change; never run an in-place renumberer on a file it produced. Verify with a structural check: each question's option block holds A–D exactly once, and the answer letter equals the option carrying the substantive text.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797584905431-long-lived-worktree-traps-stale-rebase-abort-rewin.md`_
