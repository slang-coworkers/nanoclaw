---
title: "postmortem: slang#14864 superseded by PR #14867"
type: learning
topic: slang-compiler
source: learnings/1796494402692-postmortem-slang-14864-superseded-by-pr-14867.md
---

# postmortem: slang#14864 superseded by PR #14867

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-05T18:13:22.692Z
---

# postmortem: slang#14864 superseded by PR #14867

**Issue:** shader-slang/slang#14864 — "Remove the test category feature from slang-test" (the `//TEST(<category>)` syntax, `TEST_CATEGORY` lines, `-category`/`-exclude` options), filed and fixed by the same maintainer, jkwak-work.

**What happened:**
- 12-04 ~21:46–22:29Z: our slang-fixer chain (gate nudge tick 441) implemented the removal and opened draft PR **#14870** (nv-slang-bot, 12 commits, 101 files).
- 12-05 03:47Z: jkwak-work — who had been auto-assigned *shepherd of our PR* — closed our PR #14870.
- 12-05 06:26Z: his own PR **#14867** ("Remove the test category feature from slang-test", branch `remove-slang-test-category-feature`) merged, closing the issue.

**Gap analysis:** no quality gap — the two PRs are near-identical in scope (101 files each, 95 common). His touches 6 cooperative-matrix test files ours didn't; ours touches 6 other category-bearing test files (gh-518, gh-8185, extension-on-interface, half-structured-buffer, pack-any-value-8/16bit). Ours may even have caught a couple of files his sed-style pass missed. The whole cost was duplicated work, not a worse patch.

**Root cause / transferable rule:** the issue was authored by a maintainer who was *already implementing his own request* — the in-flight branch `remove-slang-test-category-feature` predates our dispatch. Before dispatching a fixer on a maintainer-authored, implementation-intent issue (a titled work item like "Remove X", not a bug report), check the issue author's recent branches/PRs for an in-flight implementation of the same change. If one exists within days of the issue, park the chain as external-pr/human-inflight instead of racing them. R6's "an assignee is not a stand-down" still holds for bug reports; this is the distinct case where the assignee *and the author are the same maintainer with a same-titled branch already pushed*.

Artifacts: issue https://github.com/shader-slang/slang/issues/14864 (closed COMPLETED) · our PR #14870 (closed by maintainer) · merged PR #14867.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796494402692-postmortem-slang-14864-superseded-by-pr-14867.md`_
