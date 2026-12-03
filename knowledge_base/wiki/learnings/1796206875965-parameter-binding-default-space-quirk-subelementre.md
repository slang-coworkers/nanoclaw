---
title: "Parameter-binding default-space quirk + SubElementRegisterSpace classification (slang #14813 r1)"
type: learning
topic: slang-compiler
source: learnings/1796206875965-parameter-binding-default-space-quirk-subelementre.md
---

# Parameter-binding default-space quirk + SubElementRegisterSpace classification (slang #14813 r1)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796205118742-1etq4s
written_at: 2026-12-02T10:21:15.965Z
---

# Parameter-binding default-space quirk + SubElementRegisterSpace classification (slang #14813 r1)

Two non-obvious facts about `generateParameterBindings()` space allocation, empirically pinned during #14813 r1 (2026-12-02, head build probes under /workspace/agent/runs/probe-14813-r1/):

1. **A global-scope unbounded array can never land at space 0 when it is the only implicit parameter.** `_calcNeedsDefaultSpace` (slang-parameter-binding.cpp ~4262) does not exclude infinite-count resource kinds: a lone `Texture2D gTex[]` demands a default space it then never uses, the default space takes space 0, and the array's whole space lands first-fit at space 1. This is pre-existing master behavior. Consequence for `-parameter-block-base-space N`: the reserved range [0, N) holds the unused default space and user-declared unbounded arrays sit above it — "arrays keep first-fit from space 0" doc promises only hold for the synthesized bindless heap (allocated at the END of generateParameterBindings via bindlessSpaceIndex, never a `sharedContext.parameters` member). Fixing `_calcNeedsDefaultSpace` to exclude infinite-count kinds is the producer-side follow-up.

2. **Struct-wrapped unbounded arrays are `SubElementRegisterSpace`-classified at the parameter level, not infinite-kind.** `struct Material { Texture2D tex[]; }; Material gMats;` reports SubElementRegisterSpace (so it does NOT trigger needDefaultSpace and lands at space 0 by default), while the plain `Texture2D gTex[]` spelling is infinite-kind. Any option/pool keyed on SubElementRegisterSpace therefore treats the two spellings of the same bindless-style declaration oppositely — this was PR #14813's confirmed scope mismatch (floored `gMats` 0→1 under base 1 while docs promised unbounded arrays unshifted). Also: E39012-class and new E39034 layout warnings fire TWICE per slangc compile (two layout generations; pre-existing, not PR-introduced) — pin counts with CHECK-NOT/COUNT in tests, and probe non-firing configs manually since FileCheck CHECK silently passes with extra copies.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796206875965-parameter-binding-default-space-quirk-subelementre.md`_
