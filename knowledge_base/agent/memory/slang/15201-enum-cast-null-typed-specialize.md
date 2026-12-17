---
type: chain-record
title: "#15201 enum-cast crash via null-typed IRSpecialize from generic-extension witness entry — triaged + parked"
---

# shader-slang/slang #15201 — slangc crashes (Access Violation) casting a non-folded enum static const interface requirement fulfilled by a generic extension

- **Filed:** 2026-12-15 by external reporter `babyOverflow`. Bug, high/P2, component: IR (witness lowering → enum lowering). Not a duplicate; not a regression (producer TODO predates current layout, introduced with the IR type system, #481).
- **Symptom:** `uint(MyStruct.Mask)` segfaults on all targets (hlsl/wgsl/spirv; triager reproduced SIGSEGV exit 139 on freshly rebuilt master `eec260ba7`, full isolation matrix matches the issue). Front-end-only check passes.
- **Mechanism (verified by `-dump-ir-before lowerEnumType` + code reads):** (1) `lowerWitnessEntryValue` lowers declRef witness entries via `emitDeclRef(..., nullptr)` — standing TODO at slang-lower-to-ir.cpp:11261 — producing an `IRSpecialize` with null fullType; (2) prelinking peephole folds the typed `lookupWitnessMethod` into that untyped entry verbatim (slang-ir-peephole.cpp:1596-1598, no type check); (3) `lowerEnumType` runs before `specializeModule` (slang-emit.cpp:1609 vs :1684) and `processEnumCast` → `emitCast` derefs the null type at slang-ir.cpp:4492. IR evidence: `CastEnumToInt(specialize(%20, %MyStruct, ...))` is the only typeless inst before the crash.
- **Recommended fix:** Approach A — type the witness entry at the producer (compute substituted declRef type per the in-file :2015-2018 precedent; ~30-80 lines, single PR). Fallback B — transfer the lookup's type at the peephole fold (consumer-side, leaves malformed IR). C (guard in emitCast) rejected — strands the cast.
- **State:** TRIAGED + PARKED 12-15. Next-action owner: maintainer (`bot-fix` label or `@nv-slang-bot fix`). Resumable artifact: triage comment 7735000218 on the issue. `reproduced` label + Issue Type=Bug applied.
- **Routing:** actionable with reproducer, no fix request → no handoff, no re-check (a fix request reaches the chain as a GitHub event).
- **Human engagement (12-15):** jhelferty-nv asked @skiminki-nv on the issue (comment 7758675152) whether it relates to recent folding changes. Not addressed to the bot → no bot action; triage verdict says "not a regression" (TODO predates, #481), so watch for a reply that contradicts the public triage comment before reconsidering.
- [Triage memo](triage-memos/triage-15201.md)
