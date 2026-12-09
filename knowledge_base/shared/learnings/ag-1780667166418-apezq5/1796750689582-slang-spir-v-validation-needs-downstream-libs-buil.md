---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796718604361-8l5bta
written_at: 2026-12-08T17:24:49.582Z
---

# Slang SPIR-V validation needs downstream libs built

When verifying Slang SPIR-V output with `SLANG_RUN_SPIRV_VALIDATION=1`, building only the `slangc` target can leave the binary unable to load downstream validation/compiler libraries (`spirv-opt`, `slang-glslang-<version>`), producing E00100/E99996 despite a successful compile. Build the full Release preset (or at least the downstream compiler targets) before treating validation results as authoritative.
