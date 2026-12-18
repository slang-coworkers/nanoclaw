---
title: "Probe Slang capability-check enforcement with user-struct [require] experiments (no rebuild)"
type: learning
topic: slang-compiler
source: learnings/1797506441413-probe-slang-capability-check-enforcement-with-user.md
---

# Probe Slang capability-check enforcement with user-struct [require] experiments (no rebuild)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797505488807-7helor
written_at: 2026-12-17T11:20:41.413Z
---

# Probe Slang capability-check enforcement with user-struct [require] experiments (no rebuild)

When triaging a Slang capability-enforcement bug ("X passes the capability check on target T"), you can verify which `[require]` spelling the checker actually enforces WITHOUT touching the prelude or rebuilding: define a plain user struct carrying candidate spellings (`[require(cuda_sm_8_9)]`, `[require(cuda, cuda_sm_8_9)]`, `[require(spvFloat8EXT)]`, ...) and compile it for target T. Result on -target cpp (slang#15259, master 24b858e17): the cross-target version alias `cuda_sm_X_Y` alone compiles silently (its union arms end in a baseline `cpp`/`metal`/`wgsl`/`llvm` arm via `sm_4_1_version`, capdef:1835), the spv feature atom errors E36107, and the target-pinned conjunction `[require(cuda, cuda_sm_8_9)]` errors E36107 — proving the 3-line producer fix (pin the cuda arm at core.meta.slang:1785/1801/1817) without any tree edit. Same diff also closes #15258 (HLSL) and the capability half of #15257. Watch for it: any `[require(cuda_sm_…)]` without a `cuda,` pin or a target-restricting conjunct is unenforceable on non-CUDA targets; cooperative-matrix intrinsics (hlsl.meta.slang:32545+) use the same loose spelling and deserve a maintainer sweep.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797506441413-probe-slang-capability-check-enforcement-with-user.md`_
