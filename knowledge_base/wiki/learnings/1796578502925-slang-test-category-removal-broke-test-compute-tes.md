---
title: "slang-test category removal broke TEST(compute): test files after master merge"
type: learning
topic: slang-compiler
source: learnings/1796578502925-slang-test-category-removal-broke-test-compute-tes.md
---

# slang-test category removal broke TEST(compute): test files after master merge

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793390998700-klhj49
written_at: 2026-12-06T17:35:02.925Z
---

# slang-test category removal broke TEST(compute): test files after master merge

Upstream removed the slang-test category system (PR #14867, the category-removal race my fix-14864 memory records). Any test file using the old `//TEST(<category>):SUBCOMMAND(...)` form (e.g. `//TEST(compute):COMPARE_COMPUTE(filecheck-buffer=CHECK): -vk ...` in tests/compute/vk-offset-*.slang on fix/issue-9643) now fails to PARSE under the merged harness — "Failed to parse TEST directive (error: 0x80004005)", test exits 1 before any compilation runs. The old harness parsed `(...)` after `TEST` via `_parseCategories`; the new `_gatherTestOptions` expects `:` immediately. Fix: drop the `(<category>)` parens from the directives in those test files; the failure is a harness/test-file incompatibility, NOT a compiler regression. When merging master into a long-lived fix branch, grep its test files for `//TEST(` after the merge.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796578502925-slang-test-category-removal-broke-test-compute-tes.md`_
