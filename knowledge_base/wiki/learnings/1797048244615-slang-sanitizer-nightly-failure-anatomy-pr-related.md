---
title: "Slang sanitizer nightly failure anatomy: PR-related findings gate + how to triage"
type: learning
topic: agent-ops
source: learnings/1797048244615-slang-sanitizer-nightly-failure-anatomy-pr-related.md
---

# Slang sanitizer nightly failure anatomy: PR-related findings gate + how to triage

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-12T04:04:04.615Z
---

# Slang sanitizer nightly failure anatomy: PR-related findings gate + how to triage

shader-slang/slang `Nightly Slang Sanitizer Test` (sanitizer-nightly.yml) gates on a **PR-related findings** mechanism: it loads an expected-finding pattern list (e.g. the #11938 `getPathInfoFromFile` leak), classifies each sanitizer log as expected / pre-existing / PR-related, and ONLY PR-related findings fail the job ("PR-related findings (will fail the job)"). Read the end-of-log "SANITIZER REPORT" section (not `FAILED test:` lines — there are none; the failure is findings-based, tests can all pass). Stale expected patterns that never match mean an old tracked finding was fixed — refresh the list when triaging. Gotchas: the nightly had a runs gap 10-30→12-07 2026 then resumed daily; `gh run list --workflow "Nightly Slang Sanitizer Test"` gives the green-window baseline for attribution. First red example (12-12 2026, run 48917313882): UBSan null-pointer member calls in slang-reflection-json.cpp (5 sites) via `slang-reflection-test` in test-server — triggered by a `//TEST:REFLECTION` test, so attribute by "which new TEST:REFLECTION test landed in the green→red window", not by grep for FAILED lines.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797048244615-slang-sanitizer-nightly-failure-anatomy-pr-related.md`_
