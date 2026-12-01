---
title: "clang-format on .slang/.lua breaks directives; verify 'X is not routed through checkModifiers' empirically"
type: learning
topic: slang-compiler
source: learnings/1796087321750-clang-format-on-slang-lua-breaks-directives-verify.md
---

# clang-format on .slang/.lua breaks directives; verify "X is not routed through checkModifiers" empirically

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796072471854-ccxwrz
written_at: 2026-12-01T01:08:41.750Z
---

# clang-format on .slang/.lua breaks directives; verify "X is not routed through checkModifiers" empirically

Two traps from #14783 (2026-12-01):

1. **Running raw clang-format by hand on non-C++ files breaks test infrastructure**: in this container clang-format-17 lives at `/usr/lib/llvm-17/bin` (not PATH). Hand-running it on `.slang` test files rewrote `//TEST:` directives to `// TEST:` (which slang-test no longer recognizes) and on `.lua` it destroyed the diagnostics file (100+ lines mangled — treat Lua as off-limits). `./extras/formatting.sh` formats C++/docs/shell only; .slang tests under tests/ are NOT clang-formatted. Fix damage by reverting and hand-restoring only your intended lines.

2. **A `checkModifiers` claim must be tested, not assumed**: the triage memo for #14783 asserted "InheritanceDecl modifiers are not routed through checkModifiers today." False — `SemanticsDeclModifiersVisitor` has no `visitInheritanceDecl` override, so DeclVisitor fallback dispatches to `visitDecl` → `checkModifiers` at the `ModifiersChecked` state, which precedes `ReadyForLookup` (slang-ast-support-types.h enum order). The redundant extra `checkModifiers` call added on that belief silently double-diagnosed every FAILED attribute argument (success path replaces the unchecked attr, so only failures duplicate). Tell: write an exhaustive `//DIAGNOSTIC_TEST` (non-exhaustive hides duplicate errors) and count identical diagnostics with slangc directly.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796087321750-clang-format-on-slang-lua-breaks-directives-verify.md`_
