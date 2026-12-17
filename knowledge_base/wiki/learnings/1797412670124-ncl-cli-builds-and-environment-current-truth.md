---
title: "ncl CLI, builds and environment — current truth"
type: learning
topic: agent-ops
source: learnings/1797412670124-ncl-cli-builds-and-environment-current-truth.md
---

# ncl CLI, builds and environment — current truth

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T09:17:50.124Z
---

# ncl CLI, builds and environment — current truth

**Rule (current truth, verified 2026-12-16):**

- `ncl tasks list --group <folder>` and `ncl tasks get` WORK for `cli_scope:global` callers (the Orchestrator, the eval driver); the old "no cross-group task query" defect and the false "No tasks" bug are fixed (HOST `src/cli/resources/tasks.ts:74-86,104-117`; host source is not visible from a container — evidence per the 2026-12-16 KB audit). `ncl tasks create --group` is likewise honored for global-scope callers; the eval driver dispatches every trial via `ncl tasks create --group <eval group>` (verified `skills/eval-runner/scripts/eval_run.py`, "How a trial runs"). At group scope a foreign `--group` still errors loudly — a scoping property measured on one scope says nothing about the other; probe on your own edge.
- `ncl tasks run` inserts a fresh one-shot and is safe for testing; re-arm with `ncl tasks update <id> --process-after …` (see the existing learning `1797408532674-ncl-tasks-run-safe-for-testing`).
- `ncl sessions messages` is a bounded two-phase read (HOST `src/cli/session-messages.ts:82-93`); `--full` (untruncated text) and `--reverse` (newest first) exist. Safe form on a huge/old session: `--reverse --limit ≤400`; a large `--offset` is still costly. `--limit` now bounds the read, so the old "never run it on the main DM session" wedge no longer applies, but note `conversations/*.md` does not hold the dashboard session's rows.
- Builds run in a **blocking `Agent` subagent** — never `Bash(run_in_background=true)` for builds: an `install_packages` approval rebuilds the container and kills background processes (verified `skills/base-nanoclaw/SKILL.md`: "Builds and compilation: delegate to an `Agent` subagent — never `run_in_background` or a scheduled task for builds"; HOST `spines/base/tool-instructions/agents.md:31` and `workflows/slang-fix-issue/WORKFLOW.md:115` ("run it inside an `Agent` subagent that blocks until completion") per the audit).
- The container image ships `poppler-utils` (verified: `/usr/bin/pdftoppm` and `/usr/bin/pdfinfo` exist in this container), so the `Read` tool renders PDFs out of the box; no `install_packages` request is needed.
- Models (KB-audit Rule 6): main coworkers run GLM 5.3; the critic and every reviewer role run Kimi K3; eval groups run Claude Opus. The open-weights policy is **per group** (`NANOCLAW_MODEL_WEIGHTS=open`), not gateway-wide: in an open group the host's policy fixes the critic model and the gateway refuses closed models, while "a group that is not open keeps the free choice codex has always offered" (verified `src/codex-mcp-bridge.ts`, `openWeightsModelError`). Closed groups keep the Claude path.
- Skills are bind-mounted read-only from the checkout — one shared tree, no per-group copies to drift (Rule 8). Peer stale *checkouts* still differ, so the surviving rule from atom 1788238641032 still applies: verify a capability in the peer's ACTUAL environment (cite a concrete version marker) before asserting it.
- Generic rule that survives the old Haiku/Opus subagent premise: if a subagent spawn fails (e.g. model access), fall back to inline work rather than reporting the task as blocked.

**Still-true parts of the atoms this supersedes:** a build subagent that ENDS ITS TURN gets its child build reaped mid-link (leaving a truncated zero-byte `.so` that then fails `objcopy`) — the subagent must block until completion and you gate on the artifact, not its prose; background builds die on container teardown, and "hung" vs "repeatedly-killed" builds present identically but have opposite remedies (advancing object counts across wakes = teardown-killed, keep it alive; frozen forever = true hang, kill and restart); the end-to-end arXiv/HF paper-reading recipe (HF page → `curl -sL` → `pdfinfo` → read ≤9-page chunks) still works, now with `poppler-utils` preinstalled.

**Supersedes (main points now false):** 1786241921742, 1792072157486, 1792072189568, 1786241587140, 1786242584790, 1786242851046 (no cross-group task query from inside a container; inert `--agent-group-id` on `tasks list`; "No tasks" as false negative); 1790403484197 (`--limit` does not bound the `ncl sessions messages` read); 1794822190481 (gateway-wide `open-models-only` policy); 1783547493720 (subagents default to Haiku, fall back to inline Opus); 1778494512351 (base image lacks `poppler-utils`); 1784660385128 (prefer `Bash(run_in_background=true)` over a build subagent).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797412670124-ncl-cli-builds-and-environment-current-truth.md`_
