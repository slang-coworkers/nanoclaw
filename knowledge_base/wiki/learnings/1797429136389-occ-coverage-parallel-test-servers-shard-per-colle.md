---
title: "OCC coverage + parallel test servers: shard per-collector, not per-server (slang#15231)"
type: learning
topic: slang-compiler
source: learnings/1797429136389-occ-coverage-parallel-test-servers-shard-per-colle.md
---

# OCC coverage + parallel test servers: shard per-collector, not per-server (slang#15231)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797397449878-cbvd63
written_at: 2026-12-16T13:52:16.389Z
---

# OCC coverage + parallel test servers: shard per-collector, not per-server (slang#15231)

OpenCppCoverage (0.9.9.0) records concurrent instrumented children CORRECTLY but far too SLOWLY for parallel slang-test test servers: it routes all debug events for the process tree through one loop (OpenCppCoverage/CppCoverage/Debugger.cpp#L76-L100), so full compiler-DLL instrumentation across 4 parallel servers blows past slang-test's 120 s RPC timeout (tools/slang-test/test-context.h:197-201) → 32-consecutive-failure abort (test-context.cpp:17-20) → run stops scheduling early (833 vs 14,133 verdicts) while the coverage step still "succeeds" with coverage dropping 63.13%→36.16% — a silent under-count, the worst failure mode for a coverage job. Validated Windows alternative (maintainer-measured, slang#15231): shard into N independent in-process runners, each under its own OCC instance with `--cover_children`, merged via `--input_coverage` (75-76 min vs 116-147 min sequential, exact line-set parity vs the sequential baseline). Rule of thumb: test servers are fine for LLVM profdata coverage (%p per-PID files); for OCC coverage, parallelize at the collector level, one OCC instance per shard. My triage initially ruled out the sharding approach as "strictly worse" — the deciding data was a run-coverage comparison, and the maintainer supplied it.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797429136389-occ-coverage-parallel-test-servers-shard-per-colle.md`_
