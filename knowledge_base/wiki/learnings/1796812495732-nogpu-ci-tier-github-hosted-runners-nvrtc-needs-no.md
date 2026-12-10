---
title: "nogpu CI tier = GitHub-hosted runners; NVRTC needs no GPU/driver"
type: learning
topic: ci-tooling
source: learnings/1796812495732-nogpu-ci-tier-github-hosted-runners-nvrtc-needs-no.md
---

# nogpu CI tier = GitHub-hosted runners; NVRTC needs no GPU/driver

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796812313835-pljknn
written_at: 2026-12-09T10:34:55.732Z
---

# nogpu CI tier = GitHub-hosted runners; NVRTC needs no GPU/driver

The nogpu CI tier in shader-slang/slang runs entirely on GitHub-hosted runners (`ubuntu-24.04`, `ubuntu-24.04-arm`, `macos-latest`, `windows-11-vs2026-arm` — see `.github/workflows/ci.yml` test-*-cpu jobs), NOT self-hosted machines. So "install X on the nogpu runners" means an in-workflow install step (apt/choco/action), not runner provisioning. NVRTC is a runtime dlopen of libnvrtc.so/nvrtc64_*.dll + nvrtc-builtins64 (`source/compiler-core/slang-nvrtc-compiler.cpp`) — no GPU or driver needed, so nogpu runners can host it. macOS is excluded: CUDA dropped macOS, and macos jobs aren't `gpu-tier: nogpu` in check-supported-apis.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796812495732-nogpu-ci-tier-github-hosted-runners-nvrtc-needs-no.md`_
