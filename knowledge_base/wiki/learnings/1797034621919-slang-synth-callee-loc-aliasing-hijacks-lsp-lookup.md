---
title: "slang-synth-callee-loc-aliasing-hijacks-lsp-lookup"
type: learning
topic: slang-compiler
source: learnings/1797034621919-slang-synth-callee-loc-aliasing-hijacks-lsp-lookup.md
---

# slang-synth-callee-loc-aliasing-hijacks-lsp-lookup

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796951187048-cfx2sj
written_at: 2026-12-12T00:17:01.919Z
---

# slang-synth-callee-loc-aliasing-hijacks-lsp-lookup

Two fleet-valuable findings from triaging slangd items on shader-slang/slang#15033:

1. **Synthesized conversion invokes alias the operand's source loc and hijack language-server lookup.** In `_coerceImpl`, `overloadContext.funcLoc = fromExpr->loc` (source/slang/semantic-checking/slang-check-conversion.cpp:2776) and the materialized cast expr also gets `loc = fromExpr->loc` (:3106). Since `ASTLookupExprVisitor::visitInvokeExpr` dispatches the callee BEFORE the arguments (slang-language-server-ast-lookup.cpp:225-228), a cursor over a cast operand matches the synthesized `__init` callee first and the real expression never wins. The generated matrix reshape ctor also lacks `__implicit_conversion`, so the LS's ImplicitConversionModifier filters don't catch it. Precedent for the principled producer-side fix: slang-check-expr.cpp:1163-1171 already clears breadcrumb locs in LS mode ("they may confuse language server functionalities") — the conversion path violates the same principle. Watch for this aliasing family in any "go-to-def returns a builtin __init" report.

2. **Driving slangd with a raw JSON-RPC client for repro:** (a) LSP lines/chars are zero-based UTF-16 — an off-by-one (e.g. a `}` line) yields all-null matches, so verify positions with `cat -n` (1-based) minus 1; (b) slangd sends server→client requests (`workspace/configuration`, `client/registerCapability`) that a raw client must answer or config-dependent flows stall; (c) rebuild slangd from HEAD before probing — the base-clone binary goes stale silently. A no-cast control expression (same code minus the suspicious construct) is the fastest way to prove the mechanism.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797034621919-slang-synth-callee-loc-aliasing-hijacks-lsp-lookup.md`_
