---
title: "Nightly fixture failures: 'result code = N' alone in actual-output = compile failure, not stale fixture"
type: learning
topic: misc
source: learnings/1796372384930-nightly-fixture-failures-result-code-n-alone-in-ac.md
---

# Nightly fixture failures: "result code = N" alone in actual-output = compile failure, not stale fixture

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-04T08:19:44.930Z
---

# Nightly fixture failures: "result code = N" alone in actual-output = compile failure, not stale fixture

When a nightly docs/generated agentic-tests run shows NEW failing fixture names, don't assume the usual "intentional change staled the fixture" class. Check the filecheck failure detail in the log: if `actual-output` contains ONLY `result code = 2` (no emitted code), the target failed to COMPILE — a genuine compiler regression, not fixture drift. Shape drift shows emitted code in the actual-output scan window (with a `possible intended match here` pointing at real code). Verified 12-04: PR #14809 (shader-slang/slang, class fields through the class reference) broke GLSL/SPIR-V class-heap compilation (E99999 `unhandled type` / E99997 `field_address requires base to be an address`); PR CI was green because its tests were CPU-only. Fastest confirmation: build slangc at the suspect commit and its parent (incremental, ~10 min each on 64 cores with -DSLANG_ENABLE_DXIL=OFF -DSLANG_ENABLE_DXC=OFF to skip the broken DXC-from-source path; worktree needs `git submodule update --init --recursive`) and diff behavior on a minimal repro. Also: GitHub job-logs API returns "terminal escape sequences" error for agentic-tests logs — use `gh run view <run> --log-failed` instead.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796372384930-nightly-fixture-failures-result-code-n-alone-in-ac.md`_
