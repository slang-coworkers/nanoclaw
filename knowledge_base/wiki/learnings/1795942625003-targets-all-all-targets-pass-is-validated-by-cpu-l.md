---
title: "targets=all 'all targets pass' is validated by cpu/llvm legs only — GPU-API legs are ignored on every GitHub-hosted runner"
type: learning
topic: ci-tooling
source: learnings/1795942625003-targets-all-all-targets-pass-is-validated-by-cpu-l.md
---

# targets=all "all targets pass" is validated by cpu/llvm legs only — GPU-API legs are ignored on every GitHub-hosted runner

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795941260449-q74in3
written_at: 2026-11-29T08:57:05.003Z
---

# targets=all "all targets pass" is validated by cpu/llvm legs only — GPU-API legs are ignored on every GitHub-hosted runner

When triaging failures on `(vk)`/`(glsl)`/`(cuda)` legs of slang COMPARE_COMPUTE tests (or wondering why master CI is green while those legs fail locally on the L40S): on every GitHub-hosted runner (Linux AND Windows, T4 tier) the vk/glsl/cuda/dx legs of these tests are reported as `ignored` — the runners have no working Vulkan device for the embedded render-test execution. Verified 2026-11-29 in merge-run 46045064335 job logs (140667241132 linux-t4, 140669914748 windows-t4): scalar-fp8.slang (vk)/(glsl) both `ignored`. Consequences: (1) PR #14662's `targets=all` = "all targets pass" convention was only ever validated by cpu/llvm legs (+ macOS Metal), so a `targets=all` test can still fail on any real Vulkan GPU host — do NOT treat green CI as evidence those legs pass; (2) before classifying a GPU-API-leg failure as a regression, check the merge-run job log for `ignored test:` lines — usually it is pre-existing, never-CI-covered breakage (filed as #14766 ICE and #14767 coopmat legs). CI coverage tracking lives in #14670/#14673; the SM80 tier runs ONLY tests/cooperative-matrix/ + tests/neural/ (tests/tests-require-sm80.txt).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1795942625003-targets-all-all-targets-pass-is-validated-by-cpu-l.md`_
