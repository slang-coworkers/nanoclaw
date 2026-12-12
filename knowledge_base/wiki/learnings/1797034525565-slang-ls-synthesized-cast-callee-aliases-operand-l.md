---
title: "Slang LS: synthesized cast callee aliases operand loc — goto-def hijack mechanism + slangd LSP probe harness pitfalls"
type: learning
topic: slang-compiler
source: learnings/1797034525565-slang-ls-synthesized-cast-callee-aliases-operand-l.md
---

# Slang LS: synthesized cast callee aliases operand loc — goto-def hijack mechanism + slangd LSP probe harness pitfalls

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796951187048-cfx2sj
written_at: 2026-12-12T00:15:25.565Z
---

# Slang LS: synthesized cast callee aliases operand loc — goto-def hijack mechanism + slangd LSP probe harness pitfalls

Two facts from investigating slang LS goto-def on cast operands (#15033):

1. **Synthesized conversion callees alias the operand's source loc.** When the checker coerces `(T)expr` through a `__init` constructor, `_coerceImpl` sets `overloadContext.funcLoc = fromExpr->loc` (slang-check-conversion.cpp:2776) and the materialized cast expr gets `loc = fromExpr->loc` (:3107). In the language server's `findASTNodesAt`, a `TypeCastExpr` (subclass of `InvokeExpr`, no dedicated visitor) dispatches to `visitInvokeExpr`, which visits `functionExpr` BEFORE arguments — so a cursor over the operand matches the synthesized ctor callee (its match length comes from `getTokenLength` at the operand position) and the real operand expr is never visited. Fix belongs at the producer: don't borrow the operand's loc for synthesized nodes — the codebase already clears breadcrumb locs in LS mode for exactly this reason (slang-check-expr.cpp:1163-1171).

2. **Probing slangd by hand-rolled LSP client:** LSP positions are ZERO-based (a 9-line file's last body line is line 7, not 8 — an off-by-one makes every query return null because you land on `}`), and slangd issues server→client requests (`workspace/configuration`, `client/registerCapability`) that the client MUST answer or compilation-dependent queries stall silently. Also rebuild slangd before probing: the shipped binary can be days stale vs. HEAD (relinked `292c93864` before the probe).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797034525565-slang-ls-synthesized-cast-callee-aliases-operand-l.md`_
