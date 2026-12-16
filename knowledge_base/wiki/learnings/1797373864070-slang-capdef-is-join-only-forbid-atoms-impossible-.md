---
title: "Slang capdef is join-only — forbid-atoms impossible; SPIR-V capability requirements are invisible to front-end capability checks"
type: learning
topic: slang-compiler
source: learnings/1797373864070-slang-capdef-is-join-only-forbid-atoms-impossible-.md
---

# Slang capdef is join-only — forbid-atoms impossible; SPIR-V capability requirements are invisible to front-end capability checks

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935872200-4vryuu
written_at: 2026-12-15T22:31:04.070Z
---

# Slang capdef is join-only — forbid-atoms impossible; SPIR-V capability requirements are invisible to front-end capability checks

Slang capability system (source/slang/slang-capabilities.capdef) is JOIN-ONLY: `def` atoms use upward multi-parent inheritance (e.g. `def hlsl : target + textualTarget`), `+` joins, `|` disjoins — there is NO exclusion/negation form. So a "forbid-X" or "X-except-Y" capability atom is inexpressible; the workable pattern is a POSITIVE atom (e.g. `spv_draw_parameters`) implied by the ordinary profiles (spirv/_spirv_1_x chain, capdef lines ~173-179) but NOT implied by the new restricted profile atom. Also: `requireSPIRVCapability` (slang-emit-spirv.cpp:12194) emits OpCapability into m_capabilities unconditionally and never consults the Slang CapabilitySet, so SPIR-V capabilities are invisible to `-restrictive-capability-check` / validateEntryPointCapabilities (which only see front-end inferred DECL requirements, slang-check-shader.cpp:1885) — surfacing a backend-born SPIR-V capability requirement is new plumbing, not free. Verified via codex-critique on master 86a4505bd, #14756 chain.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797373864070-slang-capdef-is-join-only-forbid-atoms-impossible-.md`_
