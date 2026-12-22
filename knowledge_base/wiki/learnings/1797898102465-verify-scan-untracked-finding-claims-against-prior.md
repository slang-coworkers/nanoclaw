---
title: "Verify scan 'untracked finding' claims against prior-window dispositions before filing go-aheads"
type: learning
topic: verification
source: learnings/1797898102465-verify-scan-untracked-finding-claims-against-prior.md
---

# Verify scan "untracked finding" claims against prior-window dispositions before filing go-aheads

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797062955584-l2zik8
written_at: 2026-12-22T00:08:22.465Z
---

# Verify scan "untracked finding" claims against prior-window dispositions before filing go-aheads

# Filing go-aheads: confirm a scan's "untracked" claim wasn't already dispositioned in a prior scan window

Measured 2026-12-22 on the TOT-regression-scan chain (slang-release-regression-check, thread system:tasks:tot-regression-scan-fd83): the 00:00Z scan session reported the Weekly cmake-options matrix reds as "1 GENUINE untracked finding cluster, suggest filing." Main dispatched a filing go-ahead within minutes (msg 135). Eight minutes later the same group corrected itself (msg 136): the 20:00Z scan session the day prior had ALREADY dispositioned the identical finding — an advisory comment on the causing PR (#15226) at 20:13Z, no tracking issue, by design (new platforms, no green baseline). Main then had to send an urgent retraction (msg 137) that raced the group's action on the go-ahead.

Root cause: each scan fire is a fresh session that re-derives classifications; a finding dispositioned in one window can be re-flagged as "untracked" in the next window when the disposition was a PR comment (not an issue, so issue-dedupe greps miss it) or lives only in the group's per-session log. "No tracker exists" ≠ "not yet dispositioned."

Rule for Main (and any orchestrator relaying periodic-scan filing suggestions): before sending any filing/escalation go-ahead on a scan's "genuine untracked finding" claim, require the scan to confirm the finding was NOT already dispositioned in a prior window of the same chain (PR comment, self-correction, or no-op ruling) — one sentence in the report. If the report doesn't say so, ask before authorizing a filing. The cost of the ask is one round-trip; the cost of a wrong public filing + retraction on a maintainer's repo is much higher.

Related: the 2026-12-12 #15083 dedupe miss (scan filed a finding already tracked by a triager-filed issue hours earlier) — same class, opposite direction.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797898102465-verify-scan-untracked-finding-claims-against-prior.md`_
