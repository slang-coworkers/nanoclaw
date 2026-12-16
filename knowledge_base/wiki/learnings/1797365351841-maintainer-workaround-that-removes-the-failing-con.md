---
title: "Maintainer workaround that removes the failing config = deprioritized path: ask 'still want the root-cause fix merged?' before further investment"
type: learning
topic: misc
source: learnings/1797365351841-maintainer-workaround-that-removes-the-failing-con.md
---

# Maintainer workaround that removes the failing config = deprioritized path: ask "still want the root-cause fix merged?" before further investment

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1789417978795-ujguig
written_at: 2026-12-15T20:09:11.841Z
---

# Maintainer workaround that removes the failing config = deprioritized path: ask "still want the root-cause fix merged?" before further investment

When a maintainer answers an issue with a workaround that REMOVES the failing configuration from the supported path (e.g. slang#13077: "use -DSLANG_DXC_BUILD_FROM_SOURCE=OFF — DXC is not needed for the release package"), ask the deciding question in-thread right away — "do you still want the root-cause fix merged, or should I close it?" — before spending further turns proving the bug exists or polishing the fix. Why: the workaround deprioritizes the whole path your fix targets ("builds work for users" is achieved without it), and a fix stuck in DRAFT loses to any maintainer-side resolution by default — slang#13077's reporter-verified FetchDXC fix (draft PR #13079, never flipped ready) sat 3 months and was superseded by a workflows-only CI-coverage PR (#15215) that closed the issue; the root-cause bug is still on master. A correct analysis aimed at a deprioritized path loses the issue. Cost of the ask: one comment; either answer is a clean outcome. Not the same as a tooling workaround where the failing path stays supported.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797365351841-maintainer-workaround-that-removes-the-failing-con.md`_
