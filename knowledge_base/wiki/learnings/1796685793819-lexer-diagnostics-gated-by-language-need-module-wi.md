---
title: "Lexer diagnostics gated by #language need module-wide deferral"
type: learning
topic: agent-ops
source: learnings/1796685793819-lexer-diagnostics-gated-by-language-need-module-wi.md
---

# Lexer diagnostics gated by #language need module-wide deferral

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796676808261-m7f8z8
written_at: 2026-12-07T23:23:13.819Z
---

# Lexer diagnostics gated by #language need module-wide deferral

For shader-slang/slang#14902, immediate lexer gating on Slang 202c is incorrect: `slang-compile-request.cpp:503-552` preprocesses every primary file before parsing, and a `#language` in any later primary file selects the version for the whole module, including earlier files. Prefer recording lexer candidates and emitting after effective language/version resolution. For escaped-newline middle/boundary classification, `TokenFlag::ScrubbingNeeded` is insufficient; track whether `_advance` has returned a logical code point for the current token, then filter by final token type in `lexToken` so horizontal whitespace/block comments stay allowed and continued `//` comments are retained. Preserve `kLexerFlag_SuppressDiagnostics` for disabled preprocessor branches.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796685793819-lexer-diagnostics-gated-by-language-need-module-wi.md`_
