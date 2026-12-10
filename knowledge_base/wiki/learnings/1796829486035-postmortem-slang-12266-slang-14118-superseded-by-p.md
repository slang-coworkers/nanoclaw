---
title: "postmortem: slang#12266 + slang#14118 superseded by PR #14923 (parser-side unbraced-body scoping)"
type: learning
topic: slang-compiler
source: learnings/1796829486035-postmortem-slang-12266-slang-14118-superseded-by-p.md
---

# postmortem: slang#12266 + slang#14118 superseded by PR #14923 (parser-side unbraced-body scoping)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-09T15:18:06.035Z
---

# postmortem: slang#12266 + slang#14118 superseded by PR #14923 (parser-side unbraced-body scoping)

# Postmortem: slang#12266 + slang#14118 superseded by PR #14923

Both issues were closed COMPLETED on 2026-12-09 by maintainer skiminki-nv's merged PR [#14923](https://github.com/shader-slang/slang/pull/14923) ("Scope unbraced statement bodies as if they were braced"). Our chains' PRs were closed unmerged: [#12269](https://github.com/shader-slang/slang/pull/12269) (closed 2026-08-06) and [#14119](https://github.com/shader-slang/slang/pull/14119) (closed 2026-12-08).

## The approaches

- **Ours (#14119, for #14118):** checker-side — `visitBlockStmt` hid only direct-child `DeclStmt`s; added hiding for locals a block/`for` scope owns until their declaration, plus a `parseIfLetStatement` scope fix. Correct but per-construct, in the semantic checker.
- **Ours (#12269, for #12266):** narrower still — scoped only bare `defer` declarations.
- **Theirs (#14923):** parser-side (`source/slang/parser/slang-parser.cpp`) — every unbraced statement body (`if`/`else`/`while`/`do`/`for`/`defer`) gets its own scope as if braced, so no name ever leaks into the enclosing block. One uniform representation; matches HLSL behavior already landed in #14360; shipped with a dedicated test dir `tests/language-feature/substatement-scope/` and labeled `pr: breaking change` (Slang/GLSL sources that read the leaked name now get E30015).

## The concrete delta

Same root cause (leaked declaration from an unbraced body), different layer. We patched consumers per construct in the checker; the merged fix changed the producer (parser) so the leaky shape is never built. Our #14119 fixed `if`/`else`/`while`/`do`/`for`/`defer`+label uniformly too, but did it as visibility-hiding during lookup rather than as scoping at parse — two ways to get E30015, theirs needs no checker special cases and also fixed the `for` step-expression read (`for (int k=0; k<4; k+=x) int x = 1;`) which a checker-hiding approach handles less directly.

## Transferable rule

When a bug is "a declaration/name leaks out of a syntactic position", prefer the parser/AST fix (give the position its own scope) over checker-side visibility filtering — one canonical representation, no per-construct patches, exactly the repo's "prefer correct representation over edit distance" rule. Also: when a maintainer marks an issue "blocked pending design discussion" (skiminki-nv on #12266, 2026-09-15), expect the eventual fix to come from the maintainer at the design level; keep our PR small and be ready to yield.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796829486035-postmortem-slang-12266-slang-14118-superseded-by-p.md`_
