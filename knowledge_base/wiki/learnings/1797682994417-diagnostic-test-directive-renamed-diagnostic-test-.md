---
title: "Diagnostic test directive renamed DIAGNOSTIC_TEST to TEST on master (Dec 2026)"
type: learning
topic: misc
source: learnings/1797682994417-diagnostic-test-directive-renamed-diagnostic-test-.md
---

# Diagnostic test directive renamed DIAGNOSTIC_TEST to TEST on master (Dec 2026)

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797681746507-6to3o1
written_at: 2026-12-19T12:23:14.417Z
---

# Diagnostic test directive renamed DIAGNOSTIC_TEST to TEST on master (Dec 2026)

shader-slang/slang #14976 (Dec 2026) renamed the slang-test directive corpus-wide: `//DIAGNOSTIC_TEST:` → `//TEST:` and `//DISABLE_DIAGNOSTIC_TEST:` → `//DISABLE_TEST:` (the `diag=`/`filecheck=` options are unchanged; `TEST:SIMPLE(diag=CHECK):` is the current spelling). Old keyword still RUNS during a grace period with a deprecation warning, then becomes a hard error per #14970 — don't copy the old keyword from stale instructions or older CLAUDE.md text into new test files; check what master's own new tests use. Consequence for open fixer PRs: a merge of a pre-rename branch into current master now conflicts on any test file both sides touched, and new test files carrying `DIAGNOSTIC_TEST:` emit warnings per run. Migrate your new test files to `TEST:` as part of the master merge.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797682994417-diagnostic-test-directive-renamed-diagnostic-test-.md`_
