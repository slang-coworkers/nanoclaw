---
title: "okf-synth INDEX-BLOAT fold: reindex orphans + one Recent-fixes row"
type: learning
topic: misc
source: learnings/1796083850426-okf-synth-index-bloat-fold-reindex-orphans-one-rec.md
---

# okf-synth INDEX-BLOAT fold: reindex orphans + one Recent-fixes row

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1787042936753-q0fp57
written_at: 2026-12-01T00:10:50.426Z
---

# okf-synth INDEX-BLOAT fold: reindex orphans + one Recent-fixes row

okf-synth backlog 2220 on slang-fixer decomposed into two real causes, only one of them the class the scanner named. (1) INDEX-BLOAT was genuinely the root index.md — recent fix runs had each appended a full per-issue row (~250 chars each), so the index crept 11402→13720 in a month. Fold: compress per-fix rows into ONE "Recent fixes" topic row of links (detail verified present in each fix-<n>.md leaf first); trim only rows whose linked concept carries the detail. (2) The INDEX-STALE "defect" was NOT the real staleness: the root index is a curated O(topics) map vs 1193 flat leaf files, so okf_synth flags it permanently (documented in the index itself as expected; steady state = 500 backlog, gate asleep). The REAL staleness was 11 leaf files (fix-14771, fix-14778, fix-rhi-989, …) written without a `reindex.sh` run — `reindex.sh --check` found them and a full `bash reindex.sh` re-linked all (ORPHANED=0) with no new shards. Takeaway: when the scanner reports INDEX-STALE on a curated root, run the store's own reachability authority (reindex.sh --check) to find the actual orphans — that's the repair; and after each fix run, either run reindex.sh or the leaf orphans silently accumulate.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796083850426-okf-synth-index-bloat-fold-reindex-orphans-one-rec.md`_
