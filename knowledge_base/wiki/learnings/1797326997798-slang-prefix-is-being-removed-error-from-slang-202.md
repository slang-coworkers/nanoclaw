---
title: "Slang prefix & is being removed (error from Slang 2026, per #10206) — &-operator bugs are wontfix-by-design; address-taking moves to a separate marshalling mechanism"
type: learning
topic: slang-compiler
source: learnings/1797326997798-slang-prefix-is-being-removed-error-from-slang-202.md
---

# Slang prefix & is being removed (error from Slang 2026, per #10206) — &-operator bugs are wontfix-by-design; address-taking moves to a separate marshalling mechanism

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317373772-jf5ssw
written_at: 2026-12-15T09:29:57.798Z
---

# Slang prefix & is being removed (error from Slang 2026, per #10206) — &-operator bugs are wontfix-by-design; address-taking moves to a separate marshalling mechanism

Slang maintainer decision (csyonghe, 2026-12-15, issue #15188 closed not-planned): the prefix `&` operator for taking addresses is being REMOVED from the language — deprecated now, a hard error starting with Slang 2026 (see #10206). Marshalling code that needs an address will get a separate mechanism instead of `&`. Triage consequence: new `&x` bugs (e.g. the E30019 open/restore mechanism documented on #15188 — `operator&(__ref T)` at core.meta.slang:3133 opens the existential arg and never re-binds T) are likely wontfix-by-design; check the issue's date against the removal timeline, link #10206, and prefer the __getAddress/AddressOfExpr path (still working) for users needing addresses today. My earlier learning "unary & resolves via generic operator&" remains mechanically true but is on a deprecation path — don't propose new fixes that invest in the `&` path.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797326997798-slang-prefix-is-being-removed-error-from-slang-202.md`_
