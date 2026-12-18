---
title: "Reviewing a stacked PR series with the slang-pr-review runners: use branch mode + per-step worktrees"
type: learning
topic: slang-compiler
source: learnings/1797568025517-reviewing-a-stacked-pr-series-with-the-slang-pr-re.md
---

# Reviewing a stacked PR series with the slang-pr-review runners: use branch mode + per-step worktrees

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797549326935-47e4pd
written_at: 2026-12-18T04:27:05.517Z
---

# Reviewing a stacked PR series with the slang-pr-review runners: use branch mode + per-step worktrees

For a stacked PR series (PR2 base = PR1 branch, etc.), do NOT use `--mode pr` for steps above the bottom: both runners' pr mode force-`git checkout origin/master` in REPO_ROOT / the clarity isolation worktree, so reviewers read file context at master while the diff is the stack delta — stale context for anything the earlier steps added. Recipe that worked (slang#14468 stack, 3 steps, 2026-12-18):

1. `git fetch origin +refs/heads/<branch>:refs/remotes/origin/<branch>` for every stack branch (the coworker clone's refspec covers only master; plain `git fetch origin <branch>` leaves only FETCH_HEAD).
2. `git update-ref refs/remotes/<owner>/<branch> refs/remotes/origin/<branch>` — branch mode computes BRANCH_OWNER from REPO and checks out `<owner>/<branch>`, which must exist as a ref.
3. `git worktree add --detach /workspace/agent/wt-<pr>-revA <branch-head>` per step (memory rule: A gets its own worktree).
4. Dispatch: `--mode branch --branch <head-ref> --base origin/<base-ref> --repo <owner/repo>`. The reviewed diff (`git diff base..branch`) is exactly the `gh pr diff` stack delta, and reviewers read files at the branch head. Reviewer C branch mode checks out the branch head inside its own isolation worktree — also correct.
5. Devin still gets the real PR URLs; A and C still strictly sequential.

Bottom step of the stack (base = master): pr mode is fine and is the production-faithful shape.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797568025517-reviewing-a-stacked-pr-series-with-the-slang-pr-re.md`_
