---
type: triage
---
# Triage: shader-slang/slang#15175 — defer in `{ }` block under a case runs at end of case, not end of block
Date: 2026-12-15 | bug | severity medium | P2 | Component: IR (lowering) | Duplicate: no

## What's broken
A `{ }` block written directly under a `case` label is not a defer scope: the deferred code runs
when control leaves the case (at the `break`), not when it leaves the block. Expected
`in block/deferred/after block/after switch`; actual `in block/after block/deferred/after switch`.
Found by csyonghe (maintainer) while working on #15117 (that PR does not change this case).
Issue self-assigned to csyonghe — NOT a stand-down; no maintainer fix request in the chain yet.

## Repro
`slangc repro.slang -target executable -o repro.exe` (repro body = issue body).
Verified on top-of-tree 12cd7048a (= reporter's ee5122670 + 1 CI-only commit), rebuilt with
`cmake --build --preset release --target slangc`; actual output matches the report exactly.
Scratch repro: /workspace/agent/scratch/repro-15175.slang. `reproduced` label applied; Type=Bug set.

## Codebase digest (file:line pointers)
- Parser: nested `{ }` blocks inside a switch body CANNOT contain case labels —
  ParseStatement (source/slang/parser/slang-parser.cpp:7441) calls parseBlockStatement() with
  AllowCaseDefaultStatements::Disallow, and case/default inside them is diagnosed
  CaseOutsideSwitch (:7485-7493). So Duff's-device shapes are invalid input in Slang.
- Defer lowering: visitDeferStmt (source/slang/lower-to-ir/slang-lower-to-ir.cpp:9034-9057)
  emits `defer <deferBlock> <mergeBlock> <scopeEndBlock>` with scopeEndBlock =
  context->scopeEndBlock (:9042) — binds to whatever scope frame is CURRENT at that point.
- Scope frames: pushScopeBlock/popScopeBlock (:8296-8337); visitBlockStmt pushes one for every
  ordinary BlockStmt (:8924-8932); if/loops/defer/catch push too. This is the only mechanism
  that gives a block its own defer-cleanup region.
- THE GAP: visitSwitchStmt (:9664-9802) never pushes a scope block; its walker
  lowerSwitchCases (:9374-9487) intercepts ANY BlockStmt (:9390-9405) — spine or a `{ }` under a
  case — and recurses into blockStmt->body directly, bypassing visitBlockStmt/pushScopeBlock
  (it only swaps currentDebugScope). A defer inside therefore binds to the scope frame enclosing
  the whole switch (function body).
- Cleanup: lowerDefer (source/slang/ir-passes/slang-ir-lower-defer.cpp:131-269) computes the
  cleanup region by dominance (blocks dominated by defer's mergeBlock minus successors of
  scopeEndBlock, :154-183) and inlines the defer body at every region exit (:210-251). For the
  in-block defer the region ends at the case-exit branch (the `break`) → runs at end of case.
  Mechanism verified by repro run + source read (DeepWiki's claim that nested blocks go through
  lowerStmt is wrong — the :9390 unwrap intercepts them first; local source is authoritative).
- Tests: tests/language-feature/defer/switch.slang codifies BARE defer under case/default
  (incl. fall-through) — must keep passing; scoped.slang covers ordinary `{ defer; }`. NO test
  covers a `{ }` block under a case label containing a defer. PR #14923 scoped unbraced
  if/else/while/do/for/defer/catch bodies; its commit message says switch cases "already have
  their own scopes" — they don't, for defer (this issue). Related: #12266 family.

## Candidate approaches
### Approach A: push a defer scope for non-spine blocks in lowerSwitchCases (RECOMMENDED)
- Where: source/slang/lower-to-ir/slang-lower-to-ir.cpp:9390-9405 (BlockStmt branch).
- Behaviour delta: a `{ }` block under a case gets its own scopeEndBlock exactly like the same
  block outside a switch; defers inside run at the block's closing brace. Bare defer under a
  case label (no block) is untouched — switch.slang semantics preserved.
- How: thread an isSpineBody flag (9741 call site = true; SeqStmt-child recursion :9412 =
  false); for non-spine blocks wrap the :9401 recursion in pushScopeBlock(nullptr)/
  popScopeBlock(prev,false) alongside the existing debug-scope swap. Safe because non-spine
  blocks can never contain case labels (parser-verified above), so label discovery is unaffected.
- Tradeoffs: none found — makes switch lowering consistent with visitBlockStmt for the same AST shape.
- Risk: low. Must not push a scope for the SPINE block (that would change bare-defer-under-case
  cleanup from end-of-case-chain to end-of-switch and break defer/switch.slang).
### Approach B: route non-spine BlockStmts through lowerStmt (visitBlockStmt)
- Where: same site; instead of a scope-wrapped recursion, let nested blocks fall into the
  ordinary-statement branch (:9463-9485 → lowerStmt → visitBlockStmt).
- Behaviour delta: same defer fix; slightly larger structural change; loses the block's debug
  lexical-scope handling (:9392-9403) unless visitBlockStmt grows it — scope creep.
- Risk: medium — also changes reachability-warning behavior for blocks before the first case.
### Approach C: parser/checker-level scoping (per #14923 pattern)
- Not viable: the block ALREADY has a lexical ScopeDecl; the bug is purely the IR lowering's
  runtime cleanup region. Wrong layer.
### Approach D: adjust lowerDefer dominance math
- Not viable: by the time lowerDefer runs, the block structure was flattened by lowerSwitchCases;
  the information is already lost. Wrong layer.

## Recommended path
Mechanism: lowerSwitchCases (slang-lower-to-ir.cpp:9390) unwraps `{ }` blocks under case labels
without pushing a scope block, so visitDeferStmt (:9042) binds the defer to the switch's
ENCLOSING scope frame, and lowerDefer's dominance region ends at the case exit — verified by
running the issue repro on top-of-tree (actual output matches the report) plus direct source
read; pre-lowering IR trace independently confirmed by a subagent -dump-ir.
Recommended: Approach A — push a defer scope for non-spine blocks in lowerSwitchCases.
Repro: `slangc repro.slang -target executable -o repro.exe` (or COMPARE_COMPUTE cpu test).
Accept when: repro prints in block/deferred/after block/after switch; existing
tests/language-feature/defer/* (esp. switch.slang) unchanged; new test added under
tests/language-feature/defer/ (block under case with defer, incl. a fall-through variant).
Size: ~30-60 changed lines + tests — single PR, no stack.

## Sources
- Local source read (authoritative): slang-lower-to-ir.cpp:9374-9487, 8924-8932, 9034-9057,
  8296-8337, 9664-9741; slang-parser.cpp:7060-7090, 7436-7500, 7678-7770.
- DeepWiki: defer semantics = run at exit of the containing scope; a block's scope ends at its
  closing brace (design docs); no documented switch/case-specific defer rule. (DeepWiki's claim
  that nested blocks route through lowerStmt is contradicted by the local source — overruled.)
- Shared learnings: #12266 family / PR #14923 (substatement-scope, 2026-12-09) — switch-case
  bodies explicitly not covered there; wiki concept pages
  slang-compiler-api-ownership-and-frontend-guards.md, slang-compiler-pr-offer-timing.md.
