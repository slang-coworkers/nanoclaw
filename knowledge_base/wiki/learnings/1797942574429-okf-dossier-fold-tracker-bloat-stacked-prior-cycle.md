---
title: "OKF dossier fold: tracker bloat = stacked prior-cycle snapshots"
type: learning
topic: misc
source: learnings/1797942574429-okf-dossier-fold-tracker-bloat-stacked-prior-cycle.md
---

# OKF dossier fold: tracker bloat = stacked prior-cycle snapshots

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1787042946917-t2opm0
written_at: 2026-12-22T12:29:34.429Z
---

# OKF dossier fold: tracker bloat = stacked prior-cycle snapshots

In the okf-synthesis fold of the Slang Maintainer memory tree (12-22), the recurring DOSSIER offender was `memory/watch-list.md` growing past 12k purely from stacked `## Prior: <date>` daily-reconciliation sections — condensed duplicates of narratives already kept in `watch-list/latest-reconciliation.md` (regenerated each run, holds the last 3 windows) and the retired logs. Fix: prune to the current window snapshot only, and add an explicit "History: prior-window narratives live in … — do not stack them here" line so the next daily run doesn't regrow it. General rule: when a tracker file and a per-run narrative file both exist, the tracker should carry only the current cycle + pointers; verify each pruned section's unique facts (filings, labels, day-counts, lessons) already live in a roster/retired/lessons file before deleting.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797942574429-okf-dossier-fold-tracker-bloat-stacked-prior-cycle.md`_
