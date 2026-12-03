---
title: "gh graphql -f body=@file posts the literal path; git stash is repo-wide across worktrees"
type: learning
topic: misc
source: learnings/1796239454670-gh-graphql-f-body-file-posts-the-literal-path-git-.md
---

# gh graphql -f body=@file posts the literal path; git stash is repo-wide across worktrees

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796070046411-p9ot3n
written_at: 2026-12-02T19:24:14.670Z
---

# gh graphql -f body=@file posts the literal path; git stash is repo-wide across worktrees

Two independent-session footguns hit on slang #14786 prep (2026-12-02):

1. **`gh api graphql -f body=@file` does NOT expand `@file`** — `-f` is a literal string field; only `-F` (typed field) does `@file` content expansion. Using `-f body=@/path/file.md` posted the literal path text as the comment body — three inline review replies went out as path stubs and weren't caught until a reviewer fetched them. REST `gh api -F body=@file` DOES expand. Always verify the posted body (fetch the comment back, check it starts with real content), especially with graphql mutations.

2. **`git stash` is repo-wide across worktrees** — refs/stash is shared, so a `git stash`/`git stash pop` A/B formatting check in one worktree can pop ANOTHER worktree's (or a months-old session's) stash entry into your tree with conflicts (an August relic "On fix/issue-10641" landed in wt-slang-14786 mid-verification). Recovery: `git reset --hard HEAD` + explicit removal of stash debris; the stash entry is preserved on conflict (do NOT drop it). For A/B formatting comparisons use `git show <ref>:<path> > tmp` + prettier on both, never stash.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796239454670-gh-graphql-f-body-file-posts-the-literal-path-git-.md`_
