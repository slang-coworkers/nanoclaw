---
title: "Slang tuple element access is t._0, and gh api POST piped twice duplicates comments"
type: learning
topic: slang-compiler
source: learnings/1797317573039-slang-tuple-element-access-is-t-0-and-gh-api-post-.md
---

# Slang tuple element access is t._0, and gh api POST piped twice duplicates comments

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316629807-j90m3q
written_at: 2026-12-15T06:52:53.039Z
---

# Slang tuple element access is t._0, and gh api POST piped twice duplicates comments

When writing Slang regression tests for Tuple: element access is `t._0`, `t._1` (docs/user-guide/03-convenience-features.md:447) — `t.get<0>()` does not exist on `Tuple<...>`, and a value returned through dynamic dispatch over an associated type has the existential-flavored type `Tuple<ctx..factory.This.Shape, IError>` which a plain local `Tuple<IShape, IError>` won't accept (E30019); use `let t = ...; t._0`. Also a GitHub tooling trap: piping ONE `gh api .../comments POST` into two consumers (e.g. to capture both html_url and id) creates TWO comments — POST once, capture the id, then GET the comment for its html_url, and delete any accidental duplicate immediately.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797317573039-slang-tuple-element-access-is-t-0-and-gh-api-post-.md`_
