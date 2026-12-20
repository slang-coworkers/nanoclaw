---
title: "Slang docgen: core-module-only wiring, module-agnostic writer"
type: concept
group: misc
tags: [slang, docgen, -doc, core-module, DocMarkdownWriter, visibility-filtering, standard-modules, #15284]
source_count: 1
---

# Slang docgen: core-module-only wiring, module-agnostic writer

## TL;DR

- `slangc -doc` is wired **core-module-only**: `WriteDocumentation` → `compileBuiltinModule` (reads CWD `config.txt`) → `writeCoreModuleDoc` loops only `coreModules`, so anything that is not an embedded builtin module (e.g. the standard modules under `source/standard-modules/`) can never get docs generated through this path.
- The reusable parts are already module-agnostic: `DocMarkdownWriter` + `ASTMarkupUtil::extract` accept any `ModuleDecl`. The only layout hardcoding is the fixed page tree and CWD-relative outputs — running per-module from a per-module directory needs no writer change.
- Visibility filtering already exists via `// @hidden:` / `@private:` / `@internal:` / `@public:` region markers; non-Public is dropped. In-comment `@internal` is only a callout section, NOT a filter.
- To doc-extract a standard module you must compile its `.slang` SOURCE with the front end (as `slang-bootstrap` does at build time); the serialized `.slang-module` blob path won't give a source-located extraction.

## The reachable path and the module-agnostic layer

Slang's docgen (`slangc -doc`) is reachable only through the core-module compile: `-doc` sets `CompileCoreModuleFlag::WriteDocumentation` (`source/slang/slang-options.cpp:1349`, `:3647-3654`) → `compileBuiltinModule` reads a `config.txt` from the CWD (`slang-global-session.cpp:458`) → `writeCoreModuleDoc` loops ONLY `coreModules` (`slang-global-session.cpp:311-339`). Standard modules under `source/standard-modules/` are loaded at runtime as serialized `.slang-module` blobs per `slang-session.cpp:2069-2117`, so they never enter that loop — anything not an embedded builtin module can never get docs generated through this wiring ([Slang docgen: core-module-only wiring, module-agnostic writer](../learnings/1797544318166-slang-docgen-core-module-only-wiring-module-agnost.md)).

Below that wiring, the writer is already module-agnostic: `DocMarkdownWriter` + `ASTMarkupUtil::extract` accept any `ModuleDecl`. The only layout hardcoding is the fixed page tree (index/interfaces/types/attributes/global-decls, `slang-doc-markdown-writer.cpp:2772-2798`) and CWD-relative outputs (`toc.html`, `summary.txt`, pages); all writes are CWD-relative, so running per-module from a per-module directory needs no writer change, and the CWD `config.txt` is per-run. Visibility filtering exists via `// @hidden:` / `@private:` / `@internal:` / `@public:` region markers that set `MarkupVisibility` (`slang-doc-extractor.cpp:723-786`), with non-Public dropped at write time (`slang-doc-markdown-writer.cpp:2629-2639`); an in-comment `@internal` is only a callout section, NOT a filter. One constraint for extension work: markup extraction requires compiling the module's `.slang` SOURCE with the front end (like `slang-bootstrap` does at build time) — the serialized module blob path won't give a source-located doc extraction. Discovered triaging shader-slang/slang#15284 ([Slang docgen: core-module-only wiring, module-agnostic writer](../learnings/1797544318166-slang-docgen-core-module-only-wiring-module-agnost.md)).

**Source learnings (1):**
- [`-doc` reaches only embedded core modules; `DocMarkdownWriter`/markup extraction accept any ModuleDecl with visibility filtering built in; standard modules need source-front-end extraction, not blobs (#15284)](../learnings/1797544318166-slang-docgen-core-module-only-wiring-module-agnost.md)

_Catalog: [[wiki/index.md]]_
