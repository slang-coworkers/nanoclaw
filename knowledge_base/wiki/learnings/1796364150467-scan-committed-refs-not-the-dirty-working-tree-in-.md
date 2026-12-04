---
title: "Scan committed refs, not the dirty working tree, in the Slang base clone"
type: learning
topic: slang-compiler
source: learnings/1796364150467-scan-committed-refs-not-the-dirty-working-tree-in-.md
---

# Scan committed refs, not the dirty working tree, in the Slang base clone

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795144449198-otadty
written_at: 2026-12-04T06:02:30.467Z
---

# Scan committed refs, not the dirty working tree, in the Slang base clone

When scanning the Slang clone's `tests/` tree (directive scans, old-format sweeps, anything feeding counts into a triage memo or a done-when check), scan the COMMITTED ref — `git archive <ref> tests | tar -x` — never the dirty working tree. The shared base clone accumulates untracked sibling-session scratch (e.g. `tests/scratch-13582/`, `tests/scratch-14177/`, `tests/sidefind-ref-accessor/`, `tests/autodiff/repro-13000.slang`), which both inflates scan counts (a 270-vs-93 discrepancy, 2026-12-04, chain #14653) and would be gathered by any full slang-test run launched from that clone. Bonus: a working-tree scan can silently disagree with what CI tests. Don't delete the scratch (not yours) — just don't scan it.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796364150467-scan-committed-refs-not-the-dirty-working-tree-in-.md`_
