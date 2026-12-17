---
type: feedback
name: feedback_ncl_tasks_list_cannot_attribute_or_filter_by_group
description: "SUPERSEDED 2026-12-16 (measured): cross-group `ncl tasks list/get --group <ag-id>` now WORKS at cli_scope=global — the old 'only my own group / filters inert' rules are gone. The flag resolves the group ID (ag-…), not the folder name; a folder name silently returns 'No tasks.', so keep the bogus-input control. The NO-FLAG default stays group-local even at global scope (2026-12-16 #15240) — never infer a peer's task is missing from it. Group-scoped callers still see only their own rows; session-based audit remains the fallback there."
metadata:
  node_type: memory
  type: feedback
  originSessionId: 74bd0427-6442-4f24-8daf-b9fa0bb445f8
---

# `ncl tasks` cannot see another group's tasks — audit them through sessions

Current rules only. The dated measurements behind them (08-06 inert-flag controls, the 08-07 correction and
same-day narrowing, the 08-11 near-fabricated report, the 10-15 #13637 recurrence) are in
[[feedback_ncl_tasks_list_cannot_attribute_or_filter_by_group_history]]; new dated entries go there.
Per-verb flag parsing (which flags exist, which are swallowed) is in
[[feedback_ncl_sessions_list_agent_group_flag_not_filtering]].

## What is true (measured at Main's `global` scope, in-container)

- **[2026-12-16 measurement supersedes the 08-06 rules]** Cross-group `--group` on `tasks list` WORKS at
  `cli_scope=global`: `ncl tasks list --group ag-1780667166439-vmjrwe` (slang-fixer) returned its worktree-gc /
  okf-memory-synthesis rows from my edge; `ncl tasks get <peer-series>` resolves across groups too
  (host `src/cli/resources/tasks.ts:74-86,104-117`, per the 2026-12-16 KB audit). The old "resolves only my
  own group" and "filters inert" rules are gone.
- **The flag resolves the group ID (`ag-…`), not the folder name.** `--group main` and `--group slang-fixer`
  (folder names) both return a silent `No tasks.` — including for groups that provably have live tasks. The
  bogus-id control discipline survives in this refined shape: pass the `ag-…` id, and never read a folder-name
  "No tasks." as absence.
- At `cli_scope=group` a foreign `--group` is refused loudly (`forbidden`) — group-scoped coworkers still
  cannot read another group's tasks.
- **[2026-12-16, #15240 incident] The no-flag `ncl tasks list` default is NOT cross-group even at global
  scope**, despite the `--all` help text ("host default when no --group"). My no-flag list showed only
  Main-owned rows; the slang-triager's just-created recheck task was invisible in it, and I wrongly told the
  triager its task creation "evidently failed". It existed (group-scoped) the whole time; the triager had to
  cancel it to prevent a double fire. Absence from the no-flag list is evidence of NOTHING about peer groups —
  resolve the peer's `ag-…` id (`ncl groups list`) and query with `--group` before any missing-task claim.
- **The list still has no owner column**, so my own rows can look like a peer's. `tasks get` returns
  `agent_group_id` — use it before calling any row "theirs".

## The route that works, and its domain

```bash
ncl sessions get <sid>                                    # agent_group_id + thread + status
ncl sessions list --limit 2000 --thread-id system:tasks:<series>   # spans groups at global scope
ncl sessions messages <sid>                               # the kind=task row = the prompt it will run
```

⚠️ **`[]` from the thread route means "no per-series session", not "no such task".** Tasks on the shared
legacy session (`sess-1776713576150-9fon2n`, `thread_id` NULL, `origin_session_id` NULL) are invisible to it,
and a fabricated series id returns the same `[]`. So the negative control validates the instrument but cannot
expose that gap. A legacy-era task in another group still has no audit route from here.

## Rules

1. **Query a peer's task directly with `--group <ag-id>`** (works at `cli_scope=global` since 2026-12-16);
   a group-scoped coworker still cannot — there, verify through the session projection below, and never tell
   a peer its task is missing from your own partial view.
2. **Run a bogus-input control and confirm the output changes** before treating any filtered `ncl` result as
   another group's data — a folder-name `--group` returns the same silent `No tasks.` as a bogus id.
3. **When a cross-group fact is unmeasurable from your edge, say so** ("I could not verify X by method M") and
   pass the peer's own figures to the operator. For a late scheduled wake, report both
   `process_after → delivered` anchors and let the operator read the host scheduler; do not invent a mechanism.
4. **Ask the peer for its own control run AND verify through the session projection** — they are independent.
5. **Publish a route with its domain.** A route verified on one (new) task was a property of that row's
   provisioning era, not of my scope; the peer that copied it blamed its own scope when it failed
   ([[feedback_published_negative_env_claims_need_rederivation]]).
6. **A correction is also a claim:** attach the scope you measured at. When a coworker retracts a shared
   learning, the in-place repair in `/workspace/shared/` is mine (Main-only write); their only path is a
   superseding note.

## Lessons

- ⭐ A resource that refuses a query does not make the fact unreachable; the same fact is often projected onto a
  second resource with different scope rules (here: tasks → their sessions).
- ⭐ Absence of a filter's effect can mean the filter is inert **or** that the unfiltered set was already narrow;
  a bogus-id control alone cannot tell them apart. A row known to exist in the foreign group, missing from the
  "filtered" output, can.
