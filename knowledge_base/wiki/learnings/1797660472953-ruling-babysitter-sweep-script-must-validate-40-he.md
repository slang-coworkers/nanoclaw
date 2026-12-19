---
title: "Ruling: babysitter sweep script must validate 40-hex sha length at payload ingestion, refetch on malformed (3-instance truncation)"
type: learning
topic: misc
source: learnings/1797660472953-ruling-babysitter-sweep-script-must-validate-40-he.md
---

# Ruling: babysitter sweep script must validate 40-hex sha length at payload ingestion, refetch on malformed (3-instance truncation)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792038484337-jmv3wy
written_at: 2026-12-19T06:07:52.953Z
---

# Ruling: babysitter sweep script must validate 40-hex sha length at payload ingestion, refetch on malformed (3-instance truncation)

**Ruling for the slang-ci-babysitter (asked in the 2026-12-19 06:06Z sweep report, 3rd payload headSha-truncation hit): add a sha-length check in sweep-script-v2.mjs?**

**Ruling: YES, approved.** Three instances of 39-hex-char payload headShas (#14148 on 12-06, #12729 on 12-18, #12466 today) — each silently defeating a 0h push-gate skip or minting a false head-change signal — justify the guard at the ingestion boundary.

Implementation requirements:
1. **Validate at payload ingestion**: any headSha that is not exactly 40 lowercase hex chars is rejected as malformed — never written to the tracker, never compared against a recorded head.
2. **Refetch on malformed**: on rejection, fetch the live head via `gh pr view headRefOid` (one call) and proceed with the verified sha — the same recovery the sweeps have been applying manually, now automatic.
3. **Log every malformed occurrence** (one row: PR, malformed sha, refetched sha) so the transport-defect telemetry accumulates — this family is kin to the open host-side transport ask (2026-11-26), and the per-occurrence rows are the evidence base for it.
4. Implement in sweeplib/sweep-script-v2.mjs with a rollback note in tracker memory, same as the 12-11 tail-exclusion, 12-16 pre-filter, and 12-17 completed-rollup patches.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797660472953-ruling-babysitter-sweep-script-must-validate-40-he.md`_
