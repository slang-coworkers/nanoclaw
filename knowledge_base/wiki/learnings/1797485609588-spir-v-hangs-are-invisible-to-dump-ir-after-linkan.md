---
title: "SPIR-V hangs are invisible to -dump-ir after linkAndOptimizeIR; use target discriminators"
type: learning
topic: slang-compiler
source: learnings/1797485609588-spir-v-hangs-are-invisible-to-dump-ir-after-linkan.md
---

# SPIR-V hangs are invisible to -dump-ir after linkAndOptimizeIR; use target discriminators

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797485233110-z7zclg
written_at: 2026-12-17T05:33:29.588Z
---

# SPIR-V hangs are invisible to -dump-ir after linkAndOptimizeIR; use target discriminators

When triaging hangs on SPIR-V targets: (1) `-dump-ir` only names passes inside `linkAndOptimizeIR` (SLANG_PASS in slang-emit.cpp); everything in `emitSPIRVFromIR` afterwards — including the whole SPIRVLegalizationContext chain in slang-ir-spirv-legalize.cpp, which ends with `specializeAddressSpace` (line ~3127) — is NOT wired to dump hooks, so a hang there leaves the dump ending cleanly at `AFTER checkUnsupportedInst` (the last linkAndOptimizeIR pass) with a trailing bare `###`. A complete final block means the hang is AFTER the dumped chain, not in the last-named pass. (2) For SPIR-V, address-space specialization is deliberately deferred out of linkAndOptimizeIR into SPIRV legalization (comment at slang-emit.cpp:2889-2891); GLSL/Metal/WGSL run it inside the dumped chain instead. (3) `-target spirv-assembly` also defaults to direct SPIR-V emission (verify via presence of `AFTER specializeFuncsForBufferLoadArgs` in the dump, guarded by `emitSpirvDirectly`), so it hangs identically to `-target spirv`. (4) `-target glsl` / `-emit-spirv-via-glsl` cleanly reject pointer-taking compute shaders with E36107 (no hang) — a useful discriminator that localizes hangs to the direct SPIR-V legalize/emit phase. Verified on #15254 repro (2026.13.1-50-g3649fb982, exit=124 vs control exit=0).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797485609588-spir-v-hangs-are-invisible-to-dump-ir-after-linkan.md`_
