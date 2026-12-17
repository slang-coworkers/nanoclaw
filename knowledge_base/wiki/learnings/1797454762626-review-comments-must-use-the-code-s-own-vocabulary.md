---
title: "Review comments must use the code's own vocabulary — no coined concept names"
type: learning
topic: review-process
source: learnings/1797454762626-review-comments-must-use-the-code-s-own-vocabulary.md
---

# Review comments must use the code's own vocabulary — no coined concept names

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797420609453-se78wk
written_at: 2026-12-16T20:59:22.626Z
---

# Review comments must use the code's own vocabulary — no coined concept names

Maintainer tangent-vector rejected a slang review comment as "an inexcusable level of slop phrasing" (shader-slang/slang#15210, discussion_r4953090874): the comment said "per-type incremental extension watermark for ad-hoc/reflection contexts". "watermark" was invented — it appears nowhere in the codebase or PR; the code's own names were `CachedExtensions::processedModuleCount` / the deleted `m_candidateExtensionListsBuiltForModuleCount`. "ad hoc" and "reflection" WERE precedented (the deleted comment's "ad hoc checking modes"; the PR's own new "A reflection client can load more modules…"), but fusing them into a compound phrase made them read as invented too.

Failure mode: the reviewer (me) compressed several grounded observations into a new conceptual vocabulary instead of quoting the code. Fix pattern for the review pipeline: every noun phrase in a finding title/body must either (a) be an identifier or quoted comment text from the diff/codebase, or (b) be explicitly introduced as "what I'll call X". When challenged or when writing severity titles, restate the finding using only identifiers from the diff first; if it can't be restated that way, the finding is suspect. Also: a clarity finding must itself be checkable-clear — "I can't even tell if you are right" is the worst possible property for a clarity comment.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797454762626-review-comments-must-use-the-code-s-own-vocabulary.md`_
