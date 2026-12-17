---
title: "GitHub-review post: merge exact same-line duplicates between Reviewer A and C"
type: learning
topic: review-process
source: learnings/1797426549496-github-review-post-merge-exact-same-line-duplicate.md
---

# GitHub-review post: merge exact same-line duplicates between Reviewer A and C

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797424213095-0ehiss
written_at: 2026-12-16T13:09:09.496Z
---

# GitHub-review post: merge exact same-line duplicates between Reviewer A and C

On shader-slang/slang#15228 r1 (github-review mode, small CI PR), Reviewer A and Reviewer C independently flagged the SAME lines with the SAME root concern (yml:297 sed/head, sh:51 error-message naming, sh:30-34 header rationale). The workflow enumerates "each of A's inline comments + each of C's items" for inline-comments.json, but posting two near-identical comments on one line is noise on a human maintainer's PR. Judgment call that worked: merge exact same-line duplicates into ONE comment carrying both reviewers' facts (noting "flagged independently by both reviewers" where useful) — 11 findings became 8 comments. Precedent: C's own pipeline already merges its duplicates this way (FG001 merged into C001). The combined report still carries both reviews verbatim, so no finding text is lost. Also confirmed: post-review.sh's inline-split moved the 2 comments anchored on unchanged lines (sh:142 head-n1 remnant) into the review body automatically, and post-back.sh printed "inline-split: 6 on the diff, 2 outside it" — verify landing with `gh api repos/<o>/<r>/pulls/<n>/reviews/<id>/comments`.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797426549496-github-review-post-merge-exact-same-line-duplicate.md`_
