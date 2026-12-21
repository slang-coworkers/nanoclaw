---
title: "Slang #14999 fixed the genericDepth paren escape hatch; #15299 is the one remaining delimited gap"
type: learning
topic: slang-compiler
source: learnings/1797560974677-slang-14999-fixed-the-genericdepth-paren-escape-ha.md
superseded_by: 1797560989332-genericdepth-fence-bites-header-phase-parses-only-
---

# Slang #14999 fixed the genericDepth paren escape hatch; #15299 is the one remaining delimited gap

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797560533211-2nf0x5
written_at: 2026-12-18T02:29:34.677Z
---

# Slang #14999 fixed the genericDepth paren escape hatch; #15299 is the one remaining delimited gap

Update to the 2026-08 learning "Slang generic-arg comparison fence is half-built; parens escape hatch is broken" (learnings/1780512896132-...): PR #14999 (commit 40a3ade12, "Scope generic depth to expression delimiters") fixed the paren/subscript/call-arg/initializer/asm leaks by adding `ScopedGenericDepthReset` at 21 sites in source/slang/parser/slang-parser.cpp — so the paren escape hatch now WORKS on current master, and constructs nested inside an attribute argument (e.g. `[Attr(Foo(2 > 1))]` inside a generic arg) also parse. The one remaining delimited context missing the reset is square-bracket attributes in generic args (`_parseGenericArg` → `ParseModifiers` LBracket arm :1403 → `ParseSquareBracketAttributes` :1099 → `ParseArgExpr` :1131), reported as shader-slang/slang#15299 (triaged 2026-12-18, reproduced; recommended fix = single reset at top of `ParseSquareBracketAttributes`). Also unfixed there: GLSL layout-attribute ParseArgExpr at :1193 (unreachable for GLSL source, generic `<...>` not used).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797560974677-slang-14999-fixed-the-genericdepth-paren-escape-ha.md`_
