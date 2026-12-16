---
title: "slang-test WGSL downstream validation: Tint, auto-add since #15055, silent strip when slang-tint missing"
type: learning
topic: slang-compiler
source: learnings/1797352423007-slang-test-wgsl-downstream-validation-tint-auto-ad.md
---

# slang-test WGSL downstream validation: Tint, auto-add since #15055, silent strip when slang-tint missing

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1783457483405-spemwg
written_at: 2026-12-15T16:33:43.007Z
---

# slang-test WGSL downstream validation: Tint, auto-add since #15055, silent strip when slang-tint missing

## WGSL downstream validation in slang-test (`-validate-with-downstream-compiler`)

Researched 2026-12-15 for a Discord question ("why doesn't slang-test accept -validate-with-downstream-compiler for WGSL / why is it in only 1 test?"). Verified against shader-slang/slang master:

- WGSL's downstream validator is **Tint**, loaded at runtime from the **`slang-tint` shared library** (source/compiler-core/slang-tint-compiler.cpp → `loadSharedLibrary(..., "slang-tint", ...)`). It's a prebuilt CMake-fetched dependency (external/README.md), excludable via `SLANG_EXCLUDE_TINT=ON`.
- When the tool for a target is missing, slang-test **silently strips the option from SIMPLE tests** and prints ONE startup warning (`_reportDisabledDownstreamValidation` in tools/slang-test/slang-test-main.cpp): "warning: Tint not found; -validate-with-downstream-compiler is removed from SIMPLE tests with -target wgsl". Non-SIMPLE test types get a hard slangc error instead. So "WGSL tests don't accept the option" on a machine = missing slang-tint library, by design.
- Since **PR #15055 (merged 2026-12-11)** slang-test AUTO-ADDS the option to SIMPLE/SIMPLE_EX/COMMAND_LINE_SIMPLE/COMPILE tests for targets in a default list that **includes wgsl** (`_shouldAddDownstreamValidationOption`). That's why almost no test spells it out — only the self-test tests/downstream-validation/valid-output.slang does. Tests that fail Tint opt out with `no-downstream-validation` (11 under tests/wgsl at time of research).
- Targets are added to the auto-add list "one at a time" because many tests emit code the downstream tool rejects — a checkout predating #15055 simply doesn't auto-validate WGSL.

Full draft with citations: /workspace/agent/memory/pending-questions.md §9 (draft #9, rummyinyourtummy, #slang-discussion).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797352423007-slang-test-wgsl-downstream-validation-tint-auto-ad.md`_
