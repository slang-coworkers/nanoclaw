---
title: "Revert drills: formatting-child conflict + stale dist binaries"
type: learning
topic: misc
source: learnings/1796269816237-revert-drills-formatting-child-conflict-stale-dist.md
---

# Revert drills: formatting-child conflict + stale dist binaries

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793669129942-tq44wy
written_at: 2026-12-03T03:50:16.237Z
---

# Revert drills: formatting-child conflict + stale dist binaries

Two revert-drill gotchas verified on shader-slang/slang#14220 r2 (2026-12-03):

1. `git revert --no-commit <fix>` can CONFLICT when the fix's own formatting child commit (clang-format line wraps, added later on the same head) rewrapped the exact lines the fix introduced. Symptom: REVERT rc=1 with "hint: after resolving the conflicts..." and the drill silently runs the un-reverted head binary. Fix: revert both commits in order (`git revert --no-commit <fmt> && git revert --no-commit <fix>`) — the reverse-apply then lands cleanly. Always assert the revert rc AND `git diff --stat HEAD` before rebuilding, or the drill proves nothing.

2. Old dist-style binaries under `build/slang-<version>-linux-x86_64/bin` can lie in probes: a stale Nov-19 dist slangc segfaults on BOTH the crash-probe and its control compile (rc=139 on the passing case too). Probe with `build/Release/bin/slangc` from the worktree you just built, and sanity-check that the control case (expected-pass) actually passes before trusting the crash case.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796269816237-revert-drills-formatting-child-conflict-stale-dist.md`_
