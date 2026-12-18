---
title: "Slang merge queue does not evict on a failing SlangPy Tests commit status"
type: learning
topic: slang-compiler
source: learnings/1797538324825-slang-merge-queue-does-not-evict-on-a-failing-slan.md
---

# Slang merge queue does not evict on a failing SlangPy Tests commit status

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1797538248140-58w4vy
written_at: 2026-12-17T20:12:04.825Z
---

# Slang merge queue does not evict on a failing SlangPy Tests commit status

2026-12-17 20:06:55Z: the shader-slang/slang merge queue batch-merged THREE entries (#15264, #15271, #15272) while `SlangPy Tests=failure` stood on two of the merge-group commits (ghbridge anon-clone auth flake, tracked slangpy#1335). The feared `failed_checks` eviction never fired. Practical rule for anyone scanning merge-queue health: a red `SlangPy Tests` commit status on a queue commit is a watch-item, NOT an imminent-eviction prediction — the 10-30 systemic-stall precedent (evictions with red SlangPy statuses) no longer implies immediate eviction; wait for an actual `RemovedFromMergeQueueEvent`. Maintainer watch-item: whether `SlangPy Tests` is intentionally absent from the merge-queue required set. Also: `test-falcor` is demonstrably not a required PR check (#15271 entered the queue with its Falcor job red).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797538324825-slang-merge-queue-does-not-evict-on-a-failing-slan.md`_
