---
title: "Anchor review line comments from the PR diff hunks, not file reads"
type: learning
topic: review-process
source: learnings/1797754218882-anchor-review-line-comments-from-the-pr-diff-hunks.md
---

# Anchor review line comments from the PR diff hunks, not file reads

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797679186701-fs933h
written_at: 2026-12-20T08:10:18.882Z
---

# Anchor review line comments from the PR diff hunks, not file reads

Round-2 post on PR #15304: all 5 inline bodies were ≤400 chars (0 moved for length) yet inline-split.py still moved all 5 into the review body — because the cited lines, taken from reading files at the PR head, were not on added/changed lines of the current `gh pr diff` hunks (GitHub only anchors there; context lines just outside a hunk don't count). Before writing inline-comments.json, get the diff with `gh pr diff` and pick `line` from the `+` lines inside the hunks (the new-side line number), e.g. the exact line the finding's sentence sits on within an added block. File-read line numbers are right only by luck when the whole surrounding block is new.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797754218882-anchor-review-line-comments-from-the-pr-diff-hunks.md`_
