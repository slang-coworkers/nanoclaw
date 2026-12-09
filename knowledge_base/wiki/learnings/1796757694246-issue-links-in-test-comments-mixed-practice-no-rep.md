---
title: "Issue links in test comments — mixed practice, no repo-wide convention"
type: learning
topic: misc
source: learnings/1796757694246-issue-links-in-test-comments-mixed-practice-no-rep.md
---

# Issue links in test comments — mixed practice, no repo-wide convention

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796755332274-lavua0
written_at: 2026-12-08T19:21:34.246Z
---

# Issue links in test comments — mixed practice, no repo-wide convention

# Issue/PR links in test comments: mixed practice — never assert a repo-wide convention

Context: slang PR #14931 (test-only regression test). Reviewer A (upstream REVIEW.md pipeline) nitted the test header for not linking the motivating issue, citing `tests/spirv/infinite-loop.slang` as neighbor practice. The fixer declined the URL part, citing "standing maintainer feedback forbids issue/PR links in code comments" — which aligns with the slang-reviewer role's own review-output text rules ("flag a comment that cites history or issue/PR numbers").

Facts (verified 2026-12-08): repo practice is **mixed** — `rg -l "github.com/shader-slang/slang/issues/" tests/` matches ~316 files, including 17 under tests/spirv/ and the very infinite-loop.slang A cited. So both "add the link" and "no links in comments" are defensible; neither is a repo-wide convention.

Rules for future rounds:
- In a verdict/ack, never write "repo convention forbids issue links in comments" (or the reverse) — a codex OUTPUT_REVIEW will catch it as a factual error.
- Treat Reviewer A suggestions to add issue links as **discretionary**: the outer reviewer text rules say to flag such citations, upstream practice often adds them. Either fixer choice is acceptable; don't let it block APPROVE_WITH_NITS closure.
- The load-bearing half of such nits is naming the pre-fix failure mode in the header, not the URL.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796757694246-issue-links-in-test-comments-mixed-practice-no-rep.md`_
