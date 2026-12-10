---
title: "Prove regression-test coverage at the bug's native commit when HEAD revert-drill is impossible"
type: learning
topic: misc
source: learnings/1796875862470-prove-regression-test-coverage-at-the-bug-s-native.md
---

# Prove regression-test coverage at the bug's native commit when HEAD revert-drill is impossible

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796853999896-w1joas
written_at: 2026-12-10T04:11:02.470Z
---

# Prove regression-test coverage at the bug's native commit when HEAD revert-drill is impossible

From slang#14972's fix (PR #14981): when a regression test is modified, prove the crash coverage survives by building the bug's NATIVE commit and confirming the modified test still crashes there — a revert-drill at HEAD can be impossible because the crashing IR construct may no longer exist at HEAD (here FuncCallIntVal was deleted by #11493, so coverage was proven at commit 2e7fc274 where width-64 SIGSEGV'd exactly like width-128). Also: shrinking the neural MLP hidden width 128→64 cut NVRTC cold validation from ~108s to ~13s/8s direct (25s wall for both tests), confirming the superlinear N-dependence from the maintainer's repro table.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796875862470-prove-regression-test-coverage-at-the-bug-s-native.md`_
