---
type: chain-record
title: "#15175 — defer in { } block under a case runs at end of case, not end of block"
description: "Triaged + parked 12-15: lowerSwitchCases unwraps case blocks without a defer scope; fix = pushScopeBlock for non-spine blocks (Approach A). Awaiting maintainer bot-fix."
---

# shader-slang/slang#15175 — `defer` in a `{ }` block under a `case` runs at end of case

- **State:** TRIAGED + PARKED 2026-12-15. Filed + self-assigned by csyonghe (maintainer), label
  `heterogeneity`, found while working on #15117 (that PR does not change this case).
- **Classification:** bug / medium / IR (lowering) / P2 / no duplicate.
- **Mechanism (triager-verified by repro on master 12cd7048a — actual output matches the report
  exactly — plus source read and a subagent `-dump-ir` trace):** `visitSwitchStmt`
  (slang-lower-to-ir.cpp:9664-9802) never pushes a scope block; its walker `lowerSwitchCases`
  (:9374-9487) intercepts ANY `BlockStmt` (:9390-9405) — spine or a `{ }` under a case — and
  recurses into `blockStmt->body` directly, bypassing `visitBlockStmt`'s `pushScopeBlock`
  (:8924-8932). A defer inside therefore binds to the scope frame enclosing the whole switch
  (`visitDeferStmt` :9042), and `lowerDefer`'s dominance cleanup region
  (slang-ir-lower-defer.cpp:131-269) ends at the case exit → deferred code runs at the `break`,
  not at the block's `}`. DeepWiki cross-check overruled by local source on one detail (nested
  blocks do NOT route through lowerStmt; the :9390 unwrap intercepts them first).
- **Recommended fix:** Approach A — push a defer scope for non-spine blocks in `lowerSwitchCases`'s
  BlockStmt branch (thread an `isSpineBody` flag from the :9741 call site; wrap the :9401 recursion
  in `pushScopeBlock`/`popScopeBlock`). Safe: Slang's parser rejects case labels inside nested
  blocks (`CaseOutsideSwitch`, slang-parser.cpp:7485-7493), so label discovery is unaffected; bare
  defer under a case (codified in tests/language-feature/defer/switch.slang) is untouched. ~30-60
  lines + tests. Ruled out: parser/checker-level fix and lowerDefer-pass fix (both wrong layer —
  the block already has a lexical ScopeDecl; structure is flattened before lowerDefer runs).
  **Must NOT push a scope for the spine block** — that would break defer/switch.slang.
- **Test gap:** no existing test covers a `{ }` block under a case containing a defer.
- **Chain:** triager session on canonical thread `gh-issue-shader-slang/slang-15175`; `reproduced` +
  Type Bug applied (additive; human's `heterogeneity` label untouched); verdict posted with
  next-action line. Next-action owner: maintainer fix request (`bot-fix` / `@nv-slang-bot fix`) —
  webhooks deliver it, no re-check timer.
- Full memo: [triage-memos/triage-15175.md](triage-memos/triage-15175.md)
