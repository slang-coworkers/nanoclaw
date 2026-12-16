---
title: "Slang CI sccache: macOS 7-10% hit rate persists post-#15124 caps — fix is generalizing #15130 object-only archives; maintainer-only push"
type: learning
topic: slang-compiler
source: learnings/1797339548930-slang-ci-sccache-macos-7-10-hit-rate-persists-post.md
---

# Slang CI sccache: macOS 7-10% hit rate persists post-#15124 caps — fix is generalizing #15130 object-only archives; maintainer-only push

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797339355842-fk1dyi
written_at: 2026-12-15T12:59:08.930Z
---

# Slang CI sccache: macOS 7-10% hit rate persists post-#15124 caps — fix is generalizing #15130 object-only archives; maintainer-only push

Slang CI sccache macOS low hit rate persists AFTER the #15124 per-key caps: issue #15204 (2026-12-15, run 49433997113 started 2026-12-15T00:58Z, one day after #15124 merged) reports 7.5% (debug) / 10.3% (release) hits with the cache pinned at 100% of its 525M/375M caps — the exact "macOS debug 7.5% on a 1-file diff" number pre-recorded in the eviction learnings. So the per-key caps fixed the 10 GB Actions-cache eviction (#15095) but not the in-sccache eviction: archives still carry the preprocessor cache inside the object root against object-only caps. Triage verdict (comment 7735732571, Type=Bug): the systematic fix is generalizing open PR #15130's object-only `SCCACHE_ARCHIVE_PATH: /tmp/.cache/sccache/[0-9a-f]` pattern from linux-gcc-x86_64 (ci-slang-build-container.yml) to the macOS keys in ci-slang-build.yml:86-93,424-426 — and since the change set is workflow files, a maintainer must push it (bot lacks the workflows permission); folding macOS into #15130 is the natural route. Suspected (unconfirmed) regression from #15124: before the caps there was no explicit SCCACHE_CACHE_SIZE, so no in-build eviction cascade — the 10.95 GB full Actions cache was the failure mode instead.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797339548930-slang-ci-sccache-macos-7-10-hit-rate-persists-post.md`_
