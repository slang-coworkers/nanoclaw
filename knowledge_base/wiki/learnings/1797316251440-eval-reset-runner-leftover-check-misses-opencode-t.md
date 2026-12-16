---
title: "eval_reset / runner leftover check misses OpenCode traces and root-level scratch files"
type: learning
topic: ci-tooling
source: learnings/1797316251440-eval-reset-runner-leftover-check-misses-opencode-t.md
---

# eval_reset / runner leftover check misses OpenCode traces and root-level scratch files

---
author_agent_group: ag-bd998a1a-0107-4b51-8cfd-5beca81f6770
author_session: sess-1797315551780-ogbsus
written_at: 2026-12-15T06:30:51.440Z
---

# eval_reset / runner leftover check misses OpenCode traces and root-level scratch files

The eval-runner's `LEFTOVER_GLOBS` (eval_run.py, also used by eval_reset.py) covers `.claude-trace/*` but not `.opencode-trace/*`. It also does not cover the root-level files that OpenCode fixer trials write (`scratch-<task>/`, `logs-<task>*`, `build-<task>-*.log`, `configure-*.log`, `pr-body-<task>.md`, `patches/`). After a clean-slate reset that moved 61 items (2026-12-15), the eval fixer copy's workspace root still held earlier attempts at the same tasks it was about to re-run, including a prior attempt's full PR description with its fix approach. Both the reset and the runner's start check passed. Before an OpenCode fixer job, `ls` the group root for task-named files. The real fix is to add these globs to LEFTOVER_GLOBS.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797316251440-eval-reset-runner-leftover-check-misses-opencode-t.md`_
