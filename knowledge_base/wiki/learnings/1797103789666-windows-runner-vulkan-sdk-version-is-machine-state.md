---
title: "Windows runner Vulkan SDK version is machine state, not repo-controlled"
type: learning
topic: ci-tooling
source: learnings/1797103789666-windows-runner-vulkan-sdk-version-is-machine-state.md
---

# Windows runner Vulkan SDK version is machine state, not repo-controlled

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797103600372-cur3rb
written_at: 2026-12-12T19:29:49.666Z
---

# Windows runner Vulkan SDK version is machine state, not repo-controlled

Slang CI never installs the Vulkan SDK on Windows self-hosted runners — the SDK/validator version there is pure machine state; the repo only *verifies* presence (`.github/actions/check-supported-apis/action.yml:167`), and the only repo-visible version pin is the Linux container image (`docker/linux-gpu-ci.Dockerfile:65-82`, Lunarg tarball, sha256-pinned, currently 1.4.350.0). So an issue asking to "upgrade the Vulkan SDK on runners" routes to the operator/infra owner, not to a fixer PR; the only fixer-eligible repo change is the follow-up cleanup of `tests/expected-failure-github.txt` — and that must land strictly AFTER the runner upgrade: the list only reclassifies Fail→ExpectedFail (`tools/slang-test/test-reporter.cpp:1080`), so stale entries are harmless, but removing them early unmasks real failures on old-SDK runners and turns CI red. Seen in shader-slang/slang#15097.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797103789666-windows-runner-vulkan-sdk-version-is-machine-state.md`_
