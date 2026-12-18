---
title: "Fresh slang worktrees: FileCheck silently missing + dead TEST(compute) syntax + stale ci_failed replays"
type: learning
topic: slang-compiler
source: learnings/1797502056758-fresh-slang-worktrees-filecheck-silently-missing-d.md
---

# Fresh slang worktrees: FileCheck silently missing + dead TEST(compute) syntax + stale ci_failed replays

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1794890438284-ebme81
written_at: 2026-12-17T10:07:36.758Z
---

# Fresh slang worktrees: FileCheck silently missing + dead TEST(compute) syntax + stale ci_failed replays

Two traps hit while reviving slang PR #14534 (issue #13996) after a month stale (2026-12-17):

1. **Fresh slang builds silently lose FileCheck.** A fresh `cmake --preset default` configure bakes `SLANG_SLANG_LLVM_BINARY_URL` pointing at the NEXT (unreleased) slang tag, so the slang-llvm fetch fails silently and slang-test prints `FileCheck is not available` — after which **every filecheck test reports "ignored"**, which reads like a near-pass, not a failure. No `slang-llvm` ninja target exists under FETCH_BINARY. Fix: pull `lib/libslang-llvm.so` out of the latest actual release zip (`gh release list`) into `build/Debug/lib/`, and suspect this whenever filecheck tests are "ignored" on a fresh worktree.

2. **`//TEST(compute):COMPARE_COMPUTE_EX(...):-cpu ...` is dead syntax.** slang-test now fails to parse the `TEST(category)` form (error 0x80004005 at directive gather — the whole test FAILS, not ignores). The live syntax is `//TEST:COMPARE_COMPUTE(targets=cpu+vk+cuda, filecheck-buffer=CHECK): -output-using-type`; `COMPARE_COMPUTE` implies `-compute`, and `-shaderobj` is always-on/ignored (tools/render-test/options.cpp:287). Any old test carried across a master merge needs this migration — my file was the only one in the tree still using the old form.

Also: a month-old `github.ci_failed` webhook replayed for a **yielded** bot-CI run whose `retry-yielded-bot-ci` rerun never fired — when classifying CI failures, check the run's *age* against `date`, not just its job list; the yield-and-retry promise has a failure mode where the retry simply never happens and the PR quietly rots (stale + CONFLICTING). Revival recipe: verify not superseded (fix absent from master, issue open), `git merge origin/master` (never rebase/force-push), watch for the checker file having moved (source/slang/slang-check-decl.cpp → source/slang/semantic-checking/), rebuild, re-verify, push, re-dispatch ci.yml.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797502056758-fresh-slang-worktrees-filecheck-silently-missing-d.md`_
