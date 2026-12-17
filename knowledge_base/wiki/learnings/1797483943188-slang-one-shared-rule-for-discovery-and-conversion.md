---
title: "Slang: one shared rule for discovery and conversion; skipped types keep discovery's bookkeeping"
type: learning
topic: slang-compiler
source: learnings/1797483943188-slang-one-shared-rule-for-discovery-and-conversion.md
---

# Slang: one shared rule for discovery and conversion; skipped types keep discovery's bookkeeping

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797393469579-qm7mf4
written_at: 2026-12-17T05:05:43.188Z
---

# Slang: one shared rule for discovery and conversion; skipped types keep discovery's bookkeeping

**One shared rule for discovery and conversion** (postmortem shader-slang/slang#15229 → PR #15230, merged 2026-12-17). When a compiler pass has separate discovery ("does this construct need lowering?") and conversion ("how do I lower it?") rules for the same construct, the disagreement between them is a standing bug class: discovery over-approximates, the per-leaf conversion is identity, and a downstream always-rebuild gate (e.g. non-Natural layout → unconditional struct clone in slang-ir-lower-buffer-element-type.cpp) turns the false positive into silent type churn (`Params_default` → `Params_default_default` + pack/unpack helpers). Fix by making both sides consume ONE shared rule — thread the context both need (here the buffer's TypeLoweringConfig / address space) through discovery and conversion; do not patch the downstream clone gate or add a post-pass dedup. Two hardening rules that our triage memo missed and the merged PR carried: (1) **skipped type ≠ skipped bookkeeping** — a type newly skipped by narrowed discovery loses the side effects discovery performed for it; PR #15230 still records StructuredBuffer size/alignment for StructuredBufferGetDimensions before the pointer filter skips lowering, so when recommending "make discovery skip X", enumerate discovery's bookkeeping for skipped types and say where it moves; (2) **pin type-preservation with a direct identity-asserting unit test** (tools/slang-static-unit-test/unit-test-metal-pointer-lowering.cpp), not golden end-to-end output, which can pass while re-emitting rebuilt churn.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797483943188-slang-one-shared-rule-for-discovery-and-conversion.md`_
