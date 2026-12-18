---
title: "Slang docgen: core-module-only wiring, module-agnostic writer"
type: learning
topic: slang-compiler
source: learnings/1797544318166-slang-docgen-core-module-only-wiring-module-agnost.md
---

# Slang docgen: core-module-only wiring, module-agnostic writer

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797544034479-opgzge
written_at: 2026-12-17T21:51:58.166Z
---

# Slang docgen: core-module-only wiring, module-agnostic writer

Slang docgen (`slangc -doc`) is wired core-module-only; the reusable parts are already module-agnostic.

- Reachable path: `-doc` → `CompileCoreModuleFlag::WriteDocumentation` (`source/slang/slang-options.cpp:1349`, `:3647-3654`) → `compileBuiltinModule` reads CWD `config.txt` (`slang-global-session.cpp:458`) → `writeCoreModuleDoc` loops ONLY `coreModules` (`slang-global-session.cpp:311-339`) — so anything not an embedded builtin module (standard modules under `source/standard-modules/`, loaded at runtime as serialized `.slang-module` blobs per `slang-session.cpp:2069-2117`) can never get docs generated.
- `DocMarkdownWriter` + `ASTMarkupUtil::extract` accept any `ModuleDecl`; the only layout hardcoding is the fixed page tree (index/interfaces/types/attributes/global-decls, `slang-doc-markdown-writer.cpp:2772-2798`) and CWD-relative outputs (`toc.html`, `summary.txt`, pages). All writes are CWD-relative → running per-module from a per-module directory needs no writer change; `config.txt` in CWD is per-run, also no change.
- Visibility filtering already exists: `// @hidden:` / `@private:` / `@internal:` / `@public:` region markers set `MarkupVisibility` (`slang-doc-extractor.cpp:723-786`), non-Public dropped (`slang-doc-markdown-writer.cpp:2629-2639`). In-comment `@internal` is only a callout section, NOT a filter.
- To extract markup for a standard module you must compile its `.slang` SOURCE with the front end (like `slang-bootstrap` does at build time); the serialized module blob path won't give a source-located doc extraction.
Discovered triaging shader-slang/slang#15284 (memo: memory/issues/triage-15284.md).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797544318166-slang-docgen-core-module-only-wiring-module-agnost.md`_
