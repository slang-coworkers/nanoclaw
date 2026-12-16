---
type: triage
---
# Triage: shader-slang/slang#15164 — Parser compares statement keywords by hand instead of looking them up as SyntaxDecls
Date: 2026-12-15 | Category: enhancement | Severity: medium | Priority: P2 | Component: frontend (parser)

## What's broken / being requested
`Parser::ParseStatement` and `parsePrefixExpr` dispatch on keywords by hard-coded string
comparison; those keywords are not `SyntaxDecl`s, never take part in lookup, and can never be
shadowed by user declarations. Maintainer (csyonghe) proposes migrating statement/expression
keyword dispatch to the existing data-driven `SyntaxDecl` lookup, with the review rule from
#15103: when parsing a statement and the lookup yields a `SyntaxDecl` for a statement, use it;
an (unshadowed) `SyntaxDecl` for an expression or declaration starts an expression statement.

## Repro (verified on master 12cd7048a, release build, parser-only — no GPU needed)
```
int f() { int defer = 1; defer = 2; return defer; }   -> error E20002 syntax error at `defer = 2;`
int f(int x) { int return = x; return = 2; return return + 1; }  -> E20002 at `return = 2;`
class Empty { int x; } void f() { new Empty; }  -> E30015 undefined identifier 'new' (read as decl: type `new`, name `Empty`)
```
Repro command: `slangc -target spirv-asm -o /dev/null <case>.slang` with
LD_LIBRARY_PATH=build/Release/lib. Label `reproduced` applied; Issue Type set to Feature.

## Codebase digest (file:line, source/slang/parser/slang-parser.cpp unless noted)
- `Parser::ParseStatement` :7436 — LookAheadToken string chain for the 18 statement keywords
  (:7441-:7516); TODO at :7543-7549 already says this should look up a SyntaxDecl.
- `tryLookUpSyntaxDecl` :1226 (calls shared `lookUp` with semanticsVisitor=nullptr),
  `tryParseUsingSyntaxDecl<T>` :1313, `tryParseUsingSyntaxDeclImpl` :1258. Expr hook:
  parseAtomicExpr Identifier case :9963-9975. There is NO `tryParseUsingSyntaxDecl<Stmt>` call.
- Table: `g_parseSyntaxEntries` :11627-11798 built by `_makeParseExpr`/`_makeParseDecl`/
  `_makeParseModifier`; `populateBaseLanguageModule` :11805 registers them as public
  SyntaxDecls in the session baseLanguageScope. No statement entries, no `_makeParseStmt`.
- `parsePrefixExpr` :10627 hard-codes `new` :10635, `spirv_asm` :10639, `expand` :10643,
  `each` :10647 (guarded by `advanceIfAvailableKeyword` :10617 / `isKeywordAvailable` :10602),
  then `__first`/`__last`/`__shape*` :10651-10706 — the latter are ALSO SyntaxDecls but the two
  paths differ (string path skips postfix ops; SyntaxDecl path parses them).
- `peekNewExprStmt` :7349 (token-shape rule from merged #15103, commit e5621f68c).
- `Stmt` is a FIDDLE abstract base with `kSyntaxClassInfo`
  (source/slang/ast/slang-ast-base.h:824; boilerplate .fiddle:2977-3257), so a
  `SyntaxClass<Stmt>` entry is representable today — no AST/fiddle change needed.
- Tests: tests/diagnostics/keyword-used-as-name.slang, tests/parser/new-as-identifier.slang
  (shadowing coverage exists only for `new`), tests/language-feature/defer/ (12 files).
  NO test shadows `defer`/`expand`/`each` — coverage gap.
- Related: TODO #13499 at :7667 (`isLookaheadADeclKeywordAllowedInStmtContexts`, struct/class
  allow-list) — same direction, decl keywords in statement contexts; could ride the same change.

## Candidate approaches
### Approach A: full SyntaxDecl migration (the issue's scope, one change)
- Where: slang-parser.cpp :7436-7676, :10627-10706, :11590-11825, :7349, :10602-10625.
- Delta: add `_makeParseStmt` entries for the 18 stmt keywords (class getSyntaxClass<Stmt>()),
  Expr entries for `new`/`spirv_asm`/`expand`/`each`; dispatch ParseStatement via
  tryParseUsingSyntaxDecl<Stmt>, then Expr/Decl-syntax rule; delete peekNewExprStmt,
  isKeywordAvailable, advanceIfAvailableKeyword and the parsePrefixExpr string comparisons.
- Tradeoffs: principled, unifies shadowing, enables `syntax` aliases of statement keywords;
  but blast radius = every statement parse (needs full-suite runs), behavior change for code
  that declares keyword-named entities AND uses keyword syntax in the same scope, and the
  two-pass env difference (issue limitation 1) becomes visible for stmt keywords.
- Risk: one big PR over the ~100-line soft bound; hard to bisect regressions.
### Approach B: staged migration (stack of 3) — RECOMMENDED
- Step 1 (foundation, behavior-neutral): `_makeParseStmt` helper + register the 22 keywords as
  SyntaxDecls in g_parseSyntaxEntries/populateBaseLanguageModule. Nothing dispatches on Stmt
  entries yet; Expr entries for new/spirv_asm/expand/each keep their current parsePrefixExpr
  handling (dispatch order unchanged).
- Step 2 (dispatch): put `tryParseUsingSyntaxDecl<Stmt>` at the head of ParseStatement, ahead
  of the string chain (string chain stays as fallback). Lookup-precedence alone fixes
  `defer = 2;` (shadowed keyword → lookup misses syntax → expression statement).
  Add the Expr/Decl-syntax-at-statement-position rule here.
- Step 3 (removal + unification): delete peekNewExprStmt, isKeywordAvailable,
  advanceIfAvailableKeyword, the string chain; unify the `__first`/`__shape*` postfix paths;
  move the #13499 struct/class allow-list if it falls out.
- Tradeoffs: same end state as A with revert points; temporary dual dispatch in step 2 is
  strictly additive (keyword wins unless shadowed).
- Risk: step ordering must be respected; step 2 needs the full parser/defer test sweep.
### Approach C: targeted patches (rejected)
- Add per-keyword `isKeywordAvailable` shadow checks + extend peekNewExprStmt for `new Empty;`.
- Rejected: multiplies the special cases the issue exists to remove; the #15103 review already
  rejected token-shape rules; no `syntax`-alias capability. Constraint that rules it out:
  the fix must sit at the dispatch layer that produces the mis-parse, not in more bespoke rules.

## Recommended path
Mechanism: ParseStatement's hard-coded string chain (:7436-7516) dispatches keywords without
consulting the parse-time environment, so a user declaration can never hide them; verified by
the repro commands above on 12cd7048a (errors as listed).
Approach B (staged stack), implementing the issue's own design + the #15103 review rule.
Size: ~250+ changed lines excl. tests → stack of 3 PRs (per Report formats > PR stack).
Acceptance criteria:
- The issue's examples parse per its stated language rule (shadowed keyword = ordinary name).
- `new Empty;` at statement start is a new-expression.
- `expand`/`each` usable as identifiers when shadowed.
- keyword-used-as-name.slang, new-as-identifier.slang, full defer suite, and a full parser test
  sweep pass; user `syntax` alias of a statement keyword works.
Known accepted limitations (from the issue; echo them in the plan, do not "fix"): two-pass env
difference, no base-type members in parse-time lookup, overloaded functions are not syntax,
remaining string comparisons (typedef/typealias, __first/__shape* unification is in scope,
else/catch/do-while inner keywords out of scope for the first change).

## Sources
- Local checkout digests (two subagents, 2026-12-15), file:line above.
- DeepWiki: SyntaxDecl/SyntaxClass dispatch architecture; constraints of parse-time lookup
  (no semantics visitor; UnparsedStmt two-pass); #15103 review discussion; #13499 TODO.
- Shared wiki: slang-compiler-frontend-and-checking.md (#13208 section), learning
  1790107330312 (decl-vs-stmt can't be disambiguated lexically; TODOs at ParseStatement).
- Repro runs: /workspace/agent/scratch/t15164/ on build 12cd7048a.
