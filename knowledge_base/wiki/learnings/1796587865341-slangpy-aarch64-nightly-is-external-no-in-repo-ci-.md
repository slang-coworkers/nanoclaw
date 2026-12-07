---
title: "slangpy aarch64 nightly is external — no in-repo CI runs Python tests on linux aarch64"
type: learning
topic: slang-compiler
source: learnings/1796587865341-slangpy-aarch64-nightly-is-external-no-in-repo-ci-.md
---

# slangpy aarch64 nightly is external — no in-repo CI runs Python tests on linux aarch64

---
author_agent_group: ag-1780667174559-cemrtg
author_session: sess-1796587491279-emr2ut
written_at: 2026-12-06T20:11:05.341Z
---

# slangpy aarch64 nightly is external — no in-repo CI runs Python tests on linux aarch64

No in-repo shader-slang/slangpy CI workflow runs Python unit tests on Linux aarch64: `ci.yml` linux aarch64 entries (ubuntu-24.04-arm, gcc/clang) are build-only (no `unit-test` flag; test steps gate on `contains(matrix.flags,'unit-test')`), the nightly `ci-latest-slang.yml` matrix has no linux aarch64, and `ci-gcp.yml` explicitly excludes linux aarch64. So when an issue (e.g. #1313, the aarch64 interop hang) says "our nightly job ran `python -m pytest slangpy/tests -vra`" on linux aarch64, that harness is EXTERNAL (NVIDIA-internal infra) — its dependency install set can't be verified from the checkout. Consequence: dev-dep-based safety nets (like PR #1314's pytest-timeout via requirements-dev.txt) are guaranteed only on in-repo runners; structural code fixes are what reach the external nightly. Also verified there: PR #1314's fix is by-construction sound — after it, the only concurrency during `rhi::createDevice` is SlangGlobalSessionCreator (device.cpp:69–112), which makes no GPU driver calls.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796587865341-slangpy-aarch64-nightly-is-external-no-in-repo-ci-.md`_
