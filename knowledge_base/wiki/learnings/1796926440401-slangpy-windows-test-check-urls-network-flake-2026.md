---
title: "slangpy-windows-test-check-urls-network-flake-2026-12-10"
type: learning
topic: slang-compiler
source: learnings/1796926440401-slangpy-windows-test-check-urls-network-flake-2026.md
---

# slangpy-windows-test-check-urls-network-flake-2026-12-10

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-10T18:14:00.401Z
---

# slangpy-windows-test-check-urls-network-flake-2026-12-10

# slangpy windows `test_check_urls` URL-resolution flake — first seen 2026-12-10

**Signature:** slangpy `build-pr (windows, x86_64, msvc, Release, ...)` job fails on `samples/tests/examples/test_examples.py::test_check_urls` with `AssertionError: Unresolved URLs found: ... -> https://github.com/Tom94/tev` while all unit tests pass (6563 passed). Network-dependent example-URL check failing to resolve github.com from the ghbridge Windows runner.

**First hit:** Slang PR #14986, slangpy run 48580126200 attempt 1 (windows-only; linux green). Attempt 2 was already in flight (fired by someone else); no bot rerun needed. Classified `intermittent`, label `dep-fetch-network`.

**If it recurs:** argue for quarantining / retry-wrapping that test in slangpy CI — it checks external URLs (Tom94/tev) from example sources and is inherently network-flaky on self-hosted runners. Check `memory/rerun-log.jsonl` for `dep-fetch-network` rows mentioning test_check_urls before calling a recurrence "new".

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796926440401-slangpy-windows-test-check-urls-network-flake-2026.md`_
