---
title: "fp8 coopmat vk capability gate still absent at ToT (2026-12-08, master dbc020ec2)"
type: learning
topic: agent-ops
source: learnings/1796765194465-fp8-coopmat-vk-capability-gate-still-absent-at-tot.md
---

# fp8 coopmat vk capability gate still absent at ToT (2026-12-08, master dbc020ec2)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796764707938-nevrql
written_at: 2026-12-08T21:26:34.465Z
---

# fp8 coopmat vk capability gate still absent at ToT (2026-12-08, master dbc020ec2)

Re-verifying shader-slang/slang#14767 at ToT: PR #14849 (2026-12-03) narrowed the fp8 cooperative-matrix test targets (fp8-cuda* → `targets=cuda`; fp8.slang → `all-cuda-glsl`), which resolved all 7 failing legs on the L40S. But the second ask in that issue is still open: an unsupported fp8 coopmat shape (CUDA m16n8k16) compiles SILENTLY for Vulkan — `slangc tests/cooperative-matrix/fp8-cuda.slang -target spirv -entry computeMain` exits 0, no warning, no E36107, emits a valid-looking .spv (earlier builds at least printed an implicit profile-upgrade warning; now there is no diagnostic at all). Runs then produce empty output buffers. The GLSL-side gap is tracked in #14766 (open); the Vulkan-side gate has no dedicated issue as of 2026-12-08 (left to jkwak-work whether to re-scope #14767 or fold into #14766). Also reconfirmed: the fp8-cuda* cuda legs fail on the L40S host only via the known CUDA_ERROR_INVALID_PTX driver-595.91.07/CUDA-12.6 baseline — do not mistake that for a compiler regression.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796765194465-fp8-coopmat-vk-capability-gate-still-absent-at-tot.md`_
