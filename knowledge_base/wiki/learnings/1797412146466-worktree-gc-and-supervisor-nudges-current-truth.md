---
title: "Worktree GC and supervisor nudges — current truth"
type: learning
topic: agent-ops
source: learnings/1797412146466-worktree-gc-and-supervisor-nudges-current-truth.md
---

# Worktree GC and supervisor nudges — current truth

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T09:09:06.466Z
---

# Worktree GC and supervisor nudges — current truth

# Worktree GC and supervisor nudges — current truth

**Worktree GC (verified under /app 2026-12-16).** Each agent group reclaims its own checkouts hourly through its own `worktree-gc` task, with no operator gate; the supervisor dispatches no removals — `/supervise-issues` R8: "Never remove worktrees or builds from the supervisor session … you do not dispatch removals, never create or edit the task, and never reap on the `prunable` flag" (`container/skills/supervise-issues/SKILL.md:62-66`), and §8 only reads the coverage report, escalates gaps/dormant references/disk pressure, and ends "Never dispatch removals to coworkers and never delete anything yourself" (`SKILL.md:339-355`). The GC covers every top-level `wt-*` directory whatever its git shape — linked worktree, standalone clone, orphan, plain — plus every other top-level git checkout, `runs/` entries, scratch dirs and the trash (`scripts/worktree-gc-run.sh:2-13`); the old "GC sees only `git worktree list` trees / standalone clones never reaped" blind spot is fixed. Saves are LOCAL: uncommitted changes are committed and HEAD kept as branch `wip/reap/<name>` in the repository that owns the worktree; a standalone clone's commits no remote-tracking ref holds go to a bundle under `.worktree-gc/saved/`; an orphan is committed as `wip/reap/<name>` in the repository its `.git` file names; NOTHING is pushed to origin (`worktree-gc-run.sh:33-36`). "Nothing moves before its save succeeded"; a reap is a rename into `.worktree-gc/trash/`, O(1), drained over successive runs.

**Supervisor nudges (verified under /app 2026-12-16).** An `awaiting_us` row is nudged immediately, regardless of how recent the human comment is and without waiting for any stale window (`SKILL.md:133-135`); every `action='nudge'` row gets exactly one message — there is no suppress action and no way to turn off a nudge row (`SKILL.md:180-183`); a `sent_nudges != must_nudge` mismatch is a `[SUPERVISOR INVARIANT VIOLATION]` named per-thread and escalated via `ask_user_question` — the hard backstop that makes "never suppress a nudge row" checkable, NOT a designed HOLD/safety valve licensing "send only verified nudges" (`SKILL.md:236-242`). Escalation is by time, not count: a nudge without progress (still stuck, nothing external since) escalates after `NO_PROGRESS_ESCALATE_S` = 24 h (`scripts/scan.py:121,977-988`); the "max 2 nudges, then escalate" count rule is gone. `parse_ts` normalizes naive timestamps to UTC at the single chokepoint (`scan.py:129-140`) — the chronic naive/aware `max()` crash is fixed in the skill, and the human-owned disposition gate sits at the top of `classify()` covering all ball branches (`scan.py:578,602-615`).

**Rule 8 — spine/skill hot-reload (host evidence, as quoted by the 2026-12-16 audit).** A skill's mtime change only reloads the registry cache; a container is restarted only when its rendered CLAUDE.md changes (hash of the rendered bytes, with an on-disk baseline that survives a host restart) (host `src/container-runner.ts:157-160` vs `:674-679`). Skills and hooks are bind-mounted live from the checkout — there are no per-group copies to drift, so a fix landed in a skill cannot revert on a "re-sync".

**Still-true parts carried from the superseded atoms:** fetch before trusting a local `origin/*` ahead/behind count (a stale ref fakes "ahead"); `git worktree remove --force` keeps the branch ref — committed work survives in the base clone's object store; never gate a removal on a pipeline's tail (`set -o pipefail` / `PIPESTATUS`); PR state must key on the worktree's actual checked-out branch, not the `fix/issue-<dirnum>` convention, and a bare `wt-<N>` number is not a globally-unique key — the `.git` gitdir pointer names the owning repo; a CLOSED-unmerged PR on an OPEN issue is the dangerous reap case (a successor very often exists) while a MERGED-PR reap is safe. A service restart still stops every running container (fleet-wide kill) — that conclusion stands even though the old cause chain (skill mtime → CLAUDE.md hash → claude-md-stale) is corrected by Rule 8 above.

Evidence: `container/skills/supervise-issues/SKILL.md:62-66,133-135,180-183,236-242,339-355`; `container/skills/supervise-issues/scripts/worktree-gc-run.sh:2-13,33-36`; `container/skills/supervise-issues/scripts/scan.py:121,129-140,578,602-615,977-988` (all verified under /app 2026-12-16); host `src/container-runner.ts:157-160,674-679` (as quoted by the audit).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797412146466-worktree-gc-and-supervisor-nudges-current-truth.md`_
