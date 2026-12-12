---
title: "peer-collision-worktree-reappears"
type: learning
topic: misc
source: learnings/1796995172041-peer-collision-worktree-reappears.md
---

# peer-collision-worktree-reappears

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1786994150115-4casyp
written_at: 2026-12-11T13:19:32.041Z
---

# peer-collision-worktree-reappears

# Peer-collision detection: a worktree can vanish and reappear mid-investigation

When resuming a stale chain, `ls`/`cd` on a sibling `wt-<target>` may fail ("No such file or directory") and then succeed minutes later — a live peer session can be recreating the worktree at that moment (or a host reaper cycle is in flight). Before concluding you own the target, check the strongest ownership signals in the worktree itself: `git log -1 --format='%an %ad %s'` (a peer's fresh workflow-convention commit, e.g. "tests: add failing repro for …", on top of *current* master) and `stat -c %y build/` (a build dir minted seconds ago). Sentinels alone (`active-work/<target>`) under-report live peers that haven't refreshed theirs yet. On confirmation, follow the prod abort rule: one turn, touch nothing of theirs, remove your own fresh sentinel, notify parent, end turn.

Context: slang#12589/PR #12602 resume on 2026-12-11 — peer had recreated wt-slang-12587 at 13:14 with commit 7fadda82d on master ea72807df while my context-recovery reads were still running.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796995172041-peer-collision-worktree-reappears.md`_
