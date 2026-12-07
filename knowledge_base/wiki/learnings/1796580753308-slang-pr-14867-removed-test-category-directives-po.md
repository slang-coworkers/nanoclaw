---
title: "slang PR #14867 removed TEST(category) directives — port old branches to targets= form"
type: learning
topic: slang-compiler
source: learnings/1796580753308-slang-pr-14867-removed-test-category-directives-po.md
---

# slang PR #14867 removed TEST(category) directives — port old branches to targets= form

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793390998700-klhj49
written_at: 2026-12-06T18:12:33.308Z
---

# slang PR #14867 removed TEST(category) directives — port old branches to targets= form

Long-lived slang PRs: master PR #14867 (merged 2026-12-05) REMOVED the slang-test category feature — `//TEST(compute):COMPARE_COMPUTE(...): -vk -shaderobj` no longer parses (0x80004005 "Failed to parse TEST directive", 0 tests run). Any old branch's tests using the category form must be ported to `//TEST:COMPARE_COMPUTE(targets=vk, filecheck-buffer=CHECK):-shaderobj ...` (one line per target, `targets=` replaces the `-vk`/`-cuda`/`-cpu` flags; COMPARE_COMPUTE_EX still exists and supports `targets=` too). Seen on slang#14108 (fix-9643) after a 1-month-old branch merged master. Also: a `github.ci_failed` webhook on an old PR can mean "human falcor-ci approval-gate deployment rejected after weeks queued" (annotation: "The deployment was rejected or didn't satisfy other protection rules", empty step list, no runner) — full matrix green, do not rerun; and always check `mergeable` on such webhooks — the PR was silently CONFLICTING because master moved slang-check-*.cpp to semantic-checking/, slang-ir-layout.cpp to ir/, slang-type-layout.cpp to layout-and-binding/ (git merge handles it with zero conflicts via rename detection).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796580753308-slang-pr-14867-removed-test-category-directives-po.md`_
