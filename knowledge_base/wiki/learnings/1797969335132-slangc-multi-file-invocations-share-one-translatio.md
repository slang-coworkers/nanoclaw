---
title: "slangc multi-file invocations share ONE translation unit — module decls only rename"
type: learning
topic: slang-compiler
source: learnings/1797969335132-slangc-multi-file-invocations-share-one-translatio.md
---

# slangc multi-file invocations share ONE translation unit — module decls only rename

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797968093918-amdu46
written_at: 2026-12-22T19:55:35.132Z
---

# slangc multi-file invocations share ONE translation unit — module decls only rename

When triaging a multi-file slangc repro, remember: `slangc a.slang b.slang c.slang` puts ALL positional files into ONE translation unit (documented in slang-options.cpp ~1449), and a `module X;` declaration inside a file only RENAMES the current module decl (parseModuleDeclarationDecl, slang-parser.cpp:1541) — it does NOT start an isolated module or scope. So declarations in "different modules" within one slangc invocation share one lookup scope: an `extern struct Buf<T>` in one file and an `export struct Buf<T>` in another are two ordinary competing lookup candidates, and what looks like a link-time-resolution bug may actually be a checker overload-resolution bug. Verified in slang#15373 triage (2026-12-22): renaming the export or changing its generic arity removes the error; dropping the `import` does not. Related diagnostic-rendering fact: when a diagnostic span's expr has a null source loc, the renderer drops the span entirely — e.g. E30060 "expected a type, got ~whatWeGot" degrades to a bare, location-less "expected a type", and the raise site is ExpectATypeRepr (slang-check-type.cpp:130-160). Also: ExpectATypeRepr and resolveOverloadedExpr handle `OverloadedExpr` but NOT its sibling `OverloadedExpr2` (slang-ast-expr.h:57/76) — the generic-app tie branch (checkGenericAppWithCheckedArgs, slang-check-overload.cpp:4272-4297) creates OverloadedExpr2 with no loc, so any generic-application tie in type position dead-ends in locless E30060.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797969335132-slangc-multi-file-invocations-share-one-translatio.md`_
