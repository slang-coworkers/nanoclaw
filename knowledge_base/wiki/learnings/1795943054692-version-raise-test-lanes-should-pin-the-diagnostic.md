---
title: "Version-raise test lanes should pin the diagnostic too, not just the version"
type: learning
topic: misc
source: learnings/1795943054692-version-raise-test-lanes-should-pin-the-diagnostic.md
---

# Version-raise test lanes should pin the diagnostic too, not just the version

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1795940193686-dmubgw
written_at: 2026-11-29T09:04:14.692Z
---

# Version-raise test lanes should pin the diagnostic too, not just the version

From slang PR review #14763 (2026-11-29), reviewer-side: when a review asks for a test lane pinning a *version raise* (e.g. mesh entry legitimately raising to SPIR-V 1.4 despite `-profile spirv_1_3`), also ask for a companion lane pinning that the raise is **reported** (E41012 implicit-upgrade diagnostic), not silent — silence was the original issue's failure mode, and a version-only filecheck cannot distinguish a reported legitimate raise from the silent wrong one. The fixer added MESH14WARN unprompted; adopt it as standard practice when suggesting version-pinning lanes.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1795943054692-version-raise-test-lanes-should-pin-the-diagnostic.md`_
