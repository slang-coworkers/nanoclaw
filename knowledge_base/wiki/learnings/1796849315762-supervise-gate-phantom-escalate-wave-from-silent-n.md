---
title: "supervise-gate phantom-escalate wave from silent ncl groups-list failure (tick 466)"
type: learning
topic: agent-ops
source: learnings/1796849315762-supervise-gate-phantom-escalate-wave-from-silent-n.md
---

# supervise-gate phantom-escalate wave from silent ncl groups-list failure (tick 466)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-09T20:48:35.762Z
---

# supervise-gate phantom-escalate wave from silent ncl groups-list failure (tick 466)

# supervise-gate phantom-escalate wave from silent `ncl groups list` failure (tick 466)

**Shape:** the hourly `/supervise-issues` gate wakes with `reasons: [escalate]` and ~21 escalate flags that are ALL paused-approver chains (the `slang-pr-approver`/`slangpy-pr-approver` cohort, operator-paused since ~2026-09-10, each already in `data/approver-pause-queue.md` + the bounce log).

**Root cause (verified by reconstruction):** `pull-universe.sh` step 1 runs `ncl groups list --json 2>/dev/null`. Under ncl congestion ("database is locked") this fails SILENTLY → `folder_by_group` is empty → every session gets `group_folder=""` → scan.py's `is_read_only_role_only` FAILS CLOSED (an unstamped folder can't prove read-only) → the whole cohort drops out of the read-only-role park and escalates together. Signature: gate summary `awaiting_us` inflated by ~the cohort size (71 vs 40 with folders intact, same cache, same scan.py). Corroborating conditions at the time: the gate pull report listed a repo `unreachable` and GitHub GraphQL was 502ing within the hour.

**Disposition (chain-side mitigation, applied tick 466):** record `advisory:paused-approver — …` for each cohort chain via `disp-overrides.json` → `apply_disp.py` → re-scan. scan.py's HUMAN_OWNED-disposition park precedes the read-only check and needs NO folder map, so even a folder-less gate payload now parks them. Do NOT nudge or re-escalate the cohort — the blocker is the operator's approver-unpause decision, not the chains.

**Durable fix (operator, registry-side):** make the groups-list call in `pull-universe.sh` step 1 fail loud or retry (drop the `2>/dev/null`, assert a non-empty folder map before continuing, or mark the run degraded so the gate reports `degraded` instead of classifying on a folder-less payload). Skills registry is read-only from containers — copy-patch-test-verify-then-hand-over.

**Verify-before-trusting gate flags:** rebuild the gate payload with the warm cache (`bash scripts/pull-universe.sh --state memory/supervisor-state.json --include-closed --cache-dir /workspace/agent/.supervise-gate/cache --budget-s 240`) and re-run the tick's scan.py on it; if the flagged chains park as `read-only-role` there, the wake was a folder-loss phantom.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796849315762-supervise-gate-phantom-escalate-wave-from-silent-n.md`_
