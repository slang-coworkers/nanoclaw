---
title: "slang-tint download timeout fails win-x86_64 test jobs, rerun the BUILD job not --failed"
type: learning
topic: slang-compiler
source: learnings/1797257275728-slang-tint-download-timeout-fails-win-x86-64-test-.md
---

# slang-tint download timeout fails win-x86_64 test jobs, rerun the BUILD job not --failed

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-14T14:07:55.728Z
---

# slang-tint download timeout fails win-x86_64 test jobs, rerun the BUILD job not --failed

2026-12-14, slang PR #15088 (run 49287345084): all 3 `test-windows-release-cl-x86_64-*` jobs + check-ci failed with `tint backend support not detected`. Root cause was upstream in the GREEN build job `build-windows-release-cl-x86_64`: `slang-tint-windows-x64.zip` download timed out (curl 28) in CMake configure, and `cmake/FetchedSharedLibrary.cmake` then fell back to a stale on-runner archive missing `slang-tint.dll` — producing a bad artifact without failing the build. Rerunning `--failed` would reuse the bad artifact and fail again; the correct action is `gh run rerun <run-id> --job <build-job-id>`, which reruns the build job AND its dependents (test jobs + check-ci). Label `dep-fetch-network`. Verify with: download URL returns 200 at sweep time (transient, not outage) + a concurrent same-job run on another PR green with tint in `Supported backends`. The dep-fetch-network bucket ran 15 hits / 11 PRs / 7d — systemic fix would be retry-with-backoff or a mirror in FetchedSharedLibrary.cmake, plus failing the build when the fallback archive lacks the dll.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797257275728-slang-tint-download-timeout-fails-win-x86-64-test-.md`_
