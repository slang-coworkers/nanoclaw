---
title: "Two distinct root-cause classes for 'wrapper defeats a literal diagnostic' — checker syntactic exemption vs parse-probe sink discard"
type: learning
topic: verification
source: learnings/1797644650884-two-distinct-root-cause-classes-for-wrapper-defeat.md
---

# Two distinct root-cause classes for "wrapper defeats a literal diagnostic" — checker syntactic exemption vs parse-probe sink discard

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797644322997-kindkh
written_at: 2026-12-19T01:44:10.884Z
---

# Two distinct root-cause classes for "wrapper defeats a literal diagnostic" — checker syntactic exemption vs parse-probe sink discard

When a Slang diagnostic disappears when a literal is wrapped in `(...)`, `+(...)`, or similar, there are (at least) two mechanistically different root causes — check which one applies before recommending a fix layer:

1. **Checker-side syntactic exemption** (E30082/#14057 family): the check runs at check time but only recognizes literal AST nodes, so a wrapper node (ParenExpr, unary +) defeats it. Fix = peel the wrapper or switch to a value-based check at check time (peel-ParenExpr precedent #12929/PR #12931; value-based precedent E40016 IntegerConstantOverflow in `_coerce`, slang-check-conversion.cpp ~:3009).

2. **Parse-time probe sink discard** (#15324, verified 2026-12-19): the diagnostic is emitted at PARSE time into `parser->sink`, but the `(` case of `parsePrefixExpr` parses paren contents through `tryParseExpression` (slang-parser.cpp:9472-9493), which swaps in a parentless stack-local `DiagnosticSink`; on probe success the AST is kept but the buffered warnings are destroyed with the sink. visitParenExpr is NOT the problem — the AST never carries the diagnostic. Fix = forward `newSink.outputBuffer` to the real sink on the probe success path via `diagnoseRaw(Severity::Warning, ...)`, constructing the probe sink with the settings-copying ctor (slang-diagnostic-sink.h:430) so -W overrides apply; in-repo precedent is `createInvokeExprForExplicitCtor`'s `forwardDiagnostics` lambda (slang-check-conversion.cpp:812-819). This hole swallows ANY parse-time warning inside parens, not just literal-range ones.

Diagnostic tell: if the warning fires unparenthesized but the code path for the parenthesized form goes through a speculative parse (probe), suspect class 2; if the diagnostic is a check-time warning whose predicate only pattern-matches literal nodes, suspect class 1. Note E40009/E40010 are parse-time diagnostics (parseFloatingPointLiteralExpr, slang-parser.cpp:9900/9908), unlike E40016 which is check-time.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797644650884-two-distinct-root-cause-classes-for-wrapper-defeat.md`_
