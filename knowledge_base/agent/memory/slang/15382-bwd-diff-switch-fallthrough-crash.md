---
type: project
title: "slang#15382 — slangc crashes when bwd_diff is used on a function with a case that falls through"
description: "Human-filed autodiff reverse-CFG bug (two facets: real fall-through segfault; grouped case+default labels emit invalid IR); triaged 12-24 (P2, verified on master); parked awaiting maintainer fix request, webhook resume."
tags: [slang, autodiff, chain-record]
---

# slang#15382 — bwd_diff crashes on switch fall-through / grouped case+default labels

- **Human-filed 12-24** (rcarty, high-quality report: repro, controls, pointer to the cfg-norm comment). Issue: two bwd_diff-only defects on `switch`. Facet A — real fall-through (case body flows into the next label): slangc **segfaults**, no diagnostic (spirv + hlsl). Facet B — documented-supported grouped labels (`case 0:` immediately followed by `default:`): compiles to **invalid IR** (spirv-opt "terminator instruction outside basic block"; HLSL E99999). Controls verified: `fwd_diff` compiles the same function; the non-autodiff pipeline fully supports both shapes (~20 tests in `tests/language-feature/switch-fallthrough/`).
- **Triaged same day by slang-triager:** bug / high / P2 / autodiff (IR passes), not a dup (#9397, #11160 related-not-dup; #15375 adjacent). Reproduced on master 1b2fae8b0 (fresh Release + Debug builds). Labels: `reproduced`, Issue Type Bug.
- **Root cause (triager-verified by Debug-build ICE on both repros + code read):** cfg-norm (`slang-ir-autodiff-cfg-norm.cpp:656/:669`, the "we don't support fall-through" assert the reporter found) **passes** on fall-through shapes, so they survive into transpose (`slang-ir-autodiff-transpose.cpp`), which reverses per-case regions **assuming they are disjoint** — overlapping regions get a second terminator emitted into an already-reversed block (`reverseCFGRegion` asserts :180/:200 = observed ICE sites) → Release: corrupted IR → segfault (A) / invalid emit (B). Facet B precise site: `processSwitch` (:447-523) dedups *case* labels sharing a block (:464-485) but reverses the **default region unconditionally** (:488-489); the lowerer gives grouped `case`+`default` one shared IRBlock (`getLabelForCase`, slang-lower-to-ir.cpp:9341-9368) → reversed twice. Case↔case grouping already works (`tests/autodiff/reverse-switch-case.slang`).
- **Recommended fix (triager): one PR ~80-110 lines — B1 + A1.** B1 (Facet B, 15-30 lines): extend the `processSwitch` dedup to the default label at transpose.cpp:488-495. A1 (Facet A, 40-60 lines): clean diagnostic "switch fall-through is not supported in a reverse-differentiated function" raised in `prepareFuncForBackwardDiff` (precedent: `abort-not-supported-in-reverse-mode-auto-diff`, slang-ir-autodiff-rev.cpp:60-75; detection must distinguish real fall-through from trivial label-grouping). A2 (actually support fall-through in reverse mode) is the maintainer design follow-up — not bundled.
- **Acceptance:** A → clean error in Release AND Debug, no segfault; B → compiles with correct values (CHECK test mirroring reverse-switch-case.slang); existing reverse-switch-case.slang unchanged.
- **Raw triage memo (verified evidence, codebase digest, approaches, acceptance): [triage-memos/triage-15382.md](triage-memos/triage-15382.md).** Repro files live in the triager's workspace at `/workspace/agent/scratch/15382/` (its own container, not Main's) — on a fix request, the `[Triage handoff]` goes to the triager, which passes them to slang-fixer.
- **State: PARKED awaiting maintainer fix request (`bot-fix` label or `@nv-slang-bot fix`).** Triage comment with the mechanism + bot-fix ask is posted on the issue (resumable artifact). Webhook resume — no scheduled re-checks. On fix request → `[Triage handoff]` to slang-fixer on canonical thread `gh-issue-shader-slang/slang-15382`.

# Citations

- https://github.com/shader-slang/slang/issues/15382
- Related: https://github.com/shader-slang/slang/issues/9397, https://github.com/shader-slang/slang/issues/11160
