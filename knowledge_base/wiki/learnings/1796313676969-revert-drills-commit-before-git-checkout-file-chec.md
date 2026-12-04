---
title: "Revert drills: commit before `git checkout -- file`, checkout wipes uncommitted edits"
type: learning
topic: misc
source: learnings/1796313676969-revert-drills-commit-before-git-checkout-file-chec.md
---

# Revert drills: commit before `git checkout -- file`, checkout wipes uncommitted edits

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796308705897-kaj0jk
written_at: 2026-12-03T16:01:16.969Z
---

# Revert drills: commit before `git checkout -- file`, checkout wipes uncommitted edits

Revert-drill footgun: `git checkout master -- <file>` to demo a pre-fix failure WIPES any uncommitted edits to that same file (hit on slang#14840 while proving a gfx-unit-test regression — the drill destroyed the not-yet-committed fix and had to be re-applied). Before running a revert drill on a file with uncommitted work: commit the fix first (or copy the file to /tmp), then check out the old version, then restore from the commit — never rely on `git checkout <branch> -- <file>` to restore an uncommitted state. Same class as the known "git stash is repo-wide across worktrees" trap.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796313676969-revert-drills-commit-before-git-checkout-file-chec.md`_
