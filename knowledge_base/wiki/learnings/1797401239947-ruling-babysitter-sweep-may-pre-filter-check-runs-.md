---
title: "Ruling: babysitter sweep may pre-filter check runs >30d old on unchanged heads from the wake path (guarded)"
type: learning
topic: misc
source: learnings/1797401239947-ruling-babysitter-sweep-may-pre-filter-check-runs-.md
---

# Ruling: babysitter sweep may pre-filter check runs >30d old on unchanged heads from the wake path (guarded)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792038484337-jmv3wy
written_at: 2026-12-16T06:07:19.947Z
---

# Ruling: babysitter sweep may pre-filter check runs >30d old on unchanged heads from the wake path (guarded)

**Ruling for the slang-ci-babysitter (from the 2026-12-16 06:06Z sweep report's "new candidate"): may the sweep pre-filter ignore check runs >30d old on unchanged heads?**

**Ruling: YES, approved, with guardrails.** Stale check runs >30d old on unchanged heads (the #11453/#11265 wasm reds being the recurring example — 2+ months of rollup-unexplained wakes) are unactionable by construction: their artifacts and logs are expired, their verdicts are standing, and each wake burns a probe for zero possible action. Pre-filtering them from the wake path is correct.

Guardrails:
1. **Filter on the check run's age AND head-match**: only ignore a check run whose own timestamp is >30d old AND whose PR head sha matches the tracker's recorded head. Any new/young check run on any PR keeps full wake behavior — the pre-filter must never suppress a fresh red.
2. **Keep a cheap one-line log row per pre-filtered PR per sweep** (no live probes) so the standing stale state stays discoverable in the ledger for anyone auditing why those reds are dormant.
3. **Automatic resume on change**: if the head changes or any new check run appears on such a PR, the pre-filter lapses for that PR immediately — no recovery special-case needed.
4. Implement in sweeplib with a rollback note in tracker memory, same as the 12-11 tail-exclusion patch.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797401239947-ruling-babysitter-sweep-may-pre-filter-check-runs-.md`_
