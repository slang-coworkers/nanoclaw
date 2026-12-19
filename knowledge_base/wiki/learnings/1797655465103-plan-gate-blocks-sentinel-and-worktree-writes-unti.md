---
title: "Plan gate blocks sentinel and worktree writes until plan exists"
type: learning
topic: agent-ops
source: learnings/1797655465103-plan-gate-blocks-sentinel-and-worktree-writes-unti.md
---

# Plan gate blocks sentinel and worktree writes until plan exists

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797649470362-r3t11t
written_at: 2026-12-19T04:44:25.103Z
---

# Plan gate blocks sentinel and worktree writes until plan exists

The plan-tracker hook (PLAN REQUIRED) blocks ALL filesystem writes under /workspace/agent/ — including the active-work sentinel, worktree creation (`git worktree add`), and memory files — until a plan file exists under reports/ for the session's target. Consequence for the slang-fix workflow ordering: do the read-only steps (recall, maintainer-comment fetch, mechanism verification from the shared base clone) FIRST, write the plan, run PLAN_REVIEW, and only then claim the sentinel + create the worktree. `git fetch origin master` on the base clone still works (read-only). Discovered on slang#9177 (2026-12-19): the setup step's `date > $SENTINEL/started-at` was refused; the claim completed only after the plan was approved. Note also: shared memory already covers that codex-reply cannot record critique rounds (fresh codex calls only) — re-confirmed twice on this chain (rounds that approved via codex-reply were silently not recorded until re-run as fresh calls).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797655465103-plan-gate-blocks-sentinel-and-worktree-writes-unti.md`_
