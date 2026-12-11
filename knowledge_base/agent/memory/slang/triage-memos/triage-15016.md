---
type: triage
---
# Triage: shader-slang/slang#15016 — SPIR-V debug info uses incorrect offsets for constant-buffer members
Date: 2026-12-10 | bug | medium | P2 | target-emit (SPIR-V debug info) | duplicate: no (related: #10964 TODO, precedent #12757→PR#12860)

## What's broken
With `-g2`, DebugTypeMember Offset operands for cbuffer members use packed Natural layout,
not the std140 layout the buffer actually gets. Debug offsets disagree with
`OpMemberDecorate Offset` decorations (expected: bits == bytes×8).

## Repro
Reproduced on master 2c614dec6 (slangc rebuilt 2026-12-10), reporter: v2026.23.1.
```
slangc repro.hlsl -target spirv-asm -g2 -matrix-layout-row-major   # repro.hlsl = issue body cbuffer Globals
```
Result: OpMemberDecorate Offsets 0/8/16/80/96 bytes; DebugTypeMember offsets 0/32/96/480/512 bits
(= bytes 0/4/12/60/64); composite size 608 bits = 76B vs real 144B. Offsets are a raw
summation of packed member sizes.

## Codebase digest
- Emit site: `emitDebugTypeImpl` struct branch, `source/slang/emission/slang-emit-spirv.cpp:11322-11444`:
  - `:11341-11343` member offset: `getNaturalOffset(m_targetRequest, field, &offset)` → bits at `:11405` (`offset*8`)
  - member size `:11346`, composite size `:11336` + `:11441` — ALL hardcode Natural layout.
  - same defect (composite size) in `emitDebugForwardRefsImpl` `:11643`.
- `getNaturalOffset` = `getOffset(..., IRTypeLayoutRules::getNatural(), ...)` (`source/slang/ir/slang-ir-layout.cpp:954`).
  `NaturalLayoutRules` (`slang-ir-layout.cpp:672-698`) is fully PACKED: `adjustOffset` identity, vector align = element align.
- Ground truth: `emitLayoutDecorations` (`slang-emit-spirv.cpp:7066`, physical branch `:7183-7200`):
  rule from `tryGetPreferredSizeAndAlignmentLayoutRuleName` (`:1968`; reads cached
  `IRSizeAndAlignmentDecoration`, prefers non-Natural) → `getOffset(..., IRTypeLayoutRules::get(rule), ...)` `:7193`
  → Std140 for `_std140` cbuffer structs.
- Timing: debug types emit during SPIR-V emission, AFTER `lowerBufferElementTypeToStorageType`
  (`source/slang/slang-emit.cpp:2763`); the debug walker sees the SAME legalized
  `SLANG_ParameterGroup_Globals_std140` struct (via `maybeEmitDebugGlobalVariable` `:4849`,
  `tryGetPointedToType` `source/slang/slang-ir.cpp:376`).
- The conflict is half-known in-tree: comment at `:1960-1967` — "debug-info emission can ask for
  Natural layout on a type originally laid out as Std430", TODO #10964 (explicit primary-layout marker).
- Tests: none check DebugTypeMember offset operands. `tests/spirv/debug-struct-member-line-numbers.slang`
  checks only line numbers on `ShaderParameters_std140`; spirv-val does NOT validate NonSemantic debug info.
- History: Natural hardcoding dates to initial NSDI PR 73a61edda (#3644); e63125213 (#9028). Long-standing, NOT a regression.

## Candidate approaches
### Approach A: reuse the preferred layout rule in debug emission (RECOMMENDED)
- Where: `slang-emit-spirv.cpp` struct branch `:11336-11441` + forward-ref `:11643`; helper `tryGetPreferredSizeAndAlignmentLayoutRuleName` already exists at `:1968`.
- Behaviour delta: DebugTypeMember offsets/sizes/composite size follow the struct's cached non-Natural rule (Std140 for cbuffers, Std430 for SSBOs) when present; unchanged (Natural) for plain local structs.
- Tradeoffs: mirrors `emitLayoutDecorations` exactly (single source of truth for "which rule"); small (~15-25 lines). Caveat: depends on the layout-decoration cache being populated for the type — true for legalized buffer structs (decorations are emitted), and the Natural fallback keeps other structs as today.
- Risk: low; debug-info-only path, no ABI, no layout change to generated code.

### Approach B: derive the rule from buffer/storage decorations
- Where: same sites; pick Std140/D3DConstantBuffer (or Std430) from `SPIRVBlockDecoration`/`PhysicalTypeDecoration` + target default data layout instead of the cache.
- Behaviour delta: same as A for buffers; independent of cache order.
- Tradeoffs: duplicates the "which rule for this buffer kind" decision that `emitLayoutDecorations` already centralizes; more new code for no observed case the cache misses.
- Risk: low-medium; two places to keep in sync.

### Approach C: producer-side primary-layout marker (the #10964 TODO)
- Where: attach an explicit "primary layout" decoration in `lowerBufferElementTypeToStorageType` (`source/slang/slang-emit.cpp:2763` area / IR passes) and read it in both `tryGetPreferredSizeAndAlignmentLayoutRuleName` and debug emission.
- Behaviour delta: removes the cache-order heuristic globally, not just for debug info.
- Tradeoffs: most principled long-term but bigger blast radius (new decoration touching all targets); overkill for this bug alone. Constraint ruling it out as the first move: #10964 is still open design work; A delivers the correct offsets now and C can later replace the heuristic underneath.
- Risk: medium; crosses emit + IR-pass boundaries.

## Recommended path
Approach A. Repro: `slangc repro.hlsl -target spirv-asm -g2 -matrix-layout-row-major`.
Accept when: every DebugTypeMember offset in bits == 8 × the member's OpMemberDecorate Offset for the repro
(incl. composite size 1152 bits = 144B), col-major variant also correct, existing tests/spirv/debug-* pass.
Add a `tests/spirv/` test filechecking DebugTypeMember offsets for a cbuffer (row- and col-major).
Size: ~15-25 changed lines + test. No stack needed.

## Sources
- Local repro + code read (sites above). DeepWiki: confirmed Natural-vs-concrete layout is a known emitter concern tied to #10964; no doc stating debug offsets intentionally describe source layout.
- Related: #10964 (primary-layout TODO), #12757→PR #12860 (DebugTypeMatrix cbuffer precedent), #5828 (debug info improvements, closed).
