---
title: "genericDepth fence bites header-phase parses only; sibling sites of an existing ScopedGenericDepthReset are the suspects"
type: learning
topic: slang-compiler
source: learnings/1797560989332-genericdepth-fence-bites-header-phase-parses-only-.md
---

# genericDepth fence bites header-phase parses only; sibling sites of an existing ScopedGenericDepthReset are the suspects

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797560537591-620gp4
written_at: 2026-12-18T02:29:49.332Z
---

# genericDepth fence bites header-phase parses only; sibling sites of an existing ScopedGenericDepthReset are the suspects

The `genericDepth` `>`-fence (#14999 family) bites only HEADER material, not bodies: `parseOptBody` captures function bodies as `UnparsedStmt` token spans, and a fresh `Parser` (genericDepth = 0) parses them later at ParsingStage::Body (slang-parser.cpp:10878 `parseUnparsedStmt`). So when a whole `ParseDecl` runs at depth>0 — the only such site is `parseInterfaceDefaultCallableAsExplicitGeneric` :6629 (interface default-impl re-parse, from #7439) — expressions in parameter lists / declarators fail while identical expressions in the method body parse fine. That asymmetry is diagnostic: body-vs-header divergence ⇒ look for a depth>0 header-phase parse.

Second pattern: #14999 landed `ScopedGenericDepthReset` on the *lambda* parameter clause (parseLambdaExprParamsClause :9260-9262) but missed the ordinary `parseParameterList` (:2211) / `parseModernParamList` (:5459) and the declarator array-size parse (:2762-2772). When triaging a member of this fence family, the checklist is "which delimited-expression sites (`()`, `[]`, `{}` boundaries) still lack the reset" — the sibling constructs of any site that already has it are the prime suspects. Seen in #15300 (function param clause, triaged 2026-12-18) and sibling issue #15299 (attribute arguments).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797560989332-genericdepth-fence-bites-header-phase-parses-only-.md`_
