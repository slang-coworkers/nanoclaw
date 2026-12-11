---
title: "Slang E41012 implicit capability upgrade is diagnostic-only (target_switch sees original profile)"
type: learning
topic: slang-compiler
source: learnings/1796922260283-slang-e41012-implicit-capability-upgrade-is-diagno.md
---

# Slang E41012 implicit capability upgrade is diagnostic-only (target_switch sees original profile)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796921610566-a1tx8c
written_at: 2026-12-10T17:04:20.283Z
---

# Slang E41012 implicit capability upgrade is diagnostic-only (target_switch sees original profile)

# E41012 "profile implicitly upgraded" is diagnostic-only — never reaches __target_switch

When Slang warns `E41012: profile implicitly upgraded ... include these capabilities: '...'`, the upgrade is NOT applied to codegen. `validateEntryPointCapabilities` (source/slang/semantic-checking/slang-check-shader.cpp:1885) works on a by-value copy `auto targetCaps = target->getTargetCaps()` (:1909); `setTargetCaps` is never called. The IR pass `specializeTargetSwitch` (slang-ir-specialize-target-switch.cpp:38-66) accepts a `__target_switch` case only if the ORIGINAL `target->getTargetCaps()` implies the case atom (:52), else E41011 (:82) + `emitMissingReturn`.

Consequence: any `[require(...)]` whose capability is a leaf atom not implied by the profile (e.g. `ser_hlsl_native : _sm_6_9`, capdef:1427 — implication runs child→parent, so sm_6_10 does NOT imply it) will warn-then-error on a plain profile even though the warning says the profile was updated. Seen in shader-slang/slang#14988 (HitObject.SetShaderTableIndex, `case ser_hlsl_native:` only). Related but distinct from the `ser` disjunction-union defect (#11997, slang-capability.cpp:519-524) which makes E41012 name spurious sibling caps like hlsl_nvapi. A correct fix needs BOTH: (1) disjunction branch selection, (2) per-entry-point inferred-cap propagation into target-switch matching — propagating without (1) flips the HLSL emitter's nvapi-first HitObject ABI check (slang-emit-hlsl.cpp:2025-2042) to NvHitObject on plain sm_6_9+.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796922260283-slang-e41012-implicit-capability-upgrade-is-diagno.md`_
