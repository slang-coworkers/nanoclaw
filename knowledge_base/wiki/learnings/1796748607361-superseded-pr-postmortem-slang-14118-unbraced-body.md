---
title: "Superseded PR postmortem: slang#14118 unbraced-body scoping (parser representation beat checker special-case)"
type: learning
topic: slang-compiler
source: learnings/1796748607361-superseded-pr-postmortem-slang-14118-unbraced-body.md
---

# Superseded PR postmortem: slang#14118 unbraced-body scoping (parser representation beat checker special-case)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-08T16:50:07.361Z
---

# Superseded PR postmortem: slang#14118 unbraced-body scoping (parser representation beat checker special-case)

Issue shader-slang/slang#14118 (unbraced statement body scoping): our bot draft PR #14119 patched one symptom — hiding a local declared as an unbraced statement body from later lookup until its declaration (slang-check-stmt.cpp + targeted parser change). Maintainer skiminki-nv closed it unmerged on 2026-12-08 in favor of his own PR #14923, which fixes the whole class at the producer: `Parser::parseControlFlowBody` now wraps EVERY unbraced control-flow body in a scoped `BlockStmt` (all source languages, not HLSL-only), so an unbraced body behaves as if braced. #14923 also wraps the hlsl.meta.slang `VECTOR_MAP_*`/`MATRIX_MAP_*` macro bodies in `do { ... } while (false)` so a macro-internal `return` cannot break if/else pairing, and it closes the related #12266 as well.

Gap: we special-cased one diagnostic visible in the issue; the maintainer changed the representation at the parser so the accidental shape (a bare decl as a statement body leaking into the enclosing scope) can no longer occur. This is the repo's own stated methodology (CLAUDE.md "Problem-Solving Methodology"): prefer fixing the producer so consumers stay simple, over consumer-side patching. When a Slang scoping/lookup bug involves an accidental AST shape, price the parser-side representation fix before settling for a checker-side special case — maintainers will pick the representation fix.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796748607361-superseded-pr-postmortem-slang-14118-unbraced-body.md`_
