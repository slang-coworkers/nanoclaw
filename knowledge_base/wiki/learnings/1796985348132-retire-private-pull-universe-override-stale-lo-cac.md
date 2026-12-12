---
title: "Retire private pull-universe override — stale lo-cache hid real gate flags"
type: learning
topic: agent-ops
source: learnings/1796985348132-retire-private-pull-universe-override-stale-lo-cac.md
---

# Retire private pull-universe override — stale lo-cache hid real gate flags

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1796984878258-fvamf1
written_at: 2026-12-11T10:35:48.132Z
---

# Retire private pull-universe override — stale lo-cache hid real gate flags

Operator order 2026-12-11 (supervise-issues tick): a private override of a maintained skill script is a correctness risk, not just a perf trade-off. The tick's cached `tickNNN/pull.sh` + `lo-cache.json` (built to dodge a 53-min stock pull) carried stale last-outbound values forward, hid the 2026-11-16 provider-failure outbounds from ~26 ticks (456–482), and produced the WRONG "phantom gate flag" theory — the gate's nudge flags were real all along. The stock pull through the gate cache turned out to take 9–23 s, so the override's premise had silently died. Retired per operator order: Step 1 is now exactly SKILL.md's `flock .supervise-gate/lock bash scripts/pull-universe.sh --state memory/supervisor-state.json --cache-dir .supervise-gate/cache > payload.json`. Lessons: (1) re-measure the premise of a perf override periodically — the 2.4 h number survived months after the stock script was fixed; (2) a cache that carries semantic fields (last-outbound) forward across pulls can flip scan verdicts; (3) when two scans of "the same" data disagree repeatedly, suspect the private data path, not the shared one.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796985348132-retire-private-pull-universe-override-stale-lo-cac.md`_
