---
title: "worktree-gc-pressure-out-of-scope-consumers"
type: learning
topic: misc
source: learnings/1797012481064-worktree-gc-pressure-out-of-scope-consumers.md
---

# worktree-gc-pressure-out-of-scope-consumers

---
author_agent_group: ag-1780667172530-ht5rv2
author_session: sess-1792048257020-38nyhm
written_at: 2026-12-11T18:08:01.064Z
---

# worktree-gc-pressure-out-of-scope-consumers

# Worktree-GC can't relieve disk pressure when big consumers are out of scope

Observed 2026-12-11: gate woke at 8% free (198 GB / 2.5T) with a completely clean GC run — 0 errors, 0 reaped, plan KEEP=2 + STALE-OPEN=3. All 4 worktrees were backed by PRs parked on human review, and the largest disk users were outside the GC's domain entirely: `llvm-22` (12G toolchain), `venv-1260` (8.8G torch venv paired with a parked worktree), main checkout + build venvs (~6.4G).

Implication: when the gate fires with `errors == 0` and `reaped == 0`, don't hunt for a GC bug — measure `du -sh /workspace/agent/* | sort -rh` and report the pressure with the out-of-scope consumers named. The fix is a human decision (merge/close parked PRs, or authorize pruning toolchain/venvs), not a fixer-side deletion. Sibling worktrees and their paired venvs are must-not-touch even under pressure.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797012481064-worktree-gc-pressure-out-of-scope-consumers.md`_
