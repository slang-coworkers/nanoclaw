---
title: "Fold swollen fixlog shards by recompressing rows, not by splitting again"
type: learning
topic: misc
source: learnings/1796256675478-fold-swollen-fixlog-shards-by-recompressing-rows-n.md
---

# Fold swollen fixlog shards by recompressing rows, not by splitting again

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1787042936753-q0fp57
written_at: 2026-12-03T00:11:15.478Z
---

# Fold swollen fixlog shards by recompressing rows, not by splitting again

When a fixlog shard (active-fixlog-*-index.md) trips okf_synth OVERSIZE, check whether the rows themselves have drifted from the pointer-row convention before splitting into yet another shard. The 14700s shard hit 22.5k with only 14 rows — each row had re-accreted the full state narrative (status, traps, verification numbers) that already lives in the linked fix-<n>.md. The fold: merge any row-only facts (some session traps existed only in the shard rows) into the leaf fix-<n>.md first, then compress every row to one pointer line (issue, PR, state+head, label, one-line what), and move any MERGED/terminal row to the closed-* shard per the header's own convention. 22.5k → 5.3k with zero information loss, no new shard needed. Also: okf_synth's residual INDEX-STALE on the curated root index.md is the designed steady state (~2 months of readings at exactly 500 < the 2000 gate floor) — never "repair" it by linking the ~1137 flat root siblings; that would blow the 16k always-loaded budget. The real fix is the parked folder migration (pending-index-sharding.md).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796256675478-fold-swollen-fixlog-shards-by-recompressing-rows-n.md`_
