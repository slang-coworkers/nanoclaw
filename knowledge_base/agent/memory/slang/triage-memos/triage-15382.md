---
type: triage
---
# Triage: shader-slang/slang#15382 — slangc crashes when bwd_diff is used on a function with a case that falls through
Date: 2026-12-24 | bug | high | P2 | autodiff (IR passes) | Duplicate: no

## What's broken
Two distinct bwd_diff-only defects on switch statements, both reproduced on master @1b2fae8b0 (fresh Release + Debug builds):
- **Facet A — real fall-through** (non-empty case body flows into the next case/default, no `break`): slangc **segfaults** with no diagnostic (spirv + hlsl, exit 139, core dumped).
- **Facet B — grouped labels** (`case 0:` immediately followed by `default:`, the documented-supported "trivial fall-through"): compiles to **invalid IR** — spirv-opt "terminator instruction outside basic block"; HLSL emit `E99999 unexpected IR opcode`.

Controls verified: `fwd_diff` on the same fall-through function compiles (exit 0); the general (non-autodiff) pipeline fully supports both shapes (~20 tests under `tests/language-feature/switch-fallthrough/`).

## Repro
Repro files: `/workspace/agent/scratch/15382/test-fallthrough.slang`, `test-empty-case.slang` (issue's two snippets verbatim).
- Release slangc (fresh): A → segfault both targets; B → spirv-opt invalid-IR / HLSL E99999.
- **Debug slangc (deciding experiment): A → ICE assert `slang-ir-autodiff-transpose.cpp(200): nextRevBlock->getTerminator() == nullptr`; B → ICE assert `slang-ir-autodiff-transpose.cpp(180): revBlock->getTerminator() == nullptr`.**

## Mechanism (verified by the Debug-build ICE on both repros + code read)
`bwd_diff` → `prepareFuncForBackwardDiff` (slang-ir-autodiff-rev.cpp:128-163; `normalizeCFG` at :159) → cfg-norm (slang-ir-autodiff-cfg-norm.cpp:683) computes per-case regions. With fall-through, case i's region extends into a sibling region, and cfg-norm's consistency `SLANG_RELEASE_ASSERT` (cfg-norm.cpp:656/:669, "…probably because the switch has fall-through, which we don't support", comments at :654-655/:667-668, there since 2023) **passes** — the region endpoint does branch to the break block — so the shape is not rejected there. The transpose pass then reverses regions **assuming they are disjoint**: `reverseCFGRegion` asserts each reverse block starts un-terminated (:180) and is branched-into only once (:200). Overlapping regions get a second terminator emitted into an already-terminated reverse block → Debug: InternalError assert; Release: corrupted IR → segfault (A) or invalid emitted code (B).
- **Facet B precise site:** `processSwitch` (slang-ir-autodiff-transpose.cpp:447-523) dedups *case* labels sharing a block via `reverseLabelEntryBlocks` (:457, :464-485) but reverses the **default region unconditionally** (:488-489). The lowerer reuses one IRBlock for `case 0:`+`default:` (`getLabelForCase`, slang-lower-to-ir.cpp:9341-9368), so the shared block is reversed twice. Case↔case grouping works today (tests/autodiff/reverse-switch-case.slang) — only case↔default grouping breaks.

## Codebase digest (file:line)
- slang-ir-autodiff-transpose.cpp:170-211 `reverseCFGRegion` (:180/:200 = observed ICE sites); :447-523 `processSwitch`; :464-485 case-label dedup; :488-495 default reversal missing the same dedup.
- slang-ir-autodiff-cfg-norm.cpp:626-674 `normalizeBreakableRegion` switch arm; :656/:669 unchecked `as<IRUnconditionalBranch>` deref *inside* the assert condition (crash-capable in its own right, but NOT the crash site for these repros); sink already plumbed but never diagnoses (cfg-norm.h:12).
- slang-ir-autodiff-rev.cpp:128-163 `prepareFuncForBackwardDiff`; :60-75 `diagnoseUnsupportedAbortForBackwardDiff` = the diagnostic precedent; :146-149 diagnoses inside the prep fn.
- slang-diagnostics.lua:6557-6560 `abort-not-supported-in-reverse-mode-auto-diff` (pattern for a new diagnostic).
- slang-lower-to-ir.cpp:9341-9368 `getLabelForCase` (block reuse for grouped labels; auto fall-through branch :9358-9363); :9756-9894 `visitSwitchStmt`.
- Tests: tests/autodiff/reverse-switch-case.slang is the only autodiff switch test (break-terminated; adjacent case↔case shared labels). No fall-through-under-bwd or case↔default coverage.

## Candidate approaches
### A1: Diagnose real fall-through cleanly (Facet A)
- Where: `prepareFuncForBackwardDiff` (rev.cpp scan before normalizeCFG) or cfg-norm's switch arm (sink already there).
- Behaviour delta: segfault → error "switch fall-through is not supported in a reverse-differentiated function; add a break" at the switch's sourceLoc.
- Detection must distinguish real fall-through (a case *body* block unconditionally branches to a sibling case/default label block — distinct blocks) from trivial grouping (labels share one block, empty body) so Facet B keeps working after its own fix.
- Tradeoffs: matches the documented-by-code limitation; does not give the user working gradients. ~40-60 lines + diagnostic test. Risk: low.
### A2: Support real fall-through in reverse mode (Facet A)
- Where: pre-normalization restructure (duplicate fall-through bodies per case / convert switch to if-chain) or teach transpose overlapping-region reversal.
- Tradeoffs: touches core reverse-mode machinery, gradient-accumulation correctness risk; est. 100-300+ lines. Risk: high; needs maintainer direction.
### B1: Extend the processSwitch dedup to the default label (Facet B)
- Where: slang-ir-autodiff-transpose.cpp:488-495 — if defaultLabel's block is already in `reverseLabelEntryBlocks`, reuse that rev entry (and skip the double wiring at :494-495); keep `insertPhiBlockBefore` (:497-508) consistent.
- Behaviour delta: documented-supported grouped labels differentiate correctly instead of emitting invalid IR. ~15-30 lines + test. Risk: low.

## Recommended path
Mechanism: transpose's `reverseCFGRegion` double-reverses overlapping switch regions after cfg-norm fails to reject them (verified by Debug ICE at transpose.cpp:180/:200 on both repros; Release: segfault / invalid IR).
- **B (Facet B) → B1**: genuine bug — grouped labels are documented as supported (user guide) and case↔case grouping already works; extend the existing dedup to the default label.
- **A (Facet A) → A1**: clean diagnostic — fall-through has been an explicit non-goal of the pass since its 2023 origin; do not crash. A2 (real support) is the follow-up design decision for a maintainer.
- Size: one PR ~80-110 lines incl. tests (or a 2-step stack: A1 then B1). Repro: `build/{Release,Debug}/bin/slangc scratch/15382/test-{fallthrough,empty-case}.slang -target spirv -entry main -stage compute`.
- Acceptance: A → clean error in Release AND Debug (no segfault); B → compiles with correct values (CHECK test mirroring reverse-switch-case.slang); existing reverse-switch-case.slang unchanged.

## Sources
- Local code read (see digest); both research subagents + own read of transpose.cpp:140-211/:447-529 and debug-build experiment.
- DeepWiki Q&A (2): confirms bwd-only path, unchecked deref class, and the abort-diagnostic pattern for unsupported reverse-mode constructs.
- Shared wiki hits: #13612 (cfg-norm false-diagnostic trap), #15375 (general-pipeline fall-through SSA safeguard — adjacent, not this).
- Related but not duplicates: #9397 (closed, old general fallthrough SPIR-V validation), #11160 (mixed fwd/bwd crash, different mechanism).
