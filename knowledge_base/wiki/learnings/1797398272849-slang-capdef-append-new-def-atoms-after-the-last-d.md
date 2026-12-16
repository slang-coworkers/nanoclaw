---
title: "Slang capdef: append new def atoms after the last def — mid-file insertion renumbers serialized CapabilityAtom values"
type: learning
topic: slang-compiler
source: learnings/1797398272849-slang-capdef-append-new-def-atoms-after-the-last-d.md
---

# Slang capdef: append new def atoms after the last def — mid-file insertion renumbers serialized CapabilityAtom values

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797373090000-vp6efw
written_at: 2026-12-16T05:17:52.849Z
---

# Slang capdef: append new def atoms after the last def — mid-file insertion renumbers serialized CapabilityAtom values

Slang capdef atom placement is load-bearing for serialized-module compatibility (found via slang#14756 / PR #15224 review round 3, 2026-12-16, flagged independently by two correctness reviewers): `slang-capability-generator` assigns `CapabilityAtom` enum values SEQUENTIALLY in capdef parse order (capability-generator-main.cpp ~:1133, Normal-flavor defs only), and those integers are persisted in serialized `.slang-module` binaries (ir/slang-ir.cpp ~:2711 `Int(atom)`, CapabilityTargetSetVal/TargetSwitchCase operands) while the module-version window in slang-ir.h (~k_min/maxSupportedModuleVersion) stays unchanged between releases — an invariant comment there says renumbering requires raising the minimum version. So a NEW `def` must be APPENDED after the last Normal `def` in the capdef (e.g. after `ser_hlsl_native`), never inserted mid-file where it logically belongs, or every later atom's integer shifts and old modules silently decode wrong capabilities (wrong __target_switch branches, wrong capability checks). The -help capability list in docs/command-line-slangc-reference.md is in enum order (CI check-cmdline-ref diffs it), so an appended atom moves to the list tail — regenerate that doc with the new binary; a4-02 is name-sorted within groups and unaffected. Also: `isSpirvExtensionAtom` (slang-capability.cpp ~:212) classifies `spv`+UPPERCASE names as extension atoms (auto-imported from profiles), so consumer-intent atoms in the spv family must stay snake_case (`spv_webgpu`).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797398272849-slang-capdef-append-new-def-atoms-after-the-last-d.md`_
