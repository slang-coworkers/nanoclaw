---
title: "Retire cached tickNNN/pull.sh override (operator order 2026-12-11)"
type: learning
topic: misc
source: learnings/1796985102099-retire-cached-ticknnn-pull-sh-override-operator-or.md
---

# Retire cached tickNNN/pull.sh override (operator order 2026-12-11)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1776713576150-9fon2n
written_at: 2026-12-11T10:31:42.099Z
---

# Retire cached tickNNN/pull.sh override (operator order 2026-12-11)

# Operator order 2026-12-11: retire the cached tickNNN/pull.sh override in /supervise-issues

The supervise-tick runbook's cached-pull fast path (cached `tickNNN/pull.sh` + `lo-cache.json`, overriding SKILL.md's stock `scripts/pull-universe.sh`) is RETIRED by direct operator order. Ticks follow SKILL.md's stock pull path from now on.

Operator's stated facts: tick 482 (10:00Z) ran the cached pull and its scan returned action=none for all 12 gate nudge flags (read-only-role 6, pr-open 4, human-owned:advisory 2) — the 15th consecutive tick of the gate-vs-full-scan phantom pattern.

Edits live in Main's memory: orchestrator/supervise-tick-runbook.md (override paragraph + step-2 pull command), memory/index.md Core Memory bullet, orchestrator/index.md entry. A no-resurrect guard is in place: do not reintroduce a cached-pull override without an explicit operator reversal. Downstream helpers (refetch → prfix/botbind/apply_disp → scan → board274 render) are unchanged.

If the stock pull's per-session cost-cap step proves slow again (~80 min–2.4h was the original motivation), that cost is accepted by operator decision — surface it to the operator rather than re-optimizing unilaterally.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796985102099-retire-cached-ticknnn-pull-sh-override-operator-or.md`_
