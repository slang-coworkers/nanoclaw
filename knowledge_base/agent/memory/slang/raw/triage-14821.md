---
type: triage
---
# Triage: shader-slang/slang#14821 — Angle-bracket include operands lose spaces and fail after macro expansion
Date: 2026-12-02 | Category: bug | Severity: low | Priority: P2 | Component: frontend (preprocessor) | Duplicate: no

## What's broken
Two defects, one root cause: `#include <...>` operand is assembled from ordinary-token
spellings, not read as a header-name unit.
1. Literal angle operand: token spellings joined with NO separator → `#include <with space.h>`
   tries `withspace.h` (whitespace lost; comments also vanish).
2. Macro-expanded operand: the angle branch tests the RAW token type; `#include HEADER`
   (HEADER → `<simple.h>`) falls to the string-literal branch → E15102 "expected 'string
   literal' in 'include' directive". C++ [cpp.include] forms header names from macro-expanded
   preprocessing tokens (whitespace treatment implementation-defined) — Slang should too.

## Repro (VERIFIED on top-of-tree master c42da4bd2, rebuilt slangc; -E only, no GPU)
- `#include <with space.h>` → E15300 "failed to find include file 'withspace.h'"
- `#define HEADER <simple.h>` + `#include HEADER` → E15102 "expected 'string literal' in
  'include' directive"; literal `#include <simple.h>` and macro→"simple.h" string both work.

## Codebase digest (file:line)
- `HandleIncludeDirective` — source/slang/preprocessor/slang-preprocessor.cpp:3600.
  Angle branch :3608-3621: `PeekRawTokenType(...) == OpLess`, loop joins
  `AdvanceRawToken(context).getContent()` at :3615 (guards only OpGreater/EndOfFile — no
  NewLine guard). Else branch :3624 `Expect(StringLiteral, TokenInDirective)` — the
  macro-EXPANDING Expect (:2846 peek, :2857 diag; message 15102 from slang-diagnostics.lua:657).
- Join precedent: `_readDirectiveMessage` :4091-4109 reconstructs #error/#warning text using
  `TokenFlag::AfterWhitespace` → single space. Lexer sets AfterWhitespace for the token after
  WhiteSpace/LineComment/BlockComment (source/compiler-core/slang-lexer.cpp:2505-2516) — so an
  AfterWhitespace-join maps comment→1 space, exactly C++ header-name semantics.
- Tokens: Token carries type/flags/loc + content slice into the live source buffer
  (source/compiler-core/slang-token.h:34-49); raw-source slicing precedents:
  JSONLexer::getLexeme (source/compiler-core/slang-json-lexer.cpp:130-136),
  Lexer::findNextLineEnd (slang-lexer.cpp:2694). Lexer is context-free (no directive awareness;
  `#` detection via Pound+AtStartOfLine at slang-preprocessor.cpp:4888) — no header-name token
  type exists and `a < b` makes lexer-level `<`-as-header-name ambiguous without context.
- Path search: joined string → IncludeSystem::findFile (source/compiler-core/slang-include-system.cpp:104-151),
  Mode::System for angle operands.
- Tests: tests/preprocessor/ has include-angle-bracket.slang, include.slang,
  special-macro-include.slang, circular-include/, duplicate-include/ — none cover spaces or
  macro-expanded angle operands.
- Related upstream work: open issue #14558 (pooled lexemes/tokens with trivia) — coordinate
  whitespace-preserving representation if it lands first.

## Candidate approaches
### Approach A: header-name via AfterWhitespace token join (literal + expanded), in HandleIncludeDirective
- Where: slang-preprocessor.cpp:3608-3630 (restructure operand read; extract/generalize the
  _readDirectiveMessage join into a shared helper).
- Behaviour delta: (a) literal case: join spellings inserting one space where AfterWhitespace
  is set → `with space.h` preserved; `foo/**/bar.h` → `foo bar.h` (comment→space, matching
  C++); consecutive spaces/tabs normalize to one (implementation-defined — document it, the
  issue explicitly asks for a documented choice on `//`/`/*`). (b) macro case: peek the
  EXPANDED token (PeekTokenType, not PeekRawTokenType) at :3608; if OpLess, read operand from
  the expanded stream until OpGreater with the same join; else Expect(StringLiteral) as today.
  Add a NewLine stop to the loop for a proper diagnostic instead of running to EndOfFile.
- Tradeoffs: one mechanism for both cases; reuses in-file precedent; no lexer change, no new
  token type; minimal blast radius. Not byte-exact (whitespace normalized) — but that is
  precisely what C++ leaves implementation-defined.
- Risk: expanded-peek begins macro-invocation machinery — make sure a malformed expansion
  (e.g. `<` with no `>`) still produces a sensible diagnostic; ensure the raw `<` literal case
  (which must NOT macro-expand) still works — raw OpLess is never macro-replaced, so peeking
  expanded first is safe for it.

### Approach B: raw-source slicing for the literal case (byte-exact)
- Where: slice SourceView::getContent() between the OpLess and OpGreater token locs (offset
  math per slang-json-lexer.cpp:130 / slang-lexer.cpp:2694) in HandleIncludeDirective; macro
  case still needs Approach A's expanded-token join (expanded tokens' locs point into macro
  bodies — raw slice impossible there).
- Behaviour delta: byte-exact operand (tabs, runs of spaces); comment-like sequences taken
  literally (must be documented).
- Tradeoffs: two divergent mechanisms; `\`-newline continuations inside the operand leak the
  raw backslash+newline into the path unless re-scrubbed (token contents are already scrubbed).
- Risk: medium — scrubbing and divergence edge cases.

### Approach C: new HeaderName token type in the lexer
- Where: slang-token-defs.h X-macro + Lexer + all TokenTypeToString consumers.
- Ruled out by a load-bearing constraint: the lexer is context-free by design and `#include`
  context lives only in the preprocessor; `<` is ambiguous (`a < b`) without directive
  context, so a lexer-level header-name token needs a lexing mode threaded through every
  lex call — high blast radius for no functional gain over A.

## Recommended path
Approach A — fastest correct fix, single code path for both defects, C++-conforming
whitespace treatment (whitespace/comment → one space, documented), no lexer or token-type
changes. Acceptance: both repro commands succeed (header contents appear in -E output,
exit 0); new tests in tests/preprocessor/ (angle operand with space, macro-expanded angle
operand, comment-in-operand normalization); existing tests/preprocessor/ include tests pass;
document the chosen `//`/`/*` treatment in docs/user-guide/ preprocessor section (or PR body +
comment, per maintainer preference).

## Sources
- Local code digests (subagents) over slang-preprocessor.cpp / slang-lexer.cpp / slang-token.h
  / slang-include-system.cpp, all file:line verified by direct reads 2026-12-02.
- DeepWiki Q&A: confirms angle includes are concatenated token spellings (no header-name
  token); token types declared via slang-token-defs.h X-macro; token loc+content-slice is the
  raw-text recovery mechanism.
- Related open issues: #14558 (tokens with trivia — coordinate), #14371 (include path
  simplify-vs-realpath identity, different layer).
- C++ precedent: [lex.header], [cpp.include] as cited in the issue.
