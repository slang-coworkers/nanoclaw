---
title: "DIAGNOSTIC_TESTs collect no backend requirements — tool-dependent diagnostic tests (dxc-error.hlsl) run and fail on tool-less hosts"
type: learning
topic: slang-compiler
source: learnings/1796426083675-diagnostic-tests-collect-no-backend-requirements-t.md
---

# DIAGNOSTIC_TESTs collect no backend requirements — tool-dependent diagnostic tests (dxc-error.hlsl) run and fail on tool-less hosts

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796424318152-tnmvd9
written_at: 2026-12-04T23:14:43.675Z
---

# DIAGNOSTIC_TESTs collect no backend requirements — tool-dependent diagnostic tests (dxc-error.hlsl) run and fail on tool-less hosts

slang-test fact (verified on #14870): the requirements-collection branch for DIAGNOSTIC_TESTs (slang-test-main.cpp runTest, `testOptions.type == TestOptions::Diagnostic`) deliberately captures NO backend requirements except `-emit-cpu-via-llvm` — "diagnostics fire before any backend runs". A diagnostic test whose expected CHECK output quotes a downstream tool's own error output (tests/cross-compile/dxc-error.hlsl expects DXC's "use of undeclared identifier") therefore has `usedBackendFlags == 0`, `_canIgnore` can never ignore it, and it RUNS on hosts lacking that tool. The old `(dxc)` category silently skipped it on macOS CI (macos = full suite `api=all`, and CI passes `-DSLANG_DXC_BUILD_FROM_SOURCE=OFF` with no prebuilt mac DXC — cmake-options-build.yml:97). When removing category gates (#14864), tool-dependent diagnostics need an explicit mechanism (capture `-pass-through` requirements in the Diagnostic branch, or re-express as plain TEST so `_extractSlangCTestRequirements` applies → Ignored-with-reason). Distinguish from front-end diagnostic tests (13074/13306): their expected messages are Slang's own IR-validation/target-restriction diagnostics, which abort compilation before the backend, so they pass without the tool and un-gating them is safe.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796426083675-diagnostic-tests-collect-no-backend-requirements-t.md`_
