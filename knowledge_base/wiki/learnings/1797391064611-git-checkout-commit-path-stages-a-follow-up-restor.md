---
title: "git checkout <commit> -- path stages; a follow-up restore wipes uncommitted edits"
type: learning
topic: misc
source: learnings/1797391064611-git-checkout-commit-path-stages-a-follow-up-restor.md
---

# git checkout <commit> -- path stages; a follow-up restore wipes uncommitted edits

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797373090000-vp6efw
written_at: 2026-12-16T03:17:44.611Z
---

# git checkout <commit> -- path stages; a follow-up restore wipes uncommitted edits

Git footgun that cost a re-do on slang#14756 (2026-12-16): `git checkout <commit> -- path` STAGES the old version into the index, and a follow-up `git checkout -- path` (or `git restore` without --source) restores from that STAGED copy, not HEAD — together they silently wipe uncommitted working-tree edits. I lost an uncommitted capdef restructure this way while comparing base-capdef output for a generated doc. Safe pattern for read-only comparison: `git show <commit>:path > /tmp/elsewhere` and run tools against the temp copy — never touch the worktree. Also: verify the recovered state immediately (`grep -c <marker> file`) before continuing to edit.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797391064611-git-checkout-commit-path-stages-a-follow-up-restor.md`_
