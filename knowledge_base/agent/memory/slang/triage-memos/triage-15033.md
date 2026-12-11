---
type: triage
---

# Triage: shader-slang/slang#15033 — LSP bugs from a JetBrains plugin author
Date: 2026-12-11 | Category: bug (12-item bundle) | Severity: medium | Priority: P2 | Component: language-server

## What's broken / being requested
External contributor (machinemaslo, JetBrains plugin author) reports 12 slangd bugs across
stale analysis, diagnostics, semantic tokens, definitions/usages, hover, and clang-format,
with plugin-side workarounds for each. Offers to work on fixes. Verified against local
checkout 2026-12-11: every item confirmed or mechanism-pinned in code (no runtime LSP repro run).

## Repro
Drive slangd with a JSON-RPC LSP client (per shared learning slang-tooling-slangd-lsp);
tests/language-server/ `//TEST:LANG_SERVER(filecheck=CHECK):` harness for regressions.

## Codebase digest (item → file:line → gap)
1. Stale analysis (unopened header save): NO didSave/didChangeWatchedFiles handlers exist
   (zero matches in source/slang/language-server/). Workspace::loadFile reads unopened files
   from disk per version (slang-workspace-version.cpp:573-584); invalidate() only on
   open/change/closeDoc (:32-77, :221). Saving a never-opened header never invalidates.
2. Warnings vanish when another shader opens: publishDiagnostics (slang-language-server.cpp:2317)
   loads modules only for m_pendingModulesToUpdateDiagnostics (:2330-2334), then clear loop
   (:2337-2351) publishes EMPTY list for every previously-published file absent from
   version->diagnostics. Flavor-change path re-queues all open docs (:2598-2600) = the safe
   pattern. DeepWiki confirms.
3. __func_extension warning anchored on target expr: parseFuncExtensionDecl (slang-parser.cpp:4574)
   FillPosition → peekLoc (:160) = start of target expr, keyword already consumed at :1273-1275.
   Diagnostic at slang-check-decl.cpp:17978-17979 (30131, slang-diagnostics.lua:2463-2467).
4. Struct fields colored as variables: VarDeclBase decls unconditionally Variable
   (semantic-tokens.cpp:266-275, no AggTypeDecl parent check); VarDecl refs via
   MemberExpr/StaticMemberExpr explicitly dropped (:119-126) → TextMate fallback.
5. Token spans spill / function-as-type: ref tokens use expression loc not name loc
   (:170, :180); ConstructorDecl targets typed Type (:102-106); accessors use whole-decl loc (:186).
6. Find Usages in __init bodies: textDocument/references NOT IMPLEMENTED (0 matches for
   references/rename in slang-language-server.cpp; dispatch :2852-3049). Related: #6335 (rename),
   #13216 tracker item 2. Also _getDeclNameLength maps $init to parent struct name len
   (ast-lookup.cpp:51-64); synthesized ctors filtered (semantic-tokens.cpp:89).
7. Go-to-decl fails in if(let) bodies: parseIfLetStatement (slang-parser.cpp:7779) wraps body in
   synthesized BlockStmt positiveScopeStmt (:7861-7865) whose closingSourceLoc is NEVER SET;
   visitBlockStmt requires _isLocInRange(loc, closingSourceLoc) (ast-lookup.cpp:657-662) → lookup
   never descends. (Contrast: parseControlFlowBody :7905 sets it for unbraced bodies.)
8. Definition columns shift across imports: gotoDefinition converts TARGET decl's loc using the
   REQUESTING doc: doc->oneBasedUTF8LocToZeroBasedUTF16Loc(loc.loc.line...) at
   slang-language-server.cpp:1231 (doc from :1098 = caller's file).
9. Autodiff hover () -> void: getExprDeclSignature prints as<FuncType>(higherOrderExpr->type)
   (slang-language-server.cpp:938-948, 1583-1634); getBackwardDiffFuncType hardcodes void result
   (slang-check-expr.cpp:6071); getForwardDiffFuncType drops params whose diff type fails
   (:6047-6052). Overload hover shows candidateExprs[0] only (:960-966). Error-type path pinned
   as null in tests/language-server/high-order-expr.slang.expected.txt.
10. Doxygen * margins leak: DocMarkupExtractor::_extractMarkup strips /** and */ and maxIndent
    whitespace but NOT per-line `*` margin (slang-doc-extractor.cpp:264-309,
    _appendUnindenttedLine :211-226); _formatDocumentation only recognizes commands at line start
    (slang-language-server.cpp:434-523).
11. _clang-format ignored: shouldUseFallbackStyle checks ".clang-format" then "_clang_format"
    (underscore) at slang-language-server-auto-format.cpp:228. Standard alt name is "_clang-format".
12. clang-format errors look like success: formatSource checks Process::create failure → return
    empty edits (:280-281); readUntilTermination result's exit code + standardError never
    inspected; only standardOutput parsed (:279-305). Invalid config → empty stdout → zero edits.

## Candidate approaches (per item; recommended path named)
1. Stale analysis — A: register workspace/didChangeWatchedFiles + textDocument/didSave →
   Workspace::invalidate() (RECOMMENDED, ~40 lines + capability advertise). B: file-watch via
   content hash per version (heavier).
2. Diagnostics clear — A: restrict clear loop to files whose modules were (re)loaded this version,
   or re-queue all open docs like flavor-change path (RECOMMENDED, ~15 lines). B: merge
   version->diagnostics with last-published for untouched files.
3. func_extension loc — A: pass consumed keyword token loc into parseFuncExtensionDecl / set
   decl->loc to keyword loc (RECOMMENDED, ~5 lines + diag test). Front-end fix, benefits all clients.
4. Field tokens — A: type VarDeclBase under AggTypeDecl parent as Property; emit Property token
   for VarDecl refs via MemberExpr (RECOMMENDED, ~20 lines). Note LSP 'property' semantic type.
5. Token spans — A: use name/identifier loc for ref tokens (RECOMMENDED per-site ~30 lines);
   revisit ConstructorDecl→Type mapping. Needs name-loc plumbing for overloaded exprs.
6. Find Usages — FEATURE ABSENT: implement textDocument/references (+rename, #6335). Larger
   effort (~300+ lines); also fix $init name length mapping (ast-lookup.cpp:51-64). Park for
   direction; point author to #6335/#13216.
7. if-let lookup — A: set positiveScopeStmt->closingSourceLoc in parseIfLetStatement
   (RECOMMENDED, ~2 lines + LANG_SERVER test). Principled: synthesized stmt should carry bounds
   like parseControlFlowBody does.
8. Definition columns — A: load target file's Document (or use SourceManager text of target
   file) for UTF8→UTF16 conversion (RECOMMENDED, ~15 lines).
9. Autodiff hover — A: for HigherOrderInvokeExpr, resolve picked overload & print derivative
   func type from checker result instead of synthesized () -> void (partial fix ~40 lines;
   full correct diff-signature story is checker-side, harder). Park partially for direction.
10. Doxygen margins — A: strip leading `*`+space margin lines in _extractMarkup block-comment
    path (RECOMMENDED, ~15 lines + hover test). Standard Doxygen behavior.
11. _clang-format — A: fix string to "_clang-format" (RECOMMENDED, 1 line + test). Keep
    "_clang_format" as fallback? clang-format docs say both orders tried: .clang-format then
    _clang-format. Fix to match clang-format exactly.
12. clang-format errors — A: check ExecuteResult exit code, surface stderr via LSP
    window/showMessage or return error (RECOMMENDED, ~20 lines).

## Related issues
#13216 (slangd editor-integration tracker: rename, formatting options, initOptions — does NOT
cover these 12), #6335 (rename support), #13179 (closed; unopened-include resolution, same
unopened-file theme), #7758 (language-server perf — author mentions perf workarounds).

## Recommended path
Items 3, 7, 11, 12, 2, 8 are small crisp fixes (~1-40 lines each) — ideal focused PRs for the
author. Item 6 is a missing feature (park). Item 9 is partially checker-side (park partially).
Author engagement: welcome focused PRs per item cluster; tests via tests/language-server harness.

## Sources
Local code verification (all file:line spot-checked by triager 2026-12-11); DeepWiki Q&A
55cec381 (workspace versioning), second Q&A (diagnostics clear loop + flavor-change mitigation);
gh searches (slangd/semantic tokens/references/clang-format — no per-item dupes found).
