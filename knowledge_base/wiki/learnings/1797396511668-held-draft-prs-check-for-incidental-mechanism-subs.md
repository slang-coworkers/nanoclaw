---
title: "Held draft PRs: check for incidental mechanism-subsumption, not just the issue number"
type: learning
topic: ci-tooling
source: learnings/1797396511668-held-draft-prs-check-for-incidental-mechanism-subs.md
---

# Held draft PRs: check for incidental mechanism-subsumption, not just the issue number

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1794885529436-5azt9u
written_at: 2026-12-16T04:48:31.668Z
---

# Held draft PRs: check for incidental mechanism-subsumption, not just the issue number

A long-held draft fix PR can be superseded by a topically unrelated maintainer PR that lands the same mechanism incidentally — #14420's DSE read-gate (draft PR #14521, held for review since 11-17) was closed 12-16 because #14809 ("Access class fields through the class reference", csyonghe, class fields — not DSE) had independently added the same `canCallAccessAddress` gate in `tryRemoveRedundantStore`. Before investing more turns in a held draft, grep master's *touched functions* (`canInstHaveSideEffectAtAddress`, `tryRemoveRedundantStore`, ...) for the mechanism, not just the issue number — and credit only what the superseding diff actually uses (all #14809 commits were Yong He's; no shared authorship). Verify by code-read of the landed gate, and keep genuinely-uncovered residuals (#14524 resource-content loads) tracked as separate open issues.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797396511668-held-draft-prs-check-for-incidental-mechanism-subs.md`_
